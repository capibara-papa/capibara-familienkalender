"""Musik: MP3 hochladen, Cover-Automatik, abspielen (Stufe S7 Medien; I1–I4 der Anforderungsmatrix).

ZWECK:          Eltern laden MP3s (und optional ein Cover) hoch; alle können sie am Display oder im Browser hören.
VERANTWORTUNG:  - Speicherung: Tabelle audio_items in familie.db, Dateien in ~/familie/daten/audio (keine zweite
                  Datenbank, Entscheidung W5). Die MP3s sind auf Wunsch des Nutzers NICHT in den Sicherungen
                  (sicherung.sh sichert nur DB, Schlüssel, Fotos) – fehlende Dateien meldet die Liste mit "fehlt".
                - Cover-Automatik (I3) in drei Stufen: 1. Bild aus der MP3 (ID3-Tag), 2. iTunes-Suche (kostenlos,
                  ohne Schlüssel, abschaltbar; läuft im Hintergrund), 3. sonst zeichnet die App einen Farbverlauf.
                - ID3-Leser und Längen-Berechnung selbst geschrieben (keine Zusatzpakete in der Umgebung der
                  bestehenden App).
                - Abspielen mit Vorspulen (HTTP-Range über send_file).
ZUSAMMENSPIEL:  migration.py (_version_10: Tabelle + Recht medien_verwalten), App: seiten/musik.dart.
GRUNDREGELN:    3 (nur mit Recht löschen, Protokoll), 7 (Modul „Musik“ abschaltbar, Online-Suche abschaltbar).
"""

import io
import json
import re
import secrets
import struct
import threading
import urllib.parse
import urllib.request
from pathlib import Path

from flask import g, jsonify, request, send_file

from . import regeln
from .api import _con, _daten, _einstellung, _protokoll, angemeldet, bp
from .regeln import RegelVerstoss

MAX_MP3 = 400 * 1024 * 1024   # 18.11.2026: Hörspiele sind oft 60–150 MB pro Folge (vorher 40 MB)
MAX_COVER = 8 * 1024 * 1024
ITUNES = "https://itunes.apple.com/search"


def ordner():
    return Path.home() / "familie" / "daten" / "audio"


# ---------------------------------------------------------------- ID3 lesen (v2.2, v2.3, v2.4)


def _syncsafe(b):
    return (b[0] << 21) | (b[1] << 14) | (b[2] << 7) | b[3]


def _text(daten):
    """Textrahmen: erstes Byte = Kodierung (0 latin1, 1 utf16+BOM, 2 utf16be, 3 utf8)."""
    if not daten:
        return ""
    kod, rest = daten[0], daten[1:]
    try:
        if kod == 0:
            t = rest.decode("latin-1")
        elif kod == 1:
            t = rest.decode("utf-16")
        elif kod == 2:
            t = rest.decode("utf-16-be")
        else:
            t = rest.decode("utf-8")
    except UnicodeDecodeError:
        t = rest.decode("latin-1", "replace")
    return t.replace("\x00", " ").strip()


def _bild(daten, v22=False):
    """APIC (v2.3/2.4) bzw. PIC (v2.2) → (mime, bytes)."""
    kod = daten[0]
    if v22:
        mime = {"JPG": "image/jpeg", "PNG": "image/png"}.get(daten[1:4].decode("latin-1", "replace").upper(),
                                                             "image/jpeg")
        i = 5  # Format (3) + Bildart (1)
    else:
        ende = daten.index(b"\x00", 1)
        mime = daten[1:ende].decode("latin-1", "replace").lower() or "image/jpeg"
        i = ende + 2  # Null + Bildart
    # Beschreibung überspringen (Ende: 0x00 bzw. 0x00 0x00 bei UTF-16)
    if kod in (1, 2):
        while i + 1 < len(daten) and daten[i:i + 2] != b"\x00\x00":
            i += 2
        i += 2
    else:
        i = daten.index(b"\x00", i) + 1
    return mime, daten[i:]


def id3_lesen(kopf):
    """Liest Titel, Künstler, Album und Cover aus dem ID3v2-Kopf → (dict, Länge des Kopfes in Bytes)."""
    if len(kopf) < 10 or kopf[:3] != b"ID3":
        return {}, 0
    version, flags = kopf[3], kopf[5]
    groesse = _syncsafe(kopf[6:10]) + 10
    tag = kopf[10:groesse]
    if flags & 0x80 and version < 4:  # Unsynchronisation (ganzes Tag)
        tag = tag.replace(b"\xff\x00", b"\xff")
    i = 0
    if flags & 0x40 and version >= 3:  # erweiterter Kopf überspringen
        i = _syncsafe(tag[:4]) if version == 4 else struct.unpack(">I", tag[:4])[0] + 4
    werte = {}
    namen = {"TIT2": "titel", "TPE1": "kuenstler", "TALB": "album", "TT2": "titel", "TP1": "kuenstler",
             "TAL": "album"}
    v22 = version == 2
    kopflaenge = 6 if v22 else 10
    while i + kopflaenge <= len(tag):
        if v22:
            name, laenge = tag[i:i + 3].decode("latin-1", "replace"), int.from_bytes(tag[i + 3:i + 6], "big")
        else:
            name = tag[i:i + 4].decode("latin-1", "replace")
            laenge = _syncsafe(tag[i + 4:i + 8]) if version == 4 else struct.unpack(">I", tag[i + 4:i + 8])[0]
        if not name.strip("\x00") or laenge <= 0:
            break
        daten = tag[i + kopflaenge:i + kopflaenge + laenge]
        i += kopflaenge + laenge
        try:
            if name in namen and namen[name] not in werte:
                werte[namen[name]] = _text(daten)[:120]
            elif name in ("APIC", "PIC") and "cover" not in werte:
                werte["cover_mime"], werte["cover"] = _bild(daten, v22)
        except (ValueError, IndexError):
            continue  # kaputter Rahmen → überspringen
    return werte, groesse


# ---------------------------------------------------------------- Länge berechnen

_BITRATEN = {  # (MPEG-Version, Layer III) → kbit/s je Index
    1: [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 0],
    2: [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160, 0],
}
_RATEN = {1: [44100, 48000, 32000], 2: [22050, 24000, 16000], 25: [11025, 12000, 8000]}


def dauer_berechnen(daten, start):
    """Länge in Sekunden: Xing/Info-Kopf (variable Bitrate) oder Dateigröße ÷ Bitrate. None = keine MP3."""
    i = start
    while i < min(len(daten) - 4, start + 64 * 1024):  # erstes gültiges Frame suchen
        if daten[i] == 0xFF and daten[i + 1] & 0xE0 == 0xE0:
            b1, b2, b3 = daten[i + 1], daten[i + 2], daten[i + 3]
            ver = {3: 1, 2: 2, 0: 25}.get((b1 >> 3) & 3)
            layer = (b1 >> 1) & 3
            bi, ri = b2 >> 4, (b2 >> 2) & 3
            if ver and layer == 1 and 0 < bi < 15 and ri < 3:
                kbit = _BITRATEN[1 if ver == 1 else 2][bi]
                rate = _RATEN[ver][ri]
                proben = 1152 if ver == 1 else 576
                mono = (b3 >> 6) == 3
                versatz = (32 if not mono else 17) if ver == 1 else (17 if not mono else 9)
                x = i + 4 + versatz
                if daten[x:x + 4] in (b"Xing", b"Info") and daten[x + 7] & 1:
                    frames = struct.unpack(">I", daten[x + 8:x + 12])[0]
                    return round(frames * proben / rate)
                return round((len(daten) - i) * 8 / (kbit * 1000))
        i += 1
    return None


# ---------------------------------------------------------------- Cover speichern / online suchen


def _cover_speichern(aid, bild_bytes):
    """Bild prüfen, auf höchstens 600 px verkleinern, als JPEG speichern → Dateiname."""
    from PIL import Image  # in der bestehenden App vorhanden (Profilfotos)
    try:
        img = Image.open(io.BytesIO(bild_bytes))
        img.load()
    except Exception:
        raise RegelVerstoss(400, "Das Cover ist kein lesbares Bild (JPG/PNG).")
    img = img.convert("RGB")
    img.thumbnail((600, 600))
    name = f"cover_{aid}_{secrets.token_hex(4)}.jpg"
    ordner().mkdir(parents=True, exist_ok=True)
    img.save(ordner() / name, "JPEG", quality=85)
    return name


def _holen(url, timeout=8):
    anfrage = urllib.request.Request(url, headers={"User-Agent": "FamilyOS/1.0"})
    with urllib.request.urlopen(anfrage, timeout=timeout) as r:
        return r.read(MAX_COVER + 1)


def itunes_cover(titel, kuenstler, holen=None):
    """Kostenlose iTunes-Suche (ohne Schlüssel) → Bild-Bytes oder None. Gesendet werden nur Künstler + Titel."""
    holen = holen or _holen
    suche = " ".join(x for x in (kuenstler, titel) if x).strip()
    if len(suche) < 3:
        return None
    url = f"{ITUNES}?{urllib.parse.urlencode({'term': suche, 'entity': 'song', 'limit': 1, 'country': 'DE'})}"
    try:
        treffer = json.loads(holen(url)).get("results") or []
        if not treffer or not treffer[0].get("artworkUrl100"):
            return None
        return holen(treffer[0]["artworkUrl100"].replace("100x100", "600x600"))
    except Exception:
        return None


def _online_suchen(verbindung_fn, aid, titel, kuenstler, holen=None):
    bild = itunes_cover(titel, kuenstler, holen)
    con = verbindung_fn()
    try:
        if bild:
            try:
                name = _cover_speichern(aid, bild)
            except RegelVerstoss:
                return
            alt = con.execute("SELECT cover FROM audio_items WHERE id = ?", (aid,)).fetchone()
            if alt is None or alt["cover"]:  # inzwischen gelöscht oder schon ein Cover → nichts tun
                (ordner() / name).unlink(missing_ok=True)
                return
            con.execute("UPDATE audio_items SET cover = ?, cover_quelle = 'itunes' WHERE id = ?", (name, aid))
        con.execute("UPDATE audio_items SET cover_suche = 0 WHERE id = ?", (aid,))
        con.commit()
    finally:
        con.close()


# ---------------------------------------------------------------- Schnittstelle


def _modul_an(con):
    z = con.execute("SELECT aktiv FROM module WHERE schluessel = 'musik'").fetchone()
    return z is None or bool(z["aktiv"])


def _verwalten(con):
    if not regeln.darf(con, g.ich, "medien_verwalten"):
        raise RegelVerstoss(403, "Musik hochladen und löschen dürfen nur Eltern.")
    if not _modul_an(con):
        raise RegelVerstoss(403, "Das Modul „Musik“ ist ausgeschaltet.")


def _json(z):
    return {"id": z["id"], "titel": z["titel"], "kuenstler": z["kuenstler"] or "", "album": z["album"] or "",
            "dauer_s": z["dauer_s"], "datei": f"/api/v1/audio/{z['id']}/datei",
            "cover": f"/api/v1/audio/{z['id']}/cover?v={z['cover']}" if z["cover"] else None,
            "cover_quelle": z["cover_quelle"], "cover_suche": bool(z["cover_suche"]), "zeit": z["zeit"],
            # MP3s sind bewusst NICHT im Backup (Wunsch des Nutzers): nach einer Wiederherstellung kann die Datei
            # fehlen – die App zeigt dann „MP3 fehlt – bitte neu hochladen“.
            "fehlt": not (ordner() / z["datei"]).is_file()}


def _eintrag(con, aid):
    z = con.execute("SELECT * FROM audio_items WHERE id = ?", (aid,)).fetchone()
    if z is None:
        raise RegelVerstoss(404, "Titel nicht gefunden.")
    return z


@bp.get("/audio")
def audio_liste():
    """Alle Titel – ohne Anmeldung wie die Fotos (Heimnetz, Entscheidung E6), damit die Musik weiterläuft."""
    con = _con()
    if not _modul_an(con):
        return jsonify([])
    return jsonify([_json(z) for z in con.execute("SELECT * FROM audio_items ORDER BY position, id")])


@bp.post("/audio")
@angemeldet
def audio_hochladen():
    con = _con()
    _verwalten(con)
    datei = request.files.get("datei")
    if datei is None:
        raise RegelVerstoss(400, "Bitte eine MP3-Datei auswählen.")
    daten = datei.read(MAX_MP3 + 1)
    if len(daten) > MAX_MP3:
        raise RegelVerstoss(400, f"Die Datei ist größer als {MAX_MP3 // (1024 * 1024)} MB.")
    tags, kopf = id3_lesen(daten[:16 * 1024 * 1024])
    dauer = dauer_berechnen(daten, kopf)
    if dauer is None:
        raise RegelVerstoss(400, "Das ist keine MP3-Datei.")
    dateiname = Path(datei.filename or "titel.mp3").stem
    titel = str(request.form.get("titel") or tags.get("titel") or dateiname).strip()[:120] or "Ohne Titel"
    kuenstler = str(request.form.get("kuenstler") or tags.get("kuenstler") or "").strip()[:120]
    name = f"audio_{secrets.token_hex(8)}.mp3"
    ordner().mkdir(parents=True, exist_ok=True)
    (ordner() / name).write_bytes(daten)
    try:
        return _neu_anlegen(con, name, titel, kuenstler, tags, dauer)
    except Exception:
        con.rollback()
        (ordner() / name).unlink(missing_ok=True)  # nichts halb Gespeichertes zurücklassen
        raise


def _neu_anlegen(con, name, titel, kuenstler, tags, dauer):
    pos = (con.execute("SELECT max(position) FROM audio_items").fetchone()[0] or 0) + 1
    cur = con.execute("INSERT INTO audio_items (titel, kuenstler, album, datei, dauer_s, hochgeladen_von, position) "
                      "VALUES (?, ?, ?, ?, ?, ?, ?)",
                      (titel, kuenstler, tags.get("album", "")[:120], name, dauer, g.ich["id"], pos))
    aid = cur.lastrowid
    # Cover: 1. mitgeschickt, 2. aus der MP3, 3. online (im Hintergrund), sonst Farbverlauf in der App
    cover = request.files.get("cover")
    if cover is not None:
        bild = cover.read(MAX_COVER + 1)
        if len(bild) > MAX_COVER:
            raise RegelVerstoss(400, "Das Cover ist größer als 8 MB.")
        con.execute("UPDATE audio_items SET cover = ?, cover_quelle = 'hochgeladen' WHERE id = ?",
                    (_cover_speichern(aid, bild), aid))
    elif tags.get("cover"):
        try:
            con.execute("UPDATE audio_items SET cover = ?, cover_quelle = 'id3' WHERE id = ?",
                        (_cover_speichern(aid, tags["cover"]), aid))
        except RegelVerstoss:
            pass  # kaputtes Bild in der MP3 → weiter mit Stufe 2/3
    online = _einstellung(con, "cover_suche_online", "1") == "1"
    z = _eintrag(con, aid)
    if not z["cover"] and online:
        con.execute("UPDATE audio_items SET cover_suche = 1 WHERE id = ?", (aid,))
    con.commit()
    _protokoll("musik_hochgeladen", objekt=titel)
    if not z["cover"] and online:
        from flask import current_app
        threading.Thread(target=_online_suchen, daemon=True,
                         args=(current_app.config["FAMILYOS_VERBINDUNG"], aid, titel, kuenstler)).start()
    return jsonify(_json(_eintrag(con, aid))), 201


@bp.patch("/audio/<int:aid>")
@angemeldet
def audio_aendern(aid):
    con = _con()
    _verwalten(con)
    _eintrag(con, aid)
    d = _daten()
    for feld in ("titel", "kuenstler", "album"):
        if feld in d:
            wert = str(d[feld] or "").strip()[:120]
            if feld == "titel" and not wert:
                raise RegelVerstoss(400, "Der Titel darf nicht leer sein.")
            con.execute(f"UPDATE audio_items SET {feld} = ? WHERE id = ?", (wert, aid))
    con.commit()
    return jsonify(_json(_eintrag(con, aid)))


@bp.delete("/audio/<int:aid>")
@angemeldet
def audio_loeschen(aid):
    con = _con()
    _verwalten(con)
    z = _eintrag(con, aid)
    con.execute("DELETE FROM audio_items WHERE id = ?", (aid,))
    con.commit()
    for name in (z["datei"], z["cover"]):
        if name:
            (ordner() / name).unlink(missing_ok=True)
    _protokoll("musik_geloescht", objekt=z["titel"])
    return jsonify({"ok": True})


@bp.post("/audio/<int:aid>/cover")
@angemeldet
def audio_cover_setzen(aid):
    """Eigenes Cover hochladen (ersetzt das bisherige)."""
    con = _con()
    _verwalten(con)
    z = _eintrag(con, aid)
    datei = request.files.get("cover")
    if datei is None:
        raise RegelVerstoss(400, "Bitte ein Bild auswählen.")
    bild = datei.read(MAX_COVER + 1)
    if len(bild) > MAX_COVER:
        raise RegelVerstoss(400, "Das Bild ist größer als 8 MB.")
    name = _cover_speichern(aid, bild)
    con.execute("UPDATE audio_items SET cover = ?, cover_quelle = 'hochgeladen', cover_suche = 0 WHERE id = ?",
                (name, aid))
    con.commit()
    if z["cover"]:
        (ordner() / z["cover"]).unlink(missing_ok=True)
    return jsonify(_json(_eintrag(con, aid)))


@bp.post("/audio/<int:aid>/cover/suchen")
@angemeldet
def audio_cover_suchen(aid):
    """Cover noch einmal online suchen (iTunes) – im Hintergrund; die App lädt die Liste danach neu."""
    con = _con()
    _verwalten(con)
    z = _eintrag(con, aid)
    if z["cover"]:
        (ordner() / z["cover"]).unlink(missing_ok=True)
    con.execute("UPDATE audio_items SET cover = NULL, cover_quelle = NULL, cover_suche = 1 WHERE id = ?", (aid,))
    con.commit()
    from flask import current_app
    threading.Thread(target=_online_suchen, daemon=True,
                     args=(current_app.config["FAMILYOS_VERBINDUNG"], aid, z["titel"], z["kuenstler"])).start()
    return jsonify({"ok": True})


_NAME = re.compile(r"^(audio_[0-9a-f]{16}\.mp3|cover_\d+_[0-9a-f]{8}\.jpg)$")


@bp.get("/audio/<int:aid>/datei")
def audio_datei(aid):
    """Die MP3 – mit Vorspulen (HTTP-Range). Ohne Anmeldung (Heimnetz, wie Fotos)."""
    z = _eintrag(_con(), aid)
    pfad = ordner() / z["datei"]
    if not _NAME.match(z["datei"]) or not pfad.is_file():
        raise RegelVerstoss(404, "Datei fehlt.")
    return send_file(pfad, mimetype="audio/mpeg", conditional=True, max_age=86400)


@bp.get("/audio/<int:aid>/cover")
def audio_cover(aid):
    z = _eintrag(_con(), aid)
    if not z["cover"] or not _NAME.match(z["cover"]) or not (ordner() / z["cover"]).is_file():
        raise RegelVerstoss(404, "Kein Cover.")
    return send_file(ordner() / z["cover"], mimetype="image/jpeg", max_age=86400 * 30)

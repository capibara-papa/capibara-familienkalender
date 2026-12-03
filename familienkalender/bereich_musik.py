"""Bereich musik – aus neu_funktionen.py herausgelöst am 26.11.2026 (Neuordnung).

Wird am Ende von neu_funktionen.py geladen; Importe rechnet werkzeuge/bereich_verschieben.py aus.
"""

# --- Importe aus anderen Teilen (automatisch, werkzeuge/bereich_verschieben.py) ---
import app as A
import db
import ipaddress as _ip
import json as _json
import re as _re
import socket as _socket
import time as _time
import urllib.parse as _up
import urllib.request as _ur
import xml.etree.ElementTree as _ET
from datetime import datetime as _datetime
from flask import abort
from flask import render_template
from flask import request
from flask_login import current_user
from flask_login import login_required
# --- Ende der automatischen Importe ---

# ---------------------------------------------------------------------------
# 8. Musik (MP3-Bibliothek mit Cover, Abspielen; MP3s bewusst nicht in der Sicherung)
# ---------------------------------------------------------------------------

@A.app.route("/musik")
@login_required
def neu_musik():
    con = db.verbindung()
    try:
        from familyos import regeln
        z = con.execute("SELECT * FROM personen WHERE id = ?", (current_user.id,)).fetchone()
        verwalten = regeln.darf(con, z, "medien_verwalten")
    finally:
        con.close()
    con = db.verbindung()
    sender = radio_liste(con)
    con.close()
    return render_template("neu_musik.html", verwalten=verwalten, radio_sender=sender, radio_verwalten=_darf_radio_verwalten())


# ---------------------------------------------------------------------------
# 18. Musik: Ordner und Art (Musik / Hörspiel) – eigene kleine Tabelle, FamilyOS-Daten bleiben unverändert
# ---------------------------------------------------------------------------

def _musik_tabelle():
    con = db.verbindung()
    con.execute("CREATE TABLE IF NOT EXISTS test003_audio_ordner (audio_id INTEGER PRIMARY KEY, "
                "ordner TEXT NOT NULL DEFAULT '', art TEXT NOT NULL DEFAULT 'musik')")
    con.commit()
    con.close()


_musik_tabelle()


def _darf_musik_verwalten():
    from familyos import regeln
    con = db.verbindung()
    try:
        z = con.execute("SELECT * FROM personen WHERE id = ?", (current_user.id,)).fetchone()
        return bool(z) and regeln.darf(con, z, "medien_verwalten")
    finally:
        con.close()


@A.app.route("/musik/ordner", methods=["GET", "POST"])
@login_required
def neu_musik_ordner():
    """GET: {audio_id: {ordner, art}} · POST {ids, ordner?, art?}: zuordnen (nur wer Musik verwalten darf)."""
    from flask import jsonify
    con = db.verbindung()
    try:
        if request.method == "POST":
            if not _darf_musik_verwalten():
                return jsonify({"fehler": "Musik ordnen dürfen nur Eltern."}), 403
            d = request.get_json(silent=True) or {}
            ids = [int(i) for i in d.get("ids") or [] if str(i).isdigit()]
            for i in ids:
                alt = con.execute("SELECT ordner, art FROM test003_audio_ordner WHERE audio_id = ?", (i,)).fetchone()
                ordner = str(d["ordner"]).strip()[:60] if "ordner" in d else (alt["ordner"] if alt else "")
                art = d.get("art") if d.get("art") in ("musik", "hoerspiel") else (alt["art"] if alt else "musik")
                con.execute("INSERT OR REPLACE INTO test003_audio_ordner VALUES (?, ?, ?)", (i, ordner, art))
            con.commit()
        return jsonify({str(z["audio_id"]): {"ordner": z["ordner"], "art": z["art"]}
                        for z in con.execute("SELECT * FROM test003_audio_ordner")})
    finally:
        con.close()


def radio_liste(con):
    """Senderliste der Familie; ist sie leer (erster Start), kommt die feste Standardliste hinein – ohne Internet."""
    _radio_tabelle(con)
    if not con.execute("SELECT 1 FROM radio_sender").fetchone() and not A._einst_wert("radio_vorgabe_geladen"):
        con.executemany("INSERT INTO radio_sender (name, url, bild, reihenfolge) VALUES (?, ?, ?, ?)",
                        [(nm, u, b, i) for i, (nm, u, b) in enumerate(RADIO_FEST)])
        con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('radio_vorgabe_geladen', '1')")
        con.commit()
    return [dict(z) for z in con.execute("SELECT * FROM radio_sender ORDER BY reihenfolge, id")]


def _radio_tabelle(con):
    con.execute("CREATE TABLE IF NOT EXISTS radio_sender (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, "
                "url TEXT NOT NULL, bild TEXT, reihenfolge INTEGER NOT NULL DEFAULT 0)")


def radio_suchen(begriff, anzahl=12):
    import requests
    r = requests.get("https://de1.api.radio-browser.info/json/stations/search",
                     params={"name": begriff, "limit": anzahl, "hidebroken": "true", "order": "clickcount", "reverse": "true"},
                     headers={"user-agent": "Familienkalender/1.0"}, timeout=10)
    r.raise_for_status()
    aus = []
    for s in r.json():
        url = (s.get("url_resolved") or s.get("url") or "").strip()
        if url.startswith(("http://", "https://")):
            aus.append({"name": (s.get("name") or "").split(" | ")[0].strip()[:60], "url": url[:500],
                        "bild": (s.get("favicon") or "").strip()[:500] or None, "land": s.get("countrycode") or "",
                        "art": f"{s.get('codec') or ''} {s.get('bitrate') or ''}".strip()})
    return aus


def _darf_radio_verwalten():
    if current_user.ist_eltern:
        return True
    try:
        return _darf_musik_verwalten()
    except Exception:
        return False


@A.app.route("/radio/sender.json")
@login_required
def neu_radio_sender():
    """Senderliste der Familie (beim allerersten Mal die feste Standardliste)."""
    from flask import jsonify
    con = db.verbindung()
    liste = radio_liste(con)
    con.close()
    return jsonify({"sender": liste, "verwalten": _darf_radio_verwalten()})


@A.app.route("/radio/vorgabe", methods=["POST"])
@login_required
def neu_radio_vorgabe():
    """↺ Standard-Sender: fehlende Sender der festen Liste wieder hinzufügen (eigene bleiben)."""
    from flask import jsonify
    if not _darf_radio_verwalten():
        abort(403)
    con = db.verbindung()
    _radio_tabelle(con)
    da = {z[0] for z in con.execute("SELECT url FROM radio_sender")}
    neu = [(nm, u, bd) for nm, u, bd in RADIO_FEST if u not in da]
    for nm, u, bd in neu:
        con.execute("INSERT INTO radio_sender (name, url, bild, reihenfolge) VALUES (?, ?, ?, "
                    "(SELECT coalesce(max(reihenfolge), 0) + 1 FROM radio_sender))", (nm, u, bd))
    con.commit()
    con.close()
    return jsonify({"ok": True, "neu": len(neu)})


@A.app.route("/radio/suche")
@login_required
def neu_radio_suche():
    from flask import jsonify
    q = (request.args.get("q") or "").strip()[:60]
    if len(q) < 2:
        return jsonify([])
    try:
        return jsonify(radio_suchen(q))
    except Exception:
        return jsonify({"fehler": "Das Senderverzeichnis ist gerade nicht erreichbar."}), 502


@A.app.route("/radio/sender", methods=["POST"])
@login_required
def neu_radio_dazu():
    from flask import jsonify
    if not _darf_radio_verwalten():
        abort(403)
    d = request.get_json(silent=True) or {}
    name, url = str(d.get("name") or "").strip()[:60], str(d.get("url") or "").strip()[:500]
    bild = str(d.get("bild") or "").strip()[:500] or None
    if not name or not url.startswith(("http://", "https://")):
        return jsonify({"fehler": "Name und Adresse fehlen."}), 400
    con = db.verbindung()
    _radio_tabelle(con)
    con.execute("INSERT INTO radio_sender (name, url, bild, reihenfolge) VALUES (?, ?, ?, "
                "(SELECT coalesce(max(reihenfolge), 0) + 1 FROM radio_sender))", (name, url, bild))
    con.commit()
    con.close()
    return jsonify({"ok": True})


@A.app.route("/radio/sender/<int:sid>", methods=["DELETE"])
@login_required
def neu_radio_weg(sid):
    from flask import jsonify
    if not _darf_radio_verwalten():
        abort(403)
    con = db.verbindung()
    _radio_tabelle(con)
    con.execute("DELETE FROM radio_sender WHERE id = ?", (sid,))
    con.commit()
    con.close()
    return jsonify({"ok": True})


def radiotext(url):
    import requests
    r = requests.get(url, headers={"Icy-MetaData": "1", "User-Agent": "Familienkalender"}, stream=True, timeout=8)
    try:
        mi = int(r.headers.get("icy-metaint", 0) or 0)
        if not mi:
            return None
        r.raw.read(mi)
        laenge = r.raw.read(1)[0] * 16
        meta = r.raw.read(laenge).rstrip(b"\0").decode("utf-8", "replace")
    finally:
        r.close()
    m = _re.search(r"StreamTitle='(.*?)';", meta)
    titel = (m.group(1).strip() if m else "")
    return titel or None   # leer (z. B. Werbung): nichts anzeigen


@A.app.route("/radio/titel/<int:sid>")
def neu_radio_titel(sid):
    """Aktueller Titel eines Senders der Familie (auch für den Bildschirmschoner ohne Anmeldung)."""
    from flask import jsonify
    alt = _RADIOTEXT.get(sid)
    if alt and _time.time() - alt[0] < 20:
        return jsonify({"titel": alt[1]})
    con = db.verbindung()
    _radio_tabelle(con)
    z = con.execute("SELECT url FROM radio_sender WHERE id = ?", (sid,)).fetchone()
    con.close()
    if not z:
        return jsonify({"titel": None}), 404
    try:
        titel = radiotext(z["url"])
    except Exception:
        titel = alt[1] if alt else None
    _RADIOTEXT[sid] = (_time.time(), titel)
    return jsonify({"titel": titel})


def _pod_tabelle(con):
    con.execute("CREATE TABLE IF NOT EXISTS test003_podcasts (id INTEGER PRIMARY KEY, person_id INTEGER NOT NULL, "
                "titel TEXT NOT NULL, autor TEXT, bild TEXT, feed TEXT NOT NULL, angelegt TEXT, UNIQUE(person_id, feed))")


def _oeffentliche_adresse(url):
    """Nur http(s) ins Internet – keine Geräte im Heimnetz (Schutz, falls jemand eine Router-Adresse einträgt)."""
    u = _up.urlparse(url or "")
    if u.scheme not in ("http", "https") or not u.hostname:
        return False
    try:
        for info in _socket.getaddrinfo(u.hostname, None):
            a = _ip.ip_address(info[4][0])
            if a.is_private or a.is_loopback or a.is_link_local or a.is_reserved or a.is_multicast:
                return False
    except (OSError, ValueError):
        return False
    return True


def _pod_holen(url, grenze=8 * 1024 * 1024):
    if not _oeffentliche_adresse(url):
        raise ValueError("Diese Adresse ist nicht erlaubt.")
    with _ur.urlopen(_ur.Request(url, headers=_POD_KOPF), timeout=15) as r:
        return r.read(grenze)


def _dauer_text(d):
    d = (d or "").strip()
    try:
        if ":" in d:
            teile = [int(x) for x in d.split(":")]
            sek = sum(x * 60 ** i for i, x in enumerate(reversed(teile)))
        else:
            sek = int(float(d))
    except ValueError:
        return ""
    if sek <= 0:
        return ""
    return f"{sek // 3600} Std. {sek % 3600 // 60} Min." if sek >= 3600 else f"{max(1, sek // 60)} Min."


def pod_folgen(feed, anzahl=60):
    """Folgen aus dem RSS-Feed (gemerkt für 30 Minuten): [{guid, titel, datum, dauer, url, bild}]."""
    import email.utils
    import time
    jetzt = time.time()
    if feed in _pod_cache and jetzt - _pod_cache[feed][0] < 1800:
        return _pod_cache[feed][1]
    wurzel = _ET.fromstring(_pod_holen(feed))
    kanal = wurzel.find("channel")
    kbild = ""
    if kanal is not None:
        b = kanal.find(_ITS + "image")
        kbild = b.get("href", "") if b is not None else (kanal.findtext("image/url") or "")
    folgen = []
    for e in (kanal.findall("item") if kanal is not None else [])[:anzahl]:
        enc = e.find("enclosure")
        url = enc.get("url", "") if enc is not None else ""
        if not url.startswith(("http://", "https://")):
            continue
        datum = ""
        try:
            datum = email.utils.parsedate_to_datetime(e.findtext("pubDate") or "").strftime("%d.%m.%Y")
        except (TypeError, ValueError):
            pass
        bild = e.find(_ITS + "image")
        folgen.append({"guid": (e.findtext("guid") or url)[:300], "titel": (e.findtext("title") or "Folge").strip(),
                       "datum": datum, "dauer": _dauer_text(e.findtext(_ITS + "duration")), "url": url,
                       "bild": bild.get("href", "") if bild is not None else kbild})
    _pod_cache[feed] = (jetzt, folgen)
    _pod_kbild[feed] = kbild if kbild.startswith(("https://", "http://")) else ""
    return folgen


_pod_kbild = {}   # 24.11.2026: Senderbild des Podcasts je Feed (für Abos, die ohne Bild gespeichert wurden)


@A.app.route("/podcasts/suche")
@login_required
def pod_suche():
    from flask import jsonify
    q = (request.args.get("q") or "").strip()[:80]
    if len(q) < 2:
        return jsonify([])
    try:
        roh = _pod_holen("https://itunes.apple.com/search?" + _up.urlencode(
            {"media": "podcast", "country": "de", "limit": 12, "term": q}), grenze=2 * 1024 * 1024)
        daten = _json.loads(roh.decode("utf-8", "replace"))
    except Exception:
        return jsonify({"fehler": "Das Podcast-Verzeichnis ist gerade nicht erreichbar."})
    return jsonify([{"titel": r.get("collectionName", ""), "autor": r.get("artistName", ""), "folgen": r.get("trackCount"),
                     "bild": r.get("artworkUrl600") or r.get("artworkUrl100") or "", "feed": r.get("feedUrl")}
                    for r in daten.get("results", []) if r.get("feedUrl")])


@A.app.route("/podcasts", methods=["GET", "POST"])
@login_required
def pod_abos():
    from flask import jsonify
    con = db.verbindung()
    _pod_tabelle(con)
    if request.method == "POST":
        d = request.get_json(silent=True) or {}
        feed = (d.get("feed") or "").strip()
        if not _oeffentliche_adresse(feed):
            return jsonify({"fehler": "Diese Podcast-Adresse geht leider nicht."}), 400
        titel = (d.get("titel") or "").strip()[:120]
        autor = (d.get("autor") or "").strip()[:120]
        bild = (d.get("bild") or "").strip()[:500]
        if not titel:   # nur Adresse eingetragen: Name aus dem Feed holen
            try:
                k = _ET.fromstring(_pod_holen(feed)).find("channel")
                titel = (k.findtext("title") or "Podcast").strip()[:120]
                autor = autor or (k.findtext(_ITS + "author") or "")[:120]
                b = k.find(_ITS + "image")
                bild = bild or (b.get("href", "") if b is not None else "")
            except Exception:
                return jsonify({"fehler": "Unter dieser Adresse ist kein Podcast zu finden."}), 400
        if not bild.startswith(("https://", "http://")):
            bild = ""
        if not bild:   # 24.11.2026 (Meldung „Bild vom Podcast defekt“): Bild aus dem Feed nachholen
            try:
                pod_folgen(feed)
                bild = _pod_kbild.get(feed, "")
            except Exception:
                pass
        con.execute("INSERT OR IGNORE INTO test003_podcasts (person_id, titel, autor, bild, feed, angelegt) VALUES (?, ?, ?, ?, ?, ?)",
                    (current_user.id, titel, autor, bild, feed, _datetime.now().isoformat(timespec="seconds")))
        con.commit()
    zeilen = con.execute("SELECT id, titel, autor, bild FROM test003_podcasts WHERE person_id = ? ORDER BY titel COLLATE NOCASE",
                         (current_user.id,)).fetchall()
    return jsonify([dict(z) for z in zeilen])


@A.app.route("/podcasts/<int:pid>", methods=["DELETE"])
@login_required
def pod_weg(pid):
    from flask import jsonify
    con = db.verbindung()
    _pod_tabelle(con)
    con.execute("DELETE FROM test003_podcasts WHERE id = ? AND person_id = ?", (pid, current_user.id))
    con.commit()
    return jsonify({"ok": True})


@A.app.route("/podcasts/<int:pid>/folgen")
@login_required
def pod_folgen_route(pid):
    from flask import jsonify
    con = db.verbindung()
    _pod_tabelle(con)
    z = con.execute("SELECT * FROM test003_podcasts WHERE id = ? AND person_id = ?", (pid, current_user.id)).fetchone()
    if not z:
        return jsonify({"fehler": "Podcast nicht gefunden."}), 404
    try:
        folgen = pod_folgen(z["feed"])
        bild = z["bild"]
        if not bild and _pod_kbild.get(z["feed"]):   # 24.11.2026: fehlendes Bild einmal aus dem Feed nachtragen
            bild = _pod_kbild[z["feed"]]
            con.execute("UPDATE test003_podcasts SET bild = ? WHERE id = ?", (bild, pid))
            con.commit()
        return jsonify({"titel": z["titel"], "autor": z["autor"], "bild": bild, "folgen": folgen})
    except Exception:
        return jsonify({"fehler": "Die Folgen konnten gerade nicht geladen werden."}), 502

# test003 (Wunsch 16.11.: „er lädt sie nicht – füge sie fest ein“): feste Standardliste mit Adressen (ohne Verzeichnis)
RADIO_FEST = [
    ("1LIVE", "https://wdr-1live-live.icecastssl.wdr.de/wdr/1live/live/mp3/128/stream.mp3", "https://www1.wdr.de/radio/1live/resources/img/favicon/apple-touch-icon.png"),
    ("WDR 2", "http://wdr-wdr2-rheinland.icecast.wdr.de/wdr/wdr2/rheinland/mp3/128/stream.mp3", "https://www1.wdr.de/resources-v5.139.1/img/favicon/apple-touch-icon.png"),
    ("SWR3", "https://liveradio.swr.de/sw282p3/swr3/play.mp3", "https://swr3.de/assets/swr3/icons/apple-touch-icon.png"),
    ("Bayern 3", "https://dispatcher.rndfnk.com/br/br3/live/mp3/mid", "https://api.ardmediathek.de/image-service/images/urn:ard:image:52fd25fc45de7c6a?w=512"),
    ("NDR 2", "https://icecast.ndr.de/ndr/ndr2/niedersachsen/mp3/128/stream.mp3", "https://www.ndr.de//apple-touch-icon-57x57.png"),
    ("Antenne Bayern", "https://stream.antenne.de/antenne/stream/mp3", None),
    ("Radio Teddy", "http://streamtdy.ir-media-tec.com/live/mp3-128/web/play.mp3", "http://www.radioteddy.de/assets/icons/apple-touch-icon.png"),
    ("Deutschlandfunk", "https://st01.sslstream.dlf.de/dlf/01/128/mp3/stream.mp3?aggregator=web", "https://www.deutschlandfunk.de/static/img/deutschlandfunk/icons/apple-touch-icon-128x128.png"),
    ("Deutschlandfunk Nova", "https://st03.sslstream.dlf.de/dlf/03/high/aac/stream.aac?aggregator=web", "https://www.deutschlandfunknova.de/apple-touch-icon.png"),
    ("Klassik Radio", "https://live.streams.klassikradio.de/klassikradio-deutschland/stream/mp3", "https://klassikradio.de/img/ms-mediumtile.png"),
]


# ---------------------------------------------------------------------------
# test003 (Wunsch 16.11.): Radiotext – der aktuelle Titel steckt im Senderstrom (ICY „StreamTitle“).
# Nur für Sender aus der Liste der Familie (per Nummer, nie beliebige Adressen); 20 s gemerkt.
# ---------------------------------------------------------------------------
_RADIOTEXT = {}

_POD_KOPF = {"User-Agent": "Mozilla/5.0 (X11; Linux) Familienkalender-Podcasts"}
_ITS = "{http://www.itunes.com/dtds/podcast-1.0.dtd}"
_pod_cache = {}   # feed -> (zeit, folgen)

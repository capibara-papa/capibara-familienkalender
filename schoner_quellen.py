"""test003: Freie Bildquellen für den Bildschirmschoner (Wunsch: eigene Fotos / Bild des Tages / weitere freie Quellen,
beliebig kombinierbar).

ZWECK:          Holt einmal am Tag je eingeschalteter Quelle ein paar „exzellente Bilder“ (Featured pictures) von
                Wikimedia Commons – frei lizenziert, Urheber und Lizenz werden immer mit angezeigt – und speichert sie
                verkleinert auf dem Pi (läuft dann auch ohne Internet). Gesendet wird nur die Anfrage nach den Bildern
                mit einer allgemeinen Programmkennung, keine Familiendaten.
VERANTWORTUNG:  Sparsam: günstige Kategorie-Abfragen, höchstens ein Abruf je Quelle und Tag, bei „zu viele Anfragen“
                (HTTP 429) 2 Stunden Pause. Höchstens 40 Bilder je Quelle bleiben liegen.
ZUSAMMENSPIEL:  neu_funktionen.py (Routen), woche.html (Schoner), meine_ansicht.html (Auswahl), familyos/bild_des_tages.py.
"""
import json
import random
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

KENNUNG = "Familienkalender/1.0 (privater Familienkalender)"
API = "https://commons.wikimedia.org/w/api.php"

# Quelle → (Anzeigename, Abfragen). Abfrage: ("kat", Kategorie) = Dateien der Kategorie (günstig)
#                                            ("tief", Kategorie) = mit Unterkategorien (Suche, sparsam benutzen)
QUELLEN = {
    "landschaft": ("🏞 Landschaften", [("kat", "Featured pictures of landscapes")]),
    "blumen": ("🌸 Blumen & Pflanzen", [("kat", "Featured pictures of flowers"), ("kat", "Featured pictures of plants")]),
    "tiere": ("🦁 Tiere", [("tief", "Featured pictures of animals")]),
    "weltraum": ("🌌 Weltraum", [("kat", "Featured pictures of astronomy"), ("kat", "Featured pictures of space exploration"),
                                ("kat", "Featured pictures of natural phenomena")]),
}
JE_TAG = 6
BEHALTEN = 24
_schloss = threading.Lock()
_pause_bis = {"zeit": 0.0}


def ordner(quelle=None):
    o = Path.home() / "familie" / "daten" / "schoner_frei"
    return o / quelle if quelle else o


def _holen(params):
    url = API + "?" + urllib.parse.urlencode(dict(params, format="json", formatversion="2"))
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": KENNUNG}), timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def _titel_liste(art, kat):
    """Dateinamen einer Kategorie – zwischengespeichert für 7 Tage (spart Abfragen)."""
    merk = ordner() / f"_liste_{kat.replace(' ', '_')}.json"
    if merk.is_file() and time.time() - merk.stat().st_mtime < 7 * 86400:
        return json.loads(merk.read_text(encoding="utf-8"))
    if art == "kat":
        d = _holen({"action": "query", "list": "categorymembers", "cmtitle": "Category:" + kat, "cmtype": "file",
                    "cmlimit": "500"})
        titel = [x["title"] for x in d.get("query", {}).get("categorymembers", [])]
    else:
        d = _holen({"action": "query", "list": "search", "srsearch": f'deepcat:"{kat}"', "srnamespace": "6",
                    "srlimit": "200", "sroffset": str(random.randint(0, 2000))})
        titel = [x["title"] for x in d.get("query", {}).get("search", [])]
    titel = [t for t in titel if t.lower().endswith((".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp"))]
    if titel:
        merk.parent.mkdir(parents=True, exist_ok=True)
        merk.write_text(json.dumps(titel, ensure_ascii=False), encoding="utf-8")
    return titel


def _text(meta, schluessel):
    import html
    import re
    w = (meta.get(schluessel) or {}).get("value") or ""
    return html.unescape(re.sub(r"<[^>]+>", "", str(w))).strip()


def _quelle_auffuellen(quelle):
    _, abfragen = QUELLEN[quelle]
    titel = []
    for art, kat in abfragen:
        titel += _titel_liste(art, kat)
    if not titel:
        return 0
    wahl = random.sample(titel, min(JE_TAG, len(titel)))
    d = _holen({"action": "query", "titles": "|".join(wahl), "prop": "imageinfo",
                "iiprop": "url|extmetadata", "iiurlwidth": "1920"})
    ziel = ordner(quelle)
    ziel.mkdir(parents=True, exist_ok=True)
    heute, n = date.today().isoformat(), 0
    for i, s in enumerate(d.get("query", {}).get("pages", [])):
        info = (s.get("imageinfo") or [{}])[0]
        url = info.get("thumburl") or info.get("url")
        meta = info.get("extmetadata") or {}
        lizenz = _text(meta, "LicenseShortName")
        if not url or not lizenz:
            continue
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": KENNUNG}), timeout=40) as r:
                daten = r.read(15_000_000)
        except Exception:
            continue
        name = f"{heute}_{i}"
        try:   # platzsparend als JPEG speichern (höchstens 1920 px, ca. 300 KB)
            import io
            from PIL import Image
            b = Image.open(io.BytesIO(daten)).convert("RGB")
            b.thumbnail((1920, 1920))
            b.save(ziel / (name + ".jpg"), "JPEG", quality=82, optimize=True)
        except Exception:
            continue
        (ziel / (name + ".json")).write_text(json.dumps({
            "titel": (_text(meta, "ObjectName") or s.get("title", "").replace("File:", "").rsplit(".", 1)[0])[:120],
            "urheber": _text(meta, "Artist")[:120] or "unbekannt", "lizenz": lizenz,
            "quelle": QUELLEN[quelle][0]}, ensure_ascii=False), encoding="utf-8")
        n += 1
    # aufräumen: nur die neuesten BEHALTEN Bilder je Quelle
    alle = sorted(ziel.glob("*.jpg"), reverse=True)
    for alt in alle[BEHALTEN:]:
        alt.unlink(missing_ok=True)
        alt.with_suffix(".json").unlink(missing_ok=True)
    return n


def sicherstellen(quellen, im_hintergrund=True):
    """Fehlen heutige Bilder einer eingeschalteten Quelle, im Hintergrund holen (höchstens 1× je Quelle und Tag)."""
    if time.time() < _pause_bis["zeit"]:
        return
    heute = date.today().isoformat()
    offen = [q for q in quellen if q in QUELLEN
             and not (ordner(q) / f"_versucht_{heute}").exists()]
    if not offen:
        return

    def los():
        if not _schloss.acquire(blocking=False):
            return
        try:
            for q in offen:
                ordner(q).mkdir(parents=True, exist_ok=True)
                (ordner(q) / f"_versucht_{heute}").write_text("1")
                for alt in ordner(q).glob("_versucht_*"):
                    if alt.name != f"_versucht_{heute}":
                        alt.unlink(missing_ok=True)
                try:
                    _quelle_auffuellen(q)
                except urllib.error.HTTPError as e:
                    if e.code == 429:   # zu viele Anfragen: 2 Stunden Pause, dann neuer Versuch
                        _pause_bis["zeit"] = time.time() + 7200
                        (ordner(q) / f"_versucht_{heute}").unlink(missing_ok=True)
                        break
                except Exception:
                    pass
                time.sleep(3)
        finally:
            _schloss.release()

    if im_hintergrund:
        threading.Thread(target=los, daemon=True).start()
    else:
        los()


def liste(quellen):
    """Gespeicherte Bilder der eingeschalteten Quellen (neueste zuerst)."""
    erg = []
    for q in quellen:
        if q not in QUELLEN or not ordner(q).is_dir():
            continue
        for meta in sorted(ordner(q).glob("*.json"), reverse=True):
            if meta.name.startswith("_"):
                continue
            try:
                a = json.loads(meta.read_text(encoding="utf-8"))
            except ValueError:
                continue
            if meta.with_suffix(".jpg").is_file():
                erg.append(dict(a, bild=f"/schoner/frei/{q}/{meta.stem}.jpg"))
    return erg

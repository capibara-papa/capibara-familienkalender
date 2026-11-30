"""Bild des Tages für den Bildschirmschoner (Stufe S7 Medien, H19; Entscheidung E14: Wikimedia statt Spotlight).

ZWECK:          Das „Bild des Tages“ der deutschen Wikipedia (Wikimedia Commons, freie Lizenzen) erscheint im
                Bildschirmschoner – abwechselnd mit den Familienfotos, allein oder gar nicht (Einstellung).
VERANTWORTUNG:  - Einmal am Tag im Hintergrund holen (höchstens alle 2 Stunden ein Versuch), auf 1920 px verkleinert
                  speichern, die letzten 30 Tage behalten → läuft auch ohne Internet weiter (Offline-Zwischenspeicher).
                - Nur frei lizenzierte Bilder (CC0, CC BY, CC BY-SA, gemeinfrei); Urheber und Lizenz werden immer
                  mit angezeigt (Pflicht der Lizenz).
                - Gesendet wird nur die Anfrage nach dem Tagesbild mit einer allgemeinen Programmkennung – keine
                  Familiendaten. Nicht im Backup (wird ja jederzeit neu geholt).
ZUSAMMENSPIEL:  api.py (/oberflaeche liefert den Modus), App: seiten/schoner.dart, zentrale.dart (Einstellung).
GRUNDREGELN:    7 (abschaltbar).
"""

import io
import json
import re
import threading
import time
import urllib.request
from datetime import date, timedelta
from pathlib import Path

from flask import jsonify, send_file

from .api import _con, _einstellung, bp
from .regeln import RegelVerstoss

FEED = "https://de.wikipedia.org/api/rest_v1/feed/featured/{j:04d}/{m:02d}/{t:02d}"
KENNUNG = "FamilyOS/1.0 (privater Familienkalender)"
BEHALTEN = 30
MODI = ("aus", "mit", "nur")
FREI = re.compile(r"^(cc0|cc-by(-sa)?(-\d(\.\d)?)?(-[a-z]+)?|pd|public ?domain|gemeinfrei)", re.I)
_letzter_versuch = {"zeit": 0.0}
_schloss = threading.Lock()


def ordner():
    return Path.home() / "familie" / "daten" / "bild_des_tages"


def _holen(url, timeout=15):
    anfrage = urllib.request.Request(url, headers={"User-Agent": KENNUNG})
    with urllib.request.urlopen(anfrage, timeout=timeout) as r:
        return r.read(25 * 1024 * 1024)


def holen(tag=None, holen_fn=None):
    """Holt das Bild des Tages für [tag] und speichert Bild + Angaben. → Angaben (dict) oder None."""
    holen_fn = holen_fn or _holen
    tag = tag or date.today()
    daten = json.loads(holen_fn(FEED.format(j=tag.year, m=tag.month, t=tag.day)))
    bild = daten.get("image") or {}
    lizenz = bild.get("license") or {}
    if not bild.get("thumbnail") or not FREI.match(str(lizenz.get("code") or lizenz.get("type") or "")):
        return None  # kein Bild oder keine freie Lizenz → lieber nichts zeigen
    klein = bild["thumbnail"]["source"].split("?")[0]
    gross = re.sub(r"/\d+px-", "/1920px-", klein)
    try:
        roh = holen_fn(gross)
    except Exception:
        roh = holen_fn(klein)  # Original kleiner als 1920 px → kleinere Fassung nehmen
    from PIL import Image
    img = Image.open(io.BytesIO(roh))
    img = img.convert("RGB")
    img.thumbnail((1920, 1920))
    ordner().mkdir(parents=True, exist_ok=True)
    img.save(ordner() / f"{tag.isoformat()}.jpg", "JPEG", quality=85)
    angaben = {
        "datum": tag.isoformat(),
        "titel": re.sub(r"^(File|Datei):", "", bild.get("title") or "").rsplit(".", 1)[0],
        "beschreibung": ((bild.get("description") or {}).get("text") or "")[:300],
        "urheber": ((bild.get("artist") or {}).get("text") or "unbekannt")[:120],
        "lizenz": lizenz.get("type") or lizenz.get("code") or "",
        "lizenz_url": lizenz.get("url") or "",
        "seite": bild.get("file_page") or "",
    }
    (ordner() / f"{tag.isoformat()}.json").write_text(json.dumps(angaben, ensure_ascii=False), encoding="utf-8")
    aufraeumen()
    return angaben


def aufraeumen():
    """Nur die letzten BEHALTEN Tage behalten."""
    bilder = sorted(ordner().glob("*.jpg"), reverse=True)
    for alt in bilder[BEHALTEN:]:
        alt.unlink(missing_ok=True)
        alt.with_suffix(".json").unlink(missing_ok=True)


def liste():
    if not ordner().is_dir():
        return []
    ergebnis = []
    for meta in sorted(ordner().glob("*.json"), reverse=True)[:14]:
        try:
            a = json.loads(meta.read_text(encoding="utf-8"))
        except ValueError:
            continue
        if meta.with_suffix(".jpg").is_file():
            ergebnis.append(a | {"bild": f"/api/v1/bild-des-tages/{a['datum']}.jpg"})
    return ergebnis


def modus(con):
    m = _einstellung(con, "schoner_bild_des_tages", "mit")
    return m if m in MODI else "mit"


def sicherstellen(con, holen_fn=None, im_hintergrund=True):
    """Fehlt das heutige Bild, im Hintergrund holen (höchstens alle 2 Stunden ein Versuch)."""
    if modus(con) == "aus" or (ordner() / f"{date.today().isoformat()}.jpg").is_file():
        return False
    with _schloss:
        if time.time() - _letzter_versuch["zeit"] < 2 * 3600:
            return False
        _letzter_versuch["zeit"] = time.time()

    def lauf():
        try:
            holen(holen_fn=holen_fn)
        except Exception:
            pass  # kein Internet o. Ä. → später noch einmal; die alten Bilder bleiben

    if im_hintergrund:
        threading.Thread(target=lauf, daemon=True).start()
    else:
        lauf()
    return True


@bp.get("/bild-des-tages")
def bild_des_tages_liste():
    """Für den Schoner (ohne Anmeldung, wie die Fotos): Modus und die letzten Bilder mit Namensnennung."""
    con = _con()
    sicherstellen(con)
    m = modus(con)
    return jsonify({"modus": m, "bilder": [] if m == "aus" else liste()})


@bp.get("/bild-des-tages/<datum>.jpg")
def bild_des_tages_bild(datum):
    try:
        tag = date.fromisoformat(datum)
    except ValueError:
        raise RegelVerstoss(404, "Nicht gefunden.")
    pfad = ordner() / f"{tag.isoformat()}.jpg"
    if not pfad.is_file() or tag < date.today() - timedelta(days=BEHALTEN + 1):
        raise RegelVerstoss(404, "Nicht gefunden.")
    return send_file(pfad, mimetype="image/jpeg", max_age=86400)

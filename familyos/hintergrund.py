"""Hintergrund-Galerie (Auftrag V4) und ausblendbare Hilfe-Kästen (Stufe S7c-Grundlage).

ZWECK:          Speichert, welcher animierte Hintergrund am Wanddisplay läuft (Paket, Geschwindigkeit, Helligkeit,
                Intensität, Leistungsstufe, Lesbarkeits-Schleier, abgeschaltete Pakete) und optional einen eigenen
                Hintergrund je Person. Dazu, welche Hilfe-Kästen eine Person ausgeblendet hat.
VERANTWORTUNG:  Nur Einstellungen – gezeichnet wird ausschließlich in der App (Flutter). Die Liste der Pakete kennt
                die App (Registrierung); der Server prüft nur Form und Grenzen. Standard: Hintergrund AUS
                (der Kalender sieht unverändert aus, bis jemand einschaltet – Bestandsschutz).
ZUSAMMENSPIEL:  Hängt an bp aus api.py; Recht 'hintergrund_verwalten' aus migration._version_7.
GRUNDREGELN:    5 (Protokoll), 7 (alles in der Datenbank, Recht abschaltbar).
"""

import json
import re

from flask import g, jsonify

from . import regeln
from .api import _con, _daten, _einstellung, _ich_oder_niemand, _protokoll, angemeldet, bp
from .regeln import RegelVerstoss

STANDARD = {"an": False, "paket": "ambient_fluss", "geschwindigkeit": 1.0, "helligkeit": 1.0, "intensitaet": 1.0,
            "stufe": "mittel", "schleier": 0.0, "pakete_aus": []}
STUFEN = ("niedrig", "mittel", "hoch")
_ID = re.compile(r"^[a-z0-9_]{2,40}$")
GRENZEN = {"geschwindigkeit": (0.25, 3.0), "helligkeit": (0.2, 1.0), "intensitaet": (0.3, 1.5), "schleier": (0.0, 0.8)}


def _laden(con):
    try:
        gespeichert = json.loads(_einstellung(con, "hintergrund", "") or "{}")
    except ValueError:
        gespeichert = {}
    return {**STANDARD, **{k: v for k, v in gespeichert.items() if k in STANDARD}}


def _pruefen(alt, d):
    neu = dict(alt)
    if "an" in d:
        neu["an"] = bool(d["an"])
    if "paket" in d:
        if not isinstance(d["paket"], str) or not _ID.match(d["paket"]):
            raise RegelVerstoss(400, "Unbekannter Hintergrund.")
        neu["paket"] = d["paket"]
    for k, (klein, gross) in GRENZEN.items():
        if k in d:
            try:
                wert = float(d[k])
            except (TypeError, ValueError):
                raise RegelVerstoss(400, f"{k}: Zahl erwartet.")
            if not klein <= wert <= gross:
                raise RegelVerstoss(400, f"{k}: erlaubt {klein} bis {gross}.")
            neu[k] = round(wert, 2)
    if "stufe" in d:
        if d["stufe"] not in STUFEN:
            raise RegelVerstoss(400, "Leistungsstufe: niedrig, mittel oder hoch.")
        neu["stufe"] = d["stufe"]
    if "pakete_aus" in d:
        aus = d["pakete_aus"]
        if not isinstance(aus, list) or any(not isinstance(p, str) or not _ID.match(p) for p in aus):
            raise RegelVerstoss(400, "pakete_aus: Liste von Paket-Namen.")
        neu["pakete_aus"] = sorted(set(aus))
    return neu


@bp.get("/hintergrund")
def hintergrund():
    """Ohne Anmeldung lesbar (Wanddisplay). Angemeldet zusätzlich der eigene Hintergrund (oder null = wie Display)."""
    con = _con()
    antwort = {"display": _laden(con), "persoenlich": None,
               "darf_aendern": False}
    ich = _ich_oder_niemand()
    if ich["id"]:
        p = _einstellung(con, f"hintergrund_p{ich['id']}", "") or None
        antwort["persoenlich"] = p if p and _ID.match(p) else None
        antwort["darf_aendern"] = regeln.darf(con, ich, "hintergrund_verwalten")
    return jsonify(antwort)


@bp.put("/hintergrund")
@angemeldet
def hintergrund_setzen():
    con = _con()
    if not regeln.darf(con, g.ich, "hintergrund_verwalten"):
        raise RegelVerstoss(403, "Den Display-Hintergrund ändern nur Eltern (Recht „Hintergrund verwalten“).")
    alt = _laden(con)
    neu = _pruefen(alt, _daten())
    con.execute("INSERT OR REPLACE INTO einstellungen VALUES ('hintergrund', ?)", (json.dumps(neu),))
    con.commit()
    geaendert = {k: v for k, v in neu.items() if alt.get(k) != v}
    if geaendert:
        _protokoll("hintergrund_geaendert", neu=json.dumps(geaendert, ensure_ascii=False))
    return jsonify(neu)


@bp.put("/ich/hintergrund")
@angemeldet
def mein_hintergrund():
    """Eigener Hintergrund (gilt, solange man angemeldet ist) – oder null = wie das Display."""
    con = _con()
    p = _daten().get("paket")
    if p is not None and (not isinstance(p, str) or not _ID.match(p)):
        raise RegelVerstoss(400, "Unbekannter Hintergrund.")
    con.execute("INSERT OR REPLACE INTO einstellungen VALUES (?, ?)", (f"hintergrund_p{g.ich['id']}", p or ""))
    con.commit()
    return jsonify({"persoenlich": p})


# ---------------------------------------------------------------------------
# Hilfe-Kästen ausblenden (S7c-Grundlage): je Person eine Liste von Schlüsseln
# ---------------------------------------------------------------------------

def _hilfe_aus(con, pid):
    return [s for s in (_einstellung(con, f"hilfe_aus_p{pid}", "") or "").split(",") if s]


@bp.get("/ich/hilfe")
@angemeldet
def meine_hilfe():
    return jsonify({"ausgeblendet": _hilfe_aus(_con(), g.ich["id"])})


@bp.put("/ich/hilfe")
@angemeldet
def meine_hilfe_setzen():
    """{schluessel, aus: bool} blendet einen Kasten aus/ein; {alle_einblenden: true} zeigt wieder alles."""
    con = _con()
    d = _daten()
    liste = _hilfe_aus(con, g.ich["id"])
    if d.get("alle_einblenden"):
        liste = []
    else:
        s = str(d.get("schluessel", ""))
        if not _ID.match(s):
            raise RegelVerstoss(400, "Unbekannter Hilfe-Kasten.")
        liste = [x for x in liste if x != s] + ([s] if d.get("aus", True) else [])
    con.execute("INSERT OR REPLACE INTO einstellungen VALUES (?, ?)", (f"hilfe_aus_p{g.ich['id']}", ",".join(liste)))
    con.commit()
    return jsonify({"ausgeblendet": liste})

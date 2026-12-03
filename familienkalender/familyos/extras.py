"""Kleine Ergänzungen: Countdowns mit Uhrzeit (C24/C25), Termin-Kommentare (C26), Ferien-Prüfung (C13).

ZWECK:          Countdown-Kacheln auf die Minute (Tabelle countdowns der alten App + Spalte uhrzeit), Kommentare
                unter Terminen (Tabelle termin_kommentare aus Migration v1) und die Frage „liegt dieser Tag in
                den Schulferien?“ für die Warnung beim Eintragen.
VERANTWORTUNG:  Countdowns lesen ohne Anmeldung (Wandbildschirm); anlegen angemeldet, löschen nur eigene bzw. mit
                Verwaltungsrecht. Kommentare nur angemeldet und nicht an vergangenen Einzelterminen (Grundregel 4).
ZUSAMMENSPIEL:  Hängt an bp aus api.py; Push über api._push_an (ntfy, ggf. Alexa).
GRUNDREGELN:    3 (Löschen), 4 (Vergangenheit), 5 (Protokoll), 7 (Ferienland aus der Datenbank).
"""

import re
from datetime import date

from flask import g, jsonify, request

from . import regeln
from .api import _con, _daten, _einstellung, _protokoll, _push_an, _termin_personen, angemeldet, bp
from .regeln import RegelVerstoss


def _naechstes(d0, heute):
    """Nächstes jährliches Datum ab heute (29.2. → 28.2. in Nicht-Schaltjahren)."""
    for jahr in (heute.year, heute.year + 1):
        try:
            d = d0.replace(year=jahr)
        except ValueError:
            d = date(jahr, 2, 28)
        if d >= heute:
            return d
    return d0


def _countdown_json(z, heute):
    d0 = date.fromisoformat(z["datum"])
    d = _naechstes(d0, heute) if z["jaehrlich"] else d0
    uhr = z["uhrzeit"] if z["uhrzeit"] and re.fullmatch(r"\d\d:\d\d", z["uhrzeit"]) else None
    return {"id": z["id"], "titel": z["titel"], "emoji": z["emoji"] or "⏳", "farbe": z["farbe"] or "#4f8cff",
            "ziel": f"{d.isoformat()}T{uhr or '00:00'}", "mit_uhrzeit": uhr is not None,
            "jaehrlich": bool(z["jaehrlich"]), "erstellt_von": z["erstellt_von"]}


@bp.get("/countdowns")
def countdowns():
    con = _con()
    heute = date.today()
    liste = []
    for z in con.execute("SELECT * FROM countdowns WHERE anzeigen = 1"):
        try:
            liste.append(_countdown_json(z, heute))
        except ValueError:
            continue
    liste.sort(key=lambda c: c["ziel"])
    return jsonify(liste)


@bp.post("/countdowns")
@angemeldet
def countdown_neu():
    con = _con()
    d = _daten()
    titel = str(d.get("titel", "")).strip()[:40]
    if not titel:
        raise RegelVerstoss(400, "Bitte einen Titel angeben.")
    try:
        datum = date.fromisoformat(str(d.get("datum", ""))[:10])
    except ValueError:
        raise RegelVerstoss(400, "Ungültiges Datum.")
    uhrzeit = d.get("uhrzeit") or None
    if uhrzeit is not None and not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", str(uhrzeit)):
        raise RegelVerstoss(400, "Uhrzeit als HH:MM.")
    jaehrlich = bool(d.get("jaehrlich"))
    if not jaehrlich and datum < date.today():
        raise RegelVerstoss(403, "Ein Countdown braucht ein Datum in der Zukunft (Grundregel 4).")
    farbe = str(d.get("farbe") or "#4f8cff")
    if not re.fullmatch(r"#[0-9A-Fa-f]{6}", farbe):
        farbe = "#4f8cff"
    cid = con.execute("INSERT INTO countdowns (titel, emoji, farbe, datum, jaehrlich, anzeigen, erstellt_von, uhrzeit) "
                      "VALUES (?, ?, ?, ?, ?, 1, ?, ?)",
                      (titel, str(d.get("emoji") or "⏳")[:8], farbe, datum.isoformat(), int(jaehrlich),
                       g.ich["id"], uhrzeit)).lastrowid
    con.commit()
    _protokoll("countdown_angelegt", objekt=titel, neu=f"{datum.isoformat()} {uhrzeit or ''}".strip())
    return jsonify(_countdown_json(con.execute("SELECT * FROM countdowns WHERE id = ?", (cid,)).fetchone(),
                                   date.today()))


@bp.delete("/countdowns/<int:cid>")
@angemeldet
def countdown_weg(cid):
    con = _con()
    z = con.execute("SELECT * FROM countdowns WHERE id = ?", (cid,)).fetchone()
    if z is None:
        raise RegelVerstoss(404, "Countdown nicht gefunden.")
    if z["erstellt_von"] != g.ich["id"] and not regeln.darf(con, g.ich, "einstellungen_verwalten"):
        raise RegelVerstoss(403, "Nur eigene Countdowns löschen.")
    con.execute("DELETE FROM countdowns WHERE id = ?", (cid,))
    con.commit()
    _protokoll("countdown_geloescht", objekt=z["titel"])
    return jsonify({"ok": True})


# ---------------------------------------------------------------------------
# Termin-Kommentare (C26)
# ---------------------------------------------------------------------------

def _termin(con, tid):
    t = con.execute("SELECT * FROM termine WHERE id = ?", (tid,)).fetchone()
    if t is None:
        raise RegelVerstoss(404, "Termin nicht gefunden.")
    return t


@bp.get("/termine/<int:tid>/kommentare")
@angemeldet
def kommentare(tid):
    con = _con()
    _termin(con, tid)
    return jsonify([{"id": z["id"], "person_id": z["person_id"], "name": z["name"] or "?", "emoji": z["emoji"] or "🙂",
                     "text": z["text"], "zeit": z["zeit"], "eigen": z["person_id"] == g.ich["id"]}
                    for z in con.execute("SELECT k.*, p.name, p.emoji FROM termin_kommentare k LEFT JOIN personen p "
                                         "ON p.id = k.person_id WHERE k.termin_id = ? ORDER BY k.id", (tid,))])


@bp.post("/termine/<int:tid>/kommentare")
@angemeldet
def kommentar_neu(tid):
    con = _con()
    t = _termin(con, tid)
    if not t["wiederholung"] and t["ende"][:10] < date.today().isoformat():
        raise RegelVerstoss(403, "Vergangene Termine sind schreibgeschützt (Grundregel 4).")
    text = str(_daten().get("text", "")).strip()[:500]
    if not text:
        raise RegelVerstoss(400, "Bitte etwas schreiben.")
    kid = con.execute("INSERT INTO termin_kommentare (termin_id, person_id, text) VALUES (?, ?, ?)",
                      (tid, g.ich["id"], text)).lastrowid
    con.commit()
    betroffen = _termin_personen(con, t)
    if betroffen is None:
        betroffen = [z["id"] for z in con.execute("SELECT id FROM personen WHERE coalesce(archiviert, 0) = 0")]
    _push_an([p for p in betroffen if p != g.ich["id"]], f"💬 {t['titel']}", f"{g.ich['name']}: {text}")
    return jsonify({"id": kid})


@bp.delete("/kommentare/<int:kid>")
@angemeldet
def kommentar_weg(kid):
    con = _con()
    z = con.execute("SELECT * FROM termin_kommentare WHERE id = ?", (kid,)).fetchone()
    if z is None:
        raise RegelVerstoss(404, "Kommentar nicht gefunden.")
    if z["person_id"] != g.ich["id"] and not regeln.darf(con, g.ich, "termine_loeschen"):
        raise RegelVerstoss(403, "Nur eigene Kommentare löschen.")
    con.execute("DELETE FROM termin_kommentare WHERE id = ?", (kid,))
    con.commit()
    return jsonify({"ok": True})


# ---------------------------------------------------------------------------
# Ferien-Prüfung (C13)
# ---------------------------------------------------------------------------

@bp.get("/ferien/am")
def ferien_am():
    """{name, land} wenn der Tag in Schulferien liegt (Land der Person oder Standard), sonst null."""
    con = _con()
    try:
        tag = date.fromisoformat(request.args.get("datum", ""))
    except ValueError:
        raise RegelVerstoss(400, "Ungültiges Datum.")
    laender = set()
    for pid in [p for p in request.args.get("personen", "").split(",") if p.strip().isdigit()]:
        z = con.execute("SELECT ferien_land FROM personen WHERE id = ?", (int(pid),)).fetchone()
        if z is not None and z["ferien_land"]:
            laender.add(z["ferien_land"])
    if not laender:
        laender.add(_einstellung(con, "ferien_land", "DE-NW"))
    for land in sorted(laender):
        z = con.execute("SELECT name FROM ferien WHERE land = ? AND art = 'ferien' AND start <= ? AND ende >= ?",
                        (land, tag.isoformat(), tag.isoformat())).fetchone()
        if z is not None:
            return jsonify({"name": z["name"], "land": land})
    return jsonify(None)


"""Externe Kalender (iCal-Link oder .ics-Datei) und MüllALARM.

ZWECK:          Kalender-Quellen verwalten (Link, Datei-Upload, aktualisieren, löschen), externe Termine
                für FamilyOS aufbereiten (Doppelte filtern), Müll-Abfuhren erkennen (Tonnenart) und die
                Vorabend-Erinnerung berechnen.
VERANTWORTUNG:  Links werden mit dem bestehenden Abgleich (kalender_sync.sync_quelle) geladen – gleiche
                Regeln für Serien, Zeitzonen und webcal://. Hochgeladene Dateien liegen unter
                daten/ics/<geheimer-name>.ics und sind über /api/v1/ics/<token>.ics abrufbar, damit auch
                der bestehende 30-Minuten-Abgleich sie aktualisiert (ohne Änderung am alten Code).
ZUSAMMENSPIEL:  Hängt an bp aus api.py; nutzt verwaltung.verwalter. Tonnen-Zuordnung: Tabelle muell_tonnen.
GRUNDREGELN:    3 (Löschen nur mit Verwaltungsrecht, Sicherheitsabfrage in der Oberfläche), 5 (Protokoll),
                7 (Tonnen, Erinnerungszeit, Adresse in der Datenbank).
"""

import re
import secrets
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

from flask import current_app, jsonify, request, send_file

from .api import _con, _daten, _einstellung, _eltern_ids, _protokoll, _push_an, angemeldet, bp
from .regeln import RegelVerstoss
from .verwaltung import verwalter

ARTEN = ("kalender", "muell")
MAX_DATEI = 2 * 1024 * 1024
_TOKEN = re.compile(r"^[A-Za-z0-9_-]{20,64}$")


def _ics_ordner():
    return Path.home() / "familie" / "daten" / "ics"


def _sync():
    """Der bestehende Abgleich der App (liegt neben app.py)."""
    if "kalender_sync" not in sys.modules:
        sys.path.insert(0, current_app.root_path)
    import kalender_sync  # noqa: E402
    return kalender_sync


def _quelle_json(z):
    return {"id": z["id"], "name": z["name"], "art": z["art"], "person_id": z["person_id"],
            "ist_datei": bool(z["datei_token"]), "url": None if z["datei_token"] else z["url"],
            "letzte_aktualisierung": z["letzte_aktualisierung"], "fehler": z["fehler"], "anzahl": z["anzahl"]}


def _felder(d):
    name = str(d.get("name", "")).strip()[:60]
    if not name:
        raise RegelVerstoss(400, "Bitte einen Namen angeben.")
    art = d.get("art", "kalender")
    if art not in ARTEN:
        raise RegelVerstoss(400, "Art: kalender oder muell.")
    person = d.get("person_id")
    person = None if person in (None, "", "null") else int(person)
    return name, art, person


@bp.get("/kalender-quellen")
@angemeldet
@verwalter
def quellen_liste():
    con = _con()
    return jsonify([_quelle_json(z) for z in con.execute("SELECT * FROM kalender_quellen ORDER BY art, name")])


def _neu_und_laden(con, name, url, art, person, token=None):
    cur = con.execute("INSERT INTO kalender_quellen (name, url, person_id, art, datei_token) VALUES (?, ?, ?, ?, ?)",
                      (name, url, person, art, token))
    con.commit()
    qid = cur.lastrowid
    meldung = laden(con, qid)
    _protokoll("hat Kalender eingebunden", None, f"{name} ({'Müll' if art == 'muell' else 'Kalender'})")
    z = con.execute("SELECT * FROM kalender_quellen WHERE id = ?", (qid,)).fetchone()
    return jsonify({"quelle": _quelle_json(z), "meldung": meldung}), 201


def laden(con, qid):
    """Lädt eine Quelle neu: Links über den bestehenden Abgleich, Dateien direkt vom Datenträger."""
    z = con.execute("SELECT * FROM kalender_quellen WHERE id = ?", (qid,)).fetchone()
    if z is None:
        raise RegelVerstoss(404, "Kalender nicht gefunden.")
    if z["datei_token"]:
        return datei_einlesen(con, z)
    return _sync().sync_quelle(qid)


def datei_einlesen(con, z):
    """Liest eine hochgeladene .ics-Datei mit derselben Logik wie kalender_sync.sync_quelle ein.

    Warum nicht über HTTP: Die Testumgebung hat nur einen Arbeitsprozess – eine Anfrage an sich selbst
    würde sich gegenseitig blockieren. Der Test `test_datei_und_link_gleich` hält beide Wege gleich.
    """
    import icalendar
    import recurring_ical_events
    sync = _sync()
    pfad = _ics_ordner() / f"{z['datei_token']}.ics"
    try:
        cal = icalendar.Calendar.from_ical(pfad.read_bytes())
        von = date.today() - timedelta(days=7)
        bis = date.today() + timedelta(days=270)
        zeilen = []
        for ev in recurring_ical_events.of(cal).between(von, bis):
            titel = str(ev.get("SUMMARY", "(ohne Titel)"))
            ort = str(ev.get("LOCATION", ""))
            start, ganz = sync.lokal(ev.decoded("DTSTART"))
            if "DTEND" in ev:
                ende, _ = sync.lokal(ev.decoded("DTEND"))
            elif ganz:
                ende = start + timedelta(days=1)
            else:
                ende = start
            if ganz:
                letzter, tag, n = max(start, ende - timedelta(days=1)), start, 0
                while tag <= letzter and n < 14:
                    zeilen.append((z["id"], titel, ort, tag.strftime("%Y-%m-%dT00:00"), tag.strftime("%Y-%m-%dT23:59"), 1))
                    tag += timedelta(days=1)
                    n += 1
            else:
                zeilen.append((z["id"], titel, ort, start.strftime("%Y-%m-%dT%H:%M"),
                               max(ende, start).strftime("%Y-%m-%dT%H:%M"), 0))
        con.execute("DELETE FROM externe_termine WHERE quelle_id = ?", (z["id"],))
        con.executemany("INSERT INTO externe_termine (quelle_id, titel, ort, start, ende, ganztaegig) "
                        "VALUES (?, ?, ?, ?, ?, ?)", zeilen)
        con.execute("UPDATE kalender_quellen SET letzte_aktualisierung = datetime('now','localtime'), "
                    "fehler = NULL, anzahl = ? WHERE id = ?", (len(zeilen), z["id"]))
        con.commit()
        return f"{z['name']}: {len(zeilen)} Termine geladen."
    except Exception as e:  # Datei kaputt: Fehler an der Quelle vermerken, nicht abstürzen
        con.execute("UPDATE kalender_quellen SET fehler = ? WHERE id = ?", (str(e)[:200], z["id"]))
        con.commit()
        return f"{z['name']}: Fehler beim Lesen ({str(e)[:120]})"


@bp.post("/kalender-quellen")
@angemeldet
@verwalter
def quelle_link():
    d = _daten()
    name, art, person = _felder(d)
    url = str(d.get("url", "")).strip()
    if not url.lower().startswith(("http://", "https://", "webcal://")):
        raise RegelVerstoss(400, "Bitte einen gültigen Link (https:// oder webcal://) eingeben.")
    return _neu_und_laden(_con(), name, url, art, person)


@bp.post("/kalender-quellen/datei")
@angemeldet
@verwalter
def quelle_datei():
    """.ics-Datei hochladen (z. B. MüllALARM-Export). Höchstens 2 MB, muss ein Kalender sein."""
    name, art, person = _felder(request.form)
    datei = request.files.get("datei")
    if datei is None:
        raise RegelVerstoss(400, "Bitte eine .ics-Datei auswählen.")
    inhalt = datei.read(MAX_DATEI + 1)
    if len(inhalt) > MAX_DATEI:
        raise RegelVerstoss(400, "Die Datei ist größer als 2 MB.")
    if b"BEGIN:VCALENDAR" not in inhalt[:2000]:
        raise RegelVerstoss(400, "Das ist keine Kalender-Datei (.ics).")
    token = secrets.token_urlsafe(24)
    ordner = _ics_ordner()
    ordner.mkdir(parents=True, exist_ok=True)
    (ordner / f"{token}.ics").write_bytes(inhalt)
    con = _con()
    adresse = _einstellung(con, "familyos_adresse", "http://127.0.0.1:8000").rstrip("/")
    return _neu_und_laden(con, name, f"{adresse}/api/v1/ics/{token}.ics", art, person, token)


@bp.get("/ics/<token>.ics")
def ics_datei(token):
    """Hochgeladene Datei für den bestehenden Abgleich. Der Name ist ein langes Geheimnis."""
    if not _TOKEN.match(token):
        raise RegelVerstoss(404, "Nicht gefunden.")
    pfad = _ics_ordner() / f"{token}.ics"
    if not pfad.is_file():
        raise RegelVerstoss(404, "Nicht gefunden.")
    return send_file(pfad, mimetype="text/calendar")


@bp.post("/kalender-quellen/<int:qid>/aktualisieren")
@angemeldet
@verwalter
def quelle_aktualisieren(qid):
    con = _con()
    meldung = laden(con, qid)
    z = con.execute("SELECT * FROM kalender_quellen WHERE id = ?", (qid,)).fetchone()
    return jsonify({"quelle": _quelle_json(z), "meldung": meldung})


@bp.delete("/kalender-quellen/<int:qid>")
@angemeldet
@verwalter
def quelle_loeschen(qid):
    con = _con()
    z = con.execute("SELECT * FROM kalender_quellen WHERE id = ?", (qid,)).fetchone()
    if z is None:
        raise RegelVerstoss(404, "Kalender nicht gefunden.")
    con.execute("DELETE FROM externe_termine WHERE quelle_id = ?", (qid,))
    con.execute("DELETE FROM kalender_quellen WHERE id = ?", (qid,))
    con.commit()
    if z["datei_token"]:
        (_ics_ordner() / f"{z['datei_token']}.ics").unlink(missing_ok=True)
    _protokoll("hat Kalender entfernt", None, z["name"])
    return jsonify({"ok": True})


# ---------------------------------------------------------------------------
# MüllALARM
# ---------------------------------------------------------------------------

def tonnen(con):
    return [dict(z) for z in con.execute("SELECT * FROM muell_tonnen ORDER BY reihenfolge, id")]


def tonne_fuer(titel, liste):
    """Erkennt die Tonnenart am Titel (z. B. „Gelber Sack“ → Gelbe Tonne). None = unbekannt."""
    t = titel.lower()
    for eintrag in liste:
        if any(m and m in t for m in eintrag["muster"].split("|")):
            return {"tonne": eintrag["tonne"], "farbe": eintrag["farbe"], "emoji": eintrag["emoji"]}
    return None


def naechste_abfuhren(con, ab=None, tage=14):
    ab = ab or date.today()
    liste = tonnen(con)
    ergebnis = []
    for z in con.execute(
            "SELECT e.titel, e.start FROM externe_termine e JOIN kalender_quellen q ON q.id = e.quelle_id "
            "WHERE q.art = 'muell' AND substr(e.start,1,10) >= ? AND substr(e.start,1,10) <= ? ORDER BY e.start",
            (ab.isoformat(), (ab + timedelta(days=tage)).isoformat())):
        t = tonne_fuer(z["titel"], liste) or {"tonne": z["titel"], "farbe": "#78909c", "emoji": "🗑️"}
        ergebnis.append({"datum": z["start"][:10], "titel": z["titel"], **t})
    return ergebnis


@bp.get("/muell/naechste")
def muell_naechste():
    """Nächste Abfuhren (öffentlich wie der Kalender am Wandbildschirm)."""
    return jsonify(naechste_abfuhren(_con()))


def vorabend_erinnern(con, jetzt=None, senden=None):
    """Erinnert am Vorabend (Einstellung muell_erinnerung_uhrzeit) einmal pro Abfuhrtag.

    Gedacht für einen Zeitgeber (jede Minute). Rückgabe: Liste der verschickten Texte.
    """
    jetzt = jetzt or datetime.now()
    uhr = _einstellung(con, "muell_erinnerung_uhrzeit", "18:00")
    if jetzt.strftime("%H:%M") < uhr:
        return []
    morgen = (jetzt.date() + timedelta(days=1)).isoformat()
    abfuhren = [a for a in naechste_abfuhren(con, jetzt.date() + timedelta(days=1), 0) if a["datum"] == morgen]
    if not abfuhren:
        return []
    schluessel = f"muell-{morgen}"
    if con.execute("SELECT 1 FROM ntfy_gesendet WHERE schluessel = ?", (schluessel,)).fetchone():
        return []
    namen = " + ".join(dict.fromkeys(f"{a['emoji']} {a['tonne']}" for a in abfuhren))
    text = f"Bitte heute Abend rausstellen: {namen}"
    (senden or (lambda t, x: _push_an(_eltern_ids(con), t, x)))("🗑️ Morgen ist Abfuhr", text)
    con.execute("INSERT INTO ntfy_gesendet (schluessel) VALUES (?)", (schluessel,))
    con.commit()
    return [text]

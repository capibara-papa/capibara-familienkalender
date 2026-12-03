"""Schule (E1–E3): Stundenplan je Kind, Hausaufgaben, Packliste mit Abhak-Check.

ZWECK:          Fester Stundenplan je Kind (Fächer mit Emoji/Farbe), Hausaufgaben-Übersicht, und die Packliste
                für einen Tag – zusammengesetzt aus „Heute mitnehmen“ der alten App (je Wochentag), den Fächern des
                Stundenplans (z. B. Sport → Sportzeug) und Terminen des Kindes, die eine Packregel treffen
                (z. B. „Schwimmen“ → Badesachen) – auch aus dem eingebundenen WebUntis-Kalender.
VERANTWORTUNG:  Lesen der Packliste und Abhaken gehen ohne Anmeldung (wie bisher am Wandbildschirm: Kinder haken
                morgens ab). Stundenplan/Fächer/Regeln nur mit 'schule_verwalten'; Hausaufgaben: Kinder nur eigene.
ZUSAMMENSPIEL:  Hängt an bp aus api.py; nutzt api._tage (Serien wie die alte App) und die Tabellen aus
                migration._version_6 sowie mitnehmen/mitnehmen_haken (alte App).
GRUNDREGELN:    1 (Modul „schule“), 5 (Protokoll bei Änderungen am Stundenplan), 7 (Rechte, Regeln, Zeiten in der DB).
"""

import re
from datetime import date, datetime, timedelta

from flask import g, jsonify, request

from . import regeln
from .api import _con, _daten, _einstellung, _protokoll, _tage, _termin_personen, angemeldet, bp
from .regeln import RegelVerstoss


def _modul(con):
    z = con.execute("SELECT aktiv FROM module WHERE schluessel = 'schule'").fetchone()
    if z is not None and not z["aktiv"]:
        raise RegelVerstoss(403, "Das Modul „Schule“ ist ausgeschaltet.")


def _recht(con, recht, text="Dafür fehlt dir das Recht."):
    if not regeln.darf(con, g.ich, recht):
        raise RegelVerstoss(403, text)


def _datum(text, standard):
    if not text:
        return standard
    try:
        return date.fromisoformat(str(text)[:10])
    except ValueError:
        raise RegelVerstoss(400, "Ungültiges Datum.")


def _person(con, pid):
    try:
        z = con.execute("SELECT * FROM personen WHERE id = ?", (int(pid),)).fetchone()
    except (TypeError, ValueError):
        z = None
    if z is None:
        raise RegelVerstoss(404, "Person nicht gefunden.")
    return z


def _zeiten(con):
    zeiten = []
    for i, teil in enumerate((_einstellung(con, "schul_zeiten", "") or "").split(";"), start=1):
        if re.fullmatch(r"\d\d:\d\d-\d\d:\d\d", teil.strip()):
            von, bis = teil.strip().split("-")
            zeiten.append({"stunde": i, "von": von, "bis": bis})
    return zeiten


def _fach_json(z):
    return {"id": z["id"], "name": z["name"], "emoji": z["emoji"], "farbe": z["farbe"],
            "packen": [t.strip() for t in (z["packen"] or "").splitlines() if t.strip()]}


# ---------------------------------------------------------------------------
# Fächer und Stundenplan (E1)
# ---------------------------------------------------------------------------

@bp.get("/schule/faecher")
@angemeldet
def faecher():
    con = _con()
    _modul(con)
    return jsonify([_fach_json(z) for z in con.execute("SELECT * FROM schul_faecher ORDER BY name COLLATE NOCASE")])


@bp.post("/schule/faecher")
@angemeldet
def fach_speichern():
    con = _con()
    _modul(con)
    _recht(con, "schule_verwalten", "Nur Eltern pflegen die Fächer.")
    d = _daten()
    name = str(d.get("name", "")).strip()[:30]
    if not name:
        raise RegelVerstoss(400, "Bitte einen Namen angeben.")
    farbe = str(d.get("farbe") or "#607D8B")
    if not re.fullmatch(r"#[0-9A-Fa-f]{6}", farbe):
        raise RegelVerstoss(400, "Farbe als #RRGGBB.")
    packen = "\n".join(str(t).strip()[:40] for t in (d.get("packen") or []) if str(t).strip())
    werte = (name, str(d.get("emoji") or "📚")[:8], farbe, packen)
    if d.get("id"):
        con.execute("UPDATE schul_faecher SET name = ?, emoji = ?, farbe = ?, packen = ? WHERE id = ?",
                    werte + (int(d["id"]),))
        fid = int(d["id"])
    else:
        fid = con.execute("INSERT INTO schul_faecher (name, emoji, farbe, packen) VALUES (?, ?, ?, ?)", werte).lastrowid
    con.commit()
    return jsonify(_fach_json(con.execute("SELECT * FROM schul_faecher WHERE id = ?", (fid,)).fetchone()))


@bp.get("/schule/stundenplan/<int:pid>")
@angemeldet
def stundenplan(pid):
    con = _con()
    _modul(con)
    _person(con, pid)
    eintraege = [{"wochentag": z["wochentag"], "stunde": z["stunde"], "fach_id": z["fach_id"], "raum": z["raum"] or ""}
                 for z in con.execute("SELECT * FROM stundenplan WHERE person_id = ? ORDER BY wochentag, stunde", (pid,))]
    return jsonify({"zeiten": _zeiten(con), "eintraege": eintraege})


@bp.put("/schule/stundenplan/<int:pid>/<int:wochentag>/<int:stunde>")
@angemeldet
def stunde_setzen(pid, wochentag, stunde):
    """Eine Stunde setzen ({fach_id, raum}) oder mit {fach_id: null} leeren."""
    con = _con()
    _modul(con)
    _recht(con, "schule_verwalten", "Nur Eltern ändern den Stundenplan.")
    p = _person(con, pid)
    if not (0 <= wochentag <= 6 and 1 <= stunde <= 12):
        raise RegelVerstoss(400, "Wochentag 0–6, Stunde 1–12.")
    d = _daten()
    fid = d.get("fach_id")
    if fid in (None, ""):
        con.execute("DELETE FROM stundenplan WHERE person_id = ? AND wochentag = ? AND stunde = ?",
                    (pid, wochentag, stunde))
        neu = "frei"
    else:
        fach = con.execute("SELECT name FROM schul_faecher WHERE id = ?", (int(fid),)).fetchone()
        if fach is None:
            raise RegelVerstoss(404, "Fach nicht gefunden.")
        con.execute("INSERT OR REPLACE INTO stundenplan VALUES (?, ?, ?, ?, ?)",
                    (pid, wochentag, stunde, int(fid), str(d.get("raum") or "")[:12]))
        neu = fach["name"]
    con.commit()
    _protokoll("stundenplan_geaendert", pid, f"{['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So'][wochentag]} {stunde}.",
               neu=f"{p['name']}: {neu}")
    return jsonify({"ok": True})


# ---------------------------------------------------------------------------
# Hausaufgaben (E2)
# ---------------------------------------------------------------------------

def _hausaufgabe_json(z):
    return {"id": z["id"], "person_id": z["person_id"], "fach_id": z["fach_id"], "fach": z["fname"],
            "emoji": z["femoji"] or "📝", "farbe": z["ffarbe"], "text": z["text"], "faellig": z["faellig"],
            "erledigt": z["erledigt_am"] is not None}


def _hausaufgabe_erlaubt(con, pid):
    """Kinder nur eigene; wer 'schule_verwalten' hat (Eltern), für alle."""
    _recht(con, "hausaufgaben_bearbeiten")
    if int(pid) != g.ich["id"] and not regeln.darf(con, g.ich, "schule_verwalten"):
        raise RegelVerstoss(403, "Nur eigene Hausaufgaben.")


@bp.get("/schule/hausaufgaben")
@angemeldet
def hausaufgaben():
    """Offene + die der letzten 7 Tage; Kinder sehen nur die eigenen."""
    con = _con()
    _modul(con)
    pid = request.args.get("person_id")
    if not regeln.darf(con, g.ich, "schule_verwalten"):
        pid = g.ich["id"]
    sql = ("SELECT h.*, f.name AS fname, f.emoji AS femoji, f.farbe AS ffarbe FROM hausaufgaben h "
           "LEFT JOIN schul_faecher f ON f.id = h.fach_id WHERE (h.erledigt_am IS NULL OR h.faellig >= ?)")
    args = [(date.today() - timedelta(days=7)).isoformat()]
    if pid:
        sql += " AND h.person_id = ?"
        args.append(int(pid))
    return jsonify([_hausaufgabe_json(z) for z in con.execute(sql + " ORDER BY h.erledigt_am IS NOT NULL, h.faellig, h.id",
                                                              args)])


@bp.post("/schule/hausaufgaben")
@angemeldet
def hausaufgabe_neu():
    con = _con()
    _modul(con)
    d = _daten()
    pid = d.get("person_id") or g.ich["id"]
    _person(con, pid)
    _hausaufgabe_erlaubt(con, pid)
    text = str(d.get("text", "")).strip()[:200]
    if not text:
        raise RegelVerstoss(400, "Was ist zu tun?")
    faellig = _datum(d.get("faellig"), date.today() + timedelta(days=1))
    if faellig < date.today():
        raise RegelVerstoss(403, "Fällig kann nicht in der Vergangenheit liegen (Grundregel 4).")
    fid = d.get("fach_id")
    hid = con.execute("INSERT INTO hausaufgaben (person_id, fach_id, text, faellig) VALUES (?, ?, ?, ?)",
                      (int(pid), int(fid) if fid else None, text, faellig.isoformat())).lastrowid
    con.commit()
    return jsonify({"id": hid})


@bp.post("/schule/hausaufgaben/<int:hid>/erledigt")
@angemeldet
def hausaufgabe_erledigt(hid):
    con = _con()
    _modul(con)
    z = con.execute("SELECT * FROM hausaufgaben WHERE id = ?", (hid,)).fetchone()
    if z is None:
        raise RegelVerstoss(404, "Hausaufgabe nicht gefunden.")
    _hausaufgabe_erlaubt(con, z["person_id"])
    neu = None if z["erledigt_am"] else datetime.now().isoformat(timespec="minutes")
    con.execute("UPDATE hausaufgaben SET erledigt_am = ? WHERE id = ?", (neu, hid))
    con.commit()
    return jsonify({"erledigt": neu is not None})


@bp.delete("/schule/hausaufgaben/<int:hid>")
@angemeldet
def hausaufgabe_loeschen(hid):
    con = _con()
    _modul(con)
    z = con.execute("SELECT * FROM hausaufgaben WHERE id = ?", (hid,)).fetchone()
    if z is None:
        raise RegelVerstoss(404, "Hausaufgabe nicht gefunden.")
    _hausaufgabe_erlaubt(con, z["person_id"])
    con.execute("DELETE FROM hausaufgaben WHERE id = ?", (hid,))
    con.commit()
    return jsonify({"ok": True})


# ---------------------------------------------------------------------------
# Packliste (E3)
# ---------------------------------------------------------------------------

def _termine_am(con, tag):
    """(titel, personen_ids|None) aller eigenen Termine an einem Tag + externe Termine mit Person (WebUntis)."""
    std_land = _einstellung(con, "ferien_land", "DE-NW")
    liste = []
    for t in con.execute("SELECT t.*, p.ferien_land AS pland FROM termine t LEFT JOIN personen p ON p.id = t.person_id "
                         "WHERE substr(t.start,1,10) <= ? AND "
                         "(substr(t.ende,1,10) >= ? OR length(coalesce(t.wiederholung,'')) > 0)",
                         (tag.isoformat(), tag.isoformat())).fetchall():
        if tag not in _tage(con, t, tag, tag, std_land):
            continue
        a = con.execute("SELECT art FROM termin_ausnahmen WHERE termin_id = ? AND datum = ?",
                        (t["id"], tag.isoformat())).fetchone()
        if a is not None and a["art"] == "entfaellt":
            continue
        liste.append((t["titel"], _termin_personen(con, t)))
    if con.execute("SELECT 1 FROM sqlite_master WHERE name = 'externe_termine'").fetchone():
        for z in con.execute("SELECT e.titel, q.person_id FROM externe_termine e JOIN kalender_quellen q "
                             "ON q.id = e.quelle_id WHERE q.person_id IS NOT NULL AND substr(e.start,1,10) = ?",
                             (tag.isoformat(),)):
            liste.append((z["titel"], [z["person_id"]]))
    return liste


def packliste_fuer(con, tag):
    """Packliste je Person für einen Tag: [{person_id, name, emoji, farbe, dinge: [{text, grund, quelle, id, erledigt}]}]."""
    wt = tag.weekday()
    personen = {}

    def ding(p, text, grund, quelle, eintrag_id=None):
        eintrag = personen.setdefault(p["id"], {"person_id": p["id"], "name": p["name"], "emoji": p["emoji"],
                                                "farbe": p["farbe"], "dinge": []})
        if any(d["text"].lower() == text.lower() for d in eintrag["dinge"]):
            return  # gleiches Ding nur einmal (z. B. Trinkflasche aus Sport und Training)
        eintrag["dinge"].append({"text": text, "grund": grund, "quelle": quelle, "id": eintrag_id, "erledigt": False})

    alle = {z["id"]: z for z in con.execute("SELECT * FROM personen WHERE coalesce(archiviert, 0) = 0 ORDER BY id")}
    # 1. „Heute mitnehmen“ der alten App (je Wochentag)
    for z in con.execute("SELECT * FROM mitnehmen ORDER BY id"):
        if str(wt) in z["tage"].split(",") and z["person_id"] in alle:
            ding(alle[z["person_id"]], z["text"], "jede Woche", "mitnehmen", z["id"])
    # 2. Fächer des Stundenplans
    for z in con.execute("SELECT s.person_id, f.name, f.packen FROM stundenplan s JOIN schul_faecher f "
                         "ON f.id = s.fach_id WHERE s.wochentag = ? ORDER BY s.stunde", (wt,)):
        for t in (z["packen"] or "").splitlines():
            if t.strip() and z["person_id"] in alle:
                ding(alle[z["person_id"]], t.strip(), z["name"], "fach")
    # 3. Termine, die eine Packregel treffen (eigene + WebUntis/Verein mit Person)
    regeln_ = con.execute("SELECT muster, dinge FROM pack_regeln").fetchall()
    for titel, ids in _termine_am(con, tag):
        for r in regeln_:
            try:
                passt = re.search(r["muster"], titel.lower())
            except re.error:
                continue
            if passt:
                for pid in (ids if ids is not None else [p for p, z in alle.items() if z["rolle"] == "kind"]):
                    if pid in alle:
                        for t in r["dinge"].splitlines():
                            if t.strip():
                                ding(alle[pid], t.strip(), titel, "termin")
    # Haken setzen
    for e in personen.values():
        for d in e["dinge"]:
            if d["quelle"] == "mitnehmen":
                d["erledigt"] = con.execute("SELECT 1 FROM mitnehmen_haken WHERE eintrag_id = ? AND datum = ?",
                                            (d["id"], tag.isoformat())).fetchone() is not None
            else:
                d["erledigt"] = con.execute("SELECT 1 FROM pack_haken WHERE person_id = ? AND datum = ? AND text = ?",
                                            (e["person_id"], tag.isoformat(), d["text"])).fetchone() is not None
    return sorted(personen.values(), key=lambda e: e["person_id"])


@bp.get("/schule/packliste")
def packliste():
    """Ohne Anmeldung lesbar (Wandbildschirm). Standard: heute; ab 14 Uhr morgen (abends packen)."""
    con = _con()
    _modul(con)
    jetzt = datetime.now()
    standard = jetzt.date() + timedelta(days=1 if jetzt.hour >= 14 else 0)
    tag = _datum(request.args.get("datum"), standard)
    return jsonify({"datum": tag.isoformat(), "personen": packliste_fuer(con, tag)})


@bp.post("/schule/packliste/haken")
def packliste_haken():
    """Abhaken ohne Anmeldung – wie bisher „Heute mitnehmen“ am Wandbildschirm (CSRF-Kopfzeile nötig)."""
    con = _con()
    _modul(con)
    d = _daten()
    tag = _datum(d.get("datum"), date.today())
    if tag < date.today() - timedelta(days=1):
        raise RegelVerstoss(403, "Vergangene Tage sind geschützt (Grundregel 4).")
    p = _person(con, d.get("person_id"))
    text = str(d.get("text", "")).strip()
    eintrag = next((x for e in packliste_fuer(con, tag) if e["person_id"] == p["id"]
                    for x in e["dinge"] if x["text"].lower() == text.lower()), None)
    if eintrag is None:
        raise RegelVerstoss(404, "Steht nicht auf der Packliste.")
    an = not eintrag["erledigt"]
    if eintrag["quelle"] == "mitnehmen":
        if an:
            con.execute("INSERT OR IGNORE INTO mitnehmen_haken VALUES (?, ?)", (eintrag["id"], tag.isoformat()))
        else:
            con.execute("DELETE FROM mitnehmen_haken WHERE eintrag_id = ? AND datum = ?", (eintrag["id"], tag.isoformat()))
    elif an:
        con.execute("INSERT OR IGNORE INTO pack_haken VALUES (?, ?, ?)", (p["id"], tag.isoformat(), eintrag["text"]))
    else:
        con.execute("DELETE FROM pack_haken WHERE person_id = ? AND datum = ? AND text = ?",
                    (p["id"], tag.isoformat(), eintrag["text"]))
    con.execute("DELETE FROM pack_haken WHERE datum < date('now', '-14 days')")
    con.commit()
    return jsonify({"erledigt": an})


@bp.get("/schule/packregeln")
@angemeldet
def packregeln():
    con = _con()
    _modul(con)
    return jsonify([{"id": z["id"], "muster": z["muster"], "dinge": z["dinge"].splitlines()}
                    for z in con.execute("SELECT * FROM pack_regeln ORDER BY id")])


@bp.post("/schule/packregeln")
@angemeldet
def packregel_neu():
    con = _con()
    _modul(con)
    _recht(con, "schule_verwalten", "Nur Eltern pflegen die Packregeln.")
    d = _daten()
    stichwort = str(d.get("stichwort", "")).strip().lower()[:40]
    dinge = [str(t).strip()[:40] for t in (d.get("dinge") or []) if str(t).strip()]
    if not stichwort or not dinge:
        raise RegelVerstoss(400, "Bitte ein Stichwort und mindestens ein Ding angeben.")
    rid = con.execute("INSERT INTO pack_regeln (muster, dinge) VALUES (?, ?)",
                      (re.escape(stichwort), "\n".join(dinge))).lastrowid
    con.commit()
    return jsonify({"id": rid})


@bp.delete("/schule/packregeln/<int:rid>")
@angemeldet
def packregel_weg(rid):
    con = _con()
    _modul(con)
    _recht(con, "schule_verwalten", "Nur Eltern pflegen die Packregeln.")
    con.execute("DELETE FROM pack_regeln WHERE id = ?", (rid,))
    con.commit()
    return jsonify({"ok": True})

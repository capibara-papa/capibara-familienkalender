"""
bereich_lernplan.py – 📚 Lernplan vor Klassenarbeiten und Tests (29.11.2026; Recherche „andere Kalender“, Platz 1:
Vorbild Lern-Apps wie Shovel/MyStudyLife – „der größte Mehrwert für Kinder mit 12/13“).

WAS:     Findet in den WebUntis-Einträgen der Kinder angekündigte Tests und Arbeiten – z. B. „⚠️ Für morgen: Spanisch:
         Vokabeln … (Vokabeltest am 3.12.)“ oder Einträge mit 📝 – und verteilt Lern-Häppchen (je ~20 Minuten) auf die
         Tage davor: 3 für einen Test, 4 für eine Arbeit/Klausur. Jedes erledigte Häppchen bringt +5 Punkte.
AMPEL:   🟢 im Plan · 🟡 ein Häppchen im Rückstand · 🔴 zwei oder mehr im Rückstand oder Test morgen und noch etwas offen.
WO:      Seite /lernplan (Kinder sehen ihren, Eltern alle), oben am Gesicht der Wochenansicht „📚 2 heute“.
REGELN:  Ein einmal erstellter Plan bleibt stehen (nichts springt herum). Ist es knapp, gibt es weniger Häppchen,
         höchstens eins pro Tag. Abhaken wie bei den Hausaufgaben: nur angemeldet, Kinder nur ihre eigenen.
"""
import re as _re
import sqlite3
import time as _time
from datetime import date as _date
from datetime import timedelta as _td

import app as A
import db
from flask import abort, jsonify, render_template, request
from flask_login import current_user, login_required

PUNKTE = 5
MINUTEN = 20
VORLAUF_TAGE = 21   # so weit voraus wird nach Tests gesucht
_TEST = _re.compile(r"\b(vokabeltest|test|lzk|klassenarbeit|klausur|arbeit|kurzarbeit|lernkontrolle|leistungskontrolle)\b", _re.I)
_GROSS = _re.compile(r"\b(klassenarbeit|klausur|arbeit)\b", _re.I)
_DATUM = _re.compile(r"\b(?:am\s+)?(\d{1,2})\.\s?(\d{1,2})\.?(?:\s?(\d{2,4}))?")
_PUFFER = {}


def _tabelle(con):
    con.execute("CREATE TABLE IF NOT EXISTS lernplan (id INTEGER PRIMARY KEY AUTOINCREMENT, person_id INTEGER NOT NULL, "
                "test_key TEXT NOT NULL, fach TEXT NOT NULL, art TEXT NOT NULL, test_datum TEXT NOT NULL, tag TEXT NOT NULL, "
                "nr INTEGER NOT NULL, anzahl INTEGER NOT NULL, erledigt INTEGER NOT NULL DEFAULT 0, erledigt_am TEXT)")
    con.execute("CREATE INDEX IF NOT EXISTS lernplan_person ON lernplan (person_id, tag)")
    # 29.11.2026 (Punkte aus/an): wie viele Punkte dieses Häppchen gerade gutgeschrieben hat. NULL = von vor dieser
    # Spalte: erledigt ⇒ PUNKTE. So zieht Zurücknehmen nie Punkte ab, die es (bei Punkte AUS) nie gab.
    _spalte(con, "punkte_gebucht", "INTEGER")
    # 01.12.2026 (Idee #11, Papa: „Lernplan planbar – Text dazu, Zeiten verändern, wie lange und wann man lernt“):
    # uhrzeit „HH:MM“ (leer = egal), minuten (leer = MINUTEN), notiz „was lernen“, extra = vom Kind nachträglich angelegt
    # (gibt KEINE Punkte – Gate 1: kein Punkte-Farmen), eigen = Test von Hand eingetragen (nicht aus WebUntis)
    for name, typ in (("uhrzeit", "TEXT"), ("minuten", "INTEGER"), ("notiz", "TEXT"), ("extra", "INTEGER"), ("eigen", "INTEGER")):
        _spalte(con, name, typ)


def _spalte(con, name, typ):
    """Spalte einmal anlegen – robust gegen zwei gleichzeitige Arbeiter und kurz gesperrte Datenbank."""
    for versuch in range(3):
        if name in {z[1] for z in con.execute("PRAGMA table_info(lernplan)")}:
            return
        try:
            con.execute(f"ALTER TABLE lernplan ADD COLUMN {name} {typ}")
            return
        except sqlite3.OperationalError as f:
            if "duplicate column" in str(f):
                return   # zwei Arbeiter gleichzeitig: der andere war schneller
            if versuch == 2:
                raise   # z. B. dauerhaft gesperrt: sauber melden statt später still an der fehlenden Spalte scheitern
            _time.sleep(0.5)   # kurz gesperrt (anderer Schreiber) → erneut versuchen


def test_erkennen(titel, start, heute=None):
    """Aus einem WebUntis-Eintrag einen Test lesen → {fach, art, datum} oder None. Reine Textauswertung (gut prüfbar)."""
    heute = heute or _date.today()
    t = (titel or "").strip()
    try:
        tag = _date.fromisoformat((start or "")[:10])
    except ValueError:
        return None
    if t.startswith("📝"):   # Prüfung direkt aus WebUntis
        rest = t.lstrip("📝").strip()
        fach = rest.split("·")[0].split(":")[0].strip() or "Arbeit"
        return {"fach": fach[:40], "art": "Arbeit", "datum": tag}
    from bereich_kalender import HA_ANFANG
    if not t.startswith(HA_ANFANG):
        return None
    rest = t[len(HA_ANFANG):].strip()
    m = _TEST.search(rest)
    if not m:
        return None
    fach = rest.split(":")[0].strip()[:40] or "Test"
    datum = tag + _td(days=1)   # „für morgen“
    d = _DATUM.search(rest[m.start():]) or _DATUM.search(rest)
    if d:
        try:
            jahr = int(d.group(3)) if d.group(3) else heute.year
            jahr = jahr + 2000 if jahr < 100 else jahr
            x = _date(jahr, int(d.group(2)), int(d.group(1)))
            if not d.group(3) and x < heute - _td(days=60):
                x = x.replace(year=x.year + 1)
            datum = x
        except ValueError:
            pass
    art = "Arbeit" if _GROSS.search(rest) and "arbeitsblatt" not in rest.lower() else ("Vokabeltest" if "vokabel" in rest.lower() else "Test")
    return {"fach": fach, "art": art, "datum": datum}


def plan_tage(test_datum, art, heute):
    """Tage für die Häppchen: 3 (Test) bzw. 4 (Arbeit) Tage direkt davor, nie in der Vergangenheit, höchstens 1 pro Tag."""
    wunsch = 4 if art == "Arbeit" else 3
    tage = [test_datum - _td(days=i) for i in range(wunsch, 0, -1)]
    return [t for t in tage if t >= heute]


def _tests(con, pid, heute):
    raus = {}
    for e in con.execute("SELECT e.titel, e.start, e.quelle_id FROM externe_termine e JOIN kalender_quellen q ON q.id = e.quelle_id "
                         "WHERE q.person_id = ? AND q.url LIKE 'webuntis://%' AND substr(e.start,1,10) BETWEEN ? AND ?",
                         (pid, (heute - _td(days=7)).isoformat(), (heute + _td(days=VORLAUF_TAGE)).isoformat())):
        t = test_erkennen(e["titel"], e["start"], heute)
        if t and t["datum"] > heute:
            key = f"{pid}|{t['fach'].lower()}|{t['datum'].isoformat()}"
            raus.setdefault(key, t)
    return raus


def plan_auffrischen(con, pid, heute=None):
    """Neue Tests bekommen ihren Plan (einmal). Bestehende Pläne bleiben unverändert."""
    heute = heute or _date.today()
    _tabelle(con)
    da = {z[0] for z in con.execute("SELECT DISTINCT test_key FROM lernplan WHERE person_id = ?", (pid,))}
    neu = 0
    for key, t in _tests(con, pid, heute).items():
        if key in da:
            continue
        tage = plan_tage(t["datum"], t["art"], heute)
        for i, tag in enumerate(tage, 1):
            con.execute("INSERT INTO lernplan (person_id, test_key, fach, art, test_datum, tag, nr, anzahl) VALUES (?,?,?,?,?,?,?,?)",
                        (pid, key, t["fach"], t["art"], t["datum"].isoformat(), tag.isoformat(), i, len(tage)))
            neu += 1
    con.execute("DELETE FROM lernplan WHERE test_datum < ?", ((heute - _td(days=30)).isoformat(),))
    con.commit()
    return neu


def plan_lesen(con, pid, heute=None):
    """Kommende Tests mit Häppchen und Ampel: [{fach, art, test_datum, tage_bis, haeppchen: [...], ampel, rueckstand}]."""
    heute = heute or _date.today()
    _tabelle(con)
    tests = {}
    for z in con.execute("SELECT * FROM lernplan WHERE person_id = ? AND test_datum >= ? "
                         "ORDER BY test_datum, test_key, tag, coalesce(uhrzeit, ''), id", (pid, heute.isoformat())):
        t = tests.setdefault(z["test_key"], {"fach": z["fach"], "art": z["art"], "test_datum": _date.fromisoformat(z["test_datum"]),
                                              "haeppchen": [], "key": z["test_key"], "eigen": bool(z["eigen"])})
        t["haeppchen"].append({"id": z["id"], "nr": z["nr"], "anzahl": z["anzahl"], "tag": _date.fromisoformat(z["tag"]),
                               "erledigt": bool(z["erledigt"]), "uhrzeit": z["uhrzeit"] or "", "minuten": z["minuten"] or MINUTEN,
                               "notiz": z["notiz"] or "", "extra": bool(z["extra"])})
    raus = []
    for t in tests.values():
        for i, h in enumerate(t["haeppchen"], 1):   # 01.12.2026: Nummer aus der Reihenfolge (nach Tag/Uhrzeit), nie umnummerieren
            h["pos"], h["gesamt"] = i, len(t["haeppchen"])
        faellig = [h for h in t["haeppchen"] if h["tag"] < heute and not h["erledigt"]]
        offen = [h for h in t["haeppchen"] if not h["erledigt"]]
        t["tage_bis"] = (t["test_datum"] - heute).days
        t["rueckstand"] = len(faellig)
        t["ampel"] = ("rot" if len(faellig) >= 2 or (t["tage_bis"] <= 1 and offen) else "gelb" if faellig else "gruen")
        t["fertig"] = not offen
        raus.append(t)
    return sorted(raus, key=lambda x: x["test_datum"])


def lernplan_heute(pid):
    """Für die Wochenansicht: wie viele Häppchen sind heute (und überfällig) offen? Plan alle 5 Minuten auffrischen."""
    try:
        con = db.verbindung()
        try:
            if _time.time() - _PUFFER.get(pid, 0) > 300:
                plan_auffrischen(con, pid)
                _PUFFER[pid] = _time.time()
            heute = _date.today().isoformat()
            _tabelle(con)
            return con.execute("SELECT count(*) FROM lernplan WHERE person_id = ? AND erledigt = 0 AND tag <= ? AND test_datum >= ?",
                               (pid, heute, heute)).fetchone()[0]
        finally:
            con.close()
    except Exception:
        return 0


A.app.jinja_env.globals["lernplan_heute"] = lernplan_heute


@A.app.route("/lernplan")
@login_required
def lernplan_seite():
    con = db.verbindung()
    try:
        kinder = [dict(z) for z in con.execute("SELECT id, name, emoji, farbe FROM personen WHERE coalesce(archiviert,0) = 0 "
                                                "AND rolle = 'kind' ORDER BY name")]
        if current_user.ist_eltern:
            ziel = int(request.args.get("p") or (kinder[0]["id"] if kinder else current_user.id))
        else:
            ziel = current_user.id
        for k in (kinder if current_user.ist_eltern else [{"id": ziel}]):
            plan_auffrischen(con, k["id"])
        person = con.execute("SELECT id, name, emoji, farbe FROM personen WHERE id = ?", (ziel,)).fetchone()
        if not person:
            abort(404)
        return render_template("neu_lernplan.html", person=dict(person), kinder=kinder, tests=plan_lesen(con, ziel),
                               heute=_date.today(), PUNKTE=PUNKTE, MINUTEN=MINUTEN, MINUTEN_WAHL=MINUTEN_WAHL)
    finally:
        con.close()


@A.app.route("/lernplan/haken", methods=["POST"])
@login_required
def lernplan_haken():
    """Häppchen abhaken/zurücknehmen: +5 bzw. −5 Punkte. Kinder nur ihre eigenen, Eltern alle."""
    hid = (request.get_json(silent=True) or {}).get("id")
    if not str(hid or "").isdigit():
        return jsonify({"ok": False}), 400
    con = db.verbindung()
    try:
        _tabelle(con)
        z = con.execute("SELECT l.*, p.name AS pname FROM lernplan l JOIN personen p ON p.id = l.person_id WHERE l.id = ?",
                        (int(hid),)).fetchone()
        if not z:
            return jsonify({"ok": False}), 404
        if not current_user.ist_eltern and current_user.id != z["person_id"]:
            return jsonify({"ok": False, "fehler": "Das ist nicht dein Lernplan."}), 403
        A.sperre(con)
        z = con.execute("SELECT l.*, p.name AS pname FROM lernplan l JOIN personen p ON p.id = l.person_id WHERE l.id = ?",
                        (z["id"],)).fetchone()   # nach der Sperre frisch lesen (Doppel-Tipp)
        an = not z["erledigt"]
        con.execute("UPDATE lernplan SET erledigt = ?, erledigt_am = CASE WHEN ? THEN datetime('now','localtime') END WHERE id = ?",
                    (1 if an else 0, 1 if an else 0, z["id"]))
        gebucht = z["punkte_gebucht"] if z["punkte_gebucht"] is not None else (PUNKTE if z["erledigt"] else 0)
        pos, gesamt = _position(con, z)
        grund = f"📚 Lernen {z['fach']} ({pos}/{gesamt})"
        if an and z["extra"]:
            pass   # 01.12.2026 (Gate 1): vom Kind selbst angelegte Häppchen geben keine Punkte
        elif an:
            # nur, was noch fehlt (sonst doppelt nach „AN abhaken → AUS zurück → AN abhaken“); AUS: 0
            gebucht += A.punkte_bewegen(con, z["person_id"], max(0, PUNKTE - gebucht), grund, "lernplan", von=current_user.id)
        else:
            menge = max(0, min(PUNKTE, gebucht))
            if menge and A.punkte_an(con):
                A.punkte_bewegen(con, z["person_id"], -menge, grund + " – zurückgenommen", "lernplan", von=current_user.id)
                gebucht -= menge
        con.execute("UPDATE lernplan SET punkte_gebucht = ? WHERE id = ?", (gebucht, z["id"]))
        con.commit()
        alle = con.execute("SELECT count(*) FROM lernplan WHERE test_key = ? AND erledigt = 0", (z["test_key"],)).fetchone()[0] == 0
        return jsonify({"ok": True, "erledigt": an, "test_fertig": an and alle, "name": (z["pname"] or "").split(" ")[0]})
    finally:
        con.close()


def _position(con, z):
    """„2/4“ eines Häppchens – aus der Reihenfolge (Tag, Uhrzeit, id) seines Tests berechnet."""
    reihe = [r[0] for r in con.execute("SELECT id FROM lernplan WHERE test_key = ? AND person_id = ? ORDER BY tag, coalesce(uhrzeit, ''), id",
                                       (z["test_key"], z["person_id"]))]
    return (reihe.index(z["id"]) + 1 if z["id"] in reihe else z["nr"]), len(reihe) or z["anzahl"]


MINUTEN_WAHL = (10, 15, 20, 30, 45, 60)
MAX_HAEPPCHEN = 8
_UHR = _re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def _haeppchen(con, hid):
    z = con.execute("SELECT * FROM lernplan WHERE id = ?", (hid,)).fetchone()
    if not z:
        abort(404)
    if not current_user.ist_eltern and int(current_user.id) != int(z["person_id"]):
        abort(403)
    return z


def _tag_pruefen(text, test_datum, heute):
    try:
        tag = _date.fromisoformat(str(text or "")[:10])
    except ValueError:
        return None
    return tag if heute <= tag <= test_datum else None


@A.app.route("/lernplan/haeppchen/<int:hid>", methods=["POST"])
@login_required
def lernplan_haeppchen_aendern(hid):
    """01.12.2026 (Idee #11): Tag, Uhrzeit, Dauer, Notiz ändern – oder {weg: true} (nur Eltern, nicht erledigt, nicht das letzte
    Häppchen eines WebUntis-Tests; das letzte eines EIGENEN Tests löscht den Test). Erledigte: nur die Notiz."""
    d = request.get_json(silent=True)
    d = d if isinstance(d, dict) else {}
    con = db.verbindung()
    try:
        _tabelle(con)
        z = _haeppchen(con, hid)
        heute = _date.today()
        A.sperre(con)
        z = con.execute("SELECT * FROM lernplan WHERE id = ?", (hid,)).fetchone()   # Gate 2: nach der Sperre frisch lesen
        if not z:
            con.rollback()
            return jsonify({"ok": False}), 404
        if d.get("weg"):
            if not current_user.ist_eltern:
                con.rollback()
                return jsonify({"ok": False, "fehler": "Löschen dürfen nur Eltern."}), 403
            if z["erledigt"]:
                con.rollback()
                return jsonify({"ok": False, "fehler": "Erledigte Häppchen bleiben stehen."}), 400
            anzahl = con.execute("SELECT count(*) FROM lernplan WHERE test_key = ? AND person_id = ?", (z["test_key"], z["person_id"])).fetchone()[0]
            if anzahl <= 1 and not z["eigen"]:
                con.rollback()
                return jsonify({"ok": False, "fehler": "Das letzte Häppchen eines WebUntis-Tests bleibt (sonst käme der Plan neu)."}), 400
            con.execute("DELETE FROM lernplan WHERE id = ?", (hid,))
            con.commit()
            return jsonify({"ok": True})
        notiz = " ".join(str(d.get("notiz") or "").split())[:200]
        if z["erledigt"]:
            con.execute("UPDATE lernplan SET notiz = ? WHERE id = ?", (notiz or None, hid))
            con.commit()
            return jsonify({"ok": True})
        tag = _tag_pruefen(d.get("tag"), _date.fromisoformat(z["test_datum"]), heute)
        uhr = str(d.get("uhrzeit") or "").strip()
        try:
            minuten = int(d.get("minuten") or MINUTEN)
        except (TypeError, ValueError):
            minuten = 0
        if not tag or (uhr and not _UHR.match(uhr)) or minuten not in MINUTEN_WAHL:
            con.rollback()
            return jsonify({"ok": False, "fehler": "Tag (zwischen heute und dem Test), Uhrzeit oder Dauer passen nicht."}), 400
        con.execute("UPDATE lernplan SET tag = ?, uhrzeit = ?, minuten = ?, notiz = ? WHERE id = ?",
                    (tag.isoformat(), uhr or None, minuten, notiz or None, hid))
        con.commit()
        return jsonify({"ok": True})
    finally:
        con.close()


@A.app.route("/lernplan/haeppchen/neu", methods=["POST"])
@login_required
def lernplan_haeppchen_neu():
    """01.12.2026 (Idee #11): weiteres Häppchen zu einem Test (von = id eines Häppchens dieses Tests). Kind: ohne Punkte."""
    d = request.get_json(silent=True)
    d = d if isinstance(d, dict) else {}
    if not str(d.get("von") or "").isdigit():
        return jsonify({"ok": False}), 400
    con = db.verbindung()
    try:
        _tabelle(con)
        z = _haeppchen(con, int(d["von"]))
        heute, test_datum = _date.today(), _date.fromisoformat(z["test_datum"])
        A.sperre(con)
        anzahl = con.execute("SELECT count(*) FROM lernplan WHERE test_key = ? AND person_id = ?", (z["test_key"], z["person_id"])).fetchone()[0]
        if anzahl >= MAX_HAEPPCHEN:
            con.rollback()
            return jsonify({"ok": False, "fehler": f"Höchstens {MAX_HAEPPCHEN} Häppchen je Test."}), 400
        tag = _tag_pruefen(d.get("tag"), test_datum, heute) or (heute if heute <= test_datum else None)
        if not tag:
            con.rollback()
            return jsonify({"ok": False, "fehler": "Der Test ist schon vorbei."}), 400
        con.execute("INSERT INTO lernplan (person_id, test_key, fach, art, test_datum, tag, nr, anzahl, extra, eigen) VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (z["person_id"], z["test_key"], z["fach"], z["art"], z["test_datum"], tag.isoformat(), anzahl + 1, anzahl + 1,
                     0 if current_user.ist_eltern else 1, z["eigen"]))
        con.commit()
        return jsonify({"ok": True})
    finally:
        con.close()


@A.app.route("/lernplan/test", methods=["POST"])
@login_required
def lernplan_test_neu():
    """01.12.2026 (Idee #11): eigenen Test/eigene Arbeit eintragen (auch ohne WebUntis). Gleiches Schlüssel-Format wie WebUntis –
    kündigt WebUntis denselben Test später an, entsteht kein zweiter Plan. Vom Kind angelegt: Häppchen ohne Punkte."""
    d = request.get_json(silent=True)
    d = d if isinstance(d, dict) else {}
    fach = " ".join(str(d.get("fach") or "").split())[:40]
    art = d.get("art") if d.get("art") in ("Test", "Arbeit", "Vokabeltest") else None
    try:
        pid = int(d.get("person_id") or current_user.id) if current_user.ist_eltern else int(current_user.id)
        datum = _date.fromisoformat(str(d.get("datum") or "")[:10])
    except (TypeError, ValueError):   # Gate 2: auch Listen/Objekte statt Zahl → sauber ablehnen
        return jsonify({"ok": False, "fehler": "Person oder Datum passen nicht."}), 400
    heute = _date.today()
    if not fach or not art or not (heute < datum <= heute + _td(days=120)):
        return jsonify({"ok": False, "fehler": "Fach, Art und ein Datum in den nächsten 120 Tagen angeben."}), 400
    con = db.verbindung()
    try:
        _tabelle(con)
        if not con.execute("SELECT 1 FROM personen WHERE id = ? AND coalesce(archiviert, 0) = 0", (pid,)).fetchone():
            return jsonify({"ok": False}), 400
        key = f"{pid}|{fach.lower()}|{datum.isoformat()}"
        A.sperre(con)
        if con.execute("SELECT 1 FROM lernplan WHERE test_key = ?", (key,)).fetchone():
            con.rollback()
            return jsonify({"ok": False, "fehler": "Diesen Test gibt es schon."}), 409
        tage = plan_tage(datum, art, heute) or [heute]
        for i, tag in enumerate(tage, 1):
            con.execute("INSERT INTO lernplan (person_id, test_key, fach, art, test_datum, tag, nr, anzahl, extra, eigen) VALUES (?,?,?,?,?,?,?,?,?,1)",
                        (pid, key, fach, art, datum.isoformat(), tag.isoformat(), i, len(tage), 0 if current_user.ist_eltern else 1))
        con.commit()
        return jsonify({"ok": True})
    finally:
        con.close()


try:   # Kurztext + Suchwörter; Ort/Name im Menü: menue.py (C2)
    from neu_funktionen import STICHWORTE as _ST
    A.EINST_TEXTE["/lernplan"] = "Lern-Häppchen vor Tests und Arbeiten aus WebUntis – abhaken gibt Punkte, die Ampel zeigt, ob es reicht."
    _ST["/lernplan"] = "lernplan lernen test arbeit klassenarbeit klausur vokabeltest lzk häppchen schule webuntis ampel"
except Exception as _x:   # noqa: BLE001
    print("Lernplan: Kurztext fehlgeschlagen:", _x)

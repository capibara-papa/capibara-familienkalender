"""Bereich termine – aus neu_funktionen.py herausgelöst am 26.11.2026 (Neuordnung).

Wird am Ende von neu_funktionen.py geladen; Importe rechnet werkzeuge/bereich_verschieben.py aus.
"""

# --- Importe aus anderen Teilen (automatisch, werkzeuge/bereich_verschieben.py) ---
import app as A
import db
import re as _re
from datetime import datetime as _datetime
from datetime import timedelta as _timedelta
from flask import abort
from flask import request
from flask import session
from flask_login import current_user
from flask_login import login_required
# --- Ende der automatischen Importe ---

# ---------------------------------------------------------------------------
# 21. Termin ↔ Aufgabe umwandeln (Wunsch: „grad erstellter Termin sollte eigentlich eine Aufgabe sein“)
# ---------------------------------------------------------------------------

_WDH_AUFGABE = ("taeglich", "werktags", "woechentlich", "monatlich")


@A.app.route("/termine/<int:tid>/zu-aufgabe", methods=["POST"])
@login_required
def neu_termin_zu_aufgabe(tid):
    """Termin wird zur Aufgabe: jede Person des Termins bekommt eine eigene Aufgabe (ohne Person: frei für alle).
    Dürfen: Eltern und wer den Termin selbst angelegt hat."""
    from flask import flash, redirect
    con = db.verbindung()
    t = con.execute("SELECT * FROM termine WHERE id = ?", (tid,)).fetchone()
    if not t:
        con.close()
        abort(404)
    if not current_user.ist_eltern and t["erstellt_von"] != current_user.id:
        con.close()
        abort(403)
    pids = [r[0] for r in con.execute("SELECT person_id FROM termin_personen WHERE termin_id = ?", (tid,))]
    if not pids and t["person_id"]:
        pids = [t["person_id"]]
    uhrzeit = None if t["ganztaegig"] else (t["start"][11:16] or None)
    wdh = t["wiederholung"] if t["wiederholung"] in _WDH_AUFGABE else None
    neue = []
    for ziel in (pids or [None]):
        neue.append(con.execute("INSERT INTO aufgaben (titel, beschreibung, person_id, faellig, uhrzeit, punkte, erstellt_am, erstellt_von, "
                    "wiederholung, frei) VALUES (?, ?, ?, ?, ?, 1, datetime('now','localtime'), ?, ?, ?)",
                    (t["titel"], t["beschreibung"], ziel, t["start"][:10], uhrzeit, current_user.id, wdh, 0 if pids else 1)).lastrowid)
    con.execute("DELETE FROM termin_personen WHERE termin_id = ?", (tid,))
    con.execute("DELETE FROM termine WHERE id = ?", (tid,))
    con.commit()
    con.close()
    A.protokoll("hat Termin in Aufgabe umgewandelt", ", ".join(A.person_name(x) for x in pids) or "frei für alle", t["titel"])
    if request.form.get("zurueck") == "woche":
        blase_merken("📝 Jetzt eine Aufgabe!", aufgaben=neue)   # Blase am neuen Aufgaben-Schildchen
        if request.form.get("leise"):
            from flask import jsonify
            return jsonify({"ok": True})
        return redirect("/woche")
    flash("📝 Aus dem Termin ist eine Aufgabe geworden." + (f" ({len(pids)} Personen)" if len(pids) > 1 else ""))
    return redirect("/aufgaben")


@A.app.route("/aufgaben/<int:aid>/zu-termin", methods=["POST"])
@login_required
def neu_aufgabe_zu_termin(aid):
    """Gegenrichtung: Aufgabe wird zum Termin (1 Stunde ab der Uhrzeit, ohne Uhrzeit ganztägig)."""
    from datetime import datetime, timedelta
    from flask import redirect
    if not current_user.ist_eltern:
        abort(403)
    con = db.verbindung()
    a = con.execute("SELECT * FROM aufgaben WHERE id = ?", (aid,)).fetchone()
    if not a:
        con.close()
        abort(404)
    uhr = (a["uhrzeit"] or "")[:5]
    ganz = 0 if uhr else 1
    start = datetime.fromisoformat(a["faellig"][:10] + "T" + (uhr or "00:00"))
    ende = start + (timedelta(hours=1) if uhr else timedelta(hours=23, minutes=59))
    wdh = a["wiederholung"] if a["wiederholung"] in ("taeglich", "woechentlich", "monatlich") else None
    neu_tid = con.execute("INSERT INTO termine (titel, beschreibung, person_id, start, ende, ganztaegig, wichtigkeit, wiederholung, erstellt_von) "
                "VALUES (?, ?, ?, ?, ?, ?, 4, ?, ?)",
                (a["titel"], a["beschreibung"], a["person_id"], start.isoformat(timespec="minutes"),
                 ende.isoformat(timespec="minutes"), ganz, wdh, current_user.id)).lastrowid
    con.execute("DELETE FROM aufgaben WHERE id = ?", (aid,))
    con.commit()
    con.close()
    A.protokoll("hat Aufgabe in Termin umgewandelt", A.person_name(a["person_id"]) if a["person_id"] else None, a["titel"])
    blase_merken("📅 Jetzt ein Termin!", termine=[neu_tid])
    return redirect("/woche")



# ---------------------------------------------------------------------------
# 23. Info-Blase am geänderten Eintrag (Wunsch: statt Meldung oben – kurz am Termin/der Aufgabe, dann davonfliegen)
# ---------------------------------------------------------------------------

def blase_merken(text, termine=(), aufgaben=()):
    session["test003_blase"] = {"text": text, "termine": [int(x) for x in termine], "aufgaben": [int(x) for x in aufgaben]}


def blase_holen():
    """Nur für die Wochenansicht: einmal abholen, danach ist sie weg."""
    return session.pop("test003_blase", None)


A.app.jinja_env.globals.update(blase_holen=blase_holen)


# ---------------------------------------------------------------------------
# test003 (Wunsch 16.11.): Titel-Vorschläge – „zimmeraufräumen“ findet „Zimmer aufräumen“
# ---------------------------------------------------------------------------
def _norm_titel(s):
    s = (s or "").lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        s = s.replace(a, b)
    return _re.sub(r"[^a-z0-9]", "", s)


def titel_vorschlaege(q, art, anzahl=5):
    """Ähnliche frühere Titel (Aufgaben bzw. Termine), beste zuerst. Aufgaben bringen ihre zuletzt benutzten Punkte mit."""
    from difflib import SequenceMatcher
    nq = _norm_titel(q)
    if len(nq) < 3:
        return []
    con = db.verbindung()
    try:
        if art == "aufgabe":
            zeilen = con.execute("SELECT titel, punkte, count(*) AS n, max(id) AS m FROM aufgaben WHERE titel != '' "
                                 "GROUP BY lower(titel) ORDER BY m DESC LIMIT 800").fetchall()
        else:
            zeilen = con.execute("SELECT titel, NULL AS punkte, count(*) AS n, max(id) AS m FROM termine WHERE titel != '' "
                                 "AND start >= date('now', '-2 years') GROUP BY lower(titel) ORDER BY m DESC LIMIT 800").fetchall()
    finally:
        con.close()
    gesehen, aus = set(), []
    for z in zeilen:
        nt = _norm_titel(z["titel"])
        if not nt or nt in gesehen or " ".join(z["titel"].lower().split()) == " ".join((q or "").lower().split()):
            continue   # genau so schon getippt: nicht vorschlagen
        wert = SequenceMatcher(None, nq, nt).ratio()
        if nt == nq:
            wert += 1.0          # gleich bis auf Leerzeichen/Umlaute/Groß-klein: bester Treffer
        elif nt.startswith(nq):
            wert += 0.35
        elif nq in nt:
            wert += 0.2
        wert += min(z["n"], 10) * 0.01            # oft benutzt: leicht bevorzugt
        if wert >= 0.62:
            gesehen.add(nt)
            aus.append((wert, {"titel": z["titel"], "punkte": z["punkte"]}))
    aus.sort(key=lambda x: -x[0])
    return [x[1] for x in aus[:anzahl]]


@A.app.route("/titel-vorschlaege")
@login_required
def neu_titel_vorschlaege():
    from flask import jsonify
    art = "aufgabe" if request.args.get("art") == "aufgabe" else "termin"
    return jsonify(titel_vorschlaege(request.args.get("q", ""), art))


# ---------------------------------------------------------------------------
# 17.11.2026 (Wunsch): Mamas Dienstplan – zwischen Diensten, die dicht aufeinander folgen (Umlauf mit Übernachtung,
# Do + Fr hintereinander), fährt sie nicht nach Hause. Dann keine Abfahrtszeit; ein mehrtägiger Umlauf steht nur am
# ersten Tag im Kalender.
# ---------------------------------------------------------------------------
DIENST_PAUSE_STUNDEN = 20
_UMLAUF_RE = _re.compile(r"^\W*Umlauf\s+(\d+)")   # 01.12.2026: auch mit „🆕 “ davor (neue Einträge aus dem Dienstplan)


def _ist_dienst_ganztag(z):
    return bool(z.get("ganztaegig")) or (z.get("start", "")[11:16] == "00:00" and z.get("ende", "")[11:16] == "23:59")


def dienst_folgen(zeilen):
    try:
        con = db.verbindung()
    except Exception:
        return zeilen
    aus = []
    try:
        for z in zeilen:
            qid = z.get("quelle_id")
            if not qid:
                aus.append(z)
                continue
            m = _UMLAUF_RE.match(z.get("titel") or "")
            if m and _ist_dienst_ganztag(z):
                # 01.12.2026 (Papa: „der Umlauf endet mit der Ankunft des letzten Fluges“): der Umlauf steht an jedem seiner
                # Tage (so sah Papa ihn bisher – die alte Regel „nur am ersten Tag“ griff wegen „🆕“ im Titel nie); am LETZTEN
                # Tag endet er mit der Landung des letzten Fluges (✈) an diesem Tag (z. B. 07:05); ohne Flug bleibt er ganztägig.
                # nur die direkt angrenzenden Tage zählen (dieselbe Umlauf-Nummer kann Wochen später wiederkommen)
                tag = z["start"][:10]
                nachbarn = {r[0] for r in con.execute(
                    "SELECT DISTINCT substr(start, 1, 10) FROM externe_termine WHERE quelle_id = ? AND titel LIKE ? "
                    "AND substr(start, 12, 5) = '00:00' AND substr(start, 1, 10) IN (date(?, '-1 day'), date(?, '+1 day'))",
                    (qid, "%Umlauf " + m.group(1) + " %", tag, tag))}   # Leerzeichen: 4711 ≠ 47110
                vortag = (_datetime.fromisoformat(tag) - _timedelta(days=1)).date().isoformat()
                folgetag = (_datetime.fromisoformat(tag) + _timedelta(days=1)).date().isoformat()
                erst = vortag if vortag in nachbarn else None
                if erst and folgetag not in nachbarn:   # letzter Tag eines mehrtägigen Umlaufs
                    ankunft = con.execute(
                        "SELECT max(ende) FROM externe_termine WHERE quelle_id = ? AND coalesce(ganztaegig, 0) = 0 AND titel LIKE '%✈%' "
                        "AND substr(ende, 1, 10) = ? AND substr(start, 1, 10) >= ? AND ende > start",
                        (qid, tag, erst)).fetchone()[0]
                    if ankunft and "00:00" < ankunft[11:16] < "23:59":
                        z = dict(z, ganztaegig=0, start=tag + "T00:00", ende=ankunft[:16], umlauf_ende=True)
            if z.get("fahrzeit") and len(z.get("start", "")) >= 16:
                vorher = con.execute(
                    "SELECT max(ende) FROM externe_termine WHERE quelle_id = ? AND start < ? AND ende >= ? "
                    "AND coalesce(ganztaegig, 0) = 0 AND julianday(ende) - julianday(start) < 0.95",
                    (qid, z["start"],
                     (_datetime.fromisoformat(z["start"][:16]) - _timedelta(hours=DIENST_PAUSE_STUNDEN)).isoformat(timespec="minutes"))
                ).fetchone()[0]
                if vorher:   # kurz vorher noch im Dienst → noch unterwegs, keine Fahrt von zu Hause
                    z["fahrzeit"] = None
                    z["fahrzeit_auto"] = False
            aus.append(z)
    finally:
        con.close()
    return aus


# ----------------------------------------------------------------------------------------------------------------------
# 23.11.2026 (Papas Wunsch): Termin-Scanner auf der Handy-Seite – Terminkarte (Krankengymnastik, Arzt …) fotografieren,
# der Kalender-Rechner liest Datum und Uhrzeit (Tesseract, deutsch; nichts geht ins Internet). Eingetragen wird danach
# auf dem Handy Zeile für Zeile über /schnell/eintragen (gleiche Prüfungen wie beim normalen Eintragen).
# ----------------------------------------------------------------------------------------------------------------------
@A.app.route("/scan/termine", methods=["POST"])
@login_required
def termin_scannen():
    from flask import jsonify
    import termin_scan
    if not current_user.ist_eltern:
        return jsonify({"ok": False, "fehler": "Das dürfen nur die Eltern."}), 403
    datei = request.files.get("bild")
    if not datei:
        return jsonify({"ok": False, "fehler": "Bitte ein Foto oder eine PDF auswählen."})
    roh = datei.read(15_000_001)
    if len(roh) > 15_000_000:
        return jsonify({"ok": False, "fehler": "Die Datei ist zu groß (höchstens 15 MB)."})
    try:
        text = termin_scan.lesen(roh)
    except Exception:
        return jsonify({"ok": False, "fehler": "Das Bild konnte nicht gelesen werden. Bitte als Foto (JPG/PNG) oder PDF."})
    return jsonify({"ok": True, "termine": termin_scan.finden(text), "text": text[:4000]})

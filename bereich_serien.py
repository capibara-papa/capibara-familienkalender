"""
bereich_serien.py – 🔥 Serien mit Joker und 🤝 Familien-Team-Ziel (29.11.2026; Recherche „andere Kalender“, Platz 2 und 3:
Vorbilder Habitica/Duolingo-Serien und die Habitica-„Party“ – „Motivation ohne Kleinkind-Optik“).

🔥 SERIE:  Ein Tag ist „geschafft“, wenn alles erledigt ist, was an dem Tag für die Person anstand: WebUntis-Hausaufgaben
           (abgehakt) und Aufgaben mit Fälligkeit an dem Tag. Tage ohne etwas zu tun unterbrechen die Serie nicht.
           Pro Kalenderwoche rettet EIN Joker einen verpassten Tag. Abgeschlossene Tage werden in serien_tage festgehalten
           (WebUntis-Einträge verschwinden später wieder). Anzeige oben am Gesicht ab 2 Tagen: „🔥 5 Tage“.
🤝 TEAM:   Eltern legen Ziel-Punkte, Belohnung und Starttag fest. Alle Punkte, die die Familie ab dann sammelt (nur Plus-
           Buchungen), füllen einen gemeinsamen Balken oben in der Wochenansicht. Seite /teamziel.
"""
import time as _time
from datetime import date as _date
from datetime import timedelta as _td

import app as A
import db
from flask import abort, render_template, request
from flask import redirect as _redirect
from flask_login import current_user, login_required

_PUFFER = {}


def _tabelle(con):
    con.execute("CREATE TABLE IF NOT EXISTS serien_tage (person_id INTEGER NOT NULL, tag TEXT NOT NULL, status TEXT NOT NULL, "
                "PRIMARY KEY (person_id, tag))")


def tag_auswerten(con, pid, tag):
    """'ja' (alles erledigt), 'nein' (etwas offen) oder 'frei' (nichts zu tun) für Person pid an Tag tag (date)."""
    from bereich_kalender import HA_ANFANG, ha_schluessel
    t = tag.isoformat()
    try:
        fertig = {z[0] for z in con.execute("SELECT schluessel FROM hausaufgaben_haken")}
    except Exception:
        fertig = set()
    zu_tun = erledigt = 0
    for e in con.execute("SELECT e.quelle_id, e.start, e.titel FROM externe_termine e JOIN kalender_quellen q ON q.id = e.quelle_id "
                         "WHERE q.person_id = ? AND substr(e.start,1,10) = ? AND e.titel LIKE ?", (pid, t, HA_ANFANG + "%")):
        zu_tun += 1
        erledigt += ha_schluessel(e["quelle_id"], e["start"], e["titel"]) in fertig
    for a in con.execute("SELECT erledigt FROM aufgaben WHERE person_id = ? AND substr(faellig,1,10) = ? AND coalesce(uebersprungen,0) = 0",
                         (pid, t)):
        zu_tun += 1
        erledigt += bool(a["erledigt"])
    if not zu_tun:
        return "frei"
    return "ja" if erledigt >= zu_tun else "nein"


def _woche(tag):
    j, w, _ = tag.isocalendar()
    return (j, w)


def serie(con, pid, heute=None):
    """{"tage": n, "joker_genutzt": bool (diese Woche), "heute": status} – n zählt heute mit, wenn heute schon geschafft."""
    heute = heute or _date.today()
    _tabelle(con)
    gespeichert = {z["tag"]: z["status"] for z in con.execute(
        "SELECT tag, status FROM serien_tage WHERE person_id = ? AND tag >= ?", (pid, (heute - _td(days=400)).isoformat()))}
    # die letzten 3 abgeschlossenen Tage (neu) festhalten – spätere Änderungen an alten Tagen zählen nicht mehr
    for i in range(1, 4):
        d = heute - _td(days=i)
        if d.isoformat() not in gespeichert:
            s = tag_auswerten(con, pid, d)
            con.execute("INSERT OR IGNORE INTO serien_tage (person_id, tag, status) VALUES (?, ?, ?)", (pid, d.isoformat(), s))
            gespeichert[d.isoformat()] = s
    con.commit()
    n, joker = 0, set()
    d = heute - _td(days=1)
    while d.isoformat() in gespeichert:
        s = gespeichert[d.isoformat()]
        if s == "ja":
            n += 1
        elif s == "nein":
            if _woche(d) in joker:
                break
            joker.add(_woche(d))   # ein Joker pro Woche
        d -= _td(days=1)
    jetzt = tag_auswerten(con, pid, heute)
    if jetzt == "ja":
        n += 1
    return {"tage": n, "joker_genutzt": _woche(heute) in joker, "heute": jetzt}


def serie_anzeige(pid):
    """Für die Wochenansicht: Tage der Serie (0, wenn keine). Höchstens einmal pro Minute neu gerechnet."""
    p = _PUFFER.get(pid)
    if p and _time.time() - p[0] < 60:
        return p[1]
    try:
        con = db.verbindung()
        try:
            s = serie(con, pid)
        finally:
            con.close()
    except Exception:
        s = {"tage": 0}
    _PUFFER[pid] = (_time.time(), s)
    return s


# ---------------------------------------------------------------------------------------------------- 🤝 Team-Ziel
def teamziel():
    """{"ziel", "belohnung", "start", "stand", "prozent", "geschafft"} oder None (kein Ziel gesetzt)."""
    try:
        ziel = int(A._einst_wert("teamziel_punkte") or 0)
    except ValueError:
        ziel = 0
    if ziel <= 0:
        return None
    start = A._einst_wert("teamziel_start") or _date.today().isoformat()
    con = db.verbindung()
    try:
        stand = con.execute("SELECT COALESCE(SUM(punkte), 0) FROM punkte_buchungen WHERE punkte > 0 "
                            "AND art != 'zurueckgesetzt_rueck' AND substr(zeit,1,10) >= ?",  # 29.11.: Rückgängig zählt nicht
                            (start[:10],)).fetchone()[0]
    finally:
        con.close()
    return {"ziel": ziel, "belohnung": A._einst_wert("teamziel_belohnung") or "eine gemeinsame Belohnung", "start": start[:10],
            "stand": stand, "prozent": min(100, round(stand * 100 / ziel)), "geschafft": stand >= ziel}


@A.app.route("/teamziel", methods=["GET", "POST"])
@login_required
def teamziel_seite():
    if request.method == "POST":
        if not current_user.ist_eltern:
            abort(403)
        f = request.form
        werte = {}
        if f.get("aus"):
            werte = {"teamziel_punkte": "0"}
        else:
            try:
                ziel = max(10, min(100000, int(f.get("punkte") or 0)))
            except ValueError:
                ziel = 500
            werte = {"teamziel_punkte": str(ziel), "teamziel_belohnung": " ".join((f.get("belohnung") or "").split())[:80],
                     "teamziel_start": _date.today().isoformat() if f.get("neu_starten") or not A._einst_wert("teamziel_start")
                     else A._einst_wert("teamziel_start")}
        con = db.verbindung()
        for k, v in werte.items():
            con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", (k, v))
        con.commit()
        con.close()
        from flask import flash
        flash("🤝 Gespeichert.")
        return _redirect("/teamziel")
    return render_template("neu_teamziel.html", t=teamziel(), belohnung=A._einst_wert("teamziel_belohnung") or "",
                           punkte=A._einst_wert("teamziel_punkte") or "500")


A.app.jinja_env.globals.update(serie_anzeige=serie_anzeige, teamziel=teamziel)

try:   # Kurztext + Suchwörter; Ort/Name im Menü: menue.py (C2)
    from neu_funktionen import STICHWORTE as _ST
    A.EINST_TEXTE["/teamziel"] = "Gemeinsames Punkte-Ziel der ganzen Familie mit Belohnung, z. B. 500 Punkte = Pizzaabend."
    _ST["/teamziel"] = "team ziel teamziel familie gemeinsam belohnung pizza punkte balken serie flamme"
except Exception as _x:   # noqa: BLE001
    print("Team-Ziel: Kurztext fehlgeschlagen:", _x)

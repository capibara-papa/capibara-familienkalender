"""
bereich_stimmung.py – 😊 Stimmung des Tages (29.11.2026; Recherche „andere Kalender“, Platz 12, Vorbild Hearth).

WAS:   Jede Person tippt einmal am Tag, wie es ihr geht (😄 🙂 😐 😕 😢) – freiwillig, mit kurzer Notiz.
WAND:  Kleines Bläschen unten rechts am Gesicht oben im Kalender (heutige Stimmung; noch keine: 💭 blass). Antippen → anmelden →
       Stimmung wählen. Jeder setzt NUR seine eigene Stimmung.
SEITE: /stimmung – Auswahl mit großen Knöpfen + die letzten 14 Tage (eigene; Eltern sehen alle – Notizen der Kinder nur Eltern).
AUS:   Familie & Zugang → Module & Bereiche → „Stimmung des Tages“.
"""
from datetime import date as _date
from datetime import timedelta as _td

import app as A
import db
from flask import abort, jsonify, render_template, request
from flask_login import current_user, login_required

STUFEN = {5: ("😄", "super"), 4: ("🙂", "gut"), 3: ("😐", "geht so"), 2: ("😕", "nicht so gut"), 1: ("😢", "schlecht")}
_PUFFER = {"zeit": 0.0, "tag": "", "werte": {}}


def _tabelle(con):
    con.execute("CREATE TABLE IF NOT EXISTS stimmung (person_id INTEGER NOT NULL, tag TEXT NOT NULL, wert INTEGER NOT NULL, notiz TEXT, "
                "zeit TEXT NOT NULL DEFAULT (datetime('now','localtime')), PRIMARY KEY (person_id, tag))")


def stimmung_heute(pid):
    """Für die Wochenansicht: Symbol der heutigen Stimmung oder '' (nicht gesetzt / Bereich aus)."""
    import time
    try:
        from neu_funktionen import bereich_an
        if not bereich_an("stimmung"):
            return None
        heute = _date.today().isoformat()
        if time.time() - _PUFFER["zeit"] > 20 or _PUFFER["tag"] != heute:
            con = db.verbindung()
            try:
                _tabelle(con)
                _PUFFER["werte"] = {z["person_id"]: z["wert"] for z in con.execute("SELECT person_id, wert FROM stimmung WHERE tag = ?", (heute,))}
            finally:
                con.close()
            _PUFFER.update(zeit=time.time(), tag=heute)
        w = _PUFFER["werte"].get(pid)
        return STUFEN[w][0] if w in STUFEN else ""
    except Exception:
        return None


@A.app.route("/stimmung", methods=["GET", "POST"])
@login_required
def stimmung_seite():
    heute = _date.today()
    con = db.verbindung()
    try:
        _tabelle(con)
        if request.method == "POST":
            d = request.get_json(silent=True) or request.form
            try:
                w = int(d.get("wert"))
            except (TypeError, ValueError):
                abort(400)
            if w not in STUFEN:
                abort(400)
            con.execute("INSERT OR REPLACE INTO stimmung (person_id, tag, wert, notiz) VALUES (?, ?, ?, ?)",
                        (current_user.id, heute.isoformat(), w, " ".join(str(d.get("notiz") or "").split())[:200]))
            con.commit()
            _PUFFER["zeit"] = 0.0
            return jsonify({"ok": True, "symbol": STUFEN[w][0], "text": STUFEN[w][1]})
        tage = [(heute - _td(days=i)) for i in range(13, -1, -1)]
        leute = [dict(z) for z in con.execute("SELECT id, name, emoji, farbe, rolle FROM personen WHERE coalesce(archiviert,0) = 0 "
                                               "ORDER BY rolle DESC, name")]
        if not current_user.ist_eltern:
            leute = [p for p in leute if p["id"] == current_user.id]
        werte = {}
        for z in con.execute("SELECT * FROM stimmung WHERE tag >= ?", (tage[0].isoformat(),)):
            werte[(z["person_id"], z["tag"])] = z
        mein = werte.get((current_user.id, heute.isoformat()))
        con.execute("DELETE FROM stimmung WHERE tag < ?", ((heute - _td(days=400)).isoformat(),))
        con.commit()
    finally:
        con.close()
    zeilen = []
    for p in leute:
        felder = []
        for t in tags_iso(tage):
            z = werte.get((p["id"], t))
            notiz = z["notiz"] if z and (current_user.ist_eltern or p["id"] == current_user.id) else ""
            felder.append({"tag": t, "symbol": STUFEN[z["wert"]][0] if z else "", "notiz": notiz})
        zeilen.append({**p, "felder": felder})
    return render_template("neu_stimmung.html", stufen=STUFEN, mein=mein, zeilen=zeilen,
                           tage=[{"iso": t.isoformat(), "kurz": f"{['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So'][t.weekday()]} {t:%d.}"} for t in tage])


def tags_iso(tage):
    return [t.isoformat() for t in tage]


A.app.jinja_env.globals.update(stimmung_heute=stimmung_heute)

try:   # Bereichs-Schalter: module_liste.py (G1a); Ort im Menü: menue.py
    import neu_funktionen as _N
    A.EINST_TEXTE["/stimmung"] = "Wie geht's dir heute? Einmal am Tag antippen – die Familie sieht es am Gesicht."
    _N.STICHWORTE["/stimmung"] = "stimmung laune gefühl wie geht es dir heute smiley mood tagebuch"
except Exception as _x:   # noqa: BLE001
    print("Stimmung: Einrichtung fehlgeschlagen:", _x)

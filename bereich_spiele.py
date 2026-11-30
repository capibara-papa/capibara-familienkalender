"""Bereich Spiele (26.11.2026, Wunsch „bei den Spielen wäre ein Score cool – Papa, Lena, Max, Mama“).

Die Spiele laufen im Bildschirmschoner (static/hintergrund.js, versteckter 🎮-Knopf in woche.html). Vor dem Spielen tippt man
auf sein Gesicht; am Ende (Zeit um, ✖, Game Over) schickt der Wandbildschirm die Punkte hierher und zeigt die Bestenliste.
Nur der Wandbildschirm selbst (localhost) oder angemeldete Personen dürfen Punkte eintragen.
"""

# --- Importe aus anderen Teilen (automatisch, werkzeuge/bereich_verschieben.py) ---
import app as A
import db
from flask import request
from flask_login import current_user
from neu_funktionen import (ist_kiosk)  # noqa: E501
# --- Ende der automatischen Importe ---

from flask import jsonify


def _spiele_tabelle(con):
    con.execute("CREATE TABLE IF NOT EXISTS spiel_punkte (id INTEGER PRIMARY KEY AUTOINCREMENT, spiel TEXT NOT NULL, "
                "person_id INTEGER NOT NULL, punkte INTEGER NOT NULL, zeit TEXT NOT NULL DEFAULT (datetime('now','localtime')))")
    con.execute("CREATE INDEX IF NOT EXISTS spiel_punkte_spiel ON spiel_punkte (spiel, punkte DESC)")


def _spiele_erlaubt():
    return ist_kiosk() or current_user.is_authenticated


def bestenliste(con, spiel, anzahl=5):
    """Beste Ergebnisse eines Spiels – je Person nur ihr bestes, damit nicht einer die ganze Liste füllt."""
    _spiele_tabelle(con)
    bilder = {r["id"]: (f"/bild/{r['id']}?v={r['bild']}" if r["bild"] else "") for r in con.execute("SELECT id, bild FROM personen")}
    z = con.execute("SELECT p.id, p.name, MAX(s.punkte) AS punkte, MIN(s.zeit) AS zeit FROM spiel_punkte s JOIN personen p ON p.id = s.person_id "
                    "WHERE s.spiel = ? GROUP BY p.id ORDER BY punkte DESC, zeit LIMIT ?", (spiel, anzahl)).fetchall()
    return [{"id": r["id"], "name": r["name"], "punkte": r["punkte"], "bild": bilder.get(r["id"], "")} for r in z]


@A.app.route("/spiele/personen.json")
def spiele_personen():
    if not _spiele_erlaubt():
        return jsonify({"ok": False}), 403
    con = db.verbindung()
    try:
        z = con.execute("SELECT id, name, bild, emoji FROM personen WHERE coalesce(archiviert, 0) = 0 ORDER BY CASE rolle WHEN 'eltern' THEN 0 ELSE 1 END, id").fetchall()
        return jsonify({"ok": True, "personen": [{"id": r["id"], "name": r["name"], "emoji": r["emoji"] or "🙂",
                                                  "bild": f"/bild/{r['id']}?v={r['bild']}" if r["bild"] else ""} for r in z]})
    finally:
        con.close()


@A.app.route("/spiele/punkte", methods=["POST"])
def spiele_punkte():
    """{spiel, person_id, punkte} → speichern (ab 1 Punkt) und die Bestenliste zurückgeben; „rekord“ = neuer Bestwert des Spiels."""
    if not _spiele_erlaubt():
        return jsonify({"ok": False}), 403
    d = request.get_json(silent=True) or {}
    spiel = str(d.get("spiel") or "")[:40]
    try:
        pid, punkte = int(d.get("person_id") or 0), max(0, min(10_000_000, int(d.get("punkte") or 0)))
    except (TypeError, ValueError):
        return jsonify({"ok": False}), 400
    if not spiel.startswith(("spiel_", "retro_")):
        return jsonify({"ok": False}), 400
    con = db.verbindung()
    try:
        _spiele_tabelle(con)
        if not con.execute("SELECT 1 FROM personen WHERE id = ?", (pid,)).fetchone():
            return jsonify({"ok": False}), 400
        alt = con.execute("SELECT MAX(punkte) FROM spiel_punkte WHERE spiel = ?", (spiel,)).fetchone()[0] or 0
        if punkte > 0:
            con.execute("INSERT INTO spiel_punkte (spiel, person_id, punkte) VALUES (?, ?, ?)", (spiel, pid, punkte))
            con.commit()
        return jsonify({"ok": True, "punkte": punkte, "rekord": punkte > 0 and punkte > alt, "liste": bestenliste(con, spiel)})
    finally:
        con.close()

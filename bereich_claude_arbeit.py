"""
bereich_claude_arbeit.py – 🤖 „Was macht Claude gerade?“ (29.11.2026, Wunsch Papa: „zeig mir ein Fenster, in dem ich sehe,
was du machst“). Seite /claude-arbeit (angemeldet), aktualisiert sich alle 10 s selbst.

Claude schreibt den Stand in ~/familie/daten/claude_arbeit.json – per Werkzeug werkzeuge/claude_status.py (SSH):
  {"aktuell": "…", "schritt": "…", "zeit": "TT.MM.JJJJ HH:MM", "liste": [{"titel": "…", "stand": "fertig|laeuft|offen"}],
   "log": [{"zeit": "HH:MM", "text": "…"}]}
"""
import json as _json
from pathlib import Path as _Pfad

import app as A
from flask import abort, jsonify, render_template
from flask_login import current_user, login_required

DATEI = _Pfad.home() / "familie" / "daten" / "claude_arbeit.json"


def claude_stand():
    try:
        return _json.loads(DATEI.read_text(encoding="utf-8"))
    except Exception:
        return {"aktuell": "Noch kein Stand eingetragen.", "liste": [], "log": []}


@A.app.route("/claude-arbeit")
@login_required
def claude_arbeit_seite():
    if not current_user.ist_eltern:   # 29.11.2026 (G2a-Test): nur Eltern, wie im Menü
        abort(403)
    return render_template("neu_claude_arbeit.html", stand=claude_stand())


@A.app.route("/claude-arbeit.json")
@login_required
def claude_arbeit_json():
    if not current_user.ist_eltern:
        abort(403)
    return jsonify(claude_stand())

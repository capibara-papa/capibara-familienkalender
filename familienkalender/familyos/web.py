"""Web-Blueprint für einfache Seiten des FamilyOS-Teils (z. B. /blocked aus display.py).

25.11.2026: Die Auslieferung der Flutter-Web-App unter /app wurde entfernt (Entscheidung „kein Flutter“).
Der Blueprint bleibt, weil display.py seine Seiten daran hängt.
"""
from flask import Blueprint

bp = Blueprint("familyos_web", __name__)

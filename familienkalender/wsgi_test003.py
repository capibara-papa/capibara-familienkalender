"""Familienkalender (seit 17.11.2026 der einzige Kalender: ~/familie, Port 8000 – früher die Kopie „test003“).

ZWECK:          Startet den Kalender mit allen neuen Funktionen (neu_funktionen). Der Dateiname bleibt aus
                Gründen der Einfachheit (Dienste, Werkzeuge) erhalten.
COOKIES:        Name „test003_sitzung“ bleibt, damit Kiosk und Handys angemeldet bleiben.
AUFRUF:         gunicorn -w 2 -b 0.0.0.0:8000 wsgi_test003:app   (Benutzerdienst familie.service)
"""
from datetime import timedelta

from flask import redirect

import app as A

A.app.config.update(SESSION_COOKIE_NAME="test003_sitzung", REMEMBER_COOKIE_NAME="test003_merken")
# Sicherheitsprüfung 30.11.2026: S2 – Anmelde-Cookies gehen nicht bei Formularen fremder Seiten mit („Lax“; Links und
# QR-Codes, also normale Seitenaufrufe, funktionieren weiter). S4 – „angemeldet bleiben“ höchstens 30 statt 365 Tage.
A.app.config.update(SESSION_COOKIE_SAMESITE="Lax", REMEMBER_COOKIE_SAMESITE="Lax",
                    REMEMBER_COOKIE_DURATION=timedelta(days=30))


@A.app.route("/test003")
@A.app.route("/test003/")
def test003_start():
    return redirect("/")


import neu_funktionen  # noqa: E402,F401  (alle Funktionen des neuen FamilyOS)

app = A.app

"""Gemeinsamer Kopf aller Prüfungen des Familienkalenders (Phase E3, 29.11.2026 – vorher oben in pruefen.py).

WAS:    Legt eine Wegwerf-Kopie des echten Kalenders an (KOPIE = /tmp/t3pruef), biegt HOME dorthin um, setzt Prüf-PINs,
        schaltet jeden Versand nach außen aus und lädt die App aus der Kopie. Der echte Kalender wird nur GELESEN.
LOKAL:  Ist T3_LOKAL_TAR gesetzt (z. B. /tmp/lokal_app.tar), wird dieses tar nach dem Kopieren in KOPIE/familie/app
        entpackt – so prüfen die Tests den Code vom PC statt den aufgespielten (früher per sed eingefügt).
HILFEN: leute (Fixture), _leute(), anmelden(person), api(c, art, pfad, daten), _pin(c), _flug_zugang_leeren(), A, W, KOPIE, PIN …
        Testdateien holen sie mit „from conftest import …“ (Namen siehe __all__).
AUFRUF: siehe LIESMICH.md („Volltest“ / „Rauch-Test“). Nur auf dem NUC lauffähig (fester Pfad QUELLE).
"""
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import pytest

__all__ = ["QUELLE", "KOPIE", "PW", "PIN", "OBEN_WEG", "W", "A", "_G", "generate_password_hash",
           "_weglassen", "_flug_zugang_leeren", "_basis_js_einsetzen", "_leute", "anmelden", "api", "_pin"]

QUELLE = Path(os.environ.get("T3_QUELLE", str(Path.home() / "familie")))   # seit 17.11.: der echte Kalender (nur kopiert, nie verändert)
KOPIE = Path("/tmp/t3pruef")
PW = "pruef-passwort"
PIN = "2468"   # 21.11.2026: Anmeldung nur mit PIN – in der Prüfkopie bekommt jeder diese PIN

if KOPIE.exists():
    shutil.rmtree(KOPIE)
OBEN_WEG = {"fotos", "venv", "sicherungen", "alt", "kiosk", "kiosk.alt"}   # nur auf oberster Ebene von ~/familie


def _weglassen(ordner, namen):
    oben = Path(ordner) == QUELLE
    # Phase E5: flug_zugang.json (echte Zugangsschlüssel) kommt NIE in die Prüfkopie
    return [n for n in namen if n == "__pycache__" or n.startswith("familie.vor_") or n == "flug_zugang.json"
            or (oben and (n in OBEN_WEG or n.startswith("app.vor")))]


shutil.copytree(QUELLE, KOPIE / "familie", symlinks=True, ignore=_weglassen)
# E3: lokaler Code vom PC (statt des aufgespielten) – ersetzt die frühere sed-Zeile im Volltest-Befehl
_LOKAL_TAR = os.environ.get("T3_LOKAL_TAR", "").strip()
if _LOKAL_TAR:
    if not Path(_LOKAL_TAR).is_file():
        raise SystemExit(f"T3_LOKAL_TAR zeigt auf keine Datei: {_LOKAL_TAR}")
    subprocess.run(["tar", "-xf", _LOKAL_TAR, "-C", str(KOPIE / "familie/app")], check=True)
os.environ["HOME"] = str(KOPIE)
from werkzeug.security import generate_password_hash  # noqa: E402

with sqlite3.connect(KOPIE / "familie/daten/familie.db") as _c:
    _c.execute("UPDATE personen SET passwort_hash = ?", (generate_password_hash(PW),))
    _c.execute("UPDATE personen SET pin_hash = ?, pin_fehler = 0, pin_gesperrt_bis = NULL", (generate_password_hash(PIN),))
    # Prüfkopie schickt nie etwas nach außen (echte Handys, Alexa, Lautsprecher) – auch Kurznachrichten nicht
    _c.execute("UPDATE einstellungen SET wert = '0' WHERE schluessel IN ('ntfy_aktiv', 'alexa_aktiv', 'ansage_aktiv')")
    _c.execute("DELETE FROM einstellungen WHERE schluessel LIKE 'bereich_aus_%'")   # Prüfung: alle Bereiche an
    _c.execute("DELETE FROM einstellungen WHERE schluessel LIKE 'spiele_fenster_%'")   # 03.12.2026: Spielfenster der Familie (z. B. ab 18:30 gesperrt) nicht mitprüfen
    # 22.11.2026: echte Flugdaten-Zugänge nie in der Prüfkopie (sonst fragen Tests echte Dienste und verbrauchen Guthaben)
    _c.execute("DELETE FROM einstellungen WHERE schluessel IN ('flug_avs_key', 'flug_fa_key', 'flug_al_key', 'flug_lh_id', 'flug_lh_geheim')")
    _c.execute("UPDATE module SET aktiv = 1")
    _c.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('ntfy_nachrichten', '0')")
_c.close()
os.chdir(KOPIE / "familie/app")
sys.path.insert(0, str(KOPIE / "familie/app"))
import wsgi_test003 as W  # noqa: E402

A = W.A
A.app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
A.ntfy_senden = lambda *a, **k: False  # nie senden (kein echter Versand an ntfy.sh aus den Tests)
import kern_geheimnisse as _G  # noqa: E402
assert str(_G.pfad()).startswith(str(KOPIE)), "Geheimnis-Datei muss in der Prüfkopie liegen"   # Phase E5: nie die echte anfassen
assert str(Path(A.__file__).resolve()).startswith(str(KOPIE)), "App muss aus der Prüfkopie geladen sein"
import db as _db  # noqa: E402
assert str(Path(_db.DB_PFAD).resolve()).startswith(str(KOPIE)), "Datenbank muss in der Prüfkopie liegen"


def _flug_zugang_leeren():
    """Phase E5: Zugangsschlüssel liegen in daten/flug_zugang.json – zwischen den Tests mit aufräumen."""
    _G.loeschen(*_G.alle().keys())


# 26.11.2026 (Neuordnung 7c): die Grundseite bindet ihre Skripte als Dateien ein (static/basis/*.js, siehe
# werkzeuge/basis_js_auslagern.py). Für die Prüfungen werden sie wieder in die Seite eingesetzt – so prüfen die Tests
# weiter genau den Code, den der Browser an dieser Stelle ausführt. (Läuft vor dem Packen, weil zuletzt angemeldet.)
import re as _re_basis  # noqa: E402


@A.app.after_request
def _basis_js_einsetzen(antwort):
    if antwort.mimetype == "text/html" and not antwort.direct_passthrough:
        def ein(m):
            datei = Path(A.app.static_folder) / "basis" / (m.group(1) + ".js")
            return "<script>" + datei.read_text(encoding="utf-8") + "</script>" if datei.exists() else m.group(0)
        antwort.set_data(_re_basis.sub(r'<script src="/static/basis/(\w+)\.js\?v=\d+"></script>', ein, antwort.get_data(as_text=True)))
    return antwort


def _leute():
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    con.row_factory = sqlite3.Row
    z = [dict(r) for r in con.execute("SELECT id, name, rolle FROM personen WHERE coalesce(archiviert,0)=0 ORDER BY id")]
    con.close()
    return {"eltern": [p for p in z if p["rolle"] == "eltern"], "kind": [p for p in z if p["rolle"] == "kind"]}


@pytest.fixture
def leute():
    return _leute()


def anmelden(person):
    c = A.app.test_client()
    r = c.post("/login", data={"person_id": str(person["id"]), "pin": PIN})
    assert r.status_code == 302 and "/login" not in r.headers["Location"], r.headers.get("Location")
    return c


def api(c, art, pfad, daten=None):
    return c.open("/api/v1" + pfad, method=art, json=daten, headers={"X-FamilyOS": "1"})


def _pin(c):
    """Zweite PIN (für /system und Eltern-Einstellungen) für 10 Minuten als eingegeben merken."""
    with c.session_transaction() as sz:
        sz["pin_bis"] = time.time() + 600
    return c

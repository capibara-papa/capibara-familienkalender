"""Phase G2b + G2c (29.11.2026): Anmeldung – Rückfall Karte → PIN und kinderfreundliche Texte.

G2b: Klappt die Karte nicht (unbekannt, gesperrt, nicht lesbar), liefert /login/karte zusätzlich „rueckfall“: „pin“
     (der Wandbildschirm zeigt dann die Gesichter mit Hinweis). Ist die Person bekannt, aber gerade gesperrt → Restzeit.
G2c: Kinder: „Nochmal probieren 🙂 – noch X von 5“ / „Kurze Pause – frag Mama oder Papa 🙂 (X Minuten)“,
     Eltern behalten „❌ Falsche PIN – noch X von 5 Versuchen.“. Die Sperr-Regel selbst bleibt (test_kern.py, test_sperre_*).
"""
import re
import sqlite3
import sys
import time

import pytest
from werkzeug.security import generate_password_hash

from conftest import KOPIE, PIN, PW, A

DB = KOPIE / "familie/daten/familie.db"
FALSCH = "1357" if PIN != "1357" else "9753"
UID = "0AB12CD34EF5"


@pytest.fixture
def karte_an(monkeypatch):
    """Anmelden per Karte einschalten (nur in diesem Test)."""
    ba = sys.modules["bereich_anmeldung"]
    echt = ba.anm_an
    monkeypatch.setattr(ba, "anm_an", lambda s: True if s == "anm_karte" else echt(s))
    return ba


def _person(rolle):
    stempel = f"{int(time.time() * 1000)}"
    benutzer, name = f"pruefg2{rolle}{stempel}", f"Pruef G2 {rolle} {stempel}"
    con = sqlite3.connect(DB, timeout=20)
    con.row_factory = sqlite3.Row
    con.execute("INSERT INTO personen (name, benutzername, passwort_hash, pin_hash, rolle, emoji, farbe) "
                "VALUES (?, ?, ?, ?, ?, '🙂', '#888888')", (name, benutzer, generate_password_hash(PW), generate_password_hash(PIN), rolle))
    con.commit()
    return con, dict(con.execute("SELECT * FROM personen WHERE benutzername = ?", (benutzer,)).fetchone())


def _weg(con, zeile):
    con.rollback()
    con.execute("DELETE FROM anmelde_karten WHERE person_id = ?", (zeile["id"],))
    con.execute("UPDATE personen SET archiviert = 1 WHERE id = ?", (zeile["id"],))   # Historie ist schreibgeschützt
    con.commit(); con.close()


def _sperren(con, name):
    for _ in range(5):
        con.execute("INSERT INTO historie (zeit, benutzer, aktion, objekt) VALUES (datetime('now','localtime'), ?, "
                    "'Anmeldung fehlgeschlagen', 'G2-Test')", (name,))
    con.commit()


def _karte(con, zeile, ba, gesperrt=0):
    con.execute("DELETE FROM anmelde_karten WHERE uid_hash = ?", (ba._uid_hash(UID),))
    con.execute("INSERT INTO anmelde_karten (person_id, uid_hash, name, endung, gesperrt) VALUES (?, ?, 'G2-Karte', ?, ?)",
                (zeile["id"], ba._uid_hash(UID), UID[-4:], gesperrt))
    con.commit()


def _meldungen(antwort):
    """Nur die Meldungen der Seite (div.meldung) – nicht Skripte oder Kommentare."""
    return " | ".join(re.findall(r'<div class="meldung">(.*?)</div>', antwort.get_data(as_text=True), re.S))


def test_karte_unbekannt_rueckfall_pin(karte_an):
    ba = karte_an
    con = sqlite3.connect(DB, timeout=20)
    con.execute("DELETE FROM anmelde_karten WHERE uid_hash = ?", (ba._uid_hash("FFEE00112233"),)); con.commit(); con.close()
    w = A.app.test_client()
    j = w.post("/login/karte", json={"uid": "FFEE00112233"}).get_json()
    assert j["ok"] is False and j["rueckfall"] == "pin" and j["hinweis"] == "Karte nicht erkannt – tipp dein Gesicht an 🙂"
    assert "kennt der Kalender noch nicht" in j["fehler"]
    j = w.post("/login/karte", json={"uid": "x"}).get_json()                       # nicht lesbar
    assert j["ok"] is False and j["rueckfall"] == "pin"
    # nur am Wandbildschirm (unverändert)
    assert w.post("/login/karte", json={"uid": "FFEE00112233"}, environ_base={"REMOTE_ADDR": "192.168.1.50"}).status_code == 403
    # Anmeldeseite: Hinweis nur nach dem Rückfall sichtbar
    assert 'class="karte-hinweis" role="status" hidden' in w.get("/login").get_data(as_text=True)
    t = w.get("/login?karte=1").get_data(as_text=True)
    assert 'class="karte-hinweis neu" role="status">Karte nicht erkannt – tipp dein Gesicht an 🙂</p>' in t


def test_karte_gesperrte_karte_rueckfall_pin(karte_an):
    con, zeile = _person("kind")
    try:
        _karte(con, zeile, karte_an, gesperrt=1)
        j = A.app.test_client().post("/login/karte", json={"uid": UID}).get_json()
        assert j["ok"] is False and j["rueckfall"] == "pin" and "gesperrt" in j["fehler"]
    finally:
        _weg(con, zeile)


@pytest.mark.parametrize("rolle, text", [("kind", "Kurze Pause – frag Mama oder Papa 🙂 (5 Minuten)"),
                                         ("eltern", "⏳ Zu viele Versuche – bitte 5 Minuten warten.")])
def test_karte_person_gesperrt_restzeit(karte_an, rolle, text):
    con, zeile = _person(rolle)
    try:
        _karte(con, zeile, karte_an)
        _sperren(con, zeile["name"])
        w = A.app.test_client()
        j = w.post("/login/karte", json={"uid": UID}).get_json()
        assert j["ok"] is False and j["gesperrt"] is True and "rueckfall" not in j
        assert j["fehler"] == text and j["rest_minuten"] == 5
        with w.session_transaction() as s:
            assert "_user_id" not in s                                              # nicht angemeldet
    finally:
        _weg(con, zeile)


def test_karte_ok_meldet_an(karte_an):
    con, zeile = _person("kind")
    try:
        _karte(con, zeile, karte_an)
        j = A.app.test_client().post("/login/karte", json={"uid": UID}).get_json()
        assert j["ok"] is True and j["name"] == "Pruef" and "rueckfall" not in j
    finally:
        _weg(con, zeile)


def test_kind_falsche_pin_kindertext_mit_zaehler():
    con, zeile = _person("kind")
    try:
        c = A.app.test_client()
        for rest in (4, 3, 2, 1):
            t = _meldungen(c.post("/login", data={"person_id": str(zeile["id"]), "pin": FALSCH}, follow_redirects=True))
            assert t == f"Nochmal probieren 🙂 – noch {rest} von 5", (rest, t)
        t = _meldungen(c.post("/login", data={"person_id": str(zeile["id"]), "pin": FALSCH}, follow_redirects=True))
        assert t == "Kurze Pause – frag Mama oder Papa 🙂 (5 Minuten)"
        assert A.zu_viele_versuche(zeile["name"])                                  # Regel unverändert: nach 5 gesperrt
        assert A.sperr_text(zeile["name"]) == "Kurze Pause – frag Mama oder Papa 🙂 (5 Minuten)"
    finally:
        _weg(con, zeile)


def test_eltern_falsche_pin_sachlicher_text():
    con, zeile = _person("eltern")
    try:
        c = A.app.test_client()
        t = _meldungen(c.post("/login", data={"person_id": str(zeile["id"]), "pin": FALSCH}, follow_redirects=True))
        assert t == "❌ Falsche PIN – noch 4 von 5 Versuchen."
        assert A.fehl_text(zeile["name"]) == "❌ Falsche PIN – noch 4 von 5 Versuchen."
        assert A.fehl_text(zeile["name"], rolle="kind") == "Nochmal probieren 🙂 – noch 4 von 5"   # Rolle von außen
    finally:
        _weg(con, zeile)


def test_texte_zentral_unbekannter_name():
    """Unbekannter Name (z. B. Benutzername-Notweg) → sachlicher Text, kein Fehler."""
    assert A.anmelde_rolle("gibt-es-nicht-g2") is None
    assert A.fehl_text("gibt-es-nicht-g2").startswith("❌ Falsche PIN – noch ")

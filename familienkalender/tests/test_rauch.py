"""Rauch-Test (Phase E3, 29.11.2026): wenige SCHNELLE Grundprüfungen, laufen vor jedem Aufspielen.

Idee wie beim Elektriker: erst kurz einschalten und schauen, ob es raucht – erst dann alles andere.
Aufruf: pytest -m rauch (siehe LIESMICH.md). Ziel: zusammen unter 20 Sekunden. Nur lesen, nichts dauerhaft ändern.
"""
import importlib
import sqlite3
from pathlib import Path

import pytest

from conftest import KOPIE, A, anmelden, api

pytestmark = pytest.mark.rauch


def test_rauch_pruefkopie_sicher():
    """Die Tests arbeiten nur in der Kopie und schicken nichts nach außen."""
    import db
    import kern_geheimnisse as G
    assert str(Path(db.DB_PFAD).resolve()).startswith(str(KOPIE))
    assert str(G.pfad()).startswith(str(KOPIE))
    assert A.ntfy_senden("Rauch", "darf nie rausgehen") is False
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    try:
        assert con.execute("SELECT wert FROM einstellungen WHERE schluessel = 'ntfy_aktiv'").fetchone() in (None, ("0",))
    finally:
        con.close()


def test_rauch_kern_bausteine_laden():
    for name in ("kern_termine", "kern_einstellungen", "kern_abgleich", "kern_aufraeumen", "kern_geheimnisse", "menue"):
        assert importlib.import_module(name) is not None, name


def test_rauch_ohne_anmeldung():
    """Ohne Anmeldung: Anmeldeseite geht, geschützte Seiten leiten zur Anmeldung (die Wochenansicht ist im Heimnetz
    absichtlich lesbar – Audit S1, nur Beobachtung)."""
    c = A.app.test_client()
    fremd = {"REMOTE_ADDR": "192.168.1.50"}
    assert c.get("/login", environ_base=fremd).status_code == 200
    r = c.get("/einstellungen", environ_base=fremd)
    assert r.status_code == 302 and "/login" in r.headers["Location"]
    assert c.get("/api/v1/ich", environ_base=fremd).status_code == 401


def test_rauch_anmeldung_eltern(leute):
    c = anmelden(leute["eltern"][0])
    assert api(c, "GET", "/ich").status_code == 200


def test_rauch_anmeldung_kind(leute):
    c = anmelden(leute["kind"][0])
    j = api(c, "GET", "/ich").get_json()
    assert j and str(j.get("id", leute["kind"][0]["id"])) == str(leute["kind"][0]["id"])


def test_rauch_woche(leute):
    r = anmelden(leute["eltern"][0]).get("/woche")
    assert r.status_code == 200 and b"<html" in r.data.lower()


def test_rauch_handy_eltern_und_kind(leute):
    assert anmelden(leute["eltern"][0]).get("/handy").status_code == 200
    assert anmelden(leute["kind"][0]).get("/handy").status_code == 200


def test_rauch_einstellungen(leute):
    s = anmelden(leute["eltern"][0]).get("/einstellungen")
    assert s.status_code == 200 and 'href="/mitnehmen"' in s.get_data(as_text=True)
    assert anmelden(leute["kind"][0]).get("/einstellungen").status_code == 200


def test_rauch_api_grundaufruf(leute):
    c = anmelden(leute["eltern"][0])
    r = api(c, "GET", "/ich")
    assert r.status_code == 200 and r.is_json


def test_rauch_live_zaehler():
    """Live-Kanal (/live) antwortet sofort mit dem aktuellen Zählerstand und gibt seinen Platz wieder frei."""
    r = A.app.test_client().get("/live", buffered=False)
    try:
        erster = next(iter(r.response))
        erster = erster.decode() if isinstance(erster, bytes) else erster
        assert r.status_code == 200 and r.mimetype == "text/event-stream"
        assert erster.startswith("retry: ") and ("id: " in erster or erster.startswith("retry: 5000"))
    finally:
        r.close()


def test_rauch_menue_waechter():
    """Jede Einstellungsseite mit Kurztext steht im Menü (sonst fehlt sie still) und jeder Menüeintrag ist eine echte Seite."""
    import menue as M
    plan = {p for _, _, e in M.MENUE for p, *_ in e}
    routen = {r.rule for r in A.app.url_map.iter_rules()}
    fehlt = sorted(p for p in A.EINST_TEXTE if p in routen and p not in plan and p not in M.OHNE_MENUE)
    assert fehlt == [], fehlt
    tot = sorted(p for p in plan if p.split("?")[0].split("#")[0] not in routen and p.startswith("/"))
    assert tot == [], tot


def test_rauch_grundskript_vorhanden(leute):
    """Die Grundseite bekommt ihre Skripte (static/basis/*.js) – ohne sie ist jede Seite tot."""
    s = anmelden(leute["eltern"][0]).get("/woche").get_data(as_text=True)
    assert "<script>" in s
    basis = Path(A.app.static_folder) / "basis"
    assert basis.is_dir() and any(basis.glob("*.js"))

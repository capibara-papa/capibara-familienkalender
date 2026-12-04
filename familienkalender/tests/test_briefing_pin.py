"""29.11.2026: zwei kleine Korrekturen.

a) Wand-Morgen-Briefing: Familien-Termine (ohne Person) werden EINMAL vorgelesen („Für alle: …“), nicht je Person doppelt.
b) PIN-Seite im Sperr-Zustand zeigt die echte Restzeit („in 2 Minuten“) statt fest „in 5 Minuten“.
"""
import sqlite3
import sys
from datetime import date, datetime

import pytest

from conftest import KOPIE, A, anmelden

DB = KOPIE / "familie/daten/familie.db"


@pytest.mark.parametrize("minuten, erwartet", [(2, "in 2 Minuten noch einmal"), (1, "in 1 Minute noch einmal")])
def test_pin_sperre_zeigt_restzeit(leute, monkeypatch, minuten, erwartet):
    papa = anmelden(leute["eltern"][0])
    monkeypatch.setattr(A, "anmelde_stand", lambda name: {"gesperrt": True, "rest_versuche": 0, "rest_minuten": minuten})
    seite = papa.get("/pin?weiter=/system").get_data(as_text=True)
    assert "Gesperrt" in seite and erwartet in seite, seite[-2000:]
    assert "in 5 Minuten" not in seite

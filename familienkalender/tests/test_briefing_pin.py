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


def test_morgen_briefing_familien_termine_einmal(leute):
    if datetime.now().strftime("%H:%M") >= "23:50":
        pytest.skip("kurz vor Mitternacht – die Prüf-Termine lägen schon in der Vergangenheit")
    sp = sys.modules["bereich_sprache"]
    heute = date.today().isoformat()
    con = sqlite3.connect(DB, timeout=20)
    fam = con.execute("INSERT INTO termine (titel, start, ende) VALUES ('Prüf-Familienfest', ?, ?)",
                      (heute + "T23:58", heute + "T23:59")).lastrowid
    eigen = con.execute("INSERT INTO termine (titel, person_id, start, ende) VALUES ('Prüf-Eigensache', ?, ?, ?)",
                        (leute["eltern"][0]["id"], heute + "T23:56", heute + "T23:57")).lastrowid
    con.commit()
    try:
        assert ("23:58", "Prüf-Familienfest") in sp.familien_termine_heute()
        assert all(t != "Prüf-Eigensache" for _, t in sp.familien_termine_heute())   # nur Termine ohne Person
        text, _ = sp.morgen_text("butler")
        assert text.count("Prüf-Familienfest") == 1, text
        assert "Für alle: " in text and "um 23:58: Prüf-Familienfest" in text, text
        assert text.index("Für alle: ") < text.index("Prüf-Familienfest")
        assert text.count("Prüf-Eigensache") <= 1 and "Heute stehen keine Termine an." not in text
    finally:
        con.execute("DELETE FROM termine WHERE id IN (?, ?)", (fam, eigen))
        con.commit()
        con.close()


@pytest.mark.parametrize("minuten, erwartet", [(2, "in 2 Minuten noch einmal"), (1, "in 1 Minute noch einmal")])
def test_pin_sperre_zeigt_restzeit(leute, monkeypatch, minuten, erwartet):
    papa = anmelden(leute["eltern"][0])
    monkeypatch.setattr(A, "anmelde_stand", lambda name: {"gesperrt": True, "rest_versuche": 0, "rest_minuten": minuten})
    seite = papa.get("/pin?weiter=/system").get_data(as_text=True)
    assert "Gesperrt" in seite and erwartet in seite, seite[-2000:]
    assert "in 5 Minuten" not in seite

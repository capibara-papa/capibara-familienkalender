"""Test-Grundlage: frische Datenbank mit dem Aufbau der echten familie.db (ohne Daten).

ZWECK:          Jeder Test bekommt eine eigene, leere Datenbank mit 4 erfundenen Personen.
VERANTWORTUNG:  Nur Testdaten – niemals echte Familiendaten.
ZUSAMMENSPIEL:  schema_bestand.sql = Struktur der echten DB (per ``.schema`` exportiert).
GRUNDREGELN:    Grundlage für die Tests aller Regeln.
"""

import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER.parent))

from familyos import migration  # noqa: E402

HEUTE = date.today()
GESTERN = HEUTE - timedelta(days=1)
MORGEN = HEUTE + timedelta(days=1)


def neue_db(pfad, migrieren=True, vorher=None):
    con = sqlite3.connect(pfad, isolation_level=None)  # wie die App: Transaktionen selbst steuern
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript((HIER / "schema_bestand.sql").read_text(encoding="utf-8"))
    for name, rolle in [("Papa", "eltern"), ("Mama", "eltern"), ("Kind1", "kind"), ("Kind2", "kind")]:
        con.execute("INSERT INTO personen (name, benutzername, passwort_hash, rolle) VALUES (?, ?, 'x', ?)",
                    (name, name.lower(), rolle))
    if vorher:
        vorher(con)
    if migrieren:
        migration.ausfuehren(con)
        con.execute("UPDATE personen SET ist_papa = 1 WHERE name = 'Papa'")
    return con


@pytest.fixture
def con(tmp_path):
    c = neue_db(tmp_path / "test.db")
    yield c
    c.close()


@pytest.fixture
def leute(con):
    return {z["name"]: z for z in con.execute("SELECT * FROM personen")}


def termin(con, person_id, start, ende=None, wiederholung=None, bis=None, titel="Test"):
    ende = ende or start
    cur = con.execute("INSERT INTO termine (titel, person_id, start, ende, ganztaegig, wiederholung, "
                      "wiederholung_bis) VALUES (?, ?, ?, ?, 0, ?, ?)",
                      (titel, person_id, start, ende, wiederholung, bis))
    return cur.lastrowid


def aufgabe(con, person_id, faellig, erledigt=0, erledigt_am=None, titel="Zimmer aufräumen"):
    cur = con.execute("INSERT INTO aufgaben (titel, person_id, faellig, erledigt, erledigt_am) "
                      "VALUES (?, ?, ?, ?, ?)", (titel, person_id, faellig, erledigt, erledigt_am))
    return cur.lastrowid

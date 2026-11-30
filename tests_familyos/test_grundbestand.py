"""Neuinstallation (Strukturierung A4, 29.11.2026): Eine LEERE Datenbank muss sich vollständig aufbauen lassen.

Vorher lagen Tabellen wie einstellungen, historie oder countdowns nur in der laufenden Datenbank; die Migrationen 1-13
setzen sie voraus → eine Neuinstallation brach mit „no such table“ ab.
"""
import sqlite3

from familyos import migration


def _leer(pfad, wie_db_py=True):
    con = sqlite3.connect(pfad, isolation_level=None)
    if wie_db_py:   # db.initialisieren() legt personen/aufgaben/termine in Urform an, BEVOR die Migration läuft
        con.executescript("""
            CREATE TABLE personen (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, benutzername TEXT NOT NULL UNIQUE,
                passwort_hash TEXT NOT NULL, rolle TEXT NOT NULL CHECK (rolle IN ('eltern','kind')), farbe TEXT NOT NULL DEFAULT '#4f8cff',
                emoji TEXT DEFAULT '🙂', bild TEXT, geburtstag TEXT, punkte INTEGER NOT NULL DEFAULT 0);
            CREATE TABLE termine (id INTEGER PRIMARY KEY AUTOINCREMENT, titel TEXT NOT NULL, beschreibung TEXT, person_id INTEGER,
                start TEXT NOT NULL, ende TEXT NOT NULL, ganztaegig INTEGER NOT NULL DEFAULT 0, wichtigkeit INTEGER NOT NULL DEFAULT 4,
                erinnerung1_min INTEGER, erinnerung2_min INTEGER, wiederholung TEXT, ferien_pausieren INTEGER NOT NULL DEFAULT 0,
                quelle_id INTEGER, erstellt_von INTEGER, erstellt_am TEXT NOT NULL DEFAULT (datetime('now','localtime')));
        """)
    return con


def _spalten(con, t):
    return {z[1] for z in con.execute(f"PRAGMA table_info({t})")}


def test_leere_datenbank_wird_vollstaendig_aufgebaut(tmp_path):
    con = _leer(tmp_path / "neu.db")
    assert migration.ausfuehren(con) == list(range(1, migration.ZIEL_VERSION + 1))
    tabellen = {z[0] for z in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    for t in ("einstellungen", "historie", "kalender_quellen", "externe_termine", "ferien", "belohnungen",
              "einloesungen", "diashow_fotos", "countdowns", "event_proposals"):
        assert t in tabellen, t
    # Spalten, die es sonst nirgends im Code gibt, kommen auch in die Urform-Tabellen von db.py
    assert {"ferien_land", "pin_hash", "pin_fehler", "zuletzt_aktiv"} <= _spalten(con, "personen")
    assert {"wochentage", "wiederholung_bis"} <= _spalten(con, "termine")
    # Schutz der Historie ist aktiv
    trigger = {z[0] for z in con.execute("SELECT name FROM sqlite_master WHERE type='trigger'")}
    assert {"historie_kein_update", "historie_loeschen_nur_alt"} <= trigger


def test_ganz_leere_datei_ohne_db_py(tmp_path):
    con = _leer(tmp_path / "ganz_leer.db", wie_db_py=False)
    migration.ausfuehren(con)
    assert "personen" in {z[0] for z in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}


def test_bestehende_datenbank_bleibt_unberuehrt(tmp_path):
    """Schema-Stand > 0: der Grundbestand läuft NICHT (die echte Datenbank steht auf 13)."""
    con = _leer(tmp_path / "alt.db")
    migration.ausfuehren(con)
    con.execute("ALTER TABLE einstellungen RENAME TO einstellungen_weg")   # Prüfstein: würde der Grundbestand neu anlegen
    assert migration.ausfuehren(con) == []
    assert "einstellungen" not in {z[0] for z in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}

import sqlite3
from pathlib import Path

DB_PFAD = Path.home() / "familie" / "daten" / "familie.db"


class _Verbindung(sqlite3.Connection):
    """Verbindung, die zu einem Seitenaufruf gehoeren kann.

    Solange sie gemeinsam genutzt wird, tut close() nichts: Der bestehende Code
    ruft an vielen Stellen close() auf, soll die Verbindung aber nicht wirklich
    schliessen. Am Ende des Seitenaufrufs wird sie von Flask geschlossen.
    """
    gemeinsam = False

    def close(self):
        if not self.gemeinsam:
            super().close()

    def wirklich_schliessen(self):
        super().close()


def _neue_verbindung():
    con = sqlite3.connect(DB_PFAD, factory=_Verbindung)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def verbindung():
    """Die Verbindung dieses Seitenaufrufs - ausserhalb davon eine eigene."""
    try:
        from flask import g, has_app_context
        if has_app_context():
            con = getattr(g, "familie_db", None)
            if con is None:
                con = _neue_verbindung()
                con.gemeinsam = True
                g.familie_db = con
            return con
    except Exception:
        pass  # kein Flask zur Hand: ganz normale Verbindung
    return _neue_verbindung()


def schliessen(fehler=None):
    """Wird am Ende jedes Seitenaufrufs gerufen (siehe app.py)."""
    try:
        from flask import g
        con = g.pop("familie_db", None)
    except Exception:
        con = None
    if con is not None:
        try:
            con.wirklich_schliessen()
        except Exception:
            pass


def initialisieren():
    con = verbindung()
    con.executescript("""
    CREATE TABLE IF NOT EXISTS personen (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        benutzername TEXT NOT NULL UNIQUE,
        passwort_hash TEXT NOT NULL,
        rolle TEXT NOT NULL CHECK (rolle IN ('eltern', 'kind')),
        farbe TEXT NOT NULL DEFAULT '#4f8cff',
        emoji TEXT DEFAULT '🙂',
        bild TEXT,
        geburtstag TEXT,
        punkte INTEGER NOT NULL DEFAULT 0
    );

    CREATE TABLE IF NOT EXISTS aufgaben (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        titel TEXT NOT NULL,
        person_id INTEGER NOT NULL REFERENCES personen(id) ON DELETE CASCADE,
        faellig TEXT NOT NULL,
        punkte INTEGER NOT NULL DEFAULT 1,
        erledigt INTEGER NOT NULL DEFAULT 0,
        erledigt_am TEXT,
        wiederholung TEXT
    );

    CREATE TABLE IF NOT EXISTS termine (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        titel TEXT NOT NULL,
        beschreibung TEXT,
        person_id INTEGER REFERENCES personen(id) ON DELETE CASCADE,
        start TEXT NOT NULL,
        ende TEXT NOT NULL,
        ganztaegig INTEGER NOT NULL DEFAULT 0,
        wichtigkeit INTEGER NOT NULL DEFAULT 4 CHECK (wichtigkeit BETWEEN 1 AND 6),
        erinnerung1_min INTEGER,
        erinnerung2_min INTEGER,
        wiederholung TEXT,
        ferien_pausieren INTEGER NOT NULL DEFAULT 0,
        quelle_id INTEGER,
        erstellt_von INTEGER REFERENCES personen(id) ON DELETE SET NULL,
        erstellt_am TEXT NOT NULL DEFAULT (datetime('now','localtime'))
    );
    """)
    con.commit()
    con.close()


if __name__ == "__main__":
    initialisieren()
    print("Datenbank angelegt.")

# Schritt 229: Tabelle "aufgaben" für freie Aufgaben vorbereiten
# Wird bei jedem Start der App aufgerufen, arbeitet aber nur, solange der Umbau fehlt.
# Neu: person_id darf leer sein (= noch frei), Spalte "frei" (1 = ursprünglich freie
# Aufgabe) und "uebernommen_am" (wann sie sich jemand genommen hat).

# Bekannte Spalten in fester Reihenfolge; unbekannte (spätere) Spalten werden mitgenommen
FEST = [
    ("id", "INTEGER PRIMARY KEY AUTOINCREMENT"),
    ("titel", "TEXT NOT NULL"),
    ("person_id", "INTEGER REFERENCES personen(id) ON DELETE CASCADE"),  # jetzt ohne NOT NULL
    ("faellig", "TEXT NOT NULL"),
    ("punkte", "INTEGER NOT NULL DEFAULT 1"),
    ("erledigt", "INTEGER NOT NULL DEFAULT 0"),
    ("erledigt_am", "TEXT"),
    ("wiederholung", "TEXT"),
    ("beschreibung", "TEXT"),
    ("uhrzeit", "TEXT"),
    ("erstellt_am", "TEXT"),
    ("erstellt_von", "INTEGER"),
    ("folge_id", "INTEGER"),
    ("frei", "INTEGER NOT NULL DEFAULT 0"),
    ("uebernommen_am", "TEXT"),
]


def _fertig(con):
    """True, wenn die Tabelle schon umgebaut ist."""
    info = {z[1]: z for z in con.execute("PRAGMA table_info(aufgaben)")}
    return ("frei" in info and "uebernommen_am" in info
            and "person_id" in info and info["person_id"][3] == 0)


def ausfuehren(con):
    """Baut die Tabelle um. Rückgabe: True = umgebaut, False = war schon fertig."""
    if _fertig(con):
        return False
    con.commit()
    con.execute("PRAGMA foreign_keys = OFF")  # nötig für den Tabellen-Umbau (geht nur außerhalb einer Transaktion)
    try:
        con.execute("BEGIN IMMEDIATE")        # Schreibsperre: zwei Arbeiter starten gleichzeitig
        if _fertig(con):                      # der andere Arbeiter war schneller
            con.rollback()
            return False
        alt = [(z[1], z[2]) for z in con.execute("PRAGMA table_info(aufgaben)")]
        alt_namen = [n for n, _ in alt]
        bekannt = {n for n, _ in FEST}
        spalten = list(FEST) + [(n, t or "TEXT") for n, t in alt if n not in bekannt]
        vorher = con.execute("SELECT COUNT(*) FROM aufgaben").fetchone()[0]
        zaehler = con.execute("SELECT seq FROM sqlite_sequence WHERE name = 'aufgaben'").fetchone()
        con.execute("DROP TABLE IF EXISTS aufgaben_neu")
        con.execute("CREATE TABLE aufgaben_neu (" + ", ".join(f"{n} {t}" for n, t in spalten) + ")")
        gemeinsam = ", ".join(n for n, _ in spalten if n in alt_namen)
        con.execute(f"INSERT INTO aufgaben_neu ({gemeinsam}) SELECT {gemeinsam} FROM aufgaben")
        con.execute("DROP TABLE aufgaben")
        con.execute("ALTER TABLE aufgaben_neu RENAME TO aufgaben")
        if zaehler:
            # Nummern gelöschter Aufgaben nie neu vergeben (die Punkte-Buchungen verweisen darauf)
            con.execute("UPDATE sqlite_sequence SET seq = MAX(seq, ?) WHERE name = 'aufgaben'", (zaehler[0],))
        con.execute("CREATE INDEX IF NOT EXISTS aufgaben_frei ON aufgaben (frei, person_id, erledigt)")
        nachher = con.execute("SELECT COUNT(*) FROM aufgaben").fetchone()[0]
        kaputt = con.execute("PRAGMA foreign_key_check").fetchall()
        if nachher != vorher or kaputt:
            raise RuntimeError("Umbau der Aufgaben-Tabelle passt nicht - nichts geändert.")
        con.commit()
        return True
    except Exception:
        con.rollback()
        raise
    finally:
        con.execute("PRAGMA foreign_keys = ON")

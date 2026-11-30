# Schritt 228: einmaliger Abgleich der Punkte-Buchungen
# Wird bei jedem Start der App aufgerufen, arbeitet aber nur ein einziges Mal
# (Merker in der Tabelle punkte_meta).


def ausfuehren(con):
    """Ergänzt fehlende Spalten und macht aus dem Altbestand ein sauberes Buchungsjournal.

    Rückgabe: Liste (person_id, stand_vorher, stand_nachher) oder None, wenn schon erledigt.
    """
    con.execute("BEGIN IMMEDIATE")  # Schreibsperre: zwei Arbeiter starten gleichzeitig
    try:
        # Tabelle anlegen, falls sie (bei einer ganz neuen Installation) noch fehlt
        con.execute(
            "CREATE TABLE IF NOT EXISTS punkte_buchungen ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, "
            "person_id INTEGER NOT NULL REFERENCES personen(id) ON DELETE CASCADE, "
            "zeit TEXT NOT NULL DEFAULT (datetime('now','localtime')), "
            "punkte INTEGER NOT NULL, grund TEXT, art TEXT NOT NULL, von TEXT, "
            "aufgabe_id INTEGER, gewuenscht INTEGER)")
        spalten = {z[1] for z in con.execute("PRAGMA table_info(punkte_buchungen)")}
        if "aufgabe_id" not in spalten:   # zu welcher Aufgabe gehört die Buchung
            con.execute("ALTER TABLE punkte_buchungen ADD COLUMN aufgabe_id INTEGER")
        if "gewuenscht" not in spalten:   # gewünschte Menge, falls weniger gebucht wurde
            con.execute("ALTER TABLE punkte_buchungen ADD COLUMN gewuenscht INTEGER")
        con.execute("CREATE INDEX IF NOT EXISTS punkte_buchungen_person "
                    "ON punkte_buchungen (person_id, zeit)")
        con.execute("CREATE TABLE IF NOT EXISTS punkte_meta (schluessel TEXT PRIMARY KEY, wert TEXT)")
        # 29.11.2026 (Punkte zurücksetzen, bereich_punkte.py): Schnappschuss je Zurücksetzen für „↩ Rückgängig“.
        # mengen = JSON {person_id: abgezogene Menge}; rueckgaengig_am gesetzt = schon zurückgenommen (nur einmal).
        con.execute("CREATE TABLE IF NOT EXISTS punkte_reset (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                    "zeit TEXT NOT NULL DEFAULT (datetime('now','localtime')), von TEXT, wer TEXT NOT NULL, "
                    "mengen TEXT NOT NULL, rueckgaengig_am TEXT, rueckgaengig_von TEXT)")
        if con.execute("SELECT 1 FROM punkte_meta WHERE schluessel = 'abgleich228'").fetchone():
            con.commit()
            return None

        # 1) Erledigte Aufgaben nachtragen (bisher standen sie nicht im Verlauf)
        offen = con.execute(
            "SELECT id, titel, person_id, punkte, erledigt_am FROM aufgaben "
            "WHERE erledigt = 1 AND punkte != 0 AND id NOT IN "
            "(SELECT aufgabe_id FROM punkte_buchungen WHERE aufgabe_id IS NOT NULL)").fetchall()
        for a in offen:
            con.execute(
                "INSERT INTO punkte_buchungen (person_id, zeit, punkte, grund, art, aufgabe_id) "
                "VALUES (?, COALESCE(?, datetime('now','localtime')), ?, ?, 'aufgabe', ?)",
                (a[2], a[4], a[3], a[1], a[0]))

        # 2) Alles in zeitlicher Reihenfolge nachrechnen: nie unter 0,
        #    abgeschnittene Abzüge bekommen ihre echte Menge
        bericht = []
        for p in con.execute("SELECT id, punkte FROM personen").fetchall():
            stand = 0
            zeilen = con.execute(
                "SELECT id, punkte, gewuenscht FROM punkte_buchungen "
                "WHERE person_id = ? ORDER BY zeit, id", (p[0],)).fetchall()
            for b in zeilen:
                wunsch = b[2] if b[2] is not None else b[1]
                echt = wunsch if stand + wunsch >= 0 else -stand
                if echt != b[1]:
                    con.execute("UPDATE punkte_buchungen SET punkte = ?, gewuenscht = ? WHERE id = ?",
                                (echt, wunsch, b[0]))
                stand += echt
            if stand != p[1]:
                # Rest, der sich nicht mehr erklären lässt (z. B. früher gelöschte Aufgaben)
                con.execute(
                    "INSERT INTO punkte_buchungen (person_id, punkte, grund, art, von) "
                    "VALUES (?, ?, 'Abgleich Altbestand', 'abgleich', 'System')", (p[0], p[1] - stand))
                stand = p[1]
            con.execute("UPDATE personen SET punkte = ? WHERE id = ?", (stand, p[0]))
            bericht.append((p[0], p[1], stand))
        con.execute("INSERT INTO punkte_meta (schluessel, wert) VALUES ('abgleich228', datetime('now','localtime'))")
        con.commit()
        return bericht
    except Exception:
        con.rollback()
        raise

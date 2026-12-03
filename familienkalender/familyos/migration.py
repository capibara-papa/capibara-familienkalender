"""Versionierte Datenbank-Erweiterung für FamilyOS.

ZWECK:          Ergänzt die bestehende familie.db um alle Tabellen, Spalten und Trigger,
                die FamilyOS braucht – ohne Bestehendes zu löschen oder umzubenennen.
VERANTWORTUNG:  Schema-Version in ``familyos_meta``; jede Version läuft genau einmal.
ZUSAMMENSPIEL:  Aufgerufen von ``familyos.einbinden`` beim Start der App und von den Tests.
GRUNDREGELN:    1 (Modul Kalender fest), 2 (event_proposals), 3 (Lösch-Rechte fest bei Eltern),
                4 (vergangene Tage schreibgeschützt), 5 (Protokoll-Sperre + Siegel),
                7 (Rechte/Module in der Datenbank).
"""

ZIEL_VERSION = 14

# Tonnen-Erkennung für MüllALARM (Regel 7: in der Datenbank, nicht im Code fest verdrahtet).
# muster = Wörter im Termin-Titel (klein geschrieben, durch | getrennt).
MUELL_TONNEN = [
    # muster,                                   tonne,            farbe,     emoji, reihenfolge
    ("rest|grau|schwarz",                       "Restmüll",       "#5f6b73", "⚫", 1),
    ("bio|braun|grün|kompost",                  "Biotonne",       "#8d6e63", "🟤", 2),
    ("papier|pappe|blau|altpapier",             "Papiertonne",    "#1e88e5", "🔵", 3),
    ("gelb|wertstoff|verpackung|lvp",           "Gelbe Tonne",    "#fbc02d", "🟡", 4),
    ("glas",                                    "Altglas",        "#43a047", "🟢", 5),
    ("schadstoff|problem",                      "Schadstoffe",    "#e53935", "🔴", 6),
    ("sperr",                                   "Sperrmüll",      "#6d4c41", "🛋️", 7),
]

# Gleiche Rechnung wie historie_tage() in app.py: Einstellung "historie_tage",
# Standard 14, erlaubt 7..365. Nur so passen die Löschungen der bestehenden App
# und die Sperre zusammen (sonst schlüge jeder Protokolleintrag fehl).
_AUFBEWAHRUNG_SQL = (
    "max(7, min(365, coalesce(cast((SELECT wert FROM einstellungen "
    "WHERE schluessel = 'historie_tage') AS INTEGER), 14)))"
)

# Rechte mit Startwerten = heutiges Verhalten (+ neues Kinder-Recht laut Grundregel 2).
# fest=1: per Grundregel unveränderlich (nur Eltern), auch nicht per Einstellung.
RECHTE = [
    # schluessel,                beschreibung,                                         fest, eltern, kind
    ("termine_anlegen",          "Termine für beliebige Personen direkt anlegen",       0, 1, 0),
    ("termine_eigene_anlegen",   "Eigene Termine (nur für sich selbst) direkt anlegen", 0, 1, 1),
    ("termine_vorschlagen",      "Termine für andere als Vorschlag einreichen",         0, 1, 1),
    ("termine_bearbeiten",       "Termine bearbeiten",                                  0, 1, 0),
    ("termine_loeschen",         "Termine löschen",                                     1, 1, 0),
    ("vorschlaege_entscheiden",  "Termin-Vorschläge annehmen oder ablehnen",            0, 1, 0),
    ("aufgaben_anlegen",         "Aufgaben anlegen",                                    0, 1, 0),
    ("aufgaben_eigene_abhaken",  "Eigene Aufgaben abhaken",                             0, 1, 1),
    ("aufgaben_alle_abhaken",    "Aufgaben aller Personen abhaken",                     0, 1, 0),
    ("aufgaben_loeschen",        "Aufgaben löschen",                                    1, 1, 0),
]

MODULE = [
    # schluessel,     name,                       position, fest
    ("kalender",      "Kalender",                 1, 1),
    ("aufgaben",      "Aufgaben & Punkte",        2, 0),
    ("essen",         "Essen, Rezepte & Einkauf", 3, 0),
    ("schule",        "Schule & Packliste",       4, 0),
    ("fotos",         "Fotos & Bildschirmschoner", 5, 0),
    ("geburtstage",   "Geburtstage & Countdowns", 6, 0),
    ("musik",         "Musik",                    7, 0),
]


# Supermarkt-Bereiche (G12): Reihenfolge = typischer Weg durch den Laden. Stichwörter als Regex,
# geprüft gegen den kleingeschriebenen Artikelnamen. Änderbar in der Datenbank (Grundregel 7).
EINKAUF_BEREICHE = [
    ("Obst & Gemüse", "🥦", 1, r"apfel|äpfel|banane|birne|traube|zitrone|orange|beere|kiwi|melone|obst|salat|gurke|"
     r"tomate(?!nmark)|paprika(?!pulver)|zwiebel|knoblauch|kartoffel|möhre|karotte|zucchini|brokkoli|blumenkohl|spinat|lauch|porree|"
     r"pilz|champignon|kohl|kräuter|petersilie|basilikum|schnittlauch|ingwer|avocado|mais|erbse|bohne|sellerie|kürbis|gemüse"),
    ("Brot & Backwaren", "🥖", 2, r"brot|brötchen|toast|baguette|croissant|semmel|laugen|kuchen|wraps?|tortilla"),
    ("Kühlregal", "🧀", 3, r"milch|butter|käse|joghurt|quark|sahne|schmand|frischkäse|mozzarella|parmesan|feta|"
     r"\beier?\b|\bei\b|margarine|crème|creme fra|schlagsahne|kefir|skyr|pudding|feta|hefe"),
    ("Fleisch & Fisch", "🥩", 4, r"fleisch|hack|hähnchen|huhn|pute|rind|schwein|schnitzel|wurst|würstchen|salami|"
     r"schinken|speck|bacon|lachs|fisch|thunfisch|garnele|filet|bratwurst|frikadelle"),
    ("Tiefkühl", "🧊", 5, r"tiefkühl|tk-|tk |\beis\b|pizza|pommes|fischstäbchen|spinat tk"),
    ("Vorrat & Konserven", "🥫", 6, r"nudel|spaghetti|penne|reis|mehl|zucker|\bsalz\b|pfeffer|gewürz|öl\b|essig|dose|"
     r"passierte|tomatenmark|brühe|linsen|kichererbse|haferflocken|müsli|cornflakes|honig|marmelade|nutella|"
     r"ketchup|senf|mayo|soße|sauce|backpulver|vanille|kakao|paprikapulver|curry|oregano|zimt|stärke|semmelbrösel"),
    ("Getränke", "🧃", 7, r"wasser|saft|cola|limo|sprudel|bier|wein|kaffee|\btee\b|schorle|kakao-?getränk"),
    ("Süßes & Snacks", "🍫", 8, r"schoko|keks|chips|gummi|bonbon|süß|riegel|popcorn|nüsse|salzstangen"),
    ("Drogerie & Haushalt", "🧻", 9, r"toilettenpapier|klopapier|küchenrolle|taschentuch|spülmittel|waschmittel|"
     r"zahnpasta|shampoo|seife|duschgel|müllbeutel|folie|alufolie|backpapier|schwamm|windel|creme|deo"),
]

# Erweiterbare Schnellliste (G11): häufige Artikel zum Antippen.
EINKAUF_SCHNELL = [("Milch", "🥛"), ("Brot", "🍞"), ("Eier", "🥚"), ("Butter", "🧈"), ("Käse", "🧀"),
                   ("Joghurt", "🥣"), ("Bananen", "🍌"), ("Äpfel", "🍎"), ("Tomaten", "🍅"), ("Gurke", "🥒"),
                   ("Nudeln", "🍝"), ("Reis", "🍚"), ("Kaffee", "☕"), ("Wasser", "💧"),
                   ("Toilettenpapier", "🧻"), ("Müllbeutel", "🗑️")]


# Schule (E1–E3): Fächer mit Emoji, Farbe und dem, was man für das Fach einpacken muss.
SCHUL_FAECHER = [
    ("Mathe", "📐", "#3F7FD9", "Geodreieck\nTaschenrechner"),
    ("Deutsch", "📖", "#D94F4F", ""),
    ("Englisch", "🇬🇧", "#7A5AE0", ""),
    ("Sachunterricht", "🌱", "#4CAF50", ""),
    ("Biologie", "🧬", "#2E9D6B", ""),
    ("Erdkunde", "🌍", "#2A9DB5", "Atlas"),
    ("Geschichte", "🏛️", "#A0703C", ""),
    ("Physik", "⚛️", "#5C6BC0", ""),
    ("Chemie", "🧪", "#26A69A", ""),
    ("Französisch", "🇫🇷", "#3949AB", ""),
    ("Latein", "🏺", "#8D6E63", ""),
    ("Informatik", "💻", "#546E7A", ""),
    ("Religion", "🕊️", "#9575CD", ""),
    ("Kunst", "🎨", "#EC407A", "Malkasten\nKittel"),
    ("Musik", "🎵", "#FF7043", "Flöte"),
    ("Sport", "⚽", "#43A047", "Sportzeug\nTurnschuhe\nTrinkflasche"),
    ("Schwimmen", "🏊", "#039BE5", "Badesachen\nHandtuch\nDuschgel"),
]

# Packregeln: Stichwort im Termin (eigener oder WebUntis-Kalender) → was eingepackt werden muss.
PACK_REGELN = [
    (r"schwimm", "Badesachen\nHandtuch"),
    (r"ausflug|wandertag|exkursion", "Proviant\nTrinkflasche\nRegenjacke"),
    (r"klassenfahrt", "Koffer\nKrankenkassenkarte"),
    (r"theater|kino|museum", "Geld"),
    (r"turnier|handball|fußball|training", "Sportzeug\nTrinkflasche"),
    (r"klassenarbeit|test\b|klausur", "Federmappe\nTaschenrechner"),
]

# Typische Unterrichtszeiten (Stunde 1–8); änderbar in der Einstellung 'schul_zeiten'.
SCHUL_ZEITEN = "08:00-08:45;08:50-09:35;09:55-10:40;10:45-11:30;11:45-12:30;12:35-13:20;13:30-14:15;14:15-15:00"


def _spalten(con, tabelle):
    return {z[1] for z in con.execute(f"PRAGMA table_info({tabelle})")}


def _spalte_ergaenzen(con, tabelle, spalte, definition):
    if spalte not in _spalten(con, tabelle):
        con.execute(f"ALTER TABLE {tabelle} ADD COLUMN {spalte} {definition}")


def _version_1(con):
    """Grundgerüst: Regeln 1–5 und 7, Mehrfach-Personen, Vorschläge, Serien-Ausnahmen."""
    # --- Mehrere Personen je Termin/Aufgabe (C10). Leer = altes Verhalten über person_id;
    #     person_id IS NULL bedeutet wie bisher "alle" (Familienbalken, E12).
    con.execute("CREATE TABLE IF NOT EXISTS termin_personen ("
                "termin_id INTEGER NOT NULL REFERENCES termine(id) ON DELETE CASCADE, "
                "person_id INTEGER NOT NULL REFERENCES personen(id) ON DELETE CASCADE, "
                "PRIMARY KEY (termin_id, person_id))")
    con.execute("CREATE TABLE IF NOT EXISTS aufgabe_personen ("
                "aufgabe_id INTEGER NOT NULL REFERENCES aufgaben(id) ON DELETE CASCADE, "
                "person_id INTEGER NOT NULL REFERENCES personen(id) ON DELETE CASCADE, "
                "PRIMARY KEY (aufgabe_id, person_id))")

    # --- Termin-Vorschläge (Grundregel 2)
    con.execute("CREATE TABLE IF NOT EXISTS event_proposals ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "ersteller_id INTEGER NOT NULL REFERENCES personen(id) ON DELETE CASCADE, "
                "daten_json TEXT NOT NULL, "
                "status TEXT NOT NULL DEFAULT 'offen' CHECK (status IN ('offen','angenommen','abgelehnt')), "
                "erstellt TEXT NOT NULL DEFAULT (datetime('now','localtime')), "
                "entschieden_von INTEGER REFERENCES personen(id) ON DELETE SET NULL, "
                "entschieden_am TEXT, "
                "termin_id INTEGER REFERENCES termine(id) ON DELETE SET NULL)")

    # --- Serien: einzelne Termine aus der Kette lösen (C17), freie Intervalle (C16)
    con.execute("CREATE TABLE IF NOT EXISTS termin_ausnahmen ("
                "termin_id INTEGER NOT NULL REFERENCES termine(id) ON DELETE CASCADE, "
                "datum TEXT NOT NULL, "
                "art TEXT NOT NULL CHECK (art IN ('entfaellt','verschoben')), "
                "neu_start TEXT, neu_ende TEXT, "
                "PRIMARY KEY (termin_id, datum))")
    _spalte_ergaenzen(con, "termine", "intervall_tage", "INTEGER")

    # --- Kleinere Ergänzungen
    _spalte_ergaenzen(con, "countdowns", "uhrzeit", "TEXT")                      # C25
    con.execute("CREATE TABLE IF NOT EXISTS termin_kommentare ("                  # C26
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "termin_id INTEGER NOT NULL REFERENCES termine(id) ON DELETE CASCADE, "
                "person_id INTEGER REFERENCES personen(id) ON DELETE SET NULL, "
                "text TEXT NOT NULL, zeit TEXT NOT NULL DEFAULT (datetime('now','localtime')))")
    for spalte, definition in [("ist_papa", "INTEGER NOT NULL DEFAULT 0"),        # E13
                               ("tour_erledigt", "INTEGER NOT NULL DEFAULT 0"),   # H10
                               ("notizen", "TEXT"),                               # D4
                               ("steckbrief_json", "TEXT")]:                      # D4
        _spalte_ergaenzen(con, "personen", spalte, definition)
    for spalte, definition in [("gelb_ab_min", "INTEGER"), ("rot_ab_min", "INTEGER"),
                               ("schlummer_bis", "TEXT")]:                        # F4
        _spalte_ergaenzen(con, "aufgaben", spalte, definition)
    con.execute("CREATE TABLE IF NOT EXISTS feature_requests ("                   # K10
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "person_id INTEGER REFERENCES personen(id) ON DELETE SET NULL, "
                "text TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'neu', "
                "zeit TEXT NOT NULL DEFAULT (datetime('now','localtime')))")

    # --- Rechte / Kompetenz-Matrix (Regel 7) mit festen Lösch-Rechten (Regel 3)
    con.execute("CREATE TABLE IF NOT EXISTS rechte ("
                "schluessel TEXT PRIMARY KEY, beschreibung TEXT NOT NULL, "
                "fest INTEGER NOT NULL DEFAULT 0)")
    con.execute("CREATE TABLE IF NOT EXISTS rollen_rechte ("
                "rolle TEXT NOT NULL, recht TEXT NOT NULL REFERENCES rechte(schluessel), "
                "erlaubt INTEGER NOT NULL, PRIMARY KEY (rolle, recht))")
    con.execute("CREATE TABLE IF NOT EXISTS person_rechte ("
                "person_id INTEGER NOT NULL REFERENCES personen(id) ON DELETE CASCADE, "
                "recht TEXT NOT NULL REFERENCES rechte(schluessel), "
                "erlaubt INTEGER NOT NULL, PRIMARY KEY (person_id, recht))")
    for schluessel, beschreibung, fest, eltern, kind in RECHTE:
        con.execute("INSERT OR IGNORE INTO rechte VALUES (?, ?, ?)", (schluessel, beschreibung, fest))
        con.execute("INSERT OR IGNORE INTO rollen_rechte VALUES ('eltern', ?, ?)", (schluessel, eltern))
        con.execute("INSERT OR IGNORE INTO rollen_rechte VALUES ('kind', ?, ?)", (schluessel, kind))
    # Feste Rechte dürfen nie an Nicht-Eltern vergeben werden – auch nicht direkt in der Datenbank.
    con.execute("CREATE TRIGGER IF NOT EXISTS familyos_feste_rechte_rolle "
                "BEFORE INSERT ON rollen_rechte "
                "WHEN NEW.erlaubt = 1 AND NEW.rolle <> 'eltern' "
                "AND (SELECT fest FROM rechte WHERE schluessel = NEW.recht) = 1 "
                "BEGIN SELECT RAISE(ABORT, 'Grundregel 3: nur Eltern duerfen loeschen'); END")
    con.execute("CREATE TRIGGER IF NOT EXISTS familyos_feste_rechte_rolle_upd "
                "BEFORE UPDATE ON rollen_rechte "
                "WHEN NEW.erlaubt = 1 AND NEW.rolle <> 'eltern' "
                "AND (SELECT fest FROM rechte WHERE schluessel = NEW.recht) = 1 "
                "BEGIN SELECT RAISE(ABORT, 'Grundregel 3: nur Eltern duerfen loeschen'); END")
    con.execute("CREATE TRIGGER IF NOT EXISTS familyos_feste_rechte_person "
                "BEFORE INSERT ON person_rechte "
                "WHEN NEW.erlaubt = 1 "
                "AND (SELECT fest FROM rechte WHERE schluessel = NEW.recht) = 1 "
                "AND (SELECT rolle FROM personen WHERE id = NEW.person_id) <> 'eltern' "
                "BEGIN SELECT RAISE(ABORT, 'Grundregel 3: nur Eltern duerfen loeschen'); END")
    con.execute("CREATE TRIGGER IF NOT EXISTS familyos_feste_rechte_person_upd "
                "BEFORE UPDATE ON person_rechte "
                "WHEN NEW.erlaubt = 1 "
                "AND (SELECT fest FROM rechte WHERE schluessel = NEW.recht) = 1 "
                "AND (SELECT rolle FROM personen WHERE id = NEW.person_id) <> 'eltern' "
                "BEGIN SELECT RAISE(ABORT, 'Grundregel 3: nur Eltern duerfen loeschen'); END")

    # --- Module (Regel 1): Kalender fest an Position 1, nicht abschalt- oder löschbar
    con.execute("CREATE TABLE IF NOT EXISTS module ("
                "schluessel TEXT PRIMARY KEY, name TEXT NOT NULL, "
                "aktiv INTEGER NOT NULL DEFAULT 1, position INTEGER NOT NULL, "
                "fest INTEGER NOT NULL DEFAULT 0)")
    for schluessel, name, position, fest in MODULE:
        con.execute("INSERT OR IGNORE INTO module (schluessel, name, aktiv, position, fest) "
                    "VALUES (?, ?, 1, ?, ?)", (schluessel, name, position, fest))
    con.execute("CREATE TRIGGER IF NOT EXISTS familyos_kalender_fest "
                "BEFORE UPDATE ON module WHEN OLD.fest = 1 "
                "AND (NEW.aktiv <> 1 OR NEW.fest <> 1 OR NEW.position <> 1) "
                "BEGIN SELECT RAISE(ABORT, 'Grundregel 1: Kalender ist fest an Position 1'); END")
    con.execute("CREATE TRIGGER IF NOT EXISTS familyos_kalender_fest_del "
                "BEFORE DELETE ON module WHEN OLD.fest = 1 "
                "BEGIN SELECT RAISE(ABORT, 'Grundregel 1: Kalender ist fest an Position 1'); END")
    con.execute("CREATE TRIGGER IF NOT EXISTS familyos_position_1_frei "
                "BEFORE UPDATE OF position ON module WHEN OLD.fest = 0 AND NEW.position <= 1 "
                "BEGIN SELECT RAISE(ABORT, 'Grundregel 1: Position 1 gehoert dem Kalender'); END")

    # --- Protokoll (Regel 5, Entscheidung E4/E10): Aufbewahrung Standard 1 Jahr, einstellbar.
    con.execute("INSERT OR IGNORE INTO einstellungen (schluessel, wert) VALUES ('historie_tage', '365')")
    con.execute("DROP TRIGGER IF EXISTS historie_loeschen_nur_alt")
    con.execute("CREATE TRIGGER historie_loeschen_nur_alt BEFORE DELETE ON historie "
                f"WHEN OLD.zeit > datetime('now','localtime','-' || {_AUFBEWAHRUNG_SQL} || ' days') "
                "BEGIN SELECT RAISE(ABORT, 'Historie ist schreibgeschuetzt'); END")
    # Siegel: Prüfsummen-Kette, damit Manipulation erkennbar wird (eigene Tabelle,
    # weil historie keine Änderungen erlaubt).
    con.execute("CREATE TABLE IF NOT EXISTS historie_siegel ("
                "historie_id INTEGER PRIMARY KEY, zeit TEXT NOT NULL, "
                "vorgaenger TEXT NOT NULL, pruefsumme TEXT NOT NULL)")
    con.execute("CREATE TRIGGER IF NOT EXISTS historie_siegel_kein_update "
                "BEFORE UPDATE ON historie_siegel "
                "BEGIN SELECT RAISE(ABORT, 'Siegel sind schreibgeschuetzt'); END")
    con.execute("CREATE TRIGGER IF NOT EXISTS historie_siegel_loeschen_nur_alt "
                "BEFORE DELETE ON historie_siegel "
                f"WHEN OLD.zeit > datetime('now','localtime','-' || {_AUFBEWAHRUNG_SQL} || ' days') "
                "BEGIN SELECT RAISE(ABORT, 'Siegel sind schreibgeschuetzt'); END")

    # --- Vergangene Tage (Regel 4)
    # Termine: Einzeltermine, die vor heute endeten, und Serien, die vor heute ausliefen.
    vergangen_termin = ("date(OLD.ende) < date('now','localtime') AND ("
                        "coalesce(OLD.wiederholung, '') = '' OR "
                        "(OLD.wiederholung_bis IS NOT NULL AND OLD.wiederholung_bis <> '' "
                        "AND date(OLD.wiederholung_bis) < date('now','localtime')))")
    con.execute("CREATE TRIGGER IF NOT EXISTS familyos_termin_vergangen_upd BEFORE UPDATE ON termine "
                f"WHEN {vergangen_termin} "
                "BEGIN SELECT RAISE(ABORT, 'Grundregel 4: vergangene Termine sind schreibgeschuetzt'); END")
    con.execute("CREATE TRIGGER IF NOT EXISTS familyos_termin_vergangen_del BEFORE DELETE ON termine "
                f"WHEN {vergangen_termin} "
                "BEGIN SELECT RAISE(ABORT, 'Grundregel 4: vergangene Termine sind schreibgeschuetzt'); END")
    # Aufgaben: an einem vergangenen Tag erledigte Aufgaben sind eingefroren. Offene, überfällige
    # Aufgaben dürfen weiter erledigt werden. Die reine Verknüpfung folge_id bleibt änderbar,
    # weil die bestehende App sie beim Abhaken/Rückgängig setzt.
    erledigt_vergangen = ("OLD.erledigt = 1 AND OLD.erledigt_am IS NOT NULL "
                          "AND date(OLD.erledigt_am) < date('now','localtime')")
    inhalt_geaendert = " OR ".join(f"NEW.{s} IS NOT OLD.{s}" for s in (
        "titel", "person_id", "faellig", "punkte", "erledigt", "erledigt_am",
        "wiederholung", "beschreibung", "uhrzeit", "frei", "uebernommen_am"))
    con.execute("CREATE TRIGGER IF NOT EXISTS familyos_aufgabe_vergangen_upd BEFORE UPDATE ON aufgaben "
                f"WHEN {erledigt_vergangen} AND ({inhalt_geaendert}) "
                "BEGIN SELECT RAISE(ABORT, 'Grundregel 4: an vergangenen Tagen erledigte Aufgaben "
                "sind schreibgeschuetzt'); END")
    con.execute("CREATE TRIGGER IF NOT EXISTS familyos_aufgabe_vergangen_del BEFORE DELETE ON aufgaben "
                f"WHEN {erledigt_vergangen} "
                "BEGIN SELECT RAISE(ABORT, 'Grundregel 4: an vergangenen Tagen erledigte Aufgaben "
                "sind schreibgeschuetzt'); END")


def _version_2(con):
    """Serverseitige Sitzungen (Grundregel 6): Abmeldung nach dem Bildschirmschoner ist endgültig."""
    con.execute("CREATE TABLE IF NOT EXISTS familyos_sitzungen ("
                "token TEXT PRIMARY KEY, "
                "person_id INTEGER NOT NULL REFERENCES personen(id) ON DELETE CASCADE, "
                "erstellt TEXT NOT NULL DEFAULT (datetime('now','localtime')), "
                "letzte_aktivitaet TEXT NOT NULL DEFAULT (datetime('now','localtime')), "
                "beendet TEXT, grund TEXT, geraet TEXT)")
    con.execute("CREATE INDEX IF NOT EXISTS familyos_sitzungen_person ON familyos_sitzungen (person_id, beendet)")
    con.execute("INSERT OR IGNORE INTO einstellungen (schluessel, wert) VALUES ('api_sitzung_minuten', '30')")


def _version_3(con):
    """Gäste-/Opa-Modus (D5), Hinweis-Karten, Gäste-Notizen, weitere Kompetenzen (D7)."""
    # Gäste sind keine Familienkonten: eigene Tabelle (personen.rolle ist per CHECK auf eltern/kind festgelegt).
    con.execute("CREATE TABLE IF NOT EXISTS gaeste ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, "
                "art TEXT NOT NULL DEFAULT 'gast' CHECK (art IN ('opa','oma','babysitter','gast')), "
                "emoji TEXT NOT NULL DEFAULT '🧓', pin_hash TEXT, aktiv INTEGER NOT NULL DEFAULT 1, "
                "pin_fehler INTEGER NOT NULL DEFAULT 0, pin_gesperrt_bis TEXT)")
    con.execute("CREATE TABLE IF NOT EXISTS gaeste_spalten ("
                "gast_id INTEGER NOT NULL REFERENCES gaeste(id) ON DELETE CASCADE, "
                "person_id INTEGER NOT NULL REFERENCES personen(id) ON DELETE CASCADE, "
                "PRIMARY KEY (gast_id, person_id))")
    con.execute("CREATE TABLE IF NOT EXISTS hinweis_karten ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, titel TEXT NOT NULL, text TEXT NOT NULL, "
                "emoji TEXT NOT NULL DEFAULT '📌', reihenfolge INTEGER NOT NULL DEFAULT 0, "
                "gast_id INTEGER REFERENCES gaeste(id) ON DELETE CASCADE)")  # NULL = für alle Gäste
    con.execute("CREATE TABLE IF NOT EXISTS gast_notizen ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "gast_id INTEGER REFERENCES gaeste(id) ON DELETE SET NULL, gast_name TEXT NOT NULL, "
                "text TEXT NOT NULL, zeit TEXT NOT NULL DEFAULT (datetime('now','localtime')), "
                "gelesen INTEGER NOT NULL DEFAULT 0)")
    con.execute("CREATE TABLE IF NOT EXISTS familyos_gast_sitzungen ("
                "token TEXT PRIMARY KEY, gast_id INTEGER NOT NULL REFERENCES gaeste(id) ON DELETE CASCADE, "
                "erstellt TEXT NOT NULL DEFAULT (datetime('now','localtime')), "
                "letzte_aktivitaet TEXT NOT NULL DEFAULT (datetime('now','localtime')), beendet TEXT, grund TEXT)")
    # Weitere Kompetenzen – Startwerte = heutiges Verhalten der bestehenden App
    for schluessel, beschreibung, eltern, kind in [
        ("belohnungen_wuenschen", "Belohnungen einlösen und eigene Wünsche vorschlagen", 1, 1),
        ("essen_voten", "Essenswünsche abgeben und bewerten", 1, 1),
        ("einkauf_bearbeiten", "Einkaufsliste ergänzen und abhaken", 1, 1),
        ("einkauf_leeren_senden", "Einkaufsliste leeren und aufs Handy senden", 1, 0),
        ("punkte_buchen", "Punkte von Hand buchen", 1, 0),
        ("einstellungen_verwalten", "Einstellungszentrale, Rechte, Module, Gäste verwalten", 1, 0),
    ]:
        con.execute("INSERT OR IGNORE INTO rechte VALUES (?, ?, 0)", (schluessel, beschreibung))
        con.execute("INSERT OR IGNORE INTO rollen_rechte VALUES ('eltern', ?, ?)", (schluessel, eltern))
        con.execute("INSERT OR IGNORE INTO rollen_rechte VALUES ('kind', ?, ?)", (schluessel, kind))
    # Eltern verlieren die Verwaltung nie ganz: mindestens ein Elternteil behält sie (Schutz vor Aussperren)
    con.execute("CREATE TRIGGER IF NOT EXISTS familyos_verwaltung_rolle "
                "BEFORE UPDATE ON rollen_rechte WHEN NEW.rolle = 'eltern' "
                "AND NEW.recht = 'einstellungen_verwalten' AND NEW.erlaubt = 0 "
                "BEGIN SELECT RAISE(ABORT, 'Eltern behalten die Verwaltung'); END")


def _version_4(con):
    """Externe Kalender + MüllALARM (C29–C35): Art der Quelle, .ics-Upload, Tonnen-Erkennung."""
    _spalte_ergaenzen(con, "kalender_quellen", "art", "TEXT NOT NULL DEFAULT 'kalender'")
    _spalte_ergaenzen(con, "kalender_quellen", "datei_token", "TEXT")
    con.execute("CREATE TABLE IF NOT EXISTS muell_tonnen ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, muster TEXT NOT NULL, tonne TEXT NOT NULL, "
                "farbe TEXT NOT NULL, emoji TEXT NOT NULL, reihenfolge INTEGER NOT NULL DEFAULT 0)")
    if con.execute("SELECT count(*) FROM muell_tonnen").fetchone()[0] == 0:
        con.executemany("INSERT INTO muell_tonnen (muster, tonne, farbe, emoji, reihenfolge) VALUES (?, ?, ?, ?, ?)",
                        MUELL_TONNEN)
    # Adresse, unter der der Server sich selbst erreicht (für hochgeladene .ics-Dateien, die der
    # bestehende 30-Minuten-Abgleich abholt). Testumgebung: 8100, Echtbetrieb: 8000.
    con.execute("INSERT OR IGNORE INTO einstellungen VALUES ('familyos_adresse', 'http://127.0.0.1:8000')")
    con.execute("INSERT OR IGNORE INTO einstellungen VALUES ('muell_erinnerung_uhrzeit', '18:00')")


def _version_5(con):
    """Essen & Einkauf (G1–G13): Daumen, Wochenumfrage, Supermarkt-Bereiche, Schnellliste, Recht 'essen_planen'.

    Die bestehenden Tabellen (rezepte, essen_plan, essen_wuensche, einkauf) legt die alte App selbst an;
    hier nur „falls nicht vorhanden“ in identischer Form – damit FamilyOS auch allein prüfbar ist.
    """
    con.execute("CREATE TABLE IF NOT EXISTS rezepte (id INTEGER PRIMARY KEY AUTOINCREMENT, titel TEXT NOT NULL, "
                "emoji TEXT, bild TEXT, zutaten TEXT, anleitung TEXT, quelle TEXT, portionen TEXT)")
    con.execute("CREATE TABLE IF NOT EXISTS essen_plan (datum TEXT PRIMARY KEY, rezept_id INTEGER, text TEXT)")
    con.execute("CREATE TABLE IF NOT EXISTS essen_wuensche (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "person_id INTEGER NOT NULL, rezept_id INTEGER, text TEXT, erstellt TEXT)")
    con.execute("CREATE TABLE IF NOT EXISTS einkauf (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, "
                "menge REAL, einheit TEXT, anzahl INTEGER NOT NULL DEFAULT 1, quelle TEXT, "
                "erledigt INTEGER NOT NULL DEFAULT 0, erstellt TEXT)")
    # Daumen hoch/runter je Tag und Person (G4)
    con.execute("CREATE TABLE IF NOT EXISTS essen_daumen (datum TEXT NOT NULL, person_id INTEGER NOT NULL, "
                "wert INTEGER NOT NULL CHECK (wert IN (-1, 1)), PRIMARY KEY (datum, person_id))")
    # Daumen für Wünsche (Kinder-Vorschläge bewerten, G4)
    con.execute("CREATE TABLE IF NOT EXISTS essen_wunsch_daumen (wunsch_id INTEGER NOT NULL, "
                "person_id INTEGER NOT NULL, wert INTEGER NOT NULL CHECK (wert IN (-1, 1)), "
                "PRIMARY KEY (wunsch_id, person_id))")
    # Wochenumfrage der Eltern (G5)
    con.execute("CREATE TABLE IF NOT EXISTS essen_umfragen (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "titel TEXT NOT NULL, erstellt_von INTEGER, erstellt TEXT NOT NULL DEFAULT (datetime('now','localtime')), "
                "geschlossen TEXT)")
    con.execute("CREATE TABLE IF NOT EXISTS essen_umfrage_optionen (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "umfrage_id INTEGER NOT NULL REFERENCES essen_umfragen(id) ON DELETE CASCADE, "
                "rezept_id INTEGER, text TEXT)")
    con.execute("CREATE TABLE IF NOT EXISTS essen_umfrage_stimmen (option_id INTEGER NOT NULL "
                "REFERENCES essen_umfrage_optionen(id) ON DELETE CASCADE, person_id INTEGER NOT NULL, "
                "PRIMARY KEY (option_id, person_id))")
    # Supermarkt-Bereiche (G12) und Schnellliste (G11)
    con.execute("CREATE TABLE IF NOT EXISTS einkauf_bereiche (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "name TEXT NOT NULL, emoji TEXT NOT NULL, position INTEGER NOT NULL, stichwoerter TEXT NOT NULL)")
    if con.execute("SELECT count(*) FROM einkauf_bereiche").fetchone()[0] == 0:
        con.executemany("INSERT INTO einkauf_bereiche (name, emoji, position, stichwoerter) VALUES (?, ?, ?, ?)",
                        EINKAUF_BEREICHE)
    con.execute("CREATE TABLE IF NOT EXISTS einkauf_schnell (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "name TEXT NOT NULL UNIQUE COLLATE NOCASE, emoji TEXT NOT NULL DEFAULT '🛒', position INTEGER NOT NULL DEFAULT 0)")
    if con.execute("SELECT count(*) FROM einkauf_schnell").fetchone()[0] == 0:
        con.executemany("INSERT INTO einkauf_schnell (name, emoji, position) VALUES (?, ?, ?)",
                        [(n, e, i) for i, (n, e) in enumerate(EINKAUF_SCHNELL)])
    # Recht: Essen planen, Rezepte pflegen, Umfragen starten (Startwert = heute: nur Eltern)
    con.execute("INSERT OR IGNORE INTO rechte VALUES ('essen_planen', "
                "'Essen planen, Rezepte pflegen, Wochenumfrage starten', 0)")
    con.execute("INSERT OR IGNORE INTO rollen_rechte VALUES ('eltern', 'essen_planen', 1)")
    con.execute("INSERT OR IGNORE INTO rollen_rechte VALUES ('kind', 'essen_planen', 0)")
    con.execute("INSERT OR IGNORE INTO einstellungen VALUES ('essen_portionen', '4')")


def _version_6(con):
    """Schule (E1–E3): Fächer, fester Stundenplan je Kind, Hausaufgaben, Packliste mit Haken und Packregeln.

    Die Tabellen 'mitnehmen' / 'mitnehmen_haken' der alten App („Heute mitnehmen“) bleiben die Grundlage
    der Packliste; hier nur „falls nicht vorhanden“ in identischer Form.
    """
    con.execute("CREATE TABLE IF NOT EXISTS mitnehmen (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "person_id INTEGER NOT NULL, tage TEXT NOT NULL, text TEXT NOT NULL)")
    con.execute("CREATE TABLE IF NOT EXISTS mitnehmen_haken (eintrag_id INTEGER NOT NULL, datum TEXT NOT NULL, "
                "PRIMARY KEY (eintrag_id, datum))")
    con.execute("CREATE TABLE IF NOT EXISTS schul_faecher (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "name TEXT NOT NULL UNIQUE COLLATE NOCASE, emoji TEXT NOT NULL DEFAULT '📚', "
                "farbe TEXT NOT NULL DEFAULT '#607D8B', packen TEXT NOT NULL DEFAULT '')")
    if con.execute("SELECT count(*) FROM schul_faecher").fetchone()[0] == 0:
        con.executemany("INSERT INTO schul_faecher (name, emoji, farbe, packen) VALUES (?, ?, ?, ?)", SCHUL_FAECHER)
    con.execute("CREATE TABLE IF NOT EXISTS stundenplan (person_id INTEGER NOT NULL, "
                "wochentag INTEGER NOT NULL CHECK (wochentag BETWEEN 0 AND 6), "
                "stunde INTEGER NOT NULL CHECK (stunde BETWEEN 1 AND 12), "
                "fach_id INTEGER NOT NULL REFERENCES schul_faecher(id) ON DELETE CASCADE, raum TEXT, "
                "PRIMARY KEY (person_id, wochentag, stunde))")
    con.execute("CREATE TABLE IF NOT EXISTS hausaufgaben (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "person_id INTEGER NOT NULL, fach_id INTEGER REFERENCES schul_faecher(id) ON DELETE SET NULL, "
                "text TEXT NOT NULL, faellig TEXT NOT NULL, erledigt_am TEXT, "
                "erstellt TEXT NOT NULL DEFAULT (datetime('now','localtime')))")
    con.execute("CREATE TABLE IF NOT EXISTS pack_regeln (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "muster TEXT NOT NULL, dinge TEXT NOT NULL)")
    if con.execute("SELECT count(*) FROM pack_regeln").fetchone()[0] == 0:
        con.executemany("INSERT INTO pack_regeln (muster, dinge) VALUES (?, ?)", PACK_REGELN)
    # Haken für Dinge aus Stundenplan/Terminen (die Dinge aus 'mitnehmen' haken weiter in mitnehmen_haken)
    con.execute("CREATE TABLE IF NOT EXISTS pack_haken (person_id INTEGER NOT NULL, datum TEXT NOT NULL, "
                "text TEXT NOT NULL COLLATE NOCASE, PRIMARY KEY (person_id, datum, text))")
    con.execute("INSERT OR IGNORE INTO einstellungen VALUES ('schul_zeiten', ?)", (SCHUL_ZEITEN,))
    for schluessel, beschreibung, eltern, kind in [
        ("schule_verwalten", "Stundenplan, Fächer und Packregeln pflegen", 1, 0),
        ("hausaufgaben_bearbeiten", "Hausaufgaben eintragen und abhaken (Kinder: nur eigene)", 1, 1),
    ]:
        con.execute("INSERT OR IGNORE INTO rechte VALUES (?, ?, 0)", (schluessel, beschreibung))
        con.execute("INSERT OR IGNORE INTO rollen_rechte VALUES ('eltern', ?, ?)", (schluessel, eltern))
        con.execute("INSERT OR IGNORE INTO rollen_rechte VALUES ('kind', ?, ?)", (schluessel, kind))


def _version_7(con):
    """Hintergrund-Galerie (Auftrag V4): nur das neue Recht – die Einstellungen selbst liegen in 'einstellungen'
    (Standard: aus). Keine Tabellenänderung nötig (Auftrag Punkt 9: keine unnötigen Strukturänderungen)."""
    con.execute("INSERT OR IGNORE INTO rechte VALUES ('hintergrund_verwalten', "
                "'Hintergrund des Wanddisplays wählen und einstellen', 0)")
    con.execute("INSERT OR IGNORE INTO rollen_rechte VALUES ('eltern', 'hintergrund_verwalten', 1)")
    con.execute("INSERT OR IGNORE INTO rollen_rechte VALUES ('kind', 'hintergrund_verwalten', 0)")


def _version_8(con):
    """Pi-Überwachung (S7b): Verlauf der Messwerte (7 Tage) für die Kurven in der Übersicht."""
    con.execute("CREATE TABLE IF NOT EXISTS system_verlauf (zeit TEXT NOT NULL, temperatur REAL, last REAL, "
                "ram_frei INTEGER, platz_frei INTEGER)")
    con.execute("CREATE INDEX IF NOT EXISTS system_verlauf_zeit ON system_verlauf (zeit)")


def _version_9(con):
    """Essenskachel im Kalender: je Tag wählbar „Bild + Schrift“, „nur Schrift“ oder „nur Bild“ (Wunsch 14.11.2026).

    Eigene Tabelle statt neuer Spalte in essen_plan: die alte App schreibt essen_plan mit fester Spaltenzahl."""
    con.execute("CREATE TABLE IF NOT EXISTS essen_anzeige (datum TEXT PRIMARY KEY, anzeige TEXT NOT NULL)")


def _version_10(con):
    """Musik (Stufe S7, I1–I4): Titel-Tabelle (Dateien in ~/familie/daten/audio) und Recht medien_verwalten."""
    con.execute("CREATE TABLE IF NOT EXISTS audio_items (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "titel TEXT NOT NULL, kuenstler TEXT, album TEXT, datei TEXT NOT NULL, cover TEXT, "
                "cover_quelle TEXT, cover_suche INTEGER NOT NULL DEFAULT 0, dauer_s INTEGER, "
                "hochgeladen_von INTEGER, position INTEGER NOT NULL DEFAULT 0, "
                "zeit TEXT NOT NULL DEFAULT (datetime('now','localtime')))")
    con.execute("INSERT OR IGNORE INTO rechte VALUES ('medien_verwalten', "
                "'Musik hochladen, ändern und löschen', 0)")
    con.execute("INSERT OR IGNORE INTO rollen_rechte VALUES ('eltern', 'medien_verwalten', 1)")
    con.execute("INSERT OR IGNORE INTO rollen_rechte VALUES ('kind', 'medien_verwalten', 0)")


def _version_11(con):
    """Ideen & Wünsche für FamilyOS (K10): Die Tabelle gibt es seit Version 1 – hier kommen Antwort und
    Änderungszeit dazu (nur ergänzend, nichts wird gelöscht)."""
    vorhanden = {z[1] for z in con.execute("PRAGMA table_info(feature_requests)")}
    if "antwort" not in vorhanden:
        con.execute("ALTER TABLE feature_requests ADD COLUMN antwort TEXT")
    if "geaendert" not in vorhanden:
        con.execute("ALTER TABLE feature_requests ADD COLUMN geaendert TEXT")


def _version_12(con):
    """Sudo-Bereich (K11, E13 „nur Papa“): Gibt es noch kein Papa-Konto, bekommt das Eltern-Konto „Papa“ das
    Kennzeichen ist_papa (einmalig; später in den Einstellungen nicht änderbar)."""
    if not con.execute("SELECT 1 FROM personen WHERE ist_papa = 1").fetchone():
        con.execute("UPDATE personen SET ist_papa = 1 WHERE id = (SELECT id FROM personen WHERE rolle = 'eltern' "
                    "AND lower(name) = 'papa' ORDER BY id LIMIT 1)")


def _version_13(con):
    """Mitglieder verwalten: Personen mit geschützter Vergangenheit werden archiviert statt gelöscht."""
    _spalte_ergaenzen(con, "personen", "archiviert", "INTEGER NOT NULL DEFAULT 0")


def _version_14(con):
    """Termin-Vorschläge: Eltern können beim Ablehnen einen Grund angeben, das Kind sieht ihn (B1, 29.11.2026)."""
    _spalte_ergaenzen(con, "event_proposals", "antwort", "TEXT")


_VERSIONEN = {1: _version_1, 2: _version_2, 3: _version_3, 4: _version_4, 5: _version_5,
              6: _version_6, 7: _version_7,
              8: _version_8, 9: _version_9, 10: _version_10, 11: _version_11, 12: _version_12, 13: _version_13,
              14: _version_14}


def _grundbestand(con):
    """Legt bei einer ganz neuen Datenbank die Tabellen an, die die Migrationen voraussetzen (grundbestand.sql).

    29.11.2026 (Strukturierung A4): Vorher scheiterte eine Neuinstallation an „no such table“, weil diese Tabellen
    nur in der laufenden Datenbank lagen. Alles mit IF NOT EXISTS – Vorhandenes bleibt, wie es ist.
    """
    from pathlib import Path
    import sqlite3
    text, stueck = (Path(__file__).with_name("grundbestand.sql")).read_text(encoding="utf-8"), ""
    for zeile in text.splitlines(keepends=True):
        if not stueck and zeile.lstrip().startswith("--"):
            continue
        stueck += zeile
        if sqlite3.complete_statement(stueck):
            con.execute(stueck)
            stueck = ""
    # Tabellen, die db.py schon vorher in Urform angelegt hat (personen, termine, aufgaben), fehlen sonst Spalten wie
    # ferien_land, pin_hash, wochentage – die gibt es sonst nirgends im Code. Vorlage: dieselbe Datei in einer Speicher-DB.
    vorlage = sqlite3.connect(":memory:")
    vorlage.executescript(text)
    for (tabelle,) in vorlage.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"):
        da = _spalten(con, tabelle)
        for _, spalte, art, pflicht, standard, _pk in vorlage.execute(f'PRAGMA table_info("{tabelle}")'):
            if spalte not in da:
                definition = (art or "") + (" NOT NULL" if pflicht else "") + (f" DEFAULT {standard}" if standard is not None else "")
                _spalte_ergaenzen(con, tabelle, spalte, definition)
    vorlage.close()


def aktuelle_version(con):
    con.execute("CREATE TABLE IF NOT EXISTS familyos_meta (schluessel TEXT PRIMARY KEY, wert TEXT)")
    z = con.execute("SELECT wert FROM familyos_meta WHERE schluessel = 'schema_version'").fetchone()
    return int(z[0]) if z else 0


def ausfuehren(con):
    """Bringt die Datenbank auf ZIEL_VERSION. Gibt die Liste der angewendeten Versionen zurück.

    WAL-Modus zuerst (außerhalb einer Transaktion), damit Kiosk, Handy und Hintergrund-
    dienste gleichzeitig lesen können, während geschrieben wird (B8.4).
    """
    con.execute("PRAGMA journal_mode=WAL")
    angewendet = []
    con.execute("BEGIN IMMEDIATE")  # Schreibsperre: mehrere Arbeitsprozesse starten gleichzeitig
    try:
        stand = aktuelle_version(con)
        if stand == 0:
            _grundbestand(con)
        for version in range(stand + 1, ZIEL_VERSION + 1):
            _VERSIONEN[version](con)
            con.execute("INSERT OR REPLACE INTO familyos_meta VALUES ('schema_version', ?)", (str(version),))
            angewendet.append(version)
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    return angewendet

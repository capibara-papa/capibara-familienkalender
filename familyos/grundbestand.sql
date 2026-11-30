-- Grundbestand der Kalender-Datenbank (Stand vor FamilyOS-Migration 1).
-- 29.11.2026 (Strukturierung A4): Wird NUR bei einer ganz neuen Datenbank (Schema-Stand 0) ausgeführt, damit eine
-- Neuinstallation startet. Vorher lagen diese Tabellen nur in der laufenden Datenbank; die Migrationen 1-13
-- setzen sie aber voraus (z. B. einstellungen, historie, countdowns). Bestehende Datenbanken bleiben unberührt.
-- Quelle: server/tests/schema_bestand.sql (per .schema exportiert), hier mit IF NOT EXISTS.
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
    , ferien_land TEXT, zuletzt_aktiv TEXT, pin_hash TEXT, pin_fehler INTEGER NOT NULL DEFAULT 0, pin_gesperrt_bis TEXT);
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
    , wochentage TEXT, wiederholung_bis TEXT, fahrzeit INTEGER);
CREATE TABLE IF NOT EXISTS historie (id INTEGER PRIMARY KEY AUTOINCREMENT, zeit TEXT NOT NULL DEFAULT (datetime('now','localtime')), benutzer TEXT NOT NULL, aktion TEXT NOT NULL, betroffen TEXT, objekt TEXT, alt TEXT, neu TEXT);
CREATE TRIGGER IF NOT EXISTS historie_kein_update BEFORE UPDATE ON historie BEGIN SELECT RAISE(ABORT, 'Historie ist schreibgeschuetzt'); END;
CREATE TRIGGER IF NOT EXISTS historie_loeschen_nur_alt BEFORE DELETE ON historie WHEN OLD.zeit > datetime('now','localtime','-14 days') BEGIN SELECT RAISE(ABORT, 'Historie ist schreibgeschuetzt'); END;
CREATE TABLE IF NOT EXISTS kalender_quellen (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, url TEXT NOT NULL, person_id INTEGER REFERENCES personen(id) ON DELETE SET NULL, letzte_aktualisierung TEXT, fehler TEXT, anzahl INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS externe_termine (id INTEGER PRIMARY KEY AUTOINCREMENT, quelle_id INTEGER NOT NULL REFERENCES kalender_quellen(id) ON DELETE CASCADE, titel TEXT NOT NULL, ort TEXT, start TEXT NOT NULL, ende TEXT NOT NULL, ganztaegig INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS ferien (id INTEGER PRIMARY KEY AUTOINCREMENT, land TEXT NOT NULL, name TEXT NOT NULL, start TEXT NOT NULL, ende TEXT NOT NULL, art TEXT NOT NULL DEFAULT 'ferien');
CREATE TABLE IF NOT EXISTS einstellungen (schluessel TEXT PRIMARY KEY, wert TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS punkte_buchungen (id INTEGER PRIMARY KEY AUTOINCREMENT, person_id INTEGER NOT NULL REFERENCES personen(id) ON DELETE CASCADE, zeit TEXT NOT NULL DEFAULT (datetime('now','localtime')), punkte INTEGER NOT NULL, grund TEXT, art TEXT NOT NULL, von TEXT, aufgabe_id INTEGER, gewuenscht INTEGER);
CREATE TABLE IF NOT EXISTS belohnungen (id INTEGER PRIMARY KEY AUTOINCREMENT, titel TEXT NOT NULL, kosten INTEGER NOT NULL, aktiv INTEGER NOT NULL DEFAULT 1, emoji TEXT);
CREATE TABLE IF NOT EXISTS einloesungen (id INTEGER PRIMARY KEY AUTOINCREMENT, person_id INTEGER NOT NULL REFERENCES personen(id) ON DELETE CASCADE, titel TEXT NOT NULL, kosten INTEGER NOT NULL, status TEXT NOT NULL DEFAULT 'angefragt', zeit TEXT NOT NULL DEFAULT (datetime('now','localtime')), entschieden_von TEXT, begleitung INTEGER, wunsch_datum TEXT, wunsch_zeit TEXT, notiz TEXT, termin_id INTEGER, termin_text TEXT);
CREATE TABLE IF NOT EXISTS diashow_fotos (id INTEGER PRIMARY KEY AUTOINCREMENT, position INTEGER NOT NULL DEFAULT 0, aktiv INTEGER NOT NULL DEFAULT 1, hochgeladen_am TEXT NOT NULL DEFAULT (datetime('now','localtime')));
CREATE TABLE IF NOT EXISTS ntfy_gesendet (schluessel TEXT PRIMARY KEY, zeit TEXT NOT NULL DEFAULT (datetime('now','localtime')));
CREATE TABLE IF NOT EXISTS geburtstage (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, emoji TEXT, monat INTEGER NOT NULL, tag INTEGER NOT NULL, jahr INTEGER, erinnerung1_tage INTEGER, erinnerung2_tage INTEGER, bild TEXT, im_counter INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS countdowns (id INTEGER PRIMARY KEY AUTOINCREMENT, titel TEXT NOT NULL, emoji TEXT, farbe TEXT, datum TEXT NOT NULL, jaehrlich INTEGER NOT NULL DEFAULT 0, anzeigen INTEGER NOT NULL DEFAULT 1, erstellt_von INTEGER);
CREATE TABLE IF NOT EXISTS belohnung_ideen (id INTEGER PRIMARY KEY AUTOINCREMENT, person_id INTEGER NOT NULL REFERENCES personen(id) ON DELETE CASCADE, titel TEXT NOT NULL, emoji TEXT, notiz TEXT, kosten INTEGER, status TEXT NOT NULL DEFAULT 'offen', zeit TEXT NOT NULL DEFAULT (datetime('now','localtime')));
CREATE TABLE IF NOT EXISTS urlaube (id INTEGER PRIMARY KEY AUTOINCREMENT, titel TEXT NOT NULL, emoji TEXT, start TEXT NOT NULL, ende TEXT NOT NULL, im_counter INTEGER NOT NULL DEFAULT 1, personen TEXT, farbe TEXT);
CREATE TABLE IF NOT EXISTS mitnehmen (id INTEGER PRIMARY KEY AUTOINCREMENT, person_id INTEGER NOT NULL, tage TEXT NOT NULL, text TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS mitnehmen_haken (eintrag_id INTEGER NOT NULL, datum TEXT NOT NULL, PRIMARY KEY (eintrag_id, datum));
CREATE TABLE IF NOT EXISTS rezepte (id INTEGER PRIMARY KEY AUTOINCREMENT, titel TEXT NOT NULL, emoji TEXT, bild TEXT, zutaten TEXT, anleitung TEXT, quelle TEXT, portionen TEXT);
CREATE TABLE IF NOT EXISTS essen_plan (datum TEXT PRIMARY KEY, rezept_id INTEGER, text TEXT);
CREATE TABLE IF NOT EXISTS essen_wuensche (id INTEGER PRIMARY KEY AUTOINCREMENT, person_id INTEGER NOT NULL, rezept_id INTEGER, text TEXT, erstellt TEXT);
CREATE TABLE IF NOT EXISTS einkauf (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, menge REAL, einheit TEXT, anzahl INTEGER NOT NULL DEFAULT 1, quelle TEXT, erledigt INTEGER NOT NULL DEFAULT 0, erstellt TEXT);
CREATE INDEX IF NOT EXISTS punkte_buchungen_person ON punkte_buchungen (person_id, zeit);
CREATE TABLE IF NOT EXISTS punkte_meta (schluessel TEXT PRIMARY KEY, wert TEXT);
CREATE TABLE IF NOT EXISTS "aufgaben" (id INTEGER PRIMARY KEY AUTOINCREMENT, titel TEXT NOT NULL, person_id INTEGER REFERENCES personen(id) ON DELETE CASCADE, faellig TEXT NOT NULL, punkte INTEGER NOT NULL DEFAULT 1, erledigt INTEGER NOT NULL DEFAULT 0, erledigt_am TEXT, wiederholung TEXT, beschreibung TEXT, uhrzeit TEXT, erstellt_am TEXT, erstellt_von INTEGER, folge_id INTEGER, frei INTEGER NOT NULL DEFAULT 0, uebernommen_am TEXT);
CREATE INDEX IF NOT EXISTS aufgaben_frei ON aufgaben (frei, person_id, erledigt);

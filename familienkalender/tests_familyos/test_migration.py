"""Tests der Datenbank-Erweiterung und der Datenbank-Trigger (zweite Sicherung der Regeln).

ZWECK:          Nachweis, dass Migration Bestandsdaten erhält und die Trigger die Regeln 1, 3, 4, 5
                erzwingen – und dass die bestehende App weiter funktioniert.
VERANTWORTUNG:  nur Testdaten.  ZUSAMMENSPIEL: conftest.py, familyos/migration.py.
GRUNDREGELN:    1, 3, 4, 5, 7.
"""

import sqlite3

import pytest

from conftest import GESTERN, HEUTE, MORGEN, aufgabe, neue_db, termin
from familyos import migration


# ---------- Migration ----------

def test_version_und_wiederholbar(con):
    assert migration.aktuelle_version(con) == migration.ZIEL_VERSION
    assert migration.ausfuehren(con) == []  # zweiter Lauf ändert nichts


def test_wal_modus(con):
    assert con.execute("PRAGMA journal_mode").fetchone()[0] == "wal"


def test_bestandsdaten_bleiben(tmp_path):
    def vorher(c):
        termin(c, 1, f"{MORGEN}T10:00", titel="Zahnarzt")
        aufgabe(c, 3, str(HEUTE))
        c.execute("INSERT INTO einstellungen VALUES ('heute_farbe', '#ff0000')")
    c = neue_db(tmp_path / "b.db", vorher=vorher)
    assert c.execute("SELECT titel FROM termine").fetchone()[0] == "Zahnarzt"
    assert c.execute("SELECT count(*) FROM aufgaben").fetchone()[0] == 1
    assert c.execute("SELECT wert FROM einstellungen WHERE schluessel='heute_farbe'").fetchone()[0] == "#ff0000"


def test_aufbewahrung_standard_ein_jahr(con):
    assert con.execute("SELECT wert FROM einstellungen WHERE schluessel='historie_tage'").fetchone()[0] == "365"


def test_aufbewahrung_eigener_wert_bleibt(tmp_path):
    c = neue_db(tmp_path / "e.db", vorher=lambda c: c.execute("INSERT INTO einstellungen VALUES ('historie_tage','30')"))
    assert c.execute("SELECT wert FROM einstellungen WHERE schluessel='historie_tage'").fetchone()[0] == "30"


# ---------- Regel 5: Protokoll ----------

def _alte_app_loescht(con):
    """Genau die Löschung, die app.py bei jedem Protokolleintrag ausführt."""
    con.execute("DELETE FROM historie WHERE zeit < datetime('now','localtime','-' || ? || ' days')", (365,))


def test_protokoll_alte_app_funktioniert_weiter(con):
    con.execute("INSERT INTO historie (zeit, benutzer, aktion) VALUES (datetime('now','localtime','-400 days'), 'Papa', 'alt')")
    con.execute("INSERT INTO historie (benutzer, aktion) VALUES ('Papa', 'neu')")
    _alte_app_loescht(con)  # darf keinen Fehler werfen
    assert [z[0] for z in con.execute("SELECT aktion FROM historie")] == ["neu"]


def test_protokoll_junge_eintraege_nicht_loeschbar(con):
    con.execute("INSERT INTO historie (zeit, benutzer, aktion) VALUES (datetime('now','localtime','-100 days'), 'Papa', 'x')")
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("DELETE FROM historie")


def test_protokoll_nicht_aenderbar(con):
    con.execute("INSERT INTO historie (benutzer, aktion) VALUES ('Papa', 'x')")
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("UPDATE historie SET aktion = 'y'")


# ---------- Regel 1: Kalender fest ----------

@pytest.mark.parametrize("sql", [
    "UPDATE module SET aktiv = 0 WHERE schluessel = 'kalender'",
    "UPDATE module SET position = 2 WHERE schluessel = 'kalender'",
    "DELETE FROM module WHERE schluessel = 'kalender'",
    "UPDATE module SET position = 1 WHERE schluessel = 'essen'",
])
def test_kalender_fest(con, sql):
    with pytest.raises(sqlite3.IntegrityError):
        con.execute(sql)


def test_andere_module_abschaltbar(con):
    con.execute("UPDATE module SET aktiv = 0 WHERE schluessel = 'musik'")
    assert con.execute("SELECT aktiv FROM module WHERE schluessel = 'musik'").fetchone()[0] == 0


# ---------- Regel 3: Lösch-Rechte fest bei Eltern ----------

def test_kind_bekommt_nie_loeschrecht_rolle(con):
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("UPDATE rollen_rechte SET erlaubt = 1 WHERE rolle = 'kind' AND recht = 'termine_loeschen'")


def test_kind_bekommt_nie_loeschrecht_person(con, leute):
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("INSERT INTO person_rechte VALUES (?, 'aufgaben_loeschen', 1)", (leute["Kind1"]["id"],))


def test_anderes_recht_fuer_kind_einstellbar(con, leute):
    con.execute("INSERT INTO person_rechte VALUES (?, 'termine_eigene_anlegen', 0)", (leute["Kind1"]["id"],))


# ---------- Regel 4: vergangene Tage ----------

def test_vergangener_termin_gesperrt(con):
    t = termin(con, 1, f"{GESTERN}T10:00", f"{GESTERN}T11:00")
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("UPDATE termine SET titel = 'neu' WHERE id = ?", (t,))
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("DELETE FROM termine WHERE id = ?", (t,))


def test_heutiger_und_kuenftiger_termin_aenderbar(con):
    for tag in (HEUTE, MORGEN):
        t = termin(con, 1, f"{tag}T10:00", f"{tag}T11:00")
        con.execute("UPDATE termine SET titel = 'neu' WHERE id = ?", (t,))
        con.execute("DELETE FROM termine WHERE id = ?", (t,))


def test_laufende_serie_aus_der_vergangenheit_aenderbar(con):
    t = termin(con, 1, f"{GESTERN}T16:00", f"{GESTERN}T17:00", wiederholung="woechentlich")
    con.execute("UPDATE termine SET titel = 'Handball' WHERE id = ?", (t,))


def test_abgelaufene_serie_gesperrt(con):
    t = termin(con, 1, "2026-01-05T16:00", "2026-01-05T17:00", wiederholung="woechentlich", bis=str(GESTERN))
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("UPDATE termine SET titel = 'neu' WHERE id = ?", (t,))


def test_gestern_erledigte_aufgabe_eingefroren(con):
    a = aufgabe(con, 3, str(GESTERN), erledigt=1, erledigt_am=f"{GESTERN} 18:00:00")
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("UPDATE aufgaben SET erledigt = 0, erledigt_am = NULL WHERE id = ?", (a,))
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("DELETE FROM aufgaben WHERE id = ?", (a,))


def test_folgeverknuepfung_bleibt_moeglich(con):
    """app.py setzt folge_id auch bei schon erledigten Aufgaben – das darf nicht brechen."""
    a = aufgabe(con, 3, str(GESTERN), erledigt=1, erledigt_am=f"{GESTERN} 18:00:00")
    b = aufgabe(con, 3, str(HEUTE))
    con.execute("UPDATE aufgaben SET folge_id = ? WHERE id = ?", (b, a))
    con.execute("UPDATE aufgaben SET folge_id = NULL WHERE id = ?", (a,))


def test_ueberfaellige_aufgabe_darf_erledigt_werden(con):
    a = aufgabe(con, 3, str(GESTERN))
    con.execute("UPDATE aufgaben SET erledigt = 1, erledigt_am = datetime('now','localtime') WHERE id = ?", (a,))


def test_heute_erledigt_darf_rueckgaengig(con):
    a = aufgabe(con, 3, str(HEUTE), erledigt=1, erledigt_am=f"{HEUTE} 08:00:00")
    con.execute("UPDATE aufgaben SET erledigt = 0, erledigt_am = NULL WHERE id = ?", (a,))


# ---------- Version 3: Gäste, weitere Rechte ----------

def test_v3_tabellen_und_rechte(con):
    for t in ("gaeste", "gaeste_spalten", "hinweis_karten", "gast_notizen", "familyos_gast_sitzungen"):
        assert con.execute("SELECT 1 FROM sqlite_master WHERE name = ?", (t,)).fetchone(), t
    kind = dict(con.execute("SELECT recht, erlaubt FROM rollen_rechte WHERE rolle = 'kind'").fetchall())
    assert kind["einkauf_bearbeiten"] == 1 and kind["einkauf_leeren_senden"] == 0
    assert kind["einstellungen_verwalten"] == 0


def test_eltern_behalten_verwaltung(con):
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("UPDATE rollen_rechte SET erlaubt = 0 WHERE rolle = 'eltern' AND recht = 'einstellungen_verwalten'")


# ---------- Version 4: externe Kalender, MüllALARM ----------

def test_v4_muell_und_quellen(con):
    spalten = {z[1] for z in con.execute("PRAGMA table_info(kalender_quellen)")}
    assert {"art", "datei_token"} <= spalten
    tonnen = [z[0] for z in con.execute("SELECT tonne FROM muell_tonnen ORDER BY reihenfolge")]
    assert tonnen[:4] == ["Restmüll", "Biotonne", "Papiertonne", "Gelbe Tonne"]
    werte = dict(con.execute("SELECT schluessel, wert FROM einstellungen WHERE schluessel IN "
                             "('familyos_adresse', 'muell_erinnerung_uhrzeit')").fetchall())
    assert werte == {"familyos_adresse": "http://127.0.0.1:8000", "muell_erinnerung_uhrzeit": "18:00"}


def test_v5_essen_und_einkauf(con):
    tabellen = {z[0] for z in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"essen_daumen", "essen_wunsch_daumen", "essen_umfragen", "essen_umfrage_optionen",
            "essen_umfrage_stimmen", "einkauf_bereiche", "einkauf_schnell", "rezepte", "einkauf"} <= tabellen
    bereiche = [z[0] for z in con.execute("SELECT name FROM einkauf_bereiche ORDER BY position")]
    assert bereiche[0] == "Obst & Gemüse" and len(bereiche) == 9
    assert con.execute("SELECT count(*) FROM einkauf_schnell").fetchone()[0] >= 12
    rechte = dict(con.execute("SELECT rolle, erlaubt FROM rollen_rechte WHERE recht = 'essen_planen'").fetchall())
    assert rechte == {"eltern": 1, "kind": 0}


def test_v5_bereiche_erkennen(con):
    import re
    bereiche = con.execute("SELECT name, stichwoerter FROM einkauf_bereiche ORDER BY position").fetchall()

    def bereich(name):
        return next((b[0] for b in bereiche if re.search(b[1], name.lower())), "Sonstiges")
    assert bereich("Reis") == "Vorrat & Konserven"  # nicht „Eis“
    assert bereich("Eier") == "Kühlregal"
    assert bereich("Olivenöl") == "Vorrat & Konserven"
    assert bereich("Paprikapulver") == "Vorrat & Konserven"
    assert bereich("Paprika") == "Obst & Gemüse"
    assert bereich("Hackfleisch") == "Fleisch & Fisch"
    assert bereich("Batterien") == "Sonstiges"


def test_v6_schule(con):
    tabellen = {z[0] for z in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"schul_faecher", "stundenplan", "hausaufgaben", "pack_regeln", "pack_haken", "mitnehmen"} <= tabellen
    sport = con.execute("SELECT emoji, packen FROM schul_faecher WHERE name = 'Sport'").fetchone()
    assert sport[0] == "⚽" and "Sportzeug" in sport[1]
    assert con.execute("SELECT wert FROM einstellungen WHERE schluessel = 'schul_zeiten'").fetchone()[0].startswith("08:00")
    rechte = dict(con.execute("SELECT rolle, erlaubt FROM rollen_rechte WHERE recht = 'schule_verwalten'").fetchall())
    assert rechte == {"eltern": 1, "kind": 0}


def test_v7_hintergrund_recht(con):
    rechte = dict(con.execute("SELECT rolle, erlaubt FROM rollen_rechte WHERE recht = 'hintergrund_verwalten'").fetchall())
    assert rechte == {"eltern": 1, "kind": 0}


def test_v8_system_verlauf(con):
    spalten = {z[1] for z in con.execute("PRAGMA table_info(system_verlauf)")}
    assert {"zeit", "temperatur", "last", "ram_frei", "platz_frei"} <= spalten


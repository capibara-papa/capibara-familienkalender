"""G2a (29.11.2026): Sicherheitstest „Kinder kommen auf keine Eltern-Seite“.

a) Jeder Eintrag aus menue.MENUE mit Sicht "eltern": ein angemeldetes Kind bekommt per GET 403 oder eine Umleitung
   weg von der Eltern-Seite (Anmeldung, PIN, Start oder Kinder-Seite) – NIE 200 mit Eltern-Inhalt.
b) Ist-Stand der Planen-Seiten der oberen Leiste (/termine, /aufgaben, /urlaub): Kinder dürfen LESEN (200), aber
   Anlegen per POST ist gesperrt (403). Ändert jemand das bewusst, muss dieser Test mit angepasst werden.
c) Wichtige Eltern-Aktionen per POST: Kind bekommt 403/Umleitung und in der Datenbank ändert sich nichts.
   Befehle nach außen (Neustart, Sicherungs-Skript) sind abgeklemmt – selbst bei einer Lücke passiert nichts.
"""
import sqlite3
import subprocess

import pytest

from conftest import KOPIE, A, anmelden

DB = KOPIE / "familie/daten/familie.db"
UMLEITUNG = (301, 302, 303, 307, 308)
# Bekannte Lücken (G2a, 29.11.2026) – NICHT im Test behoben, sondern gemeldet. Wird eine geschlossen, schlägt
# test_rechte_bekannte_luecken (strict xfail) an: dann den Eintrag hier löschen.
BEKANNTE_LUECKEN = {}   # 29.11.2026: /claude-arbeit geschlossen (nur Eltern)


def _eltern_pfade():
    import menue
    return sorted({p for _, _, eintraege in menue.MENUE for p, _s, _n, sicht in eintraege if sicht == "eltern"})


def _pfad(location):
    from urllib.parse import urlparse
    return urlparse(location or "").path or "/"


def _kind(leute):
    if not leute["kind"]:
        pytest.skip("keine Kinder in der Prüfkopie")
    return anmelden(leute["kind"][0])


def _db_stand():
    """Alle Tabellen außer dem Protokoll – vor und nach den Kinder-Versuchen vergleichen."""
    con = sqlite3.connect(DB, timeout=20)
    try:
        tabellen = [z[0] for z in con.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")]
        stand = {}
        for t in tabellen:
            if t in ("historie", "sqlite_sequence", "test003_live"):   # Protokoll und Live-Zähler ändern sich immer
                continue
            stand[t] = sorted(map(repr, con.execute(f'SELECT * FROM "{t}"').fetchall()))
        return stand
    finally:
        con.close()


def test_rechte_kind_keine_eltern_seite_im_menue(leute):
    eltern = set(_eltern_pfade())
    assert len(eltern) > 20, "Menü-Liste der Eltern-Seiten fehlt"
    c = _kind(leute)
    routen = {r.rule for r in A.app.url_map.iter_rules()}
    fehler, ist = [], {}
    for p in sorted(eltern):
        if p not in routen or p in BEKANNTE_LUECKEN:
            continue   # Seite gibt es (noch) nicht – steht dann auch nicht im Menü
        r = c.get(p)
        ziel = _pfad(r.headers.get("Location")) if r.status_code in UMLEITUNG else ""
        ist[p] = f"{r.status_code} {ziel}".strip()
        if r.status_code == 403:
            continue
        if r.status_code in UMLEITUNG and ziel != p and ziel not in eltern:
            continue
        fehler.append(f"{p} → {ist[p]}")
    print("\nG2a Kind-GET auf Eltern-Seiten:", ist)
    assert not fehler, "Kind kommt auf Eltern-Seiten: " + ", ".join(fehler)


def test_rechte_kind_planen_seiten_ist_stand(leute):
    """Ist-Stand 29.11.2026: lesen ja, anlegen nein (Formulare sind für Kinder nicht da oder werden abgewiesen)."""
    c = _kind(leute)
    vorher = _db_stand()
    for p in ("/termine", "/aufgaben", "/urlaub"):
        r = c.get(p)
        assert r.status_code == 200, f"{p}: Kinder dürfen lesen (Ist-Stand), bekam {r.status_code}"
    r = c.post("/termine", data={"titel": "G2a Kind-Termin", "datum": "2026-12-24", "person_id": str(leute["kind"][0]["id"])})
    assert r.status_code == 403, f"/termine POST als Kind: {r.status_code}"
    r = c.post("/aufgaben", data={"titel": "G2a Kind-Aufgabe", "faellig": "2026-12-24", "person_id": "frei"})
    assert r.status_code == 403, f"/aufgaben POST als Kind: {r.status_code}"
    r = c.post("/urlaube", data={"aktion": "neu", "titel": "G2a Kind-Urlaub", "von": "2026-12-24", "bis": "2026-12-26"})
    assert r.status_code == 403, f"/urlaube POST als Kind: {r.status_code}"
    assert _db_stand() == vorher, "Kinder-POST auf Planen-Seiten hat die Datenbank verändert"


def test_rechte_kind_eltern_aktionen_post(leute, monkeypatch):
    def nie(*a, **k):
        raise AssertionError(f"Kind hat einen Befehl ausgelöst: {a[:1]}")
    monkeypatch.setattr(subprocess, "run", nie)
    monkeypatch.setattr(subprocess, "Popen", nie)
    # 30.11.2026: Die WLAN-Anzeige unten rechts liest einmal pro Minute „ip addr“ (nur Anzeige). Fiel der Minutenwechsel
    # in diesen Test, wurde er zufällig rot (Wackel-Test) → Anzeige hier als frisch markieren.
    import sys
    nf = sys.modules.get("neu_funktionen")
    if nf is not None:
        monkeypatch.setitem(nf._RECHNER_CACHE, "zeit", float("inf"))
    c = _kind(leute)
    kind_id = str(leute["kind"][0]["id"])
    eltern_id = str(leute["eltern"][0]["id"]) if leute["eltern"] else kind_id
    aktionen = [
        ("/personen", {"name": "G2a Eindringling", "benutzername": "g2a", "passwort": "geheim123", "rolle": "eltern",
                       "emoji": "🙂", "farbe": "#ff0000"}),
        ("/personen/" + kind_id + "/profil", {"name": "G2a", "emoji": "🙂", "farbe": "#ff0000", "rolle": "eltern"}),
        ("/personen/" + eltern_id + "/passwort", {"neues_passwort": "g2a-neu"}),
        ("/einstellungen/bereiche", {"bereich": "essen", "an": "0"}),
        ("/einstellungen/bereiche", {"modul": "musik", "an": "0"}),
        ("/system/neustart", {}),
        ("/system/anmeldung", {"aktion": "schalter"}),
        ("/sicherung/jetzt", {}),
        ("/kalender", {"name": "G2a", "url": "https://beispiel.invalid/kal.ics"}),
        ("/termine", {"titel": "G2a", "datum": "2026-12-24"}),
    ]
    vorher = _db_stand()
    fehler, ist = [], {}
    for pfad, daten in aktionen:
        r = c.post(pfad, data=daten)
        ziel = _pfad(r.headers.get("Location")) if r.status_code in UMLEITUNG else ""
        ist[pfad] = f"{r.status_code} {ziel}".strip()
        if r.status_code != 403 and not (r.status_code in UMLEITUNG and ziel != pfad):
            fehler.append(f"{pfad} → {ist[pfad]}")
    print("\nG2a Kind-POST auf Eltern-Aktionen:", ist)
    assert not fehler, "Kind darf Eltern-Aktionen: " + ", ".join(fehler)
    nachher = _db_stand()
    geaendert = sorted(t for t in set(vorher) | set(nachher) if vorher.get(t) != nachher.get(t))
    assert not geaendert, "Kinder-POST hat diese Tabellen verändert: " + ", ".join(geaendert)


def test_rechte_bekannte_luecken(leute):
    """29.11.2026: früher offene Lücke /claude-arbeit (+ .json) ist zu – Kind bekommt 403. Neue Lücken hier NICHT
    eintragen, sondern schließen."""
    c = _kind(leute)
    assert BEKANNTE_LUECKEN == {}
    offen = [p for p in ["/claude-arbeit", "/claude-arbeit.json"] if c.get(p).status_code == 200]
    assert not offen, "Kind kommt weiter auf: " + ", ".join(offen)

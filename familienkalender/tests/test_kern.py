"""Prüfungen der Kern-Bausteine (kern_*), D2/D3-Vergleiche, E2-Aufräumen und E5-Geheimnisse.

Phase E3 (29.11.2026): unverändert aus pruefen.py (dort ganz am Ende) hierher verschoben – läuft weiter NACH
test_gesamt_alt.py (Dateien laufen alphabetisch), die Reihenfolge der Prüfungen bleibt also gleich.
"""
import os  # noqa: F401
import sqlite3
import sys  # noqa: F401
from datetime import date, timedelta
from pathlib import Path  # noqa: F401

import pytest  # noqa: F401

from conftest import (A, KOPIE, PIN, PW, _flug_zugang_leeren, _pin, anmelden, api,  # noqa: F401
                      generate_password_hash)



def test_kern_einstellungen():
    """29.11. (D1): Einstellungen werden nur noch über kern_einstellungen gelesen – lesen, lesen_viele, ferienland."""
    import kern_einstellungen as K
    pfad = KOPIE / "familie/daten/familie.db"
    con = sqlite3.connect(pfad)
    alt_land = con.execute("SELECT wert FROM einstellungen WHERE schluessel = 'ferien_land'").fetchone()
    con.execute("DELETE FROM einstellungen WHERE schluessel LIKE 'zz_pruef_d1_%'")
    con.execute("INSERT INTO einstellungen (schluessel, wert) VALUES ('zz_pruef_d1_a', 'eins')")
    con.execute("INSERT INTO einstellungen (schluessel, wert) VALUES ('zz_pruef_d1_b', '')")
    try:   # meist ist "wert" NOT NULL – dann gibt es keinen NULL-Fall zu prüfen
        con.execute("INSERT INTO einstellungen (schluessel, wert) VALUES ('zz_pruef_d1_c', NULL)")
        mit_null = True
    except sqlite3.IntegrityError:
        mit_null = False
    con.commit()
    try:
        assert K.lesen("zz_pruef_d1_a") == "eins"
        assert K.lesen("zz_pruef_d1_a", "std") == "eins"
        assert K.lesen("zz_pruef_d1_b", "std") == ""            # Zeile da: leerer Wert bleibt leer
        if mit_null:
            assert K.lesen("zz_pruef_d1_c", "std") is None      # Zeile da: NULL bleibt NULL (wie bisher)
        assert K.lesen("zz_pruef_d1_fehlt") is None
        assert K.lesen("zz_pruef_d1_fehlt", "std") == "std"
        erwartet = {"zz_pruef_d1_a": "eins", "zz_pruef_d1_b": ""}
        if mit_null:
            erwartet["zz_pruef_d1_c"] = None
        assert K.lesen_viele("zz_pruef_d1_") == erwartet
        assert K.lesen_viele("zz_pruef_d1_fehlt_") == {}
        assert K.lesen_viele("zz_pruef_d1%") == {}                # kein Platzhalter-Trick wie bei LIKE
        with A.app.app_context():                                # gemeinsame Verbindung eines Seitenaufrufs
            assert K.lesen("zz_pruef_d1_a") == "eins" and K.lesen("zz_pruef_d1_a") == "eins"
        # alte Wege liefern genau dasselbe wie vorher
        assert A._einst_wert("zz_pruef_d1_a") == "eins" and A._einst_wert("zz_pruef_d1_fehlt") is None
        assert A._einstellung("zz_pruef_d1_a") == "eins" and A._einstellung("zz_pruef_d1_fehlt") is None
        if mit_null:
            assert A._einstellung("zz_pruef_d1_c") is None and A.einst_wert("zz_pruef_d1_c", "std") == "std"
        assert A.einst_wert("zz_pruef_d1_b", "std") == ""
        assert A.einst_wert("zz_pruef_d1_fehlt", "std") == "std"
        import bereich_sprache as sp
        assert sp._einst("zz_pruef_d1_a", "x") == "eins" and sp._einst("zz_pruef_d1_fehlt", "x") == "x"
        # Ferienland: mit Wert und ohne Eintrag
        con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('ferien_land', 'DE-BY')")
        con.commit()
        assert K.ferienland() == "DE-BY"
        k2 = sqlite3.connect(pfad); k2.row_factory = sqlite3.Row
        assert K.ferienland(con=k2) == "DE-BY"
        k2.execute("SELECT 1").fetchone(); k2.close()          # übergebene Verbindung bleibt offen
        con.execute("DELETE FROM einstellungen WHERE schluessel = 'ferien_land'")
        con.commit()
        assert K.ferienland() == "DE-NW"
    finally:
        con.execute("DELETE FROM einstellungen WHERE schluessel LIKE 'zz_pruef_d1_%'")
        con.execute("DELETE FROM einstellungen WHERE schluessel = 'ferien_land'")
        if alt_land is not None:
            con.execute("INSERT INTO einstellungen (schluessel, wert) VALUES ('ferien_land', ?)", (alt_land[0],))
        con.commit()
        con.close()


# ----------------------------------------------------------------------------------------------------------------------
# 29.11.2026 (D2): kern_termine – Serienregel an einer Stelle; termine_zeitraum muss genau das liefern, was die
# Wochenansicht zeigt. Alt = die echten Daten der Wochenansicht (woche() mit handy_daten, wie /handy sie holt).
# ----------------------------------------------------------------------------------------------------------------------
def _woche_tage():
    with A.app.test_request_context("/woche", environ_base={"handy_daten": True}):
        return A.app.view_functions["woche"]()["tage"]


def _d2_alt(z):
    return ("t" if "erstellt_von" in z else "e", z["id"], z["titel"], z["start"], z["ende"])   # woche erkennt eigene so


def _d2_neu(z):
    return (z.get("art", "e"), z["id"], z["titel"], z["start"], z["ende"])


def _d2_vergleich(bis_tage):
    """Alt (Wochenansicht) und neu (termine_zeitraum) für heute … heute+bis_tage: gesamt, eingebunden, je Person."""
    import kern_termine as KT
    heute = date.today()
    bis = heute + timedelta(days=bis_tage)
    alt = [z for tg in _woche_tage() if tg["datum"] <= bis for z in tg["termine"]]
    neu = KT.termine_zeitraum(heute, bis)
    assert [z["start"] for z in neu] == sorted(z["start"] for z in neu)          # nach start sortiert
    assert all(z["datum"] == z["start"][:10] and heute.isoformat() <= z["datum"] <= bis.isoformat() for z in neu)
    # eigene Termine: genau gleich (ohne jede Aufbereitung)
    alt_t = [_d2_alt(z) for z in alt if "erstellt_von" in z]
    neu_t = [_d2_neu(z) for z in neu if z["art"] == "t"]
    assert set(neu_t) == set(alt_t), ("nur neu", sorted(set(neu_t) - set(alt_t))[:10],
                                      "nur alt", sorted(set(alt_t) - set(neu_t))[:10])
    assert len(neu_t) == len(alt_t)   # auch keine Doppelten
    # eingebundene Kalender: neu + die Aufbereitung der Wochenansicht (Müll, Fahrzeiten, Dienste) = alt
    with A.app.app_context():
        import db as _db
        c = _db.verbindung()
        neu_e = A._termine_aufbereiten([dict(z) for z in A._ext_aufbereiten(c, [z for z in neu if z["art"] == "e"])])
    assert sorted(_d2_neu(z) for z in neu_e) == sorted(_d2_alt(z) for z in alt if "erstellt_von" not in z)
    # je Person (eigene Termine): Wochenansicht nennt pnamen (mehrere Personen) bzw. pname
    k = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    namen = {z[0]: z[1] for z in k.execute("SELECT id, name FROM personen")}
    k.close()
    je_alt, je_neu = {}, {}
    for z in alt:
        if "erstellt_von" in z:
            for n in (z.get("pnamen") or ([z["pname"]] if z.get("pname") else ["(Familie)"])):
                je_alt.setdefault(n, set()).add(_d2_alt(z))
    for z in neu:
        if z["art"] == "t":
            for n in ([namen[p] for p in z["personen"]] or ["(Familie)"]):
                je_neu.setdefault(n, set()).add(_d2_neu(z))
    assert je_neu == je_alt
    # Filter „person“: eigene + Familie; ohne familie_mit nur eigene
    for pid, n in namen.items():
        mit = {_d2_neu(z) for z in KT.termine_zeitraum(heute, bis, person=pid) if z["art"] == "t"}
        assert mit == je_alt.get(n, set()) | je_alt.get("(Familie)", set())
        ohne = KT.termine_zeitraum(heute, bis, person=pid, familie_mit=False, mit_extern=False)
        assert {_d2_neu(z) for z in ohne} == je_alt.get(n, set())
    return neu


def _verteilen_wie_vorher(zeilen, erster, letzter):
    """01.12.2026: Termine über Mitternacht werden jetzt je Tag zerlegt (test_ueber_nacht_01_12.py). Dieser Vergleich prüft
    weiter Serien/Ferien/Ausnahmen – dafür wird die Verteilung je Tag wie vorher gemacht (nur nach Start-Tag)."""
    j = {}
    for z in zeilen:
        j.setdefault(z["start"][:10], []).append(z)
    return j


def test_kern_termine_gleich_woche(leute, monkeypatch):
    """29.11. (D2): termine_zeitraum(heute, heute+183) = was die Wochenansicht zeigt – mit Prüf-Serien aller Arten."""
    monkeypatch.setattr(A, "termine_nach_tagen", _verteilen_wie_vorher)
    import kern_termine as KT
    _d2_vergleich(60)   # erst die unveränderte Prüfkopie ohne Prüf-Serien (60 Tage)
    heute = date.today()
    t = lambda n: (heute + timedelta(days=n)).isoformat()   # noqa: E731
    p = [x["id"] for x in leute["eltern"] + leute["kind"]][:3]
    p1, p3 = p[0], p[-1]
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    land = (con.execute("SELECT ferien_land FROM personen WHERE id = ?", (p3,)).fetchone()[0]
            or KT.kern_einstellungen.ferienland())
    tag31 = next(heute + timedelta(days=i) for i in range(62) if (heute + timedelta(days=i)).day == 31)
    neu = {}

    def termin(titel, start, ende, person=None, ganz=0, wdh=None, wt=None, wbis=None, pause=0, erinnerung=None):
        neu[titel] = con.execute(
            "INSERT INTO termine (titel, person_id, start, ende, ganztaegig, wiederholung, wochentage, wiederholung_bis, "
            "ferien_pausieren, erinnerung1_min, erstellt_von) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (titel, person, start, ende, ganz, wdh, wt, wbis, pause, erinnerung, p1)).lastrowid
    try:
        termin("Prüf-D2-MoMiFr", t(0) + "T07:30", t(0) + "T08:00", p1, wdh="woechentlich", wt="0,2,4")
        termin("Prüf-D2-Zweiwoechig", t(0) + "T16:00", t(0) + "T17:00", p3, wdh="zweiwoechentlich", wt="1,3")
        termin("Prüf-D2-Am31", tag31.isoformat() + "T09:00", tag31.isoformat() + "T09:30", p1, wdh="monatlich")
        termin("Prüf-D2-Jaehrlich", t(5) + "T00:00", t(5) + "T23:59", None, ganz=1, wdh="jaehrlich")
        termin("Prüf-D2-Taeglich", t(0) + "T20:00", t(0) + "T20:15", p3, wdh="taeglich", wbis=t(20), erinnerung=10)
        termin("Prüf-D2-Ausnahme", t(0) + "T12:00", t(0) + "T13:00", p1, wdh="woechentlich")
        con.execute("INSERT INTO termin_ausnahmen (termin_id, datum, art) VALUES (?, ?, 'entfaellt')",
                    (neu["Prüf-D2-Ausnahme"], t(7)))
        termin("Prüf-D2-Ferienpause", t(0) + "T08:00", t(0) + "T08:30", p3, wdh="taeglich", wbis=t(30), pause=1)
        con.execute("INSERT INTO ferien (land, name, art, start, ende) VALUES (?, 'Prüf-D2-Ferien', 'ferien', ?, ?)",
                    (land, t(3), t(6)))
        termin("Prüf-D2-Ganztag", t(2) + "T00:00", t(2) + "T23:59", p1, ganz=1)
        termin("Prüf-D2-Einzel", t(4) + "T10:00", t(4) + "T11:00", p3)
        termin("Prüf-D2-Mehrere", t(3) + "T15:00", t(3) + "T16:00", p1)
        for x in p:
            con.execute("INSERT INTO termin_personen (termin_id, person_id) VALUES (?, ?)", (neu["Prüf-D2-Mehrere"], x))
        termin("Prüf-D2-Familie", t(1) + "T18:00", t(1) + "T19:00", None)
        con.commit()
        ergebnis = _d2_vergleich(183)
        tage = {}
        for z in ergebnis:
            if z["art"] == "t" and z["titel"].startswith("Prüf-D2-"):
                tage.setdefault(z["titel"], []).append(z["datum"])
        # Stichproben, damit der Vergleich nicht „leer gleich leer“ ist
        assert t(7) not in tage["Prüf-D2-Ausnahme"] and t(14) in tage["Prüf-D2-Ausnahme"]
        assert not {t(3), t(4), t(5), t(6)} & set(tage["Prüf-D2-Ferienpause"]) and t(2) in tage["Prüf-D2-Ferienpause"]
        assert len(tage["Prüf-D2-Taeglich"]) == 21 and tage["Prüf-D2-Jaehrlich"] == [t(5)]
        assert all(d[8:10] == "31" for d in tage["Prüf-D2-Am31"]) and len(tage["Prüf-D2-Am31"]) >= 2
        assert all(date.fromisoformat(d).weekday() in (0, 2, 4) for d in tage["Prüf-D2-MoMiFr"])
        assert all(date.fromisoformat(d).weekday() in (1, 3) for d in tage["Prüf-D2-Zweiwoechig"])
        assert tage["Prüf-D2-Familie"] == [t(1)] and tage["Prüf-D2-Einzel"] == [t(4)]
        z = next(z for z in ergebnis if z["titel"] == "Prüf-D2-Mehrere")
        assert sorted(z["personen"]) == sorted(p) and z["art"] == "t" and "pname" in z and "pland" in z
        assert next(z for z in ergebnis if z["titel"] == "Prüf-D2-Familie")["personen"] == []
        # weitere Filter
        bis = heute + timedelta(days=183)
        titel = lambda liste: {z["titel"] for z in liste}   # noqa: E731
        assert not {"Prüf-D2-Ganztag", "Prüf-D2-Jaehrlich"} & titel(KT.termine_zeitraum(heute, bis, nur_mit_uhrzeit=True))
        er = KT.termine_zeitraum(heute, bis, nur_mit_erinnerung=True)
        assert "Prüf-D2-Taeglich" in titel(er) and "Prüf-D2-Einzel" not in titel(er) and all(z["art"] == "t" for z in er)
        assert all(z["art"] == "t" for z in KT.termine_zeitraum(heute, bis, mit_extern=False))
        assert not any(z.get("qart") == "muell" for z in KT.termine_zeitraum(heute, bis, ohne_muell=True))
        assert not any(z["titel"].startswith(KT.HA_ANFANG) for z in KT.termine_zeitraum(heute, bis, ohne_ha_hinweis=True))
        # übergebene Verbindung wird nicht geschlossen
        k2 = KT.db.verbindung()
        KT.termine_zeitraum(heute, heute, con=k2)
        k2.execute("SELECT 1").fetchone()
        k2.close()
    finally:
        for i in neu.values():
            con.execute("DELETE FROM termin_personen WHERE termin_id = ?", (i,))
            con.execute("DELETE FROM termin_ausnahmen WHERE termin_id = ?", (i,))
            con.execute("DELETE FROM termine WHERE id = ?", (i,))
        con.execute("DELETE FROM ferien WHERE name = 'Prüf-D2-Ferien'")
        con.commit()
        con.close()


def test_kern_termine_tage_fest():
    """29.11. (D2): termin_tage mit festen Tagen (Monatswechsel, 29.02.2028, 31. im Februar) – ohne echte Uhr."""
    import kern_termine as KT
    D = date.fromisoformat
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    con.execute("CREATE TABLE ferien (land TEXT, name TEXT, art TEXT, start TEXT, ende TEXT)")
    con.execute("CREATE TABLE termin_ausnahmen (termin_id INTEGER, datum TEXT, art TEXT)")
    con.execute("INSERT INTO ferien VALUES ('DE-NW', 'F', 'ferien', '2028-03-01', '2028-03-02')")
    con.execute("INSERT INTO ferien VALUES ('DE-NW', 'B', 'brueckentag', '2028-02-27', '2028-02-27')")
    con.execute("INSERT INTO termin_ausnahmen VALUES (7, '2028-02-29', 'entfaellt')")
    con.execute("INSERT INTO termin_ausnahmen VALUES (7, '2028-02-28', 'verschoben')")

    def rt(start, wdh=None, wt=None, bis=None, pause=0, pland=None, id_=1):
        return {"id": id_, "start": start + "T10:00", "ende": start + "T11:00", "wiederholung": wdh, "wochentage": wt,
                "wiederholung_bis": bis, "ferien_pausieren": pause, "pland": pland}
    vorrat = KT.ferien_und_ausnahmen(con)

    def tage(r, von, bis):
        a = KT.termin_tage(r, D(von), D(bis), con, "DE-NW")
        assert KT.termin_tage(r, D(von), D(bis), con, "DE-NW", vorrat) == a   # vorgeladen = einzeln abgefragt
        return [d.isoformat() for d in a]
    # monatlich am 31.: Monate ohne 31. fallen aus
    assert tage(rt("2028-01-31", "monatlich"), "2028-01-01", "2028-07-31") == [
        "2028-01-31", "2028-03-31", "2028-05-31", "2028-07-31"]
    # jährlich am 29.02.: nur im Schaltjahr
    assert tage(rt("2024-02-29", "jaehrlich"), "2027-01-01", "2029-12-31") == ["2028-02-29"]
    # täglich über den Monatswechsel bis wiederholung_bis
    assert tage(rt("2028-02-27", "taeglich", bis="2028-03-02"), "2028-02-01", "2028-03-31") == [
        "2028-02-27", "2028-02-28", "2028-02-29", "2028-03-01", "2028-03-02"]
    # Ferienpause (nur art 'ferien', Land der Person vor Familienland)
    assert tage(rt("2028-02-27", "taeglich", bis="2028-03-03", pause=1), "2028-02-01", "2028-03-31") == [
        "2028-02-27", "2028-02-28", "2028-02-29", "2028-03-03"]
    assert len(tage(rt("2028-02-27", "taeglich", bis="2028-03-03", pause=1, pland="DE-BY"), "2028-02-01", "2028-03-31")) == 6
    # einzeln gelöschter Tag (nur 'entfaellt'; 'verschoben' kennt die Regel noch nicht)
    assert tage(rt("2028-02-27", "taeglich", bis="2028-03-01", id_=7), "2028-02-01", "2028-03-31") == [
        "2028-02-27", "2028-02-28", "2028-03-01"]
    # wöchentlich Mo+Mi, zweiwöchentlich am Starttag, Start vor dem Zeitraum
    assert tage(rt("2028-02-28", "woechentlich", "0,2", bis="2028-03-12"), "2028-02-01", "2028-03-31") == [
        "2028-02-28", "2028-03-01", "2028-03-06", "2028-03-08"]
    assert tage(rt("2028-02-28", "zweiwoechentlich"), "2028-02-01", "2028-03-31") == ["2028-02-28", "2028-03-13", "2028-03-27"]
    assert tage(rt("2028-02-14", "zweiwoechentlich", "0"), "2028-03-01", "2028-03-31") == ["2028-03-13", "2028-03-27"]
    # Einzeltermin, unbekannte Wiederholung, Zeitraum vor dem Start
    assert tage(rt("2028-02-29"), "2028-02-29", "2028-02-29") == ["2028-02-29"]
    assert tage(rt("2028-02-29"), "2028-03-01", "2028-03-31") == []
    assert tage(rt("2028-02-29", "alle_n_tage"), "2028-02-01", "2028-03-31") == []
    assert tage(rt("2028-03-10", "taeglich"), "2028-02-01", "2028-03-01") == []
    # alter Name in app leitet weiter
    assert A.termin_tage is KT.termin_tage and A.termin_entfaellt is KT.termin_entfaellt
    import bereich_kalender
    assert bereich_kalender.HA_ANFANG == KT.HA_ANFANG == "⚠️ Für morgen:"
    con.close()


def test_kern_termine_allein_importierbar():
    """29.11. (D2): kern_termine braucht weder app noch neu_funktionen noch Bereiche."""
    import subprocess
    r = subprocess.run([sys.executable, "-c",
                        "import sys, kern_termine; "
                        "assert not [m for m in sys.modules if m in ('app', 'neu_funktionen') or m.startswith('bereich_')], "
                        "sorted(sys.modules); print('ok')"],
                       cwd=str(KOPIE / "familie/app"), env={**os.environ, "HOME": str(KOPIE)},
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and r.stdout.strip() == "ok", r.stderr


# ----------------------------------------------------------------------------------------------------------------------
# 29.11.2026 (D3): Bereiche lesen Termine über kern_termine.termine_zeitraum. Je Bereich steht hier die ALTE Funktion als
# Kopie (_alt_…) und muss auf denselben Daten (echte Prüfkopie + Prüf-Termine) GENAU dasselbe liefern wie die neue.
# ----------------------------------------------------------------------------------------------------------------------
def _alt_naechste_termine(jetzt, anzahl=2):
    from datetime import datetime as _dt
    from datetime import timedelta as _td
    import db
    import kern_einstellungen as K
    heute = jetzt.date()
    bis = heute + _td(days=1)
    con = db.verbindung()
    try:
        std_land = K.ferienland(con=con)
        namen = {z["id"]: dict(z) for z in con.execute("SELECT id, name, emoji, farbe FROM personen")}
        liste = []
        for rt in con.execute("SELECT t.*, p.ferien_land AS pland FROM termine t LEFT JOIN personen p ON p.id = t.person_id "
                              "WHERE t.ganztaegig = 0 AND substr(t.start,1,10) <= ? AND (substr(t.start,1,10) >= ? OR length(t.wiederholung) > 0)",
                              (bis.isoformat(), heute.isoformat())).fetchall():
            for d in A.termin_tage(rt, heute, bis, con, std_land):
                liste.append((d.isoformat() + " " + rt["start"][11:16], rt["titel"], rt["person_id"]))
        from bereich_kalender import HA_ANFANG
        for e in con.execute("SELECT e.titel, e.start, q.person_id FROM externe_termine e JOIN kalender_quellen q ON q.id = e.quelle_id "
                             "WHERE coalesce(e.ganztaegig,0) = 0 AND q.art != 'muell' AND substr(e.start,1,10) BETWEEN ? AND ?",
                             (heute.isoformat(), bis.isoformat())):
            if not (e["titel"] or "").startswith(HA_ANFANG):
                liste.append((e["start"].replace("T", " ")[:16], e["titel"], e["person_id"]))
    finally:
        con.close()
    raus = []
    for start, titel, pid in sorted(liste):
        try:
            b = _dt.fromisoformat(start)
        except ValueError:
            continue
        if b < jetzt - _td(minutes=5) or start[11:16] == "00:00":
            continue
        p = namen.get(pid, {})
        raus.append({"titel": titel, "beginn": b.isoformat(timespec="minutes"), "uhr": b.strftime("%H:%M"),
                     "morgen": b.date() > heute, "emoji": p.get("emoji") or "👨‍👩‍👧‍👦", "farbe": p.get("farbe") or "#bbb"})
        if len(raus) >= anzahl:
            break
    return raus


def _alt_heutige_fahrten(heute):
    from datetime import datetime as _dt
    from datetime import timedelta as _td
    import db
    import kern_einstellungen as K
    import bereich_losfahren as lf
    iso = heute.isoformat()
    con = db.verbindung()
    try:
        std_land = K.ferienland(con=con)
        zeilen = []
        for rt in con.execute(
                "SELECT t.*, p.ferien_land AS pland FROM termine t LEFT JOIN personen p ON p.id = t.person_id "
                "WHERE t.ganztaegig = 0 AND substr(t.start,1,10) <= ? AND (substr(t.start,1,10) >= ? OR length(t.wiederholung) > 0)",
                (iso, iso)).fetchall():
            if heute in A.termin_tage(rt, heute, heute, con, std_land):
                zeilen.append({**dict(rt), "start": iso + rt["start"][10:], "ende": iso + rt["ende"][10:], "_art": "t"})
        for e in con.execute(
                "SELECT e.*, q.person_id AS person_id FROM externe_termine e JOIN kalender_quellen q ON q.id = e.quelle_id "
                "WHERE substr(e.start,1,10) = ? AND coalesce(e.ganztaegig, 0) = 0 AND q.art != 'muell'", (iso,)).fetchall():
            zeilen.append({**dict(e), "_art": "e"})
        tp = {}
        for z in con.execute("SELECT termin_id, person_id FROM termin_personen"):
            tp.setdefault(z["termin_id"], []).append(z["person_id"])
    finally:
        con.close()
    zeilen = A._termine_aufbereiten(zeilen)
    raus = []
    for z in zeilen:
        f = z.get("fahrzeit")
        s = (z.get("start") or "").replace("T", " ")
        if not f or len(s) < 16 or s[11:16] == "00:00":
            continue
        if lf.ist_bereitschaft(z.get("titel")):
            continue
        try:
            beginn = _dt.fromisoformat(s[:16])
        except ValueError:
            continue
        pers = tp.get(z.get("id"), []) if z["_art"] == "t" else []
        if not pers and z.get("person_id"):
            pers = [z["person_id"]]
        raus.append({"key": f"los|{z['_art']}|{(z.get('titel') or '')[:60]}|{iso}|{s[11:16]}", "titel": z.get("titel") or "Termin",
                     "beginn": beginn, "abfahrt": beginn - _td(minutes=int(f)), "fahrzeit": int(f), "personen": pers})
    return sorted(raus, key=lambda x: x["abfahrt"])


def _alt_ereignisse(wer):
    from datetime import datetime as _dt
    from datetime import timedelta as _td
    import db
    import kern_einstellungen as K
    heute = date.today()
    von, bis = heute - _td(days=30), heute + _td(days=365)
    pid = None if wer == "familie" else int(wer)
    con = db.verbindung()
    try:
        std_land = K.ferienland(con=con)
        mit = {}
        for z in con.execute("SELECT termin_id, person_id FROM termin_personen"):
            mit.setdefault(z["termin_id"], set()).add(z["person_id"])
        raus = []
        for rt in con.execute("SELECT t.*, p.ferien_land AS pland FROM termine t LEFT JOIN personen p ON p.id = t.person_id "
                              "WHERE substr(t.start,1,10) <= ? AND (substr(t.start,1,10) >= ? OR length(t.wiederholung) > 0)",
                              (bis.isoformat(), von.isoformat())).fetchall():
            beteiligt = mit.get(rt["id"]) or ({rt["person_id"]} if rt["person_id"] else set())
            if pid is not None and beteiligt and pid not in beteiligt:
                continue
            dauer = _dt.fromisoformat(rt["ende"][:16].replace("T", " ")) - _dt.fromisoformat(rt["start"][:16].replace("T", " ")) \
                if len(rt["ende"] or "") >= 16 and len(rt["start"] or "") >= 16 else _td()
            for d in A.termin_tage(rt, max(von, date.fromisoformat(rt["start"][:10])), bis, con, std_land):
                s = d.isoformat() + (rt["start"] or "")[10:16]
                e = (_dt.fromisoformat(s.replace("T", " ")) + dauer).strftime("%Y-%m-%d %H:%M") if len(s) >= 16 else s
                raus.append({"uid": f"t{rt['id']}-{d.isoformat()}", "titel": rt["titel"], "start": s, "ende": e,
                             "ganz": bool(rt["ganztaegig"]), "ort": rt["ort"] if "ort" in rt.keys() else "",
                             "text": rt["beschreibung"] or ""})
        q_sql = "SELECT e.*, q.name AS qname FROM externe_termine e JOIN kalender_quellen q ON q.id = e.quelle_id " \
                "WHERE substr(e.start,1,10) BETWEEN ? AND ?"
        par = [von.isoformat(), bis.isoformat()]
        if pid is not None:
            q_sql += " AND (q.person_id = ? OR q.person_id IS NULL)"
            par.append(pid)
        for e in con.execute(q_sql, par):
            raus.append({"uid": f"e{e['quelle_id']}-{e['start']}-{abs(hash(e['titel'])) % 10**8}", "titel": e["titel"], "start": e["start"],
                         "ende": e["ende"], "ganz": bool(e["ganztaegig"]), "ort": e["ort"] or "", "text": e["beschreibung"] or ""})
    finally:
        con.close()
    return raus


def _alt_daten_heute(pid, jetzt):
    import re as _re
    from datetime import timedelta as _timedelta
    import db
    import kern_einstellungen as K
    heute = jetzt.date()
    con = db.verbindung()
    try:
        std_land = K.ferienland(con=con)
        mit = {z[0] for z in con.execute("SELECT termin_id FROM termin_personen WHERE person_id = ?", (pid,))} \
            if con.execute("SELECT 1 FROM sqlite_master WHERE name = 'termin_personen'").fetchone() else set()
        zeilen = con.execute("SELECT t.*, p.ferien_land AS pland FROM termine t LEFT JOIN personen p ON p.id = t.person_id "
                             "WHERE substr(t.start,1,10) <= ? AND (substr(t.start,1,10) >= ? OR length(t.wiederholung) > 0)",
                             (heute.isoformat(), heute.isoformat())).fetchall()
        termine = []
        for t in zeilen:
            if not (t["person_id"] == pid or t["id"] in mit):
                continue
            try:
                tage = A.termin_tage(t, heute, heute, con, std_land)
            except Exception:
                tage = [heute] if t["start"][:10] == heute.isoformat() else []
            if heute in tage and not t["ganztaegig"] and t["start"][11:16] >= jetzt.strftime("%H:%M"):
                termine.append((t["start"][11:16], t["titel"]))
        qs = [z[0] for z in con.execute("SELECT id FROM kalender_quellen WHERE person_id = ?", (pid,))]
        ha, tests = [], []
        if qs:
            marke = ",".join("?" * len(qs))
            fertig = {z[0] for z in con.execute("SELECT schluessel FROM hausaufgaben_haken")} \
                if con.execute("SELECT 1 FROM sqlite_master WHERE name = 'hausaufgaben_haken'").fetchone() else set()
            from bereich_kalender import HA_ANFANG, ha_schluessel
            for e in con.execute(f"SELECT * FROM externe_termine WHERE quelle_id IN ({marke}) AND substr(start,1,10) BETWEEN ? AND ? "
                                 "ORDER BY start", (*qs, heute.isoformat(), (heute + _timedelta(days=5)).isoformat())):
                titel, tag = e["titel"] or "", date.fromisoformat(e["start"][:10])
                if titel.startswith(HA_ANFANG):
                    rest = titel[len(HA_ANFANG):].strip()
                    fach = rest.split(":")[0].strip()
                    if _re.search(r"\b(test|arbeit|klausur|lzk|klassenarbeit|vokabeltest)", rest, _re.I):
                        tests.append((tag + _timedelta(days=1), fach, "Test"))
                    if tag == heute and ha_schluessel(e["quelle_id"], e["start"], titel) not in fertig:
                        ha.append(fach)
                elif "📝" in titel:
                    tests.append((tag, titel.replace("📝", "").split("·")[0].strip(), "Arbeit"))
                elif tag == heute and not e["ganztaegig"] and e["start"][11:16] >= jetzt.strftime("%H:%M") \
                        and not titel.startswith(("🔄", "❌")):
                    termine.append((e["start"][11:16], titel))
        return {"termine": sorted(termine)[:3], "ha": ha, "tests": sorted(set(tests))[:2]}
    finally:
        con.close()


def _alt_erinnerungen(jetzt):
    import math
    import db
    import kern_einstellungen as K
    from datetime import datetime
    heute = jetzt.date()
    bis = heute + timedelta(days=2)
    con = db.verbindung()
    std_land = K.ferienland(con=con)
    zeilen = con.execute(
        "SELECT t.*, p.name AS pname, p.farbe AS pfarbe, p.emoji AS pemoji, "
        "p.ferien_land AS pland FROM termine t LEFT JOIN personen p ON p.id = t.person_id "
        "WHERE (t.erinnerung1_min IS NOT NULL OR t.erinnerung2_min IS NOT NULL) "
        "AND substr(t.start,1,10) <= ? "
        "AND (substr(t.start,1,10) >= ? OR length(t.wiederholung) > 0)",
        (bis.isoformat(), heute.isoformat())).fetchall()
    liste = []
    for rt in zeilen:
        for d in A.termin_tage(rt, heute, bis, con, std_land):
            if rt["ganztaegig"]:
                beginn = datetime.fromisoformat(d.isoformat() + "T08:00")
            else:
                beginn = datetime.fromisoformat(d.isoformat() + rt["start"][10:16])
            mins = [m for m in (rt["erinnerung1_min"], rt["erinnerung2_min"]) if m is not None]
            if beginn <= jetzt and not (0 in mins and jetzt - beginn < timedelta(minutes=10)):
                continue
            aktiv = [m for m in mins if beginn - timedelta(minutes=m) <= jetzt]
            if not aktiv:
                continue
            m = min(aktiv)
            if d == heute:
                tag = "Heute"
            elif d == heute + timedelta(days=1):
                tag = "Morgen"
            else:
                tag = d.strftime("%d.%m.")
            liste.append({
                "key": f"{rt['id']}|{d.isoformat()}|{m}", "titel": rt["titel"], "person_id": rt["person_id"],
                "person": rt["pname"] or "", "emoji": rt["pemoji"] or "", "farbe": rt["pfarbe"] or "#4f8cff",
                "beginn": beginn.isoformat(timespec="minutes"),
                "rest_min": max(0, math.ceil((beginn - jetzt).total_seconds() / 60)),
                "tag": tag, "uhr": beginn.strftime("%H:%M"), "ganztaegig": bool(rt["ganztaegig"]),
                "wichtig": rt["wichtigkeit"] <= 2})
    liste.extend(A.geburtstag_erinnerungen(con, jetzt))
    con.close()
    liste.sort(key=lambda x: x["beginn"])
    return liste


def _alt_naechster_termin(jetzt):
    import db
    import kern_einstellungen as K
    from datetime import datetime
    heute = jetzt.date()
    bis = heute + timedelta(days=2)
    con = db.verbindung()
    std_land = K.ferienland(con=con)
    zeilen = con.execute(
        "SELECT t.*, p.emoji AS pemoji, p.ferien_land AS pland FROM termine t LEFT JOIN personen p ON p.id = t.person_id "
        "WHERE substr(t.start,1,10) <= ? AND (substr(t.start,1,10) >= ? OR length(t.wiederholung) > 0)",
        (bis.isoformat(), heute.isoformat())).fetchall()
    beste = None
    for rt in zeilen:
        for d in A.termin_tage(rt, heute, bis, con, std_land):
            if rt["ganztaegig"]:
                beginn = datetime.fromisoformat(d.isoformat() + "T23:59")
            else:
                beginn = datetime.fromisoformat(d.isoformat() + rt["start"][10:16])
                if beginn <= jetzt:
                    continue
            if beste is None or beginn < beste[0]:
                beste = (beginn, rt)
    con.close()
    if not beste:
        return None
    b, rt = beste
    tag = "Heute" if b.date() == heute else ("Morgen" if b.date() == heute + timedelta(days=1) else "Übermorgen")
    zeit = "ganztägig" if rt["ganztaegig"] else b.strftime("%H:%M")
    return f"{tag}, {zeit}: {rt['pemoji'] or ''} {rt['titel']}".replace("  ", " ")


class _D3Uhr:
    """Feste Uhr für die D3-Vergleiche (alt und neu sehen dieselbe Zeit)."""
    jetzt = None


def _d3_fest_klasse():
    from datetime import datetime as _dtm

    class _Fest(_dtm):
        @classmethod
        def now(cls, tz=None):
            return _D3Uhr.jetzt
    return _Fest


def test_d3_bereiche_gleich_wie_vorher(leute, monkeypatch):
    """29.11. (D3): Schoner, Losfahren, Abo, Sprache, Erinnerungen, Nachtuhr lesen über kern_termine – Ergebnis wie vorher."""
    from datetime import datetime as _dtm
    import bereich_abo
    import bereich_losfahren
    import bereich_schoner_termin
    import bereich_sprache
    heute = date.today()
    t = lambda n: (heute + timedelta(days=n)).isoformat()   # noqa: E731
    p = [x["id"] for x in leute["eltern"] + leute["kind"]][:3]
    p1, p3 = p[0], p[-1]
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db", timeout=20)
    neu, quellen = {}, []

    def termin(titel, start, ende, person=None, ganz=0, wdh=None, fahrzeit=None, erinnerung=None, ort=None,
               wbis=None, pause=0, erinnerung2=None):
        neu[titel] = con.execute(
            "INSERT INTO termine (titel, person_id, start, ende, ganztaegig, wiederholung, fahrzeit, "
            "erinnerung1_min, ort, beschreibung, erstellt_von, wiederholung_bis, ferien_pausieren, erinnerung2_min) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (titel, person, start, ende, ganz, wdh, fahrzeit, erinnerung, ort, "Prüf-Text " + titel, p1,
             wbis, pause, erinnerung2)).lastrowid

    def quelle(name, person, art):
        q = con.execute("INSERT INTO kalender_quellen (name, url, person_id, art) VALUES (?, 'http://pruef.invalid/x.ics', ?, ?)",
                        (name, person, art)).lastrowid
        quellen.append(q)
        return q

    def extern(q, titel, start, ende, ganz=0):
        con.execute("INSERT INTO externe_termine (quelle_id, titel, ort, start, ende, ganztaegig) VALUES (?, ?, 'Prüfweg 1', ?, ?, ?)",
                    (q, titel, start, ende, ganz))

    def uhr(minuten):
        _D3Uhr.jetzt = _dtm.combine(heute, _dtm.min.time()) + timedelta(minutes=minuten)
        return _D3Uhr.jetzt
    try:
        termin("Prüf-D3-Frueh", t(0) + "T09:00", t(0) + "T10:00", p1, fahrzeit=20, erinnerung=3000, ort="Prüfort")
        termin("Prüf-D3-Gleichzeitig", t(0) + "T09:00", t(0) + "T09:30", p3, fahrzeit=20, erinnerung=3000)
        termin("Prüf-D3-Leerzeichen", t(0) + " 13:00", t(0) + " 14:00", p3, fahrzeit=15)
        termin("Prüf-D3-Mehrere", t(0) + "T15:00", t(0) + "T16:00", p1, fahrzeit=10, erinnerung=0)
        for x in sorted(set(p)):
            con.execute("INSERT INTO termin_personen (termin_id, person_id) VALUES (?, ?)", (neu["Prüf-D3-Mehrere"], x))
        termin("Prüf-D3-Familie", t(1) + "T08:00", t(1) + "T09:00", None, erinnerung=3000)
        termin("Prüf-D3-Ganztag", t(0) + "T00:00", t(0) + "T23:59", p3, ganz=1, erinnerung=3000)
        termin("Prüf-D3-Nachtserie", t(-7) + "T22:00", t(-6) + "T01:30", p1, wdh="woechentlich", fahrzeit=30)
        termin("Prüf-D3-Taeglich", t(-3) + "T18:00", t(-3) + "T19:00", p3, wdh="taeglich", fahrzeit=25, erinnerung=3000)
        termin("📟 Prüf-D3-Bereitschaft", t(0) + "T05:00", t(0) + "T12:00", p1, fahrzeit=40)
        # Serien-Sonderfälle: Ende heute / morgen (schon vorbei geht nicht: Grundregel 4 verbietet das Löschen), Ferienpause, einzeln gelöschter Tag, zweite Erinnerung
        termin("Prüf-D3-BisHeute", t(-5) + "T17:00", t(-5) + "T17:30", p1, wdh="taeglich", wbis=t(0), fahrzeit=5, erinnerung=3000)
        termin("Prüf-D3-BisMorgen", t(-5) + "T17:10", t(-5) + "T17:40", p1, wdh="taeglich", wbis=t(1), fahrzeit=5, erinnerung=3000)
        termin("Prüf-D3-Ferienpause", t(-5) + "T14:00", t(-5) + "T14:30", p3, wdh="taeglich", pause=1, fahrzeit=5, erinnerung=3000)
        import kern_einstellungen
        land = con.execute("SELECT ferien_land FROM personen WHERE id = ?", (p3,)).fetchone()[0] or kern_einstellungen.ferienland()
        con.execute("INSERT INTO ferien (land, name, art, start, ende) VALUES (?, 'Prüf-D3-Ferien', 'ferien', ?, ?)",
                    (land, t(0), t(1)))
        termin("Prüf-D3-Ausnahme", t(-5) + "T12:30", t(-5) + "T13:00", p1, wdh="taeglich", fahrzeit=5, erinnerung=3000)
        con.execute("INSERT INTO termin_ausnahmen (termin_id, datum, art) VALUES (?, ?, 'entfaellt')", (neu["Prüf-D3-Ausnahme"], t(0)))
        termin("Prüf-D3-Erinnerung2", t(0) + "T19:00", t(0) + "T19:30", p1, erinnerung2=3000)
        qk = quelle("Prüf-D3-Kalender", p3, "kalender")
        extern(qk, "Prüf-D3-Extern", t(0) + "T11:00", t(0) + "T12:00")
        extern(qk, "Prüf-D3-ExternMorgen", t(1) + "T10:00", t(1) + "T10:30")
        extern(qk, "⚠️ Für morgen: Mathe: Seite 12", t(0) + "T07:45", t(0) + "T08:30")
        extern(qk, "Prüf-D3-ExternGanz", t(0) + "T00:00", t(0) + "T23:59", ganz=1)
        qf = quelle("Prüf-D3-Gemeinsam", None, "kalender")
        extern(qf, "Prüf-D3-Gemeinsam", t(0) + "T16:30", t(0) + "T17:00")
        qm = quelle("Prüf-D3-Muell", None, "muell")
        extern(qm, "Prüf-D3-Tonne", t(0) + "T10:00", t(0) + "T10:15")
        con.commit()
        fest = uhr(1)   # 00:01 – alles von heute liegt noch vorn
        # 1. Schoner
        for anzahl in (2, 50):
            assert bereich_schoner_termin.naechste_termine(fest, anzahl) == _alt_naechste_termine(fest, anzahl)
        n = [x["titel"] for x in bereich_schoner_termin.naechste_termine(fest, 50)]
        assert "Prüf-D3-Frueh" in n and "Prüf-D3-Extern" in n and "Prüf-D3-Tonne" not in n and "Prüf-D3-Ganztag" not in n
        assert not any(x.startswith("⚠️") for x in n)

        # 2. Losfahren (Reihenfolge nach Abfahrt; bei gleicher Abfahrt egal, Personen als Menge)
        def los(liste):
            return sorted(({**f, "personen": sorted(f["personen"])} for f in liste), key=lambda f: (f["abfahrt"], f["key"]))
        neu_los = bereich_losfahren.heutige_fahrten(heute)
        assert los(neu_los) == los(_alt_heutige_fahrten(heute))
        assert [f["abfahrt"] for f in neu_los] == sorted(f["abfahrt"] for f in neu_los)
        lt = {f["titel"]: f for f in neu_los}
        assert "Prüf-D3-Frueh" in lt and "Prüf-D3-Leerzeichen" in lt and "Prüf-D3-Taeglich" in lt and "Prüf-D3-Nachtserie" in lt
        assert sorted(lt["Prüf-D3-Mehrere"]["personen"]) == sorted(set(p)) and "📟 Prüf-D3-Bereitschaft" not in lt
        # 3. Abo (für die Familie und jede Person)
        for wer in ["familie"] + [str(x["id"]) for x in leute["eltern"] + leute["kind"]]:
            alt_abo, neu_abo = _alt_ereignisse(wer), bereich_abo.ereignisse(wer)
            assert sorted(neu_abo, key=str) == sorted(alt_abo, key=str), wer
            assert neu_abo == alt_abo, ("Reihenfolge", wer)
        nacht = [e for e in bereich_abo.ereignisse("familie") if e["titel"] == "Prüf-D3-Nachtserie"]
        assert nacht and all(e["ende"][:10] > e["start"][:10] and e["ende"][11:16] == "01:30" for e in nacht)
        assert any(e["titel"] == "Prüf-D3-Tonne" for e in bereich_abo.ereignisse("familie"))   # Abo exportiert auch Müll
        tage = {}
        for e in bereich_abo.ereignisse("familie"):
            tage.setdefault(e["titel"], set()).add(e["start"][:10])
        assert max(tage["Prüf-D3-BisHeute"]) == t(0) and max(tage["Prüf-D3-BisMorgen"]) == t(1)
        assert not {t(0), t(1)} & tage["Prüf-D3-Ferienpause"]
        echte_ferien = con.execute("SELECT 1 FROM ferien WHERE land = ? AND art = 'ferien' AND start <= ? AND ende >= ? "
                                   "AND name != 'Prüf-D3-Ferien'", (land, t(2), t(2))).fetchone()
        assert echte_ferien or t(2) in tage["Prüf-D3-Ferienpause"]
        assert t(0) not in tage["Prüf-D3-Ausnahme"] and t(1) in tage["Prüf-D3-Ausnahme"]
        lt = {f["titel"] for f in bereich_losfahren.heutige_fahrten(heute)}
        assert {"Prüf-D3-BisHeute", "Prüf-D3-BisMorgen"} <= lt and not {"Prüf-D3-Ferienpause", "Prüf-D3-Ausnahme"} & lt
        # 4. Sprache: „nur eigene“ (Kinder-Regel, 29.11. Papa) wie vorher; Eltern-Regel: test_briefing_eltern_alle_kinder_eigene
        monkeypatch.setattr(bereich_sprache, "_datetime", _d3_fest_klasse())
        for x in leute["eltern"] + leute["kind"]:
            assert bereich_sprache.daten_heute(x["id"], nur_eigene=True) == _alt_daten_heute(x["id"], fest), x["name"]
        # 30.11.2026: die Sprache nennt nur die ersten 3 Termine – echte Termine vor 09:00 dürfen den Prüf-Termin verdrängen
        st = bereich_sprache.daten_heute(p1, nur_eigene=True)["termine"]
        assert ("09:00", "Prüf-D3-Frueh") in st or (len(st) == 3 and max(st) <= ("09:00", "Prüf-D3-Frueh")), st
        # 5. Erinnerungen und Nachtuhr (app) – zu mehreren Uhrzeiten
        monkeypatch.setattr(A, "datetime", _d3_fest_klasse())
        for minuten in (1, 8 * 60 + 59, 9 * 60, 15 * 60 + 5, 18 * 60 + 30, 23 * 60 + 58):
            fest = uhr(minuten)
            with A.app.test_request_context("/erinnerungen.json"):
                er = A.erinnerungen_json().get_json()["liste"]
            assert er == _alt_erinnerungen(fest), minuten
            assert A.naechster_termin() == _alt_naechster_termin(fest), minuten
            assert bereich_schoner_termin.naechste_termine(fest, 5) == _alt_naechste_termine(fest, 5), minuten
            for x in leute["eltern"] + leute["kind"]:
                assert bereich_sprache.daten_heute(x["id"], nur_eigene=True) == _alt_daten_heute(x["id"], fest), \
                    (minuten, x["name"])
            if minuten == 1:
                et = {e["titel"] for e in er}
                assert {"Prüf-D3-Frueh", "Prüf-D3-Erinnerung2", "Prüf-D3-BisHeute"} <= et
                assert not {"Prüf-D3-Ferienpause", "Prüf-D3-Ausnahme"} & {e["titel"] for e in er if e["tag"] == "Heute"}
    finally:
        for i in neu.values():
            con.execute("DELETE FROM termin_personen WHERE termin_id = ?", (i,))
            con.execute("DELETE FROM termin_ausnahmen WHERE termin_id = ?", (i,))
            con.execute("DELETE FROM termine WHERE id = ?", (i,))
        con.execute("DELETE FROM ferien WHERE name = 'Prüf-D3-Ferien'")
        for q in quellen:
            con.execute("DELETE FROM externe_termine WHERE quelle_id = ?", (q,))
            con.execute("DELETE FROM kalender_quellen WHERE id = ?", (q,))
        con.commit()
        con.close()


def test_kern_termine_kaputter_termin(capsys):
    """29.11. (D3): ein kaputter Serien-Termin (Wochentage nicht lesbar) wird übersprungen – die anderen kommen weiter."""
    import kern_termine as KT
    heute = date.today()
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db", timeout=20)
    ids = []
    try:
        for titel, wt in (("Prüf-D3-Kaputt", "x,y"), ("Prüf-D3-Heil", None)):
            ids.append(con.execute("INSERT INTO termine (titel, start, ende, wiederholung, wochentage) VALUES (?, ?, ?, 'woechentlich', ?)",
                                   (titel, heute.isoformat() + "T10:00", heute.isoformat() + "T11:00", wt)).lastrowid)
        con.commit()
        liste = KT.termine_zeitraum(heute, heute + timedelta(days=14))
        titel = [z["titel"] for z in liste]
        assert "Prüf-D3-Kaputt" not in titel and titel.count("Prüf-D3-Heil") == 3
        assert "kern_termine: Termin übersprungen: " + str(ids[0]) in capsys.readouterr().out
    finally:
        for i in ids:
            con.execute("DELETE FROM termine WHERE id = ?", (i,))
        con.commit()
        con.close()


def test_e5_flug_zugang_in_geheimnis_datei(leute):
    """Phase E5 (29.11.2026): Flug-Zugangsschlüssel nur in daten/flug_zugang.json (Rechte 600), nie in der Datenbank."""
    import stat
    import neu_funktionen as N
    import kern_geheimnisse as G
    import bereich_flug as BF
    datei = G.pfad()
    assert datei == KOPIE / "familie/daten/flug_zugang.json"          # Prüfkopie, nie die echte Datei
    e = _pin(anmelden(leute["eltern"][0]))
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    con.execute("DELETE FROM einstellungen WHERE schluessel LIKE 'flug_%'"); con.commit(); _flug_zugang_leeren()
    # speichern -> Datei mit Rechten 600, keine Geheimnis-Zeile in der Datenbank
    e.post("/flugdaten", data={"aktion": "airlabs", "flug_al_key": "pruef-al-e5", "flug_al_grenze": "7"})
    assert datei.exists() and stat.S_IMODE(datei.stat().st_mode) == 0o600
    assert G.lesen("flug_al_key") == "pruef-al-e5" and N.flug_eingerichtet()["airlabs"]
    geheim_db = con.execute("SELECT schluessel FROM einstellungen WHERE schluessel IN ('flug_avs_key', 'flug_fa_key', "
                            "'flug_al_key', 'flug_lh_id', 'flug_lh_geheim')").fetchall()
    assert geheim_db == []
    assert con.execute("SELECT wert FROM einstellungen WHERE schluessel = 'flug_al_grenze'").fetchone()[0] == "7"   # Grenze bleibt in der DB
    assert "pruef-al-e5" not in e.get("/flugdaten").data.decode()
    # leeres Feld ändert nichts
    e.post("/flugdaten", data={"aktion": "airlabs", "flug_al_key": "  "})
    assert G.lesen("flug_al_key") == "pruef-al-e5"
    # entfernen löscht aus der Datei
    e.post("/flugdaten", data={"aktion": "airlabs_weg"})
    assert G.lesen("flug_al_key") is None and not N.flug_eingerichtet()["airlabs"]
    # Übernahme aus der Datenbank (Zustand vor E5): erst Datei, dann DB-Zeile weg; Zähler bleiben
    monat = f"flug_avs_{date.today():%Y_%m}"
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('flug_avs_key', 'pruef-123')")
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('flug_lh_id', '')")
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, '4')", (monat,)); con.commit()
    assert N.flug_eingerichtet()["aviationstack"]                       # Übergang: DB wird noch gelesen
    assert sorted(N.flug_zugang_uebernehmen()) == ["flug_avs_key", "flug_lh_id"]
    assert G.lesen("flug_avs_key") == "pruef-123" and "flug_lh_id" not in G.alle()
    assert con.execute("SELECT count(*) FROM einstellungen WHERE schluessel IN ('flug_avs_key', 'flug_lh_id')").fetchone()[0] == 0
    assert con.execute("SELECT wert FROM einstellungen WHERE schluessel = ?", (monat,)).fetchone()[0] == "4"
    assert N.flug_eingerichtet()["aviationstack"] and BF._flug_einst("flug_avs_key") == "pruef-123"
    assert N.flug_zugang_uebernehmen() == []                            # zweiter Lauf: nichts mehr zu tun
    # Datei hat schon einen (neueren) Wert: der gilt, alte DB-Zeile wird nur entfernt
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('flug_avs_key', 'pruef-alt')"); con.commit()
    assert N.flug_zugang_uebernehmen() == ["flug_avs_key"] and G.lesen("flug_avs_key") == "pruef-123"
    # Datei nicht schreibbar -> nichts aus der DB löschen
    mp = pytest.MonkeyPatch()
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('flug_fa_key', 'pruef-fa-e5')"); con.commit()
    def kaputt(*a, **k):
        raise OSError("schreibgeschützt")
    mp.setattr(G, "_speichern", kaputt)
    try:
        with pytest.raises(OSError):
            N.flug_zugang_uebernehmen()
    finally:
        mp.undo()
    assert con.execute("SELECT wert FROM einstellungen WHERE schluessel = 'flug_fa_key'").fetchone()[0] == "pruef-fa-e5"
    assert BF._flug_einst("flug_fa_key") == "pruef-fa-e5"                # Übergang: weiter aus der DB, kein Ausfall
    # kaputte Datei -> leer, kein Absturz
    datei.write_text("{kaputt", encoding="utf-8")
    assert G.alle() == {} and G.lesen("flug_avs_key", "x") == "x"
    con.execute("DELETE FROM einstellungen WHERE schluessel LIKE 'flug_%'"); con.commit(); con.close()
    datei.unlink()
    assert G.alle() == {}
    N._FLUG_CACHE.clear()


# ---------------------------------------------------------------------------
# Phase E2 (29.11.2026): Aufräumen alter Merker, genaue LIKE-Muster (anm_ok-Merker seit 29.11. entfernt)
# ---------------------------------------------------------------------------
def _e2_monat(heute, zurueck):
    n = heute.year * 12 + heute.month - 1 - zurueck
    return f"{n // 12}_{n % 12 + 1:02d}"


def test_e2_aufraeumen_zaehlen_dann_loeschen():
    """Erst nur zählen (nichts weg), 14 Tage nach dem ersten Lauf: nur Regel-Treffer weg, Neues und Fremdes bleibt."""
    import kern_aufraeumen as KA
    assert str(KA.log_pfad()).startswith(str(KOPIE)), "Log muss in der Prüfkopie liegen"
    heute = date.today()
    alt = {f"muell_aufgabe_{heute - timedelta(days=40)}_PruefTonne": "muell_merker",
           f"muell_plan_{heute - timedelta(days=31)}_99999": "muell_merker",
           f"flug_al_{_e2_monat(heute, 6)}": "flug_zaehler",
           f"flug_avs_{_e2_monat(heute, 4)}": "flug_zaehler",
           "bereich_aus_heizung": "heizung_schalter"}
    bleibt = [f"muell_aufgabe_{heute - timedelta(days=5)}_PruefTonne", f"muell_plan_{heute - timedelta(days=30)}_99998",
              f"flug_fa_{_e2_monat(heute, 0)}", f"flug_al_{_e2_monat(heute, 3)}", "flug_al_grenze_pruef_e2",
              "pruef_fremd_muell_aufgabe_2000-01-01_x", "muell_aufgabe_kaputt_x", "bereich_aus_essen_pruef"]
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db", timeout=20)
    try:
        con.execute("DELETE FROM einstellungen WHERE schluessel = 'aufraeumen_seit'")
        vorher = {k: len(v) for k, v in KA.treffer(con, heute).items()}
        for s in list(alt) + bleibt:
            con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, '1')", (s,))
        con.commit()

        def da():
            return {z[0] for z in con.execute("SELECT schluessel FROM einstellungen")}
        erwartet = {k: n + sum(1 for r in alt.values() if r == k) for k, n in vorher.items()}
        # 1) erster Lauf: nur zählen, Startdatum gemerkt, nichts gelöscht – auch wenn Löschen erlaubt wäre
        erg = KA.aufraeumen(con, nur_zaehlen=False, heute=heute)
        assert erg["modus"] == "zählen" and erg["geloescht"] == 0 and erg["zahlen"] == erwartet, erg
        assert erg["seit"] == heute.isoformat() and erg["loeschen_ab"] == (heute + timedelta(days=14)).isoformat()
        assert set(alt) | set(bleibt) <= da()
        assert "zählen" in KA.log_pfad().read_text(encoding="utf-8").splitlines()[-1]
        # 2) zweiter Lauf am selben Tag: Startdatum bleibt
        assert KA.aufraeumen(con, nur_zaehlen=False, heute=heute)["seit"] == heute.isoformat()
        # 3) Startdatum vor 15 Tagen, aber nur_zaehlen=True: trotzdem nichts gelöscht
        con.execute("UPDATE einstellungen SET wert = ? WHERE schluessel = 'aufraeumen_seit'",
                    ((heute - timedelta(days=15)).isoformat(),)); con.commit()
        erg = KA.aufraeumen(con, nur_zaehlen=True, heute=heute)
        assert erg["modus"] == "zählen" and erg["geloescht"] == 0 and set(alt) <= da()
        # 4) nach der Zählzeit: nur die Regel-Treffer weg
        erg = KA.aufraeumen(con, nur_zaehlen=False, heute=heute)
        assert erg["modus"] == "löschen" and erg["geloescht"] == sum(erwartet.values()), erg
        rest = da()
        assert not set(alt) & rest, set(alt) & rest
        assert set(bleibt) <= rest
        assert all(v == [] for v in KA.treffer(con, heute).values())
        assert "löschen" in KA.log_pfad().read_text(encoding="utf-8").splitlines()[-1]
        # kaputtes Startdatum zählt als erster Lauf (kein Löschen)
        con.execute("UPDATE einstellungen SET wert = 'quatsch' WHERE schluessel = 'aufraeumen_seit'"); con.commit()
        assert KA.aufraeumen(con, nur_zaehlen=False, heute=heute)["modus"] == "zählen"
    finally:
        con.rollback()
        for s in list(alt) + bleibt + ["aufraeumen_seit"]:
            con.execute("DELETE FROM einstellungen WHERE schluessel = ?", (s,))
        con.commit(); con.close()


def test_e2_aufraeumen_skript_laeuft_ohne_bereiche():
    """aufraeumen.py lädt nur db + kern_aufraeumen und zählt im Zähl-Modus (--zaehlen) nur."""
    import subprocess
    r = subprocess.run([sys.executable, "aufraeumen.py", "--zaehlen"], cwd=KOPIE / "familie/app", capture_output=True,
                       text=True, timeout=60, env={**os.environ, "HOME": str(KOPIE)})
    assert r.returncode == 0, r.stderr
    assert "'modus': 'zählen'" in r.stdout and "'geloescht': 0" in r.stdout
    quelle = (KOPIE / "familie/app/aufraeumen.py").read_text(encoding="utf-8")
    assert "neu_funktionen" not in quelle.split('"""')[-1] and "import app" not in quelle
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db", timeout=20)
    con.execute("DELETE FROM einstellungen WHERE schluessel = 'aufraeumen_seit'"); con.commit(); con.close()


# ---------------------------------------------------------------------------
# 29.11.2026 (Papa): Anmeldesperre „5 Fehlversuche in 5 Minuten → höchstens 5 Minuten, danach wieder 5 Versuche“,
# keine 24-h-Sperre mehr; gleiche Regel für die Eltern-PIN vor /system.
# ---------------------------------------------------------------------------
def _sperre_person(benutzer, name, rolle="kind"):
    import time
    benutzer, name = f"{benutzer}{int(time.time())}", f"{name} {int(time.time())}"   # je Lauf neu (Historie bleibt)
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db", timeout=20)
    con.row_factory = sqlite3.Row
    con.execute("INSERT INTO personen (name, benutzername, passwort_hash, pin_hash, rolle, emoji, farbe) "
                "VALUES (?, ?, ?, ?, ?, '🙂', '#888888')",
                (name, benutzer, generate_password_hash(PW), generate_password_hash(PIN), rolle))
    con.commit()
    zeile = dict(con.execute("SELECT * FROM personen WHERE benutzername = ?", (benutzer,)).fetchone())
    return con, zeile, benutzer, name


def _sperre_aufraeumen(con, benutzer):
    con.rollback()
    # die Historie ist schreibgeschützt – sie bleibt; der Name ist je Lauf neu, darum wirkt nichts nach
    con.execute("UPDATE personen SET archiviert = 1 WHERE benutzername = ?", (benutzer,))
    con.commit(); con.close()


class _SperrUhr:
    """Stellt die Uhr der Sperre (A._sperre_jetzt – liest UND schreibt die Fehlversuche) um `vor` Sekunden vor."""
    def __init__(self, monkeypatch):
        self.vor = 0
        echt = A._sperre_jetzt
        monkeypatch.setattr(A, "_sperre_jetzt", lambda con: echt(con) + timedelta(seconds=self.vor))


FALSCH = "1357" if PIN != "1357" else "9753"


def test_sperre_fuenf_in_fuenf_minuten(monkeypatch):
    """5× falsch → gesperrt mit Restzeit (auch die richtige PIN), Zähler 4/5 … 1/5, nach 5 Minuten wieder volle 5 Versuche."""
    name, benutzer = "Pruef Sperre Kind", "pruefsperre1"
    # G2c (29.11.2026): Kinder bekommen eigene Texte (tests/test_anmeldung_g2.py) – hier die Regel mit den sachlichen Eltern-Texten
    con, zeile, benutzer, name = _sperre_person(benutzer, name, rolle="eltern")
    uhr = _SperrUhr(monkeypatch)
    try:
        c = A.app.test_client()

        def versuch(pin):
            return c.post("/login", data={"person_id": str(zeile["id"]), "pin": pin}, follow_redirects=True)
        assert A.anmelde_stand(name) == {"gesperrt": False, "rest_versuche": 5, "rest_minuten": 0}
        for rest in (4, 3, 2, 1):
            t = versuch(FALSCH).get_data(as_text=True)
            assert f"Falsche PIN – noch {rest} von 5 Versuchen." in t, rest
        t = versuch(FALSCH).get_data(as_text=True)                       # 5. Fehlversuch → gesperrt
        assert "Zu viele Versuche – bitte 5 Minuten warten." in t
        assert A.zu_viele_versuche(name)
        # 6. Versuch – sogar mit der RICHTIGEN PIN – ist gesperrt, mit Restzeit; er zählt nicht mit
        n_vorher = con.execute("SELECT COUNT(*) FROM historie WHERE benutzer = ?", (name,)).fetchone()[0]
        r = c.post("/login", data={"person_id": str(zeile["id"]), "pin": PIN})
        assert r.status_code == 302 and "/login" in r.headers["Location"]
        assert "Zu viele Versuche – bitte 5 Minuten warten." in c.get(r.headers["Location"]).get_data(as_text=True)
        uhr.vor = 150                                      # 2,5 Minuten später: noch 3 (aufgerundet)
        assert A.anmelde_stand(name) == {"gesperrt": True, "rest_versuche": 0, "rest_minuten": 3}
        assert "bitte 3 Minuten warten" in versuch(PIN).get_data(as_text=True)
        uhr.vor += 120                                         # 4,5 Minuten: „1 Minute“
        assert "bitte 1 Minute warten" in versuch(FALSCH).get_data(as_text=True)
        assert con.execute("SELECT COUNT(*) FROM historie WHERE benutzer = ?", (name,)).fetchone()[0] == n_vorher
        uhr.vor += 31                                          # > 5 Minuten nach dem 5. Fehlversuch: frei
        assert A.anmelde_stand(name) == {"gesperrt": False, "rest_versuche": 5, "rest_minuten": 0}
        assert "noch 4 von 5 Versuchen" in versuch(FALSCH).get_data(as_text=True)   # wieder volle 5 Versuche
        r = c.post("/login", data={"person_id": str(zeile["id"]), "pin": PIN})
        assert r.status_code == 302 and "/login" not in r.headers["Location"]
    finally:
        _sperre_aufraeumen(con, benutzer)


def test_sperre_dauert_ab_dem_fuenften_versuch(monkeypatch):
    """Verteilt über 4 Minuten: Sperre gilt trotzdem volle 5 Minuten ab dem 5. Fehlversuch, danach wieder 5 Versuche."""
    name, benutzer = "Pruef Sperre Lang", "pruefsperre2"
    con, zeile, benutzer, name = _sperre_person(benutzer, name, rolle="eltern")   # G2c: sachlicher Eltern-Text
    uhr = _SperrUhr(monkeypatch)
    try:
        for sek in (240, 180, 120, 60):
            con.execute("INSERT INTO historie (zeit, benutzer, aktion, objekt) VALUES "
                        "(datetime('now','localtime', ?), ?, 'Anmeldung fehlgeschlagen', 'Sperre-Test')", (f"-{sek} seconds", name))
        con.commit()
        assert A.anmelde_stand(name)["rest_versuche"] == 1
        c = A.app.test_client()
        t = c.post("/login", data={"person_id": str(zeile["id"]), "pin": FALSCH}).get_data(as_text=True)
        assert "bitte 5 Minuten warten" in t
        uhr.vor += 60    # die ersten Fehlversuche sind jetzt > 5 Minuten alt – gesperrt bleibt es trotzdem
        assert A.anmelde_stand(name) == {"gesperrt": True, "rest_versuche": 0, "rest_minuten": 4}
        uhr.vor += 241
        assert A.anmelde_stand(name) == {"gesperrt": False, "rest_versuche": 5, "rest_minuten": 0}
    finally:
        _sperre_aufraeumen(con, benutzer)


def test_sperre_keine_24h_sperre():
    """30 Fehlversuche über den Tag verteilt (nie 5 in 5 Minuten) sperren nicht mehr; anm_ok-Merker gibt es nicht mehr."""
    name, benutzer = "Pruef Sperre Tag", "pruefsperre3"
    con, zeile, benutzer, name = _sperre_person(benutzer, name)
    try:
        for i in range(30):
            con.execute("INSERT INTO historie (zeit, benutzer, aktion, objekt) VALUES "
                        "(datetime('now','localtime', ?), ?, 'Anmeldung fehlgeschlagen', 'Sperre-Test')", (f"-{6 + 20 * i} minutes", name))
        con.commit()
        assert A.anmelde_stand(name) == {"gesperrt": False, "rest_versuche": 5, "rest_minuten": 0}
        assert not A.zu_viele_versuche(name)
        assert not hasattr(A, "anm_ok_schluessel") and not hasattr(A, "_anmeldung_gemerkt")
        c = anmelden(zeile)
        assert not con.execute("SELECT 1 FROM einstellungen WHERE schluessel = ?", (f"anm_ok_p{zeile['id']}",)).fetchone()
        c.get("/logout")
    finally:
        _sperre_aufraeumen(con, benutzer)


def test_sperre_eltern_pin_gleiche_regel(monkeypatch):
    """Die PIN vor /system zählt mit derselben Regel (gleiche PIN): 4/5 … dann Sperre mit Restzeit, nach 5 Minuten frei."""
    name, benutzer = "Pruef Sperre Eltern", "pruefsperre4"
    con, zeile, benutzer, name = _sperre_person(benutzer, name, rolle="eltern")
    uhr = _SperrUhr(monkeypatch)
    try:
        c = anmelden(zeile)
        for rest in (4, 3, 2, 1):
            t = c.post("/pin", data={"pin": FALSCH, "weiter": "/system"}, follow_redirects=True).get_data(as_text=True)
            assert f"Falsche PIN – noch {rest} von 5 Versuchen." in t, rest
        t = c.post("/pin", data={"pin": FALSCH, "weiter": "/system"}, follow_redirects=True).get_data(as_text=True)
        assert "Zu viele Versuche – bitte 5 Minuten warten." in t and "Gesperrt" in t
        assert A.zu_viele_versuche(name)                                 # zählt auch für die Anmeldung
        r = c.post("/pin", data={"pin": PIN, "weiter": "/system"})       # richtige PIN während der Sperre: gesperrt
        assert r.status_code == 200 and "Gesperrt" in r.get_data(as_text=True)
        assert not con.execute("SELECT pin_gesperrt_bis FROM personen WHERE id = ?", (zeile["id"],)).fetchone()[0]
        uhr.vor += 301
        r = c.post("/pin", data={"pin": PIN, "weiter": "/system"})
        assert r.status_code == 302 and r.headers["Location"].endswith("/system")
    finally:
        _sperre_aufraeumen(con, benutzer)


# ---------------------------------------------------------------------------
# 29.11.2026 (Papa): Briefing beim Anmelden – „Eltern alle, Kinder nur die eigenen“
# ---------------------------------------------------------------------------
def test_briefing_eltern_alle_kinder_eigene(leute, monkeypatch):
    """Eltern: Kind-Termin (mit Namen), Familien- und eigener Termin; Kind: nur der eigene."""
    import bereich_sprache as sp
    from datetime import datetime as _dtm
    eltern, kind = leute["eltern"][0], leute["kind"][0]
    anderes = (leute["kind"][1:] or leute["eltern"][1:] or [None])[0]
    heute = date.today().isoformat()
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db", timeout=20)
    neu = []

    def termin(titel, zeit, person):
        neu.append(con.execute("INSERT INTO termine (titel, person_id, start, ende, ganztaegig, erstellt_von) "
                               "VALUES (?, ?, ?, ?, 0, ?)",
                               (titel, person, f"{heute}T{zeit}", f"{heute}T23:59", eltern["id"])).lastrowid)

    class _Fest(_dtm):
        @classmethod
        def now(cls, tz=None):
            return _dtm.combine(date.today(), _dtm.min.time())   # 00:00 – alles von heute liegt noch vorn
    try:
        termin("Prüf-Br-Kind", "00:10", kind["id"])
        termin("Prüf-Br-Familie", "00:11", None)
        termin("Prüf-Br-Eltern", "00:12", eltern["id"])
        if anderes:
            termin("Prüf-Br-Anderes", "00:13", anderes["id"])
        con.commit()
        monkeypatch.setattr(sp, "_datetime", _Fest)
        vor = kind["name"].split(" ")[0]
        e = [t for _, t in sp.daten_heute(eltern["id"])["termine"]]
        assert f"{vor}: Prüf-Br-Kind" in e and "Prüf-Br-Familie" in e and "Prüf-Br-Eltern" in e, e   # eigene ohne Namen
        k = [t for _, t in sp.daten_heute(kind["id"])["termine"]]
        assert "Prüf-Br-Kind" in k and not {"Prüf-Br-Familie", "Prüf-Br-Eltern", "Prüf-Br-Anderes"} & set(k), k
        # Morgen-Briefing am Wandbildschirm geht Person für Person – dort nur die eigenen (sonst käme alles doppelt)
        assert not any(t.endswith("Prüf-Br-Kind") for _, t in sp.daten_heute(eltern["id"], nur_eigene=True)["termine"])
        assert f"Heute noch: 00:10 {vor}: Prüf-Br-Kind" in sp.text_erinnerungen("", "X", sp.daten_heute(eltern["id"]))
    finally:
        for i in neu:
            con.execute("DELETE FROM termine WHERE id = ?", (i,))
        con.commit(); con.close()


def test_e2_like_genau(monkeypatch):
    """LIKE-Muster: „_“ ist kein Platzhalter mehr – „ntfyX…“ und „schonerX…“ werden nicht mehr mitgelesen."""
    import db as D
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db", timeout=20)
    fremd = ["ntfyXpruef_e2", "schonerXpruef_e2"]
    try:
        for s in fremd + ["schoner_pruef_e2"]:
            con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, 'x')", (s,))
        con.commit()
        w = A.schoner_einstellungen()
        assert "schoner_pruef_e2" in w and "schonerXpruef_e2" not in w
        # ntfy_einstellungen gibt nur zwei Werte zurück – darum die gelesene SQL mitschneiden und selbst ausführen
        gesehen, echt = [], D.verbindung

        def mit_spur():
            c = echt()
            c.set_trace_callback(gesehen.append)
            return c
        monkeypatch.setattr(D, "verbindung", mit_spur)
        A.ntfy_einstellungen()
        A.ntfy_kanaele()
        monkeypatch.undo()
        abfragen = [s for s in gesehen if "LIKE 'ntfy" in s]
        assert len(abfragen) == 2, gesehen
        for sql in abfragen:
            schl = {z[0] for z in con.execute(sql)}
            assert "ntfyXpruef_e2" not in schl
        assert "ntfy_kanal" in {z[0] for z in con.execute(abfragen[0])}
    finally:
        for s in fremd + ["schoner_pruef_e2"]:
            con.execute("DELETE FROM einstellungen WHERE schluessel = ?", (s,))
        con.commit(); con.close()

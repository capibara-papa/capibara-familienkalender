"""29.11.2026: Modul „⭐ Punkte komplett aus“ und „🔄 Punkte zurücksetzen“ mit Rückgängig (bereich_punkte.py).

a) Punkte AUS: kein Vergabe-Weg bucht (Aufgabe abhaken – Wand und Handy-App –, Lernplan, Routine); AN: wie immer.
   AUS abhaken → AN zurücknehmen zieht nichts ab (Aufgabe und Lernplan). Formulare behalten bei AUS den Punkte-Wert.
b) Anzeige AUS: kein ⭐/Punkte-Text in /aufgaben, /handy, /woche (Erledigt, Team-Ziel-Ring, Eintragen-Fenster),
   /routinen, /lernplan; window.PUNKTE_AN = false.
c) Papa-Entscheidungen A/B: Punkte AUS ⇒ Beloni, Podest, /punkte, Team-Ziel und Erfolge gesperrt; der eigene
   Beloni-Schalter bleibt in der Datenbank unverändert, die Karte sagt „(aus, weil Punkte aus)“.
d) Zurücksetzen (C/D/E): alle/eine Person, Wächter-Gleichheit, Podest/Erfolge/Team-Ziel unverändert, Rückgängig ohne
   und mit neu verdienten Punkten, nur einmal, Stand 0 → keine Buchung, offene Beloni-Wünsche → gesperrt, Kind 403,
   Doppel-POST, geht auch bei Punkte AUS + Belohnungen AUS.
Alles läuft in der Prüfkopie; Buchungen, Schnappschüsse und Test-Zeilen werden danach entfernt, Stände nachgerechnet.
"""
import re
import sqlite3
import sys
import time
from datetime import date

import pytest

from conftest import KOPIE, A, anmelden, api

DB = KOPIE / "familie/daten/familie.db"
EINST = ("bereich_aus_punkte", "bereich_aus_beloni", "teamziel_punkte", "teamziel_start", "teamziel_belohnung")


def _con():
    con = sqlite3.connect(DB, timeout=20)
    con.row_factory = sqlite3.Row
    return con


def _einst(schluessel, wert):
    con = _con()
    try:
        if wert is None:
            con.execute("DELETE FROM einstellungen WHERE schluessel = ?", (schluessel,))
        else:
            con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", (schluessel, wert))
        con.commit()
    finally:
        con.close()


def _punkte(an):
    _einst("bereich_aus_punkte", "0" if an else "1")


def _stand(pid):
    con = _con()
    try:
        return con.execute("SELECT COALESCE(SUM(punkte), 0) FROM punkte_buchungen WHERE person_id = ?", (pid,)).fetchone()[0]
    finally:
        con.close()


def _anzahl(pid):
    con = _con()
    try:
        return con.execute("SELECT count(*) FROM punkte_buchungen WHERE person_id = ?", (pid,)).fetchone()[0]
    finally:
        con.close()


def _gutschrift(pid, menge, grund="PA-Prüf Bonus"):
    con = _con()
    try:
        A.punkte_bewegen(con, pid, menge, grund, "bonus", "Prüfung")
        con.commit()
    finally:
        con.close()


def _schief():
    """Wächter-Rechnung (waechter.py): Personen, deren Kopie personen.punkte nicht zur Summe passt."""
    con = _con()
    try:
        return con.execute("SELECT COUNT(*) FROM personen p WHERE p.punkte != (SELECT COALESCE(SUM(b.punkte), 0) "
                           "FROM punkte_buchungen b WHERE b.person_id = p.id)").fetchone()[0]
    finally:
        con.close()


def _aufgabe(pid, punkte=3, erledigt=0):
    con = _con()
    try:
        aid = con.execute("INSERT INTO aufgaben (titel, person_id, faellig, punkte, erstellt_am, erledigt, erledigt_am) VALUES "
                          "('PA-Prüf Aufgabe', ?, ?, ?, datetime('now','localtime'), ?, CASE WHEN ? THEN datetime('now','localtime') END)",
                          (pid, date.today().isoformat(), punkte, erledigt, erledigt)).lastrowid
        con.commit()
        return aid
    finally:
        con.close()


def _eltern(leute):
    c = anmelden(leute["eltern"][0])
    with c.session_transaction() as s:
        s["pin_bis"] = time.time() + 600
    return c


@pytest.fixture
def sauber():
    """Vorher: Punkte an, wartende Beloni-Wünsche der Kopie kurz „geparkt“. Nachher: alles wie vorher."""
    con = _con()
    try:
        alt = {k: (con.execute("SELECT wert FROM einstellungen WHERE schluessel = ?", (k,)).fetchone() or [None])[0] for k in EINST}
        max_b = con.execute("SELECT COALESCE(MAX(id), 0) FROM punkte_buchungen").fetchone()[0]
        max_r = con.execute("SELECT COALESCE(MAX(id), 0) FROM punkte_reset").fetchone()[0]
        geparkt = [z[0] for z in con.execute("SELECT id FROM einloesungen WHERE status = 'angefragt'")]
        con.executemany("UPDATE einloesungen SET status = 'pa_geparkt' WHERE id = ?", [(i,) for i in geparkt])
        con.execute("DELETE FROM einstellungen WHERE schluessel IN ('bereich_aus_punkte', 'bereich_aus_beloni')")
        con.commit()
    finally:
        con.close()
    yield
    con = _con()
    try:
        con.execute("DELETE FROM punkte_buchungen WHERE id > ?", (max_b,))
        con.execute("DELETE FROM punkte_reset WHERE id > ?", (max_r,))
        con.execute("UPDATE personen SET punkte = (SELECT COALESCE(SUM(b.punkte), 0) FROM punkte_buchungen b WHERE b.person_id = personen.id)")
        con.execute("DELETE FROM aufgaben WHERE titel LIKE 'PA-Prüf%'")
        con.execute("DELETE FROM einloesungen WHERE titel LIKE 'PA-Prüf%'")
        if con.execute("SELECT 1 FROM sqlite_master WHERE name = 'lernplan'").fetchone():
            con.execute("DELETE FROM lernplan WHERE fach = 'PA-Fach'")
        if con.execute("SELECT 1 FROM sqlite_master WHERE name = 'routinen'").fetchone():
            ids = [z[0] for z in con.execute("SELECT id FROM routinen WHERE name = 'PA-Routine'")]
            for t in ("routine_haken", "routine_belohnt"):
                con.executemany(f"DELETE FROM {t} WHERE routine_id = ?", [(i,) for i in ids])
            con.execute("DELETE FROM routinen WHERE name = 'PA-Routine'")
        con.executemany("UPDATE einloesungen SET status = 'angefragt' WHERE id = ?", [(i,) for i in geparkt])
        for k, v in alt.items():
            if v is None:
                con.execute("DELETE FROM einstellungen WHERE schluessel = ?", (k,))
            else:
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", (k, v))
        con.commit()
    finally:
        con.close()


def _lernplan_zeile(pid):
    lp = sys.modules["bereich_lernplan"]
    con = _con()
    try:
        lp._tabelle(con)
        hid = con.execute("INSERT INTO lernplan (person_id, test_key, fach, art, test_datum, tag, nr, anzahl) "
                          "VALUES (?, 'pa-test', 'PA-Fach', 'Test', ?, ?, 1, 3)",
                          (pid, date.today().isoformat(), date.today().isoformat())).lastrowid
        con.commit()
        return hid
    finally:
        con.close()


def _routine(pid, punkte=2):
    ro = sys.modules["bereich_routinen"]
    con = _con()
    try:
        ro._tabellen(con)
        rid = con.execute("INSERT INTO routinen (person_id, name, emoji, von, bis, punkte, schritte) "
                          "VALUES (?, 'PA-Routine', '🌅', '00:00', '23:59', ?, ?)", (pid, punkte, "🪥 Zähne" + chr(10) + "👕 Anziehen")).lastrowid
        con.commit()
        return rid
    finally:
        con.close()


# --- a) Vergabe-Wege ---------------------------------------------------------------------------------------------
def test_aus_kein_vergabe_weg_bucht(leute, sauber):
    kind = leute["kind"][0]
    k, e = anmelden(kind), _eltern(leute)
    _punkte(False)
    assert A.punkte_an() is False
    s0, n0 = _stand(kind["id"]), _anzahl(kind["id"])
    a1 = _aufgabe(kind["id"])
    k.post(f"/aufgaben/{a1}/erledigt")                                           # Wand/Browser
    a2 = _aufgabe(kind["id"])
    r = api(e, "POST", f"/aufgaben/{a2}/erledigt")                               # Handy-App
    assert r.status_code == 200 and r.get_json()["punkte"] == 0 and r.get_json()["punkte_an"] is False, r.data[:200]
    hid = _lernplan_zeile(kind["id"])
    assert k.post("/lernplan/haken", json={"id": hid}).get_json()["erledigt"] is True
    rid = _routine(kind["id"])
    k.post("/routinen/haken", json={"id": rid, "schritt": 0})
    d = k.post("/routinen/haken", json={"id": rid, "schritt": 1}).get_json()
    assert d["geschafft"] and d["punkte"] == 0
    con = _con()
    try:
        assert con.execute("SELECT erledigt FROM aufgaben WHERE id = ?", (a1,)).fetchone()[0] == 1
        assert not con.execute("SELECT 1 FROM routine_belohnt WHERE routine_id = ?", (rid,)).fetchone()   # nicht angefasst
    finally:
        con.close()
    assert e.post("/punkte/buchen", data={"person_id": str(kind["id"]), "punkte": "4"}).status_code == 404   # /punkte gesperrt
    assert (_stand(kind["id"]), _anzahl(kind["id"])) == (s0, n0)
    assert _schief() == 0
    # AN: alle Wege buchen wieder normal
    _punkte(True)
    a3 = _aufgabe(kind["id"])
    k.post(f"/aufgaben/{a3}/erledigt")
    assert _stand(kind["id"]) == s0 + 3
    a4 = _aufgabe(kind["id"])
    assert api(e, "POST", f"/aufgaben/{a4}/erledigt").get_json()["punkte"] == 3
    hid2 = _lernplan_zeile(kind["id"])
    k.post("/lernplan/haken", json={"id": hid2})
    rid2 = _routine(kind["id"])
    k.post("/routinen/haken", json={"id": rid2, "schritt": 0})
    assert k.post("/routinen/haken", json={"id": rid2, "schritt": 1}).get_json()["punkte"] == 2
    e.post("/punkte/buchen", data={"person_id": str(kind["id"]), "punkte": "4"})
    assert _stand(kind["id"]) == s0 + 3 + 3 + 5 + 2 + 4
    assert _schief() == 0


def test_aus_abhaken_an_zuruecknehmen_zieht_nichts_ab(leute, sauber):
    kind = leute["kind"][0]
    k = anmelden(kind)
    s0 = _stand(kind["id"])
    _punkte(False)
    a = _aufgabe(kind["id"])
    k.post(f"/aufgaben/{a}/erledigt")
    hid = _lernplan_zeile(kind["id"])
    k.post("/lernplan/haken", json={"id": hid})
    _punkte(True)
    k.post(f"/aufgaben/{a}/rueckgaengig")
    assert k.post("/lernplan/haken", json={"id": hid}).get_json()["erledigt"] is False
    assert _stand(kind["id"]) == s0
    # AN abhaken, AN zurück: wie immer
    k.post(f"/aufgaben/{a}/erledigt")
    k.post("/lernplan/haken", json={"id": hid})
    assert _stand(kind["id"]) == s0 + 3 + 5
    k.post(f"/aufgaben/{a}/rueckgaengig")
    k.post("/lernplan/haken", json={"id": hid})
    assert _stand(kind["id"]) == s0
    # Prüfer Runde 1: AN abhaken → AUS zurück (kein Abzug, Punkte bleiben) → AN abhaken (nichts doppelt) → AN zurück
    for schritt in range(2):                                                     # zweimal: auch danach bleibt es richtig
        k.post(f"/aufgaben/{a}/erledigt")
        k.post("/lernplan/haken", json={"id": hid})
        assert _stand(kind["id"]) == s0 + 8
        _punkte(False)
        k.post(f"/aufgaben/{a}/rueckgaengig")
        assert k.post("/lernplan/haken", json={"id": hid}).get_json()["erledigt"] is False
        assert _stand(kind["id"]) == s0 + 8                                      # bei AUS nichts abgezogen
        _punkte(True)
        k.post(f"/aufgaben/{a}/erledigt")
        assert k.post("/lernplan/haken", json={"id": hid}).get_json()["erledigt"] is True
        assert _stand(kind["id"]) == s0 + 8, schritt                             # NICHT doppelt (+16)
        k.post(f"/aufgaben/{a}/rueckgaengig")
        k.post("/lernplan/haken", json={"id": hid})
        assert _stand(kind["id"]) == s0, schritt                                 # offen ⇒ Ausgangsstand
    # normaler AN-Betrieb wie vorher: abhaken / zurück / abhaken
    k.post(f"/aufgaben/{a}/erledigt")
    k.post(f"/aufgaben/{a}/rueckgaengig")
    k.post(f"/aufgaben/{a}/erledigt")
    assert _stand(kind["id"]) == s0 + 3
    assert _schief() == 0


def test_aus_formulare_behalten_punkte(leute, sauber):
    kind = leute["kind"][0]
    e = _eltern(leute)
    a = _aufgabe(kind["id"], punkte=7)
    _punkte(False)
    s = e.get(f"/aufgaben/{a}/bearbeiten").data.decode()
    assert '<input name="punkte" type="hidden" value="7">' in s and "Punkte / Sterne" not in s
    form = {"titel": "PA-Prüf Aufgabe", "person_id": str(kind["id"]), "faellig": date.today().isoformat(), "punkte": "7"}
    e.post(f"/aufgaben/{a}/bearbeiten", data=form)
    form.pop("punkte")                                                           # auch ohne Feld: alter Wert bleibt
    e.post(f"/aufgaben/{a}/bearbeiten", data=form)
    con = _con()
    try:
        assert con.execute("SELECT punkte FROM aufgaben WHERE id = ?", (a,)).fetchone()[0] == 7
    finally:
        con.close()
    regeln = e.get("/einstellungen/aufgaben").data.decode()
    assert 'name="punkte" type="hidden"' in regeln and "Punkte für eine neue Aufgabe" not in regeln


# --- b) Anzeige --------------------------------------------------------------------------------------------------
def test_aus_anzeige_ohne_sterne(leute, sauber):
    kind = leute["kind"][0]
    k, e = anmelden(kind), _eltern(leute)
    _aufgabe(kind["id"], punkte=3)
    _aufgabe(kind["id"], punkte=3, erledigt=1)
    _routine(kind["id"], punkte=2)
    _lernplan_zeile(kind["id"])
    _einst("teamziel_punkte", "100000")
    _einst("teamziel_start", date.today().isoformat())

    def seiten():
        return {"aufg_k": k.get("/aufgaben").data.decode(), "aufg_e": e.get("/aufgaben").data.decode(),
                "handy": k.get("/handy").data.decode(), "woche": e.get("/woche").data.decode(),
                "routinen": k.get(f"/routinen?p={kind['id']}").data.decode(), "routinen_e": e.get(f"/routinen?p={kind['id']}").data.decode(),
                "lernplan": k.get("/lernplan").data.decode()}
    an = seiten()
    assert "· ⭐ 3" in an["aufg_k"] and "Punkte / Sterne" in an["aufg_e"] and '<span class="sterne">⭐ 3' in an["handy"]
    assert 'class="erledigt-punkte"' in an["woche"] and "⭐ Punkte</label>" in an["woche"] and "window.PUNKTE_AN = true" in an["woche"]
    assert "· 2 Punkte" in an["routinen"] and 'name="punkte" min="0" max="50"' in an["routinen_e"]
    assert "das gibt +5 Punkte" in an["lernplan"]
    _punkte(False)
    aus = seiten()
    assert "⭐ 3" not in aus["aufg_k"] and "bekommt die Punkte" not in aus["aufg_k"]
    assert "Punkte / Sterne" not in aus["aufg_e"] and '<input name="punkte" type="hidden"' in aus["aufg_e"]
    assert '<span class="sterne">' not in aus["handy"] and "window.PUNKTE_AN = false" in aus["handy"]
    w = aus["woche"]
    assert 'class="erledigt-punkte"' not in w and 'class="sk-teamziel"' not in w and "⭐ Punkte</label>" not in w
    assert '<input type="hidden" name="punkte"' in w and "window.PUNKTE_AN = false" in w and 'id="podestKachel"' not in w
    assert " Punkte" not in aus["routinen"].split('id="h_routinen"')[1].split("</ul>")[0]          # Hilfe ohne Punkte
    assert "· 2 Punkte" not in aus["routinen"] and "+2 Punkte" not in aus["routinen"]
    assert 'name="punkte" min="0" max="50"' not in aus["routinen_e"] and '<input type="hidden" name="punkte" value="2">' in aus["routinen_e"]
    assert "Punkte" not in aus["lernplan"].split('id="h_lernplan"')[1].split("</ul>")[0]
    js = A.app.test_client().get("/static/aufgaben_fenster.js").data.decode()
    assert 'a.punkte && window.PUNKTE_AN !== false' in js


# --- c) Belohnungen, Podest, Team-Ziel, Erfolge ------------------------------------------------------------------
def test_aus_sperrt_belohnungen_und_erfolge(leute, sauber):
    import neu_funktionen as N
    k, e = anmelden(leute["kind"][0]), _eltern(leute)
    assert e.get("/punkte").status_code == 200 and k.get("/erfolge").status_code == 200
    _punkte(False)
    for p in ("/beloni", "/podest", "/punkte", "/teamziel", "/erfolge"):
        r = k.get(p)
        assert r.status_code == 302 and r.headers["Location"].endswith("/"), p
    assert e.get("/punkte").status_code == 302
    assert N.bereich_an("beloni") is False and N.bereich_an_roh("beloni") is True
    con = _con()
    try:
        assert con.execute("SELECT 1 FROM einstellungen WHERE schluessel = 'bereich_aus_beloni'").fetchone() is None   # unverändert
    finally:
        con.close()
    seite = e.get("/einstellungen/bereiche").data.decode()
    karte = seite[seite.index('id="bereich-beloni"'):seite.index('id="bereich-nachrichten"')]
    assert "(aus, weil Punkte aus)" in karte and ">AN<" in karte and "Einstellungen dazu" not in karte
    pk = seite[seite.index('id="bereich-punkte"'):seite.index('id="bereich-essen"')]
    assert ">AUS<" in pk and 'href="/punkte-zuruecksetzen"' in pk
    import menue
    from flask_login import login_user
    with A.app.test_request_context("/einstellungen"):
        login_user(A.lade_person(str(leute["eltern"][0]["id"])))
        pfade = {x["pfad"] for g in menue.einst_bereiche() for x in g["seiten"]}
    assert "/punkte-zuruecksetzen" in pfade and "/teamziel" not in pfade and "/erfolge" not in pfade and "/punkte" not in pfade
    _punkte(True)
    assert k.get("/beloni").status_code == 200 and e.get("/punkte").status_code == 200 and N.bereich_an("beloni") is True


# --- d) Zurücksetzen ---------------------------------------------------------------------------------------------
def _vergleich(pids):
    """Was das Zurücksetzen NICHT ändern darf: Podest des Monats, Stufe/Abzeichen, Team-Ziel."""
    kopf, erf, ser = sys.modules["bereich_kopf"], sys.modules["bereich_erfolge"], sys.modules["bereich_serien"]
    pod = kopf.podest_stand()
    ab = {}
    for pid in pids:
        x = erf.erfolge(pid)
        ab[pid] = (x["stufe"], [(a["schluessel"], a["verdient"]) for a in x["abzeichen"]])
    tz = ser.teamziel()
    return pod, ab, tz["stand"] if tz else None


def test_zuruecksetzen_alle_und_rueckgaengig(leute, sauber):
    e = _eltern(leute)
    kinder = [p["id"] for p in leute["kind"]]
    alle = kinder + [p["id"] for p in leute["eltern"]]
    _einst("teamziel_punkte", "100000")
    _einst("teamziel_start", "2000-01-01")
    for i, pid in enumerate(kinder):
        _gutschrift(pid, 10 + i)
    _vergleich(alle)                                                             # Abzeichen einmal „einsammeln“
    vorher = {pid: _stand(pid) for pid in alle}
    v0 = _vergleich(alle)
    s = e.get("/punkte-zuruecksetzen?wer=alle").data.decode()
    assert 'id="h_punkte_zuruecksetzen"' in s and "Podest, Abzeichen und Team-Ziel bleiben" in s
    assert all(f"{vorher[pid]} → 0" in s for pid in kinder)
    r = e.post("/punkte-zuruecksetzen", data={"aktion": "zuruecksetzen", "wer": "alle"})
    assert r.status_code == 302
    assert all(_stand(pid) == 0 for pid in alle) and _schief() == 0
    assert _vergleich(alle) == v0
    con = _con()
    try:
        n_reset = con.execute("SELECT count(*) FROM punkte_reset").fetchone()[0]
        n_buch = con.execute("SELECT count(*) FROM punkte_buchungen").fetchone()[0]
        assert con.execute("SELECT 1 FROM historie WHERE aktion = 'hat Punkte zurückgesetzt'").fetchone()
    finally:
        con.close()
    e.post("/punkte-zuruecksetzen", data={"aktion": "zuruecksetzen", "wer": "alle"})          # Doppel-POST / Stand 0
    con = _con()
    try:
        assert con.execute("SELECT count(*) FROM punkte_reset").fetchone()[0] == n_reset
        assert con.execute("SELECT count(*) FROM punkte_buchungen").fetchone()[0] == n_buch
        rid = con.execute("SELECT MAX(id) FROM punkte_reset").fetchone()[0]
    finally:
        con.close()
    s = e.get("/punkte-zuruecksetzen").data.decode()
    assert re.search(r"↩ Rückgängig \(Stand vom \d\d\.\d\d\.\d{4} \d\d:\d\d\)", s), s[-1500:]   # TT.MM.JJJJ HH:MM
    _gutschrift(kinder[0], 7)                                                    # danach neu verdient
    e.post("/punkte-zuruecksetzen", data={"aktion": "rueckgaengig", "reset_id": str(rid)})
    assert _stand(kinder[0]) == vorher[kinder[0]] + 7
    assert all(_stand(pid) == vorher[pid] for pid in alle if pid != kinder[0]) and _schief() == 0
    pod, ab, tz = _vergleich(alle)
    for pid in alle:                                                              # Abzeichen bleiben verdient
        assert {k for k, v in v0[1][pid][1] if v} <= {k for k, v in ab[pid][1] if v}, pid
        if pid != kinder[0]:
            assert ab[pid] == v0[1][pid], pid                                     # Rückgängig ist kein neuer Punkt (Stufe gleich)
    assert tz == v0[2] + 7                                                        # Rückgängig zählt nicht fürs Team-Ziel
    e.post("/punkte-zuruecksetzen", data={"aktion": "rueckgaengig", "reset_id": str(rid)})    # zweites Mal: nichts
    assert _stand(kinder[0]) == vorher[kinder[0]] + 7
    assert "Wurde am" in e.get("/punkte-zuruecksetzen").data.decode()


def test_zuruecksetzen_eine_person_und_sperren(leute, sauber):
    e, k = _eltern(leute), anmelden(leute["kind"][0])
    a, b = leute["kind"][0]["id"], (leute["kind"][1] if len(leute["kind"]) > 1 else leute["eltern"][1])["id"]
    _gutschrift(a, 5)
    _gutschrift(b, 6)
    sb = _stand(b)
    # Kind: 403
    assert k.get("/punkte-zuruecksetzen").status_code == 403
    assert k.post("/punkte-zuruecksetzen", data={"aktion": "zuruecksetzen", "wer": "alle"}).status_code == 403
    assert _stand(a) > 0
    # offener Beloni-Wunsch → gesperrt mit Hinweis
    con = _con()
    try:
        con.execute("INSERT INTO einloesungen (person_id, titel, kosten) VALUES (?, 'PA-Prüf Wunsch', 1)", (a,))
        con.commit()
    finally:
        con.close()
    sa = _stand(a)
    e.post("/punkte-zuruecksetzen", data={"aktion": "zuruecksetzen", "wer": str(a)})
    assert _stand(a) == sa
    s = e.get(f"/punkte-zuruecksetzen?wer={a}").data.decode()
    assert "Erst 1 offene Beloni-Wünsche entscheiden" in s and 'href="/beloni"' in s
    con = _con()
    try:
        con.execute("DELETE FROM einloesungen WHERE titel = 'PA-Prüf Wunsch'")
        con.commit()
    finally:
        con.close()
    # eine Person: nur sie
    e.post("/punkte-zuruecksetzen", data={"aktion": "zuruecksetzen", "wer": str(a)})
    assert _stand(a) == 0 and _stand(b) == sb and _schief() == 0
    n = _anzahl(a)
    e.post("/punkte-zuruecksetzen", data={"aktion": "zuruecksetzen", "wer": str(a)})          # Stand 0 → keine Buchung
    assert _anzahl(a) == n
    assert e.post("/punkte-zuruecksetzen", data={"aktion": "zuruecksetzen", "wer": "99999"}).status_code == 302   # unbekannt
    assert _stand(b) == sb


def test_zuruecksetzen_geht_bei_punkte_und_belohnungen_aus(leute, sauber):
    e = _eltern(leute)
    a = leute["kind"][0]["id"]
    _gutschrift(a, 4)
    _punkte(False)
    _einst("bereich_aus_beloni", "1")
    assert e.get("/punkte-zuruecksetzen").status_code == 200
    e.post("/punkte-zuruecksetzen", data={"aktion": "zuruecksetzen", "wer": str(a)})
    assert _stand(a) == 0
    con = _con()
    try:
        rid = con.execute("SELECT MAX(id) FROM punkte_reset").fetchone()[0]
        assert con.execute("SELECT art FROM punkte_buchungen WHERE person_id = ? ORDER BY id DESC LIMIT 1", (a,)).fetchone()[0] == "zurueckgesetzt"
    finally:
        con.close()
    e.post("/punkte-zuruecksetzen", data={"aktion": "rueckgaengig", "reset_id": str(rid)})
    assert _stand(a) > 0 and _schief() == 0

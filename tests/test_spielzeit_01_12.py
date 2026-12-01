"""01.12.2026: 🎮 Spielzeit mit eigenen Punkten verlängern (Papa: „mit den eigenen Punkten, die z. B. Lena sich erarbeitet hat –
Familienpunkte gehen nicht dafür drauf“). bereich_spiele.py: /spiele/konto.json, /spiele/verlaengern, /spiele/zeitkauf.
"""
import sqlite3

import pytest

from conftest import KOPIE, A, anmelden

DB = KOPIE / "familie/daten/familie.db"


def _sql(befehl, *werte):
    con = sqlite3.connect(DB)
    try:
        r = con.execute(befehl, werte).fetchall()
        con.commit()
        return r
    finally:
        con.close()


@pytest.fixture
def kind(leute):
    k = leute["kind"][0]
    _sql("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('spielzeit_kaufen_an', '1')")
    _sql("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('spielzeit_kosten', '10')")
    _sql("DELETE FROM einstellungen WHERE schluessel = 'bereich_aus_punkte'")
    _sql("DELETE FROM punkte_buchungen WHERE person_id = ? AND art = 'spielzeit'", k["id"])
    import db
    con = db.verbindung()
    A.punkte_bewegen(con, k["id"], 25 - A.punkte_frei(con, k["id"]), "Test-Startpunkte", "bonus")   # genau 25 frei
    con.commit()
    con.close()
    yield k
    _sql("DELETE FROM punkte_buchungen WHERE person_id = ? AND (art = 'spielzeit' OR grund = 'Test-Startpunkte')", k["id"])
    _sql("UPDATE personen SET punkte = (SELECT COALESCE(SUM(punkte), 0) FROM punkte_buchungen WHERE person_id = personen.id)")


def _kaufen(pid):
    return A.app.test_client().post("/spiele/verlaengern", json={"person_id": pid, "spiel": "retro_snake"}).get_json()


def _plus_summe():
    return _sql("SELECT COALESCE(SUM(punkte), 0) FROM punkte_buchungen WHERE punkte > 0")[0][0]


def _aelter_machen(pid):   # damit die 10-s-Sperre gegen Doppeltipp den nächsten Kauf nicht blockiert
    _sql("UPDATE punkte_buchungen SET zeit = datetime('now', 'localtime', '-1 minute') WHERE person_id = ? AND art = 'spielzeit'", pid)


def test_kauf_bucht_eigene_punkte_teamziel_bleibt(kind):
    pid, plus = kind["id"], _plus_summe()
    vorher = A.app.test_client().get(f"/spiele/konto.json?person_id={pid}").get_json()
    assert vorher["an"] and vorher["kosten"] == 10 and vorher["heute"] == 0
    d = _kaufen(pid)
    assert d["ok"] and d["minuten"] == 5 and d["punkte"] == vorher["punkte"] - 10 and d["heute"] == 1
    assert _plus_summe() == plus                                                       # Team-Ziel/Stufen zählen nur Plus
    assert _sql("SELECT art, punkte FROM punkte_buchungen WHERE person_id = ? ORDER BY id DESC LIMIT 1", pid)[0] == ("spielzeit", -10)


def test_doppeltipp_tageslimit_und_zu_wenig(kind):
    pid = kind["id"]
    assert _kaufen(pid)["ok"]
    zweit = _kaufen(pid)
    assert not zweit["ok"] and "Moment" in zweit["grund"]                             # Doppeltipp innerhalb 10 s
    _aelter_machen(pid)
    assert _kaufen(pid)["ok"]                                                          # 25 → 15 → 5 ⭐
    _aelter_machen(pid)
    wenig = _kaufen(pid)
    assert not wenig["ok"] and "fehlen noch 5" in wenig["grund"]
    import db
    con = db.verbindung()
    A.punkte_bewegen(con, pid, 100, "Test-Startpunkte", "bonus")
    con.commit()
    con.close()
    assert _kaufen(pid)["ok"]                                                          # 3. Kauf heute
    _aelter_machen(pid)
    limit = _kaufen(pid)
    assert not limit["ok"] and "3×" in limit["grund"]


def test_gast_fremde_id_modul_aus(kind):
    c = A.app.test_client()
    assert c.post("/spiele/verlaengern", json={"person_id": 999999}).status_code == 400
    assert c.post("/spiele/verlaengern", json={"person_id": "x"}).status_code == 400
    assert c.get("/spiele/konto.json").get_json()["an"] is False                      # Gast: kein Knopf
    _sql("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('bereich_aus_punkte', '1')")
    try:
        assert _kaufen(kind["id"])["ok"] is False
    finally:
        _sql("DELETE FROM einstellungen WHERE schluessel = 'bereich_aus_punkte'")
    _sql("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('spielzeit_kaufen_an', '0')")
    assert _kaufen(kind["id"])["ok"] is False


def test_einstellung_nur_eltern_und_knopf_in_woche(kind, leute):
    k = anmelden(kind)
    assert k.post("/spiele/zeitkauf", data={"an": "1", "kosten": "5"}).status_code == 403
    e = anmelden(leute["eltern"][0])
    assert e.post("/spiele/zeitkauf", data={"an": "1", "kosten": "20"}).status_code == 302
    assert _sql("SELECT wert FROM einstellungen WHERE schluessel = 'spielzeit_kosten'")[0][0] == "20"
    assert "🎮 Spielzeit mit Punkten" in e.get("/punkte").get_data(as_text=True)
    woche = e.get("/woche").get_data(as_text=True)
    assert 'id="schonerSpielMehr"' in woche and "/spiele/verlaengern" in woche and "rest <= 90" in woche


def test_kind_am_handy_nur_eigene_punkte(kind, leute, monkeypatch):
    """Gate 2: angemeldetes Kind (nicht Wandbildschirm) darf keine ⭐ eines Geschwisters ausgeben."""
    import bereich_spiele as BS
    monkeypatch.setattr(BS, "ist_kiosk", lambda: False)
    andere = [p for p in leute["kind"] + leute["eltern"] if p["id"] != kind["id"]][0]
    c = anmelden(kind)
    assert c.post("/spiele/verlaengern", json={"person_id": andere["id"]}).status_code == 403
    assert c.get(f"/spiele/konto.json?person_id={andere['id']}").get_json()["an"] is False
    assert c.post("/spiele/verlaengern", json={"person_id": kind["id"], "spiel": "<b>x</b>"}).get_json()["ok"]
    assert _sql("SELECT grund FROM punkte_buchungen WHERE person_id = ? AND art = 'spielzeit' ORDER BY id DESC LIMIT 1",
                kind["id"])[0][0] == "🎮 Spielzeit +5 Min"                         # fremder Spielname landet nicht im Grund


def test_ein_punkt_fuer_fuenf_minuten(kind, leute):
    """01.12.2026 Papa: „1 Punkt für 5 Min“ – 1 ⭐ wählbar und Standard, ungültige Werte fallen auf 1 zurück."""
    e = anmelden(leute["eltern"][0])
    assert e.post("/spiele/zeitkauf", data={"an": "1", "kosten": "1"}).status_code == 302
    assert '<option value="1" selected>1 ⭐</option>' in e.get("/punkte").get_data(as_text=True)
    vorher = A.app.test_client().get(f"/spiele/konto.json?person_id={kind['id']}").get_json()
    d = _kaufen(kind["id"])
    assert vorher["kosten"] == 1 and d["ok"] and d["minuten"] == 5 and d["punkte"] == vorher["punkte"] - 1
    _sql("DELETE FROM einstellungen WHERE schluessel = 'spielzeit_kosten'")
    assert A.app.test_client().get(f"/spiele/konto.json?person_id={kind['id']}").get_json()["kosten"] == 1
    assert e.post("/spiele/zeitkauf", data={"an": "1", "kosten": "7"}).status_code == 302
    assert _sql("SELECT wert FROM einstellungen WHERE schluessel = 'spielzeit_kosten'")[0][0] == "1"

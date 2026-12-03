"""01.12.2026: Idee #11 – Lernplan planbar (Papa: „Text dazu, Zeiten verändern, wie lange man lernt, wann man lernt“).
Gate 1: Kinder-Häppchen ohne Punkte (kein Farmen), Löschen nur Eltern, letztes WebUntis-Häppchen bleibt, erledigte nur Notiz,
Prüfungen auf dem Server, Nummer „2/4“ nur berechnet.
"""
import sqlite3
from datetime import date, timedelta

import pytest

from conftest import KOPIE, A, anmelden

DB = KOPIE / "familie/daten/familie.db"
H = date.today()


def _sql(befehl, *werte):
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    try:
        r = con.execute(befehl, werte).fetchall()
        con.commit()
        return r
    finally:
        con.close()


@pytest.fixture
def plan(leute):
    """Ein WebUntis-artiger Plan mit 2 Häppchen für das erste Kind (Test in 4 Tagen)."""
    import bereich_lernplan as LP
    import db
    con = db.verbindung()
    LP._tabelle(con)
    con.commit()
    k = leute["kind"][0]
    key = f"{k['id']}|prüffach|{(H + timedelta(days=4)).isoformat()}"
    _sql("DELETE FROM lernplan WHERE fach LIKE 'Prüffach%' OR fach = 'Physik-Prüf'")
    for i in (1, 2):
        _sql("INSERT INTO lernplan (person_id, test_key, fach, art, test_datum, tag, nr, anzahl) VALUES (?,?,?,?,?,?,?,?)",
             k["id"], key, "Prüffach", "Test", (H + timedelta(days=4)).isoformat(), (H + timedelta(days=i)).isoformat(), i, 2)
    ids = [z["id"] for z in _sql("SELECT id FROM lernplan WHERE test_key = ? ORDER BY id", key)]
    yield {"kind": k, "key": key, "ids": ids}
    _sql("DELETE FROM lernplan WHERE fach LIKE 'Prüffach%' OR fach = 'Physik-Prüf'")
    _sql("DELETE FROM punkte_buchungen WHERE grund LIKE '📚 Lernen Prüffach%'")
    _sql("UPDATE personen SET punkte = (SELECT COALESCE(SUM(punkte), 0) FROM punkte_buchungen WHERE person_id = personen.id)")


def _post(c, url, daten):
    r = c.post(url, json=daten)
    return r.status_code, (r.get_json(silent=True) or {})


def test_aendern_mit_pruefungen(plan, leute):
    c = anmelden(plan["kind"])
    hid = plan["ids"][1]
    st, d = _post(c, f"/lernplan/haeppchen/{hid}", {"tag": H.isoformat(), "uhrzeit": "16:30", "minuten": 45, "notiz": "  Vokabeln   S. 45 "})
    assert st == 200 and d["ok"]
    z = _sql("SELECT tag, uhrzeit, minuten, notiz FROM lernplan WHERE id = ?", hid)[0]
    assert (z["tag"], z["uhrzeit"], z["minuten"], z["notiz"]) == (H.isoformat(), "16:30", 45, "Vokabeln S. 45")
    for falsch in ({"tag": (H - timedelta(days=1)).isoformat(), "minuten": 20}, {"tag": (H + timedelta(days=9)).isoformat(), "minuten": 20},
                   {"tag": H.isoformat(), "minuten": 7}, {"tag": H.isoformat(), "minuten": 20, "uhrzeit": "25:00"}):
        assert _post(c, f"/lernplan/haeppchen/{hid}", falsch)[0] == 400, falsch
    andere = [p for p in leute["kind"] if p["id"] != plan["kind"]["id"]]
    if andere:
        assert anmelden(andere[0]).post(f"/lernplan/haeppchen/{hid}", json={"notiz": "x"}).status_code == 403
    s = c.get("/lernplan").get_data(as_text=True)
    assert "📝 Vokabeln S. 45" in s and "16:30 Uhr" in s and "Häppchen 1/2" in s and "45 Min." in s   # nach Tag/Uhrzeit sortiert


def test_kind_haeppchen_ohne_punkte_eltern_mit(plan, leute):
    kind = anmelden(plan["kind"])
    assert _post(kind, "/lernplan/haeppchen/neu", {"von": plan["ids"][0]})[1]["ok"]
    neu = _sql("SELECT id, extra FROM lernplan WHERE test_key = ? ORDER BY id DESC LIMIT 1", plan["key"])[0]
    assert neu["extra"] == 1
    vorher = _sql("SELECT punkte FROM personen WHERE id = ?", plan["kind"]["id"])[0]["punkte"]
    assert _post(kind, "/lernplan/haken", {"id": neu["id"]})[1]["ok"]
    assert _sql("SELECT punkte FROM personen WHERE id = ?", plan["kind"]["id"])[0]["punkte"] == vorher   # kein Punkte-Farmen
    eltern = anmelden(leute["eltern"][0])
    assert _post(eltern, "/lernplan/haeppchen/neu", {"von": plan["ids"][0]})[1]["ok"]
    assert _sql("SELECT extra FROM lernplan WHERE test_key = ? ORDER BY id DESC LIMIT 1", plan["key"])[0]["extra"] == 0
    for _ in range(8):
        _post(eltern, "/lernplan/haeppchen/neu", {"von": plan["ids"][0]})
    assert _sql("SELECT count(*) AS n FROM lernplan WHERE test_key = ?", plan["key"])[0]["n"] == 8      # höchstens 8


def test_loeschen_nur_eltern_letztes_bleibt(plan, leute):
    kind, eltern = anmelden(plan["kind"]), anmelden(leute["eltern"][0])
    assert _post(kind, f"/lernplan/haeppchen/{plan['ids'][0]}", {"weg": True})[0] == 403
    assert _post(eltern, f"/lernplan/haeppchen/{plan['ids'][0]}", {"weg": True})[1]["ok"]
    st, d = _post(eltern, f"/lernplan/haeppchen/{plan['ids'][1]}", {"weg": True})
    assert st == 400 and "letzte" in d["fehler"]                                                         # Plan käme sonst neu
    _sql("UPDATE lernplan SET erledigt = 1 WHERE id = ?", plan["ids"][1])
    assert _post(eltern, f"/lernplan/haeppchen/{plan['ids'][1]}", {"tag": H.isoformat(), "minuten": 60, "notiz": "fertig!"})[1]["ok"]
    z = _sql("SELECT minuten, notiz FROM lernplan WHERE id = ?", plan["ids"][1])[0]
    assert z["notiz"] == "fertig!" and z["minuten"] != 60                                              # erledigt: nur Notiz


def test_eigener_test(plan, leute):
    kind = anmelden(plan["kind"])
    datum = (H + timedelta(days=6)).isoformat()
    assert _post(kind, "/lernplan/test", {"fach": "Physik-Prüf", "art": "Arbeit", "datum": datum})[1]["ok"]
    z = _sql("SELECT test_key, eigen, extra FROM lernplan WHERE fach = 'Physik-Prüf'")
    assert len(z) == 4 and all(r["eigen"] == 1 and r["extra"] == 1 for r in z)
    assert z[0]["test_key"] == f"{plan['kind']['id']}|physik-prüf|{datum}"                           # gleiches Format wie WebUntis
    assert _post(kind, "/lernplan/test", {"fach": "Physik-Prüf", "art": "Arbeit", "datum": datum})[0] == 409
    assert _post(kind, "/lernplan/test", {"fach": "X", "art": "Quatsch", "datum": datum})[0] == 400
    assert _post(kind, "/lernplan/test", {"fach": "X", "art": "Test", "datum": (H + timedelta(days=200)).isoformat()})[0] == 400

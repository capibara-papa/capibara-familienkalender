"""Idee #8 (29.11.2026): Kasten „🍽 Gerichte“ auf /einkauf – Gerichte einer Woche (Mo–So) in die Einkaufsliste übernehmen.

a) Wochen-Grenzen mit festen Daten (diese/nächste Woche, Montag–Sonntag).
b) geplante_gerichte: Tag TT.MM., Emoji, Titel; Tage nur mit Text ohne Rezept/Zutaten.
c) 2 Rezepte geplant, 1 angehakt → nur dessen Zutaten; zweites Absenden ändert nichts (Doppel-Sperre „Schon drauf“);
   Rezept der nächsten Woche wird bei „diese Woche“ nicht übernommen, bei „nächste Woche“ schon.
d) Rechte: Kind → 403 (Gerichte UND Liste schicken) bei Schalter 0, erlaubt bei Schalter 1; Eltern immer;
   den Schalter stellen nur Eltern (/einkauf/kinder-recht).
Einkaufsliste, Essensplan-Tage, Prüf-Rezepte und Schalter werden nach jedem Test zurückgesetzt.
"""
import sqlite3
import sys
from datetime import date, timedelta

import pytest

from conftest import KOPIE, A, anmelden

DB = KOPIE / "familie/daten/familie.db"
SCHALTER = "einkauf_kinder_duerfen"


def _con():
    con = sqlite3.connect(DB, timeout=20)
    con.row_factory = sqlite3.Row
    return con


def _ee():
    return sys.modules["bereich_essen_einkauf"]


def _liste():
    con = _con()
    try:
        return sorted((z["name"], z["menge"], z["einheit"], z["anzahl"]) for z in con.execute("SELECT * FROM einkauf WHERE erledigt = 0"))
    finally:
        con.close()


@pytest.fixture
def aufbau():
    """Prüf-Lasagne (Di) + Prüf-Suppe (Mi) diese Woche, Prüf-Auflauf (Di) nächste Woche; leere Einkaufsliste."""
    montag, _ = _ee().wochen_grenzen("diese")
    tage = [montag + timedelta(days=1), montag + timedelta(days=2), montag + timedelta(days=8)]
    con = _con()
    plan_alt = [con.execute("SELECT * FROM essen_plan WHERE datum = ?", (d.isoformat(),)).fetchone() for d in tage]
    ek_alt = [dict(z) for z in con.execute("SELECT * FROM einkauf").fetchall()]
    schalter_alt = con.execute("SELECT wert FROM einstellungen WHERE schluessel = ?", (SCHALTER,)).fetchone()
    con.execute("DELETE FROM einkauf")
    nl = chr(10)
    rids = [con.execute("INSERT INTO rezepte (titel, emoji, zutaten) VALUES (?, ?, ?)", (t, e, z)).lastrowid for t, e, z in (
        ("Prüf-Lasagne", "🍝", "500 g Prüf-Hack" + nl + "1 Prüf-Nudelplatten"),
        ("Prüf-Suppe", "🥣", "2 Prüf-Möhren"),
        ("Prüf-Auflauf", "🧀", "200 g Prüf-Käse"))]
    for d, rid in zip(tage, rids):
        con.execute("INSERT OR REPLACE INTO essen_plan (datum, rezept_id, text) VALUES (?, ?, '')", (d.isoformat(), rid))
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, '0')", (SCHALTER,))
    con.commit()
    con.close()
    try:
        yield {"lasagne": rids[0], "suppe": rids[1], "auflauf": rids[2], "tage": tage}
    finally:
        con = _con()
        con.execute("DELETE FROM einkauf")
        for z in ek_alt:
            con.execute(f"INSERT INTO einkauf ({', '.join(z)}) VALUES ({', '.join('?' * len(z))})", tuple(z.values()))
        for d, alt in zip(tage, plan_alt):
            con.execute("DELETE FROM essen_plan WHERE datum = ?", (d.isoformat(),))
            if alt:
                con.execute("INSERT INTO essen_plan (datum, rezept_id, text) VALUES (?, ?, ?)", (alt["datum"], alt["rezept_id"], alt["text"]))
        con.execute(f"DELETE FROM rezepte WHERE id IN ({', '.join('?' * len(rids))})", rids)
        if schalter_alt:
            con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", (SCHALTER, schalter_alt[0]))
        else:
            con.execute("DELETE FROM einstellungen WHERE schluessel = ?", (SCHALTER,))
        con.commit()
        con.close()


def test_einkauf_wochen_grenzen_feste_daten():
    w = _ee().wochen_grenzen
    so, mo = date(2026, 11, 29), date(2026, 11, 30)   # Sonntag / Montag
    assert w("diese", so) == (date(2026, 11, 23), date(2026, 11, 29))
    assert w("naechste", so) == (date(2026, 11, 30), date(2026, 12, 6))
    assert w("diese", mo) == (date(2026, 11, 30), date(2026, 12, 6))
    assert w("naechste", date(2026, 12, 31)) == (date(2027, 1, 4), date(2027, 1, 10))   # über den Jahreswechsel
    assert _ee()._woche_aus("quatsch") == "diese" and _ee()._woche_aus("naechste") == "naechste"


def test_einkauf_geplante_gerichte_anzeige():
    tage = [date(2030, 1, 7), date(2030, 1, 8)]   # Mo/Di, weit weg vom echten Plan
    con = _con()
    rid = con.execute("INSERT INTO rezepte (titel, emoji, zutaten) VALUES ('Prüf-Gulasch', '🥘', '1 kg Prüf-Rind')").lastrowid
    con.execute("INSERT OR REPLACE INTO essen_plan (datum, rezept_id, text) VALUES (?, ?, '')", (tage[0].isoformat(), rid))
    con.execute("INSERT OR REPLACE INTO essen_plan (datum, rezept_id, text) VALUES (?, NULL, 'Prüf-Reste-Xyz')", (tage[1].isoformat(),))
    con.commit()
    try:
        g = _ee().geplante_gerichte(date(2030, 1, 7), date(2030, 1, 13))
        assert [x["tag"] for x in g] == ["Mo 07.01.", "Di 08.01."], g
        assert g[0]["titel"] == "Prüf-Gulasch" and g[0]["emoji"] == "🥘" and g[0]["rezept_id"] == rid and g[0]["zutaten"] == 1
        assert g[1]["titel"] == "Prüf-Reste-Xyz" and g[1]["rezept_id"] is None and g[1]["zutaten"] == 0
        assert _ee().geplante_gerichte(date(2030, 1, 14), date(2030, 1, 20)) == []
    finally:
        con.execute("DELETE FROM essen_plan WHERE datum IN (?, ?)", tuple(d.isoformat() for d in tage))
        con.execute("DELETE FROM rezepte WHERE id = ?", (rid,))
        con.commit()
        con.close()


def test_einkauf_gerichte_uebernehmen_und_doppelsperre(leute, aufbau):
    papa = anmelden(leute["eltern"][0])
    seite = papa.get("/einkauf").get_data(as_text=True)
    assert 'id="gerichteKasten"' in seite and "Prüf-Lasagne" in seite and "Prüf-Suppe" in seite
    assert "Prüf-Auflauf" not in seite and "In die Einkaufsliste übernehmen" in seite
    assert f'name="rid" value="{aufbau["lasagne"]}" checked' in seite   # vorab angehakt
    assert "Prüf-Auflauf" in papa.get("/einkauf?woche=naechste").get_data(as_text=True)
    # nur die Lasagne angehakt → nur ihre Zutaten
    r = papa.post("/einkauf/gerichte", data={"woche": "diese", "rid": [str(aufbau["lasagne"])]})
    assert r.status_code == 302
    namen = [z[0] for z in _liste()]
    assert "Prüf-Hack" in namen and "Prüf-Nudelplatten" in namen and "Prüf-Möhren" not in namen, namen
    vorher = _liste()
    # zweites Absenden: nichts ändert sich, Hinweis „Schon drauf“
    r = papa.post("/einkauf/gerichte", data={"woche": "diese", "rid": [str(aufbau["lasagne"])]}, follow_redirects=True)
    assert _liste() == vorher and "Schon drauf: Prüf-Lasagne" in r.get_data(as_text=True)
    assert "✔ schon auf der Liste" in papa.get("/einkauf").get_data(as_text=True)
    # Rezept der nächsten Woche: bei „diese Woche“ abgelehnt, bei „nächste Woche“ übernommen
    papa.post("/einkauf/gerichte", data={"woche": "diese", "rid": [str(aufbau["auflauf"])]})
    assert _liste() == vorher
    r = papa.post("/einkauf/gerichte", data={"woche": "naechste", "rid": [str(aufbau["auflauf"])]})
    assert r.headers["Location"].endswith("/einkauf?woche=naechste")
    assert "Prüf-Käse" in [z[0] for z in _liste()]


def test_einkauf_rechte_kinder_schalter(leute, aufbau):
    if not leute["kind"]:
        pytest.skip("keine Kinder in der Prüfkopie")
    papa, kind = anmelden(leute["eltern"][0]), anmelden(leute["kind"][0])
    rid = str(aufbau["suppe"])
    # Schalter „0“ (Standard): Kind darf weder übernehmen noch schicken, sieht keinen Schicken-Kasten
    assert kind.post("/einkauf/gerichte", data={"woche": "diese", "rid": [rid]}).status_code == 403
    assert kind.post("/einkauf", data={"aktion": "senden", "an": ["familie"]}).status_code == 403
    assert _liste() == []
    s = kind.get("/einkauf").get_data(as_text=True)
    assert "Übernehmen dürfen nur Mama und Papa" in s and 'id="ekSenden"' not in s
    assert kind.post("/einkauf/kinder-recht", data={"an": "1"}).status_code == 403   # Schalter nur für Eltern
    # Eltern dürfen immer
    assert papa.post("/einkauf", data={"aktion": "senden", "an": ["familie"]}).status_code == 302
    # Schalter „1“ über die Eltern-Seite „Wer darf was?“
    assert 'id="einkaufRecht"' in papa.get("/einstellungen/rechte").get_data(as_text=True)
    assert papa.post("/einkauf/kinder-recht", data={"an": "1"}).status_code == 302
    assert A.einst_wert(SCHALTER) == "1"
    assert kind.post("/einkauf/gerichte", data={"woche": "diese", "rid": [rid]}).status_code == 302
    assert "Prüf-Möhren" in [z[0] for z in _liste()]
    assert kind.post("/einkauf", data={"aktion": "senden", "an": ["familie"]}).status_code == 302
    s = kind.get("/einkauf").get_data(as_text=True)
    assert 'id="ekSenden"' in s and 'value="leeren"' not in s   # leeren bleibt Eltern-Sache
    papa.post("/einkauf/kinder-recht", data={})   # wieder aus
    assert A.einst_wert(SCHALTER) == "0"
    assert kind.post("/einkauf/gerichte", data={"woche": "diese", "rid": [rid]}).status_code == 403

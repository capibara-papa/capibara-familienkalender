"""01.12.2026: Spielleiste links (Papa: Zeit, Leben, Punkte, Spieler mit Bild, eingelöste Punkte, Rang) und Sternen-Abwehr
(3 Extra-Waffen, eigenes Schießen per 🔥/Controller, Katastrophen-Treffer, Boss, neues Raumschiff)."""
import sqlite3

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


def test_leiste_json(leute):
    k = leute["kind"][0]
    _sql("DELETE FROM spiel_punkte WHERE spiel = 'retro_abwehr' AND punkte IN (777, 555)")
    _sql("INSERT INTO spiel_punkte (spiel, person_id, punkte) VALUES ('retro_abwehr', ?, 777)", k["id"])
    try:
        c = A.app.test_client()
        d = c.get(f"/spiele/leiste.json?spiel=retro_abwehr&person_id={k['id']}").get_json()
        assert d["ok"] and any(x["id"] == k["id"] and x["punkte"] >= 777 for x in d["liste"])
        assert "konto" in d and "eingeloest" in d and "eingeloest_min" in d
        assert c.get("/spiele/leiste.json?spiel=quatsch").status_code == 400
        gast = c.get("/spiele/leiste.json?spiel=retro_abwehr").get_json()
        assert gast["ok"] and gast["konto"] is None
    finally:
        _sql("DELETE FROM spiel_punkte WHERE spiel = 'retro_abwehr' AND punkte = 777")


def test_leiste_in_woche(leute):
    s = anmelden(leute["eltern"][0]).get("/woche").get_data(as_text=True)
    assert 'id="spielLeiste"' in s and "/spiele/leiste.json" in s and "leisteStellen(rest, st)" in s
    assert "#schoner.spielt #schonerHg { left: 240px !important" in s
    assert 'lr_feuer: [[["◀", "links"], ["▶", "rechts"]], [["🔥 FEUER", "feuer", "breit"]]]' in s


def test_abwehr_und_ton_dateien():
    hg = (KOPIE / "familie/app/static/hintergrund.js").read_text(encoding="utf-8")
    assert 'retro_abwehr: "lr_feuer"' in hg and "function abwehrSchiff" in hg and "function abwehrBoss" in hg
    assert '"katastrophe"' in hg and 'z.welle % 3 === 0' in hg
    assert "katastrophe:" in (KOPIE / "familie/app/static/spiel_toene.js").read_text(encoding="utf-8")
    assert 'case "lr_feuer"' in (KOPIE / "familie/app/static/controller.js").read_text(encoding="utf-8")


def test_extra_zeit_eigene_liste(leute):
    """Papa: Ergebnisse mit gekaufter Spielzeit kommen in eine eigene Liste."""
    k = leute["kind"][0]
    c = A.app.test_client()
    try:
        d = c.post("/spiele/punkte", json={"spiel": "retro_abwehr", "person_id": k["id"], "punkte": 98765, "extra": True}).get_json()
        assert d["ok"] and d["extra"] and any(x["punkte"] == 98765 for x in d["liste"])
        normal = c.post("/spiele/punkte", json={"spiel": "retro_abwehr", "person_id": k["id"], "punkte": 0}).get_json()["liste"]
        assert all(x["punkte"] != 98765 for x in normal)                       # normale Liste bleibt unberührt
        l = c.get(f"/spiele/leiste.json?spiel=retro_abwehr&person_id={k['id']}").get_json()
        assert any(x["punkte"] == 98765 for x in l["liste_extra"]) and all(x["punkte"] != 98765 for x in l["liste"])
        w = anmelden(leute["eltern"][0]).get("/woche").get_data(as_text=True)
        assert "extra: spielGekauft" in w and "function kurzMelden" in w and 'punkteMelden("⏱ +' not in w
    finally:
        _sql("DELETE FROM spiel_punkte WHERE punkte = 98765")

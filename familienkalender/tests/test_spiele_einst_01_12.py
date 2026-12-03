"""01.12.2026: Idee #15 – Spiele allgemein und einzeln abschaltbar (/einstellungen/spiele, nur Eltern).
Hauptschalter = Modul-Schalter (/einstellungen/bereiche mit Rücksprung), einzelne Spiele = pakete_aus über PUT /api/v1/hintergrund.
"""
import json
import sqlite3

from conftest import KOPIE, A, anmelden, api

DB = KOPIE / "familie/daten/familie.db"


def _sql(befehl, *werte):
    con = sqlite3.connect(DB)
    try:
        r = con.execute(befehl, werte).fetchall()
        con.commit()
        return r
    finally:
        con.close()


def test_seite_nur_eltern_und_im_menue(leute):
    import menue
    alle = [x[0] for _, _, punkte in menue.MENUE for x in punkte]
    assert "/einstellungen/spiele" in alle
    e = anmelden(leute["eltern"][0])
    s = e.get("/einstellungen/spiele").get_data(as_text=True)
    assert 'id="spHaken"' in s and 'name="zurueck" value="/einstellungen/spiele"' in s and 'fos("PUT", "/hintergrund"' in s
    assert anmelden(leute["kind"][0]).get("/einstellungen/spiele").status_code == 403


def test_hauptschalter_springt_zurueck(leute):
    e = anmelden(leute["eltern"][0])
    try:
        r = e.post("/einstellungen/bereiche", data={"bereich": "spiele", "an": "0", "zurueck": "/einstellungen/spiele"})
        assert r.status_code == 302 and r.headers["Location"].endswith("/einstellungen/spiele")
        assert _sql("SELECT wert FROM einstellungen WHERE schluessel = 'bereich_aus_spiele'")[0][0] == "1"
        assert "Spiele einschalten" in e.get("/einstellungen/spiele").get_data(as_text=True)   # Seite bleibt erreichbar
        r = e.post("/einstellungen/bereiche", data={"bereich": "spiele", "an": "1", "zurueck": "//boese.example"})
        assert r.headers["Location"].endswith("/einstellungen/bereiche")                       # nur die eine Rücksprung-Seite
    finally:
        _sql("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('bereich_aus_spiele', '0')")


def test_abwahl_aendert_kennung_und_bleibt_fuer_kinder_gesperrt(leute):
    alt = _sql("SELECT wert FROM einstellungen WHERE schluessel = 'hintergrund'")
    e = anmelden(leute["eltern"][0])
    try:
        vorher = e.get("/woche").get_data(as_text=True)
        r = api(e, "PUT", "/hintergrund", {"pakete_aus": ["weltraum_galaxy", "spiel_bowling"]})
        assert r.status_code == 200, r.get_data(as_text=True)
        d = json.loads(_sql("SELECT wert FROM einstellungen WHERE schluessel = 'hintergrund'")[0][0])
        assert set(d["pakete_aus"]) == {"weltraum_galaxy", "spiel_bowling"}
        nachher = e.get("/woche").get_data(as_text=True)
        kennung = lambda s: s.split('name="seiten-basis" content="', 1)[1].split('"', 1)[0]
        assert kennung(vorher) != kennung(nachher) and "spiel_bowling" in kennung(nachher)   # Wand lädt beim Wechsel neu
        assert api(anmelden(leute["kind"][0]), "PUT", "/hintergrund", {"pakete_aus": []}).status_code in (401, 403)
    finally:
        if alt:
            _sql("UPDATE einstellungen SET wert = ? WHERE schluessel = 'hintergrund'", alt[0][0])
        else:
            _sql("DELETE FROM einstellungen WHERE schluessel = 'hintergrund'")

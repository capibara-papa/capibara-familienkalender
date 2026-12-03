"""03.12.2026 (Papa: „ab 18:30 keine Spiele mehr zulassen! auch nicht als Bildschirmschoner, variabel einstellbar bauen
und sofort abstellen … die Spiele für heute“): Spielfenster am Modul-Schalter „Spiele“."""
import sqlite3
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

from conftest import A, KOPIE, anmelden

DB = KOPIE / "familie/daten/familie.db"
SCHL = ("spiele_fenster_bis", "spiele_fenster_von", "spiele_fenster_heute_aus", "bereich_aus_spiele")


def _setzen(**w):
    with sqlite3.connect(DB) as c0:
        for k, v in w.items():
            if v is None:
                c0.execute("DELETE FROM einstellungen WHERE schluessel = ?", (k,))
            else:
                c0.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", (k, v))


def _sichern():
    with sqlite3.connect(DB) as c0:
        return {k: (c0.execute("SELECT wert FROM einstellungen WHERE schluessel = ?", (k,)).fetchone() or [None])[0] for k in SCHL}


def _t(hm):
    h, m = map(int, hm.split(":"))
    return datetime(2026, 12, 3, h, m, tzinfo=ZoneInfo("Europe/Berlin"))


def test_fenster_uhrzeiten():
    N = sys.modules["neu_funktionen"]
    alt = _sichern()
    try:
        _setzen(spiele_fenster_bis=None, spiele_fenster_von=None, spiele_fenster_heute_aus=None, bereich_aus_spiele=None)
        assert N.spielfenster(_t("23:59"))["erlaubt"] is True                 # ohne „bis“: nie gesperrt (Tests zeitunabhängig)
        _setzen(spiele_fenster_bis="18:30")
        assert [N.spielfenster(_t(x))["erlaubt"] for x in ("05:59", "06:00", "18:29", "18:30", "23:59")] == [False, True, True, False, False]
        _setzen(spiele_fenster_bis="02:00", spiele_fenster_von="10:00")       # über Mitternacht
        assert [N.spielfenster(_t(x))["erlaubt"] for x in ("01:59", "02:00", "09:59", "10:00", "23:59")] == [True, False, False, True, True]
        _setzen(spiele_fenster_bis="kaputt", spiele_fenster_von="25:00")      # Unsinn in der DB → keine Sperre
        assert N.spielfenster(_t("23:00"))["erlaubt"] is True
        _setzen(spiele_fenster_bis=None, spiele_fenster_heute_aus="2026-12-03")
        assert N.spielfenster(_t("12:00"))["erlaubt"] is False and N.spielfenster(_t("12:00"))["heute_aus"] is True
        assert N.spielfenster(datetime(2026, 12, 4, 7, 0, tzinfo=ZoneInfo("Europe/Berlin")))["erlaubt"] is True   # morgen wieder
    finally:
        _setzen(**alt)


def test_heute_aus_sperrt_alles_und_waechter(leute):
    alt = _sichern()
    e, wand = anmelden(leute["eltern"][0]), A.app.test_client()                # Testclient = 127.0.0.1 = Wandbildschirm
    try:
        _setzen(spiele_fenster_bis=None, spiele_fenster_heute_aus=None, bereich_aus_spiele=None)
        w = wand.get("/woche").get_data(as_text=True)
        assert wand.get("/spielfenster.json").get_json() == {"erlaubt": True}
        assert "window.SPIELE_ERLAUBT = true" in w and "window.SPIELFENSTER" in w
        assert e.post("/einstellungen/spielfenster", data={"aktion": "heute_aus"}).status_code == 302
        assert wand.get("/spielfenster.json").get_json() == {"erlaubt": False}
        w = e.get("/woche").get_data(as_text=True)
        assert 'id="schonerSpiel"' not in w and '"spiele_aus": true' in w      # kein 🎮, keine Spiel-Szenen im Schoner
        assert wand.post("/spiele/punkte", json={"spiel": "spiel_x", "person_id": 1, "punkte": 5}).status_code == 404
        s = e.get("/einstellungen/spiele").get_data(as_text=True)
        assert "Heute keine Spiele mehr</b>" in s and 'value="heute_wieder"' in s
        e.post("/einstellungen/spielfenster", data={"aktion": "heute_wieder"})
        assert wand.get("/spielfenster.json").get_json() == {"erlaubt": True}
    finally:
        _setzen(**alt)


def test_speichern_nur_eltern_und_format(leute):
    alt = _sichern()
    try:
        _setzen(spiele_fenster_bis=None, spiele_fenster_von=None)
        e = anmelden(leute["eltern"][0])
        e.post("/einstellungen/spielfenster", data={"bis": "18:30", "von": "06:00"})
        assert _sichern()["spiele_fenster_bis"] == "18:30"
        e.post("/einstellungen/spielfenster", data={"bis": "18.30 Uhr", "von": ""})   # falsches Format → nichts gespeichert
        assert _sichern()["spiele_fenster_bis"] == "18:30"
        e.post("/einstellungen/spielfenster", data={"bis": "", "von": ""})            # leer = keine Sperre
        assert _sichern()["spiele_fenster_bis"] is None
        if leute.get("kind"):
            k = anmelden(leute["kind"][0])
            assert k.post("/einstellungen/spielfenster", data={"bis": "08:00"}).status_code == 403
            assert _sichern()["spiele_fenster_bis"] is None
        assert A.app.test_client().post("/einstellungen/spielfenster", data={"aktion": "heute_aus"}).status_code == 302  # Gast → Anmeldung
        assert _sichern()["spiele_fenster_heute_aus"] is None
    finally:
        _setzen(**alt)


def test_seitenwechsel_kann_voll_neu_laden():
    js = A.app.test_client().get("/static/seitenwechsel.js").get_data(as_text=True)
    assert "window.SW = { voll: voll," in js

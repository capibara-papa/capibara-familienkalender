"""03.12.2026 (Papa: „wir müssen den NUC kühler bekommen … hau das Sparprogramm rein als an“; „beim Einrichten … an oder aus“).
❄️ Ganz ruhig = Standard-Stufe der Wand-Leistung; Einrichtung fragt Leistung und Bewegungsmelder."""
import sqlite3
import sys

from conftest import A, KOPIE, _pin, anmelden

DB = KOPIE / "familie/daten/familie.db"


def _wert(k):
    with sqlite3.connect(DB) as c0:
        z = c0.execute("SELECT wert FROM einstellungen WHERE schluessel = ?", (k,)).fetchone()
    return z[0] if z else None


def test_stufen_und_standard(leute):
    N = sys.modules["neu_funktionen"]
    with sqlite3.connect(DB) as c0:
        alt = c0.execute("SELECT wert FROM einstellungen WHERE schluessel = 'kiosk_leistung'").fetchone()
        c0.execute("DELETE FROM einstellungen WHERE schluessel = 'kiosk_leistung'")
    e = _pin(anmelden(leute["eltern"][0]))
    try:
        assert N.kiosk_leistung_stufe() == "ruhig" and N.kiosk_ruhig() and N.kiosk_sparsam()   # ab Werk: ganz ruhig
        assert 'classList.add("kiosk-ruhig")' in e.get("/woche").get_data(as_text=True)
        assert "window.GANZ_RUHIG" in e.get("/woche").get_data(as_text=True)   # Skript wird in die Seite eingebettet
        s = e.get("/system").get_data(as_text=True)
        assert 'value="ruhig" selected' in s and "Ganz ruhig" in s
        for st, ruhig, spar in (("spar", False, True), ("voll", False, False), ("quatsch", True, True), ("ruhig", True, True)):
            assert e.post("/system/kiosk-leistung", data={"leistung": st}).status_code == 302
            assert (N.kiosk_ruhig(), N.kiosk_sparsam()) == (ruhig, spar), st
        e.post("/system/kiosk-leistung", data={"leistung": "spar"})
        assert 'classList.add("kiosk-ruhig")' not in e.get("/woche").get_data(as_text=True)
    finally:
        with sqlite3.connect(DB) as c0:
            if alt:
                c0.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('kiosk_leistung', ?)", (alt[0],))
            else:
                c0.execute("DELETE FROM einstellungen WHERE schluessel = 'kiosk_leistung'")


def test_einrichtung_fragt_leistung_und_melder(monkeypatch):
    app_mod = sys.modules.get("app") or A
    monkeypatch.setattr(app_mod, "gibt_es_personen", lambda: False)
    c = A.app.test_client()
    s = c.get("/einrichtung").get_data(as_text=True)
    assert 'name="leistung"' in s and 'value="ruhig" selected' in s and 'name="bewegung"' in s and 'value="aus" selected' in s
    alt = {k: _wert(k) for k in ("kiosk_leistung", "bewegung_an")}
    try:
        r = c.post("/einrichtung", data={"name": "Prüf", "benutzername": "pruef_einr_0312", "passwort": "geheim123",
                                         "leistung": "voll", "bewegung": "an"})
        assert r.status_code == 302 and _wert("kiosk_leistung") == "voll" and _wert("bewegung_an") == "1"
        c.post("/einrichtung", data={"name": "Prüf2", "benutzername": "pruef_einr_0312b", "passwort": "geheim123", "leistung": "x"})
        assert _wert("kiosk_leistung") == "ruhig" and _wert("bewegung_an") == "0"   # Unsinn/fehlend → Standard
    finally:
        with sqlite3.connect(DB) as c0:
            c0.execute("DELETE FROM personen WHERE benutzername IN ('pruef_einr_0312', 'pruef_einr_0312b')")
            for k, v in alt.items():
                if v is None:
                    c0.execute("DELETE FROM einstellungen WHERE schluessel = ?", (k,))
                else:
                    c0.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", (k, v))

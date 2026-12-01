"""30.11.2026: 🎮 Spiele-Controller (Papa: „PS4 Controller als Option ein/aus (Standard aus) und Howto dazu“).

a) Seite System & Wartung → 🎮 Controller: nur Eltern, Schalter an/aus in einstellungen.controller_an, Anleitung + Tastentest.
b) Standard AUS: woche.html bindet static/controller.js nur ein, wenn der Schalter an ist.
c) controller.js: nur einmal anlegen (seitenwechsel), meldet nur Wechsel an HG.taste, kennt alle Tastenarten von woche.html.
d) hintergrund.js: Schnittstelle HG.antippen/HG.zeiger; gemeinsame Tipp-Bremse; Bowling-Emojis begrenzt.
Abläufe im Browser prüft die Playwright-Probe (simulierter Controller).
"""
import re
import sqlite3

from conftest import KOPIE, A, _pin, anmelden

DB = KOPIE / "familie/daten/familie.db"


def _setzen(wert):
    con = sqlite3.connect(DB)
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('controller_an', ?)", (wert,))
    con.commit()
    con.close()


def _statisch(name):
    return A.app.test_client().get("/static/" + name).get_data(as_text=True)


def test_seite_schalter_und_menue(leute):
    import menue
    system = [x[0] for titel, _, punkte in menue.MENUE if "System" in titel for x in punkte]
    assert "/system/controller" in system and system[-1] == "/system"
    _setzen("0")
    c = _pin(anmelden(leute["eltern"][0]))
    seite = c.get("/system/controller").get_data(as_text=True)
    assert "Controller einschalten" in seite and 'id="padTest"' in seite and "USB-Kabel" in seite
    assert c.post("/system/controller", data={"schalter": "an"}).status_code == 302
    assert "Controller ausschalten" in c.get("/system/controller").get_data(as_text=True)
    con = sqlite3.connect(DB)
    assert con.execute("SELECT wert FROM einstellungen WHERE schluessel='controller_an'").fetchone()[0] == "1"
    con.close()
    c.post("/system/controller", data={"schalter": "aus"})
    assert "Controller einschalten" in c.get("/system/controller").get_data(as_text=True)
    assert anmelden(leute["kind"][0]).get("/system/controller").status_code in (302, 403)


def test_standard_aus_kein_skript_auf_der_wand(leute):
    c = anmelden(leute["eltern"][0])
    con = sqlite3.connect(DB)
    con.execute("DELETE FROM einstellungen WHERE schluessel='controller_an'")   # nie gesetzt = Standard
    con.commit()
    con.close()
    woche = c.get("/woche").get_data(as_text=True)
    assert "/static/controller.js" not in woche and "var PAD_AN = false;" in woche
    _setzen("1")
    woche = c.get("/woche").get_data(as_text=True)
    assert '<script src="/static/controller.js?v=2"></script>' in woche and "var PAD_AN = true;" in woche
    _setzen("0")


def test_controller_js_flanken_und_tastenarten():
    js = _statisch("controller.js")
    assert "if (window.PAD) { return; }" in js                       # seitenwechsel: nur einmal
    assert "if (an !== !!gedrueckt[n])" in js                        # nur Wechsel an HG.taste melden
    assert "allesLos()" in js and "cancelAnimationFrame" in js        # Stopp/abgezogen: alles loslassen, Takt aus
    woche = (KOPIE / "familie/app/templates/woche.html").read_text(encoding="utf-8")
    tasten = woche[woche.index("var TASTEN = {"):woche.index("function tastenBauen")]
    arten = set(re.findall(r"^\s+(\w+): \[", tasten, re.M))
    assert arten and all(f'case "{a}"' in js for a in arten), arten   # jede Bildschirm-Tastenart hat eine Belegung
    namen = set(re.findall(r'\["[^"]+", "(\w+)"', tasten))
    for n in namen:
        assert re.search(r"\b" + n + r":", js), n                     # gleiche Tasten-Namen wie die Bildschirm-Tasten
    assert "PAD.start(spielPaket, hgLein)" in woche and "if (window.PAD) { PAD.stopp(); }" in woche


def test_hg_schnittstelle_und_bowling_emojis():
    hg = _statisch("hintergrund.js")
    assert "antippen, zeiger, tastenArt" in hg
    assert hg.count("let letzterTipp = 0") == 1 and "else antippen(); };" in hg   # eine gemeinsame Tipp-Bremse
    assert "SPIEL.knopf.drall_l ? -0.12" in hg                                     # Bowling L1/R1 = Kurve
    assert "if (z.emo.length >= 12) z.emo.shift();" in hg                         # Emojis begrenzt (Kiosk-Leistung)

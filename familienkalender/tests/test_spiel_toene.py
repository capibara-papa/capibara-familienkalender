"""29.11.2026: 🎵 Spiel-Töne (static/spiel_toene.js, Wunsch Papa „bei allen Spielen passende Töne – richtig schöne“).
04.12.2026: Die Sprache ist ausgebaut – Spiel-Töne haben eine eigene Seite /einstellungen/spieltoene (bereich_spieltoene.py)
und hängen nicht mehr am Modul „Stimme“.

a) Jede Kiosk-Seite bindet die Klang-Bibliothek VOR hintergrund.js ein und schreibt die Regeln als spielTonDaten in die
   Seite (an, laut, ruhe_von, ruhe_bis, ruhe); die Datei bietet alle verabredeten Klänge an.
b) Eltern schalten „🎵 Spiel-Töne“ auf /einstellungen/spieltoene aus und wieder an (spiel_toene, Standard an), auch
   Lautstärke und Ruhezeit. Ein Kind kommt nicht auf die Seite.
c) /spieltoene.json meldet dieselben Regeln (Wandbildschirm); die alte Adresse /sprache/spieltoene.json gibt es nicht mehr.
Alle berührten Einstellungen werden danach genau wiederhergestellt.
"""
import json
import re
import sqlite3
import time

import pytest

from conftest import KOPIE, A, anmelden

DB = KOPIE / "familie/daten/familie.db"
NAMEN = ("tipp", "punkt", "gross", "treffer", "autsch", "level", "ende", "rekord", "start", "wisch", "plopp", "knusper",
         "holz", "saftig", "bonk", "explosion", "laser", "schild", "welle", "bumper", "klack", "gluck")


def _zeilen():
    con = sqlite3.connect(DB, timeout=20)
    try:
        return dict(con.execute("SELECT schluessel, wert FROM einstellungen WHERE schluessel LIKE 'sprache_%' "
                                "OR schluessel = 'spiel_toene'").fetchall())
    finally:
        con.close()


def _einst(k, v):
    con = sqlite3.connect(DB, timeout=20)
    try:
        if v is None:
            con.execute("DELETE FROM einstellungen WHERE schluessel = ?", (k,))
        else:
            con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", (k, v))
        con.commit()
    finally:
        con.close()


@pytest.fixture
def sichern():
    """Sprach-Einstellungen vorher merken und danach genau so zurückschreiben (auch gelöschte/neue Zeilen)."""
    vorher = _zeilen()
    yield
    nachher = _zeilen()
    for k in set(vorher) | set(nachher):
        _einst(k, vorher.get(k))


def _eltern(leute):
    c = anmelden(leute["eltern"][0])
    with c.session_transaction() as s:
        s["pin_bis"] = time.time() + 600
    return c


def _formular(spiel_toene, laut="85", von="21:00", bis="07:00"):
    d = {"laut": laut, "ruhe_von": von, "ruhe_bis": bis}
    if spiel_toene:
        d["spiel_toene"] = "on"
    return d


def _daten(html):
    return json.loads(re.search(r'id="spielTonDaten">(.*?)</script>', html, re.S).group(1))


def test_a_eingebunden_vor_hintergrund(leute):
    s = _eltern(leute).get("/einstellungen/spieltoene").data.decode()   # Testclient = 127.0.0.1 = Kiosk → Hintergrund-Programm geladen
    i, j = s.find('<script src="/static/spiel_toene.js?v=3"></script>'), s.find('<script src="/static/hintergrund.js?v=')
    assert 0 < i < j, (i, j)
    d = _daten(s)
    assert set(d) >= {"an", "laut", "ruhe_von", "ruhe_bis", "ruhe"} and "sprache" not in d and 10 <= d["laut"] <= 100
    js = A.app.test_client().get("/static/spiel_toene.js").data.decode()
    assert "window.SPIELTON" in js and "EINST.sprache" not in js and '"/spieltoene.json"' in js and "OfflineAudioContext" in js and "MAX_STIMMEN = 12" in js
    for n in NAMEN:
        assert re.search(r"\n    %s: \{ hall:" % n, js.replace("\r\n", "\n")), n
    for n in ("schub", "summen", "puls"):
        assert re.search(r"\n    %s: function \(Kx, t\)" % n, js.replace("\r\n", "\n")), n
    hg = A.app.test_client().get("/static/hintergrund.js").data.decode()
    assert "SPIELTON.spiele(name, opt)" in hg and "function ton(id, name, opt) { if (IM_WORKER || !selbst(id)" in hg
    # keine fremden Tondateien in der Bibliothek
    assert not re.search(r"\.(mp3|wav|ogg)['\"]", js)


def test_b_schalter_eltern_und_kind(leute, sichern):
    e, k = _eltern(leute), anmelden(leute["kind"][0])
    _einst("spiel_toene", None)   # Ausgangslage „keine Zeile = an“
    seite = e.get("/einstellungen/spieltoene").data.decode()
    assert re.search(r'name="spiel_toene" checked>\s*🎵 Spiel-Töne an', seite)
    assert "Wer im Bildschirmschoner mit 🎮 selbst spielt" in seite                 # Selbsthilfe
    assert e.post("/einstellungen/spieltoene", data=_formular(False, "40", "20:30", "06:45")).status_code == 302
    z = _zeilen()
    assert z["spiel_toene"] == "0" and z["sprache_laut"] == "40" and z["sprache_ruhe_von"] == "20:30" and z["sprache_ruhe_bis"] == "06:45"
    assert re.search(r'name="spiel_toene" >', e.get("/einstellungen/spieltoene").data.decode())
    assert _daten(e.get("/einstellungen/spieltoene").data.decode())["an"] is False
    e.post("/einstellungen/spieltoene", data=_formular(True, "999", "25:00", "kaputt"))           # Unsinn: Lautstärke gekappt, Zeiten bleiben
    z = _zeilen()
    assert z["spiel_toene"] == "1" and z["sprache_laut"] == "100" and z["sprache_ruhe_von"] == "20:30" and z["sprache_ruhe_bis"] == "06:45"
    # Kind: keine Seite, Umstellen wirkt nicht
    assert k.get("/einstellungen/spieltoene").status_code == 403
    assert k.post("/einstellungen/spieltoene", data=_formular(False)).status_code == 403 and _zeilen()["spiel_toene"] == "1"
    assert A.app.test_client().get("/einstellungen/spieltoene", environ_base={"REMOTE_ADDR": "192.168.1.250"}).status_code == 302
    # Menü: Eltern sehen „🎵 Spiel-Töne“, „Sprache & Stimme“ und das Stimmen-Labor gibt es nicht mehr
    m = e.get("/einstellungen").data.decode()
    assert "/einstellungen/spieltoene" in m and "/sprache-toene" not in m and "/system/stimmen" not in m


def test_c_abfrage(sichern):
    wand = A.app.test_client()
    _einst("spiel_toene", None)                                                    # keine Zeile = an
    _einst("sprache_an", "0")                                                      # früheres Modul „Stimme“ zählt nicht mehr
    d = wand.get("/spieltoene.json").get_json()
    assert d["an"] is True and "sprache" not in d
    _einst("spiel_toene", "0")
    _einst("sprache_ruhe_von", "00:00")
    _einst("sprache_ruhe_bis", "23:59")
    d = wand.get("/spieltoene.json").get_json()
    assert d["an"] is False and d["ruhe_von"] == "00:00" and d["ruhe_bis"] == "23:59" and d["ruhe"] is True
    _einst("sprache_ruhe_bis", "00:00")                                            # von == bis → keine Ruhezeit
    assert wand.get("/spieltoene.json").get_json()["ruhe"] is False
    fremd = A.app.test_client().get("/spieltoene.json", environ_base={"REMOTE_ADDR": "192.168.1.250"})
    assert fremd.status_code in (302, 401, 403)                                    # nicht angemeldet, nicht Wand
    assert wand.get("/sprache/spieltoene.json").status_code == 404


def test_sprache_ganz_ausgebaut(leute):
    """04.12.2026 (Papa: „Sprachdienst ganz rausnehmen … LÖSCHEN“): keine Sprach-Adressen, kein sprache.js, kein Modul."""
    import sys
    regeln = [r.rule for r in A.app.url_map.iter_rules()]
    assert not [r for r in regeln if r.startswith(("/sprache", "/system/stimmen"))], regeln
    assert "bereich_sprache" not in sys.modules and "bereich_stimmen_test" not in sys.modules
    e = _eltern(leute)
    for pfad in ("/woche", "/einstellungen/spieltoene"):
        s = e.get(pfad, follow_redirects=True).data.decode()
        assert "sprache.js" not in s and "SPRACHE" not in s and "data-spr-" not in s, pfad
    assert "/einstellungen/sprache" in e.get("/einstellungen").data.decode()   # Alexa & Lautsprecher bleibt


def test_bildrate_nur_bei_echtem_spieler():
    """29.11.2026 (Papa „j“ zu flüssigerem Selbstspielen): 60 Bilder/s nur, wenn ein Mensch per 🎮 übernimmt
    (spielLos → HG.spielen(..., true)); „Sterne zum Anfassen“ im Schoner bleibt sparsam; eigene Bremse auf 30."""
    js = A.app.test_client().get("/static/hintergrund.js").data.decode()
    assert "const turbo = () => !umg && SPIEL.echt && SPIEL.id === id;" in js
    assert "turbo() ? (turboBremse ? 30 : 60)" in js and "fps < 42" in js and "turboWaechter(jetzt)" in js
    assert "echt: !!echt" in js and "SPIEL.echt = false" in js
    w = (KOPIE / "familie/app/templates/woche.html").read_text(encoding="utf-8")
    assert w.count("HG.spielen(hgLein, spielPaket, true)") == 1
    assert w.count("HG.spielen(hgLein, paket)") == 2   # Anfassen ohne „echt“


def test_steuerung_kreuz_und_joystick():
    """30.11.2026 (Papa): Pfeile wie auf der Tastatur (▲ über ▼, darunter ◀ ▼ ▶) und Joystick „wo man tippt, erscheint ein
    Kreis; ziehen = Richtung“ – nur bei echtem Spiel mit Pfeil-Tasten, wirkt wie die Bildschirm-Pfeile (taste())."""
    js = A.app.test_client().get("/static/hintergrund.js").data.decode()
    assert 'const STICK = !!echt && TASTEN_ART[id] === "pfeile"' in js
    assert "if (d < 16) { stickRichtung(null); return; }" in js and "ax > ay * 1.5" in js            # Totzone + Achsen-Hysterese
    assert "if (stick) return;   // zweiter Finger" in js and 'addEventListener("lostpointercapture", auf)' in js
    assert "stickLos(); if (ringEl) ringEl.remove();" in js                                              # Spielende lässt los
    assert "Finger auflegen und ziehen (Joystick)" in js
    w = (KOPIE / "familie/app/templates/woche.html").read_text(encoding="utf-8")
    assert '"st-gruppe kreuz"' in w and 'b.setAttribute("data-t", t[1])' in w
    assert 'art === "pfeile" ? "ecke"' in w and "#spielTasten.ecke { left: auto; right: 8px;" in w          # Gate 2: Ecke statt Mitte
    assert "w * (ich ? 0.76 : 1) / F.B" in js and "klemm(oy * 0.42, 12, s * 0.7)" in js                      # Feld frei, Kopf gedeckelt
    assert '.kreuz button[data-t="o"] { grid-column: 2; grid-row: 1; }' in w and '.kreuz button[data-t="u"] { grid-column: 2; grid-row: 2; }' in w

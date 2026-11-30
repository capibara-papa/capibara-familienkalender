"""29.11.2026: 🎵 Spiel-Töne (static/spiel_toene.js, Wunsch Papa „bei allen Spielen passende Töne – richtig schöne“).

a) Jede Kiosk-Seite bindet die Klang-Bibliothek VOR hintergrund.js ein (?v=1 / ?v=Zahl) und schreibt die Regeln als
   spielTonDaten in die Seite (an, sprache, laut, ruhe_von, ruhe_bis); die Datei bietet alle verabredeten Klänge an.
b) Eltern schalten „🎵 Spiel-Töne“ auf /sprache-toene aus und wieder an (Einstellung spiel_toene, Standard an);
   die Seite zeigt den Schalter mit Hilfe-Text. Ein Kind sieht den Schalter nicht und kann ihn nicht umstellen.
c) /sprache/spieltoene.json meldet dieselben Regeln (Wandbildschirm), gekoppelt an Modul „Stimme“ (sprache_an).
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


def _formular(spiel_toene):
    """Eltern-Formular wie es die Seite schickt – alle Schalter an, nur Spiel-Töne nach Wunsch."""
    import bereich_sprache as SP
    d = {"an": "on", "laut": "85", "ruhe_von": "21:00", "ruhe_bis": "07:00"}
    d.update({k: "on" for k, _, _ in SP.ANLAESSE})
    if spiel_toene:
        d["spiel_toene"] = "on"
    return d


def _daten(html):
    return json.loads(re.search(r'id="spielTonDaten">(.*?)</script>', html, re.S).group(1))


def test_a_eingebunden_vor_hintergrund(leute):
    s = _eltern(leute).get("/sprache-toene").data.decode()   # Testclient = 127.0.0.1 = Kiosk → Hintergrund-Programm geladen
    i, j = s.find('<script src="/static/spiel_toene.js?v=1"></script>'), s.find('<script src="/static/hintergrund.js?v=')
    assert 0 < i < j, (i, j)
    d = _daten(s)
    assert set(d) >= {"an", "sprache", "laut", "ruhe_von", "ruhe_bis", "ruhe"} and 10 <= d["laut"] <= 100
    js = A.app.test_client().get("/static/spiel_toene.js").data.decode()
    assert "window.SPIELTON" in js and "OfflineAudioContext" in js and "MAX_STIMMEN = 12" in js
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
    _einst("spiel_toene", None)   # Ausgangslage „keine Zeile = an“ (ältere Tests speichern die Seite ohne diesen Haken)
    seite = e.get("/sprache-toene").data.decode()
    i = seite.find('name="spiel_toene"')
    assert re.search(r'name="spiel_toene" checked>\s*🎵 Spiel-Töne', seite) and "Klänge beim Selbstspielen" in seite, seite[i - 120:i + 200]
    assert "🎵 Spiel-Töne: Wer im Bildschirmschoner" in seite                      # Selbsthilfe
    assert e.post("/sprache-toene", data=_formular(False)).status_code == 302
    assert _zeilen()["spiel_toene"] == "0"
    assert re.search(r'name="spiel_toene" >', e.get("/sprache-toene").data.decode())
    assert _daten(e.get("/sprache-toene").data.decode())["an"] is False
    # Kind: kein Schalter, Umstellen wirkt nicht
    ks = k.get("/sprache-toene").data.decode()
    assert 'name="spiel_toene"' not in ks
    k.post("/sprache-toene", data={"spiel_toene": "on", "an": "on"})
    assert _zeilen()["spiel_toene"] == "0"
    assert e.post("/sprache-toene", data=_formular(True)).status_code == 302
    assert _zeilen()["spiel_toene"] == "1" and _daten(e.get("/sprache-toene").data.decode())["an"] is True


def test_c_abfrage_und_kopplung_an_stimme(sichern):
    wand = A.app.test_client()
    _einst("spiel_toene", None)                                                    # keine Zeile = an
    _einst("sprache_an", "1")
    d = wand.get("/sprache/spieltoene.json").get_json()
    assert d["an"] is True and d["sprache"] is True
    _einst("sprache_an", "0")                                                      # Modul „Stimme“ aus → Töne aus
    _einst("sprache_ruhe_von", "00:00")
    _einst("sprache_ruhe_bis", "23:59")
    d = wand.get("/sprache/spieltoene.json").get_json()
    assert d["sprache"] is False and d["ruhe_von"] == "00:00" and d["ruhe_bis"] == "23:59" and d["ruhe"] is True
    fremd = A.app.test_client().get("/sprache/spieltoene.json", environ_base={"REMOTE_ADDR": "192.168.1.250"})
    assert fremd.status_code in (302, 401, 403)                                    # nicht angemeldet, nicht Wand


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

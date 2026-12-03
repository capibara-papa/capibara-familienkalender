"""29.11.2026: 🦔 Keks-Igel (Wunsch Papa „Labyrinth mit Keksen zum Selberspielen – richtig schön, nix billo“).

a) Das Spiel steht als „Keks-Igel“ in der Liste, ist spielbar (Pfeile, 3 Leben), im Sicherheitsnetz und fein gezeichnet.
b) Drei eigene Gärten, jeder spiegelgleich, alle Wege erreichbar, keine Sackgassen, Durchschlupf am Rand, Nest mit Tor.
c) Klänge über SPIELTON: knusper, gross, bonk, autsch, level, summen, eigene Melodie (SPIELTON.note).
d) Die Bestenliste nimmt Punkte für spiel_keksigel an (und räumt danach auf).
"""
import re
import sqlite3

from conftest import KOPIE, A


def _js():
    return A.app.test_client().get("/static/hintergrund.js").data.decode()


def test_a_eintrag_und_einbau():
    js = _js()
    assert "MALER.spiel_keksigel = function" in js and '["spiel_keksigel", "Keks-Igel", "🎮 Spiele"]' in js
    assert 'spiel_keksigel: "pfeile"' in js and '"spiel_leuchtbikes", "spiel_keksigel"];' in js          # Pfeile + 3 Leben
    assert '"spiel_leuchtbikes", "spiel_keksigel"].forEach' in js                                        # Sicherheitsnetz
    assert js.count('"spiel_keksigel"') >= 4 and 'selbst("spiel_keksigel")' in js
    assert 'PFEIL = { ArrowLeft: "l"' in js and 'removeEventListener("keydown", tAb)' in js               # Pfeiltasten
    # eigenes Spiel, kein Nachbau: keine fremden Namen
    for verboten in ("Blinky", "Pinky", "Inky", "Clyde", "Pac", "waka"):
        assert verboten not in js[js.find("// ================= 29.11.2026 (Wunsch Papa „Labyrinth"):js.find("// Sicherheitsnetz (24.11.2026")], verboten


def _gaerten(js):
    teil = js[js.find("const KI_GAERTEN = ["):js.find("const KI_R = ")]
    return [re.findall(r'"([#.oSNG<]{14})"', g) for g in teil.split("halb: [")[1:]]


def test_b_gaerten_spielbar():
    gaerten = _gaerten(_js())
    assert len(gaerten) >= 3
    for halb in gaerten:
        zeilen = [r + r[:13][::-1] for r in halb]
        H, B = len(zeilen), len(zeilen[0])
        assert (B, H) == (27, 15) and all(r == r[::-1] for r in zeilen)                                   # spiegelgleich
        frei = lambda x, y: 0 <= y < H and zeilen[y][x % B] not in "#NG"
        start = next((x, y) for y in range(H) for x in range(B) if zeilen[y][x] == "S")
        tunnel = [y for y in range(H) if zeilen[y][0] == "<"]
        assert tunnel and all(zeilen[y][-1] == "<" for y in tunnel)                                       # Durchschlupf
        assert sum(r.count("N") for r in zeilen) == 3 and sum(r.count("G") for r in zeilen) == 1
        def nachbarn(x, y):
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, ny = x + dx, y + dy
                if (nx < 0 or nx >= B) and y not in tunnel:
                    continue
                if frei(nx, ny):
                    yield nx % B, ny
        gesehen, offen = {start}, [start]
        while offen:
            for n in nachbarn(*offen.pop()):
                if n not in gesehen:
                    gesehen.add(n); offen.append(n)
        wege = {(x, y) for y in range(H) for x in range(B) if frei(x, y)}
        assert gesehen == wege                                                                            # alles erreichbar
        assert all(len(list(nachbarn(x, y))) >= 2 for x, y in wege)                                       # keine Sackgasse
        assert sum(r.count(".") for r in zeilen) > 150 and sum(r.count("o") for r in zeilen) == 4


def test_c_klaenge():
    js = _js()
    for k in ('"knusper", { variante:', 'punkte(50, "gross"', '"bonk"', 'spielLeben("spiel_keksigel", "autsch")',
              'punkte(250, "level"', 'dauerTon("spiel_keksigel", "summen"', "SPIELTON.note(hz"):
        assert k in js, k
    assert 'spielPunkt("spiel_keksigel", n, klang, opt)' in js
    t = A.app.test_client().get("/static/spiel_toene.js").data.decode()
    assert all(f"{n}:" in t for n in ("knusper", "gross", "bonk", "autsch", "level", "summen"))


def test_d_bestenliste_nimmt_keksigel(leute):
    c = A.app.test_client()                                                  # Testclient = Wandbildschirm (localhost)
    papa = leute["eltern"][0]["id"]
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db", timeout=20)
    try:
        vorher = {r[0] for r in con.execute("SELECT id FROM spiel_punkte WHERE spiel = 'spiel_keksigel'")} if con.execute(
            "SELECT 1 FROM sqlite_master WHERE name = 'spiel_punkte'").fetchone() else set()
        d = c.post("/spiele/punkte", json={"spiel": "spiel_keksigel", "person_id": papa, "punkte": 1234}).get_json()
        assert d["ok"] and any(z["punkte"] >= 1234 for z in d["liste"])
    finally:
        neu = [r[0] for r in con.execute("SELECT id FROM spiel_punkte WHERE spiel = 'spiel_keksigel'") if r[0] not in vorher]
        con.executemany("DELETE FROM spiel_punkte WHERE id = ?", [(i,) for i in neu]); con.commit(); con.close()


def test_e_automaten_spielprinzip():
    """30.11.2026 (Papa „j“ zum Ausbau): Rückzug/Jagd-Takt mit Ecken, Punktekette 200–1600, Bonusfrüchte je Garten,
    „Eile“ des Flitzers (nie schneller als der Igel), Zwischenszene nach jedem dritten Garten (Tipp überspringt)."""
    js = _js()
    assert "const KI_TAKT = [7, 20, 7, 20, 5, 20, 5];" in js and "n >= KI_TAKT.length ? Infinity" in js
    assert "[[F.B + 1, -2], [-2, -2], [-2, F.H + 1], [F.B + 1, F.H + 1]]" in js                     # eine Ecke je Wespe
    assert "z.taktNr = 0; z.taktUhr = 0;" in js                                                         # nach Autsch von vorn
    assert "if (wp.zustand === \"jagd\" && !wp.angst) kiUmkehr(F, wp)" in js                           # Wechsel = Umkehr
    assert "Math.min(1600, 200 * 2 ** (z.kombo - 1))" in js
    assert 'const KI_FRUECHTE = ["Erdbeere", "Pflaume", "Birne"];' in js and "[100, 300, 500, 700, 1000, 2000, 3000, 5000]" in js
    assert "(z.biss === 70 || z.biss === 170) && z.fruchtMarke < z.biss" in js and 'kiFruchtWert(L), "saftig"' in js
    assert "Math.min(0.97 * igelV, v * (z.rest <= 10 ? 1.15 : 1.08))" in js                           # Eile: nie schneller als der Igel
    assert "if (z.frucht && m > 4)" in js                                                               # Vorführung: Frucht nur ohne Gefahr
    assert 'if (L % 3 === 0) { z.phase = "pause";' in js and 'pauseWar' not in js and 'z.phase === "pause"' in js and "function kiZwischen(" in js
    assert "SPIEL.tipp !== z.pauseTipp" in js
    t = A.app.test_client().get("/static/spiel_toene.js").data.decode()
    assert "saftig:" in t

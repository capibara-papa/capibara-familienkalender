"""30.11.2026: sparsamer Bildschirmschoner (Wunsch Papa „im Schoner immer einen, der das System nicht belastet –
auch gut gegen Stromverbrauch – und automatisch wechseln … es sei denn, ich schalte Fotos ein“; NUC6 lief auf 90 °C).

a) hintergrund.js führt eine feste Liste LEICHT (gemessen, Last < 8) und gibt sie als HG.leicht heraus;
   alle Kennungen gibt es wirklich (PAKETE), die schweren (Matrix, Zauberwald, Keks-Igel …) sind nicht dabei.
b) woche.html: der automatische Wechsel nimmt nur leichte Szenen (auch zwischen Fotos), eine gespeicherte feste Wahl
   gilt nur, wenn sie leicht ist; jede leere Liste fällt auf Schwarz mit Uhr zurück (Schoner, Monitor aus, Nacht greifen).
c) 🎮 ist immer da: bei nicht spielbarer Szene erst „Was spielst du?“ (data-spiel), dann „Wer spielt?“ (werSpieltFragen);
   der Ausblend-Zeitgeber stoppt das neu gewählte Spiel nicht; nach dem Spiel geht es mit einer leichten Szene weiter.
Nur Quelltext-Prüfungen – die Abläufe im Browser prüft die Playwright-Probe.
"""
import re

from conftest import KOPIE, A

ERWARTET = {"retro_fuchs", "retro_kloetzchen", "retro_burg", "spiel_leuchtbikes", "retro_snake", "spiel_lander",
            "ruhe_planeten", "cyber_blau", "spiel_flipper", "weltraum_galaxy", "retro_abwehr", "retro_mauer",
            "spiel_sudoku", "spiel_kisten", "spiel_turm", "retro_cowboy", "spiel_vier", "spiel_schleuder",
            "spiel_schiffe", "spiel_echo", "spiel_wasser", "ruhe_schwarm", "natur_aquarium", "ruhe_bonsai",
            "spiel_maulwurf"}


def _js():
    r = A.app.test_client().get("/static/hintergrund.js")
    assert r.status_code == 200
    return r.data.decode("utf-8")


def _woche():
    return (KOPIE / "familie/app/templates/woche.html").read_text(encoding="utf-8")


def _liste(js, name, ende):
    i = js.index("const " + name + " = [")
    return js[i:js.index(ende, i)]


def test_leicht_liste_gemessen_und_vorhanden():
    js = _js()
    leicht = re.findall(r'"([a-z0-9_]+)"', _liste(js, "LEICHT", "];"))
    pakete = set(re.findall(r'\["([a-z0-9_]+)",', _liste(js, "PAKETE", "].map(")))
    assert len(leicht) == len(set(leicht)) == 25 and set(leicht) == ERWARTET
    assert set(leicht) <= pakete, set(leicht) - pakete                 # jede Kennung gibt es wirklich
    for schwer in ("matrix_original", "matrix_dezent", "matrix_futur", "matrix_blau", "ruhe_zauberwald",
                   "spiel_keksigel", "ruhe_sternbilder", "spiel_elfmeter"):
        assert schwer not in leicht and schwer in pakete, schwer       # schwere bleiben wählbar, aber nicht im Wechsel
    assert "leicht: LEICHT" in js and "window.HG = {" in js            # Export für den Schoner


def test_schoner_pool_nur_leicht_und_rueckfall():
    w = _woche()
    assert "var istLeicht = function (id) { return (HG.leicht || []).indexOf(id) >= 0; };" in w
    assert "return id && istLeicht(id) && " in w and "!istSpiel(id)" in w and "aus.indexOf(id) < 0" in w
    assert "var fest = b.hg_paket && istLeicht(b.hg_paket) && !istSpiel(b.hg_paket) ? b.hg_paket : \"\";" in w
    assert "d.hgAuswahl = fest;" in w and "d.hgAuswahl = b.hg_paket" not in w          # feste Wahl nur, wenn leicht
    assert 'if (!(d.fotos || []).length) { d.fotos = [{ hg: "farbe_000000" }]; }' in w   # jede leere Liste → Schwarz + Uhr
    assert "d.szenenAus = !!b.szenen_aus;" in w


def test_spielknopf_und_spielauswahl():
    w = _woche()
    assert "function spieleZurWahl()" in w and 'x.name.localeCompare(y.name, "de")' in w and "if (hgd.spiele_aus) { return []; }" in w
    assert "!(cfg && cfg.szenenAus) && spieleZurWahl().length > 0" in w                # 🎮 immer, außer Spiele/Szenen aus
    assert "Was spielst du?" in w and 'b.setAttribute("data-spiel", s.id)' in w
    assert "if (szeneSpielbar()) { werSpieltFragen(); } else { spielAuswahlZeigen(); }" in w
    assert "function werSpieltFragen()" in w and "Wer spielt?" in w
    # Auflage 1: während der Auswahl Merker + Zeit, sonst wechselt die Szene weiter
    i = w.index("function spielAuswahlZeigen()")
    assert "window.__spielLaeuft = true; werSeit = Date.now();" in w[i:i + 600]
    j = w.index("function spielGewaehlt(paket)")
    teil = w[j:w.index("function werSpieltFragen()")]
    assert "hgZeigen(paket)" in teil and "hgBleibt = 3;" in teil and "requestAnimationFrame(bereit)" in teil
    assert 'hgLein.style.opacity === "1") { werSpieltFragen(); return; }' in teil
    # Auflage 2: alter Ausblend-Zeitgeber stoppt nichts Neues
    assert "hgGen++;" in w and "if (gen === hgGen && l.style.opacity === \"0\" && l._stopp)" in w
    # Auflage 3: nach dem Spiel sofort weiter, wenn die Szene nicht leicht war; ⏻ stößt nichts mehr an
    assert "function nachSpielLeicht(schonerAus)" in w and "hgBleibt = 0; zeigen();" in w
    assert "window.__spielStopp = function () { spielBeenden(false, true); };" in w


def test_wahlfeld_leichte_szenen_und_spiele():
    w = _woche()
    i = w.index('knopf.addEventListener("click"', w.index("schonerWahlFeld\"), knopf"))
    teil = w[i:i + 2500]
    assert "ohneSpiele ? [false] : [false, true]" in teil and "spieleZurWahl().forEach" in teil
    assert 'b.setAttribute("data-spiel", s.id)' in teil and "leicht.indexOf(id) < 0" in teil
    assert 'var sp = e.target.closest("button[data-spiel]");' in w
    assert 'spielGewaehlt(sp.getAttribute("data-spiel"))' in w                       # Spiel startet, nichts gespeichert


def test_aus_und_nacht_halten_die_szene_an():
    """30.11.2026 (Gate 2 Schoner): ⏻ und Nacht-Uhr halten die Schoner-Szene an (vorher rechnete sie unsichtbar weiter)."""
    w = (KOPIE / "familie/app/templates/woche.html").read_text(encoding="utf-8")
    assert "if (hl && hl._stopp) { hl._stopp(); hl._stopp = null; hl._paket = null;" in w
    assert "if (an && sh && sh._stopp && !window.__spielLaeuft) { sh._stopp();" in w
    assert 'if (document.documentElement.classList.contains("nacht-an")) { return; }' in w
    assert "window.__spielLaeuft = false; nachSpielLeicht(false); }" in w


def test_kein_neuladen_mitten_im_spiel():
    """30.11.2026 (Papa: „Bowling kann man nicht spielen“): der Schoner-Neulade-Takt wartet, solange ein Spiel läuft."""
    sw = A.app.test_client().get("/static/seitenwechsel.js").data.decode("utf-8")
    takt = sw[sw.index("var schonerSeit = 0;"):sw.index("location.replace(location.pathname")]
    assert "if (window.__spielLaeuft) { schonerSeit = 0; return; }" in takt

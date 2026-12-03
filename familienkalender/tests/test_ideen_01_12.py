"""01.12.2026: Ideen für Claude #10, #12, #16, #17.

#16 Menü bleibt offen: PIN-Abfrage vor System-Seiten (/pin?weiter=…) und Rucksack/Vorschläge aus dem Menü (?menue=1).
#12 schwarzer Balken auch zwischen „Meine Einstellungen“ und „Allgemein“.
#10 Essensplan: jeder Wochentag eigene helle Farbe, gleicher Abstand (heute rutscht nicht mehr).
#17 Essens-Name links am Tag: ganzer Name + Laufschrift nur wenn zu lang (transform, pausiert im Schoner/Turbo).
"""
from conftest import A, _pin, anmelden


def _seite(c, pfad):
    return c.get(pfad).get_data(as_text=True)


def test_menue_bleibt_offen_bei_pin_und_menue_links(leute):
    c = anmelden(leute["eltern"][0])
    pin = _seite(c, "/pin?weiter=/system/radar")
    assert 'id="einstUnter"' in pin and "einst-panel fest offen" in pin          # Menü bleibt offen, Radar ist markiert
    assert _seite(c, "/pin?weiter=//boese.example/x").count('id="einstUnter"') == 0   # fremde Ziele zählen nie
    menue = _seite(c, "/woche")
    assert 'href="/vorschlaege?menue=1"' in menue and 'href="/schule?menue=1"' in menue
    assert "einst-panel fest offen" in _seite(c, "/vorschlaege?menue=1")
    assert "einst-panel fest offen" not in _seite(c, "/vorschlaege")              # über den Kreis: breit wie bisher
    assert "einst-panel fest offen" not in _seite(c, "/schule")


def test_schwarzer_balken_vor_allgemein_und_vor_system(leute):
    s = _seite(anmelden(leute["eltern"][0]), "/woche")
    panel = s[s.index('id="einstPanel"'):]
    assert panel.count('class="en-schwarz"') == 2
    assert panel.index('class="en-schwarz"') < panel.index("🏠 Allgemein")


def test_essensplan_alle_tage_gleich_eingerueckt(leute):
    s = _seite(anmelden(leute["eltern"][0]), "/essen")
    assert "es-tag wt-" in s and ".es-tag.heute { border-left-color" in s
    assert "padding: 8px 10px; margin: 6px 0" in s


def test_essen_name_laeuft_nur_wenn_zu_lang(leute):
    s = _seite(anmelden(leute["eltern"][0]), "/woche")
    assert "@keyframes essenLauf" in s and "animation-play-state: paused" in s
    assert 'querySelectorAll(".sk-datum .essen-unter")' in s


def test_begruessung_nur_hallo(leute, monkeypatch):
    """01.12.2026 (Papa: „lass ihn nur Hallo du sagen, nicht was ansteht“)."""
    import bereich_sprache as sp
    werte = {"sprache_begruessung_lustig": "0"}
    monkeypatch.setattr(sp, "_einst", lambda k, std="": werte.get(k, std))
    assert {sp.text_begruessung(s, "Lena") for s in ("riese", "schwarm", "butler", "pixel")} == {"Hallo Lena!"}
    werte["sprache_begruessung_lustig"] = "1"
    assert sp.text_begruessung("riese", "Lena") != "Hallo Lena!"
    c = _pin(anmelden(leute["eltern"][0]))
    assert 'name="begruessung_lustig"' in c.get("/sprache-toene").get_data(as_text=True)


def test_lange_menuewoerter_brechen_um_und_bleiben_suchbar(leute):
    """01.12.2026 (Idee #9, Foto vom Wandmonitor: „Sicherung & Wiederherstellu…“ abgeschnitten – DejaVu ist breiter)."""
    s = _seite(anmelden(leute["eltern"][0]), "/woche")
    assert "Wieder­herstellung" in s and "overflow-wrap: anywhere" in s
    index = s[s.index('id="epIndex"'):]
    index = index[:index.index("</script>")]
    assert "­" not in index and "\u00ad" not in index and "Wiederherstellung" in index   # Suche findet das ganze Wort

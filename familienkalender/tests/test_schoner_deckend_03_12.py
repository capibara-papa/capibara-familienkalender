"""03.12.2026 (Papa: „im Bildschirmschoner sind noch Hinweise transparent … Leistungsersparnis“): Hinweise im Schoner
und an der Wand deckend, kein Weichzeichner (backdrop-filter) mehr – der kostet bei jedem Bildwechsel Grafikleistung."""
from conftest import A, anmelden


def test_kein_weichzeichner_an_der_wand(leute):
    w = anmelden(leute["eltern"][0]).get("/woche").get_data(as_text=True)
    assert "backdrop-filter: blur" not in w and "backdrop-filter:blur" not in w
    assert ".sa-band { height: 38px; border-radius: 19px; overflow: hidden; background: #000;" in w
    assert "max-width: 34vw; background: #000;" in w                      # „Als Nächstes“
    js = A.app.test_client().get("/static/spieler.js").get_data(as_text=True)
    assert "backdrop-filter" not in js and "spieler.js?v=5" in w

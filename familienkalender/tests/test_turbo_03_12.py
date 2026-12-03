"""03.12.2026 (Papa: „ich konnte den Turbo-Modus nicht aktivieren“): Wunsch-Zustand statt blindem Umschalten."""
from conftest import A, anmelden


def test_turbo_wunsch_zustand(leute):
    e = anmelden(leute["eltern"][0])
    alt = A.turbo_an()
    try:
        e.post("/turbo", data={"an": "0"}, headers={"X-Turbo": "1"})
        assert A.turbo_an() is False
        for _ in range(3):                                   # dreimal „an“ getippt → bleibt an
            assert e.post("/turbo", data={"an": "1"}, headers={"X-Turbo": "1"}).status_code in (204, 302)
            assert A.turbo_an() is True
        e.post("/turbo")                                     # alter Weg ohne Wunsch: umschalten
        assert A.turbo_an() is False
        s = e.get("/woche").get_data(as_text=True)
        assert "window.turboUmschalten = turboUmschalten" in s
    finally:
        e.post("/turbo", data={"an": "1" if alt else "0"})

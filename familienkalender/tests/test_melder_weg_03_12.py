"""03.12.2026 (Papa „j“): nicht erreichbarer Bewegungsmelder darf den Wandbildschirm nicht ausschalten."""
import sys
from datetime import datetime, timedelta

from conftest import A, anmelden


def test_melder_nicht_erreichbar(leute):
    wb = sys.modules["bereich_wandbildschirm"]
    papa = anmelden(leute["eltern"][0])
    alt = wb._ha_lesen
    zustand = {"s": "unavailable"}
    alt_vor = (datetime.now().astimezone() - timedelta(hours=12)).isoformat()
    wb._ha_lesen = lambda pfad: ([{"entity_id": "binary_sensor.melder_kueche", "state": zustand["s"],
                                   "attributes": {"device_class": "motion", "friendly_name": "Melder Küche"}}]
                                 if pfad == "/api/states" else {"state": zustand["s"], "last_changed": alt_vor})
    try:
        papa.post("/wandbildschirm/bewegungsmelder", data={"an": "1", "sensor": "binary_sensor.melder_kueche", "minuten": "5"})
        wand = A.app.test_client()
        for s in ("unavailable", "unknown"):
            zustand["s"] = s
            wb._BEWEGUNG_PUFFER.update(zeit=0, daten=None)
            d = wand.get("/wandbildschirm/bewegung.json").get_json()
            assert "fehler" in d and "bewegung" not in d, d          # Kiosk ignoriert „fehler“ → schaltet nichts aus
        zustand["s"] = "unavailable"
        assert "gerade nicht erreichbar" in papa.get("/wandbildschirm").get_data(as_text=True)
        zustand["s"] = "off"                                          # funkt wieder → normal: Ruhe seit 12 h
        wb._BEWEGUNG_PUFFER.update(zeit=0, daten=None)
        d = wand.get("/wandbildschirm/bewegung.json").get_json()
        assert d["bewegung"] is False and d["seit"] > 40000
        assert "gerade nicht erreichbar" not in papa.get("/wandbildschirm").get_data(as_text=True)
    finally:
        wb._ha_lesen = alt
        wb._BEWEGUNG_PUFFER.update(zeit=0, daten=None)
        papa.post("/wandbildschirm/bewegungsmelder", data={"sensor": "", "minuten": "5"})

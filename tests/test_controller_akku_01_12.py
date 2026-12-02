"""01.12.2026: Akkustand des Controllers (Papa: „der Controller geht nach ein, zwei Runden aus – Akkustand anzeigen“)."""
from conftest import A, anmelden


def test_akku_lesen(tmp_path):
    import bereich_controller as BC
    d = tmp_path / "ps-controller-battery-aa:bb:cc:dd:ee:ff"; d.mkdir()
    (d / "capacity").write_text("35\n"); (d / "status").write_text("Discharging\n")
    (tmp_path / "AC").mkdir(); (tmp_path / "AC" / "capacity").write_text("100")
    assert BC.controller_akku(str(tmp_path)) == [{"name": d.name, "prozent": 35, "laedt": False}]
    (d / "status").write_text("Charging"); assert BC.controller_akku(str(tmp_path))[0]["laedt"] is True
    assert BC.controller_akku(str(tmp_path / "gibtsnicht")) == []


def test_akku_route_und_leiste(leute, monkeypatch):
    import bereich_controller as BC
    monkeypatch.setattr(BC, "controller_akku", lambda ordner=None: [{"name": "x", "prozent": 12, "laedt": False}])
    d = A.app.test_client().get("/system/controller/akku.json").get_json()
    assert d["ok"] and d["akkus"][0]["prozent"] == 12
    w = anmelden(leute["eltern"][0]).get("/woche").get_data(as_text=True)
    assert "/system/controller/akku.json" in w and 'data-f="akkuBox"' in w

"""02.12.2026: Controller nach N Minuten ohne Benutzung ausschalten (Papa: „nach 5 min nichts tun ausschalten lassen“)."""
from conftest import A, _pin, anmelden


def test_geraete_nur_hauptgeraet(tmp_path):
    import controller_schlaf as CS
    for nr, name in ((15, "Wireless Controller"), (16, "Wireless Controller Motion Sensors"), (17, "Wireless Controller Touchpad"), (3, "ILITEK Touch")):
        d = tmp_path / f"event{nr}" / "device"; d.mkdir(parents=True)
        (d / "name").write_text(name + "\n"); (d / "uniq").write_text("aa:bb:cc:dd:ee:ff\n" if nr != 3 else "\n")
    assert CS.controller_geraete(str(tmp_path)) == {"/dev/input/event15": "AA:BB:CC:DD:EE:FF"}


def test_benutzung_zittern_zaehlt_nicht():
    import controller_schlaf as CS
    b = CS.Benutzung()
    b.ereignis("g", CS.EV_ABS, 0, 128, 0)            # erster Wert = Ausgangslage
    assert b.ruhig_seit("g", 10) == 0                # neu gesehen → ab jetzt
    b.ereignis("g", CS.EV_ABS, 0, 133, 200)          # Zittern
    assert b.ruhig_seit("g", 300) == 290
    b.ereignis("g", CS.EV_ABS, 0, 200, 300)          # deutliche Bewegung
    assert b.ruhig_seit("g", 301) == 1
    b.ereignis("g", CS.EV_ABS, 16, 0, 400); b.ereignis("g", CS.EV_ABS, 16, 1, 500)   # Steuerkreuz-Achse
    assert b.ruhig_seit("g", 500) == 0
    b.ereignis("g", CS.EV_KEY, 304, 1, 900)
    assert b.ruhig_seit("g", 900) == 0


def test_einstellung_seite(leute):
    e = _pin(anmelden(leute["eltern"][0]))   # System-Seiten brauchen die zweite PIN
    assert e.post("/system/controller", data={"aus_min": "10"}).status_code == 302
    import controller_schlaf as CS
    assert CS.minuten_einstellung() == 10
    s = e.get("/system/controller").get_data(as_text=True)
    assert '<option value="10" selected>10 Min. ohne Benutzung</option>' in s and ">nie</option>" in s
    e.post("/system/controller", data={"aus_min": "7"})          # ungültig → bleibt
    assert CS.minuten_einstellung() == 10
    e.post("/system/controller", data={"aus_min": "5"})
    assert CS.minuten_einstellung() == 5

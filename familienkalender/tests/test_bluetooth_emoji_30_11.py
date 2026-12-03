"""30.11.2026: 🔗 Controller per Bluetooth koppeln (bluetooth_koppeln.py, nachgestelltes bluetoothctl) und
😀 Emoji-Auswahl wie beim iPhone (static/emoji_daten.js + waehler.js).
"""
import json
import re
import subprocess

import pytest

from conftest import A, _pin, anmelden

import bluetooth_koppeln as BT

DS4 = "AA:BB:CC:DD:EE:01"
ALT = "AA:BB:CC:DD:EE:02"


class FalschesBT:
    """Spielt bluetoothctl nach: merkt sich alle Befehle, Antworten je nach Lage."""
    def __init__(self, gefunden=True, pair="Pairing successful", verbunden=True, gekoppelt=(), power="succeeded"):
        self.befehle, self.gefunden, self.pair, self.verbunden, self.gekoppelt, self.power = [], gefunden, pair, verbunden, list(gekoppelt), power

    def __call__(self, args, capture_output=True, text=True, timeout=None):
        assert isinstance(args, list) and args[0] == "bluetoothctl"   # nie über eine Shell
        a = args[1:]
        self.befehle.append(" ".join(a))
        aus = ""
        if a == ["power", "on"]:
            aus = "Changing power on " + self.power
        elif a == ["devices", "Paired"]:
            aus = "".join(f"Device {m} Wireless Controller\n" for m in self.gekoppelt)
        elif a == ["devices"]:
            aus = "".join(f"Device {m} Wireless Controller\n" for m in self.gekoppelt) + \
                  (f"Device {DS4} Wireless Controller\n" if self.gefunden else "") + "Device 11:22:33:44:55:66 Kopfhoerer\n"
        elif a[:1] == ["--timeout"]:
            aus = "\x1b[0;92mNEW\x1b[0m Device ..."
        elif "pair" in a:
            aus = self.pair
        elif a[:1] == ["info"]:
            aus = "Connected: yes" if self.verbunden or a[1] in self.gekoppelt else "Connected: no"
        elif a[:1] == ["remove"]:
            aus = "Device has been removed"
        return subprocess.CompletedProcess(args, 0, aus, "")


@pytest.fixture
def bt(monkeypatch, tmp_path):
    monkeypatch.setenv("FAMILIE_BT_SPERRE", str(tmp_path / "bt.lock"))

    def setzen(**k):
        f = FalschesBT(**k)
        monkeypatch.setattr(BT.subprocess, "run", f)
        return f
    return setzen


def test_koppeln_erfolg_und_aufraeumen(bt):
    f = bt()
    ok, text = BT.koppeln()
    assert ok and "verbunden" in text
    assert f"--agent NoInputNoOutput pair {DS4}" in f.befehle and f"trust {DS4}" in f.befehle
    assert f.befehle[-2:] == ["scan off", "pairable off"]          # nie koppelbar zurücklassen


def test_koppeln_bereits_gekoppelt_und_nichts_gefunden(bt):
    f = bt(gefunden=False, gekoppelt=[ALT])
    ok, text = BT.koppeln()
    assert not ok and "Share" in text                              # alter Controller wird NICHT „wiedergefunden“
    assert not any(b.startswith("--agent") for b in f.befehle) and f.befehle[-1] == "pairable off"
    f = bt(pair="Failed to pair: org.bluez.Error.AlreadyExists")
    assert BT.koppeln()[0]


def test_koppeln_abgelehnt_gesperrt_zeitueberschreitung(bt, monkeypatch):
    bt(pair="Failed to pair: org.bluez.Error.AuthenticationFailed")
    assert BT.koppeln()[0] is False
    bt(power="failed")
    ok, text = BT.koppeln()
    assert not ok and "aus oder gesperrt" in text

    def haengt(args, **k):
        raise subprocess.TimeoutExpired(args, 5)
    monkeypatch.setattr(BT.subprocess, "run", haengt)
    assert BT.koppeln() == (False, "Bluetooth hat zu lange nicht geantwortet – bitte nochmal versuchen.")
    assert BT.gekoppelte() is None


def test_entfernen_nur_gekoppelte_controller(bt):
    f = bt(gekoppelt=[ALT])
    assert BT.entfernen("11:22:33:44:55:66") is False             # Kopfhörer: nie
    assert BT.entfernen("kaputt; rm -rf") is False
    assert BT.entfernen(ALT.lower()) is True and f"remove {ALT}" in f.befehle
    assert BT.gekoppelte() == [{"mac": ALT, "name": "Wireless Controller", "verbunden": True}]


def test_seite_koppeln_nur_eltern(bt, leute):
    bt(gekoppelt=[ALT])
    c = _pin(anmelden(leute["eltern"][0]))
    seite = c.get("/system/controller").get_data(as_text=True)
    assert "🔗 Koppeln" in seite and ALT in seite and "Entfernen" in seite
    assert c.post("/system/controller/koppeln").status_code == 302
    kind = anmelden(leute["kind"][0])
    assert kind.post("/system/controller/koppeln").status_code in (302, 403)
    assert kind.post("/system/controller/entfernen", data={"mac": ALT}).status_code in (302, 403)


def _js(name):
    return A.app.test_client().get("/static/" + name).get_data(as_text=True)


def test_emoji_daten_wie_iphone():
    roh = _js("emoji_daten.js")
    assert "Unicode License v3" in roh
    d = json.loads(re.search(r"window\.EMOJI_DATEN = (\{.*\});", roh, re.S).group(1))
    titel = [g[1] for g in d["gruppen"]]
    assert titel == ["Smileys & Menschen", "Tiere & Natur", "Essen & Trinken", "Aktivitäten", "Reisen & Orte", "Objekte",
                     "Symbole", "Flaggen"]
    alle = [e for g in d["gruppen"] for e in g[2].split(" ")]
    assert len(alle) > 1800 and len(set(alle)) == len(alle)
    assert not any(re.search("[\U0001F3FB-\U0001F3FF]", e) for e in alle)    # ohne Hautfarben-Varianten
    assert "🇩🇪" in alle and "hund" in d["suche"]["🐶"] and "kase" in d["suche"]["🧀"]
    assert A.app.test_client().get("/static/emoji_daten.LICENSE").status_code == 200


def test_waehler_laedt_daten_erst_beim_oeffnen():
    w = _js("waehler.js")
    assert '"/static/emoji_daten.js?v=1"' in w and "wa-emojis kein-anim" in w and "createDocumentFragment" in w
    assert "var EMOJI = [" in w                                                # alte Liste bleibt als Rückfall


def test_koppeln_schaltet_controller_an(bt, leute):
    """01.12.2026 (Papa: „finde kein Spiel, das mit dem Controller geht“ – gekoppelt, aber Schalter stand auf aus)."""
    import sqlite3
    from conftest import KOPIE
    db = KOPIE / "familie/daten/familie.db"
    con = sqlite3.connect(db)
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('controller_an', '0')")
    con.commit()
    bt()
    c = _pin(anmelden(leute["eltern"][0]))
    try:
        _koppeln_schaltet_an_pruefen(c, con)
    finally:   # Gate 2 (K3): Schalter in der Prüfkopie immer zurück
        con.execute("UPDATE einstellungen SET wert='0' WHERE schluessel='controller_an'")
        con.commit()
        con.close()


def _koppeln_schaltet_an_pruefen(c, con):
    c.post("/system/controller/koppeln")
    assert con.execute("SELECT wert FROM einstellungen WHERE schluessel='controller_an'").fetchone()[0] == "1"
    seite = c.get("/system/controller").get_data(as_text=True)
    assert 'id="ptR"' in seite and "Stick rechts" in seite and "hut(" in seite      # rechter Stick + Steuerkreuz als Achse
    woche = c.get("/woche").get_data(as_text=True)
    assert 'classList.add("pad-gut")' in woche and "window.PAD_AN = PAD_AN;" in woche
    js = c.get("/static/controller.js").get_data(as_text=True)
    assert "achse(g, 2)" in js and "gut: function (paket)" in js and "hutGesehen" in js

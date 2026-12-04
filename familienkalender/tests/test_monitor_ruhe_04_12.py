"""04.12.2026 (Papa: „wenn wir beim Essen sitzen und ich den Monitor über den Button ausstelle, geht er immer wieder an“).

🤫 Ruhe: Der Knopf „Monitor aus“ ruft /monitor/ruhe. Danach weckt der Bewegungsmelder (/monitor-wach mit grund=bewegung)
den Monitor nicht mehr; ein echter Fingertipp weckt und hebt die Ruhe auf; spätestens nach RUHE_STUNDEN endet sie.
Der echte Monitor wird nie geschaltet: monitor.sh, monitor_modi und das Protokoll sind ersetzt, die Ruhe-Datei liegt in tmp.
"""
import sys
import time

import pytest

from conftest import A

LAN = {"REMOTE_ADDR": "192.168.1.250"}
BEWEGUNG = {"grund": "bewegung"}


@pytest.fixture
def wb(monkeypatch, tmp_path):
    w = sys.modules["bereich_wandbildschirm"]
    zustand = {"an": True, "aufrufe": [], "log": []}

    def sh(z):
        zustand["aufrufe"].append(z)
        zustand["an"] = z == "an"
        return True
    monkeypatch.setattr(w, "RUHE_DATEI", tmp_path / "monitor_ruhe")
    monkeypatch.setattr(w, "_monitor_sh", sh)
    monkeypatch.setattr(w, "monitor_modi", lambda: {"an": zustand["an"], "ausgang": "HDMI-A-1"})
    monkeypatch.setattr(w, "_wach_log", lambda t: zustand["log"].append(t))
    w._LOG_GEDROSSELT["zeit"] = 0.0
    zustand["w"] = w
    return zustand


def test_knopf_ruhe_bewegung_weckt_nicht_tipp_schon(wb):
    c = A.app.test_client()
    r = c.post("/monitor/ruhe").get_json()
    assert r["ok"] and wb["aufrufe"] == ["aus"] and not wb["an"]
    assert 3 * 3600 - 60 < r["ruhe_bis"] - time.time() <= 3 * 3600
    # Bewegung am Esstisch: bleibt aus – auch mehrfach, Protokoll nur einmal (gedrosselt)
    for _ in range(3):
        assert c.post("/monitor-wach", json=BEWEGUNG).get_json() == {"ok": True, "ruhe": True}
    assert wb["aufrufe"] == ["aus"] and not wb["an"]
    assert sum("Ruhe per Knopf" in t for t in wb["log"]) == 1
    # echter Tipp (wie 06_fingertipp: ohne Inhalt) weckt und hebt die Ruhe auf
    assert c.post("/monitor-wach").get_json()["war_an"] is False
    assert wb["aufrufe"] == ["aus", "an"] and wb["w"].ruhe_bis() is None
    # danach weckt Bewegung wieder wie früher
    wb["an"] = False
    c.post("/monitor-wach", json=BEWEGUNG)
    assert wb["aufrufe"][-1] == "an"


def test_ohne_ruhe_weckt_bewegung_wie_bisher(wb):
    wb["an"] = False
    assert A.app.test_client().post("/monitor-wach", json=BEWEGUNG).get_json()["war_an"] is False
    assert wb["aufrufe"] == ["an"]


def test_ruhe_laeuft_ab_und_kaputte_datei_ist_keine_ruhe(wb):
    w, c = wb["w"], A.app.test_client()
    w.RUHE_DATEI.write_text(str(time.time() - 1), encoding="utf-8")   # abgelaufen
    wb["an"] = False
    c.post("/monitor-wach", json=BEWEGUNG)
    assert wb["aufrufe"] == ["an"]
    for kaputt in ("", "quatsch", "nan-x"):
        w.RUHE_DATEI.write_text(kaputt, encoding="utf-8")
        assert w.ruhe_bis() is None
    w.RUHE_DATEI.unlink()
    assert w.ruhe_bis() is None


def test_unbekannter_grund_und_kaputtes_json_wecken(wb):
    c = A.app.test_client()
    c.post("/monitor/ruhe")
    assert c.post("/monitor-wach", data="{kaputt", content_type="application/json").status_code == 200
    assert wb["an"] and wb["w"].ruhe_bis() is None                      # zählt als Tipp
    for komisch in ([1], "x", 5):                                       # gültiges JSON, aber kein Objekt → Tipp, kein 500
        c.post("/monitor/ruhe")
        assert c.post("/monitor-wach", json=komisch).status_code == 200 and wb["an"] and wb["w"].ruhe_bis() is None
    c.post("/monitor/ruhe")
    c.post("/monitor-wach", json={"grund": "Bewegung"})                # nur genau „bewegung“ respektiert die Ruhe
    assert wb["an"]


def test_kein_wandbildschirm_und_monitor_sh_fehler(wb, monkeypatch):
    w, c = wb["w"], A.app.test_client()
    monkeypatch.setattr(w, "monitor_modi", lambda: None)
    assert c.post("/monitor-wach").get_json()["war_an"] is False and wb["aufrufe"] == []
    monkeypatch.setattr(w, "_monitor_sh", lambda z: False)
    r = c.post("/monitor/ruhe")
    assert r.status_code == 200 and r.get_json()["ok"] is False and w.ruhe_bis()


def test_nur_vom_wandbildschirm(wb):
    c = A.app.test_client()
    assert c.post("/monitor/ruhe", environ_base=LAN).status_code == 403
    assert c.post("/monitor-wach", json=BEWEGUNG, environ_base=LAN).status_code == 403
    assert wb["aufrufe"] == [] and wb["w"].ruhe_bis() is None


def test_knopf_und_melder_im_kiosk():
    js = A.app.test_client().get("/static/basis/65_kurz_warten_bis.js").data.decode()
    assert 'fetch("/monitor/ruhe"' in js and 'fetch("/monitor/aus"' not in js
    from pathlib import Path
    b = (Path(A.app.template_folder) / "basis.html").read_text(encoding="utf-8")
    assert "body: '{\"grund\":\"bewegung\"}'" in b and "Bewegung weckt ihn nicht" in b

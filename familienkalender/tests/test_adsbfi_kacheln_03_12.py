"""03.12.2026 (Papa: „live funktion .. cool auch mit öffnen einer karte ?? … unten nicht alle kacheln eckig …“):
adsb.fi als erste Live-Quelle (über die Flugzeug-Kennung von AirLabs oder das Rufzeichen), OpenSky als Ersatz;
untere Kachelreihe einheitlich eckig."""
import sys
from datetime import datetime, timedelta

import requests
from conftest import A, anmelden


class _Antwort:
    status_code = 200

    def __init__(self, d): self.d = d
    def raise_for_status(self): pass
    def json(self): return self.d


def _url(nr="LH1128"):
    j = datetime.now()
    return (f"/flug/info.json?nr={nr}&von=FRA&nach=BCN&start={(j - timedelta(minutes=30)).isoformat(timespec='minutes')}"
            f"&ende={(j + timedelta(minutes=60)).isoformat(timespec='minutes')}")


def test_adsbfi_zuerst_mit_umrechnung_und_abstand(monkeypatch):
    N = sys.modules["neu_funktionen"]
    gefragt = []

    def holen(url, **k):
        gefragt.append(url)
        if "adsb.fi" in url:
            return _Antwort({"ac": [{"flight": "DLH1128 ", "lat": 45.2, "lon": 5.1, "alt_baro": 36000, "alt_geom": 36750,
                                     "gs": 450.0, "track": 220.4, "seen_pos": 0.4}]})
        return _Antwort({"states": []})
    monkeypatch.setattr(requests, "get", holen)
    N._ADSBFI.update(zuletzt=0.0, cache={})
    N._OPENSKY.update(zuletzt=0.0, cache={})
    j = A.app.test_client().get(_url()).get_json()
    l = j["live"]
    assert l["quelle"] == "adsb.fi" and l["lat"] == 45.2 and l["hoehe_m"] == round(36750 * 0.3048)
    assert l["kmh"] == round(450 * 1.852) and l["kurs"] == 220 and l["rufzeichen"] == "DLH1128" and l["boden"] is False
    a = [u for u in gefragt if "adsb.fi" in u]                              # eine Anfrage; DLH/CLH wechseln sich ab
    assert len(a) == 1 and a[0] in ("https://opendata.adsb.fi/api/v2/callsign/DLH1128", "https://opendata.adsb.fi/api/v2/callsign/CLH1128")
    assert not [u for u in gefragt if "opensky" in u]                      # gefunden → OpenSky nicht gefragt
    # Gemerktes (30 s): zweiter Abruf fragt nicht neu
    A.app.test_client().get(_url())
    assert len([u for u in gefragt if "adsb.fi" in u]) == 1
    # Mindestabstand: neue Suche sofort danach (anderer Flug) → adsb.fi wird übersprungen, kein Warten, OpenSky springt ein
    j2 = A.app.test_client().get(_url("LX1950")).get_json()
    assert len([u for u in gefragt if "adsb.fi" in u]) == 1 and j2["live"] is None and j2["live_gesucht"]


def test_adsbfi_ueber_kennung_am_boden_und_fehler(monkeypatch):
    N, F = sys.modules["neu_funktionen"], sys.modules["bereich_flug"]
    gefragt = []
    monkeypatch.setattr(requests, "get", lambda url, **k: gefragt.append(url) or _Antwort(
        {"ac": [{"flight": "DLH5CH  ", "lat": 50.03, "lon": 8.57, "alt_baro": "ground", "gs": 12, "track": 90}]}))
    N._ADSBFI.update(zuletzt=0.0, cache={})
    fra, bcn = {"lat": 50.03, "lon": 8.57}, {"lat": 41.3, "lon": 2.08}
    l = F._adsbfi_suchen(["DLH1128", "CLH1128"], "3C6444", fra, bcn)
    assert gefragt == ["https://opendata.adsb.fi/api/v2/hex/3c6444"]       # Kennung zuerst (Kurzrufzeichen DLH5CH!)
    assert l["boden"] is True and l["hoehe_m"] == 0 and l["rufzeichen"] == "DLH5CH"
    # Gate 2: gleiches Flugzeug, aber weit weg von der Strecke (fliegt noch den Flug davor) → kein Treffer
    N._ADSBFI.update(zuletzt=0.0, cache={})
    assert F._adsbfi_suchen(["DLH1128"], "3C6444", {"lat": 60.3, "lon": 24.9}, {"lat": 59.6, "lon": 17.9}) is None
    N._ADSBFI.update(zuletzt=0.0, cache={})
    F._adsbfi_suchen(["DLH1128"], "kaputt; rm")
    assert gefragt[-1].endswith("/callsign/DLH1128")                       # Unsinn als Kennung → Rufzeichen
    monkeypatch.setattr(requests, "get", lambda url, **k: _Antwort({"ac": ["quatsch", {"lat": "x"}, {"lat": 45, "lon": 5, "flight": "DLH1128", "gs": "schnell"}]}))
    N._ADSBFI.update(zuletzt=0.0, cache={})
    assert F._adsbfi_suchen(["DLH1128"]) is None                            # Müll in der Antwort → kein Absturz

    def kaputt(url, **k):
        raise requests.ConnectionError("weg")
    monkeypatch.setattr(requests, "get", kaputt)
    N._ADSBFI.update(zuletzt=0.0, cache={})
    assert F._adsbfi_suchen(["DLH1128"]) is None                            # nicht erreichbar → None (OpenSky übernimmt)
    monkeypatch.setattr(requests, "get", lambda url, **k: type("R", (), {"status_code": 429})())
    N._ADSBFI.update(zuletzt=0.0, cache={})
    assert F._adsbfi_suchen(["DLH1128"]) is None                            # Grenze erreicht → None


def test_airlabs_liefert_kennung():
    F = sys.modules["bereich_flug"]
    from datetime import date
    t = date.today().isoformat()
    d = F._al_auswerten({"dep_time": t + " 11:00", "arr_time": t + " 13:00", "status": "en-route", "hex": "3C6444"}, date.today())
    assert d["hex"] == "3C6444"


def test_flugkarte_nachfuehren_und_quelle():
    js = A.app.test_client().get("/static/termin_ansehen.js").data.decode()
    assert "https://adsb.fi/" in js and "flug-quelle" in js and "30000" in js and "_flugzeug" in js
    assert "clearInterval(nachfuehren)" in js and "document.hidden" in js


def test_untere_reihe_eckig(leute):
    s = anmelden(leute["eltern"][0]).get("/woche").get_data(as_text=True)
    assert "html body .unten-reihe > :is(*, #_eckig)" in s and "border-radius: 0 !important" in s

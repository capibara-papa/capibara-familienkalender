"""📡 Radar LD2410C am Wandbildschirm (30.11.2026, Papa „j“): radar_dienst.py + bereich_wandbildschirm.py.

- Zerleger: ganze, halbe und kaputte Rahmen; Ingenieur-Modus mit Zonen.
- Dienst: abgezogenes Gerät (leere Daten) führt zu Fehler statt Dauerschleife.
- bewegung.json mit Radar: frisch → Bewegung/Ruhe je nach Reichweite; veraltet/fehlend → NIE „keine Bewegung“ (nur fehler).
- Speichern „radar“ + Reichweite; Live-Daten nur für Eltern; Karte zeigt Radar-Auswahl und Live-Bild.
"""
import json
import os
import sqlite3
import time

import pytest

import radar_dienst as R
from conftest import KOPIE, A, _pin, anmelden

DB = KOPIE / "familie/daten/familie.db"
KOPF, ENDE = bytes.fromhex("f4f3f2f1"), bytes.fromhex("f8f7f6f5")


def rahmen(zustand=1, b_cm=120, b_e=60, s_cm=250, s_e=40, ingenieur=False):
    p = bytes([1 if ingenieur else 2, 0xAA, zustand]) + b_cm.to_bytes(2, "little") + bytes([b_e]) + \
        s_cm.to_bytes(2, "little") + bytes([s_e]) + (300).to_bytes(2, "little")
    if ingenieur:
        p += bytes([8, 8]) + bytes(range(10, 19)) + bytes(range(20, 29)) + bytes([0, 0])
    else:
        p += bytes([0x55, 0x00])
    return KOPF + len(p).to_bytes(2, "little") + p + ENDE


# ------------------------------------------------------------------ Zerleger
def test_zerleger_ganz_halb_kaputt():
    r1, r2 = rahmen(1, 120), rahmen(2, 0, 0, 250, 40)
    liste, rest = R.rahmen_aus(b"\x00\x11" + r1 + r2[:10])
    assert len(liste) == 1 and liste[0]["zustand"] == 1 and liste[0]["bewegung_cm"] == 120
    liste, rest = R.rahmen_aus(rest + r2[10:])
    assert len(liste) == 1 and liste[0]["still_cm"] == 250 and rest == b""
    kaputt = KOPF + (200).to_bytes(2, "little") + b"\x00" * 10   # Länge unsinnig → überspringen
    liste, _ = R.rahmen_aus(kaputt + r1)
    assert len(liste) == 1


def test_zerleger_ingenieur_zonen():
    (m,), _ = R.rahmen_aus(rahmen(3, 80, 50, 140, 30, ingenieur=True))
    assert m["gates_bewegung"] == list(range(10, 19)) and m["gates_still"] == list(range(20, 29))
    assert R.naechster_cm(m) == 80


def test_zuletzt_je_reichweite():
    z = R.zuletzt_merken({}, {"zustand": 2, "bewegung_cm": 0, "still_cm": 180}, 1000.0)
    assert "100" not in z and "150" not in z and z["200"] == 1000.0 and z["600"] == 1000.0
    assert R.zuletzt_merken({}, {"zustand": 0, "bewegung_cm": 50, "still_cm": 50}, 5.0) == {}


def test_abgezogenes_geraet_kein_dauerlauf(tmp_path, monkeypatch):
    monkeypatch.setenv("FAMILIE_RADAR_JSON", str(tmp_path / "radar.json"))
    lesen, schreiben = os.pipe()
    os.write(schreiben, rahmen(1, 90))
    os.close(schreiben)   # wie USB abgezogen: lesbar, aber danach leer
    t = time.time()
    with pytest.raises(OSError):
        R.lesen(lesen, {}, takt=0)
    os.close(lesen)
    assert time.time() - t < 3
    assert json.loads((tmp_path / "radar.json").read_text())["bewegung_cm"] == 90


# ------------------------------------------------------------------ Kalender
@pytest.fixture
def radar_ein(tmp_path, monkeypatch):
    pfad = tmp_path / "familie-radar.json"
    monkeypatch.setenv("FAMILIE_RADAR_JSON", str(pfad))
    con = sqlite3.connect(DB, timeout=20)
    alt = {k: v for k, v in con.execute("SELECT schluessel, wert FROM einstellungen WHERE schluessel IN "
                                        "('bewegung_an','bewegung_sensor','bewegung_minuten','radar_bis_cm')")}
    for k, v in (("bewegung_an", "1"), ("bewegung_sensor", "radar"), ("bewegung_minuten", "5"), ("radar_bis_cm", "200")):
        con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", (k, v))
    con.commit()
    yield pfad
    con.execute("DELETE FROM einstellungen WHERE schluessel IN ('bewegung_an','bewegung_sensor','bewegung_minuten','radar_bis_cm')")
    for k, v in alt.items():
        con.execute("INSERT INTO einstellungen (schluessel, wert) VALUES (?, ?)", (k, v))
    con.commit()
    con.close()


def _stand(pfad, **w):
    d = {"zeit": time.time(), "zustand": 1, "bewegung_cm": 150, "still_cm": 0, "zuletzt": {}}
    d.update(w)
    pfad.write_text(json.dumps(d))


def test_bewegung_json_mit_radar(radar_ein):
    wand = A.app.test_client()
    jetzt = time.time()
    _stand(radar_ein, zuletzt={"200": jetzt, "300": jetzt})                       # jemand in 1,5 m, Grenze 2 m
    d = wand.get("/wandbildschirm/bewegung.json").get_json()
    assert d["bewegung"] is True and d["seit"] <= 1
    _stand(radar_ein, zustand=0, zuletzt={"200": jetzt - 400, "600": jetzt})      # nur weit weg gesehen
    d = wand.get("/wandbildschirm/bewegung.json").get_json()
    assert d["bewegung"] is False and 395 <= d["seit"] <= 405
    _stand(radar_ein, zuletzt={})                                                  # in Reichweite noch nie gesehen
    assert wand.get("/wandbildschirm/bewegung.json").get_json()["bewegung"] is False


def test_radar_ausfall_meldet_nie_keine_bewegung(radar_ein):
    wand = A.app.test_client()
    d = wand.get("/wandbildschirm/bewegung.json").get_json()                        # Datei fehlt
    assert "fehler" in d and "bewegung" not in d
    _stand(radar_ein, zeit=time.time() - 60)                                        # veraltet
    d = wand.get("/wandbildschirm/bewegung.json").get_json()
    assert "fehler" in d and "bewegung" not in d
    radar_ein.write_text(json.dumps({"zeit": time.time(), "fehler": "Radar nicht erreichbar"}))
    assert "fehler" in wand.get("/wandbildschirm/bewegung.json").get_json()


def test_speichern_live_und_karte(radar_ein, leute):
    _stand(radar_ein, gates_bewegung=[1, 2], gates_still=[3, 4])
    anonym = A.app.test_client()
    assert anonym.get("/wandbildschirm/radar.json").status_code in (302, 401)
    c = _pin(anmelden(leute["eltern"][0]))
    r = c.post("/wandbildschirm/bewegungsmelder", data={"an": "1", "sensor": "radar", "minuten": "10", "radar_cm": "300",
                                                        "zurueck": "/system/bewegungsmelder"})
    c.post("/wandbildschirm/bewegungsmelder", data={"an": "1", "sensor": "radar", "minuten": "10"})   # ohne Feld: bleibt 300
    assert r.status_code == 302
    con = sqlite3.connect(DB)
    w = dict(con.execute("SELECT schluessel, wert FROM einstellungen WHERE schluessel IN ('bewegung_sensor','radar_bis_cm')"))
    con.close()
    assert w == {"bewegung_sensor": "radar", "radar_bis_cm": "300"}
    d = c.get("/wandbildschirm/radar.json").get_json()
    assert d["bis_cm"] == 300 and d["stand"]["bewegung_cm"] == 150
    seite = c.get("/system/bewegungsmelder").get_data(as_text=True)
    assert 'value="radar" selected' in seite and 'href="/system/radar"' in seite and 'id="radarLive"' not in seite
    radar = c.get("/system/radar").get_data(as_text=True)      # 30.11.: eigene Seite unter System & Wartung
    assert 'id="radarLive"' in radar and "h_radar" in radar and 'name="radar_cm"' in radar
    live = radar[radar.index('id="radarLive"'):]
    live = live[:live.index("</script>")]
    assert 'addEventListener("seitenwechsel"' not in live       # stoppte das Live-Bild sofort (Papa: „da geht nix live“)
    assert 'name="radar_cm"' not in seite                         # Reichweite nur noch auf /system/radar
    c.post("/wandbildschirm/bewegungsmelder", data={"an": "1", "sensor": "radar", "radar_cm": "9999"})
    con = sqlite3.connect(DB)
    assert con.execute("SELECT wert FROM einstellungen WHERE schluessel='radar_bis_cm'").fetchone()[0] == "300"
    con.close()


def test_karte_ohne_radar_unveraendert(tmp_path, monkeypatch, leute):
    monkeypatch.setenv("FAMILIE_RADAR_JSON", str(tmp_path / "gibt_es_nicht.json"))
    con = sqlite3.connect(DB)
    sensor = (con.execute("SELECT wert FROM einstellungen WHERE schluessel='bewegung_sensor'").fetchone() or [""])[0]
    con.close()
    seite = _pin(anmelden(leute["eltern"][0])).get("/system/bewegungsmelder").get_data(as_text=True)
    if sensor != "radar":
        assert 'id="radarLive"' not in seite and 'value="radar"' not in seite


def test_schweigendes_radar_meldet_fehler(tmp_path, monkeypatch):
    """Gate 2 (F1): Adapter steckt, Radar schweigt (Kabel ab) → nach kurzer Zeit Fehler + Neuöffnen, nie alte Werte als frisch."""
    pfad = tmp_path / "radar.json"
    monkeypatch.setenv("FAMILIE_RADAR_JSON", str(pfad))
    lesen, schreiben = os.pipe()
    os.write(schreiben, rahmen(1, 90))          # eine Messung, danach Stille (Pipe bleibt offen)
    t = time.time()
    with pytest.raises(OSError):
        R.lesen(lesen, {}, takt=0.1, stille_s=0.6)
    os.close(lesen)
    os.close(schreiben)
    assert time.time() - t < 3
    assert "fehler" in json.loads(pfad.read_text())


def test_kaputter_stand_stuerzt_nicht(radar_ein, leute):
    wand = A.app.test_client()
    for inhalt in ("[1, 2]", '{"zeit": "abc"}', '{"zeit": %f, "zustand": 1, "zuletzt": 5}' % time.time()):
        radar_ein.write_text(inhalt)
        r = wand.get("/wandbildschirm/bewegung.json")
        assert r.status_code == 200, inhalt
        d = r.get_json()
        assert "fehler" in d or d.get("bewegung") is False, (inhalt, d)
    radar_ein.write_text("[1, 2]")
    assert _pin(anmelden(leute["eltern"][0])).get("/system/bewegungsmelder").status_code == 200


def test_radar_seite_system_und_wartung(radar_ein, leute):
    import menue
    system = [x[0] for titel, _, punkte in menue.MENUE if "System" in titel for x in punkte]
    assert "/system/radar" in system and system[-1] == "/system"
    _stand(radar_ein)
    c = _pin(anmelden(leute["eltern"][0]))
    assert c.post("/system/radar", data={"radar_cm": "150"}).status_code == 302
    assert A.app.view_functions  # Seite lädt
    assert 'value="150" selected' in c.get("/system/radar").get_data(as_text=True)
    assert anmelden(leute["kind"][0]).get("/system/radar").status_code in (302, 403)


# ------------------------------------------------------------------ Schalter (Papa: „nicht dauerhaft rechnen“)
def test_gebraucht_logik_und_db(tmp_path, monkeypatch):
    assert not R.gebraucht_aus({})
    assert R.gebraucht_aus({"radar_an": "1"})
    assert R.gebraucht_aus({"bewegung_an": "1", "bewegung_sensor": "radar"})
    assert not R.gebraucht_aus({"bewegung_an": "0", "bewegung_sensor": "radar"})
    db = tmp_path / "f.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE einstellungen (schluessel TEXT PRIMARY KEY, wert TEXT)")
    con.execute("INSERT INTO einstellungen VALUES ('radar_an', '0')")
    con.commit()
    monkeypatch.setenv("FAMILIE_DB", str(db))
    assert R.gebraucht() is False
    con.execute("UPDATE einstellungen SET wert='1' WHERE schluessel='radar_an'")
    con.commit()
    con.close()
    assert R.gebraucht() is True


def test_lesen_endet_bei_schalter_aus(tmp_path, monkeypatch):
    monkeypatch.setenv("FAMILIE_RADAR_JSON", str(tmp_path / "radar.json"))
    lesen, schreiben = os.pipe()
    os.write(schreiben, rahmen(1, 90))
    t = time.time()
    R.lesen(lesen, {}, takt=0.1, stille_s=5, pruefen=lambda: False, pruef_s=0.2)   # kehrt normal zurück
    os.close(lesen)
    os.close(schreiben)
    assert time.time() - t < 2


def test_schalter_seite(radar_ein, leute):
    c = _pin(anmelden(leute["eltern"][0]))
    con = sqlite3.connect(DB)
    con.execute("UPDATE einstellungen SET wert='0' WHERE schluessel='bewegung_an'")   # Radar NICHT als Melder
    con.commit()
    con.close()
    radar_ein.write_text(json.dumps({"zeit": time.time(), "aus": True}))
    assert c.post("/system/radar", data={"schalter": "aus"}).status_code == 302
    seite = c.get("/system/radar").get_data(as_text=True)
    assert "Radar einschalten" in seite and 'id="radarLive"' not in seite          # aus: kein Live-Bild, keine Abfrage
    assert c.get("/wandbildschirm/radar.json").get_json()["stand"] == {"aus": True}
    c.post("/system/radar", data={"schalter": "an"})
    seite = c.get("/system/radar").get_data(as_text=True)
    assert "Radar ausschalten" in seite and 'id="radarLive"' in seite
    con = sqlite3.connect(DB)
    assert con.execute("SELECT wert FROM einstellungen WHERE schluessel='radar_an'").fetchone()[0] == "1"
    con.execute("UPDATE einstellungen SET wert='0' WHERE schluessel='radar_an'")
    con.commit()
    con.close()


def test_melder_radar_aber_dienst_noch_aus(radar_ein):
    radar_ein.write_text(json.dumps({"zeit": time.time(), "aus": True}))
    d = A.app.test_client().get("/wandbildschirm/bewegung.json").get_json()
    assert "fehler" in d and "bewegung" not in d                                   # nie „keine Bewegung“

"""Bereich energie – aus neu_funktionen.py herausgelöst am 26.11.2026 (Neuordnung).

Wird am Ende von neu_funktionen.py geladen; Importe rechnet werkzeuge/bereich_verschieben.py aus.
"""

# --- Importe aus anderen Teilen (automatisch, werkzeuge/bereich_verschieben.py) ---
import app as A
import json as _json
import pathlib as _pathlib
import threading as _threading
import time as _time
import urllib.parse as _up
import urllib.request as _ur
from datetime import datetime as _datetime
from datetime import timedelta as _timedelta
from flask import abort
from flask_login import current_user
from neu_funktionen import (ist_kiosk)  # noqa: E501
# --- Ende der automatischen Importe ---








PV_ENV_DATEI = _pathlib.Path.home() / "familie" / "daten" / "home_assistant.env"   # Zeilen HA_URL=…, HA_TOKEN=… (Rechte 600)
PV_STRAHLEN = 64
_PV = {"zeit": 0.0, "daten": None, "laeuft": False, "lock": _threading.Lock()}


def _pv_zugang():
    werte = {}
    try:
        for z in PV_ENV_DATEI.read_text(encoding="utf-8").splitlines():
            if "=" in z and not z.lstrip().startswith("#"):
                k, v = z.split("=", 1)
                werte[k.strip()] = v.strip()
    except OSError:
        return None
    if not werte.get("HA_TOKEN"):
        return None
    return {"url": werte.get("HA_URL", "http://homeassistant.local:8123").rstrip("/"), "token": werte["HA_TOKEN"],
            "leistung": werte.get("SENSOR_POWER", "sensor.solar_gesamt"),
            "heute": werte.get("SENSOR_TODAY", "sensor.pv_energie_heute")}


def _pv_get(z, pfad):
    req = _ur.Request(z["url"] + pfad, headers={"Authorization": "Bearer " + z["token"]})
    with _ur.urlopen(req, timeout=4) as r:
        return _json.loads(r.read().decode("utf-8"))


def _pv_kw(wert, einheit):
    """Zahl in kW (Sensoren liefern W oder kW)."""
    x = float(wert)
    return x / 1000.0 if (einheit or "W").strip() == "W" else x


def _pv_zeit(s):
    return _datetime.fromisoformat(str(s).replace("Z", "+00:00")).astimezone()


def _pv_holen():
    """Holt alles für die Kachel aus HA. Wirft bei Fehlern (der Aufrufer fängt ab)."""
    z = _pv_zugang()
    if not z:
        raise RuntimeError("kein HA-Zugang")
    jetzt = _datetime.now().astimezone()
    heute = jetzt.date()
    st = _pv_get(z, "/api/states/" + z["leistung"])
    einheit = st.get("attributes", {}).get("unit_of_measurement", "W")
    leistung = _pv_kw(st["state"], einheit)
    eh = _pv_get(z, "/api/states/" + z["heute"])
    e_einheit = eh.get("attributes", {}).get("unit_of_measurement", "Wh")
    energie = float(eh["state"]) / (1000.0 if e_einheit == "Wh" else 1.0)
    # Sonnenauf-/-untergang von heute: aus sun.sun (nächster Auf-/Untergang; liegt er schon morgen, 1 Tag zurück)
    sonne = _pv_get(z, "/api/states/sun.sun").get("attributes", {})
    auf, unter = _pv_zeit(sonne["next_rising"]), _pv_zeit(sonne["next_setting"])
    if auf.date() > heute:
        auf -= _timedelta(days=1)
    if unter.date() > heute:
        unter -= _timedelta(days=1)
    # Verlauf seit Mitternacht → 64 Strahlen (Mittelwert je Abschnitt; leere Abschnitte übernehmen den letzten Wert)
    mitternacht = _datetime.combine(heute, _datetime.min.time()).astimezone()
    hist = _pv_get(z, "/api/history/period/" + _up.quote(mitternacht.isoformat()) + "?filter_entity_id=" + z["leistung"]
                   + "&minimal_response&no_attributes")
    punkte = []
    for e in (hist[0] if hist else []):
        try:
            punkte.append((_pv_zeit(e["last_changed"]), _pv_kw(e["state"], einheit)))
        except (KeyError, ValueError, TypeError):
            continue   # „unavailable“ usw.
    dauer = (unter - auf).total_seconds()
    summen, anzahl = [0.0] * PV_STRAHLEN, [0] * PV_STRAHLEN
    spitze, spitze_zeit, letzter = 0.0, None, 0.0
    for t, kw in punkte:
        if kw > spitze:
            spitze, spitze_zeit = kw, t
        if auf <= t <= unter and dauer > 0:
            i = min(PV_STRAHLEN - 1, int((t - auf).total_seconds() / dauer * PV_STRAHLEN))
            summen[i] += kw
            anzahl[i] += 1
    strahlen = []
    for i in range(PV_STRAHLEN):
        mitte = auf + _timedelta(seconds=dauer * (i + 0.5) / PV_STRAHLEN)
        if mitte > jetzt:
            break
        if anzahl[i]:
            letzter = summen[i] / anzahl[i]
        strahlen.append(round(max(0.0, letzter), 2))
    # 20.11.2026: Standort (für die Mondbahn nachts, Rechnung im Kiosk mit static/suncalc.js) – einmal aus HA holen
    if "ort" not in _PV:
        try:
            k = _pv_get(z, "/api/config")
            _PV["ort"] = (round(float(k["latitude"]), 3), round(float(k["longitude"]), 3))
        except Exception:
            _PV["ort"] = None
    ort = _PV.get("ort")
    return {"ort": list(ort) if ort else None,
            "leistung": round(max(0.0, leistung), 2), "heute": round(energie, 1), "spitze": round(spitze, 2),
            "spitze_um": spitze_zeit.strftime("%H:%M") if spitze_zeit else "",
            "auf": auf.strftime("%H:%M"), "unter": unter.strftime("%H:%M"),
            "anteil": round(max(0.0, min(1.0, (jetzt - auf).total_seconds() / dauer)) if dauer > 0 else 0, 4),
            "nacht": not (auf <= jetzt <= unter), "jetzt": jetzt.strftime("%H:%M"), "strahlen": strahlen}


def _pv_auffrischen():
    try:
        d = _pv_holen()
        with _PV["lock"]:
            _PV["daten"], _PV["zeit"] = d, _time.time()
    except Exception:
        pass   # HA weg → Daten altern, nach 5 Min. verschwindet die Kachel
    finally:
        _PV["laeuft"] = False


def pv_stand():
    """Für Kachel und /pv.json: aktuelle Daten oder None (HA nicht erreichbar / zu alt). Wartet nie auf HA –
    außer beim allerersten Aufruf (max. ca. 4 s), damit die Kachel gleich beim ersten Laden da ist."""
    # 26.11.2026 (Meldung „PV-Kachel zeigt zwischendurch keine Werte“): der Kalender läuft in 2 Arbeitsprozessen mit je
    # eigenem Zwischenspeicher; bekam einer > 5 Min. keine Anfrage, lieferte er erst „keine Werte“ und lud nur im Hintergrund
    # nach. Jetzt: zu alt → sofort frisch holen (dauert < 0,1 s); „keine Werte“ nur, wenn HA > 15 Min. nicht erreichbar ist.
    alter = _time.time() - _PV["zeit"]
    if alter > 55 and not _PV["laeuft"]:
        _PV["laeuft"] = True
        if _PV["zeit"] == 0.0 or alter > 300:
            _pv_auffrischen()
        else:
            _threading.Thread(target=_pv_auffrischen, daemon=True).start()
    if _time.time() - _PV["zeit"] > 900:
        return None
    return _PV["daten"]


def pv_ersatz():
    """22.11.2026 (Wunsch „die PV-Kachel ist fester Bestandteil“): ohne PV-Werte (HA weg) bleibt die Kachel und zeigt nur
    Sonnen- und Mondverlauf. Sonne/Mond rechnet der Kiosk selbst (static/suncalc.js) – Ort = Wetter-Ort."""
    try:
        _name, lat, lon = A.wetter_ort()
        return {"ohne_pv": True, "ort": [round(float(lat), 3), round(float(lon), 3)]}
    except Exception:
        return {"ohne_pv": True, "ort": [50.94, 6.96]}   # Köln (Standard-Ort)


A.app.jinja_env.globals.update(pv_stand=pv_stand, pv_ersatz=pv_ersatz)


@A.app.route("/pv.json")
def neu_pv_json():
    """Für die Kachel (jede Minute). Am Kiosk auch abgemeldet sichtbar – wie die Wochenansicht."""
    from flask import jsonify
    if not (current_user.is_authenticated or ist_kiosk()):
        abort(403)
    return jsonify({"ok": pv_stand() is not None, "pv": pv_stand(), "ersatz": pv_ersatz()})





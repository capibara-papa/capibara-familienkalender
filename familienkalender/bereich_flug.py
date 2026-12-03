"""Bereich flug – aus neu_funktionen.py herausgelöst am 26.11.2026 (Neuordnung).

Wird am Ende von neu_funktionen.py geladen; Importe rechnet werkzeuge/bereich_verschieben.py aus.
"""

# --- Importe aus anderen Teilen (automatisch, werkzeuge/bereich_verschieben.py) ---
import app as A
import db
import json as _json
import math as _math
import re as _re
import time as _time
from datetime import date as _date
from datetime import datetime as _datetime
from datetime import timedelta as _timedelta
from flask import flash as _flash
from flask import redirect as _redirect
from flask import render_template
from flask import request
from flask_login import current_user
from flask_login import login_required
from neu_funktionen import (_nur_eltern)  # noqa: E501
# --- Ende der automatischen Importe ---
import kern_geheimnisse as _geheim   # Phase E5: Zugangsschlüssel liegen in daten/flug_zugang.json

FLUGLINIEN = {   # IATA-Code -> (Name, ICAO-Rufzeichen-Vorsilben)
    "LH": ("Lufthansa", ["DLH", "CLH"]), "LX": ("Swiss", ["SWR"]), "OS": ("Austrian", ["AUA"]), "SN": ("Brussels Airlines", ["BEL"]),
    "EW": ("Eurowings", ["EWG"]), "4U": ("Eurowings", ["GWI"]), "DE": ("Condor", ["CFG"]), "EN": ("Air Dolomiti", ["DLA"]),
    "WK": ("Edelweiss", ["EDW"]), "CL": ("Lufthansa CityLine", ["CLH"]), "FR": ("Ryanair", ["RYR"]), "U2": ("easyJet", ["EZY"]),
    "X3": ("TUIfly", ["TUI"]), "TK": ("Turkish Airlines", ["THY"]), "BA": ("British Airways", ["BAW"]), "AF": ("Air France", ["AFR"]),
    "KL": ("KLM", ["KLM"]), "IB": ("Iberia", ["IBE"]), "VY": ("Vueling", ["VLG"]), "LO": ("LOT", ["LOT"]), "SK": ("SAS", ["SAS"]),
    "AY": ("Finnair", ["FIN"]), "UA": ("United", ["UAL"]), "DL": ("Delta", ["DAL"]), "AA": ("American Airlines", ["AAL"]),
    "EK": ("Emirates", ["UAE"]), "QR": ("Qatar Airways", ["QTR"]), "EI": ("Aer Lingus", ["EIN"]), "W6": ("Wizz Air", ["WZZ"]),
    "TP": ("TAP Air Portugal", ["TAP"]), "AZ": ("ITA Airways", ["ITY"]), "A3": ("Aegean", ["AEE"]), "PC": ("Pegasus", ["PGT"]),
    "XQ": ("SunExpress", ["SXS"]), "AC": ("Air Canada", ["ACA"]), "SQ": ("Singapore Airlines", ["SIA"]), "EY": ("Etihad", ["ETD"]),
}
_FLUGHAEFEN = {}
_OPENSKY = {"zuletzt": 0.0, "cache": {}}
# 03.12.2026: adsb.fi (opendata.adsb.fi) – frei für private, nicht-kommerzielle Nutzung; höchstens 1 Anfrage je Sekunde,
# Quelle muss genannt und verlinkt werden (macht termin_ansehen.js). Wir bleiben deutlich darunter.
_ADSBFI = {"zuletzt": 0.0, "cache": {}, "sperre": __import__("threading").Lock()}
ADSBFI_ABSTAND = 2.2       # Sekunden je Arbeitsprozess (gunicorn -w 2 → zusammen höchstens 1 Anfrage je 1,1 s)
ADSBFI_MERKEN = 30         # Sekunden – so oft fragt die Karte nach


def flughaefen():
    if not _FLUGHAEFEN:
        try:
            import os
            with open(os.path.join(A.app.static_folder, "flughaefen.json"), encoding="utf-8") as f:
                _FLUGHAEFEN.update(_json.load(f))
        except Exception:
            pass
    return _FLUGHAEFEN


def _flughafen(code):
    z = flughaefen().get((code or "").upper())
    return {"iata": code.upper(), "name": z[0], "stadt": z[1], "land": z[2], "lat": z[3], "lon": z[4]} if z else None


def _km(a, b):
    p1, p2 = _math.radians(a["lat"]), _math.radians(b["lat"])
    dp, dl = p2 - p1, _math.radians(b["lon"] - a["lon"])
    h = _math.sin(dp / 2) ** 2 + _math.cos(p1) * _math.cos(p2) * _math.sin(dl / 2) ** 2
    return 6371 * 2 * _math.asin(_math.sqrt(h))


def _opensky_suchen(rufzeichen, von, nach):
    """Flugzeug mit einem der Rufzeichen im Kartenausschnitt der Strecke suchen (höchstens alle 10 s eine Anfrage,
    Ergebnis 60 s gemerkt). None = nicht gefunden oder nicht erreichbar."""
    import requests
    schl = tuple(rufzeichen)
    jetzt = _time.time()
    alt = _OPENSKY["cache"].get(schl)
    if alt and jetzt - alt[0] < 60:
        return alt[1]
    if jetzt - _OPENSKY["zuletzt"] < 10:
        return alt[1] if alt else None
    _OPENSKY["zuletzt"] = jetzt
    rand = 3
    p = {"lamin": min(von["lat"], nach["lat"]) - rand, "lamax": max(von["lat"], nach["lat"]) + rand,
         "lomin": min(von["lon"], nach["lon"]) - rand, "lomax": max(von["lon"], nach["lon"]) + rand}
    ergebnis = None
    try:
        r = requests.get("https://opensky-network.org/api/states/all", params=p, timeout=8,
                         headers={"user-agent": "Familienkalender"})
        r.raise_for_status()
        for s in (r.json().get("states") or []):
            if (s[1] or "").strip().upper() in rufzeichen and s[5] is not None and s[6] is not None:
                ergebnis = {"lat": s[6], "lon": s[5], "hoehe_m": round(s[13] or s[7] or 0), "boden": bool(s[8]),
                            "kmh": round((s[9] or 0) * 3.6), "kurs": round(s[10] or 0), "rufzeichen": s[1].strip(),
                            "alter_s": round(jetzt - (s[4] or jetzt))}
                break
    except Exception:
        ergebnis = None
    _OPENSKY["cache"][schl] = (jetzt, ergebnis)
    return ergebnis


def _adsbfi_holen(pfad):
    """Eine Anfrage an adsb.fi. Kein Warten: ist die letzte Anfrage zu jung, wird übersprungen (False).
    Liste der Flugzeuge, None bei Fehler (dann springt OpenSky ein)."""
    import requests
    with _ADSBFI["sperre"]:
        if _time.time() - _ADSBFI["zuletzt"] < ADSBFI_ABSTAND:
            return False
        _ADSBFI["zuletzt"] = _time.time()
    try:
        r = requests.get("https://opendata.adsb.fi/api/v2/" + pfad, timeout=4, headers={"user-agent": "Familienkalender"})
        if r.status_code != 200:
            return None
        d = r.json()
        return d.get("ac") or d.get("aircraft") or []
    except Exception:
        return None


def _adsbfi_suchen(rufzeichen, kennung=None, von=None, nach=None):
    """03.12.2026: Live-Position über adsb.fi – zuerst über die feste Funk-Kennung des Flugzeugs (hex, liefert AirLabs),
    sonst über die Rufzeichen (höchstens zwei). Lufthansa funkt oft mit Kurzrufzeichen (z. B. DLH5CH) – die findet nur
    die Kennung. Gate 2: Ein Treffer zählt nur mit passendem Rufzeichen oder im Kartenausschnitt der Strecke (±3°) –
    sonst fliegt dasselbe Flugzeug gerade noch den Flug davor/danach. Ergebnis 30 s gemerkt. None = nicht gefunden."""
    kennung = (kennung or "").strip().lower()
    if kennung and not _re.fullmatch(r"[0-9a-f]{6}", kennung):
        kennung = ""
    schl = (kennung, tuple(rufzeichen))
    jetzt = _time.time()
    alt = _ADSBFI["cache"].get(schl)
    if alt and jetzt - alt[0] < ADSBFI_MERKEN:
        return alt[1]
    rufz = [r for r in rufzeichen if _re.fullmatch(r"[A-Z0-9]{3,8}", r)]
    if kennung:
        weg = "hex/" + kennung
    elif rufz:   # nur EINE Anfrage je Abruf; mehrere Rufzeichen (z. B. DLH/CLH) kommen abwechselnd dran
        weg = "callsign/" + rufz[int(jetzt // ADSBFI_MERKEN) % len(rufz)]
    else:
        return None
    ergebnis = None
    liste = _adsbfi_holen(weg)
    if liste is False:                     # zu kurz nach der letzten Anfrage: Gemerktes zeigen, nichts neu fragen
        return alt[1] if alt else None

    def passt(f):
        if (f.get("flight") or "").strip().upper() in rufzeichen:
            return True
        if not (von and nach):
            return False
        return (min(von["lat"], nach["lat"]) - 3 <= f["lat"] <= max(von["lat"], nach["lat"]) + 3 and
                min(von["lon"], nach["lon"]) - 3 <= f["lon"] <= max(von["lon"], nach["lon"]) + 3)
    try:
        ergebnis = _adsbfi_treffer([f for f in (liste or []) if isinstance(f, dict)], passt)
    except Exception:
        ergebnis = None
    _ADSBFI["cache"][schl] = (jetzt, ergebnis)
    return ergebnis


def _adsbfi_treffer(liste, passt):
    for f in liste:
        if not isinstance(f.get("lat"), (int, float)) or not isinstance(f.get("lon"), (int, float)) or not passt(f):
            continue
        boden = f.get("alt_baro") == "ground"
        fuss = f.get("alt_geom") if isinstance(f.get("alt_geom"), (int, float)) else f.get("alt_baro")
        fuss = fuss if isinstance(fuss, (int, float)) else 0
        ergebnis = {"lat": f["lat"], "lon": f["lon"], "hoehe_m": 0 if boden else round(fuss * 0.3048),
                    "boden": boden, "kmh": round((f.get("gs") or 0) * 1.852), "kurs": round(f.get("track") or 0),
                    "rufzeichen": (f.get("flight") or "").strip(), "alter_s": round(f.get("seen_pos") or 0),
                    "quelle": "adsb.fi"}
        return ergebnis
    return None


@A.app.route("/flug/info.json")
def neu_flug_info():
    """Fluginfo zu einer Flugnummer (+ Strecke aus dem Termin-Titel). Öffentlich wie der Kalender am Wandbildschirm –
    es geht nur um öffentliche Flugdaten."""
    from flask import jsonify
    nr = _re.sub(r"\s+", "", (request.args.get("nr") or "").upper())
    m = _re.fullmatch(r"([A-Z0-9]{2})(\d{1,4})", nr)
    if not m:
        return jsonify({"flug": None})
    code, nummer = m.group(1), str(int(m.group(2)))
    linie = FLUGLINIEN.get(code)
    von, nach = _flughafen(request.args.get("von", "")), _flughafen(request.args.get("nach", ""))
    if not linie and not (von and nach):
        return jsonify({"flug": None})        # unbekannte Linie ohne Strecke: lieber nichts zeigen als Unsinn
    aus = {"flug": f"{code} {nummer}", "linie": linie[0] if linie else None, "von": von, "nach": nach,
           "km": round(_km(von, nach)) if von and nach else None, "live": None, "dienst": flug_dienst()}
    try:
        start = _datetime.fromisoformat(request.args.get("start", ""))
        ende = _datetime.fromisoformat(request.args.get("ende", ""))
    except ValueError:
        start = ende = None
    jetzt = _datetime.now()
    if aus["dienst"] == "ja" and start:   # Stufe 2: echte Flugdaten (Verspätung, Gate …) vom eingerichteten Dienst
        try:
            aus["daten"] = flug_status(code, nummer, start.date())
        except Exception:
            aus["daten"] = None
    if linie and von and nach and start and ende and start - _timedelta(minutes=45) <= jetzt <= ende + _timedelta(minutes=60):
        # 03.12.2026: zuerst adsb.fi (Kennung von AirLabs, sonst Rufzeichen), dann OpenSky als Ersatz
        rufz = [v + nummer for v in linie[1]]
        aus["live"] = _adsbfi_suchen(rufz, (aus.get("daten") or {}).get("hex"), von, nach)
        if not aus["live"]:
            aus["live"] = _opensky_suchen(rufz, von, nach)
            if aus["live"]:
                aus["live"]["quelle"] = "OpenSky"
        aus["live_gesucht"] = True
    return jsonify(aus)


# ---------------------------------------------------------------------------
# test003 (Wunsch 16.11.): Flugdaten mit Zugang – direkt im Kalender einrichten (wie Chefkoch/Müll).
#  • Lufthansa Open API (developer.lufthansa.com): kostenlos, bis 1000 Abfragen/Stunde, Flüge der Lufthansa-Gruppe.
#  • aviationstack (aviationstack.com): kostenlos 100 Abfragen/Monat, alle Airlines (kostenlose Stufe nur ohne https).
# Zugangsdaten liegen seit Phase E5 (29.11.2026) nur in daten/flug_zugang.json (kern_geheimnisse, Rechte 600) –
# nicht mehr in der Datenbank – und werden nie an den Browser zurückgegeben.
# Gesendet wird nur Flugnummer und Datum.
# ---------------------------------------------------------------------------
LH_GRUPPE = {"LH", "LX", "OS", "SN", "EW", "4Y", "EN", "WK", "CL", "VL"}
_FLUG_CACHE = {}
_LH_TOKEN = {"wert": None, "bis": 0.0}


def flug_dienst():
    """„fragen“ (noch nicht entschieden), „ja“ oder „nein“."""
    w = A._einst_wert("flug_dienst")
    return w if w in ("ja", "nein") else "fragen"


# Phase E5: diese Einstellungen sind Geheimnisse (Zugangsschlüssel). Die Monatszähler (flug_al_/avs_/fa_JJJJ_MM),
# Grenzen und flug_dienst sind keine und bleiben in der Datenbank.
FLUG_GEHEIM = ("flug_lh_id", "flug_lh_geheim", "flug_avs_key", "flug_fa_key", "flug_al_key")


def _flug_einst(schl):
    if schl in FLUG_GEHEIM:
        w = (_geheim.lesen(schl) or "").strip()
        if w:
            return w
        # Übergang: noch nicht übernommen (z. B. Datei nicht schreibbar) -> wie bisher aus der Datenbank
    return (A._einst_wert(schl) or "").strip()


def flug_zugang_uebernehmen():
    """Phase E5 (einmalig, beliebig oft aufrufbar): Zugangsschlüssel aus der Datenbank in die Geheimnis-Datei.

    Erst schreiben, dann zurücklesen – nur Zeilen, deren Wert sicher in der Datei steht, werden aus der Datenbank
    gelöscht. Bei einem Fehler wird nichts gelöscht. Gibt die NAMEN der entfernten Zeilen zurück (nie Werte).
    """
    con = db.verbindung()
    try:
        zeilen = con.execute("SELECT schluessel, wert FROM einstellungen WHERE schluessel IN (%s)"
                             % ",".join("?" * len(FLUG_GEHEIM)), FLUG_GEHEIM).fetchall()
        if not zeilen:
            return []
        vorher = _geheim.alle()
        for schl, wert in zeilen:
            w = (wert or "").strip()
            if w and not (vorher.get(schl) or "").strip():
                _geheim.schreiben(schl, w)
        nachher = _geheim.alle()
        weg = []
        for schl, wert in zeilen:
            w = (wert or "").strip()
            if not w:                                     # leere Zeile: nichts zu retten
                weg.append(schl)
            elif (nachher.get(schl) or "").strip() == w:  # sicher in der Datei angekommen
                weg.append(schl)
            elif (vorher.get(schl) or "").strip() and nachher.get(schl) == vorher.get(schl):
                weg.append(schl)                          # Datei hatte schon einen Wert – der gilt, DB-Zeile ist veraltet
        if weg:
            con.executemany("DELETE FROM einstellungen WHERE schluessel = ?", [(s,) for s in weg])
            con.commit()
        return weg
    finally:
        con.close()


try:   # beim Start: Übernahme – ein Fehler darf den Kalender nie aufhalten, gelöscht wird dann nichts
    _uebernommen = flug_zugang_uebernehmen()
    if _uebernommen:
        print("Flug-Zugang in Geheimnis-Datei übernommen:", ", ".join(_uebernommen), flush=True)
except Exception as _e:   # nur die Art des Fehlers melden, nie Werte
    print("Flug-Zugang: Übernahme in Geheimnis-Datei nicht möglich (" + type(_e).__name__ + ") – bleibt vorerst in der Datenbank.", flush=True)


def flug_eingerichtet():
    return {"lufthansa": bool(_flug_einst("flug_lh_id") and _flug_einst("flug_lh_geheim")),
            "flightaware": bool(_flug_einst("flug_fa_key")),
            "airlabs": bool(_flug_einst("flug_al_key")),
            "aviationstack": bool(_flug_einst("flug_avs_key"))}


def _lh_token():
    import requests
    if _LH_TOKEN["wert"] and _time.time() < _LH_TOKEN["bis"]:
        return _LH_TOKEN["wert"]
    r = requests.post("https://api.lufthansa.com/v1/oauth/token", timeout=15,
                      data={"client_id": _flug_einst("flug_lh_id"), "client_secret": _flug_einst("flug_lh_geheim"),
                            "grant_type": "client_credentials"})
    r.raise_for_status()
    d = r.json()
    _LH_TOKEN.update(wert=d["access_token"], bis=_time.time() + max(60, int(d.get("expires_in", 3600)) - 120))
    return _LH_TOKEN["wert"]


def _zeit(x):
    """„2026-11-19T11:25“ -> „11:25“ (oder None)."""
    return x[11:16] if isinstance(x, str) and len(x) >= 16 else None


def _minuten(a, b):
    try:
        return round((_datetime.fromisoformat(b[:16]) - _datetime.fromisoformat(a[:16])).total_seconds() / 60)
    except Exception:
        return None


def _lh_status(code, nummer, tag):
    import requests
    r = requests.get(f"https://api.lufthansa.com/v1/operations/flightstatus/{code}{int(nummer):03d}/{tag.isoformat()}",
                     headers={"Authorization": "Bearer " + _lh_token(), "Accept": "application/json"}, timeout=15)
    if r.status_code == 404:
        return None
    r.raise_for_status()
    fl = r.json().get("FlightStatusResource", {}).get("Flights", {}).get("Flight")
    if isinstance(fl, list):
        fl = fl[0] if fl else None
    if not fl:
        return None

    def seite(s):
        s = s or {}
        plan = (s.get("ScheduledTimeLocal") or {}).get("DateTime")
        ist = (s.get("ActualTimeLocal") or {}).get("DateTime")
        erw = (s.get("EstimatedTimeLocal") or {}).get("DateTime")
        term = s.get("Terminal") or {}
        return {"flughafen": s.get("AirportCode"), "plan": _zeit(plan), "erwartet": _zeit(erw), "ist": _zeit(ist),
                "verspaetung": _minuten(plan, ist or erw) if plan and (ist or erw) else None,
                "terminal": term.get("Name"), "gate": term.get("Gate"),
                "zeitstatus": (s.get("TimeStatus") or {}).get("Code")}
    st = (fl.get("FlightStatus") or {}).get("Code")
    return {"quelle": "Lufthansa", "status": {"CD": "annulliert", "DP": "gestartet", "LD": "gelandet", "RT": "umgeleitet"}.get(st, "geplant"),
            "ab": seite(fl.get("Departure")), "an": seite(fl.get("Arrival"))}


def _avs_status(code, nummer, tag):
    import requests
    monat = f"flug_avs_{_date.today():%Y_%m}"
    zahl = int(A._einst_wert(monat) or 0)
    grenze = int(A._einst_wert("flug_avs_grenze") or 95)
    if zahl >= grenze:
        return {"quelle": "aviationstack", "fehler": f"Monatsgrenze erreicht ({zahl} von {grenze} Abfragen)."}
    con = db.verbindung()
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", (monat, str(zahl + 1)))
    con.commit()
    con.close()
    r = requests.get("http://api.aviationstack.com/v1/flights",   # kostenlose Stufe: nur http
                     params={"access_key": _flug_einst("flug_avs_key"), "flight_iata": f"{code}{nummer}"}, timeout=15)
    r.raise_for_status()
    d = r.json()
    if d.get("error"):
        return {"quelle": "aviationstack", "fehler": str((d["error"] or {}).get("message") or d["error"])[:120]}
    liste = [f for f in d.get("data") or [] if f.get("flight_date") == tag.isoformat()] or (d.get("data") or [])[:1]
    if not liste:
        return None
    f = liste[0]

    def seite(s):
        s = s or {}
        return {"flughafen": s.get("iata"), "plan": _zeit(s.get("scheduled")), "erwartet": _zeit(s.get("estimated")),
                "ist": _zeit(s.get("actual")), "verspaetung": s.get("delay"), "terminal": s.get("terminal"), "gate": s.get("gate")}
    return {"quelle": "aviationstack", "status": {"scheduled": "geplant", "active": "in der Luft", "landed": "gelandet",
                                                   "cancelled": "annulliert", "diverted": "umgeleitet", "incident": "Zwischenfall"}
            .get(f.get("flight_status"), "geplant"), "ab": seite(f.get("departure")), "an": seite(f.get("arrival"))}


# 22.11.2026 (Lufthansa-Anmeldung weiter geschlossen): FlightAware AeroAPI, Tarif „Personal“ – keine Grundgebühr,
# 5 $ Gratis-Guthaben pro Monat, 0,005 $ je Abfrage (≈ 1000 Abfragen). Alle Airlines weltweit. Eine feste Monatsgrenze
# (Standard 800) hält den Kalender sicher im Gratis-Bereich. Gesendet wird nur Flugnummer und Zeitraum.
FA_GRENZE_STANDARD = 800


def fa_zaehler():
    return int(A._einst_wert(f"flug_fa_{_date.today():%Y_%m}") or 0), int(A._einst_wert("flug_fa_grenze") or FA_GRENZE_STANDARD)


def _fa_lokal(utc, zone):
    """„2026-11-22T17:45:00Z“ + „Europe/Warsaw“ -> „18:45“ (Ortszeit des Flughafens, wie Google/FlightAware)."""
    if not utc:
        return None
    try:
        from zoneinfo import ZoneInfo
        t = _datetime.fromisoformat(utc.replace("Z", "+00:00"))
        return t.astimezone(ZoneInfo(zone)).strftime("%H:%M") if zone else t.strftime("%H:%M")
    except Exception:
        return None


def _fa_auswerten(fluege, tag):
    """AeroAPI-Antwort (Liste „flights“) -> Flug am Ortstag „tag“ im gemeinsamen Format (wie Lufthansa/aviationstack)."""
    from zoneinfo import ZoneInfo

    def ortstag(f):
        o = f.get("origin") or {}
        try:
            t = _datetime.fromisoformat((f.get("scheduled_out") or f.get("scheduled_off") or "").replace("Z", "+00:00"))
            return t.astimezone(ZoneInfo(o.get("timezone") or "UTC")).date()
        except Exception:
            return None
    passend = [f for f in fluege or [] if ortstag(f) == tag]
    if not passend:
        return None
    f = passend[0]

    def seite(s, plan, erw, ist, verz, term, gate):
        s = s or {}
        z = s.get("timezone")
        return {"flughafen": s.get("code_iata") or s.get("code"), "plan": _fa_lokal(f.get(plan), z),
                "erwartet": _fa_lokal(f.get(erw), z), "ist": _fa_lokal(f.get(ist), z),
                "verspaetung": round(f[verz] / 60) if isinstance(f.get(verz), (int, float)) else None,
                "terminal": f.get(term), "gate": f.get(gate)}
    if f.get("cancelled"):
        status = "annulliert"
    elif f.get("diverted"):
        status = "umgeleitet"
    elif f.get("actual_in") or f.get("actual_on"):
        status = "gelandet"
    elif f.get("actual_off") or f.get("actual_out"):
        status = "gestartet"
    else:
        status = "geplant"
    return {"quelle": "FlightAware", "status": status,
            "ab": seite(f.get("origin"), "scheduled_out", "estimated_out", "actual_out", "departure_delay", "terminal_origin", "gate_origin"),
            "an": seite(f.get("destination"), "scheduled_in", "estimated_in", "actual_in", "arrival_delay", "terminal_destination", "gate_destination")}


def _fa_status(code, nummer, tag):
    import requests
    zahl, grenze = fa_zaehler()
    if zahl >= grenze:
        return {"quelle": "FlightAware", "fehler": f"Monatsgrenze erreicht ({zahl} von {grenze} Abfragen)."}
    con = db.verbindung()
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)",
                (f"flug_fa_{_date.today():%Y_%m}", str(zahl + 1)))
    con.commit()
    con.close()
    von = _datetime.combine(tag - _timedelta(days=1), _datetime.min.time())
    r = requests.get(f"https://aeroapi.flightaware.com/aeroapi/flights/{code}{nummer}",
                     params={"ident_type": "designator", "start": von.strftime("%Y-%m-%dT%H:%M:%SZ"),
                             "end": (von + _timedelta(days=3)).strftime("%Y-%m-%dT%H:%M:%SZ"), "max_pages": 1},
                     headers={"x-apikey": _flug_einst("flug_fa_key"), "Accept": "application/json"}, timeout=15)
    if r.status_code in (401, 403):
        return {"quelle": "FlightAware", "fehler": "Schlüssel wird nicht angenommen."}
    if r.status_code == 404:
        return None
    r.raise_for_status()
    return _fa_auswerten(r.json().get("flights"), tag)


# 22.11.2026: AirLabs (airlabs.co) – Gratis-Tarif ohne Kreditkarte, liefert Gate, Terminal, Verspätung, geplante/erwartete/
# tatsächliche Zeiten in Ortszeit (Test LH1347 stimmte genau mit Google überein). Liefert nur den „nächstgelegenen“ Flug
# zur Nummer – passt das Datum nicht, gilt es als „keine Daten“ und der nächste Dienst (aviationstack) darf ran.
AL_GRENZE_STANDARD = 900


def al_zaehler():
    return int(A._einst_wert(f"flug_al_{_date.today():%Y_%m}") or 0), int(A._einst_wert("flug_al_grenze") or AL_GRENZE_STANDARD)


def _al_auswerten(f, tag):
    if not f or (f.get("dep_time") or "")[:10] != tag.isoformat():
        return None

    def hm(x):
        return x[11:16] if isinstance(x, str) and len(x) >= 16 else None
    st = f.get("status")
    status = {"landed": "gelandet", "en-route": "in der Luft", "active": "in der Luft", "cancelled": "annulliert",
              "diverted": "umgeleitet", "scheduled": "geplant"}.get(st, "geplant")
    if status == "geplant" and f.get("dep_actual"):
        status = "gestartet"

    def seite(p):
        return {"flughafen": f.get(p + "_iata"), "plan": hm(f.get(p + "_time")), "erwartet": hm(f.get(p + "_estimated")),
                "ist": hm(f.get(p + "_actual")), "verspaetung": f.get(p + "_delayed"),
                "terminal": f.get(p + "_terminal"), "gate": f.get(p + "_gate")}
    # 03.12.2026: „hex“ = feste Funk-Kennung des Flugzeugs – damit findet adsb.fi die Live-Position sicher
    return {"quelle": "AirLabs", "status": status, "ab": seite("dep"), "an": seite("arr"), "hex": f.get("hex")}


def _al_status(code, nummer, tag):
    import requests
    zahl, grenze = al_zaehler()
    if zahl >= grenze:
        return {"quelle": "AirLabs", "fehler": f"Monatsgrenze erreicht ({zahl} von {grenze} Abfragen)."}
    con = db.verbindung()
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)",
                (f"flug_al_{_date.today():%Y_%m}", str(zahl + 1)))
    con.commit()
    con.close()
    r = requests.get("https://airlabs.co/api/v9/flight", params={"flight_iata": f"{code}{nummer}", "api_key": _flug_einst("flug_al_key")},
                     timeout=15)
    r.raise_for_status()
    d = r.json()
    if d.get("error"):
        return {"quelle": "AirLabs", "fehler": str((d["error"] or {}).get("message") or d["error"])[:120]}
    return _al_auswerten(d.get("response"), tag)


def flug_status(code, nummer, tag):
    """Echte Flugdaten – nur rund um den Flugtag (Lufthansa: gestern bis +5 Tage; aviationstack: Vortag bis Flugtag,
    um die 100 Abfragen zu schonen). 10 Minuten gemerkt. None = nicht verfügbar."""
    heute = _date.today()
    ein = flug_eingerichtet()
    # 22.11.2026: Dienste der Reihe nach – Lufthansa (nur LH-Gruppe), FlightAware, AirLabs, aviationstack. Liefert einer
    # nichts oder ist seine Monatsgrenze erreicht, fragt der Kalender den nächsten (Reserve).
    tage = (tag - heute).days
    dienste = []
    if code in LH_GRUPPE and ein["lufthansa"] and -1 <= tage <= 5:
        dienste.append(_lh_status)
    if -1 <= tage <= 1:
        dienste += [fn for an, fn in ((ein["flightaware"], _fa_status), (ein["airlabs"], _al_status),
                                      (ein["aviationstack"], _avs_status)) if an]
    if not dienste:
        return None
    schl = (code, nummer, tag.isoformat())
    alt = _FLUG_CACHE.get(schl)
    if alt and _time.time() - alt[0] < 600:
        return alt[1]
    daten = None
    for fn in dienste[:2]:   # höchstens zwei Dienste je Antippen (Guthaben schonen)
        try:
            daten = fn(code, nummer, tag)
        except Exception:
            daten = None
        if daten and not daten.get("fehler"):
            break
    _FLUG_CACHE[schl] = (_time.time(), daten)
    return daten


A.app.jinja_env.globals.update(flug_dienst=flug_dienst)


@A.app.route("/flug/entscheidung", methods=["POST"])
@login_required
def neu_flug_entscheidung():
    """Antwort auf „Flugdaten-Dienst nutzen?“ (nur Eltern). ja -> zur Einrichtung."""
    from flask import jsonify
    if not current_user.ist_eltern:
        return jsonify({"fehler": "Das entscheiden die Eltern."}), 403
    w = (request.get_json(silent=True) or {}).get("antwort") or request.form.get("antwort")
    if w not in ("ja", "nein", "fragen"):
        return jsonify({"fehler": "ja oder nein"}), 400
    con = db.verbindung()
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('flug_dienst', ?)", (w,))
    con.commit()
    con.close()
    return jsonify({"ok": True, "weiter": "/flugdaten" if w == "ja" and not any(flug_eingerichtet().values()) else None})


def _zugang_speichern(con, schl, wert):
    """Phase E5: Zugangsschlüssel nur in die Geheimnis-Datei. Leer = unverändert lassen. False bei Schreibfehler."""
    v = (wert or "").strip()[:200]
    if not v:
        return True
    try:
        _geheim.schreiben(schl, v)
    except OSError:
        _flash("⚠️ Zugang konnte nicht gespeichert werden (Datei nicht schreibbar).")
        return False
    con.execute("DELETE FROM einstellungen WHERE schluessel = ?", (schl,))   # alte Kopie aus der Datenbank weg
    return True


@A.app.route("/flugdaten", methods=["GET", "POST"])
@login_required
def neu_flugdaten():
    from flask import jsonify
    _nur_eltern()
    if request.method == "POST":
        aktion = request.form.get("aktion")
        con = db.verbindung()
        if aktion == "lufthansa":
            ok = all([_zugang_speichern(con, k, request.form.get(k)) for k in ("flug_lh_id", "flug_lh_geheim")])
            _LH_TOKEN.update(wert=None, bis=0.0)
            if ok:
                _flash("Lufthansa-Zugang gespeichert. Tipp: „Verbindung testen“.")
        elif aktion == "aviationstack":
            ok = _zugang_speichern(con, "flug_avs_key", request.form.get("flug_avs_key"))
            g = request.form.get("flug_avs_grenze", "")
            if g.isdigit() and 1 <= int(g) <= 100000:
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('flug_avs_grenze', ?)", (g,))
            if ok:
                _flash("aviationstack-Zugang gespeichert.")
        elif aktion == "flightaware":   # 22.11.2026
            ok = _zugang_speichern(con, "flug_fa_key", request.form.get("flug_fa_key"))
            g = request.form.get("flug_fa_grenze", "")
            if g.isdigit() and 1 <= int(g) <= 1000:   # mehr als 1000 kostet Geld
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('flug_fa_grenze', ?)", (g,))
            if ok:
                _flash("FlightAware-Zugang gespeichert. Tipp: „Verbindung testen“.")
        elif aktion == "airlabs":   # 22.11.2026
            ok = _zugang_speichern(con, "flug_al_key", request.form.get("flug_al_key"))
            g = request.form.get("flug_al_grenze", "")
            if g.isdigit() and 1 <= int(g) <= 100000:
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('flug_al_grenze', ?)", (g,))
            if ok:
                _flash("AirLabs-Zugang gespeichert. Tipp: „Verbindung testen“.")
        elif aktion in ("lufthansa_weg", "aviationstack_weg", "flightaware_weg", "airlabs_weg"):
            schl = {"lufthansa_weg": ("flug_lh_id", "flug_lh_geheim"), "aviationstack_weg": ("flug_avs_key",),
                    "flightaware_weg": ("flug_fa_key",), "airlabs_weg": ("flug_al_key",)}[aktion]
            con.executemany("DELETE FROM einstellungen WHERE schluessel = ?", [(s,) for s in schl])   # Reste aus der Zeit vor E5
            try:
                _geheim.loeschen(*schl)
                _flash("Zugang entfernt.")
            except OSError:
                _flash("⚠️ Zugang konnte nicht entfernt werden (Datei nicht schreibbar).")
            _LH_TOKEN.update(wert=None, bis=0.0)
        elif aktion == "dienst":
            w = request.form.get("flug_dienst")
            if w in ("ja", "nein", "fragen"):
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('flug_dienst', ?)", (w,))
                _flash("Gespeichert.")
        if any(flug_eingerichtet().values()) and A._einst_wert("flug_dienst") is None:
            con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('flug_dienst', 'ja')")
        con.commit()
        con.close()
        _FLUG_CACHE.clear()
        return _redirect("/flugdaten")
    if request.args.get("test") in ("lufthansa", "aviationstack", "flightaware", "airlabs"):
        try:
            if request.args["test"] == "airlabs":
                d = _al_status("LH", "400", _date.today())
                if d and d.get("fehler"):
                    return jsonify({"ok": False, "text": "⚠️ " + d["fehler"]})
                return jsonify({"ok": True, "text": "✅ Verbindung klappt (1 Abfrage verbraucht)"
                                + (f" – LH 400 heute: {d['status']}, Abflug {d['ab']['plan']}" if d else ".")})
            if request.args["test"] == "flightaware":
                d = _fa_status("LH", "400", _date.today())
                if d and d.get("fehler"):
                    return jsonify({"ok": False, "text": "⚠️ " + d["fehler"]})
                return jsonify({"ok": True, "text": "✅ Verbindung klappt (1 Abfrage verbraucht)"
                                + (f" – LH 400 heute: {d['status']}, Abflug {d['ab']['plan']}" if d else ".")})
            if request.args["test"] == "lufthansa":
                _LH_TOKEN.update(wert=None, bis=0.0)
                _lh_token()
                d = _lh_status("LH", "400", _date.today())
                return jsonify({"ok": True, "text": "✅ Verbindung klappt" + (f" – LH 400 heute: {d['status']}, Abflug {d['ab']['plan']}" if d else ".")})
            d = _avs_status("LH", "400", _date.today())
            if d and d.get("fehler"):
                return jsonify({"ok": False, "text": "⚠️ " + d["fehler"]})
            return jsonify({"ok": True, "text": "✅ Verbindung klappt (1 Abfrage verbraucht)."})
        except Exception as e:
            return jsonify({"ok": False, "text": "⚠️ Hat nicht geklappt: " + str(e)[:160]})
    return render_template("neu_flugdaten.html", dienst=flug_dienst(), ein=flug_eingerichtet(),
                           avs_zahl=int(A._einst_wert(f"flug_avs_{_date.today():%Y_%m}") or 0),
                           avs_grenze=int(A._einst_wert("flug_avs_grenze") or 95),
                           fa_zahl=fa_zaehler()[0], fa_grenze=fa_zaehler()[1],
                           al_zahl=al_zaehler()[0], al_grenze=al_zaehler()[1])

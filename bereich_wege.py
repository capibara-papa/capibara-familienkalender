"""Bereich wege – aus neu_funktionen.py herausgelöst am 26.11.2026 (Neuordnung).

Wird am Ende von neu_funktionen.py geladen; Importe rechnet werkzeuge/bereich_verschieben.py aus.
"""

# --- Importe aus anderen Teilen (automatisch, werkzeuge/bereich_verschieben.py) ---
import app as A
import db
import re as _re
import threading as _threading
import time as _time
from bereich_termine import (dienst_folgen)  # noqa: E501
from datetime import date as _date
from datetime import timedelta as _timedelta
from flask import flash as _flash
from flask import redirect as _redirect
from flask import request
from flask_login import login_required
from neu_funktionen import (_nur_eltern)  # noqa: E501
# --- Ende der automatischen Importe ---

def orte_vorschlaege():
    """Früher benutzte Adressen (eigene und aus eingebundenen Kalendern) als Vorschläge, die häufigsten zuerst."""
    try:
        con = db.verbindung()
        l = [z[0] for z in con.execute(
            "SELECT ort FROM (SELECT ort FROM termine WHERE coalesce(ort, '') != '' UNION ALL "
            "SELECT ort FROM externe_termine WHERE coalesce(ort, '') != '') GROUP BY ort ORDER BY count(*) DESC LIMIT 60")]
        con.close()
        return l
    except Exception:
        return []


A.app.jinja_env.globals.update(orte_vorschlaege=orte_vorschlaege)


def ort_speichern(tid, wert):
    """Adresse eines Termins setzen (leer = keine)."""
    w = (wert or "").strip()[:200] or None
    con = db.verbindung()
    con.execute("UPDATE termine SET ort = ? WHERE id = ?", (w, tid))
    con.commit()
    con.close()


A.ort_speichern = ort_speichern


# ---------------------------------------------------------------------------
# test003 (Wunsch 16.11.): Wegzeit von zu Hause im Hintergrund berechnen.
# Adressen werden über OpenStreetMap gefunden (Nominatim, höchstens 1 Anfrage/s), die Strecke über OSRM.
# Die Zuhause-Adresse geht nur einmal zum Finden hinaus; danach nur noch Koordinaten. Alles wird gemerkt.
# ---------------------------------------------------------------------------
_OSM_KOPF = {"User-Agent": "Familienkalender/1.0 (privat)"}
_WEG = {"zuletzt": 0.0, "laeuft": False}


def weg_einstellungen():
    return {"adresse": A._einst_wert("zuhause_adresse") or "", "gefunden": A._einst_wert("zuhause_gefunden") or "",
            "lat": A._einst_wert("zuhause_lat"), "lon": A._einst_wert("zuhause_lon"),
            "an": A._einst_wert("wegzeit_an") != "0", "puffer": int(A._einst_wert("wegzeit_puffer") or 10)}


def _ort_normal(ort):
    return " ".join((ort or "").replace("\\,", ",").split())[:200]


def _geo_varianten(ort):
    """Erst die ganze Adresse, dann kürzere Varianten (Hallen-Namen finden OSM nicht immer)."""
    teile = [p.strip() for p in _ort_normal(ort).split(",") if p.strip()]
    ohne_doppel = []
    for p in teile:
        if p.lower() not in [x.lower() for x in ohne_doppel]:
            ohne_doppel.append(p)
    v = [", ".join(ohne_doppel)]
    for i in range(1, len(ohne_doppel)):
        v.append(", ".join(ohne_doppel[i:]))
    mit_zahl = [p for p in ohne_doppel if _re.search(r"\d", p)]
    if mit_zahl:
        v.append(", ".join(mit_zahl))
    aus = []
    for x in v:
        if x and x not in aus:
            aus.append(x)
    return aus[:5]


def _geo(ort):
    import requests
    for q in _geo_varianten(ort):
        if _time.time() - _WEG.get("nominatim", 0) < 1.1:
            _time.sleep(1.1)
        _WEG["nominatim"] = _time.time()
        r = requests.get("https://nominatim.openstreetmap.org/search", params={"q": q, "format": "json", "limit": 1, "countrycodes": "de,nl,be,at,ch,dk,fr"},
                         headers=_OSM_KOPF, timeout=10)
        r.raise_for_status()
        j = r.json()
        if j:
            return float(j[0]["lat"]), float(j[0]["lon"]), j[0].get("display_name", "")[:160]
    return None


def _route_minuten(lat1, lon1, lat2, lon2):
    import requests
    r = requests.get(f"https://router.project-osrm.org/route/v1/driving/{lon1},{lat1};{lon2},{lat2}",
                     params={"overview": "false"}, headers=_OSM_KOPF, timeout=12)
    r.raise_for_status()
    j = r.json()
    if j.get("code") != "Ok" or not j.get("routes"):
        return None
    return round(j["routes"][0]["duration"] / 60), round(j["routes"][0]["distance"] / 1000, 1)


def ort_passt(ort):
    """Nur echte Adressen: keine Flughafen-Kürzel (FRA), keine sehr kurzen Angaben."""
    o = _ort_normal(ort)
    return len(o) >= 6 and not _re.fullmatch(r"[A-Z]{3}", o.strip())


def zuhause_setzen(adresse):
    """Zuhause-Adresse finden und merken; alle berechneten Wegzeiten verfallen dann."""
    adresse = (adresse or "").strip()[:200]
    con = db.verbindung()
    try:
        if not adresse:
            for k in ("zuhause_adresse", "zuhause_gefunden", "zuhause_lat", "zuhause_lon"):
                con.execute("DELETE FROM einstellungen WHERE schluessel = ?", (k,))
            con.execute("DELETE FROM ortszeiten")
            con.commit()
            return None
        g = _geo(adresse)
        con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('zuhause_adresse', ?)", (adresse,))
        if g:
            for k, v in (("zuhause_lat", str(g[0])), ("zuhause_lon", str(g[1])), ("zuhause_gefunden", g[2])):
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", (k, v))
        con.execute("DELETE FROM ortszeiten")
        con.commit()
        return g
    finally:
        con.close()


def wegzeiten_berechnen(hoechstens=12):
    """Fehlende Wegzeiten für Termine der nächsten 21 Tage (eigene und eingebundene) berechnen."""
    e = weg_einstellungen()
    if not e["an"] or not e["lat"]:
        return 0
    con = db.verbindung()
    try:
        bis = (_date.today() + _timedelta(days=21)).isoformat()
        orte = [z[0] for z in con.execute(
            "SELECT DISTINCT ort FROM (SELECT ort, start FROM termine UNION ALL SELECT ort, start FROM externe_termine) "
            "WHERE coalesce(ort, '') != '' AND substr(start, 1, 10) BETWEEN date('now') AND ?", (bis,))]
        bekannt = {z[0] for z in con.execute("SELECT ort FROM ortszeiten WHERE fehler IS NULL OR stand >= datetime('now', '-7 days')")}
        neu = 0
        for ort in orte:
            o = _ort_normal(ort)
            if neu >= hoechstens or o in bekannt or not ort_passt(o):
                continue
            neu += 1
            try:
                g = _geo(o)
                if not g:
                    con.execute("INSERT OR REPLACE INTO ortszeiten (ort, fehler) VALUES (?, 'nicht gefunden')", (o,))
                else:
                    r = _route_minuten(float(e["lat"]), float(e["lon"]), g[0], g[1])
                    con.execute("INSERT OR REPLACE INTO ortszeiten (ort, lat, lon, minuten, km, fehler) VALUES (?, ?, ?, ?, ?, ?)",
                                (o, g[0], g[1], r[0] if r else None, r[1] if r else None, None if r else "keine Strecke"))
                con.commit()
            except Exception as x:
                con.execute("INSERT OR REPLACE INTO ortszeiten (ort, fehler) VALUES (?, ?)", (o, str(x)[:120]))
                con.commit()
        return neu
    finally:
        con.close()


def ist_flugabschnitt(titel):
    """„✈ LH 172 FRA–BER“: ein Flug-Abschnitt (keine Abfahrt von zu Hause). Briefing/Training am Flughafen zählen nicht."""
    t = titel or ""
    return t.lstrip().startswith("✈") or bool(_re.search(r"\b[A-Z]{3}\s*[–—-]\s*[A-Z]{3}\b", t))


def wegzeiten_anwenden(zeilen):
    """Kalender: Termine mit Adresse bekommen die berechnete Fahrzeit (+ Puffer), wenn keine eigene/Regel gesetzt ist."""
    e = weg_einstellungen()
    if not e["an"] or not e["lat"]:
        return zeilen
    try:
        con = db.verbindung()
        zeiten = {z["ort"]: z for z in con.execute("SELECT * FROM ortszeiten WHERE minuten IS NOT NULL")}
        con.close()
    except Exception:
        return zeilen
    for z in zeilen:
        if z.get("fahrzeit") or z.get("ganztaegig") or not z.get("ort"):
            continue
        if ist_flugabschnitt(z.get("titel")):   # Wunsch 17.11.: beim Flug ist man schon am Flughafen
            continue
        w = zeiten.get(_ort_normal(z["ort"]))
        if w and w["km"] is not None and w["km"] <= 300:
            z["fahrzeit"] = int(5 * round((w["minuten"] + e["puffer"]) / 5))
            z["fahrzeit_auto"] = True
    return zeilen


@A.app.before_request
def _wegzeit_hintergrund():
    if request.method != "GET" or request.path not in ("/", "/woche") or _WEG["laeuft"]:
        return
    if _time.time() - _WEG["zuletzt"] < 120:
        return
    _WEG["zuletzt"], _WEG["laeuft"] = _time.time(), True

    def arbeit():
        try:
            wegzeiten_berechnen()
        except Exception:
            pass
        finally:
            _WEG["laeuft"] = False
    _threading.Thread(target=arbeit, daemon=True).start()


@A.app.route("/zuhause", methods=["POST"])
@login_required
def neu_zuhause():
    _nur_eltern()
    con = db.verbindung()
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('wegzeit_an', ?)", ("1" if request.form.get("an") else "0",))
    # 29.11.2026: 🚗 „Jetzt losfahren!“ (bereich_losfahren.py) – Schalter + Vorlauf stehen im selben Formular
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('losfahren_an', ?)", ("1" if request.form.get("losfahren_an") else "0",))
    v = request.form.get("losfahren_vorlauf", "")
    if v in ("0", "5", "10", "15"):
        con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('losfahren_vorlauf', ?)", (v,))
    p = request.form.get("puffer", "")
    if p.isdigit() and 0 <= int(p) <= 60:
        con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('wegzeit_puffer', ?)", (p,))
    con.commit()
    con.close()
    neu = (request.form.get("adresse") or "").strip()
    if neu != weg_einstellungen()["adresse"]:
        try:
            g = zuhause_setzen(neu)
            _flash(("🏠 Zuhause gefunden: " + g[2]) if g else ("Zuhause-Adresse entfernt." if not neu else
                   "⚠️ Die Adresse wurde nicht gefunden – bitte Straße, Hausnummer und Ort prüfen."))
        except Exception:
            _flash("⚠️ Der Kartendienst ist gerade nicht erreichbar – bitte später noch einmal speichern.")
        _WEG["zuletzt"] = 0.0
    else:
        _flash("Gespeichert.")
    return _redirect("/personen#zuhause")


A.app.jinja_env.globals.update(weg_einstellungen=weg_einstellungen)


A._termine_aufbereiten = lambda zeilen: dienst_folgen(wegzeiten_anwenden(zeilen))

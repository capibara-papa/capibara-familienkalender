"""
bereich_losfahren.py – 🚗 „Jetzt losfahren!“ aufs Handy (29.11.2026; Recherche „andere Kalender“, Platz 5, Vorbild Apple Kalender
„Zeit zum Aufbrechen“).

WIE:   Für jeden Termin von heute mit Fahrzeit (selbst eingetragen, Fahrzeit-Regel des eingebundenen Kalenders oder automatisch
       aus Adresse + Zuhause berechnet – genau wie „🚗 Abfahrt …“ in der Wochenansicht) wird die Abfahrt ausgerechnet.
       Ein paar Minuten vorher (Vorlauf, Standard 5) geht EINMAL eine ntfy-Nachricht an die Person des Termins
       (Familien-Termin: an alle): „🚗 Jetzt losfahren: Training um 17:00 · 25 Min. Fahrt“.
WANN:  erinnerung_senden.py ruft losfahren_versenden() jede Minute auf (Zeitgeber familie-erinnerung.timer).
EINST: Personen & Zuhause → Karte „🏠 Zuhause“: Schalter „Jetzt losfahren“ + Vorlauf.
"""
from datetime import date as _date
from datetime import datetime as _dt
from datetime import timedelta as _td

import app as A
import db
import kern_termine as KT  # D3: Termine eines Zeitraums nur hier lesen

VORLAUF = [0, 5, 10, 15]
NACHLAUF_MIN = 10   # bis 10 Min. nach der Abfahrt wird noch geschickt (z. B. wenn der Rechner gerade neu gestartet ist)


def los_einstellungen():
    try:
        v = int(A._einst_wert("losfahren_vorlauf") or 5)
    except ValueError:
        v = 5
    return {"an": A._einst_wert("losfahren_an") != "0", "vorlauf": v if v in VORLAUF else 5}


def ist_bereitschaft(titel):
    """📟 Standby / Reserve / Bereitschaft (Dienstplan) – dort fährt man nicht los, sondern wartet auf den Anruf."""
    t = (titel or "").lower()
    return t.lstrip().startswith("📟") or any(w in t for w in ("standby", "stand-by", "bereitschaft", "reserve", "(sb_"))


def heutige_fahrten(heute=None):
    """[{key, titel, beginn (datetime), abfahrt (datetime), fahrzeit, personen [ids] oder [] (= alle)}] für heute."""
    heute = heute or _date.today()
    iso = heute.isoformat()
    # D3 (29.11.2026): Termine kommen aus kern_termine (Serienregel an einer Stelle). Müll-Kalender bleiben draußen (Tonne ≠ losfahren).
    zeilen = []
    for z in KT.termine_zeitraum(heute, heute, nur_mit_uhrzeit=True, ohne_muell=True):
        z["_art"] = z["art"]
        if z["art"] == "e":
            z["person_id"] = z["personen"][0] if z["personen"] else None   # wie bisher: Person des eingebundenen Kalenders
        zeilen.append(z)
    zeilen = A._termine_aufbereiten(zeilen)   # Wegzeiten + Fahrzeit-Regeln wie in der Wochenansicht
    raus = []
    for z in zeilen:
        f = z.get("fahrzeit")
        s = (z.get("start") or "").replace("T", " ")
        if not f or len(s) < 16 or s[11:16] == "00:00":
            continue
        if ist_bereitschaft(z.get("titel")):   # Standby/Bereitschaft: man wartet zu Hause – kein „Losfahren“ (nachts!)
            continue
        try:
            beginn = _dt.fromisoformat(s[:16])
        except ValueError:
            continue
        pers = list(z["personen"])   # termin_personen, sonst person_id (eingebunden: Person des Kalenders)
        raus.append({"key": f"los|{z['_art']}|{(z.get('titel') or '')[:60]}|{iso}|{s[11:16]}", "titel": z.get("titel") or "Termin",
                     "beginn": beginn, "abfahrt": beginn - _td(minutes=int(f)), "fahrzeit": int(f), "personen": pers})
    return sorted(raus, key=lambda x: x["abfahrt"])


def losfahren_texte(f):
    return (f"🚗 Jetzt losfahren: {f['titel']}",
            f"Beginn {f['beginn']:%H:%M} Uhr · {f['fahrzeit']} Min. Fahrt · Abfahrt {f['abfahrt']:%H:%M} Uhr")


def losfahren_versenden(jetzt=None, senden=None):
    """Fällige „Jetzt losfahren“-Nachrichten einmalig verschicken. Gibt die Anzahl gesendeter Nachrichten zurück."""
    e = los_einstellungen()
    if not e["an"] or not A.ntfy_einstellungen()["aktiv"]:
        return 0
    jetzt = jetzt or _dt.now()
    senden = senden or A.ntfy_senden
    kanaele = A.ntfy_kanaele()
    con = db.verbindung()
    con.execute("CREATE TABLE IF NOT EXISTS ntfy_gesendet (schluessel TEXT PRIMARY KEY, "
                "zeit TEXT NOT NULL DEFAULT (datetime('now','localtime')))")
    n = 0
    try:
        for f in heutige_fahrten(jetzt.date()):
            if not (f["abfahrt"] - _td(minutes=e["vorlauf"]) <= jetzt <= f["abfahrt"] + _td(minutes=NACHLAUF_MIN)):
                continue
            ziele = [k for k in kanaele if k["id"] in f["personen"]] if f["personen"] else kanaele
            titel, text = losfahren_texte(f)
            for k in ziele:
                schl = f["key"] + "|" + str(k["id"])
                if con.execute("SELECT 1 FROM ntfy_gesendet WHERE schluessel = ?", (schl,)).fetchone():
                    continue
                if senden(titel, text, True, k["kanal"]):
                    con.execute("INSERT OR IGNORE INTO ntfy_gesendet (schluessel) VALUES (?)", (schl,))
                    con.commit()
                    n += 1
    finally:
        con.close()
    return n


A.app.jinja_env.globals.update(los_einstellungen=los_einstellungen, LOS_VORLAUF=VORLAUF)

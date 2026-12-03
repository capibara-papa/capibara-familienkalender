from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
import requests
import icalendar
import recurring_ical_events
import db
import kern_abgleich  # E1: nur bei echten Änderungen schreiben

TZ = ZoneInfo("Europe/Berlin")


# 21.11.2026 (Wunsch): nicht jeder Kalender muss alle 30 Minuten geholt werden. Der Abgleich (familie-sync) läuft
# weiter alle 30 Minuten, holt aber nur die Kalender, die laut ihrem Takt dran sind.
# Takt je Quelle in einstellungen „abruf_takt_q<ID>“; ohne Eintrag: Müll montags, alles andere alle 30 Minuten.
TAKTE = {"30": "alle 30 Minuten", "60": "stündlich", "tag": "einmal am Tag", "montag": "montags einmal"}


def takt(con, q):
    z = con.execute("SELECT wert FROM einstellungen WHERE schluessel = ?", (f"abruf_takt_q{int(q['id'])}",)).fetchone()
    if z and z[0] in TAKTE:
        return z[0]
    return "montag" if ("art" in q.keys() and q["art"] == "muell") else "30"


def faellig(con, q, jetzt=None):
    """Ist diese Quelle jetzt dran? Noch nie geladen → ja. Kleiner Puffer, weil der Abgleich nie auf die Sekunde läuft."""
    jetzt = jetzt or datetime.now()
    try:
        zuletzt = datetime.strptime((q["letzte_aktualisierung"] or "")[:19], "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return True
    t = takt(con, q)
    if t == "60":
        return jetzt - zuletzt >= timedelta(minutes=55)
    if t == "tag":
        return zuletzt.date() < jetzt.date()
    if t == "montag":
        return jetzt.weekday() == 0 and zuletzt.date() < jetzt.date()
    return True


def lokal(wert):
    if isinstance(wert, datetime):
        if wert.tzinfo is not None:
            wert = wert.astimezone(TZ).replace(tzinfo=None)
        return wert, False
    return datetime(wert.year, wert.month, wert.day), True


def sync_quelle(qid):
    con = db.verbindung()
    q = con.execute("SELECT * FROM kalender_quellen WHERE id = ?", (qid,)).fetchone()
    if not q:
        con.close()
        return "Kalender nicht gefunden."
    if q["url"].strip().startswith("webuntis://"):   # 21.11.2026: Stundenplan aus WebUntis (eigene Anmeldung)
        import webuntis
        try:
            return webuntis.sync_quelle(con, q)
        finally:
            con.close()
    url = q["url"].strip()
    if url.lower().startswith("webcal://"):
        url = "https://" + url[9:]
    token = q["datei_token"] if "datei_token" in q.keys() else None
    try:
        if token:   # 21.11.2026: hochgeladene Datei direkt lesen (die gespeicherte Adresse zeigte noch auf Port 8003)
            inhalt = (Path.home() / "familie" / "daten" / "ics" / f"{token}.ics").read_bytes()
        else:
            r = requests.get(url, timeout=30, headers={"User-Agent": "Familienkalender"})
            r.raise_for_status()
            inhalt = r.content
        cal = icalendar.Calendar.from_ical(inhalt)
        von = date.today() - timedelta(days=7)
        bis = date.today() + timedelta(days=270)
        zeilen = []
        for ev in recurring_ical_events.of(cal).between(von, bis):
            titel = str(ev.get("SUMMARY", "(ohne Titel)"))
            # 26.11.2026 (Wunsch Papa): gestrichene Dienste/Flüge (z. B. „❌ Gestrichen: Standby spät“ im Dienstplan) und
            # abgesagte Termine aus eingebundenen Kalendern gar nicht erst übernehmen – eigene Einträge sind nicht betroffen
            if "gestrichen" in titel.lower() or str(ev.get("STATUS", "")).upper() == "CANCELLED":
                continue
            ort = str(ev.get("LOCATION", ""))
            # test003 (Wunsch 16.11.: „alle Infos zu den Terminen immer da“): Beschreibung und Link mitnehmen
            beschr = str(ev.get("DESCRIPTION", "") or "").strip()[:4000]
            link = str(ev.get("URL", "") or "").strip()[:500]
            start, ganz = lokal(ev.decoded("DTSTART"))
            if "DTEND" in ev:
                ende, _ = lokal(ev.decoded("DTEND"))
            elif ganz:
                ende = start + timedelta(days=1)
            else:
                ende = start
            if ganz:
                letzter = max(start, ende - timedelta(days=1))
                tag = start
                n = 0
                while tag <= letzter and n < 14:
                    zeilen.append((qid, titel, ort,
                                   tag.strftime("%Y-%m-%dT00:00"),
                                   tag.strftime("%Y-%m-%dT23:59"), 1, beschr, link))
                    tag += timedelta(days=1)
                    n += 1
            else:
                if ende < start:
                    ende = start
                zeilen.append((qid, titel, ort, start.strftime("%Y-%m-%dT%H:%M"),
                               ende.strftime("%Y-%m-%dT%H:%M"), 0, beschr, link))
        # 29.11.2026 (Phase E1): nur bei echten Änderungen schreiben – sonst laden alle Bildschirme grundlos neu
        kern_abgleich.externe_ersetzen(con, qid, zeilen)
        con.execute("UPDATE kalender_quellen SET letzte_aktualisierung = datetime('now','localtime'), "
                    "fehler = NULL, anzahl = ? WHERE id = ?", (len(zeilen), qid))
        con.commit()
        ergebnis = f"{q['name']}: {len(zeilen)} Termine geladen."
    except Exception as e:
        con.execute("UPDATE kalender_quellen SET fehler = ? WHERE id = ?",
                    (str(e)[:200], qid))
        con.commit()
        ergebnis = f"{q['name']}: Fehler beim Laden ({str(e)[:120]})"
    con.close()
    return ergebnis


def alle_aktualisieren():
    con = db.verbindung()
    ids = [z["id"] for z in con.execute("SELECT * FROM kalender_quellen").fetchall() if faellig(con, z)]   # 21.11.: Takt
    con.close()
    for qid in ids:
        print(sync_quelle(qid))


if __name__ == "__main__":
    alle_aktualisieren()

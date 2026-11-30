"""23.11.2026 (Papas Wunsch): Einmal am Tag nachsehen, ob die Lufthansa-Entwickler-Anmeldung (developer.lufthansa.com)
wieder offen ist. Ist sie offen, geht EINE Nachricht an das erste Elternteil mit Handy-Kanal (Papa) – danach nie wieder
(Merker „lh_offen_gemeldet“ in einstellungen). Läuft als Benutzer-Timer familie-lh.timer (täglich 09:00).
Gelesen werden nur die zwei öffentlichen Seiten – nichts wird gesendet außer der Handy-Nachricht.
"""
import requests

import app
import db

REGISTRIEREN = "https://developer.lufthansa.com/member/register"
START = "https://developer.lufthansa.com/"
ZU_TEXTE = ("registration is currently disabled", "registration to openapi is on hold")


def seite(url):
    r = requests.get(url, timeout=30, headers={"User-Agent": "Mozilla/5.0 (Familienkalender; Lufthansa-Anmeldung pruefen)"})
    r.raise_for_status()
    return r.text


def offen():
    """True = Anmeldung offen, False = noch zu. Fehler (Seite nicht erreichbar) werfen eine Ausnahme."""
    texte = (seite(REGISTRIEREN) + seite(START)).lower()
    return not any(t in texte for t in ZU_TEXTE)


def empfaenger():
    con = db.verbindung()
    eltern = [z[0] for z in con.execute("SELECT id FROM personen WHERE rolle = 'eltern' AND coalesce(archiviert, 0) = 0 ORDER BY id")]
    con.close()
    kanal = {k["id"]: k["kanal"] for k in app.ntfy_kanaele()}
    return next((kanal[p] for p in eltern if p in kanal), None)


def main():
    if app._einst_wert("lh_offen_gemeldet"):
        return "schon gemeldet"
    try:
        if not offen():
            return "noch geschlossen"
    except Exception as e:   # Seite nicht erreichbar: morgen wieder
        return f"nicht erreichbar ({str(e)[:80]})"
    k = empfaenger()
    if not k or not app.ntfy_senden("✈️ Lufthansa-Anmeldung ist wieder offen!",
                                     "Jetzt kostenlos registrieren: developer.lufthansa.com → Register. Danach Key und Secret im "
                                     "Kalender eintragen: ⚙️ → Kalender & Termine → ✈️ Flugdaten → Lufthansa.", True, k):
        return "offen – Nachricht ging nicht raus (morgen neuer Versuch)"
    con = db.verbindung()
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('lh_offen_gemeldet', datetime('now','localtime'))")
    con.commit()
    con.close()
    return "offen – Nachricht geschickt"


if __name__ == "__main__":
    print("Lufthansa-Anmeldung:", main())

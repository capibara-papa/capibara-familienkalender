# Schritt 64: Erinnert die Eltern jeden Sonntag per Handy (ntfy),
# eine Sicherung auf den PC herunterzuladen. Gestartet vom Zeitgeber
# familie-sicherung-erinnern.timer.
import json
import urllib.request
from datetime import datetime
from pathlib import Path

import app  # die Familienkalender-App: liefert Kanäle, Schalter und ntfy-Server

# Adresse der Sicherungsseite (Antippen der Nachricht öffnet sie, nur im Heim-WLAN)
SEITE = "http://familie.local:8000/sicherung"
# Wo die Sicherungen liegen: auf der SD-Karte und auf dem USB-Stick
PI = Path.home() / "familie" / "sicherungen"
USB = Path("/mnt/familie-usb/familie-sicherung")


def neueste(ordner):
    """Gibt die neueste Sicherungsdatei im Ordner zurück (oder None)."""
    try:
        dateien = sorted(ordner.glob("familie_*.tar.gz"))
    except OSError:
        return None
    return dateien[-1] if dateien else None


def main():
    # Handy-Erinnerungen ausgeschaltet? Dann nichts verschicken.
    if not app.ntfy_einstellungen()["aktiv"]:
        print("Handy-Erinnerungen sind ausgeschaltet, nichts gesendet.")
        return

    # Nachrichtentext zusammenbauen: letzte Sicherung + Zustand des USB-Sticks
    pi = neueste(PI)
    usb = neueste(USB)
    zeilen = []
    if pi:
        zeit = datetime.fromtimestamp(pi.stat().st_mtime).strftime("%d.%m. um %H:%M Uhr")
        zeilen.append(f"Letzte Sicherung: {zeit}")
    else:
        zeilen.append("⚠️ Keine Sicherung auf dem Pi gefunden!")
    if usb and pi and usb.name == pi.name:
        zeilen.append("USB-Stick: ✅ aktuelle Kopie vorhanden")
    else:
        zeilen.append("USB-Stick: ⚠️ keine aktuelle Kopie")
    zeilen.append("Antippen (im WLAN zu Hause), um die Sicherung auf den PC zu laden.")
    text = "\n".join(zeilen)

    # Nur an die Kanäle der Eltern senden
    for k in app.ntfy_kanaele():
        if k["rolle"] != "eltern":
            continue
        daten = json.dumps({
            "topic": k["kanal"],
            "title": "Sicherung auf den PC laden",
            "message": text,
            "tags": ["floppy_disk"],  # zeigt 💾 in der Nachricht
            "click": SEITE,           # Antippen öffnet die Sicherungsseite
            "priority": 3,
        }).encode("utf-8")
        req = urllib.request.Request(app.NTFY_SERVER + "/", data=daten, method="POST",
                                     headers={"Content-Type": "application/json"})
        try:
            urllib.request.urlopen(req, timeout=10).close()
            print("Gesendet an", k["name"])
        except Exception as fehler:
            print("Fehler beim Senden an", k["name"], ":", fehler)


if __name__ == "__main__":
    main()

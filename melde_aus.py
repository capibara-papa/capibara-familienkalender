"""23.11.2026 (Papas Wunsch): Fährt der Kalender-Rechner herunter oder startet er neu, bekommen die Eltern eine
Handy-Nachricht – auch wenn es nicht über den Kalender passiert (z. B. Ein/Aus-Knopf). Abschaltbar unter
System → Kalender-Rechner ausschalten (Schalter „aus_meldung“, ab Werk an).

Läuft als ExecStop des Benutzer-Dienstes familie-ausmeldung.service: systemd ruft es beim Herunterfahren auf, solange
das Netz noch da ist. Aufruf mit „--probe“ zeigt nur, was gesendet würde.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

DURCH = Path.home() / "familie" / "daten" / "aus_durch.json"


def art():
    """„neustart“ oder „aus“ – aus den laufenden systemd-Aufträgen."""
    try:
        jobs = subprocess.run(["systemctl", "list-jobs", "--no-legend"], capture_output=True, text=True, timeout=5).stdout
    except Exception:
        jobs = ""
    return "neustart" if ("reboot.target" in jobs or "kexec.target" in jobs) else "aus"


def wer(jetzt=None):
    """Wer hat es über den Kalender ausgelöst (Datei aus der letzten 5 Minuten) – sonst None."""
    jetzt = jetzt or time.time()
    try:
        d = json.loads(DURCH.read_text(encoding="utf-8"))
        return d if jetzt - float(d.get("zeit", 0)) < 300 else None
    except Exception:
        return None


def text(was, durch, uhr):
    titel = "🔄 Kalender-Rechner startet neu" if was == "neustart" else "⏻ Kalender-Rechner wird ausgeschaltet"
    if durch:
        grund = f"{uhr} Uhr – ausgelöst von {durch.get('name', '?')} über den Kalender."
    else:
        grund = f"{uhr} Uhr – nicht über den Kalender (z. B. Ein/Aus-Knopf oder Update)."
    if was == "neustart":
        grund += " In 1–2 Minuten ist er wieder da."
    return titel, grund


def main(probe=False):
    import app
    import db
    if (app._einst_wert("aus_meldung") or "1") != "1":
        return "aus (Schalter)"
    titel, nachricht = text(art(), wer(), time.strftime("%H:%M"))
    con = db.verbindung()
    eltern = [z[0] for z in con.execute("SELECT id FROM personen WHERE rolle = 'eltern' AND coalesce(archiviert, 0) = 0")]
    con.close()
    kanal = {k["id"]: k["kanal"] for k in app.ntfy_kanaele()}
    ziele = [kanal[e] for e in eltern if e in kanal]
    if probe:
        return f"würde senden an {len(ziele)} Eltern: {titel} – {nachricht}"
    if not app.ntfy_einstellungen()["aktiv"]:
        return "Handy-Nachrichten sind ausgeschaltet"
    n = sum(1 for k in ziele if app.ntfy_senden(titel, nachricht, True, k))
    return f"gesendet an {n} Eltern"


if __name__ == "__main__":
    print("Abschalt-Nachricht:", main("--probe" in sys.argv))

"""23.11.2026 (Papas Wunsch „Einfrier-Wächter“): Der Wandbildschirm (Kiosk-Browser) meldet alle 30 s „ich lebe“
(POST /kiosk-lebt → Datei daten/kiosk_lebt). Kommt 6 Minuten lang nichts – Browser eingefroren oder auf einer fremden
Seite gelandet (z. B. Browser-Hilfe nach F1) –, startet dieser Wächter NUR den Browser neu (der Kiosk-Dienst startet ihn
von selbst wieder mit der Wochenansicht) und schickt eine Handy-Nachricht. Höchstens 3 Neustarts pro Stunde.
Läuft als Benutzer-Timer familie-kioskwache.timer (alle 2 Minuten). Daten bleiben unberührt.
"""
import json
import subprocess
import time
from pathlib import Path

DATEN = Path.home() / "familie" / "daten"
LEBT = DATEN / "kiosk_lebt"
STAND = DATEN / "kiosk_waechter.json"
STILL_SEK = 6 * 60          # so lange ohne Lebenszeichen = eingefroren
MAX_PRO_STUNDE = 3


def browser_laufzeit():
    """Sekunden, seit der älteste Kiosk-Browser läuft (None = läuft nicht)."""
    r = subprocess.run(["ps", "-o", "etimes=", "-C", "chromium", "--sort=-etimes"], capture_output=True, text=True)
    zeilen = [z.strip() for z in r.stdout.splitlines() if z.strip().isdigit()]
    return int(zeilen[0]) if zeilen else None


def stand_lesen():
    try:
        return json.loads(STAND.read_text(encoding="utf-8"))
    except Exception:
        return {"neustarts": []}


def entscheiden(jetzt, lebt_zeit, laufzeit, neustarts):
    """Reine Entscheidung (testbar): „ok“, „warten“ oder „neustart“ – plus Grund."""
    if laufzeit is None:
        return "warten", "Browser läuft nicht (startet der Kiosk-Dienst selbst)"
    if laufzeit < STILL_SEK:
        return "warten", "Browser läuft erst kurz"
    if not lebt_zeit:   # noch nie ein Lebenszeichen (z. B. direkt nach dem Einrichten) – nichts tun
        return "warten", "noch kein Lebenszeichen bekannt"
    still = jetzt - lebt_zeit
    if still < STILL_SEK:
        return "ok", f"Lebenszeichen vor {int(still)} s"
    if len([t for t in neustarts if jetzt - t < 3600]) >= MAX_PRO_STUNDE:
        return "warten", "schon 3 Neustarts in dieser Stunde"
    return "neustart", f"seit {int(still // 60)} Minuten kein Lebenszeichen"


def melden(text):
    try:
        import app
        import lh_pruefen
        k = lh_pruefen.empfaenger()
        if k and (app._einst_wert("aus_meldung") or "1") == "1":   # 25.11.2026: System-Hinweise nur mit Schalter (System-Seite)
            app.ntfy_senden("🖥 Wandbildschirm neu gestartet", text, False, k)
    except Exception:
        pass


def aufloesung_pruefen():
    """23.11.2026: gewünschte Auflösung wieder setzen, falls sie verloren ging (z. B. nach Neustart des Wandbildschirms)."""
    try:
        import neu_funktionen  # noqa: F401  (lädt die App-Funktionen)
        return neu_funktionen.monitor_anwenden()
    except Exception as e:
        return "Auflösung: " + str(e)[:80]


PAUSE_MIN = 5   # nach einem Tipp bleibt der Monitor so lange an (wie die Nacht-Uhr der Wochenansicht), dann + „aus nach“


def in_nacht(minute, von, bis):
    """Liegt die Minute des Tages (0–1439) in der Nachtzeit? (über Mitternacht möglich)"""
    v, b = von, bis
    return (v <= minute < b) if v <= b else (minute >= v or minute < b)


def nacht_entscheiden(einst, jetzt_minute, ruhig_sek, monitor_an):
    """24.11.2026 (Wunsch): reine Entscheidung (testbar): True = Monitor jetzt ausschalten.
    Nur in der Nachtzeit, nur im Modus „Monitor aus“, nur wenn er an ist und lange niemand getippt hat.
    Eingeschaltet wird hier NIE – das macht nur ein Tipp (auch morgens bleibt er aus, bis jemand tippt)."""
    if not einst or not einst.get("an") or einst.get("modus") != "aus" or not monitor_an or ruhig_sek is None:
        return False
    def m(t):
        h, mi = (t or "0:0").split(":")[:2]
        return int(h) * 60 + int(mi)
    if not in_nacht(jetzt_minute, m(einst.get("von")), m(einst.get("bis"))):
        return False
    return ruhig_sek >= (PAUSE_MIN + max(1, int(einst.get("aus_min") or 1))) * 60


def nacht_pruefen():
    try:
        import app
        import neu_funktionen
        d = neu_funktionen.monitor_modi()
        if not d:
            return "kein Wandbildschirm"
        datei = DATEN / "kiosk_bedient"
        ruhig = time.time() - int(datei.read_text().strip()) if datei.exists() else None
        lt = time.localtime()
        if nacht_entscheiden(app.nacht_einstellungen(), lt.tm_hour * 60 + lt.tm_min, ruhig, bool(d.get("an"))):
            subprocess.run([str(DATEN.parent / "monitor.sh"), "aus"], capture_output=True, text=True, timeout=10)
            with open(DATEN / "kiosk_waechter.log", "a", encoding="utf-8") as f:
                f.write(time.strftime("%Y-%m-%d %H:%M:%S") + f" Nacht: Monitor aus (seit {int(ruhig // 60)} Min. nicht bedient)\n")
            return "Monitor ausgeschaltet"
        return "nichts zu tun"
    except Exception as e:
        return "Fehler: " + str(e)[:80]


HEISS_GRAD = 85   # 23.11.2026 (Wunsch): Warnung aufs Handy ab 85 °C (zweimal hintereinander), höchstens 1× pro Stunde


def temperatur():
    """Höchste Prozessor-Temperatur in °C (coretemp) – oder None."""
    werte = []
    for h in Path("/sys/class/hwmon").glob("hwmon*"):
        try:
            if (h / "name").read_text().strip() != "coretemp":
                continue
            werte += [int(t.read_text()) // 1000 for t in h.glob("temp*_input")]
        except Exception:
            pass
    return max(werte) if werte else None


def hitze_entscheiden(grad, s, jetzt):
    """Reine Entscheidung (testbar): True = jetzt warnen. Merkt sich in s, wie oft hintereinander es zu heiß war."""
    if grad is None or grad < HEISS_GRAD:
        s["heiss_mal"] = 0
        return False
    s["heiss_mal"] = s.get("heiss_mal", 0) + 1
    if s["heiss_mal"] >= 2 and jetzt - s.get("heiss_gemeldet", 0) > 3600:
        s["heiss_gemeldet"] = jetzt
        return True
    return False


def hitze_pruefen():
    jetzt, grad = time.time(), temperatur()
    s = stand_lesen()
    warnen = hitze_entscheiden(grad, s, jetzt)
    STAND.write_text(json.dumps(s), encoding="utf-8")
    if warnen:
        try:
            import app
            import lh_pruefen
            k = lh_pruefen.empfaenger()
            # 30.11.2026 (Prüfbericht Betrieb, 90 °C ohne Meldung): Hitze ist eine Sicherheitsfrage – Warnung IMMER schicken,
            # nicht nur mit dem Schalter für die Abschalt-Nachricht. Fehler beim Senden landen im Protokoll statt im Nichts.
            if k:
                app.ntfy_senden(f"🌡 Kalender-Rechner ist heiß: {grad} °C",
                                "Bitte Lüftung prüfen (nichts davor/darauf, Lüfter hörbar?). Unter System → Leistung des "
                                "Wandbildschirms „sparsam“ wählen hilft. Ab etwa 100 °C bremst er sich selbst.", True, k)
            else:
                print("Hitze-Warnung: kein Empfänger eingerichtet")
        except Exception as e:
            print("Hitze-Warnung nicht gesendet:", str(e)[:120])
    return f"{grad} °C" + (" – Warnung geschickt" if warnen else "")


def main():
    print("Auflösung:", aufloesung_pruefen())
    print("Temperatur:", hitze_pruefen())
    print("Nacht:", nacht_pruefen())
    jetzt = time.time()
    lebt = LEBT.stat().st_mtime if LEBT.exists() else None
    s = stand_lesen()
    was, grund = entscheiden(jetzt, lebt, browser_laufzeit(), s.get("neustarts", []))
    if was == "neustart":
        subprocess.run(["pkill", "-o", "-x", "chromium"])
        s["neustarts"] = [t for t in s.get("neustarts", []) if jetzt - t < 86400] + [jetzt]
        STAND.write_text(json.dumps(s), encoding="utf-8")
        with open(DATEN / "kiosk_waechter.log", "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S") + " Neustart: " + grund + "\n")
        melden(f"Der Browser am Wandbildschirm hing ({grund}) und wurde neu gestartet. Daten sind unverändert.")
    return f"{was}: {grund}"


if __name__ == "__main__":
    print("Kiosk-Wächter:", main())

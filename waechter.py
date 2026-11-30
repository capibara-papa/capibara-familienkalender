#!/usr/bin/env python3
# Schritt 230: Wächter für den Familienkalender
# Läuft alle 5 Minuten (Zeitgeber familie-waechter.timer), ganz ohne den Computer der Eltern.
# - prüft Dienste, Kalender-Seite, Speicherplatz, Arbeitsspeicher, Temperatur, Stromversorgung,
#   Datenbank, Punkte-Buchhaltung und das Alter der letzten Sicherung
# - startet den Kalender neu, wenn die Seite nicht mehr antwortet (höchstens 3-mal pro Stunde)
# - meldet neue Probleme per Handy-Nachricht (ntfy) an die Eltern und sagt Bescheid, wenn es wieder läuft
# - schreibt das Ergebnis nach daten/waechter_status.json (für die Seite "Systemstatus")
# Aufruf:  waechter.py          normale Prüfung mit Nachricht ans Handy
#          waechter.py --still  nur prüfen und Ergebnis speichern (Knopf "Jetzt prüfen")
import json
import os
import shutil
import signal
import sqlite3
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

BASIS = Path.home() / "familie"
APPDIR = BASIS / "app"
DATEN = BASIS / "daten"
STATUS = DATEN / "waechter_status.json"
LOG = DATEN / "waechter_log.txt"
DB = DATEN / "familie.db"
SICHERUNGEN = BASIS / "sicherungen"
SEITE = "http://127.0.0.1:8000/login"   # diese Seite muss antworten, sonst ist der Kalender weg
STILL = "--still" in sys.argv

# Grenzwerte (hier anpassen, falls nötig)
PLATZ_WARNUNG, PLATZ_FEHLER = 15, 5      # freier Speicherplatz in Prozent
RAM_WARNUNG = 10                         # freier Arbeitsspeicher in Prozent
# Grad Celsius – Pi (ARM) drosselt ab 80 °C, Intel-Prozessoren (NUC) erst bei 100 °C
TEMP_WARNUNG, TEMP_FEHLER = (85, 95) if os.uname().machine in ("x86_64", "amd64") else (75, 82)
SICHERUNG_MAX_STUNDEN = 36               # so alt darf die letzte Sicherung höchstens sein
HEILEN_PRO_STUNDE = 3                    # so oft darf der Wächter den Kalender neu starten
ERINNERN_NACH_STUNDEN = 24               # bleibendes Problem: nach so vielen Stunden noch einmal melden

RANG = {"ok": 0, "hinweis": 1, "warnung": 2, "fehler": 3}


def lauf(befehl, zeit=15):
    """Führt einen Befehl aus und gibt (Rückgabewert, Ausgabe) zurück - wirft nie einen Fehler."""
    try:
        r = subprocess.run(befehl, capture_output=True, text=True, timeout=zeit)
        return r.returncode, (r.stdout or "").strip()
    except Exception as fehler:
        return 99, str(fehler)


def eintrag(kennung, name, stufe, text):
    return {"id": kennung, "name": name, "stufe": stufe, "text": text}


def protokoll(stufe, text):
    """Schreibt eine Zeile ins Wächter-Protokoll und hält es kurz (letzte 300 Zeilen)."""
    try:
        zeilen = LOG.read_text(encoding="utf-8").splitlines() if LOG.exists() else []
        zeilen.append(f"{datetime.now():%Y-%m-%d %H:%M} | {stufe} | {text}")
        LOG.write_text("\n".join(zeilen[-300:]) + "\n", encoding="utf-8")
    except OSError:
        pass


# ---------------------------------------------------------------------------
# Die einzelnen Prüfungen
# ---------------------------------------------------------------------------
def seite_antwortet():
    """True und Antwortzeit in Millisekunden, wenn die Kalender-Seite antwortet."""
    start = time.time()
    try:
        with urllib.request.urlopen(SEITE, timeout=10) as r:
            return r.status == 200, int((time.time() - start) * 1000)
    except Exception:
        return False, 0


def pruefe_dienste():
    erg = []
    # 17.11.2026: der Kalender läuft als Benutzerdienst (systemctl --user), nginx weiter als Systemdienst
    for dienst, name, art in (("familie.service", "Kalender-Dienst", "--user"), ("nginx.service", "Webserver", "--system")):
        if dienst == "nginx.service" and lauf(["systemctl", "cat", dienst])[0] != 0:
            continue   # 17.11.: auf dem NUC gibt es (und braucht es) keinen nginx
        code, aus = lauf(["systemctl", art, "is-active", dienst])
        erg.append(eintrag(dienst, name, "ok" if aus == "active" else "fehler",
                           "läuft" if aus == "active" else f"läuft nicht ({aus or 'unbekannt'})"))
    aus_zeitgeber = []
    for z in ("familie-erinnerung.timer", "familie-sync.timer", "familie-sicherung.timer"):
        if lauf(["systemctl", "is-active", z])[1] != "active":
            aus_zeitgeber.append(z.replace("familie-", "").replace(".timer", ""))
    erg.append(eintrag("zeitgeber", "Zeitgeber (Erinnerungen, Abgleich, Sicherung)",
                       "fehler" if aus_zeitgeber else "ok",
                       "nicht aktiv: " + ", ".join(aus_zeitgeber) if aus_zeitgeber else "alle aktiv"))
    code, aus = lauf(["systemctl", "--failed", "--no-legend", "--plain"])
    kaputt = [z.split()[0] for z in aus.splitlines() if z.strip()] if code == 0 else []
    erg.append(eintrag("fehlgeschlagen", "Fehlgeschlagene Systemdienste",
                       "warnung" if kaputt else "ok", ", ".join(kaputt) if kaputt else "keine"))
    return erg


def pruefe_geraet():
    erg = []
    # Speicherplatz (SD-Karte bzw. SSD)
    g = shutil.disk_usage("/")
    frei = g.free * 100 // g.total
    stufe = "fehler" if frei < PLATZ_FEHLER else ("warnung" if frei < PLATZ_WARNUNG else "ok")
    erg.append(eintrag("platz", "Speicherplatz", stufe, f"{frei} % frei ({g.free / 1e9:.1f} GB)"))
    # Arbeitsspeicher
    try:
        werte = {z.split(":")[0]: int(z.split()[1]) for z in Path("/proc/meminfo").read_text().splitlines()[:6]}
        frei = werte["MemAvailable"] * 100 // werte["MemTotal"]
        erg.append(eintrag("ram", "Arbeitsspeicher", "warnung" if frei < RAM_WARNUNG else "ok", f"{frei} % frei"))
    except Exception:
        pass
    # Temperatur des Prozessors
    try:
        grad = None
        for z in sorted(Path("/sys/class/thermal").glob("thermal_zone*")):   # 17.11.: Prozessor-Fühler (NUC: x86_pkg_temp)
            if (z / "type").read_text().strip() in ("x86_pkg_temp", "cpu-thermal", "cpu_thermal"):
                grad = int((z / "temp").read_text()) / 1000
                break
        if grad is None:
            grad = int(Path("/sys/class/thermal/thermal_zone0/temp").read_text()) / 1000
        stufe = "fehler" if grad >= TEMP_FEHLER else ("warnung" if grad >= TEMP_WARNUNG else "ok")
        erg.append(eintrag("temperatur", "Temperatur", stufe, f"{grad:.0f} °C"))
    except Exception:
        pass
    # Stromversorgung: Bit 0 = gerade Unterspannung, Bit 2 = gerade gedrosselt
    code, aus = lauf(["vcgencmd", "get_throttled"])
    if code == 0 and "=" in aus:
        try:
            wert = int(aus.split("=")[1], 16)
            if wert & 0x5:
                erg.append(eintrag("strom", "Stromversorgung", "warnung",
                                   "Unterspannung – bitte Netzteil und Kabel prüfen"))
            elif wert & 0x50000:
                erg.append(eintrag("strom", "Stromversorgung", "hinweis",
                                   "seit dem Start gab es kurz Unterspannung"))
            else:
                erg.append(eintrag("strom", "Stromversorgung", "ok", "stabil"))
        except ValueError:
            pass
    return erg


def pruefe_daten():
    erg = []
    # Datenbank: nur lesend öffnen, damit der Wächter nie etwas verändert
    try:
        con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=10)
        ergebnis = con.execute("PRAGMA quick_check").fetchone()[0]
        erg.append(eintrag("datenbank", "Datenbank", "ok" if ergebnis == "ok" else "fehler",
                           "in Ordnung" if ergebnis == "ok" else "beschädigt: " + str(ergebnis)[:80]))
        try:
            schief = con.execute(
                "SELECT COUNT(*) FROM personen p WHERE p.punkte != "
                "(SELECT COALESCE(SUM(b.punkte), 0) FROM punkte_buchungen b WHERE b.person_id = p.id)").fetchone()[0]
            erg.append(eintrag("punkte", "Punkte-Buchhaltung", "warnung" if schief else "ok",
                               f"{schief} Punktestand/-stände passen nicht zum Verlauf" if schief
                               else "Stände passen zum Verlauf"))
        except sqlite3.Error:
            pass  # Tabelle gibt es (noch) nicht
        con.close()
    except sqlite3.Error as fehler:
        erg.append(eintrag("datenbank", "Datenbank", "fehler", "nicht lesbar: " + str(fehler)[:80]))
    # Letzte Sicherung
    try:
        dateien = sorted(SICHERUNGEN.glob("familie_*.tar.gz"), key=lambda p: p.stat().st_mtime)
    except OSError:
        dateien = []
    if dateien:
        stunden = (time.time() - dateien[-1].stat().st_mtime) / 3600
        erg.append(eintrag("sicherung", "Letzte Sicherung",
                           "warnung" if stunden > SICHERUNG_MAX_STUNDEN else "ok",
                           f"vor {stunden:.0f} Stunden" if stunden >= 1 else "vor weniger als einer Stunde"))
    else:
        erg.append(eintrag("sicherung", "Letzte Sicherung", "warnung", "keine Sicherung gefunden"))
    erg.append(eintrag("usb", "USB-Stick für Sicherungen",
                       "ok" if Path("/dev/disk/by-label/FAMILIESICH").exists() else "hinweis",
                       "steckt" if Path("/dev/disk/by-label/FAMILIESICH").exists() else "nicht eingesteckt"))
    return erg


def pruefe_updates(alt):
    """Zählt ausstehende Systemupdates - nur einmal am Tag, weil das etwas Rechenzeit kostet."""
    upd = alt.get("updates") or {}
    if time.time() - upd.get("geprueft", 0) > 20 * 3600 or "--updates" in sys.argv:
        code, aus = lauf(["apt", "list", "--upgradable"], zeit=120)
        if code == 0:
            pakete = [z.split("/")[0] for z in aus.splitlines() if "/" in z]
            upd = {"geprueft": time.time(), "pakete": pakete}
    return upd


# ---------------------------------------------------------------------------
# Selbsthilfe: Kalender neu starten, wenn die Seite nicht antwortet
# ---------------------------------------------------------------------------
def kalender_pruefen_und_heilen(alt):
    heilungen = [t for t in alt.get("heilungen", []) if time.time() - t < 3600]
    ok, ms = seite_antwortet()
    if not ok:
        time.sleep(15)                      # kurzer Aussetzer? Dann noch einmal fragen
        ok, ms = seite_antwortet()
    text = f"antwortet in {ms} ms"
    if not ok:
        code, pid = lauf(["systemctl", "--user", "show", "-p", "MainPID", "--value", "familie.service"])
        if len(heilungen) >= HEILEN_PRO_STUNDE:
            text = "antwortet nicht – schon 3 Neustarts in dieser Stunde, bitte nachsehen"
        elif pid.isdigit() and int(pid) > 0:
            try:
                # Der Dienst gehört demselben Benutzer: beenden reicht, das System startet ihn sofort neu
                os.kill(int(pid), signal.SIGTERM)
                heilungen.append(time.time())
                time.sleep(12)
                ok, ms = seite_antwortet()
                text = (f"hat nicht geantwortet, wurde neu gestartet und läuft wieder ({ms} ms)" if ok
                        else "antwortet nicht – auch nach einem Neustart nicht")
                protokoll("repariert" if ok else "fehler", "Kalender neu gestartet: " + text)
            except OSError as fehler:
                text = "antwortet nicht – Neustart nicht möglich: " + str(fehler)
        else:
            text = "antwortet nicht – der Dienst läuft nicht"
    return eintrag("seite", "Kalender-Seite", "ok" if ok else "fehler", text), heilungen


# ---------------------------------------------------------------------------
# Handy-Nachricht an die Eltern (über die Funktion des Kalenders)
# ---------------------------------------------------------------------------
def melden(titel, text):
    if STILL:
        return
    try:
        os.chdir(APPDIR)
        sys.path.insert(0, str(APPDIR))
        import app  # erst hier laden: nur wenn wirklich etwas zu melden ist
        if (app._einst_wert("aus_meldung") or "1") != "1":   # 25.11.2026: System-Hinweise nur mit Schalter (System-Seite)
            return
        app.beloni_handy(titel, text)  # ohne Personen = an alle Eltern (nur wenn Handy-Nachrichten an sind)
    except Exception as fehler:
        protokoll("hinweis", "Handy-Nachricht nicht möglich: " + str(fehler)[:100])


def main():
    try:
        alt = json.loads(STATUS.read_text(encoding="utf-8"))
    except Exception:
        alt = {}
    seite, heilungen = kalender_pruefen_und_heilen(alt)
    pruefungen = [seite] + pruefe_dienste() + pruefe_geraet() + pruefe_daten()
    gesamt = max((p["stufe"] for p in pruefungen), key=lambda s: RANG[s])

    # Was ist neu kaputt, was ist wieder gut? (Hinweise werden nur angezeigt, nicht gemeldet)
    jetzt = time.time()
    gemeldet = dict(alt.get("gemeldet", {}))
    probleme = {p["id"]: p for p in pruefungen if RANG[p["stufe"]] >= 2}
    neu = [p for k, p in probleme.items()
           if k not in gemeldet or jetzt - gemeldet[k] > ERINNERN_NACH_STUNDEN * 3600]
    behoben = [k for k in gemeldet if k not in probleme]
    namen = {p["id"]: p["name"] for p in pruefungen}
    for p in neu:
        protokoll(p["stufe"], f"{p['name']}: {p['text']}")
    for k in behoben:
        protokoll("ok", f"{namen.get(k, k)}: wieder in Ordnung")
    if not STILL:
        for p in neu:
            gemeldet[p["id"]] = jetzt
        for k in behoben:
            gemeldet.pop(k, None)
        if neu:
            melden("⚠️ Familienkalender: bitte nachsehen",
                   "\n".join(f"{p['name']}: {p['text']}" for p in neu))
        if behoben:
            melden("✅ Familienkalender: wieder in Ordnung",
                   "\n".join(namen.get(k, k) for k in behoben))
    if "repariert" in seite["text"] or "neu gestartet" in seite["text"]:
        melden("🔧 Familienkalender neu gestartet", seite["text"])

    status = {"zeit": jetzt, "zeit_text": f"{datetime.now():%d.%m.%Y %H:%M} Uhr", "gesamt": gesamt,
              "pruefungen": pruefungen, "heilungen": heilungen, "gemeldet": gemeldet,
              "updates": pruefe_updates(alt),
              "neustart_noetig": Path("/run/familie-neustart-noetig").exists()}
    tmp = STATUS.with_suffix(".tmp")
    tmp.write_text(json.dumps(status, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, STATUS)  # in einem Schritt ersetzen, damit die Seite nie eine halbe Datei liest
    print(f"Wächter: {gesamt} ({len(probleme)} Problem(e))")


if __name__ == "__main__":
    main()

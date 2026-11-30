"""Überwachung des Raspberry Pi (Stufe S7b, Wunsch vom 13.11.2026) – baut auf dem bestehenden „Wächter“ auf.

ZWECK:          Zeigt die wichtigen Werte des Pi (Temperatur, Last, Arbeitsspeicher, Speicherplatz, Stromversorgung,
                Laufzeit) und die Prüfergebnisse des Wächters (Dienste, Kalender-Seite, Datenbank, Sicherung, USB,
                Updates) mit Ampel und Verlauf. Macht die Handy-Meldungen des Wächters ZUSCHALTBAR: an/aus, je
                Elternteil, je Prüfung. Dazu „Jetzt prüfen“, Neustart und Herunterfahren (wie in der alten App).
VERANTWORTUNG:  Nur lesen – am System wird nichts verstellt. Der Wächter (waechter.py, alle 5 min) bleibt
                unverändert; seine Meldungen laufen über app.beloni_handy, um die sich einhaengen() legt.
                Messwert-Verlauf: höchstens alle 5 min ein Eintrag, solange die App benutzt wird (Wanddisplay lädt
                jede Minute Termine), 7 Tage aufbewahrt.
ZUSAMMENSPIEL:  bp aus api.py; bestand(): system_befehl_pruefen (Neustart/Herunterfahren über die bestehende,
                eng begrenzte sudo-Regel), protokoll; Einstellungen in 'einstellungen'.
GRUNDREGELN:    3 (Herunterfahren/Neustart nur mit Rückfrage in der Oberfläche), 5 (Protokoll), 7 (Recht
                'einstellungen_verwalten', alles abschaltbar).
"""

import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from flask import current_app, jsonify

from .api import _con, _daten, _einstellung, _protokoll, angemeldet, bestand, bp
from .regeln import RegelVerstoss
from .verwaltung import verwalter

WAECHTER_TITEL = ("⚠️ Familienkalender", "✅ Familienkalender", "🔧 Familienkalender")
_letzter_messwert = [0.0]


def _daten_ordner():
    return Path.home() / "familie" / "daten"


def _status():
    try:
        return json.loads((_daten_ordner() / "waechter_status.json").read_text(encoding="utf-8"))
    except Exception:
        return None


def cpu_temperatur():
    """Temperatur des Prozessors in °C (oder None). 17.11.2026: Auf dem Pi ist thermal_zone0 der Prozessor, auf einem
    Intel-Rechner (NUC) aber ein Fühler auf der Hauptplatine (~28 °C) – darum gezielt den Prozessor-Fühler suchen."""
    zonen = sorted(Path("/sys/class/thermal").glob("thermal_zone*"))
    for gesucht in ("x86_pkg_temp", "cpu-thermal", "cpu_thermal", "soc-thermal", "soc_thermal"):
        for z in zonen:
            try:
                if (z / "type").read_text().strip() == gesucht:
                    return round(int((z / "temp").read_text()) / 1000, 1)
            except Exception:
                continue
    for h in sorted(Path("/sys/class/hwmon").glob("hwmon*")):   # z. B. coretemp
        try:
            if (h / "name").read_text().strip() in ("coretemp", "k10temp"):
                return round(int((h / "temp1_input").read_text()) / 1000, 1)
        except Exception:
            continue
    try:
        return round(int(Path("/sys/class/thermal/thermal_zone0/temp").read_text()) / 1000, 1)
    except Exception:
        return None


def geraet_modell():
    """Modell des Kalender-Rechners, z. B. „Raspberry Pi 4 Model B“ oder „Intel NUC6i5SYB“."""
    try:
        return Path("/proc/device-tree/model").read_text().strip("\x00 \n").replace(" Rev 1.2", "")
    except Exception:
        pass
    try:
        brett = Path("/sys/class/dmi/id/board_name").read_text().strip()
        if brett.upper().startswith("NUC"):
            return "Intel " + brett
        name = Path("/sys/class/dmi/id/product_name").read_text().strip()
        return name or brett or "PC"
    except Exception:
        return "unbekannt"


def live_werte():
    """Aktuelle Werte direkt vom System (nur lesen)."""
    w = {"modell": geraet_modell()}
    w["temperatur"] = cpu_temperatur()
    try:
        w["last"] = round(os.getloadavg()[0], 2)
        w["kerne"] = os.cpu_count() or 4
    except OSError:
        w["last"], w["kerne"] = None, 4
    try:
        m = {z.split(":")[0]: int(z.split()[1]) for z in Path("/proc/meminfo").read_text().splitlines()[:6]}
        w["ram_frei"] = m["MemAvailable"] * 100 // m["MemTotal"]
    except Exception:
        w["ram_frei"] = None
    try:
        d = shutil.disk_usage("/")
        w["platz_frei"] = d.free * 100 // d.total
        w["platz_frei_gb"] = round(d.free / 1e9, 1)
    except OSError:
        w["platz_frei"] = w["platz_frei_gb"] = None
    try:
        w["laufzeit_s"] = int(float(Path("/proc/uptime").read_text().split()[0]))
    except Exception:
        w["laufzeit_s"] = None
    try:
        r = subprocess.run(["vcgencmd", "get_throttled"], capture_output=True, text=True, timeout=5)
        wert = int(r.stdout.strip().split("=")[1], 16)
        w["strom"] = ("Unterspannung – Netzteil prüfen" if wert & 0x5 else
                      "seit dem Start kurz Unterspannung" if wert & 0x50000 else "stabil")
    except Exception:
        w["strom"] = None
    return w


@bp.before_app_request
def _messwert_merken():
    """Höchstens alle 5 Minuten einen Messwert in den Verlauf schreiben (läuft bei jeder Anfrage an die App)."""
    jetzt = time.time()
    if jetzt - _letzter_messwert[0] < 300:
        return
    _letzter_messwert[0] = jetzt
    try:
        w = live_werte()
        con = current_app.config["FAMILYOS_VERBINDUNG"]()
        try:
            con.execute("INSERT INTO system_verlauf (zeit, temperatur, last, ram_frei, platz_frei) VALUES (?,?,?,?,?)",
                        (datetime.now().isoformat(timespec="minutes"), w["temperatur"], w["last"], w["ram_frei"],
                         w["platz_frei"]))
            con.execute("DELETE FROM system_verlauf WHERE zeit < datetime('now','localtime','-7 days')")
            con.commit()
        finally:
            con.close()
    except Exception:
        pass  # Messwerte sind Zusatz – dürfen nie eine Anfrage stören


def _ntfy_einstellungen(con):
    aus = [a for a in (_einstellung(con, "waechter_arten_aus", "") or "").split(",") if a]
    eltern = [{"id": z["id"], "name": z["name"], "emoji": z["emoji"],
               "an": _einstellung(con, f"waechter_ntfy_p{z['id']}", "1") == "1"}
              for z in con.execute("SELECT id, name, emoji FROM personen WHERE rolle = 'eltern' AND coalesce(archiviert, 0) = 0 ORDER BY id")]
    return {"an": _einstellung(con, "waechter_ntfy", "1") == "1", "eltern": eltern, "arten_aus": aus}


@bp.get("/system/zustand")
@angemeldet
@verwalter
def system_zustand():
    con = _con()
    st = _status() or {}
    alter = int((time.time() - st["zeit"]) / 60) if st.get("zeit") else None
    try:
        log = (_daten_ordner() / "waechter_log.txt").read_text(encoding="utf-8").splitlines()[-15:][::-1]
    except OSError:
        log = []
    verlauf = [dict(z) for z in con.execute(
        "SELECT zeit, temperatur, last, ram_frei FROM system_verlauf "
        "WHERE zeit >= datetime('now','localtime','-1 day') ORDER BY zeit")]
    pakete = ((st.get("updates") or {}).get("pakete")) or []
    return jsonify({
        "gesamt": st.get("gesamt"), "geprueft": st.get("zeit_text"), "alter_min": alter,
        "pruefungen": st.get("pruefungen") or [], "neustart_noetig": bool(st.get("neustart_noetig")),
        "updates": len(pakete), "live": live_werte(), "verlauf": verlauf, "log": log,
        "ntfy": _ntfy_einstellungen(con),
        "darf_ausschalten": bestand().system_befehl_pruefen("herunterfahren")[1],
    })


@bp.put("/system/benachrichtigung")
@angemeldet
@verwalter
def system_benachrichtigung():
    """{an} insgesamt · {person_id, an} je Elternteil · {arten_aus: [...]} Prüfungen ohne Handy-Nachricht."""
    con = _con()
    d = _daten()
    if "person_id" in d:
        z = con.execute("SELECT rolle FROM personen WHERE id = ?", (d["person_id"],)).fetchone()
        if z is None or z["rolle"] != "eltern":
            raise RegelVerstoss(400, "Meldungen des Wächters gehen nur an Eltern.")
        con.execute("INSERT OR REPLACE INTO einstellungen VALUES (?, ?)",
                    (f"waechter_ntfy_p{int(d['person_id'])}", "1" if d.get("an") else "0"))
    elif "an" in d:
        con.execute("INSERT OR REPLACE INTO einstellungen VALUES ('waechter_ntfy', ?)", ("1" if d["an"] else "0",))
    if "arten_aus" in d:
        arten = d["arten_aus"]
        if not isinstance(arten, list) or any(not isinstance(a, str) or "," in a for a in arten):
            raise RegelVerstoss(400, "arten_aus: Liste von Prüfungen.")
        con.execute("INSERT OR REPLACE INTO einstellungen VALUES ('waechter_arten_aus', ?)", (",".join(arten),))
    con.commit()
    _protokoll("waechter_benachrichtigung", neu=json.dumps(d, ensure_ascii=False))
    return jsonify(_ntfy_einstellungen(con))


@bp.post("/system/pruefen")
@angemeldet
@verwalter
def system_pruefen():
    """Wie „Jetzt prüfen“ der alten App: Wächter still laufen lassen (keine Handy-Nachricht)."""
    try:
        subprocess.run([sys.executable, str(Path(current_app.root_path) / "waechter.py"), "--still"],
                       capture_output=True, text=True, timeout=200)
    except Exception:
        raise RegelVerstoss(500, "Die Prüfung hat nicht geklappt.")
    return system_zustand()


@bp.post("/system/<aktion>")
@angemeldet
@verwalter
def system_ausschalten(aktion):
    """Neustart / Herunterfahren – derselbe Weg wie die alte App (eng begrenzte sudo-Regel, Protokoll)."""
    if aktion not in ("neustart", "herunterfahren"):
        raise RegelVerstoss(404, "Unbekannte Aktion.")
    if _daten().get("bestaetigt") is not True:
        raise RegelVerstoss(400, "Bitte die Sicherheitsfrage bestätigen.")
    cmd, erlaubt = bestand().system_befehl_pruefen(aktion)
    if not erlaubt:
        raise RegelVerstoss(403, "Das ist auf diesem Pi nicht erlaubt (Berechtigung fehlt).")
    bestand().protokoll(f"hat den Pi {'heruntergefahren' if cmd == 'poweroff' else 'neu gestartet'} (FamilyOS)",
                        None, "Raspberry Pi")
    subprocess.Popen(["sh", "-c", "sleep 3; sudo -n /usr/bin/systemctl " + cmd], start_new_session=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return jsonify({"ok": True, "befehl": cmd})


# ---------------------------------------------------------------------------
# Meldungen des Wächters filtern (zuschaltbar je Elternteil und je Prüfung)
# ---------------------------------------------------------------------------

def waechter_filter(con, titel, text, status=None):
    """→ (Empfänger-IDs, gefilterter Text) oder None = gar nicht senden."""
    e = _ntfy_einstellungen(con)
    if not e["an"]:
        return None
    empfaenger = [p["id"] for p in e["eltern"] if p["an"]]
    if not empfaenger:
        return None
    if e["arten_aus"]:
        namen_aus = {p["name"] for p in ((status or {}).get("pruefungen") or []) if p.get("id") in e["arten_aus"]}
        zeilen = [z for z in text.splitlines() if z.split(":")[0].strip() not in namen_aus]
        if not zeilen:
            return None
        text = "\n".join(zeilen)
    return empfaenger, text


def einhaengen(modul_globals):
    """Legt sich um beloni_handy der alten App – nur Meldungen des Wächters werden gefiltert, alles andere bleibt."""
    original = modul_globals.get("beloni_handy")
    db = modul_globals.get("db")
    if original is None or db is None or getattr(original, "_mit_filter", False):
        return

    def beloni_handy(titel, text, personen=None):
        if personen is None and str(titel).startswith(WAECHTER_TITEL):
            try:
                con = db.verbindung()
                try:
                    ergebnis = waechter_filter(con, titel, text, _status())
                finally:
                    con.close()
            except Exception:
                ergebnis = (None, text)  # im Zweifel wie bisher an alle Eltern
            if ergebnis is None:
                return None
            personen, text = ergebnis
        return original(titel, text, personen)

    beloni_handy._mit_filter = True
    modul_globals["beloni_handy"] = beloni_handy

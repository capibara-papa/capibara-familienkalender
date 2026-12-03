"""Sudo-Bereich nur für Papa (K11, Entscheidung E13): feste, geprüfte Systemaktionen hinter einer Extra-PIN.

ZWECK:          Diagnose-Bericht, Protokolle ansehen, Updates einspielen – für die Wartung, ohne SSH.
VERANTWORTUNG:  - Nur das Konto mit ist_papa = 1 (Migration v12 setzt es einmalig für das Eltern-Konto „Papa“).
                - Zusätzliche PIN (4–8 Ziffern, nur als Hash gespeichert, nie exportiert). Festlegen/Ändern nur mit
                  Papas Passwort. Freischaltung gilt 5 Minuten in DIESER Sitzung (signiertes Sitzungs-Cookie).
                - 5 falsche PINs → 15 Minuten gesperrt. Jeder Fehlversuch und jede Aktion steht im Protokoll.
                - KEIN freies Terminal (W13): nur die festen Aktionen unten, jeweils mit Zeitlimit. Updates über das
                  vorhandene, eng begrenzte Update-Skript der bestehenden App – vorher immer eine Sicherung.
ZUSAMMENSPIEL:  bestand(): update_erlaubt/update_laeuft/waechter_notiz/UPDATE_SKRIPT/WAECHTER_LOG der alten App.
                App: bausteine/sudo_karte.dart (Einstellungen → System).
GRUNDREGELN:    5 (Protokoll), Sicherheit vor Bequemlichkeit.
"""

import platform
import re
import subprocess
import sys
import time
from pathlib import Path

from flask import g, jsonify, session
from werkzeug.security import check_password_hash, generate_password_hash

from .api import _con, _daten, _einstellung, _protokoll, angemeldet, bestand, bp
from .regeln import RegelVerstoss

FREI_SEK = 5 * 60
MAX_FEHLER = 5
SPERRE_SEK = 15 * 60

# Feste Diagnose-Befehle (Titel, Befehl) – nichts davon gibt Geheimnisse aus.
import shutil as _shutil  # noqa: E402
DIAGNOSE = [
    ("Laufzeit", ["uptime", "-p"]),
] + ([("Temperatur", ["vcgencmd", "measure_temp"]),
      ("Strom/Drosselung (0x0 = alles gut)", ["vcgencmd", "get_throttled"])] if _shutil.which("vcgencmd") else
     [("Temperaturen (Prozessor, SSD, WLAN)", ["sensors"])]) + [   # 17.11.2026: NUC hat kein vcgencmd
    ("Arbeitsspeicher (MB)", ["free", "-m"]),
    ("Speicherplatz", ["df", "-h", "/"]),
    ("Dienste des Systems", ["systemctl", "list-units", "familie*", "--all", "--no-pager", "--plain", "--no-legend"]),
    ("Dienste des Benutzers", ["systemctl", "--user", "list-units", "familie*", "familyos*", "--all", "--no-pager",
                               "--plain", "--no-legend"]),
    ("Warnungen im Kalender-Dienst (letzte 20)", ["journalctl", "-u", "familie.service", "-p", "warning", "-n", "20",
                                                  "--no-pager", "-o", "short-iso"]),
]
PROTOKOLLE = {
    "kalender": ("Kalender-Dienst", ["journalctl", "-u", "familie.service", "-n", "150", "--no-pager", "-o",
                                     "short-iso"]),
    "testumgebung": ("FamilyOS-Testumgebung", ["journalctl", "--user", "-u", "familyos-test.service", "-n", "150",
                                               "--no-pager", "-o", "short-iso"]),
    "waechter": ("Wächter", None),
    "update": ("Updates", None),
}


def _ausfuehren(befehl, timeout=10):
    try:
        r = subprocess.run(befehl, capture_output=True, text=True, timeout=timeout)
        return (r.stdout or r.stderr or "").strip()[-6000:] or "(keine Ausgabe)"
    except FileNotFoundError:
        return "(Programm nicht vorhanden)"
    except Exception as e:
        return f"(nicht ausführbar: {e})"


def _ist_papa(ich):
    return "ist_papa" in ich.keys() and bool(ich["ist_papa"])


def _nur_papa():
    if not _ist_papa(g.ich):
        raise RegelVerstoss(403, "Der Sudo-Bereich ist nur für Papa.")


def _gesperrt_bis(con):
    try:
        return float(_einstellung(con, "sudo_sperre_bis", "0") or 0)
    except ValueError:
        return 0.0


def _frei():
    return float(session.get("fos_sudo_bis", 0) or 0) > time.time() and session.get("fos_sudo_wer") == g.ich["id"]


def _nur_frei():
    _nur_papa()
    if not _frei():
        raise RegelVerstoss(423, "Bitte zuerst die Sudo-PIN eingeben.")


def _setze(con, schluessel, wert):
    con.execute("INSERT OR REPLACE INTO einstellungen VALUES (?, ?)", (schluessel, str(wert)))


@bp.get("/sudo")
@angemeldet
def sudo_stand():
    con = _con()
    bis = _gesperrt_bis(con)
    return jsonify({
        "ist_papa": _ist_papa(g.ich),
        "pin_gesetzt": bool(_einstellung(con, "sudo_pin_hash", "")),
        "frei": _ist_papa(g.ich) and _frei(),
        "frei_sek": max(0, int(float(session.get("fos_sudo_bis", 0) or 0) - time.time())) if _frei() else 0,
        "gesperrt_sek": max(0, int(bis - time.time())),
    })


@bp.post("/sudo/pin")
@angemeldet
def sudo_pin_setzen():
    """PIN festlegen oder ändern – nur mit Papas Passwort."""
    _nur_papa()
    d = _daten()
    con = _con()
    if not check_password_hash(g.ich["passwort_hash"], str(d.get("passwort", ""))):
        _protokoll("sudo_pin_passwort_falsch")
        raise RegelVerstoss(403, "Das Passwort stimmt nicht.")
    pin = str(d.get("pin", ""))
    if not re.fullmatch(r"\d{4,8}", pin):
        raise RegelVerstoss(400, "Die PIN muss 4 bis 8 Ziffern haben.")
    _setze(con, "sudo_pin_hash", generate_password_hash(pin))
    _setze(con, "sudo_fehler", 0)
    con.commit()
    _protokoll("sudo_pin_gesetzt")
    return sudo_stand()


@bp.post("/sudo/oeffnen")
@angemeldet
def sudo_oeffnen():
    _nur_papa()
    con = _con()
    if _gesperrt_bis(con) > time.time():
        raise RegelVerstoss(423, "Zu viele falsche PINs – bitte 15 Minuten warten.")
    pin_hash = _einstellung(con, "sudo_pin_hash", "")
    if not pin_hash:
        raise RegelVerstoss(400, "Es ist noch keine Sudo-PIN festgelegt.")
    if not check_password_hash(pin_hash, str(_daten().get("pin", ""))):
        fehler = int(_einstellung(con, "sudo_fehler", "0") or 0) + 1
        _setze(con, "sudo_fehler", fehler)
        if fehler >= MAX_FEHLER:
            _setze(con, "sudo_sperre_bis", time.time() + SPERRE_SEK)
            _setze(con, "sudo_fehler", 0)
        con.commit()
        _protokoll("sudo_pin_falsch", neu=f"Fehlversuch {fehler}")
        raise RegelVerstoss(403, "Falsche PIN." + (" Jetzt 15 Minuten gesperrt." if fehler >= MAX_FEHLER else
                                                  f" Noch {MAX_FEHLER - fehler} Versuche."))
    _setze(con, "sudo_fehler", 0)
    con.commit()
    session["fos_sudo_bis"] = time.time() + FREI_SEK
    session["fos_sudo_wer"] = g.ich["id"]
    _protokoll("sudo_geoeffnet")
    return sudo_stand()


@bp.post("/sudo/schliessen")
@angemeldet
def sudo_schliessen():
    session.pop("fos_sudo_bis", None)
    session.pop("fos_sudo_wer", None)
    return sudo_stand()


@bp.get("/sudo/diagnose")
@angemeldet
def sudo_diagnose():
    """Diagnose-Bericht (Text) – zum Ansehen oder Kopieren für die Wartung."""
    _nur_frei()
    from . import migration
    teile = [f"FamilyOS-Diagnose · {time.strftime('%Y-%m-%d %H:%M')}",
             f"Datenbank-Version: {migration.aktuelle_version(_con())} · Python {sys.version.split()[0]} · "
             f"{platform.platform()}"]
    for titel, befehl in DIAGNOSE:
        teile.append(f"\n== {titel} ==\n{_ausfuehren(befehl)}")
    _protokoll("sudo_diagnose")
    return jsonify({"text": "\n".join(teile)})


@bp.get("/sudo/protokoll/<art>")
@angemeldet
def sudo_protokoll(art):
    _nur_frei()
    if art not in PROTOKOLLE:
        raise RegelVerstoss(404, "Unbekanntes Protokoll.")
    titel, befehl = PROTOKOLLE[art]
    if befehl:
        text = _ausfuehren(befehl)
    else:
        B = bestand()
        pfad = Path(B.WAECHTER_LOG if art == "waechter" else B.UPDATE_LOG)
        try:
            text = "\n".join(pfad.read_text(encoding="utf-8", errors="replace").splitlines()[-150:]) or "(leer)"
        except Exception as e:
            text = f"(nicht lesbar: {e})"
    _protokoll("sudo_protokoll", objekt=art)
    return jsonify({"titel": titel, "text": text})


# ---------------------------------------------------------------- MCP-Zugang für Claude (J1)


def mcp_datei():
    """Hier liegt der Schlüssel für den MCP-Server auf dem Pi (nur für den Pi-Benutzer lesbar)."""
    return Path.home() / ".config" / "familyos" / "mcp_token"


@bp.get("/mcp")
@angemeldet
def mcp_stand():
    _nur_papa()
    con = _con()
    return jsonify({"aktiv": _einstellung(con, "mcp_aktiv", "0") == "1",
                    "schluessel": bool(_einstellung(con, "mcp_token_hash", "")) and mcp_datei().is_file()})


@bp.post("/mcp/schluessel")
@angemeldet
def mcp_schluessel():
    """Neuen Schlüssel erzeugen (alter wird ungültig). Gespeichert: Hash in der DB, Schlüssel in einer Datei
    mit Rechten 600 – er wird nirgends angezeigt und steht nie im Programmcode."""
    import hashlib
    import secrets
    _nur_frei()
    schluessel = secrets.token_urlsafe(32)
    datei = mcp_datei()
    datei.parent.mkdir(parents=True, exist_ok=True)
    datei.touch(mode=0o600, exist_ok=True)
    datei.chmod(0o600)
    datei.write_text(schluessel, encoding="utf-8")
    con = _con()
    _setze(con, "mcp_token_hash", hashlib.sha256(schluessel.encode()).hexdigest())
    con.commit()
    _protokoll("mcp_schluessel_neu")
    return mcp_stand()


@bp.put("/mcp")
@angemeldet
def mcp_schalten():
    _nur_frei()
    con = _con()
    an = bool(_daten().get("aktiv"))
    _setze(con, "mcp_aktiv", "1" if an else "0")
    con.commit()
    _protokoll("mcp_eingeschaltet" if an else "mcp_ausgeschaltet")
    return mcp_stand()


@bp.get("/sudo/update")
@angemeldet
def sudo_update_stand():
    _nur_papa()
    B = bestand()
    return jsonify({"erlaubt": bool(B.update_erlaubt()), "laeuft": bool(B.update_laeuft())})


@bp.post("/sudo/update")
@angemeldet
def sudo_update():
    """Updates einspielen (normal oder „voll“ = Systemkern) – derselbe Weg wie die alte App: erst sichern."""
    _nur_frei()
    d = _daten()
    if d.get("bestaetigt") is not True:
        raise RegelVerstoss(400, "Bitte die Sicherheitsfrage bestätigen.")
    B = bestand()
    if not B.update_erlaubt():
        raise RegelVerstoss(409, "Der Update-Knopf ist auf diesem Pi nicht freigeschaltet.")
    if B.update_laeuft():
        raise RegelVerstoss(409, "Die Updates laufen schon.")
    try:
        gesichert = subprocess.run(["bash", str(Path.home() / "familie" / "sicherung.sh")],
                                   capture_output=True, text=True, timeout=180).returncode == 0
    except Exception:
        gesichert = False
    if not gesichert:
        B.waechter_notiz("fehler", "Updates nicht gestartet: Sicherung fehlgeschlagen")
        raise RegelVerstoss(500, "Die Sicherung hat nicht geklappt – es wurde nichts installiert.")
    modus = ["voll"] if d.get("modus") == "voll" else []
    try:
        gestartet = subprocess.run(["systemd-run", "--user", "--unit=familie-update", "--collect",
                                    "sudo", "-n", B.UPDATE_SKRIPT] + modus, capture_output=True, text=True,
                                   timeout=20, env=B._benutzer_umgebung()).returncode == 0
    except Exception:
        gestartet = False
    if not gestartet:
        B.waechter_notiz("fehler", "Updates konnten nicht gestartet werden")
        raise RegelVerstoss(500, "Die Updates konnten nicht gestartet werden.")
    art = "Systemkern-Update" if modus else "Updates"
    _protokoll("sudo_update", neu=art)
    B.waechter_notiz("update", f"Sicherung erstellt, {art} gestartet von {g.ich['name']} (Sudo-Bereich)")
    return jsonify({"ok": True, "meldung": f"Sicherung erstellt. {art} werden jetzt installiert."})

"""🔗 Spiele-Controller per Bluetooth koppeln (30.11.2026, Papa „j“ zu Bluetooth; bluez auf dem NUC installiert).

Nur Ein-/Ausgabe, keine Flask-Abhängigkeit. Gate 1: einzelne, sich selbst beendende `bluetoothctl`-Befehle (keine
Dauer-Pipe), keine Shell. „Nur einer gleichzeitig“ über eine Dateisperre (gunicorn hat 2 Arbeitsprozesse). Am Ende ist
der NUC immer wieder „nicht koppelbar“ (pairable off) und sucht nicht mehr (scan off).
  koppeln()      → (ok, text)   sucht bis 15 s einen NEUEN Controller im Koppel-Modus, koppelt, vertraut, verbindet
  gekoppelte()   → [{mac, name, verbunden}] oder None (Bluetooth nicht verfügbar)
  entfernen(mac) → bool         nur gekoppelte Controller
"""
import fcntl
import os
import re
import subprocess

MAC_RE = re.compile(r"[0-9A-F]{2}(?::[0-9A-F]{2}){5}")
CONTROLLER_RE = re.compile(r"^Device ([0-9A-F]{2}(?::[0-9A-F]{2}){5}) (.*Wireless Controller.*)$", re.M)   # PS4 / PS5 (DualSense)
_FARBE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]|\r")
SUCHE_S = 15


def _bt(*args, timeout=5):
    """bluetoothctl-Befehl ohne Shell; Ausgabe ohne Farbcodes. Fehler/Hänger → OSError bzw. TimeoutExpired."""
    r = subprocess.run(["bluetoothctl", *args], capture_output=True, text=True, timeout=timeout)
    return _FARBE.sub("", (r.stdout or "") + (r.stderr or ""))


def ist_mac(mac):
    return bool(MAC_RE.fullmatch(str(mac or "").upper()))


def sperre_pfad():
    return os.environ.get("FAMILIE_BT_SPERRE") or f"/run/user/{os.getuid()}/familie-bt-koppeln.lock"


def gekoppelte():
    try:
        aus = []
        for mac, name in CONTROLLER_RE.findall(_bt("devices", "Paired")):
            aus.append({"mac": mac, "name": name.strip(), "verbunden": "Connected: yes" in _bt("info", mac)})
        return aus
    except (OSError, subprocess.SubprocessError):
        return None


def entfernen(mac):
    mac = str(mac or "").upper()
    liste = gekoppelte() or []
    if not ist_mac(mac) or mac not in [g["mac"] for g in liste]:   # Gate 1: nie fremde Geräte (Tastatur, Kopfhörer)
        return False
    try:
        return "removed" in _bt("remove", mac).lower()
    except (OSError, subprocess.SubprocessError):
        return False


def koppeln():
    try:
        sperre = open(sperre_pfad(), "w")
    except OSError:
        return False, "Bluetooth-Koppeln gerade nicht möglich (Sperrdatei)."
    try:
        fcntl.flock(sperre, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sperre.close()
        return False, "Es wird schon gekoppelt – bitte kurz warten."
    try:
        try:
            if "succeeded" not in _bt("power", "on"):
                return False, "Bluetooth am Wand-Rechner ist aus oder gesperrt – bitte Claude fragen."
            _bt("pairable", "on")
            alt = {g["mac"] for g in (gekoppelte() or [])}
            try:
                _bt("--timeout", str(SUCHE_S), "scan", "on", timeout=SUCHE_S + 10)
            except subprocess.TimeoutExpired:
                pass
            neu = [m for m, _ in CONTROLLER_RE.findall(_bt("devices")) if m not in alt]   # Gate 1: schon gekoppelte überspringen
            if not neu:
                return False, ("Kein Controller gefunden. Am Controller Share + PS-Taste gleichzeitig gedrückt halten, bis die "
                               "Lichtleiste schnell doppelt blinkt – dann nochmal „Koppeln“ tippen.")
            mac = neu[-1]
            p = _bt("--agent", "NoInputNoOutput", "pair", mac, timeout=30)
            if "Pairing successful" not in p and "AlreadyExists" not in p:
                return False, "Der Controller wollte nicht koppeln – nochmal in den Koppel-Modus (Share + PS) und erneut versuchen."
            _bt("trust", mac)
            try:
                _bt("connect", mac, timeout=15)
            except subprocess.TimeoutExpired:
                pass
            if "Connected: yes" in _bt("info", mac):   # Gate 1: verbunden ist der Beweis (DS4 verbindet sich oft selbst)
                return True, "🎮 Controller gekoppelt und verbunden! Ab jetzt reicht die PS-Taste zum Einschalten."
            return True, "🎮 Controller gekoppelt. Zum Verbinden einmal die PS-Taste drücken."
        except subprocess.TimeoutExpired:
            return False, "Bluetooth hat zu lange nicht geantwortet – bitte nochmal versuchen."
        except OSError:
            return False, "Bluetooth ist am Wand-Rechner nicht verfügbar – bitte Claude fragen."
    finally:
        for befehl in (("scan", "off"), ("pairable", "off")):   # Gate 1: nie koppelbar/suchend zurücklassen
            try:
                _bt(*befehl)
            except (OSError, subprocess.SubprocessError):
                pass
        fcntl.flock(sperre, fcntl.LOCK_UN)
        sperre.close()

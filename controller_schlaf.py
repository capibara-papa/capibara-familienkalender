"""🎮 Controller-Schlaf (02.12.2026, Papa: „Controller nach 5 min nichts tun ausschalten lassen“).

Eigener kleiner Dienst (familie-controller-schlaf, Benutzer-Dienst wie familie-radar). Er liest die Eingaben des
Controllers direkt vom Gerät (/dev/input/eventX, Gruppe „input“) – nur das Haupt-Gerät „… Controller“, NICHT die
Bewegungssensoren (die melden ständig). Zählt als Benutzung: jede Taste, jede deutliche Stick-/Trigger-Bewegung
(kleines Zittern der Sticks nicht). Nach N Minuten ohne Benutzung trennt er die Bluetooth-Verbindung
(bluetoothctl disconnect <MAC>) – der PS4-Controller schaltet sich dann selbst aus. PS-Taste = wieder an.
Einstellung controller_aus_min (Tabelle einstellungen): 0 = nie, sonst Minuten (Standard 5).
"""
import os
import select
import struct
import subprocess
import time

EREIGNIS = struct.Struct("llHHi")       # input_event: Sekunden, Mikrosekunden, Art, Code, Wert (64 bit)
EV_KEY, EV_ABS = 1, 3
STANDARD_MIN = 5
WAHL_MIN = (0, 5, 10, 15)
ZITTERN = 14                            # Sticks/Trigger: 0–255; kleinere Änderungen sind Zittern, keine Benutzung
INPUT = "/sys/class/input"


def minuten_einstellung():
    """controller_aus_min aus der Datenbank (Fehler → Standard)."""
    try:
        import db
        con = db.verbindung()
        try:
            z = con.execute("SELECT wert FROM einstellungen WHERE schluessel = 'controller_aus_min'").fetchone()
        finally:
            con.close()
        w = int(z[0]) if z and str(z[0]).strip() != "" else STANDARD_MIN
        return w if w in WAHL_MIN else STANDARD_MIN
    except Exception:
        return STANDARD_MIN


def controller_geraete(basis=INPUT):
    """{'/dev/input/eventX': MAC} – nur Haupt-Geräte mit „Controller“ im Namen und Bluetooth-Adresse (uniq)."""
    aus = {}
    try:
        namen = os.listdir(basis)
    except OSError:
        return aus
    for n in namen:
        if not n.startswith("event"):
            continue
        try:
            with open(os.path.join(basis, n, "device", "name"), encoding="utf-8") as f:
                name = f.read().strip()
            with open(os.path.join(basis, n, "device", "uniq"), encoding="utf-8") as f:
                mac = f.read().strip()
        except OSError:
            continue
        if "controller" in name.lower() and "motion" not in name.lower() and "touchpad" not in name.lower() and mac.count(":") == 5:
            aus["/dev/input/" + n] = mac.upper()
    return aus


class Benutzung:
    """Merkt sich je Gerät die letzte „echte“ Benutzung; Achsen erst ab deutlicher Bewegung."""

    def __init__(self):
        self.zuletzt = {}
        self.achsen = {}

    def ereignis(self, geraet, art, code, wert, jetzt):
        if art == EV_KEY:
            self.zuletzt[geraet] = jetzt
        elif art == EV_ABS:
            alt = self.achsen.setdefault(geraet, {}).get(code)
            if alt is None:
                self.achsen[geraet][code] = wert
            elif abs(wert - alt) >= (1 if code in (16, 17) else ZITTERN):   # 16/17 = Steuerkreuz-Achsen (−1/0/1)
                self.achsen[geraet][code] = wert
                self.zuletzt[geraet] = jetzt

    def ruhig_seit(self, geraet, jetzt):
        return jetzt - self.zuletzt.setdefault(geraet, jetzt)


def trennen(mac):
    try:
        r = subprocess.run(["bluetoothctl", "disconnect", mac], capture_output=True, text=True, timeout=15)
        return r.returncode == 0
    except Exception:
        return False


def hauptschleife():
    offen, b, einst, einst_zeit = {}, Benutzung(), STANDARD_MIN, 0.0
    while True:
        jetzt = time.monotonic()
        if jetzt - einst_zeit > 60:
            einst, einst_zeit = minuten_einstellung(), jetzt
        geraete = controller_geraete()
        for pfad in list(offen):                      # weg (ausgeschaltet/getrennt) → schließen
            if pfad not in geraete:
                os.close(offen.pop(pfad)[0])
                b.zuletzt.pop(pfad, None); b.achsen.pop(pfad, None)
        for pfad, mac in geraete.items():             # neu verbunden → öffnen, zählt als Benutzung
            if pfad not in offen:
                try:
                    offen[pfad] = (os.open(pfad, os.O_RDONLY | os.O_NONBLOCK), mac)
                    b.zuletzt[pfad] = jetzt
                except OSError:
                    pass
        if not offen:
            time.sleep(5)
            continue
        bereit, _, _ = select.select([fd for fd, _ in offen.values()], [], [], 2.0)
        jetzt = time.monotonic()
        for pfad, (fd, mac) in list(offen.items()):
            if fd in bereit:
                try:
                    daten = os.read(fd, EREIGNIS.size * 64)
                except OSError:
                    continue
                for i in range(0, len(daten) - EREIGNIS.size + 1, EREIGNIS.size):
                    _, _, art, code, wert = EREIGNIS.unpack_from(daten, i)
                    b.ereignis(pfad, art, code, wert, jetzt)
            if einst and b.ruhig_seit(pfad, jetzt) >= einst * 60:
                print(f"Controller {mac}: {einst} Min. ohne Benutzung → ausschalten", flush=True)
                trennen(mac)
                b.zuletzt[pfad] = jetzt                   # nicht im Sekundentakt wiederholen


if __name__ == "__main__":
    hauptschleife()

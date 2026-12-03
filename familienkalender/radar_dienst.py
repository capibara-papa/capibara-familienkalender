"""📡 Radar-Dienst (30.11.2026, Papa „j“): liest das Radar LD2410C (USB-Adapter CP2102, /dev/radar per udev-Regel
betrieb/udev/91-familie-radar.rules) dauerhaft und legt den aktuellen Stand alle ~0,5 s als kleine JSON-Datei im
Arbeitsspeicher ab (/run/user/<uid>/familie-radar.json – nicht auf die SSD, nicht in die Sicherung).

Läuft als Benutzerdienst familie-radar.service. Der Kalender (bereich_wandbildschirm.py) liest nur diese Datei:
  - Live-Bild zum Ausrichten (Wandbildschirm → Bewegungsmelder),
  - auf Wunsch als Bewegungsmelder („📡 Radar“), der den Monitor weckt/ausschaltet.

Inhalt der Datei:
  {"zeit": Unix-Zeit, "zustand": 0 niemand / 1 Bewegung / 2 still / 3 beides,
   "bewegung_cm", "bewegung_energie", "still_cm", "still_energie", "gates_bewegung": [...], "gates_still": [...],
   "zuletzt": {"100": Unix-Zeit, …}}   ← wann zuletzt jemand näher als 1,0 / 1,5 / 2 / 3 / 4 / 5 / 6 m war
oder bei Problemen {"zeit": …, "fehler": "…"}.
Das Radar misst nur die ENTFERNUNG (nicht links/rechts) und sieht durch dünne Wände und Türen.
"""
import json
import os
import select
import signal
import sys
import time

ABSTAENDE_CM = (100, 150, 200, 300, 400, 500, 600)   # Auswahl „reagiert bis …“ in den Einstellungen
NEUVERSUCH_S = 10
STILLE_S = 3          # so lange darf das Radar schweigen (normal: ~10 Rahmen/s)
PRUEF_S = 5           # so oft wird nachgesehen, ob das Radar an sein soll (Schalter „📡 Radar an/aus“)
SCHREIB_TAKT_S = 0.5


def geraet():
    return os.environ.get("FAMILIE_RADAR_GERAET", "/dev/radar")


def stand_pfad():
    return os.environ.get("FAMILIE_RADAR_JSON") or f"/run/user/{os.getuid()}/familie-radar.json"


def db_pfad():
    """Gate 1: derselbe Pfad wie der Kalender (db.DB_PFAD – in Tests auf die Prüfkopie umgebogen); FAMILIE_DB nur für Tests."""
    if os.environ.get("FAMILIE_DB"):
        return os.environ["FAMILIE_DB"]
    import db
    return str(db.DB_PFAD)


def gebraucht_aus(werte):
    """30.11.2026 (Papa: „damit das nicht dauerhaft rechnen muss“): Radar nur an, wenn der Schalter an ist – oder wenn es als
    Bewegungsmelder gewählt ist (sonst könnte es den Monitor nicht wecken)."""
    return werte.get("radar_an") == "1" or (werte.get("bewegung_an") == "1" and werte.get("bewegung_sensor") == "radar")


def gebraucht():
    import sqlite3
    try:   # nur lesend; die Datenbank läuft im WAL-Modus, Lesen stört den Kalender nicht
        con = sqlite3.connect(f"file:{db_pfad()}?mode=ro", uri=True, timeout=2)
        try:
            werte = dict(con.execute("SELECT schluessel, wert FROM einstellungen WHERE schluessel IN "
                                     "('radar_an', 'bewegung_an', 'bewegung_sensor')").fetchall())
        finally:
            con.close()
    except Exception:
        return True   # Datenbank gerade nicht lesbar → lieber weiter messen (der Bewegungsmelder könnte es brauchen)
    return gebraucht_aus(werte)


# ---------------------------------------------------------------------------------------------------- Gerät (nur Linux)
def oeffnen(pfad):
    import array
    import fcntl
    fd = os.open(pfad, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    TCGETS2, TCSETS2, BOTHER, CBAUD = 0x802C542A, 0x402C542B, 0o010000, 0o010017   # 256000 Baud kann stty nicht
    b = array.array("i", [0] * 11)
    fcntl.ioctl(fd, TCGETS2, b)
    b[0] = b[1] = b[3] = 0
    b[2] = (0o60 | 0o200 | 0o4000) & ~CBAUD | BOTHER   # CS8 | CREAD | CLOCAL
    b[9] = b[10] = 256000
    fcntl.ioctl(fd, TCSETS2, b)
    return fd


def befehl(fd, koerper):
    os.write(fd, bytes.fromhex("fdfcfbfa") + len(koerper).to_bytes(2, "little") + koerper + bytes.fromhex("04030201"))
    time.sleep(0.15)


def ingenieur(fd, an):
    """Ingenieur-Modus = zusätzlich die Energie je Entfernungs-Zone (0,75 m) – fürs Ausrichten."""
    befehl(fd, bytes.fromhex("ff000100"))
    befehl(fd, bytes.fromhex("6200" if an else "6300"))
    befehl(fd, bytes.fromhex("fe00"))


# ---------------------------------------------------------------------------------------------------- Zerlegen (rein)
def rahmen_aus(puffer):
    """Zerlegt den Puffer in Messungen; gibt (liste, rest) zurück. Halbe Rahmen bleiben im Rest, kaputte werden übersprungen."""
    aus = []
    while True:
        i = puffer.find(b"\xf4\xf3\xf2\xf1")
        if i < 0:
            return aus, puffer[-3:]
        if i + 6 > len(puffer):
            return aus, puffer[i:]
        n = int.from_bytes(puffer[i + 4:i + 6], "little")
        if n > 64:
            puffer = puffer[i + 4:]
            continue
        if i + 6 + n + 4 > len(puffer):
            return aus, puffer[i:]
        p = puffer[i + 6:i + 6 + n]
        puffer = puffer[i + 6 + n + 4:]
        if len(p) < 13 or p[1] != 0xAA:
            continue
        m = {"zustand": p[2], "bewegung_cm": int.from_bytes(p[3:5], "little"), "bewegung_energie": p[5],
             "still_cm": int.from_bytes(p[6:8], "little"), "still_energie": p[8]}
        if p[0] == 1:
            nm, ns = p[11], p[12]
            m["gates_bewegung"] = list(p[13:13 + nm + 1])
            m["gates_still"] = list(p[14 + nm:14 + nm + ns + 1])
        aus.append(m)


def naechster_cm(m):
    """Kleinste Entfernung eines erkannten Ziels (Bewegung oder still) – None, wenn niemand da ist."""
    z = m.get("zustand", 0)
    werte = ([m["bewegung_cm"]] if z in (1, 3) else []) + ([m["still_cm"]] if z in (2, 3) else [])
    return min(werte) if werte else None


def zuletzt_merken(zuletzt, m, jetzt):
    cm = naechster_cm(m)
    if cm is not None:
        for grenze in ABSTAENDE_CM:
            if cm <= grenze:
                zuletzt[str(grenze)] = jetzt
    return zuletzt


def schreiben(daten, pfad=None):
    pfad = pfad or stand_pfad()
    tmp = pfad + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(daten, f)
    os.replace(tmp, pfad)


# ---------------------------------------------------------------------------------------------------- Schleife
class Abbruch(BaseException):   # Gate 2: nicht von „except Exception“ verschluckbar (Stopp darf nie hängen)
    pass


def _ende(*_):
    raise Abbruch()


def lesen(fd, zuletzt, takt=SCHREIB_TAKT_S, stille_s=STILLE_S, pruefen=None, pruef_s=PRUEF_S):
    """Liest, bis das Gerät verschwindet (OSError / leere Daten) oder schweigt – dann zurück, damit neu geöffnet wird.
    Gate 2 (F1): Schickt das Radar länger als stille_s keinen Rahmen (Kabel ab, Radar hängt), wird NICHT die alte Messung
    als frisch weitergemeldet, sondern ein Fehler – sonst hielte der Kiosk das für „niemand da“ und schaltete aus."""
    rest, letzte, geschrieben = b"", None, 0.0
    letzter_rahmen = geprueft = time.time()
    while True:
        r, _, _ = select.select([fd], [], [], min(1.0, stille_s))
        if r:
            stueck = os.read(fd, 4096)
            if not stueck:   # USB abgezogen: lesbar, aber leer → nicht im Kreis drehen
                raise OSError("Radar liefert nichts mehr")
            liste, rest = rahmen_aus(rest + stueck)
            jetzt = time.time()
            for m in liste:
                zuletzt_merken(zuletzt, m, jetzt)
                letzte, letzter_rahmen = m, jetzt
        jetzt = time.time()
        if pruefen and jetzt - geprueft >= pruef_s:   # Schalter aus → sauber aufhören (Gerät wird geschlossen)
            geprueft = jetzt
            if not pruefen():
                return
        if jetzt - letzter_rahmen > stille_s:
            schreiben({"zeit": jetzt, "fehler": "Das Radar schweigt (Kabel locker?) – neuer Versuch läuft."})
            raise OSError("Radar schweigt")
        if jetzt - geschrieben >= takt:
            if letzte is None:
                schreiben({"zeit": jetzt, "fehler": "Radar angeschlossen, aber noch keine Messung"})
            else:
                schreiben(dict(letzte, zeit=jetzt, zuletzt=zuletzt))
            geschrieben = jetzt


def main():
    signal.signal(signal.SIGTERM, _ende)
    zuletzt = {}
    while True:
        fd = None
        try:
            if not gebraucht():   # aus: Radar gar nicht öffnen, nur ab und zu nachsehen
                schreiben({"zeit": time.time(), "aus": True})
                time.sleep(PRUEF_S)
                continue
            fd = oeffnen(geraet())
            ingenieur(fd, True)
            lesen(fd, zuletzt, pruefen=gebraucht)
        except Abbruch:
            break
        except OSError as e:
            try:
                schreiben({"zeit": time.time(), "fehler": f"Radar nicht erreichbar ({e.__class__.__name__}: {e})"})
            except OSError:
                pass
            print(f"Radar: {e} – neuer Versuch in {NEUVERSUCH_S} s", file=sys.stderr, flush=True)
            try:
                time.sleep(NEUVERSUCH_S)
            except Abbruch:
                break
        finally:
            if fd is not None:
                try:
                    ingenieur(fd, False)
                except OSError:
                    pass
                os.close(fd)
    try:
        os.remove(stand_pfad())
    except OSError:
        pass


if __name__ == "__main__":
    main()

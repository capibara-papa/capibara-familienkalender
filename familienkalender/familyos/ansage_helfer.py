"""Hilfsprogramm für Sprachansagen auf Google-Nest- und Apple-Lautsprechern (Stufe S7d).

ZWECK:          Text → Sprache (offline mit Piper, deutsche Stimme „Thorsten“) und Abspielen im Heimnetz:
                Google Nest/Home über Cast (pychromecast), Apple HomePod/AirPlay über pyatv. Außerdem: Lautsprecher
                im Heimnetz suchen.
VERANTWORTUNG:  Läuft als EIGENES Programm in einer getrennten Python-Umgebung (<ansage>/venv) – die schweren
                Bibliotheken kommen so nie in den Kalender-Server. Wird von ansage.py mit Zeitlimit aufgerufen,
                antwortet immer mit einer JSON-Zeile auf stdout. Importiert nichts aus FamilyOS.
                Für Google stellt es die Ansage-Datei kurz über einen eigenen kleinen Webserver bereit (Port 8765,
                nur für die Dauer der Ansage), weil Nest-Geräte die Datei selbst abholen und den Kalender-Server
                (nur 127.0.0.1) nicht erreichen. Adresse = IP des Pi (Nest-Geräte lösen keine .local-Namen auf).
ZUSAMMENSPIEL:  ansage.py (Flask) ruft:  <python> ansage_helfer.py suchen
                                         <python> ansage_helfer.py sagen  < {"text":…, "ziele":[…], "lautstaerke":…}
GRUNDREGELN:    nichts verlässt das Heimnetz; keine Konten, keine Cloud.
Lizenzen:       piper-tts GPL-3.0 (eigenes Programm, unverändert genutzt), Stimme thorsten MIT/Daten CC0,
                pychromecast MIT, pyatv MIT.
"""

import asyncio
import http.server
import json
import os
import socket
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

ORDNER = Path(os.environ.get("FAMILYOS_ANSAGE", Path(__file__).resolve().parent))
STIMME = ORDNER / "stimmen" / "de_DE-thorsten-medium.onnx"
DATEIEN = ORDNER / "dateien"
PORT = int(os.environ.get("FAMILYOS_ANSAGE_PORT", "8765"))


def ausgabe(**daten):
    print(json.dumps(daten, ensure_ascii=False), flush=True)


# ---------------------------------------------------------------- Sprache


def sprechen(text, datei):
    """Text → WAV mit Piper (offline). Gibt die Dauer der Erzeugung in Sekunden zurück."""
    start = time.monotonic()
    subprocess.run([sys.executable, "-m", "piper", "-m", str(STIMME), "-f", str(datei)],
                   input=text.encode("utf-8"), check=True, capture_output=True, timeout=60)
    return round(time.monotonic() - start, 1)


def eigene_ip(ziel_ip="192.168.1.1"):
    """IP-Adresse des Pi im Heimnetz (die Schnittstelle, über die das Ziel erreicht wird)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect((ziel_ip, 9))
        return s.getsockname()[0]
    finally:
        s.close()


class _Bereitsteller:
    """Kleiner Webserver, der genau EINE Datei kurz bereitstellt (für Google-Geräte)."""

    def __init__(self, datei):
        name = "/" + datei.name

        class Antwort(http.server.BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                if self.path != name:
                    self.send_error(404)
                    return
                daten = datei.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "audio/wav")
                self.send_header("Content-Length", str(len(daten)))
                self.end_headers()
                self.wfile.write(daten)

            def log_message(self, *_):
                pass

        self.server = http.server.ThreadingHTTPServer(("0.0.0.0", PORT), Antwort)
        self.faden = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.faden.start()

    def ende(self):
        self.server.shutdown()
        self.server.server_close()


# ---------------------------------------------------------------- Google (Cast)


def google_abspielen(ziel, url, lautstaerke, dauer):
    import pychromecast

    casts, browser = pychromecast.get_listed_chromecasts(known_hosts=[ziel["ip"]], timeout=8) \
        if ziel.get("ip") else pychromecast.get_listed_chromecasts(friendly_names=[ziel["name"]], timeout=8)
    try:
        if not casts:
            return False, "nicht gefunden"
        cast = casts[0]
        cast.wait(timeout=10)
        alt = cast.status.volume_level if cast.status else None
        if lautstaerke is not None:
            cast.set_volume(lautstaerke / 100)
        mc = cast.media_controller
        mc.play_media(url, "audio/wav", title="FamilyOS")
        mc.block_until_active(timeout=10)
        time.sleep(dauer + 2)  # warten, bis die Ansage durch ist (die Datei muss so lange abrufbar sein)
        if lautstaerke is not None and alt is not None:
            cast.set_volume(alt)
        return True, "gespielt"
    finally:
        pychromecast.discovery.stop_discovery(browser)


# ---------------------------------------------------------------- Apple (AirPlay)


async def _apple(ziel, datei, lautstaerke):
    import pyatv

    schleife = asyncio.get_running_loop()
    treffer = await pyatv.scan(schleife, hosts=[ziel["ip"]] if ziel.get("ip") else None, timeout=6)
    treffer = [t for t in treffer if not ziel.get("name") or t.name == ziel["name"] or ziel.get("ip")]
    if not treffer:
        return False, "nicht gefunden"
    geraet = await pyatv.connect(treffer[0], schleife)
    try:
        if lautstaerke is not None:
            try:
                await geraet.audio.set_volume(float(lautstaerke))
            except Exception:
                pass  # nicht jedes Gerät erlaubt das – dann in seiner eigenen Lautstärke
        await geraet.stream.stream_file(str(datei))
        return True, "gespielt"
    finally:
        geraet.close()


def apple_abspielen(ziel, datei, lautstaerke):
    return asyncio.run(_apple(ziel, datei, lautstaerke))


# ---------------------------------------------------------------- Befehle


def suchen():
    import pyatv
    import pychromecast

    geraete = []
    casts, browser = pychromecast.get_chromecasts(timeout=8)
    pychromecast.discovery.stop_discovery(browser)
    for c in casts:
        i = c.cast_info
        geraete.append({"art": "google", "name": i.friendly_name, "ip": str(i.host), "modell": i.model_name or ""})

    async def apple():
        for d in await pyatv.scan(asyncio.get_running_loop(), timeout=6):
            protokolle = {s.protocol.name for s in d.services}
            if "AirPlay" in protokolle or "RAOP" in protokolle:
                geraete.append({"art": "apple", "name": d.name, "ip": str(d.address),
                                "modell": d.device_info.model_str or ""})

    asyncio.run(apple())
    ausgabe(ok=True, geraete=sorted(geraete, key=lambda g: (g["art"], g["name"])))


def sagen(auftrag):
    text = str(auftrag.get("text", "")).strip()[:600]
    if not text:
        ausgabe(ok=False, fehler="kein Text")
        return
    DATEIEN.mkdir(parents=True, exist_ok=True)
    for alt in DATEIEN.glob("*.wav"):  # Reste älterer Ansagen aufräumen
        if time.time() - alt.stat().st_mtime > 600:
            alt.unlink(missing_ok=True)
    datei = DATEIEN / f"{uuid.uuid4().hex}.wav"
    erzeugt = sprechen(text, datei)
    import wave
    with wave.open(str(datei)) as w:
        dauer = w.getnframes() / w.getframerate()
    ergebnisse = []
    ziele = auftrag.get("ziele") or []
    bereit = None
    try:
        if any(z.get("art") == "google" for z in ziele):
            bereit = _Bereitsteller(datei)
        for z in ziele:
            try:
                if z.get("art") == "google":
                    url = f"http://{eigene_ip(z.get('ip') or '192.168.1.1')}:{PORT}/{datei.name}"
                    ok, meldung = google_abspielen(z, url, auftrag.get("lautstaerke"), dauer)
                elif z.get("art") == "apple":
                    ok, meldung = apple_abspielen(z, datei, auftrag.get("lautstaerke"))
                else:
                    ok, meldung = False, "unbekannte Art"
            except Exception as e:
                ok, meldung = False, str(e)[:200]
            ergebnisse.append({"name": z.get("name", ""), "ok": ok, "meldung": meldung})
    finally:
        if bereit:
            bereit.ende()
        datei.unlink(missing_ok=True)
    ausgabe(ok=all(e["ok"] for e in ergebnisse) if ergebnisse else True, erzeugt_sek=erzeugt,
            dauer_sek=round(dauer, 1), ergebnisse=ergebnisse)


def pruefen():
    """Ist alles da (Stimme, Bibliotheken)? Für die Anzeige in den Einstellungen."""
    fehlt = []
    if not STIMME.exists():
        fehlt.append("Stimme")
    for modul in ("piper", "pychromecast", "pyatv"):
        try:
            __import__(modul)
        except ImportError:
            fehlt.append(modul)
    ausgabe(ok=not fehlt, fehlt=fehlt)


if __name__ == "__main__":
    befehl = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        if befehl == "suchen":
            suchen()
        elif befehl == "sagen":
            sagen(json.loads(sys.stdin.read() or "{}"))
        elif befehl == "pruefen":
            pruefen()
        else:
            ausgabe(ok=False, fehler="Befehl: suchen | sagen | pruefen")
    except Exception as e:  # immer eine lesbare Antwort
        ausgabe(ok=False, fehler=str(e)[:300])

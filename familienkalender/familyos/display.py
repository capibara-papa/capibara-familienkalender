"""Wanddisplay (Stufe S9): Display-Schlaf (H16) und Sperrseite /blocked (B6.4).

ZWECK:          - Display-Schlaf: Die App macht den Bildschirm im eingestellten Nachtfenster nach kurzer Ruhe schwarz
                  (Einstellung display_schlaf, z. B. „22:30-06:00“, Standard aus) und meldet das hier. Der Server
                  versucht dann, den Bildschirm wirklich abzuschalten: Hintergrundlicht (offizielles Touch-Display)
                  oder HDMI-CEC (Fernseher). Klappt beides nicht (z. B. Monitor ohne CEC), bleibt es schwarz.
                - /blocked: „Du darfst hier nicht rein“ – Ziel für gesperrte Adressen am Wanddisplay.
VERANTWORTUNG:  POST /display nur vom Pi selbst (127.0.0.1) – sonst könnte jedes Gerät im WLAN den Bildschirm
                abschalten. Alle Versuche mit Zeitlimit im Hintergrund; Fehler werden still ignoriert.
ZUSAMMENSPIEL:  api.py (/oberflaeche liefert display_schlaf), verwaltung.py (Einstellung), App: zustand/sitzung.dart.
"""

import subprocess
import threading
from pathlib import Path

from flask import jsonify, request

from .api import _daten, bp
from .regeln import RegelVerstoss
from .web import bp as web_bp


def _versuche(an):
    """Bildschirm wirklich an-/abschalten – erster Weg, der klappt, gewinnt."""
    ergebnis = []
    for bl in Path("/sys/class/backlight").glob("*/bl_power"):
        try:
            bl.write_text("0" if an else "4")  # 0 = an, 4 = aus
            ergebnis.append(f"hintergrundlicht:{bl.parent.name}")
            return ergebnis
        except OSError:
            ergebnis.append(f"hintergrundlicht:{bl.parent.name}:keine Rechte")
    try:
        r = subprocess.run(["cec-ctl", "-d", "/dev/cec0", "--to", "0", "--image-view-on" if an else "--standby"],
                           capture_output=True, text=True, timeout=8)
        ergebnis.append("cec:ok" if "Not Acknowledged" not in r.stdout else "cec:keine Antwort")
    except Exception:
        ergebnis.append("cec:nicht vorhanden")
    return ergebnis


@bp.post("/display")
def display_schalten():
    """Vom Wanddisplay selbst: {an: true|false}. Nur von 127.0.0.1."""
    if request.remote_addr not in ("127.0.0.1", "::1"):
        raise RegelVerstoss(403, "Nur das Wanddisplay selbst darf den Bildschirm schalten.")
    an = bool(_daten().get("an", True))
    threading.Thread(target=_versuche, args=(an,), daemon=True).start()
    return jsonify({"ok": True, "an": an})


SPERRSEITE = """<!doctype html>
<html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Gesperrt</title>
<style>
 body{margin:0;height:100vh;display:flex;align-items:center;justify-content:center;flex-direction:column;
      font-family:system-ui,sans-serif;background:#1f2a44;color:#fff;text-align:center}
 .gross{font-size:120px} h1{font-size:44px;margin:12px} p{font-size:24px;opacity:.85}
 a{display:inline-block;margin-top:28px;padding:18px 36px;border-radius:40px;background:#fff;color:#1f2a44;
   font-size:26px;font-weight:700;text-decoration:none}
</style></head><body>
<div class="gross">🚫</div>
<h1>Du darfst hier nicht rein</h1>
<p>Am Familien-Display geht nur der Familienkalender.</p>
<a href="/woche">Zurück zum Kalender</a>
</body></html>"""


@web_bp.get("/blocked")
def gesperrt():
    """B6.4: Ziel für gesperrte Adressen am Wanddisplay (z. B. vom Kiosk-Browser umgeleitet)."""
    return SPERRSEITE, 200, {"Content-Type": "text/html; charset=utf-8"}

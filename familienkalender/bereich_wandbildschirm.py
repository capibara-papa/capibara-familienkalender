"""Bereich Wandbildschirm (Kiosk am NUC) – aus neu_funktionen.py herausgelöst am 25.11.2026 (Neuordnung, Schritt 1).

Enthält: Messung und Lebenszeichen des Kiosk-Browsers (/kiosk-mess, /kiosk-lebt), Bildschirm-Auflösung (monitor_*),
Auswahl im laufenden Bildschirmschoner (/schoner/wahl), Monitor per Fingertipp wecken (/monitor-wach),
Übersichtsseite /wandbildschirm, Werte des Kalender-Rechners (System-Kachel, /rechner-werte.json),
„📱 Aufs Handy“ (/aufs-handy.json) und den Schalter „feste Kopf- und Fußzeile“ (woche_fest).

Wird am Ende von neu_funktionen.py geladen; dessen Hilfen (ist_kiosk, _nur_eltern …) stehen dann schon bereit.
Die öffentlichen Namen werden dort wieder angeboten (z. B. neu_funktionen.monitor_anwenden für den Kiosk-Wächter).
"""

import json as _json
import re as _re
import subprocess as _subprocess
import time as _time
from datetime import datetime as _datetime
from pathlib import Path as _Pfad

from flask import abort, flash as _flash, redirect as _redirect, request
from flask_login import current_user, login_required

import app as A
import db
# --- Importe aus anderen Teilen (automatisch, werkzeuge/bereich_verschieben.py) ---
import schoner_quellen as SQ
from bereich_anmeldung import (_qr_basis, aus_meldung_an)  # noqa: E501
from bereich_einstellungen import (hg_daten)  # noqa: E501
from bereich_muell import (muell_titel)  # noqa: E501
from neu_funktionen import (STICHWORTE, _nur_eltern, ist_kiosk, kiosk_sparsam)  # noqa: E501
# --- Ende der automatischen Importe ---



# ---------------------------------------------------------------------------
# test003 (17.11., Kiosk weich): Messwerte der Kiosk-Seite (nur vom Pi selbst) – Bildrate, Ruckler, lange Aufgaben,
# was gerade zu sehen ist. Für Claude zum Vorher/Nachher-Vergleich; die letzten 600 Zeilen bleiben.
# ---------------------------------------------------------------------------
@A.app.route("/kiosk-mess", methods=["POST"])
def neu_kiosk_mess():
    from pathlib import Path
    if request.remote_addr not in ("127.0.0.1", "::1"):
        return ("", 204)
    d = request.get_json(silent=True, force=True) or {}
    p = Path.home() / "familie" / "daten" / "kiosk_mess.log"
    try:
        alt_ = p.read_text(encoding="utf-8").splitlines()[-599:] if p.exists() else []
        p.write_text("\n".join(alt_ + [_datetime.now().strftime("%Y-%m-%d %H:%M:%S") + " " + _json.dumps(d, ensure_ascii=False)[:1500]])
                     + "\n", encoding="utf-8")
    except Exception:
        pass
    return ("", 204)


@A.app.route("/kiosk-lebt", methods=["POST"])
def neu_kiosk_lebt():
    """23.11.2026: Lebenszeichen des Wandbildschirms (alle 30 s, nur localhost) – der Einfrier-Wächter
    (kiosk_waechter.py) startet den Browser neu, wenn 6 Minuten nichts kommt."""
    from pathlib import Path
    if request.remote_addr not in ("127.0.0.1", "::1"):
        return ("", 204)
    try:
        lebt = Path.home() / "familie" / "daten" / "kiosk_lebt"
        # 24.11.2026 (Wunsch „nach dem Neustart ruckelt es, bis die Auflösung stimmt“): erstes Lebenszeichen nach dem Laden
        # der Seite (start=1) bzw. nach > 45 s Stille -> gewünschte Auflösung sofort setzen, nicht erst beim Wächter (bis 3 Min.)
        import time as _t0
        if request.args.get("start") == "1" or not lebt.exists() or _t0.time() - lebt.stat().st_mtime > 45:
            import threading
            threading.Thread(target=monitor_anwenden, daemon=True).start()
        lebt.write_text(_datetime.now().isoformat(timespec="seconds"), encoding="utf-8")
        ruhig = request.args.get("ruhig", "")
        if ruhig.isdigit():   # 24.11.2026: Zeitpunkt der letzten Bedienung (Sekunden seit 1970) für den Nacht-Wächter
            import time as _t
            (Path.home() / "familie" / "daten" / "kiosk_bedient").write_text(str(int(_t.time()) - int(ruhig)), encoding="utf-8")
    except Exception:
        pass
    return ("", 204)


@A.app.route("/kiosk-mess/auftrag")
def neu_kiosk_auftrag():
    """Versuchs-Auftrag für die Kiosk-Seite: {"id": …, "css": "…"} aus daten/kiosk_auftrag.json (nur localhost)."""
    from flask import jsonify
    from pathlib import Path
    if request.remote_addr not in ("127.0.0.1", "::1"):
        return jsonify({})
    try:
        datei = Path.home() / "familie" / "daten" / "kiosk_auftrag.json"
        d = _json.loads(datei.read_text(encoding="utf-8"))
        # 17.11.2026: ein Messversuch endet nach 15 Minuten von selbst – „wach“ tippt sonst dauernd unsichtbar
        # auf den Bildschirm (schließt offene Menüs, hält den Bildschirmschoner fern)
        if _time.time() - datei.stat().st_mtime > 900:
            return jsonify({"id": "abgelaufen-" + str(d.get("id", "")), "css": "", "hg": "an", "wach": False})
        return jsonify({"id": str(d.get("id", "")), "css": str(d.get("css", ""))[:4000],
                        "hg": d.get("hg") if d.get("hg") in ("an", "aus") else None, "wach": bool(d.get("wach"))})
    except Exception:
        return jsonify({})


# ----------------------------------------------------------------------------------------------------------------------
# 23.11.2026 (Wunsch „Auflösung dauerhaft, unter System einstellbar“): gewünschte Bildschirm-Auflösung des Wandbildschirms.
# Gespeichert in daten/monitor_modus (z. B. „1920x1080@60.000000“, leer = Standard des Monitors). Gesetzt wird sie sofort,
# nach dem Wieder-Einschalten (monitor.sh an) und vom Einfrier-Wächter alle 2 Minuten, falls sie verloren ging
# (z. B. nach einem Neustart des Wandbildschirms). Nur am Kiosk-Ausgang über wlr-randr – ohne Administratorrechte.
# ----------------------------------------------------------------------------------------------------------------------
MONITOR_DATEI = _Pfad.home() / "familie" / "daten" / "monitor_modus"


def _wlr(*args):
    import os
    umg = dict(os.environ, XDG_RUNTIME_DIR=f"/run/user/{os.getuid()}", WAYLAND_DISPLAY="wayland-0")
    return _subprocess.run(["wlr-randr", *args], capture_output=True, text=True, timeout=8, env=umg)


def monitor_modi():
    """{"ausgang", "aktuell", "bevorzugt", "modi": [(wert, text)]} – oder None (kein Wandbildschirm erkannt)."""
    try:
        r = _wlr()
    except Exception:
        return None
    if r.returncode != 0 or not r.stdout.strip():
        return None
    aus = {"ausgang": r.stdout.split()[0], "aktuell": None, "bevorzugt": None, "modi": [],
           "an": "Enabled: yes" in r.stdout}
    gesehen = set()
    for z in r.stdout.splitlines():
        m = _re.match(r"\s+(\d+)x(\d+) px, ([\d.]+) Hz(.*)", z)
        if not m:
            continue
        wert = f"{m.group(1)}x{m.group(2)}@{m.group(3)}"
        if "current" in m.group(4):
            aus["aktuell"] = wert
        if "preferred" in m.group(4):
            aus["bevorzugt"] = wert
        kurz = (m.group(1), m.group(2), round(float(m.group(3))))
        if kurz in gesehen or int(m.group(1)) < 1280:
            continue
        gesehen.add(kurz)
        aus["modi"].append((wert, f"{m.group(1)} × {m.group(2)} ({kurz[2]} Hz)"))
    return aus


def monitor_wunsch():
    try:
        return MONITOR_DATEI.read_text(encoding="utf-8").strip()
    except Exception:
        return ""


def monitor_anwenden():
    """Gewünschte Auflösung setzen, falls sie nicht schon gilt. Rückgabe: Text für Meldungen/Protokoll."""
    d = monitor_modi()
    if not d:
        return "kein Wandbildschirm erkannt"
    if not d["an"]:   # nachts absichtlich aus (Nachtmodus) – nicht aufwecken
        return "Monitor ist aus"
    ziel = monitor_wunsch() or d["bevorzugt"]
    if not ziel or ziel == d["aktuell"]:
        return "passt"
    r = _wlr("--output", d["ausgang"], "--mode", ziel + "Hz")
    return "gesetzt: " + ziel if r.returncode == 0 else "Fehler: " + (r.stderr or "")[:120]


A.app.jinja_env.globals.update(monitor_modi=monitor_modi, monitor_wunsch=monitor_wunsch)


@A.app.route("/system/monitor-modus", methods=["POST"])
@login_required
def system_monitor_modus():
    _nur_eltern()
    w = request.form.get("modus", "")
    d = monitor_modi() or {"modi": []}
    if w and w not in [m[0] for m in d["modi"]]:
        _flash("Diese Auflösung kennt der Monitor nicht.")
        return _redirect("/system")
    try:
        MONITOR_DATEI.write_text(w, encoding="utf-8")
    except Exception:
        pass
    _flash("🖥 Auflösung gespeichert – " + monitor_anwenden())
    return _redirect("/system")


# 23.11.2026 (Wunsch „beim Bildschirmschoner selbst auswählen, was kommt“): Auswahl direkt im laufenden Schoner.
# Der Schoner läuft abgemeldet – deshalb vom Wandbildschirm (localhost) ohne Anmeldung, sonst nur Eltern.
@A.app.route("/schoner/wahl", methods=["POST"])
def neu_schoner_wahl():
    from flask import jsonify
    if not (request.remote_addr in ("127.0.0.1", "::1") or (current_user.is_authenticated and current_user.ist_eltern)):
        return jsonify({"ok": False}), 403
    d = request.get_json(silent=True) or {}
    erlaubt = dict(SCHONER_QUELLEN)
    q = [x for x in (d.get("quellen") or []) if x in erlaubt]
    paket = str(d.get("paket") or "")
    if not q or (paket and not _re.fullmatch(r"[a-z0-9_]{2,40}", paket)):
        return jsonify({"ok": False, "fehler": "ungültige Auswahl"}), 400
    con = db.verbindung()
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('schoner_quellen', ?)", (",".join(q),))
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('schoner_hg_paket', ?)", (paket if "hg" in q else "",))
    con.commit()
    con.close()
    return jsonify({"ok": True})


# 04.12.2026 (Papa: „wenn wir beim Essen sitzen und ich den Monitor über den Button ausstelle, geht er immer wieder an“):
# 🤫 Ruhe. Der Knopf „Monitor aus“ ruft /monitor/ruhe: Monitor aus + Datei daten/monitor_ruhe (Zeitpunkt „Ruhe bis“ als
# Sekunden seit 1970 – von beiden gunicorn-Prozessen lesbar, atomar geschrieben). Solange sie gilt, weckt der
# Bewegungsmelder NICHT (/monitor-wach mit {"grund": "bewegung"}). Ein echter Fingertipp (jeder andere Aufruf) weckt und
# hebt die Ruhe auf. Spätestens nach RUHE_STUNDEN endet sie von selbst. Unlesbare Datei = keine Ruhe (sichere Richtung).
RUHE_STUNDEN = 3
RUHE_DATEI = MONITOR_DATEI.parent / "monitor_ruhe"
_LOG_GEDROSSELT = {"zeit": 0.0}


def ruhe_bis():
    """Zeitpunkt (Sekunden) bis zu dem Ruhe gilt – oder None (keine/abgelaufen/unlesbar)."""
    try:
        bis = float(RUHE_DATEI.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None
    return bis if bis > _time.time() else None


def ruhe_setzen():
    import os
    bis = _time.time() + RUHE_STUNDEN * 3600
    tmp = RUHE_DATEI.with_name(RUHE_DATEI.name + f".{os.getpid()}.tmp")
    try:
        tmp.write_text(str(bis), encoding="utf-8")
        os.replace(tmp, RUHE_DATEI)
    finally:
        tmp.unlink(missing_ok=True)
    return bis


def ruhe_aufheben():
    try:
        RUHE_DATEI.unlink()
    except OSError:
        pass


def _wach_log(text):
    try:
        with open(MONITOR_DATEI.parent / "monitor_wach.log", "a", encoding="utf-8") as f:
            f.write(_datetime.now().strftime("%Y-%m-%d %H:%M:%S") + " " + text + "\n")
    except Exception:
        pass


def _monitor_sh(zustand):
    try:
        _subprocess.run([str(MONITOR_DATEI.parent.parent / "monitor.sh"), zustand], capture_output=True, text=True, timeout=10)
        return True
    except Exception:
        return False


@A.app.route("/monitor/ruhe", methods=["POST"])
def neu_monitor_ruhe():
    """Knopf „Monitor aus“: aus + Ruhe vor dem Bewegungsmelder (bis Fingertipp, höchstens RUHE_STUNDEN)."""
    from flask import jsonify
    if request.remote_addr not in ("127.0.0.1", "::1"):
        return jsonify({"ok": False}), 403
    try:
        bis = ruhe_setzen()
    except OSError:
        bis = None
    ok = _monitor_sh("aus")
    _wach_log("Knopf – Monitor aus, Ruhe bis " + (_datetime.fromtimestamp(bis).strftime("%H:%M") if bis else "? (Datei nicht schreibbar)"))
    return jsonify({"ok": ok, "ruhe_bis": bis})


# 23.11.2026 (Prüfung „wacht der Monitor per Fingertipp auf, wenn er aus ist?“): jeder Tipp am Wandbildschirm meldet sich
# hier (höchstens alle 15 s); ist der Monitor aus, wird er eingeschaltet. Protokoll in daten/monitor_wach.log.
@A.app.route("/monitor-wach", methods=["POST"])
def neu_monitor_wach():
    from flask import jsonify
    if request.remote_addr not in ("127.0.0.1", "::1"):
        return jsonify({"ok": False}), 403
    j = request.get_json(silent=True) if request.is_json else None
    grund = j.get("grund") if isinstance(j, dict) else None   # alles Unklare zählt als Tipp (weckt)
    if grund == "bewegung" and ruhe_bis():   # 04.12.2026: 🤫 Ruhe per Knopf – Bewegung weckt nicht
        if _time.time() - _LOG_GEDROSSELT["zeit"] > 600:
            _LOG_GEDROSSELT["zeit"] = _time.time()
            _wach_log("Bewegung – Ruhe per Knopf, Monitor bleibt aus")
        return jsonify({"ok": True, "ruhe": True})
    if grund != "bewegung":
        ruhe_aufheben()   # echter Fingertipp beendet die Ruhe
    d = monitor_modi()
    an = bool(d and d.get("an"))
    if d and not an:
        _monitor_sh("an")
    wer = "Bewegung" if grund == "bewegung" else "Tipp"
    _wach_log(wer + (" – Monitor war an" if an else " – Monitor war AUS → eingeschaltet"))
    return jsonify({"ok": True, "war_an": an})


# ---------------------------------------------------------------------------
# 24.11.2026 (Durchsicht Punkt 4 „Wandbildschirm-Einstellungen an vier Stellen“): Übersicht mit Sprung zur Stelle
# ---------------------------------------------------------------------------
@A.app.route("/wandbildschirm")
@login_required
def neu_wandbildschirm():
    from flask import render_template
    _nur_eltern()
    zeilen = []
    try:
        mm = monitor_wunsch() or ((monitor_modi() or {}).get("aktuell") or "automatisch")
    except Exception:
        mm = "unbekannt"
    zeilen.append({"symbol": "📐", "titel": "Auflösung", "wert": str(mm).split("@")[0].replace("x", " × "), "link": "/system"})
    zeilen.append({"symbol": "⚡", "titel": "Leistung", "wert": "❄️ ganz ruhig" if A.app.jinja_env.globals["kiosk_ruhig"]() else "sparsam (kühler)" if kiosk_sparsam() else "volle Leistung", "link": "/system"})
    n = A.nacht_einstellungen()
    nacht = (f"{n['von']}–{n['bis']} Uhr · " + ({"aus": f"Monitor aus nach {n['aus_min']} Min.", "dimmen": "gedimmt"}.get(n["modus"], n["modus"]))) if n["an"] else "aus"
    zeilen.append({"symbol": "🌙", "titel": "Nachtmodus", "wert": nacht, "link": "/fotos"})
    s = A.schoner_einstellungen()
    try:
        start = int(A.schoner_start_sek())
    except Exception:
        start = int(s.get("schoner_minuten") or 5) * 60
    zeilen.append({"symbol": "🖼", "titel": "Bildschirmschoner",
                   "wert": (f"nach {start // 60} Min. {start % 60} s".replace(" 0 s", "") if s.get("schoner_aktiv") == "1" else "aus"), "link": "/fotos"})
    d = hg_daten()["display"]
    paket = d.get("paket") or "-"
    zeilen.append({"symbol": "🎨", "titel": "Hintergrund (für alle)", "wert": (paket if d.get("an") else "aus"), "link": "/hintergruende-familie"})
    kreise = []
    for art, (sym, titel, _a, _p) in KIOSK_KREISE.items():
        link, minuten = _kreis_werte(art)
        if (link or "").strip():
            kreise.append(f"{sym} {titel} ({minuten} Min.)")
    zeilen.append({"symbol": "⭕", "titel": "Knöpfe unten rechts", "wert": ", ".join(kreise) or "keine", "link": "/einstellungen/woche"})
    zeilen.append({"symbol": "🤸", "titel": "Figuren in der Wochenansicht", "wert": "je Person einstellbar (Gestaltung)", "link": "/meine-ansicht"})
    zeilen.append({"symbol": "🌡", "titel": "System-Kachel (Temperatur, CPU)", "wert": "an" if sys_kachel_an() else "aus", "link": "#sysSchalter"})
    zeilen.append({"symbol": "🔔", "titel": "System-Hinweise aufs Handy", "wert": "an" if aus_meldung_an() else "aus", "link": "/system"})
    zeilen.append({"symbol": "🔐", "titel": "Anmeldung (Karte, Handy, PIN)", "wert": "Karte, QR, PIN-Anordnung", "link": "/system/anmeldung"})
    return render_template("neu_wandbildschirm.html", zeilen=zeilen, raw_woche_fest=(A._einst_wert("woche_fest") or "1") == "1")


A.EINST_TEXTE["/wandbildschirm"] = "Alles zum großen Bildschirm an der Wand auf einen Blick – mit Sprung zur Einstellung."
STICHWORTE["/wandbildschirm"] = "wandbildschirm kiosk monitor bildschirm auflösung leistung nacht nachtmodus schoner bildschirmschoner knöpfe figuren bewegungsmelder bewegung präsenz praesenz sensor myggspray anwesenheit"


# ---------------------------------------------------------------------------
# 24.11.2026 (Wunsch „Kachel für die System-Temperatur unten bei den Countdowns, mit CPU-Last – gut lesbar,
# ein- und ausschaltbar“): Werte des Kalender-Rechners. Nur lesen aus /proc und /sys (Linux); anderswo None.
# ---------------------------------------------------------------------------
_CPU_LETZT = {"werte": None}
_FUEHLER = {}   # gefundener Prozessor-Temperaturfühler (einmal suchen)


def _cpu_prozent():
    """Prozessor-Auslastung seit der letzten Abfrage (0–100) aus /proc/stat."""
    try:
        with open("/proc/stat", encoding="ascii") as f:
            teile = [int(x) for x in f.readline().split()[1:]]
    except OSError:
        return None
    leer, gesamt = teile[3] + (teile[4] if len(teile) > 4 else 0), sum(teile)
    alt, _CPU_LETZT["werte"] = _CPU_LETZT["werte"], (leer, gesamt)
    if not alt or gesamt <= alt[1]:
        return None
    return max(0, min(100, round(100 * (1 - (leer - alt[0]) / (gesamt - alt[1])))))


def sys_werte():
    import os
    import time
    w = {"temp": None, "cpu": _cpu_prozent(), "last": None, "ram": None, "laeuft_h": None, "kerne": os.cpu_count()}
    try:   # Prozessor-Temperatur: nur den Prozessor-Fühler lesen (der WLAN-Fühler antwortet langsam, ~40 ms)
        if "pfad" not in _FUEHLER:
            _FUEHLER["pfad"] = None
            for z in sorted(os.listdir("/sys/class/thermal")):
                if z.startswith("thermal_zone") and open(f"/sys/class/thermal/{z}/type", encoding="ascii").read().strip() in ("x86_pkg_temp", "cpu-thermal", "cpu_thermal"):
                    _FUEHLER["pfad"] = f"/sys/class/thermal/{z}/temp"
                    break
        if _FUEHLER["pfad"]:
            w["temp"] = int(open(_FUEHLER["pfad"], encoding="ascii").read()) // 1000
    except (OSError, ValueError):
        pass
    try:
        w["last"] = round(os.getloadavg()[0], 2)
    except (OSError, AttributeError):
        pass
    try:
        mem = {}
        for z in open("/proc/meminfo", encoding="ascii"):
            k, v = z.split(":", 1)
            mem[k] = int(v.split()[0])
        w["ram"] = round(100 * (1 - mem["MemAvailable"] / mem["MemTotal"]))
        w["laeuft_h"] = round(float(open("/proc/uptime", encoding="ascii").read().split()[0]) / 3600, 1)
    except (OSError, KeyError, ValueError):
        pass
    w["zeit"] = time.strftime("%H:%M:%S")
    return w


def sys_kachel_an():
    return A._einst_wert("sys_kachel") != "0"   # Standard: an (Wunsch)


@A.app.route("/rechner-werte.json")
def neu_system_werte():
    """Für die System-Kachel (alle 15 s). Am Kiosk auch abgemeldet sichtbar – wie die Wochenansicht."""
    from flask import jsonify
    if not (current_user.is_authenticated or ist_kiosk()):
        abort(403)
    return jsonify(sys_werte())


@A.app.route("/wandbildschirm/sys-kachel", methods=["POST"])
@login_required
def neu_sys_kachel_schalten():
    _nur_eltern()
    con = db.verbindung()
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('sys_kachel', ?)", ("1" if request.form.get("an") else "0",))
    con.commit()
    con.close()
    _flash("Gespeichert.")
    return _redirect("/wandbildschirm")


A.app.jinja_env.globals.update(sys_werte=sys_werte, sys_kachel_an=sys_kachel_an)


# ---------------------------------------------------------------------------
# 24.11.2026 (Wunsch „QR-Code am Kiosk, den ich scanne und der mich weiterführt“):
# „📱 Aufs Handy“ am Wandbildschirm – QR-Code mit der Adresse der gerade gezeigten Seite (Woche → Handy-Ansicht).
# ---------------------------------------------------------------------------
@A.app.route("/aufs-handy.json")
def neu_aufs_handy():
    import re
    import segno
    from flask import jsonify
    if not ist_kiosk():
        abort(403)
    pfad = request.args.get("pfad", "/woche")
    if not re.fullmatch(r"/[A-Za-z0-9/_.-]{0,100}", pfad) or pfad.startswith("//"):
        pfad = "/woche"
    ziel = "/handy" if pfad in ("/", "/woche", "/login") else pfad
    url = f"{_qr_basis()}{ziel}"
    svg = segno.make(url, error="m").svg_inline(scale=8, border=2, dark="#111", light="#fff")
    return jsonify({"ok": True, "url": url, "svg": svg})


def woche_fest():
    """24.11.2026: feste Kopf- und Fußzeile in der Wochenansicht – nur am Wandbildschirm.
    25.11.2026 (Papa: „super“): Standard AN; ausschalten bleibt möglich (alte, berechnete Aufteilung)."""
    try:
        return ist_kiosk() and (A._einst_wert("woche_fest") or "1") == "1"
    except Exception:
        return False


@A.app.route("/wandbildschirm/woche-fest", methods=["POST"])
@login_required
def neu_woche_fest_schalten():
    _nur_eltern()
    con = db.verbindung()
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('woche_fest', ?)", ("1" if request.form.get("an") else "0",))
    con.commit()
    con.close()
    _flash("Gespeichert.")
    return _redirect("/wandbildschirm")


A.app.jinja_env.globals.update(woche_fest=woche_fest)


# ----------------------------------------------------------------------------------------------------------------------
# 25.11.2026 (Wunsch „Bildschirm nach einer festzulegenden Zeit im Bildschirmschoner ausschalten – Strom sparen, gerne
# 20 Min., animiert wie früher beim Röhrenfernseher“): Minuten, nach denen der Schoner den Monitor ausschaltet (0 = nie).
# Die Wochenansicht spielt dann den Röhren-Effekt und ruft /monitor/aus; ein Fingertipp weckt ihn (/monitor-wach).
# ----------------------------------------------------------------------------------------------------------------------
SCHONER_MONITOR_WERTE = (0, 5, 10, 15, 20, 30, 45, 60)


def schoner_monitor_aus():
    try:
        m = int(A._einst_wert("schoner_monitor_aus") or 20)
    except ValueError:
        m = 20
    return m if m in SCHONER_MONITOR_WERTE else 20


@A.app.route("/wandbildschirm/schoner-monitor", methods=["POST"])
@login_required
def neu_schoner_monitor_schalten():
    _nur_eltern()
    try:
        m = int(request.form.get("minuten", "20"))
    except ValueError:
        m = 20
    m = m if m in SCHONER_MONITOR_WERTE else 20
    con = db.verbindung()
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('schoner_monitor_aus', ?)", (str(m),))
    con.commit()
    con.close()
    _flash("Gespeichert." + ("" if m else " Der Monitor bleibt im Schoner an."))
    return _redirect("/wandbildschirm")


A.app.jinja_env.globals.update(schoner_monitor_aus=schoner_monitor_aus, SCHONER_MONITOR_WERTE=SCHONER_MONITOR_WERTE)


# ----------------------------------------------------------------------------------------------------------------------
# 25.11.2026 (Wunsch „Der Erste, der morgens den Moni anmacht, soll toll begrüßt werden – mit was Lustigem,
# Individuellem, mit einem Capybara, das lustig tanzt und Guten Morgen sagt“): einmal pro Tag (5–11 Uhr) beim ersten
# Tipp am Wandbildschirm. Der Wandbildschirm fragt /morgengruss; hier wird „heute schon begrüßt“ gemerkt.
# Jeden Tag ein anderer Spruch (fest je Datum, damit er bei einem Neuladen gleich bleibt).
# ----------------------------------------------------------------------------------------------------------------------
MORGEN_SPRUECHE = [
    "Ich hab schon Frühsport gemacht: einmal umgedreht.",
    "Heute wird ein Capy-tal guter Tag!",
    "Kaffee? Ich nehm lieber ein Bad im warmen Wasser.",
    "Die Orange auf meinem Kopf ist mein Frühstück für später.",
    "Ich bin ruhig, ich bin entspannt – und du schaffst das heute auch!",
    "Wer zuerst kommt, wird zuerst angetanzt!",
    "Mein Plan für heute: chillen. Deiner hoffentlich auch ein bisschen.",
    "Aufstehen ist wie Baden – erst kalt, dann schön.",
    "Ich hab für dich die Sonne bestellt. Lieferung läuft.",
    "Guten Morgen, du Frühaufsteher-Held!",
    "Heute ist ein perfekter Tag für einen kleinen Tanz.",
    "Fun-Fact: Capybaras sind die größten Nagetiere der Welt. Und die nettesten.",
    "Lächeln! Das ist wie Zähneputzen fürs Gesicht.",
    "Erst mal strecken … und hoch die Pfoten!",
    "Ich bin nicht faul, ich spare Energie für später.",
    "Zusammen ist alles leichter – sogar der Montag.",
    "Wer tanzt, kann nicht schlecht gelaunt sein. Probier’s!",
    "Ein Capybara sagt: Heute wird’s gemütlich-großartig.",
    "Brotdose dabei? Hausaufgaben im Ranzen? Dann los!",
    "Die Vögel singen, ich tanze – was machst du?",
    "Ich wünsche dir einen Tag so weich wie mein Fell.",
    "Heute schon gelacht? Jetzt aber!",
    "Kleine Schritte sind auch Schritte. Tanzschritte zählen doppelt.",
    "Atme ein, atme aus – und dann ab in den Tag!",
    "Wenn heute etwas schiefgeht: einfach weiter tanzen.",
    "Du bist heute die Nummer 1 – zumindest an diesem Bildschirm!",
    "Ich hab mich extra schick gemacht. Mit Orange!",
    "Gute Laune ist ansteckend. Hiermit angesteckt!",
    "Morgens Capybara, mittags Capybara, abends … auch Capybara.",
    "Heute ist dein Tag. Und ein bisschen auch meiner.",
    "Ab auf die Socken – aber bitte die passenden!",
]
WOCHENTAGE = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]


def _naechster():
    try:
        return A.naechster_termin()
    except Exception:
        return None


@A.app.route("/morgengruss", methods=["POST"])
def neu_morgengruss():
    from flask import jsonify
    vorschau = request.args.get("vorschau") == "1" and current_user.is_authenticated and current_user.ist_eltern
    if not (ist_kiosk() or vorschau):
        return jsonify({"zeigen": False}), 403
    jetzt = _datetime.now()
    heute = jetzt.date().isoformat()
    if vorschau:   # 25.11.2026: Knopf „Morgengruß ansehen“ – sofort zeigen, Tag nicht merken
        return jsonify({"zeigen": True, "spruch": MORGEN_SPRUECHE[jetzt.date().toordinal() % len(MORGEN_SPRUECHE)],
                        "termin": _naechster(), "tag": f"{WOCHENTAGE[jetzt.weekday()]}, {jetzt.strftime('%d.%m.%Y')}"})
    if not (5 <= jetzt.hour < 11) or (A._einst_wert("morgengruss_tag") or "") == heute:
        return jsonify({"zeigen": False})
    con = db.verbindung()
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('morgengruss_tag', ?)", (heute,))
    con.commit()
    con.close()
    spruch = MORGEN_SPRUECHE[jetzt.date().toordinal() % len(MORGEN_SPRUECHE)]
    return jsonify({"zeigen": True, "spruch": spruch, "termin": _naechster(),
                    "tag": f"{WOCHENTAGE[jetzt.weekday()]}, {jetzt.strftime('%d.%m.%Y')}"})

SCHONER_QUELLEN = [("eigene", "📷 Eigene Fotos"), ("bdt", "🌍 Bild des Tages (Wikipedia)"),
                   ("hg", "🎨 Animierte Hintergründe")] + \
    [(k, v[0]) for k, v in SQ.QUELLEN.items()]


def schoner_quellen():
    """Gewählte Quellen; ohne eigene Wahl aus der bisherigen Einstellung „Bild des Tages“ abgeleitet."""
    w = A._einst_wert("schoner_quellen")
    if w:
        l = [q for q in w.split(",") if q in dict(SCHONER_QUELLEN)]
        if l:
            return l
    # test003 (Wunsch 15.11.: „das Bild ist nicht von mir – bitte weg damit“): ohne ausdrückliche Wahl nur eigene Fotos
    if A._einst_wert("schoner_bild_des_tages") is None:
        return ["eigene"]
    return {"aus": ["eigene"], "nur": ["bdt"]}.get(A.schoner_bdt(), ["eigene", "bdt"])


A.app.jinja_env.globals.update(schoner_quellen=schoner_quellen, schoner_quellen_alle=SCHONER_QUELLEN)


@A.app.route("/schoner/quellen.json")
def neu_schoner_quellen():
    """Für den Schoner (ohne Anmeldung (die Familienfotos selbst seit 30.11.2026 nur Wand/angemeldet)): eigene Fotos ja/nein und alle freien Bilder mit Namensnennung."""
    from flask import jsonify
    q = schoner_quellen()
    bilder = []
    if "bdt" in q:
        try:
            from familyos import bild_des_tages as BDT
            con = db.verbindung()
            BDT.sicherstellen(con)
            con.close()
            bilder += [dict(b, quelle="🌍 Bild des Tages") for b in BDT.liste()[:7]]
        except Exception:
            pass
    SQ.sicherstellen(q)
    bilder += SQ.liste(q)
    # G1c (29.11.2026): Modul „Bewegte Szenen im Schoner“ aus → keine Szenen, auch wenn „🎨 Hintergründe“ gewählt ist
    # (die Wahl bleibt gespeichert). Die Wochenansicht zeigt dann die eigenen Fotos bzw. nur die Uhr auf Schwarz.
    from neu_funktionen import bereich_an
    szenen = "hg" in q and bereich_an("schoner_szenen")
    return jsonify({"eigene": "eigene" in q, "bilder": bilder, "quellen": q, "hg": szenen,
                    "hg_paket": (A._einst_wert("schoner_hg_paket") or "") if szenen else "",
                    "szenen_aus": not bereich_an("schoner_szenen")})


@A.app.route("/schoner/frei/<quelle>/<name>.jpg")
def neu_schoner_bild(quelle, name):
    import re
    from flask import send_file
    if quelle not in SQ.QUELLEN or not re.fullmatch(r"\d{4}-\d{2}-\d{2}_\d{1,2}", name):
        abort(404)
    pfad = SQ.ordner(quelle) / (name + ".jpg")
    if not pfad.is_file():
        abort(404)
    return send_file(pfad, mimetype="image/jpeg", max_age=86400 * 7)



# ---------------------------------------------------------------------------
# 25. Bildschirmschoner: wer hat noch offene Aufgaben? (Wunsch: „seitlich dezent: Ey Lena, es warten noch x Aufgaben“)
# ---------------------------------------------------------------------------

@A.app.route("/schoner/aufgaben.json")
def neu_schoner_aufgaben():
    """Ohne Anmeldung (wie die Schoner-Bilder; die Schildchen stehen ohnehin im Kalender): je Person die Zahl der
    Aufgaben, die heute oder früher fällig und nicht erledigt sind. Geschlummerte und freie Aufgaben zählen nicht."""
    from datetime import date, datetime
    from flask import jsonify
    con = db.verbindung()
    zeilen = con.execute(
        "SELECT p.id, p.name, p.emoji, p.farbe, p.bild, count(*) AS anzahl, group_concat(a.titel, char(31)) AS titel "
        "FROM aufgaben a JOIN personen p ON p.id = a.person_id "
        "WHERE a.erledigt = 0 AND a.faellig <= ? AND coalesce(p.archiviert, 0) = 0 "
        "AND (a.schlummer_bis IS NULL OR a.schlummer_bis <= ?) GROUP BY p.id ORDER BY p.rolle, p.name",
        (date.today().isoformat(), datetime.now().isoformat(timespec="seconds"))).fetchall()
    con.close()
    foto = schoner_band_bild() == "foto"
    return jsonify([{"name": z["name"], "emoji": z["emoji"], "farbe": z["farbe"], "anzahl": z["anzahl"],
                     "foto": f"/bild/{z['id']}?v={z['bild']}" if foto and z["bild"] else None,
                     "aufgaben": (z["titel"] or "").split(chr(31))[:8],
                     # 19.11.2026: dieselbe Darstellung wie im Kalender (z. B. Bild der gelben Tonne statt 🗑️)
                     "aufgaben_html": [str(muell_titel(t)) for t in (z["titel"] or "").split(chr(31))[:8]]} for z in zeilen])


def schoner_band_bild():
    """Laufband im Schoner: „foto“ (Standard seit 19.11.2026: Profilfoto, ohne Foto das Emoji) oder „emoji“."""
    return "emoji" if A._einst_wert("schoner_band_bild") == "emoji" else "foto"


A.app.jinja_env.globals.update(schoner_band_bild=schoner_band_bild)


SCHONER_BEWEGUNG = {"aus": "🚫 aus", "leicht": "🌊 leicht", "deutlich": "🎬 deutlich"}


def schoner_bewegung():
    """Bewegung der Fotos im Bildschirmschoner (für die ganze Familie). Standard seit 03.12.2026: aus
    (Papa: „Bildschirmschoner Fotos Bewegung ausschaltbar machen und auf aus stellen“)."""
    w = A._einst_wert("schoner_bewegung")
    return w if w in SCHONER_BEWEGUNG else "aus"


A.app.jinja_env.globals.update(schoner_bewegung=schoner_bewegung, schoner_bewegung_wahl=SCHONER_BEWEGUNG)


# ----------------------------------------------------------------------------------------------------------------------
# 21.11.2026 (Wunsch): Kreise am Kiosk neben der Tastatur → eingeblendete Seiten zum Bedienen; nach einstellbarer Zeit
# kommt der Kalender wieder (oder per Zurück-Knopf an derselben Stelle).
#   🏠 Home Assistant (Standard „Mein Zuhause“): HA verbietet Einbetten (X-Frame-Options) → läuft über den HA-Umweg
#      werkzeuge/ha_umweg.py auf localhost:8124 (nur am NUC erreichbar). Der Umweg blendet in diesem Rahmen Seitenleiste
#      und Kopfzeile aus und lässt nur Seiten unter dem erlaubten Pfad zu (Rahmen-Name „kalender:<Pfad>“).
#   🧩 Eigene Web-App: eine zweite Anwendung auf demselben Rechner (Beispiel Port 8001), die das Einbetten erlaubt → direkt.
# Aus dem eingetragenen Link wird nur der Teil hinter der Adresse genommen (Link einfach kopieren).
# Einstellungen (nur Eltern): <art>_kiosk_link (leer = Kreis aus), <art>_kiosk_minuten (1–120, Standard 5).
# ----------------------------------------------------------------------------------------------------------------------
KIOSK_KREISE = {   # art: (Symbol, Titel, Adresse am NUC, Standard-Pfad)
    "ha": ("🏠", "Home Assistant", "http://localhost:8124", "/familie-dashboard"),
    "stb": ("🧩", "Eigene Web-App", "http://localhost:8001", "/"),
}
HA_KIOSK_UMWEG = KIOSK_KREISE["ha"][2]


def _kreis_werte(art):
    link = A._einst_wert(f"{art}_kiosk_link")
    link = KIOSK_KREISE[art][3] if link is None else link
    try:
        minuten = max(1, min(120, int(A._einst_wert(f"{art}_kiosk_minuten") or 5)))
    except (TypeError, ValueError):
        minuten = 5
    return link, minuten


def _ha_kiosk_werte():
    return _kreis_werte("ha")


def _ha_pfad(link):
    """Nur Pfad + Abfrage aus einem (kopierten) Link, z. B. http://homeassistant.local:8123/familie-dashboard/0 → /familie-dashboard/0."""
    from urllib.parse import urlsplit
    t = urlsplit((link or "").strip())
    pfad = t.path or "/"
    if not pfad.startswith("/"):
        pfad = "/" + pfad
    return pfad + (("?" + t.query) if t.query else "")


def kiosk_kreise():
    """Für basis.html: Liste der eingeschalteten Kreise (nur am Kiosk), rechts beginnend neben der Tastatur."""
    raus = []
    try:
        if not ist_kiosk():
            return raus
        for art, (symbol, titel, adresse, _std) in KIOSK_KREISE.items():
            link, minuten = _kreis_werte(art)
            if not (link or "").strip():
                continue
            pfad = _ha_pfad(link)
            erlaubt = "/" + pfad.split("?")[0].strip("/").split("/")[0] if pfad.strip("/") else "/"
            raus.append({"art": art, "symbol": symbol, "titel": titel, "url": adresse + pfad, "sek": minuten * 60,
                         "name": f"kalender:{erlaubt}"})
    except Exception:
        pass
    return raus


def ha_kiosk():
    """Nur noch für ältere Aufrufer/Tests: der HA-Kreis oder None."""
    return next((k for k in kiosk_kreise() if k["art"] == "ha"), None)


A.app.jinja_env.globals.update(ha_kiosk=ha_kiosk, ha_kiosk_werte=_ha_kiosk_werte, kiosk_kreise=kiosk_kreise,
                               kreis_werte=_kreis_werte)


@A.app.route("/einstellungen/<art>-kiosk", methods=["POST"])
@login_required
def kiosk_kreis_setzen(art):
    from flask import abort, redirect
    _nur_eltern()
    if art not in KIOSK_KREISE:
        abort(404)
    link = (request.form.get("link") or "").strip()[:300]
    try:
        minuten = max(1, min(120, int(request.form.get("minuten") or 5)))
    except ValueError:
        minuten = 5
    con = db.verbindung()
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", (f"{art}_kiosk_link", link))
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", (f"{art}_kiosk_minuten", str(minuten)))
    try:
        con.execute("UPDATE test003_live SET zaehler = zaehler + 1 WHERE id = 1")   # Kiosk gleich auffrischen
    except Exception:
        pass
    con.commit()
    con.close()
    return redirect(f"/einstellungen/woche#{art}Kiosk")


# ----------------------------------------------------------------------------------------------------------------------
# 29.11.2026 (Wunsch Papa: „als Option mit einbauen“): 👀 Bewegungsmelder aus Home Assistant (z. B. IKEA MYGGSPRAY über
# DIRIGERA/Thread) weckt den Wandbildschirm und schaltet ihn aus, wenn eine Weile niemand da ist und keiner tippt.
# Einstellungen: bewegung_an ("1"), bewegung_sensor (binary_sensor.…), bewegung_minuten. Der Kiosk (basis.html) fragt alle
# 4 s /wandbildschirm/bewegung.json; Bewegung → /monitor-wach, Ruhe ≥ Minuten (auch kein Tippen) → /monitor/aus.
# Zugang zu Home Assistant wie bei der PV-Kachel (bereich_energie._pv_zugang, Schlüssel nur in ~/familie/daten/home_assistant.env).
# ----------------------------------------------------------------------------------------------------------------------
BEWEGUNG_MINUTEN = (2, 3, 5, 10, 15, 20, 30)
_BEWEGUNG_KLASSEN = ("motion", "occupancy", "presence", "moving")
_BEWEGUNG_PUFFER = {"zeit": 0.0, "daten": None}


def bewegung_einst():
    try:
        m = int(A._einst_wert("bewegung_minuten") or 5)
    except ValueError:
        m = 5
    try:
        cm = int(A._einst_wert("radar_bis_cm") or RADAR_STANDARD_CM)
    except ValueError:
        cm = RADAR_STANDARD_CM
    return {"an": A._einst_wert("bewegung_an") == "1", "sensor": A._einst_wert("bewegung_sensor") or "",
            "minuten": m if m in BEWEGUNG_MINUTEN else 5, "radar_cm": cm if cm in RADAR_ABSTAENDE else RADAR_STANDARD_CM}


# 30.11.2026 (Papa „j“): 📡 Radar LD2410C direkt am Wandbildschirm (radar_dienst.py schreibt den Stand in den Arbeitsspeicher).
# Als Melder wählbar („radar“), reagiert nur bis zur eingestellten Entfernung; Live-Bild zum Ausrichten in der Karte.
import radar_dienst as _radar  # noqa: E402

RADAR_ABSTAENDE = _radar.ABSTAENDE_CM
RADAR_STANDARD_CM = 300
RADAR_VERALTET_S = 5


def radar_stand():
    """Letzter Stand des Radar-Dienstes – None, wenn es keinen gibt (kein Radar/Dienst); {"fehler": …}, wenn er veraltet ist."""
    import json as _json
    try:
        with open(_radar.stand_pfad(), encoding="utf-8") as f:
            d = _json.load(f)
    except (OSError, ValueError):
        return None
    try:   # Gate 2 (F2): unerwarteter Inhalt darf die Seite nie abstürzen lassen
        if not isinstance(d, dict):
            return {"fehler": "Radar-Stand unlesbar."}
        if d.get("aus") and _time.time() - float(d.get("zeit") or 0) <= 3 * _radar.PRUEF_S:
            return {"aus": True}   # 30.11.2026: Schalter „📡 Radar“ steht auf aus – der Dienst misst nicht
        if _time.time() - float(d.get("zeit") or 0) > RADAR_VERALTET_S:
            return {"fehler": "Der Radar-Dienst meldet sich nicht mehr."}
    except (TypeError, ValueError):
        return {"fehler": "Radar-Stand unlesbar."}
    return d


def radar_einst():
    """Schalter „📡 Radar an/aus“ (Standard aus) – und ob das Radar trotzdem läuft, weil der Bewegungsmelder es braucht."""
    werte = {k: A._einst_wert(k) or "" for k in ("radar_an", "bewegung_an", "bewegung_sensor")}
    als_melder = werte["bewegung_an"] == "1" and werte["bewegung_sensor"] == "radar"
    return {"an": werte["radar_an"] == "1", "als_melder": als_melder, "laeuft": _radar.gebraucht_aus(werte)}


def radar_anwesend(stand, bis_cm):
    """(bewegung, seit) für den Kiosk: jemand näher als bis_cm? seit = Sekunden seit dem letzten Mal."""
    try:
        t = (stand.get("zuletzt") or {}).get(str(bis_cm))
        if t is None:
            return False, 86400
        seit = max(0, int(_time.time() - float(t)))
    except (AttributeError, TypeError, ValueError):
        return False, 86400
    return seit < 5, seit   # Gate 2 (F3): Kiosk fragt alle 4 s – kurzes Vorbeigehen soll trotzdem wecken


def _ha_lesen(pfad):
    from bereich_energie import _pv_get, _pv_zugang
    z = _pv_zugang()
    if not z:
        return None
    return _pv_get(z, pfad)


# 29.11.2026: IKEA-Melder (MYGGSPRAY/VALLHORN über DIRIGERA) kommen in HA oft OHNE device_class an,
# z. B. als „Lichtsensor“ – darum zusätzlich nach typischen Namen suchen.
_BEWEGUNG_NAMEN = _re.compile(r"bewegung|motion|pr(ae|ä)senz|presence|anwesen|occupancy|myggspray|vallhorn|lichtsensor", _re.I)


def bewegung_sensoren():
    """Alle Bewegungs-/Anwesenheitsmelder aus Home Assistant: [(entity_id, Name, Zustand, ist_kamera)] – leer, wenn HA nicht
    erreichbar. 28.11.2026: Kamera-Erkennungen (Einfahrt, Garten … – gleicher Anfang wie eine camera.*-Entität) kommen nach
    hinten und werden in der Auswahl als „📷 Kameras“ abgesetzt; echte Raum-Melder (z. B. MYGGSPRAY) stehen oben."""
    try:
        alle = _ha_lesen("/api/states") or []
    except Exception:
        return []
    kameras = {x["entity_id"].split(".", 1)[1].split("_")[0] for x in alle if x.get("entity_id", "").startswith("camera.")}
    raus = [(x["entity_id"], x.get("attributes", {}).get("friendly_name") or x["entity_id"], x.get("state"),
             x["entity_id"].split(".", 1)[1].split("_")[0] in kameras)
            for x in alle if x.get("entity_id", "").startswith("binary_sensor.")
            and (x.get("attributes", {}).get("device_class") in _BEWEGUNG_KLASSEN
                 or (not x.get("attributes", {}).get("device_class")
                     and _BEWEGUNG_NAMEN.search(x["entity_id"] + " " + (x.get("attributes", {}).get("friendly_name") or ""))))]
    return sorted(raus, key=lambda t: (t[3], t[1].lower()))


@A.app.route("/wandbildschirm/bewegung.json")
def neu_bewegung_stand():
    """Nur für den Wandbildschirm selbst: {bewegung, seit (Sekunden seit der letzten Änderung)}."""
    from flask import jsonify
    if request.remote_addr not in ("127.0.0.1", "::1"):
        return jsonify({"fehler": "nur Wandbildschirm"}), 403
    e = bewegung_einst()
    if e["an"] and e["sensor"] == "radar":
        st = radar_stand()
        if not st or st.get("fehler") or st.get("aus"):   # Gate 1 (B3): bei Ausfall NIE „keine Bewegung“ melden
            return jsonify({"fehler": (st or {}).get("fehler") or ("Radar startet gerade." if (st or {}).get("aus") else "Kein Radar gefunden.")})
        bewegung, seit = radar_anwesend(st, e["radar_cm"])
        return jsonify({"bewegung": bewegung, "seit": seit, "minuten": e["minuten"]})
    if not e["an"] or not _re.fullmatch(r"binary_sensor\.[a-z0-9_]+", e["sensor"]):
        return jsonify({"aus": True})
    if _time.time() - _BEWEGUNG_PUFFER["zeit"] < 2 and _BEWEGUNG_PUFFER["daten"]:
        return jsonify(_BEWEGUNG_PUFFER["daten"])
    try:
        z = _ha_lesen("/api/states/" + e["sensor"])
        # 03.12.2026 (Papa „j“): Melder nicht angeschlossen/Batterie leer → HA meldet „unavailable“. Das ist „weiß nicht“,
        # NICHT „niemand da“ – sonst geht der Bildschirm nach ein paar Minuten aus und nie mehr von selbst an (wie beim Radar).
        if (z or {}).get("state") in ("unavailable", "unknown", None):
            return jsonify({"fehler": "Bewegungsmelder nicht erreichbar"})
        seit = (_datetime.now().astimezone() - _datetime.fromisoformat(z["last_changed"])).total_seconds()
        daten = {"bewegung": z.get("state") == "on", "seit": max(0, int(seit)), "minuten": e["minuten"]}
    except Exception:
        return jsonify({"fehler": "Home Assistant nicht erreichbar"})
    _BEWEGUNG_PUFFER.update(zeit=_time.time(), daten=daten)
    return jsonify(daten)


@A.app.route("/wandbildschirm/bewegungsmelder", methods=["POST"])
@login_required
def neu_bewegungsmelder_speichern():
    _nur_eltern()
    sensor = request.form.get("sensor", "")
    try:
        m = int(request.form.get("minuten", "5"))
    except ValueError:
        m = 5
    try:
        cm = int(request.form.get("radar_cm", RADAR_STANDARD_CM))
    except ValueError:
        cm = RADAR_STANDARD_CM
    werte = {"bewegung_an": "1" if request.form.get("an") else "0",
             "bewegung_sensor": sensor if sensor == "radar" or _re.fullmatch(r"binary_sensor\.[a-z0-9_]+", sensor) else "",
             "bewegung_minuten": str(m if m in BEWEGUNG_MINUTEN else 5)}
    if "radar_cm" in request.form:   # Gate 1 (30.11.): Reichweite wird auf /system/radar eingestellt – hier nie zurücksetzen
        werte["radar_bis_cm"] = str(cm if cm in RADAR_ABSTAENDE else RADAR_STANDARD_CM)
    con = db.verbindung()
    for k, v in werte.items():
        con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", (k, v))
    con.commit()
    con.close()
    _flash("👀 Gespeichert." + (" Der Bewegungsmelder steuert jetzt den Wandbildschirm."
                                if werte["bewegung_an"] == "1" and werte["bewegung_sensor"] else ""))
    if request.form.get("zurueck") == "/system/bewegungsmelder":
        return _redirect("/system/bewegungsmelder")
    return _redirect("/wandbildschirm#bewegungKarte")


@A.app.route("/system/bewegungsmelder")
@login_required
def neu_bewegungsmelder_seite():
    """28.11.2026 (Papa): Bewegungsmelder auch unter System & Wartung – dieselbe Karte wie beim Wandbildschirm."""
    from flask import render_template
    _nur_eltern()
    return render_template("neu_bewegungsmelder.html")


A.EINST_TEXTE["/system/bewegungsmelder"] = "Bewegungsmelder aus Home Assistant (z. B. IKEA MYGGSPRAY) oder das 📡 Radar am Wandbildschirm weckt ihn und schaltet ihn aus, wenn niemand da ist. Radar ausrichten: System & Wartung → Radar."
STICHWORTE["/system/bewegungsmelder"] = "bewegungsmelder bewegung präsenz praesenz sensor myggspray anwesenheit radar wach aus monitor"


@A.app.route("/wandbildschirm/radar.json")
@login_required
def neu_radar_live():
    """Live-Daten fürs Ausrichten (nur Eltern): der Radar-Stand plus die eingestellte Reichweite."""
    from flask import jsonify
    _nur_eltern()
    st = radar_stand()
    return jsonify({"stand": st, "bis_cm": bewegung_einst()["radar_cm"]})


@A.app.route("/system/radar", methods=["GET", "POST"])
@login_required
def neu_radar_seite():
    """30.11.2026 (Papa: „das gehört für mich in System & Wartung“): Radar-Anleitung, Reichweite und Live-Bild."""
    from flask import render_template
    _nur_eltern()
    if request.method == "POST" and request.form.get("schalter") in ("an", "aus"):
        an = request.form["schalter"] == "an"
        con = db.verbindung()
        con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('radar_an', ?)", ("1" if an else "0",))
        con.commit()
        con.close()
        _flash("📡 Radar eingeschaltet – die Messung startet in wenigen Sekunden." if an else
               "📡 Radar ausgeschaltet – es rechnet jetzt nicht mehr." + (" (Läuft weiter, weil es als Bewegungsmelder gewählt ist.)"
                                                                          if radar_einst()["als_melder"] else ""))
        return _redirect("/system/radar")
    if request.method == "POST":
        try:
            cm = int(request.form.get("radar_cm", RADAR_STANDARD_CM))
        except ValueError:
            cm = RADAR_STANDARD_CM
        con = db.verbindung()
        con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('radar_bis_cm', ?)",
                    (str(cm if cm in RADAR_ABSTAENDE else RADAR_STANDARD_CM),))
        con.commit()
        con.close()
        _flash("📡 Reichweite gespeichert.")
        return _redirect("/system/radar")
    return render_template("neu_radar.html")


A.EINST_TEXTE["/system/radar"] = "📡 Radar am Wandbildschirm: Anleitung, Reichweite und Live-Bild zum Ausrichten."
STICHWORTE["/system/radar"] = "radar ld2410 ld2410c ausrichten live entfernung reichweite präsenz praesenz anwesenheit sensor bewegung"


A.app.jinja_env.globals.update(bewegung_einst=bewegung_einst, bewegung_sensoren=bewegung_sensoren, BEWEGUNG_MINUTEN=BEWEGUNG_MINUTEN,
                               radar_stand=radar_stand, radar_einst=radar_einst, RADAR_ABSTAENDE=RADAR_ABSTAENDE)

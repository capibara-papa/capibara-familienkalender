"""🎮 Controller (30.11.2026, Papa: „PS4 Controller als Option ein/aus (Standard aus) und Howto dazu“).

Schalter controller_an (Tabelle einstellungen, Standard aus) + Seite System & Wartung → 🎮 Controller mit Anleitung und
Tastentest. Ist der Schalter an, bindet woche.html static/controller.js ein: es liest den Controller NUR, solange im
Bildschirmschoner ein Spiel läuft (window.PAD.start/stopp), und drückt die Spiel-Tasten über HG.taste/HG.antippen/HG.zeiger
(Schnittstelle von static/hintergrund.js). Kabel geht sofort (Wand-Benutzer ist in der Gruppe „input“); Bluetooth = Schritt B.
Wird am Ende von neu_funktionen.py geladen.
"""
from flask import flash as _flash, redirect as _redirect, render_template, request
from flask_login import login_required

import app as A
import db
from neu_funktionen import (STICHWORTE, _nur_eltern)  # noqa: E501


CONTROLLER_AUS_WAHL = (0, 5, 10, 15)   # muss zu controller_schlaf.WAHL_MIN passen


def controller_aus_min():
    try:
        w = int(A._einst_wert("controller_aus_min") or 5)
    except (TypeError, ValueError):
        w = 5
    return w if w in CONTROLLER_AUS_WAHL else 5


def controller_an():
    """Standard AUS – nur wenn Papa den Schalter umlegt, kommt controller.js auf die Wand."""
    try:
        return (A._einst_wert("controller_an") or "") == "1"
    except Exception:
        return False


@A.app.route("/system/controller", methods=["GET", "POST"])
@login_required
def neu_controller_seite():
    _nur_eltern()
    if request.method == "POST":
        if request.form.get("aus_min") is not None:   # 02.12.2026: Ausschalten nach N Minuten ohne Benutzung
            try:
                m = int(request.form.get("aus_min"))
            except ValueError:
                m = -1
            if m in CONTROLLER_AUS_WAHL:
                con = db.verbindung()
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('controller_aus_min', ?)", (str(m),))
                con.commit()
                con.close()
                _flash("💤 Gespeichert: " + ("der Controller bleibt an." if m == 0 else f"der Controller geht nach {m} Minuten ohne Benutzung aus."))
            return _redirect("/system/controller")
        if request.form.get("schalter") in ("an", "aus"):
            an = request.form["schalter"] == "an"
            con = db.verbindung()
            con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('controller_an', ?)", ("1" if an else "0",))
            con.commit()
            con.close()
            _flash("🎮 Controller eingeschaltet – gilt ab dem nächsten Spiel an der Wand (nach dem nächsten Neuladen)." if an else
                   "🎮 Controller ausgeschaltet.")
        return _redirect("/system/controller")
    return render_template("neu_controller.html")


@A.app.route("/system/controller/koppeln", methods=["POST"])
@login_required
def neu_controller_koppeln():
    """🔗 Bluetooth (30.11.2026, Papa „j“): wartet bis zum Ende (meist ~20 s, schlimmstenfalls ~110 s < gunicorn-Zeitlimit 120 s) – Formular, kein Seitenwechsel-Abruf."""
    import bluetooth_koppeln as BT
    _nur_eltern()
    ok, text = BT.koppeln()
    if ok and not controller_an():   # 01.12.2026: gekoppelt, aber Schalter aus → Spiele reagierten nicht. Jetzt automatisch an.
        con = db.verbindung()
        con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('controller_an', '1')")
        con.commit()
        con.close()
        text += " Der Schalter „🎮 Controller“ ist jetzt auch an."
    _flash(text)
    return _redirect("/system/controller")


@A.app.route("/system/controller/entfernen", methods=["POST"])
@login_required
def neu_controller_entfernen():
    import bluetooth_koppeln as BT
    _nur_eltern()
    _flash("🗑️ Controller entfernt." if BT.entfernen(request.form.get("mac")) else "Controller nicht gefunden.")
    return _redirect("/system/controller")


# 01.12.2026 (Papa: „der Controller geht nach ein, zwei Runden aus – kannst du den Akkustand anzeigen lassen“): der Linux-Treiber
# (hid-playstation / hid-sony) legt für jeden verbundenen PS-Controller /sys/class/power_supply/<…controller…>/ an.
AKKU_ORDNER = "/sys/class/power_supply"


def controller_akku(ordner=None):
    """[{name, prozent, laedt}] aller verbundenen Controller-Akkus – leer, wenn keiner verbunden ist."""
    import os
    basis = ordner or AKKU_ORDNER
    aus = []
    try:
        namen = sorted(os.listdir(basis))
    except OSError:
        return aus
    for n in namen:
        if "controller" not in n.lower():
            continue
        try:
            with open(os.path.join(basis, n, "capacity"), encoding="utf-8") as f:
                prozent = max(0, min(100, int(f.read().strip())))
        except (OSError, ValueError):
            continue
        try:
            with open(os.path.join(basis, n, "status"), encoding="utf-8") as f:
                status = f.read().strip()
        except OSError:
            status = ""
        aus.append({"name": n, "prozent": prozent, "laedt": status in ("Charging", "Full")})
    return aus


@A.app.route("/system/controller/akku.json")
def neu_controller_akku():
    from flask import jsonify
    from flask_login import current_user
    from neu_funktionen import ist_kiosk
    if not (ist_kiosk() or current_user.is_authenticated):
        return jsonify({"ok": False}), 403
    return jsonify({"ok": True, "akkus": controller_akku()})


def controller_gekoppelt():
    import bluetooth_koppeln as BT
    return BT.gekoppelte()


A.EINST_TEXTE["/system/controller"] = "🎮 Spiele-Controller (z. B. PS4) an der Wand: Schalter, Anleitung und Tastentest."
STICHWORTE["/system/controller"] = "controller gamepad ps4 playstation dualshock joystick spiele steuern bluetooth kabel tasten"
A.app.jinja_env.globals.update(controller_an=controller_an, controller_gekoppelt=controller_gekoppelt, controller_akku=controller_akku,
                               controller_aus_min=controller_aus_min, CONTROLLER_AUS_WAHL=CONTROLLER_AUS_WAHL)

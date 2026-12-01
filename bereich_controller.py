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


def controller_gekoppelt():
    import bluetooth_koppeln as BT
    return BT.gekoppelte()


A.EINST_TEXTE["/system/controller"] = "🎮 Spiele-Controller (z. B. PS4) an der Wand: Schalter, Anleitung und Tastentest."
STICHWORTE["/system/controller"] = "controller gamepad ps4 playstation dualshock joystick spiele steuern bluetooth kabel tasten"
A.app.jinja_env.globals.update(controller_an=controller_an, controller_gekoppelt=controller_gekoppelt)

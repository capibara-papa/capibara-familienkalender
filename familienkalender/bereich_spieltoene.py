"""
bereich_spieltoene.py – 🎵 Spiel-Töne (04.12.2026, ausgelagert beim Ausbau der Sprache).

ZWECK:   Die Klänge selbst erzeugt static/spiel_toene.js im Browser (nur beim Selbstspielen im Schoner, 🎮).
         Hier stehen nur die Regeln dafür und die kleine Einstellungsseite /einstellungen/spieltoene (nur Eltern).
VORHER:  Bis 03.12.2026 lag das in bereich_sprache.py und hing am Modul „Stimme“. Papa: „Sprachdienst ganz rausnehmen“ –
         die Sprache ist weg, die Spiel-Töne bleiben mit eigenem Schalter.
EINSTELLUNGEN (Schlüssel absichtlich wie früher, damit Papas Werte bleiben):
         spiel_toene (Standard "1"), sprache_laut (10–100, Standard 85),
         sprache_ruhe_von / sprache_ruhe_bis (Standard 21:00 / 07:00; von > bis = über Mitternacht; gleich = keine Ruhezeit).
SCHNITTSTELLE:
         spiel_ton_daten() → {an, laut, ruhe_von, ruhe_bis, ruhe}   (auch als Jinja-Global, neu_hg_einbinden.html)
         GET  /spieltoene.json            – gleiche Daten; nur Wandbildschirm oder angemeldet
         GET/POST /einstellungen/spieltoene – Schalter, Lautstärke, Ruhezeit (nur Eltern)
"""
import re as _re
from datetime import datetime as _datetime

import app as A
import db
import kern_einstellungen as K  # D1: Einstellungen nur hier lesen
from flask import abort, flash, jsonify, redirect, render_template, request
from flask_login import current_user, login_required

UHRZEIT = _re.compile(r"([01]\d|2[0-3]):[0-5]\d")


def _einst(schl, std=""):
    return K.lesen(schl, std)


def _einst_setzen(werte):
    con = db.verbindung()
    try:
        for k, v in werte.items():
            con.execute("INSERT INTO einstellungen (schluessel, wert) VALUES (?, ?) "
                        "ON CONFLICT(schluessel) DO UPDATE SET wert = excluded.wert", (k, str(v)))
        con.commit()
    finally:
        con.close()


def _laut():
    try:
        return max(10, min(100, int(_einst("sprache_laut", "85") or 85)))
    except (TypeError, ValueError):
        return 85


def ruhezeit(jetzt=None):
    """True in der Ruhezeit. von > bis = über Mitternacht; leer oder gleich = keine Ruhezeit (wie spiel_toene.js)."""
    jetzt = (jetzt or _datetime.now()).strftime("%H:%M")
    von, bis = _einst("sprache_ruhe_von", "21:00"), _einst("sprache_ruhe_bis", "07:00")
    if not von or not bis or von == bis:
        return False
    return (von <= jetzt or jetzt < bis) if von > bis else (von <= jetzt < bis)


def spiel_ton_daten():
    return {"an": _einst("spiel_toene", "1") != "0", "laut": _laut(),
            "ruhe_von": _einst("sprache_ruhe_von", "21:00"), "ruhe_bis": _einst("sprache_ruhe_bis", "07:00"),
            "ruhe": ruhezeit()}


def _ist_wand():
    return request.remote_addr in ("127.0.0.1", "::1")


@A.app.route("/spieltoene.json")
def spieltoene_json():
    """Der Wandbildschirm fragt beim Spielstart: Dürfen Spiel-Töne klingen?"""
    if not (_ist_wand() or current_user.is_authenticated):
        abort(403)
    return jsonify(spiel_ton_daten())


@A.app.route("/einstellungen/spieltoene", methods=["GET", "POST"])
@login_required
def spieltoene_einstellungen():
    if not current_user.ist_eltern:
        abort(403)
    if request.method == "POST":
        f = request.form
        werte = {"spiel_toene": "1" if f.get("spiel_toene") else "0"}
        for k in ("ruhe_von", "ruhe_bis"):
            if UHRZEIT.fullmatch(f.get(k, "")):
                werte["sprache_" + k] = f[k]
        if f.get("laut", "").isdigit():
            werte["sprache_laut"] = str(max(10, min(100, int(f["laut"]))))
        _einst_setzen(werte)
        flash("🎵 Gespeichert.")
        return redirect("/einstellungen/spieltoene")
    return render_template("neu_spieltoene.html", d=spiel_ton_daten())


A.app.jinja_env.globals.update(spiel_ton_daten=spiel_ton_daten)

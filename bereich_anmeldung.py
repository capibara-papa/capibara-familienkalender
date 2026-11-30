"""Bereich anmeldung – aus neu_funktionen.py herausgelöst am 26.11.2026 (Neuordnung).

Wird am Ende von neu_funktionen.py geladen; Importe rechnet werkzeuge/bereich_verschieben.py aus.
"""

# --- Importe aus anderen Teilen (automatisch, werkzeuge/bereich_verschieben.py) ---
import app as A
import db
import hashlib as _hashlib
import re as _re
import secrets as _secrets
import threading as _threading
import time as _time
from datetime import datetime as _datetime
from flask import abort
from flask import flash as _flash
from flask import redirect as _redirect
from flask import render_template
from flask import request
from flask import session
from flask_login import current_user
from flask_login import login_required
from flask_login import user_logged_in as _user_logged_in
from neu_funktionen import (STICHWORTE, _nur_eltern, rechner_adressen)  # noqa: E501
# --- Ende der automatischen Importe ---

# ---------------------------------------------------------------------------
# 6. Gäste-Modus (Oma/Opa/Babysitter ohne Konto), Hinweis-Karten, Nachrichten von Gästen
# ---------------------------------------------------------------------------

def gaeste_da():
    try:
        con = db.verbindung()
        n = con.execute("SELECT count(*) FROM gaeste WHERE aktiv = 1").fetchone()[0]
        con.close()
        return n > 0
    except Exception:
        return False


A.app.jinja_env.globals.update(gaeste_da=gaeste_da)


@A.app.route("/gast")
def neu_gast():
    """Ohne Anmeldung: Gast wählt seine Kachel (ggf. PIN) und sieht nur, was die Eltern freigegeben haben."""
    return render_template("neu_gast.html")


ANMELDE_ANIMATIONEN = {"gleiten": "➡️ Gleiten", "solitaer": "🃏 Solitär (fallen & hüpfen)", "trichter": "🌪 Trichter"}


def anmelde_animation():
    """Wie das Bild beim Anmelden zur Karte fliegt (für die ganze Familie). Standard: gleiten."""
    w = A._einst_wert("anmelde_animation")
    return w if w in ANMELDE_ANIMATIONEN else "gleiten"


A.app.jinja_env.globals.update(anmelde_animation=anmelde_animation, anmelde_animationen=ANMELDE_ANIMATIONEN)



# ---------------------------------------------------------------------------
# 19.11.2026 (Wunsch): Anmelden mit Muster (3 × 3 Punkte, mind. 4) – gespeichert nur verschlüsselt (wie ein Passwort).
# Das Passwort bleibt immer als zweiter Weg erhalten.
# ---------------------------------------------------------------------------
def _muster_spalte():
    try:
        con = db._neue_verbindung()
        if "muster_hash" not in [z[1] for z in con.execute("PRAGMA table_info(personen)")]:
            con.execute("ALTER TABLE personen ADD COLUMN muster_hash TEXT")
            con.commit()
        con.close()
    except Exception as e:
        print("Muster-Spalte:", e)


_muster_spalte()


def _muster_gueltig(m):
    teile = (m or "").split("-")
    return 4 <= len(teile) <= 9 and all(t in "123456789" and len(t) == 1 for t in teile) and len(set(teile)) == len(teile)


def hat_muster(pid):
    try:
        z = db.verbindung().execute("SELECT muster_hash FROM personen WHERE id = ?", (int(pid),)).fetchone()
        return bool(z and z["muster_hash"])
    except Exception:
        return False


A.app.jinja_env.globals.update(hat_muster=hat_muster)

_login_alt = A.app.view_functions["login"]


def login_mit_muster():
    """Wie die normale Anmeldung – zusätzlich: Muster statt Passwort (wenn eins eingerichtet ist)."""
    from flask import redirect, url_for
    from flask_login import login_user
    from werkzeug.security import check_password_hash
    muster = request.form.get("muster", "") if request.method == "POST" else ""
    pid = request.form.get("person_id", "")
    if muster and pid.isdigit():
        zeile = db.verbindung().execute("SELECT * FROM personen WHERE id = ?", (int(pid),)).fetchone()
        if zeile and zeile["muster_hash"] and not A.zu_viele_versuche(zeile["name"]) \
                and check_password_hash(zeile["muster_hash"], muster):
            login_user(A.Person(zeile), remember=True)
            session["rolltor"] = 1
            return redirect(url_for("start"))
        # falsch: wie ein falsches Passwort behandeln (zählt als Fehlversuch, gleiche Sperre)
    return _login_alt()


A.app.view_functions["login"] = login_mit_muster


@A.app.route("/personen/<int:pid>/muster", methods=["POST"])
@login_required
def muster_setzen(pid):
    from flask import jsonify
    from werkzeug.security import generate_password_hash
    if not (current_user.ist_eltern or current_user.id == pid):
        return jsonify({"fehler": "Das dürfen nur Eltern (oder du selbst)."}), 403
    d = request.get_json(silent=True) or {}
    con = db.verbindung()
    if d.get("loeschen"):
        con.execute("UPDATE personen SET muster_hash = NULL WHERE id = ?", (pid,))
        con.commit()
        return jsonify({"ok": True, "text": "Muster gelöscht – Anmeldung wieder mit Passwort."})
    m = d.get("muster", "")
    if not _muster_gueltig(m):
        return jsonify({"fehler": "Bitte mindestens 4 Punkte verbinden."}), 400
    con.execute("UPDATE personen SET muster_hash = ? WHERE id = ?", (generate_password_hash(m), pid))
    con.commit()
    return jsonify({"ok": True, "text": "✅ Muster gespeichert – ab jetzt beim Anmelden einfach ziehen."})


# ---------------------------------------------------------------------------
# 21.11.2026 (Wunsch): Anmeldung NUR mit PIN (4–6 Ziffern) über eine große Zahlentastatur.
#   - Wer eine PIN hat (personen.pin_hash – dieselbe PIN wie früher für den Elternbereich), meldet sich nur noch damit an;
#     Passwort und Muster werden für diese Person nicht mehr angenommen.
#   - Wer noch keine PIN hat, meldet sich EINMAL mit Passwort an und wird sofort zum Festlegen geschickt (/ich/pin).
#   - Falsche PINs zählen wie falsche Passwörter: 5 Fehlversuche in 5 Minuten → höchstens 5 Minuten Sperre, danach
#     wieder volle 5 Versuche (Historie; Regel an EINER Stelle: app.anmelde_stand, seit 29.11.2026).
#   - Weitere PIN-Abfragen gibt es nur noch vor Neustart/Herunterfahren (Seite /system), sonst nirgends.
#   - Eltern können unter Personen die PIN von jedem neu setzen (z. B. vergessen).
# ---------------------------------------------------------------------------
PIN_MIN, PIN_MAX = 4, 6


def hat_pin(pid):
    try:
        z = db.verbindung().execute("SELECT pin_hash FROM personen WHERE id = ?", (int(pid),)).fetchone()
        return bool(z and z["pin_hash"])
    except Exception:
        return False


def pin_gueltig(p):
    return bool(p) and p.isdigit() and PIN_MIN <= len(p) <= PIN_MAX


A.app.jinja_env.globals.update(hat_pin=hat_pin, PIN_MIN=PIN_MIN, PIN_MAX=PIN_MAX)

_login_vor_pin = A.app.view_functions["login"]


def login_mit_pin():
    if request.method == "POST":
        pid = request.form.get("person_id", "")
        con = db.verbindung()
        if pid.isdigit():
            zeile = con.execute("SELECT * FROM personen WHERE id = ?", (int(pid),)).fetchone()
        else:
            zeile = con.execute("SELECT * FROM personen WHERE benutzername = ?",
                                (request.form.get("benutzername", "").strip().lower(),)).fetchone()
        con.close()
        if zeile:
            # S3 (30.11.2026): je Person nur eine Prüfung gleichzeitig (PIN, Muster und Passwort) – sonst umgehen
            # gleichzeitige Anfragen die 5er-Sperre
            with A.anmelde_schloss(zeile["name"]):
                return _login_pin_ablauf(zeile)
    return _login_ohne_pin()


def _login_ohne_pin():
    antwort = _login_vor_pin()
    # einmal mit Passwort (oder Muster) angemeldet, aber noch keine PIN → gleich festlegen
    if request.method == "POST" and current_user.is_authenticated and not hat_pin(current_user.id):
        return _redirect("/ich/pin")
    return antwort


def _login_pin_ablauf(zeile):
    from flask import flash, redirect, render_template, url_for
    from flask_login import login_user
    from werkzeug.security import check_password_hash
    if zeile["pin_hash"]:
        if A.zu_viele_versuche(zeile["name"]):
            flash(A.sperr_text(zeile["name"]))
            return redirect(url_for("login", p=zeile["id"]))
        pin = request.form.get("pin", "")
        if pin.isdigit() and check_password_hash(zeile["pin_hash"], pin):
            pin_laenge_merken(zeile["id"], pin)   # 23.11.2026
            login_user(A.Person(zeile), remember=True)
            session["rolltor"] = 1
            weiter = request.args.get("next", "")
            if _re.fullmatch(r"/login/qr/[A-Za-z0-9_-]{8,40}", weiter):   # 23.11.: QR-Anmeldung am Handy fortsetzen
                return redirect(weiter)
            # 24.11.2026 („Aufs Handy“-Code vom Wandbildschirm): nach dem Anmelden zur gescannten Seite – nur eigene Pfade
            if _re.fullmatch(r"/[A-Za-z0-9_-][A-Za-z0-9/_.-]{0,100}", weiter) and not weiter.startswith(("/login", "/logout")):
                return redirect(weiter)
            return redirect(url_for("start"))
        A.login_fehlgeschlagen(zeile, "")
        # 29.11.2026: „Falsche PIN – noch 4 von 5 Versuchen.“ bzw. nach dem 5. Fehlversuch die Sperr-Meldung
        flash(A.fehl_text(zeile["name"]) if pin else "Bitte mit deiner PIN anmelden.")
        return render_template("login.html", gewaehlt=zeile)
    return _login_ohne_pin()


A.app.view_functions["login"] = login_mit_pin


def _pin_schreiben(pid, pin):
    from werkzeug.security import generate_password_hash
    con = db.verbindung()
    con.execute("UPDATE personen SET pin_hash = ?, pin_fehler = 0, pin_gesperrt_bis = NULL, pin_laenge = ? WHERE id = ?",
                (generate_password_hash(pin), len(str(pin)), int(pid)))
    con.commit()
    con.close()


@A.app.route("/ich/pin", methods=["GET", "POST"])
@login_required
def ich_pin():
    """Eigene PIN festlegen (beim ersten Mal) oder ändern (dann mit der alten PIN)."""
    from flask import flash, redirect, render_template
    from werkzeug.security import check_password_hash
    neu = not hat_pin(current_user.id)
    if request.method == "POST":
        pin, pin2 = request.form.get("pin", ""), request.form.get("pin2", "")
        if not neu:
            z = db.verbindung().execute("SELECT name, pin_hash FROM personen WHERE id = ?", (current_user.id,)).fetchone()
            with A.anmelde_schloss(z["name"]):   # S3 (30.11.2026): Prüfen + Vergleichen + Zählen nacheinander
                if A.zu_viele_versuche(z["name"]):
                    flash(A.sperr_text(z["name"]))
                    return redirect("/ich/pin")
                if not check_password_hash(z["pin_hash"], request.form.get("alt", "") or "-"):
                    A.login_fehlgeschlagen(z, "")
                    flash(A.fehl_text(z["name"], "Die alte PIN stimmt nicht"))
                    return redirect("/ich/pin")
        if not pin_gueltig(pin):
            flash(f"Die PIN muss {PIN_MIN} bis {PIN_MAX} Ziffern haben.")
        elif pin != pin2:
            flash("Die beiden Eingaben waren nicht gleich – bitte noch einmal.")
        else:
            _pin_schreiben(current_user.id, pin)
            A.protokoll("hat seine PIN " + ("festgelegt" if neu else "geändert"), None, current_user.name)
            flash("✅ PIN gespeichert – ab jetzt meldest du dich nur noch mit der PIN an.")
            return redirect("/")
        return redirect("/ich/pin")
    return render_template("ich_pin.html", neu=neu)


@A.app.route("/personen/<int:pid>/pin", methods=["POST"])
@login_required
def person_pin_setzen(pid):
    """Eltern setzen die PIN einer Person neu (z. B. vergessen) – 4–6 Ziffern."""
    from flask import flash, redirect
    _nur_eltern()
    pin = (request.form.get("neue_pin") or "").strip()
    z = db.verbindung().execute("SELECT name FROM personen WHERE id = ?", (pid,)).fetchone()
    if not z:
        abort(404)
    if not pin_gueltig(pin):
        flash(f"Die PIN muss {PIN_MIN} bis {PIN_MAX} Ziffern haben.")
    else:
        _pin_schreiben(pid, pin)
        A.protokoll("hat die PIN neu gesetzt", z["name"], current_user.name)
        flash(f"PIN von {z['name']} wurde neu gesetzt.")
    return redirect("/personen")

ANM_STANDARD = {"anm_karte": "1", "anm_qr": "1", "anm_meldung": "1", "anm_meldung_eltern": "0",
                "anm_pin_mischen": "0"}   # 23.11.2026: Ziffern der PIN-Tastatur jedes Mal an anderer Stelle
QR_GUELTIG = 120


def anm_an(schl):
    v = A._einst_wert(schl)
    return (v if v in ("0", "1") else ANM_STANDARD.get(schl, "0")) == "1"


A.app.jinja_env.globals.update(anm_an=anm_an)


def _anm_tabellen(con):
    con.execute("CREATE TABLE IF NOT EXISTS anmelde_karten (id INTEGER PRIMARY KEY, person_id INTEGER NOT NULL, "
                "uid_hash TEXT UNIQUE NOT NULL, name TEXT, endung TEXT, erstellt TEXT DEFAULT (datetime('now','localtime')), "
                "zuletzt TEXT, gesperrt INTEGER DEFAULT 0)")
    con.execute("CREATE TABLE IF NOT EXISTS anmelde_qr (token TEXT PRIMARY KEY, nonce TEXT, erstellt REAL, person_id INTEGER, "
                "bestaetigt REAL, benutzt INTEGER DEFAULT 0)")


def _uid_sauber(uid):
    uid = _re.sub(r"\s", "", str(uid or "")).upper()
    return uid if _re.fullmatch(r"[0-9A-Z]{4,32}", uid) else None


def _uid_hash(uid):
    return _hashlib.sha256(("familie-karte|" + uid).encode("utf-8")).hexdigest()


def _ist_wandbildschirm():
    return request.remote_addr in ("127.0.0.1", "::1")


def _anmelden_als(pid, art):
    from flask import g
    from flask_login import login_user
    con = db.verbindung()
    z = con.execute("SELECT * FROM personen WHERE id = ? AND coalesce(archiviert, 0) = 0", (pid,)).fetchone()
    con.close()
    if not z:
        return None
    g.anmelde_art = art
    login_user(A.Person(z), remember=True)
    session["rolltor"] = 1
    return z


def _anmelde_meldung(sender, user, **_):
    try:
        from flask import g
        if not anm_an("anm_meldung") or not A.ntfy_einstellungen()["aktiv"]:
            return
        art = getattr(g, "anmelde_art", None) or "PIN"
        ort = "am Wandbildschirm" if _ist_wandbildschirm() else "an einem anderen Gerät"
        uhr = _datetime.now().strftime("%H:%M")
        kanal = {k["id"]: k["kanal"] for k in A.ntfy_kanaele()}
        nachrichten = []
        if user.id in kanal:
            nachrichten.append(("🔓 Du hast dich angemeldet", f"{uhr} Uhr {ort} – per {art}. Warst du das nicht? "
                                "Sag Mama oder Papa Bescheid.", kanal[user.id]))
        if anm_an("anm_meldung_eltern") and not user.ist_eltern:
            con = db.verbindung()
            eltern = [z[0] for z in con.execute("SELECT id FROM personen WHERE rolle = 'eltern' AND coalesce(archiviert, 0) = 0")]
            con.close()
            for e in eltern:
                if e in kanal:
                    nachrichten.append((f"🔓 {user.name} hat sich angemeldet", f"{uhr} Uhr {ort} – per {art}.", kanal[e]))
        senden = A.ntfy_senden
        _threading.Thread(target=lambda: [senden(t, x, False, k) for t, x, k in nachrichten], daemon=True).start()
    except Exception:
        pass


_user_logged_in.connect(_anmelde_meldung, A.app)


# ---------------------------------------------------------------- Karte
# G2b (29.11.2026): Hinweis, wenn die Karte nicht klappt – steht auf der Anmeldeseite über den Gesichtern
KARTE_RUECKFALL = "Karte nicht erkannt – tipp dein Gesicht an 🙂"
A.app.jinja_env.globals.update(KARTE_RUECKFALL=KARTE_RUECKFALL)


@A.app.route("/login/karte", methods=["POST"])
def login_karte():
    from flask import jsonify
    if not _ist_wandbildschirm():
        return jsonify({"ok": False, "fehler": "Mit Karte geht es nur am Wandbildschirm."}), 403
    if not anm_an("anm_karte"):
        return jsonify({"ok": False, "fehler": "Anmelden per Karte ist ausgeschaltet."})
    # G2b (29.11.2026): klappt die Karte nicht, geht es gleich mit Gesicht + PIN weiter („rueckfall“: „pin“)
    def rueckfall(fehler):
        return jsonify({"ok": False, "fehler": fehler, "rueckfall": "pin", "hinweis": KARTE_RUECKFALL})
    uid = _uid_sauber((request.get_json(silent=True) or {}).get("uid") or request.form.get("uid"))
    if not uid:
        return rueckfall("Karte nicht lesbar – bitte noch einmal.")
    con = db.verbindung()
    _anm_tabellen(con)
    k = con.execute("SELECT * FROM anmelde_karten WHERE uid_hash = ?", (_uid_hash(uid),)).fetchone()
    p = con.execute("SELECT name, rolle FROM personen WHERE id = ? AND coalesce(archiviert, 0) = 0",
                    (k["person_id"],)).fetchone() if k else None
    if k and not k["gesperrt"]:
        con.execute("UPDATE anmelde_karten SET zuletzt = datetime('now','localtime') WHERE id = ?", (k["id"],))
        con.commit()
    con.close()
    if not k:
        return rueckfall("Diese Karte kennt der Kalender noch nicht.")
    if k["gesperrt"]:
        return rueckfall("Diese Karte ist gesperrt.")
    if not p:
        return rueckfall("Diese Karte gehört zu niemandem mehr.")
    # Person bekannt, aber gerade gesperrt (zu viele falsche Versuche): Restzeit zeigen, KEIN PIN-Feld
    stand = A.anmelde_stand(p["name"])
    if stand["gesperrt"]:
        return jsonify({"ok": False, "fehler": A.sperr_text(p["name"], p["rolle"]), "gesperrt": True,
                        "rest_minuten": stand["rest_minuten"]})
    z = _anmelden_als(k["person_id"], "Karte")
    if not z:
        return rueckfall("Diese Karte gehört zu niemandem mehr.")
    return jsonify({"ok": True, "name": z["name"].split()[0], "weiter": "/"})


# ---------------------------------------------------------------- Handy (QR)
def _qr_basis():
    """Adresse, unter der das Handy den Kalender erreicht (am Wandbildschirm: die WLAN-Adresse des Rechners)."""
    host = request.host.split(":")[0]
    if host in ("localhost", "127.0.0.1"):
        ip = (rechner_adressen() or "").split(" · ")[0]
        port = request.host.split(":")[1] if ":" in request.host else "80"
        if ip:
            return f"http://{ip}:{port}"
    return request.host_url.rstrip("/")


@A.app.route("/login/qr/neu", methods=["POST"])
def login_qr_neu():
    from flask import jsonify
    import segno
    # S1 (Sicherheitsprüfung 30.11.2026): den QR-Code zum Anmelden gibt es nur am Wandbildschirm – sonst könnte ein fremdes
    # Gerät im WLAN eine Anmeldung anstoßen und nach der Bestätigung auf dem Handy als diese Person angemeldet sein.
    if not _ist_wandbildschirm():
        return jsonify({"ok": False, "fehler": "Mit Handy anmelden geht nur am Wandbildschirm."}), 403
    if not anm_an("anm_qr"):
        return jsonify({"ok": False, "fehler": "Anmelden per Handy ist ausgeschaltet."})
    token, nonce = _secrets.token_urlsafe(12), _secrets.token_urlsafe(16)
    session["qr_nonce"] = nonce
    con = db.verbindung()
    _anm_tabellen(con)
    con.execute("DELETE FROM anmelde_qr WHERE erstellt < ?", (_time.time() - 3600,))
    con.execute("INSERT INTO anmelde_qr (token, nonce, erstellt) VALUES (?, ?, ?)", (token, nonce, _time.time()))
    con.commit()
    con.close()
    url = f"{_qr_basis()}/login/qr/{token}"
    svg = segno.make(url, error="m").svg_inline(scale=7, border=2, dark="#111", light="#fff")
    return jsonify({"ok": True, "token": token, "url": url, "svg": svg, "sekunden": QR_GUELTIG})


@A.app.route("/login/qr/<token>", methods=["GET", "POST"])
@login_required
def login_qr_handy(token):
    """Auf dem Handy: „Am Wandbildschirm als … anmelden?“ – bestätigen."""
    con = db.verbindung()
    _anm_tabellen(con)
    q = con.execute("SELECT * FROM anmelde_qr WHERE token = ?", (token,)).fetchone()
    stand = "fehlt" if not q else ("alt" if _time.time() - q["erstellt"] > QR_GUELTIG or q["benutzt"] else
                                   ("ok" if q["person_id"] else "offen"))
    if request.method == "POST" and stand == "offen" and anm_an("anm_qr"):
        con.execute("UPDATE anmelde_qr SET person_id = ?, bestaetigt = ? WHERE token = ? AND person_id IS NULL",
                    (current_user.id, _time.time(), token))
        con.commit()
        stand = "ok"
    con.close()
    return render_template("neu_qr_anmelden.html", stand=stand, token=token)


@A.app.route("/login/qr/<token>/stand")
def login_qr_stand(token):
    """Der Wandbildschirm fragt alle 2 s nach – bestätigt? Dann genau dieses Gerät anmelden."""
    from flask import jsonify
    con = db.verbindung()
    _anm_tabellen(con)
    q = con.execute("SELECT * FROM anmelde_qr WHERE token = ?", (token,)).fetchone()
    if not q or q["nonce"] != session.get("qr_nonce"):
        con.close()
        return jsonify({"ok": False, "fertig": False, "abgelaufen": True})
    alt = _time.time() - q["erstellt"] > QR_GUELTIG + 60
    if q["person_id"] and not q["benutzt"] and not alt:
        con.execute("UPDATE anmelde_qr SET benutzt = 1 WHERE token = ?", (token,))
        con.commit()
        con.close()
        z = _anmelden_als(q["person_id"], "Handy")
        session.pop("qr_nonce", None)
        return jsonify({"ok": bool(z), "fertig": bool(z), "name": z["name"].split()[0] if z else "", "weiter": "/"})
    con.close()
    return jsonify({"ok": True, "fertig": False, "abgelaufen": alt or bool(q["benutzt"]) or _time.time() - q["erstellt"] > QR_GUELTIG})


# ---------------------------------------------------------------- Einstellungen (System → Anmeldung, nur mit PIN)
@A.app.route("/system/anmeldung", methods=["GET", "POST"])
@login_required
def system_anmeldung():
    _nur_eltern()
    con = db.verbindung()
    _anm_tabellen(con)
    if request.method == "POST":
        aktion = request.form.get("aktion", "")
        if aktion == "schalter":
            for k in ANM_STANDARD:
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)",
                            (k, "1" if request.form.get(k) else "0"))
            _flash("Gespeichert.")
        elif aktion == "anlernen":
            uid = _uid_sauber(request.form.get("uid"))
            pid = request.form.get("person_id", "")
            if not uid or not pid.isdigit():
                _flash("Karte nicht erkannt – bitte Person wählen und die Karte an den Leser halten.")
            elif con.execute("SELECT 1 FROM anmelde_karten WHERE uid_hash = ?", (_uid_hash(uid),)).fetchone():
                _flash("Diese Karte ist schon angelernt.")
            else:
                con.execute("INSERT INTO anmelde_karten (person_id, uid_hash, name, endung) VALUES (?, ?, ?, ?)",
                            (int(pid), _uid_hash(uid), (request.form.get("name") or "Karte").strip()[:40], uid[-4:]))
                _flash("✅ Karte angelernt.")
        elif aktion in ("sperren", "entsperren", "loeschen") and request.form.get("id", "").isdigit():
            kid = int(request.form["id"])
            if aktion == "loeschen":
                con.execute("DELETE FROM anmelde_karten WHERE id = ?", (kid,))
            else:
                con.execute("UPDATE anmelde_karten SET gesperrt = ? WHERE id = ?", (1 if aktion == "sperren" else 0, kid))
            _flash({"sperren": "Karte gesperrt.", "entsperren": "Karte wieder frei.", "loeschen": "Karte gelöscht."}[aktion])
        con.commit()
        con.close()
        return _redirect("/system/anmeldung")
    karten = [dict(z) for z in con.execute("SELECT k.*, p.name AS pname, p.emoji AS pemoji FROM anmelde_karten k "
                                           "LEFT JOIN personen p ON p.id = k.person_id ORDER BY p.id, k.id")]
    leute = [dict(z) for z in con.execute("SELECT id, name, emoji FROM personen WHERE coalesce(archiviert, 0) = 0 ORDER BY id")]
    con.close()
    return render_template("neu_anmeldung.html", karten=karten, leute=leute,
                           schalter={k: anm_an(k) for k in ANM_STANDARD})


STICHWORTE["/system/anmeldung"] = "anmeldung anmelden karte rfid nfc chip schlüsselanhänger qr code handy pin nachricht sicherheit"
A.EINST_TEXTE["/system/anmeldung"] = "Anmelden per Karte (RFID/NFC) oder Handy (QR), Anmelde-Nachricht – die PIN bleibt immer."


# 23.11.2026: Schalter „Eltern benachrichtigen beim Ausschalten/Neustart“ (melde_aus.py, ab Werk an) – auf der System-Seite
def aus_meldung_an():
    return (A._einst_wert("aus_meldung") or "1") == "1"


A.app.jinja_env.globals.update(aus_meldung_an=aus_meldung_an)


@A.app.route("/system/aus-meldung", methods=["POST"])
@login_required
def system_aus_meldung():
    _nur_eltern()
    con = db.verbindung()
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('aus_meldung', ?)",
                ("1" if request.form.get("an") else "0",))
    con.commit()
    con.close()
    _flash("Gespeichert.")
    return _redirect("/system")


# 23.11.2026 (Wunsch „PIN richtig → ohne OK weiter, Haken weg“): Länge der PIN je Person merken (nur die Anzahl der Ziffern).
# Bestehende PINs lernen ihre Länge bei der nächsten richtigen Eingabe. Ist sie bekannt, schickt die Zahlentastatur nach der
# letzten Ziffer von selbst ab und zeigt keinen ✓-Knopf.
try:
    _c = db.verbindung()
    if "pin_laenge" not in [z[1] for z in _c.execute("PRAGMA table_info(personen)")]:
        _c.execute("ALTER TABLE personen ADD COLUMN pin_laenge INTEGER")
        _c.commit()
    _c.close()
except Exception:
    pass


def pin_laenge_merken(pid, pin):
    try:
        if str(pin).isdigit() and 4 <= len(str(pin)) <= 8:
            con = db.verbindung()
            con.execute("UPDATE personen SET pin_laenge = ? WHERE id = ?", (len(str(pin)), int(pid)))
            con.commit()
            con.close()
    except Exception:
        pass


def pin_laenge(pid):
    try:
        con = db.verbindung()
        z = con.execute("SELECT pin_laenge FROM personen WHERE id = ?", (int(pid),)).fetchone()
        con.close()
        return int(z[0]) if z and z[0] else None
    except Exception:
        return None


def _laenge_zeigen_erlaubt(pid=None):
    """S3 (Sicherheitsprüfung 30.11.2026): Die PIN-Länge verrät die Seite nur am Wandbildschirm (dort schickt die Tastatur
    nach der letzten Ziffer von selbst ab) oder dem Angemeldeten seine eigene. Sonst: Tastatur mit ✓-Knopf."""
    from flask import has_request_context
    if not has_request_context():
        return True                       # Aufruf aus dem Programm selbst (keine Seite)
    if _ist_wandbildschirm():
        return True
    return pid is not None and current_user.is_authenticated and str(current_user.id) == str(pid)


def _pin_laenge_fuer_seite(pid):
    return pin_laenge(pid) if _laenge_zeigen_erlaubt(pid) else None


A.app.jinja_env.globals.update(pin_laenge=_pin_laenge_fuer_seite)


# 23.11.2026: für die PIN-Tastatur im grünen Kreis – wer hat eine PIN, wie lang ist sie (0 = noch unbekannt)
# S3 (30.11.2026): außerhalb des Wandbildschirms immer 0 (= Länge unbekannt → ✓-Knopf), die Länge bleibt geheim.
def pin_info():
    try:
        con = db.verbindung()
        z = {str(r[0]): int(r[1] or 0) for r in con.execute(
            "SELECT id, pin_laenge FROM personen WHERE pin_hash IS NOT NULL AND pin_hash != '' AND coalesce(archiviert, 0) = 0")}
        con.close()
        if not _laenge_zeigen_erlaubt():
            z = {k: 0 for k in z}
        return z
    except Exception:
        return {}


A.app.jinja_env.globals.update(pin_info=pin_info)


# ----------------------------------------------------------------------------------------------------------------------
# Audit 26.11.2026 (S1, Beobachtung): Wer liest im Heimnetz OHNE Anmeldung? Nur aufschreiben, nichts sperren – danach wird
# gezielt eingeschränkt, ohne Alexa/Ansage/Home Assistant kaputtzumachen. Datei daten/anonym_zugriffe.log (max. ≈ 1 MB).
# Der Wandbildschirm (localhost) und Bilder/Skripte werden nicht mitgeschrieben.
# ----------------------------------------------------------------------------------------------------------------------
_ANONYM_LOG = db.DB_PFAD.parent / "anonym_zugriffe.log"


@A.app.after_request
def _anonym_aufschreiben(antwort):
    try:
        if (antwort.status_code != 200 or current_user.is_authenticated
                or request.remote_addr in ("127.0.0.1", "::1") or request.path.startswith(("/static/", "/emoji/", "/login"))
                or request.path in ("/live", "/favicon.ico")):
            return antwort
        if _ANONYM_LOG.exists() and _ANONYM_LOG.stat().st_size > 1_000_000:
            _ANONYM_LOG.replace(_ANONYM_LOG.with_suffix(".log.alt"))
        with _ANONYM_LOG.open("a", encoding="utf-8") as f:
            f.write(f"{_datetime.now():%d.%m.%Y %H:%M:%S}\t{request.remote_addr}\t{request.method}\t{request.path[:120]}\t"
                    f"{(request.user_agent.string or '-')[:120]}\n")
    except Exception:
        pass
    return antwort

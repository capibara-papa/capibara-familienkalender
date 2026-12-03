"""Bereich nachrichten – aus neu_funktionen.py herausgelöst am 26.11.2026 (Neuordnung).

Wird am Ende von neu_funktionen.py geladen; Importe rechnet werkzeuge/bereich_verschieben.py aus.
"""

# --- Importe aus anderen Teilen (automatisch, werkzeuge/bereich_verschieben.py) ---
import app as A
import db
import threading as _threading
from flask import abort
from flask import flash as _flash
from flask import redirect as _redirect
from flask import render_template
from flask import request
from flask_login import current_user
from flask_login import login_required
from neu_funktionen import (_aus_wenn, _nur_eltern)  # noqa: E501
# --- Ende der automatischen Importe ---

# ---------------------------------------------------------------------------
# 19. Kurznachrichten Kinder ↔ Eltern (max. 100 Zeichen, Empfänger wählbar)
# ---------------------------------------------------------------------------

def _nachrichten_tabelle():
    con = db.verbindung()
    con.execute("CREATE TABLE IF NOT EXISTS test003_nachrichten (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "von INTEGER NOT NULL, an INTEGER NOT NULL, text TEXT NOT NULL, "
                "zeit TEXT NOT NULL DEFAULT (datetime('now','localtime')), gelesen TEXT)")
    con.commit()
    con.close()


_nachrichten_tabelle()


def _empfaenger(con):
    """Kinder schreiben an Eltern, Eltern an Kinder (und an das andere Elternteil)."""
    if current_user.ist_eltern:
        sql = "SELECT id, name, emoji, rolle FROM personen WHERE coalesce(archiviert,0) = 0 AND id != ? ORDER BY rolle DESC, name"
    else:
        sql = "SELECT id, name, emoji, rolle FROM personen WHERE coalesce(archiviert,0) = 0 AND rolle = 'eltern' AND id != ? ORDER BY name"
    l = [dict(z) for z in con.execute(sql, (current_user.id,))]
    # Wunsch 16.11.: auch an sich selbst schreiben (Merkzettel) – erscheint wie jede neue Nachricht als Hinweis
    l.append({"id": current_user.id, "name": "Mir selbst", "emoji": "📝", "rolle": "", "selbst": True})
    return l


@A.app.route("/nachrichten", methods=["GET", "POST"])
@login_required
def neu_nachrichten():
    from flask import jsonify
    con = db.verbindung()
    try:
        if request.method == "POST":
            d = request.get_json(silent=True) or {}
            if d.get("gelesen"):   # eigene empfangene Nachricht(en) als gelesen markieren
                ids = [int(i) for i in d.get("gelesen") if str(i).isdigit()]
                con.executemany("UPDATE test003_nachrichten SET gelesen = datetime('now','localtime') "
                                "WHERE id = ? AND an = ? AND gelesen IS NULL", [(i, current_user.id) for i in ids])
                con.commit()
                return jsonify({"ok": True})
            text = " ".join(str(d.get("text", "")).split())
            erlaubt = {p["id"]: p for p in _empfaenger(con)}
            an = [int(i) for i in d.get("an") or [] if str(i).isdigit() and int(i) in erlaubt]
            if not text:
                return jsonify({"fehler": "Bitte etwas schreiben."}), 400
            if len(text) > 100:
                return jsonify({"fehler": "Höchstens 100 Zeichen."}), 400
            if not an:
                return jsonify({"fehler": "Bitte antippen, an wen die Nachricht geht."}), 400
            for pid in an:
                con.execute("INSERT INTO test003_nachrichten (von, an, text) VALUES (?, ?, ?)", (current_user.id, pid, text))
            con.commit()
            # aufs Handy – test003 (Wunsch 17.11.): Nachrichten eigener Schalter (Standard an), unabhängig von den
            # Termin-Erinnerungen (die bleiben in test003 aus, sonst kämen sie doppelt zum Original)
            try:
                if nachrichten_aufs_handy() or A.ntfy_einstellungen()["aktiv"]:
                    kanaele = {k["id"]: k["kanal"] for k in A.ntfy_kanaele()}
                    ich, name = current_user.id, current_user.name
                    auftraege = [("📝 Merkzettel an mich" if pid == ich else f"💬 Nachricht von {name}", text, kanaele[pid])
                                 for pid in an if kanaele.get(pid)]

                    def senden():
                        for titel, t, k in auftraege:
                            A.ntfy_senden(titel, t, kanal=k)
                    _threading.Thread(target=senden, daemon=True).start()   # Seite wartet nicht auf ntfy
            except Exception:
                pass
            A.protokoll("hat eine Nachricht geschickt", ", ".join(erlaubt[p]["name"] for p in an), text[:40])
            return jsonify({"ok": True, "anzahl": len(an)})
        empfaenger = _empfaenger(con)
        namen = {z["id"]: z for z in con.execute("SELECT id, name, emoji FROM personen")}
        erhalten = [dict(z) for z in con.execute("SELECT * FROM test003_nachrichten WHERE an = ? ORDER BY id DESC LIMIT 10",
                                                 (current_user.id,))]
        gesendet = [dict(z) for z in con.execute("SELECT * FROM test003_nachrichten WHERE von = ? ORDER BY id DESC LIMIT 10",
                                                 (current_user.id,))]
    finally:
        con.close()
    return render_template("neu_nachrichten.html", empfaenger=empfaenger, erhalten=erhalten, gesendet=gesendet,
                           namen=namen)


def nachrichten_neu():
    """Für den Hinweis auf jeder Seite: ungelesene Nachrichten an mich."""
    try:
        if not current_user.is_authenticated:
            return []
        con = db.verbindung()
        z = [dict(x) for x in con.execute(
            "SELECT n.id, n.text, n.zeit, coalesce(p.name, 'Kalender') AS name, coalesce(p.emoji, '🗓️') AS emoji "
            "FROM test003_nachrichten n LEFT JOIN personen p ON p.id = n.von "
            "WHERE n.an = ? AND n.gelesen IS NULL ORDER BY n.id", (current_user.id,))]
        con.close()
        return z
    except Exception:
        return []


# Bereich „Nachrichten“ ausgeschaltet → leere Liste (Hülle hier, damit die Reihenfolge stimmt – früher in neu_funktionen)
A.app.jinja_env.globals.update(nachrichten_neu=_aus_wenn("nachrichten", [], nachrichten_neu))


# ---------------------------------------------------------------------------
# 21. ntfy-Kanal je Person als QR-Code (jede Person – auch neu angelegte – bekommt automatisch einen eigenen Kanal)
# ---------------------------------------------------------------------------

def ntfy_kanal_info(pid):
    """{name, kanal, app_link} – app_link öffnet die ntfy-App und abonniert den Kanal (Deep-Link ntfy://server/kanal)."""
    try:
        k = next((x for x in A.ntfy_kanaele() if x["id"] == int(pid)), None)   # legt fehlende Kanäle automatisch an
    except Exception:
        return None
    if not k:
        return None
    host = A.NTFY_SERVER.split("://", 1)[-1].rstrip("/")
    return {"name": k["name"], "kanal": k["kanal"], "app_link": f"ntfy://{host}/{k['kanal']}"}


A.app.jinja_env.globals.update(ntfy_kanal_info=ntfy_kanal_info)


# ---------------------------------------------------------------------------
# test003 (Wunsch 17.11.): Nachrichten aufs Handy (eigener Schalter) und Verbinden-Seite für den QR-Code –
# der alte QR-Inhalt „ntfy://…“ versteht nur die Android-App; am iPhone hilft „Kanal kopieren“.
# ---------------------------------------------------------------------------
def nachrichten_aufs_handy():
    return A._einst_wert("ntfy_nachrichten") != "0"


A.app.jinja_env.globals.update(nachrichten_aufs_handy=nachrichten_aufs_handy)


@A.app.route("/nachrichten/handy", methods=["POST"])
@login_required
def neu_nachrichten_handy():
    _nur_eltern()
    an = request.form.get("an") == "1"
    con = db.verbindung()
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('ntfy_nachrichten', ?)", ("1" if an else "0",))
    con.commit()
    con.close()
    _flash("Nachrichten kommen jetzt auch aufs Handy." if an else "Nachrichten kommen nicht mehr aufs Handy.")
    return _redirect("/nachrichten")


@A.app.route("/ntfy/<kanal>")
def neu_ntfy_verbinden(kanal):
    """Ziel des QR-Codes (ohne Anmeldung, nur im Heim-WLAN erreichbar): zeigt nur diesen einen Kanal."""
    k = next((x for x in A.ntfy_kanaele() if x["kanal"] == kanal), None)
    if not k:
        abort(404)
    host = A.NTFY_SERVER.split("://", 1)[-1].rstrip("/")
    ua = request.headers.get("User-Agent", "")
    return render_template("neu_ntfy_verbinden.html", k=k, app_link=f"ntfy://{host}/{k['kanal']}",
                           ios=any(x in ua for x in ("iPhone", "iPad", "iPod")), android="Android" in ua)


def ntfy_qr_ziel(kanal):
    """Was im QR-Code steht: die Verbinden-Seite dieses Kalenders."""
    return request.host_url.rstrip("/") + "/ntfy/" + kanal


A.app.jinja_env.globals.update(ntfy_qr_ziel=ntfy_qr_ziel)

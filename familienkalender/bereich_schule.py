"""Bereich schule – aus neu_funktionen.py herausgelöst am 26.11.2026 (Neuordnung).

Wird am Ende von neu_funktionen.py geladen; Importe rechnet werkzeuge/bereich_verschieben.py aus.
"""

# --- Importe aus anderen Teilen (automatisch, werkzeuge/bereich_verschieben.py) ---
import app as A
import db
import webuntis as _wu
from flask import abort
from flask import flash as _flash
from flask import redirect as _redirect
from flask import render_template
from flask import request
from flask_login import current_user
from flask_login import login_required
from neu_funktionen import (_nur_eltern, _personen, _personen_liste)  # noqa: E501
# --- Ende der automatischen Importe ---

# ---------------------------------------------------------------------------
# 1. Schule: Stundenplan, Hausaufgaben, Packliste, Packregeln
# ---------------------------------------------------------------------------

@A.app.route("/schule")
@login_required
def neu_schule():
    kinder = _personen(nur_kinder=True)
    if not current_user.ist_eltern:
        kinder = [k for k in kinder if k["id"] == current_user.id] or kinder
    if not kinder:
        abort(404)
    try:
        gewaehlt = int(request.args.get("kind", kinder[0]["id"]))
    except ValueError:
        gewaehlt = kinder[0]["id"]
    if all(k["id"] != gewaehlt for k in kinder):
        gewaehlt = kinder[0]["id"]
    return render_template("neu_schule.html", kinder=kinder, gewaehlt=gewaehlt,
                           eltern=current_user.ist_eltern, tage=A.WOCHENTAGE_KURZ[:5], personen=_personen())


def _wu_live():
    try:
        con = db.verbindung()
        con.execute("UPDATE test003_live SET zaehler = zaehler + 1 WHERE id = 1")   # Kiosk gleich auffrischen
        con.commit()
        con.close()
    except Exception:
        pass


@A.app.route("/webuntis")
@login_required
def neu_webuntis():
    _nur_eltern()
    con = db.verbindung()
    try:
        liste = _wu.quellen(con)
        leute = _personen_liste(con)
    finally:
        con.close()
    z = _wu.zugang_lesen()
    con = db.verbindung()
    try:
        h, mi = _wu.erinnern_um(con)   # 22.11.: einstellbare Uhrzeit
    finally:
        con.close()
    return render_template("neu_webuntis.html", quellen=liste, leute=leute, erinnern_um=f"{h:02d}:{mi:02d}",
                           zugang={"benutzer": _wu.benutzer_verdeckt(z["benutzer"]), "server": z["server"]} if z else None,
                           standard=_wu.STANDARD)


@A.app.route("/webuntis/zugang", methods=["POST"])
@login_required
def neu_webuntis_zugang():
    """Benutzer + Schlüssel speichern – vorher wird die Anmeldung ausprobiert. Danach je Kind ein Kalender."""
    _nur_eltern()
    benutzer = (request.form.get("benutzer") or "").strip()
    try:
        schluessel = _wu.schluessel_pruefen(request.form.get("schluessel"))
        if not benutzer:
            raise _wu.UntisFehler("Bitte den Benutzer eintragen (steht unter dem QR-Code).")
        alt = _wu.zugang_lesen() or {}
        probe = {"server": (request.form.get("server") or alt.get("server") or _wu.STANDARD["server"]).strip()
                 .removeprefix("https://").split("/")[0],
                 "schule": (request.form.get("schule") or alt.get("schule") or _wu.STANDARD["schule"]).strip(),
                 "benutzer": benutzer, "schluessel": schluessel}
        s = _wu.Sitzung(probe)
        kinder = s.kinder()   # klappt das, stimmen Benutzer und Schlüssel
        _wu.zugang_speichern(benutzer, schluessel, probe["server"], probe["schule"])
        con = db.verbindung()
        try:
            ids = _wu.einrichten(con, s)
            meldungen = [_wu.sync_quelle(con, con.execute("SELECT * FROM kalender_quellen WHERE id = ?", (i,)).fetchone(), s)
                         for i in ids]
        finally:
            con.close()
        A.protokoll("hat WebUntis eingerichtet", None, f"{len(kinder)} Kind(er)")
        _flash("✅ Anmeldung bei WebUntis klappt. " + " ".join(meldungen))
        _wu_live()
    except _wu.UntisFehler as e:
        _flash(f"⚠ {e}")
    return _redirect("/webuntis")


@A.app.route("/webuntis/<int:qid>/schalten", methods=["POST"])
@login_required
def neu_webuntis_schalten(qid):
    _nur_eltern()
    an = request.form.get("an") == "1"
    con = db.verbindung()
    try:
        q = con.execute("SELECT * FROM kalender_quellen WHERE id = ? AND url LIKE ?", (qid, _wu.PRAEFIX + "%")).fetchone()
        if not q:
            abort(404)
        _wu.schalten(con, qid, an)
        meldung = _wu.sync_quelle(con, q) if an else f"{q['name']}: ausgeschaltet – die Stunden sind aus dem Kalender."
    finally:
        con.close()
    A.protokoll("hat WebUntis " + ("eingeschaltet" if an else "ausgeschaltet"), None, q["name"])
    _flash(meldung)
    _wu_live()
    return _redirect("/webuntis")


@A.app.route("/webuntis/<int:qid>/person", methods=["POST"])
@login_required
def neu_webuntis_person(qid):
    _nur_eltern()
    pid = request.form.get("person_id") or None
    con = db.verbindung()
    try:
        con.execute("UPDATE kalender_quellen SET person_id = ? WHERE id = ? AND url LIKE ?",
                    (int(pid) if pid else None, qid, _wu.PRAEFIX + "%"))
        con.commit()
    finally:
        con.close()
    _flash("Gespeichert.")
    _wu_live()
    return _redirect("/webuntis")


@A.app.route("/webuntis/aktualisieren", methods=["POST"])
@login_required
def neu_webuntis_aktualisieren():
    _nur_eltern()
    con = db.verbindung()
    try:
        s = None
        try:
            s = _wu.Sitzung()
        except _wu.UntisFehler as e:
            _flash(f"⚠ {e}")
        if s:
            _flash(" ".join(_wu.sync_quelle(con, q, s) for q in
                            con.execute("SELECT * FROM kalender_quellen WHERE url LIKE ?", (_wu.PRAEFIX + "%",)).fetchall()))
    finally:
        con.close()
    _wu_live()
    return _redirect("/webuntis")


# 21.11.2026 (Wunsch): je Kind getrennt – Hausaufgaben als eigene Einträge an/aus, Erinnerung am Vortag per ntfy (Empfänger)
@A.app.route("/webuntis/<int:qid>/hausaufgaben", methods=["POST"])
@login_required
def neu_webuntis_hausaufgaben(qid):
    _nur_eltern()
    an = request.form.get("an") == "1"
    con = db.verbindung()
    try:
        q = con.execute("SELECT * FROM kalender_quellen WHERE id = ? AND url LIKE ?", (qid, _wu.PRAEFIX + "%")).fetchone()
        if not q:
            abort(404)
        _wu.einstellen(con, qid, ha=an)
        meldung = _wu.sync_quelle(con, q)
    finally:
        con.close()
    _flash(("🏠 Hausaufgaben stehen jetzt im Kalender. " if an else "Hausaufgaben stehen nicht mehr als eigene Einträge im Kalender. ") + meldung)
    _wu_live()
    return _redirect("/webuntis")


@A.app.route("/webuntis/<int:qid>/erinnerung", methods=["POST"])
@login_required
def neu_webuntis_erinnerung(qid):
    _nur_eltern()
    con = db.verbindung()
    try:
        q = con.execute("SELECT * FROM kalender_quellen WHERE id = ? AND url LIKE ?", (qid, _wu.PRAEFIX + "%")).fetchone()
        if not q:
            abort(404)
        gueltig = {z[0] for z in con.execute("SELECT id FROM personen WHERE coalesce(archiviert, 0) = 0")}
        wer = [int(x) for x in request.form.getlist("pid") if x.isdigit() and int(x) in gueltig]
        vl = request.form.get("vorlauf", "")
        _wu.einstellen(con, qid, empfaenger=wer, vorlauf_tage=int(vl) if vl.isdigit() else None)
        if wer:
            _wu.sync_quelle(con, q)   # Hausaufgaben-Stand gleich holen, damit die Erinnerung heute schon klappt
    finally:
        con.close()
    _flash("🔔 Erinnerung ist an." if wer else "🔕 Hausaufgaben-Erinnerung ist aus.")
    return _redirect("/webuntis")


@A.app.route("/webuntis/erinnern-um", methods=["POST"])
@login_required
def neu_webuntis_erinnern_um():
    """22.11.2026: Uhrzeit der täglichen Hausaufgaben-/Test-Erinnerung (für alle Kinder)."""
    import re as _re2
    _nur_eltern()
    um = (request.form.get("um") or "").strip()[:5]
    m = _re2.fullmatch(r"(\d{1,2}):(\d{2})", um)
    if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
        _flash("Bitte eine Uhrzeit wie 16:30 eingeben.")
        return _redirect("/webuntis")
    con = db.verbindung()
    try:
        con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('webuntis_erinnern_um', ?)",
                    (f"{int(m.group(1)):02d}:{m.group(2)}",))
        con.commit()
    finally:
        con.close()
    _flash(f"🕓 Erinnerung ab {int(m.group(1)):02d}:{m.group(2)} Uhr.")
    return _redirect("/webuntis")



# ----------------------------------------------------------------------------------------------------------------------
# 26.11.2026 (Wunsch Papa): WebUntis-Hausaufgaben („⚠️ Für morgen: …“) in der Woche abhaken – dann kommt ein riesiger
# Freu-Smiley „SUPER, LENA!!“. Der Haken liegt in einer eigenen Tabelle (die Einträge selbst schreibt jeder Abruf neu).
# Abhaken: nur angemeldet (Kinder nur eigene, Eltern alle) – ohne Anmeldung geht es zur PIN des Kindes. Live-Trigger: andere Bildschirme frischen sich auf.
# ----------------------------------------------------------------------------------------------------------------------
def _ha_haken_tabelle():
    con = db.verbindung()
    try:
        con.execute("CREATE TABLE IF NOT EXISTS hausaufgaben_haken (schluessel TEXT PRIMARY KEY, "
                    "erledigt_am TEXT NOT NULL DEFAULT (datetime('now','localtime')))")
        for art in ("INSERT", "UPDATE", "DELETE"):
            con.execute(f"CREATE TRIGGER IF NOT EXISTS t3live_hausaufgaben_haken_{art.lower()} AFTER {art} ON hausaufgaben_haken "
                        f"BEGIN UPDATE test003_live SET zaehler = zaehler + 1 WHERE id = 1; END")
        con.commit()
    except Exception as e:   # nie den Start verhindern
        print("Hausaufgaben-Haken: Tabelle fehlgeschlagen:", e)
    finally:
        con.close()


_ha_haken_tabelle()


@A.app.route("/hausaufgabe-haken", methods=["POST"])
def hausaufgabe_haken():
    from flask import jsonify
    from bereich_kalender import HA_ANFANG, ha_schluessel
    d = request.get_json(silent=True) or {}
    eid = d.get("id")
    if not str(eid or "").isdigit():
        return jsonify({"ok": False}), 400
    con = db.verbindung()
    try:
        e = con.execute("SELECT e.quelle_id, e.start, e.titel, p.name AS pname, q.person_id FROM externe_termine e "
                        "JOIN kalender_quellen q ON q.id = e.quelle_id LEFT JOIN personen p ON p.id = q.person_id "
                        "WHERE e.id = ?", (int(eid),)).fetchone()
        if not e or not (e["titel"] or "").startswith(HA_ANFANG):
            return jsonify({"ok": False}), 404
        # 26.11.2026 (Papa: „erst anmelden, dann abhaken“): nur angemeldet – Kinder nur ihre eigenen, Eltern alle
        if not current_user.is_authenticated:
            return jsonify({"ok": False, "anmelden": f"/login?p={e['person_id'] or ''}&next=/woche"}), 401
        if not current_user.ist_eltern and current_user.id != e["person_id"]:
            vorname = (e["pname"] or "").split(" ")[0]
            return jsonify({"ok": False, "fehler": f"Das ist die Hausaufgabe von {vorname}." if vorname else "Das ist nicht deine."}), 403
        k = ha_schluessel(e["quelle_id"], e["start"], e["titel"])
        if con.execute("SELECT 1 FROM hausaufgaben_haken WHERE schluessel = ?", (k,)).fetchone():
            con.execute("DELETE FROM hausaufgaben_haken WHERE schluessel = ?", (k,))
            an = False
        else:
            con.execute("INSERT INTO hausaufgaben_haken (schluessel) VALUES (?)", (k,))
            an = True
        con.execute("DELETE FROM hausaufgaben_haken WHERE erledigt_am < datetime('now','localtime','-60 days')")
        con.commit()
        return jsonify({"ok": True, "erledigt": an, "name": (e["pname"] or "").split(" ")[0]})
    finally:
        con.close()

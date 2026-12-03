"""
bereich_routinen.py – 🌅 Morgen- und 🌙 Abend-Routinen mit großen Abhak-Knöpfen (29.11.2026; Recherche „andere Kalender“,
Platz 6, Vorbilder Hearth/Kiddo).

WAS:   Je Person beliebig viele Routinen (z. B. Morgen 05–10 Uhr, Abend 17–22 Uhr) mit Schritten („🪥 Zähne putzen“).
       Eltern legen sie aus Vorlagen an und ändern Schritte/Zeiten/Punkte. Abhaken mit großen Knöpfen auf /routinen.
WAND:  Im Zeitfenster steht oben am Gesicht „🌅 2/4“ (fertig: „🌅 ✅“). Antippen → anmelden → abhaken
       (wie bei den Hausaufgaben: erst anmelden; Kinder nur ihre eigenen, Eltern alle).
PUNKTE: Sind alle Schritte einer Routine am Tag erledigt, gibt es einmal die eingestellten Punkte (Standard 2).
       Wird danach wieder ein Haken entfernt, werden sie zurückgebucht.
"""
from datetime import date as _date
from datetime import datetime as _dt

import app as A
import db
from flask import abort, jsonify, render_template, request
from flask import redirect as _redirect
from flask_login import current_user, login_required

VORLAGEN = {
    "morgen": ("🌅", "Morgen-Routine", "05:00", "10:00",
               ["🪥 Zähne putzen", "👕 Anziehen", "🥣 Frühstücken", "🎒 Ranzen & Brotdose"]),
    "abend": ("🌙", "Abend-Routine", "17:00", "22:00",
              ["🎒 Ranzen für morgen packen", "🚿 Waschen / duschen", "🪥 Zähne putzen", "📱 Handy an die Ladestation"]),
}


def _tabellen(con):
    con.execute("CREATE TABLE IF NOT EXISTS routinen (id INTEGER PRIMARY KEY AUTOINCREMENT, person_id INTEGER NOT NULL, "
                "name TEXT NOT NULL, emoji TEXT NOT NULL DEFAULT '✅', von TEXT NOT NULL DEFAULT '00:00', bis TEXT NOT NULL DEFAULT '23:59', "
                "punkte INTEGER NOT NULL DEFAULT 2, schritte TEXT NOT NULL DEFAULT '', aktiv INTEGER NOT NULL DEFAULT 1)")
    con.execute("CREATE TABLE IF NOT EXISTS routine_haken (routine_id INTEGER NOT NULL, tag TEXT NOT NULL, schritt INTEGER NOT NULL, "
                "PRIMARY KEY (routine_id, tag, schritt))")
    con.execute("CREATE TABLE IF NOT EXISTS routine_belohnt (routine_id INTEGER NOT NULL, tag TEXT NOT NULL, PRIMARY KEY (routine_id, tag))")


def schritte_liste(text):
    """'🪥 Zähne putzen\\n👕 Anziehen' → [{'nr': 0, 'text': '🪥 Zähne putzen'}, …] (leere Zeilen weg, höchstens 12)."""
    return [{"nr": i, "text": t} for i, t in enumerate([" ".join(z.split())[:60] for z in (text or "").splitlines() if z.strip()][:12])]


def _zeit_ok(z):
    try:
        _dt.strptime(z, "%H:%M")
        return True
    except (TypeError, ValueError):
        return False


def routinen(pid, tag=None, nur_jetzt=False, jetzt=None):
    """Routinen einer Person mit Stand für den Tag: [{id, name, emoji, von, bis, punkte, schritte [{nr,text,fertig}], fertig, gesamt, jetzt}]."""
    jetzt = jetzt or _dt.now()
    tag = tag or jetzt.date()
    uhr = jetzt.strftime("%H:%M")
    con = db.verbindung()
    try:
        _tabellen(con)
        rs = con.execute("SELECT * FROM routinen WHERE person_id = ? AND aktiv = 1 ORDER BY von, id", (pid,)).fetchall()
        haken = {}
        for z in con.execute("SELECT routine_id, schritt FROM routine_haken WHERE tag = ?", (tag.isoformat(),)):
            haken.setdefault(z["routine_id"], set()).add(z["schritt"])
    finally:
        con.close()
    raus = []
    for r in rs:
        im_fenster = r["von"] <= uhr <= r["bis"]
        if nur_jetzt and not im_fenster:
            continue
        st = [{**s, "fertig": s["nr"] in haken.get(r["id"], set())} for s in schritte_liste(r["schritte"])]
        raus.append({**dict(r), "schritte": st, "fertig": sum(s["fertig"] for s in st), "gesamt": len(st), "jetzt": im_fenster})
    return raus


def routinen_jetzt(pid):
    """Für die Wochenansicht (Gesicht oben): Routinen, deren Zeitfenster gerade läuft."""
    try:
        return [r for r in routinen(pid, nur_jetzt=True) if r["gesamt"]]
    except Exception:
        return []


def _darf(pid):
    return current_user.ist_eltern or current_user.id == pid


@A.app.route("/routinen")
@login_required
def routinen_seite():
    con = db.verbindung()
    try:
        _tabellen(con)
        con.commit()
        leute = [dict(z) for z in con.execute("SELECT id, name, emoji, farbe, rolle FROM personen WHERE coalesce(archiviert,0) = 0 "
                                               "ORDER BY rolle DESC, name")]
    finally:
        con.close()
    try:
        pid = int(request.args.get("p") or 0)
    except ValueError:
        pid = 0
    if not any(p["id"] == pid for p in leute):
        pid = current_user.id if not current_user.ist_eltern else next((p["id"] for p in leute if p["rolle"] == "kind"), current_user.id)
    person = next((p for p in leute if p["id"] == pid), None)
    return render_template("neu_routinen.html", leute=leute, person=person, liste=routinen(pid), darf=_darf(pid),
                           vorlagen=VORLAGEN, heute=_date.today())


@A.app.route("/routinen/haken", methods=["POST"])
@login_required
def routinen_haken():
    d = request.get_json(silent=True) or {}
    try:
        rid, nr = int(d.get("id")), int(d.get("schritt"))
    except (TypeError, ValueError):
        return jsonify({"ok": False}), 400
    tag = _date.today().isoformat()
    con = db.verbindung()
    try:
        _tabellen(con)
        r = con.execute("SELECT r.*, p.name AS pname FROM routinen r JOIN personen p ON p.id = r.person_id WHERE r.id = ?", (rid,)).fetchone()
        if not r or not any(s["nr"] == nr for s in schritte_liste(r["schritte"])):
            return jsonify({"ok": False}), 404
        if not _darf(r["person_id"]):
            return jsonify({"ok": False, "fehler": f"Das ist die Routine von {(r['pname'] or '').split(' ')[0]}."}), 403
        A.sperre(con)
        if con.execute("SELECT 1 FROM routine_haken WHERE routine_id = ? AND tag = ? AND schritt = ?", (rid, tag, nr)).fetchone():
            con.execute("DELETE FROM routine_haken WHERE routine_id = ? AND tag = ? AND schritt = ?", (rid, tag, nr))
            an = False
        else:
            con.execute("INSERT INTO routine_haken (routine_id, tag, schritt) VALUES (?, ?, ?)", (rid, tag, nr))
            an = True
        gesamt = len(schritte_liste(r["schritte"]))
        fertig = con.execute("SELECT count(*) FROM routine_haken WHERE routine_id = ? AND tag = ?", (rid, tag)).fetchone()[0]
        belohnt = con.execute("SELECT 1 FROM routine_belohnt WHERE routine_id = ? AND tag = ?", (rid, tag)).fetchone()
        punkte = 0
        if not A.punkte_an(con):
            pass   # 29.11.2026: Punkte AUS → routine_belohnt nicht anfassen (sonst stimmt das Zurücknehmen später nicht)
        elif fertig >= gesamt and not belohnt and r["punkte"]:
            con.execute("INSERT INTO routine_belohnt (routine_id, tag) VALUES (?, ?)", (rid, tag))
            punkte = A.punkte_bewegen(con, r["person_id"], r["punkte"], f"{r['emoji']} {r['name']} geschafft", "routine", von=current_user.id)
        elif fertig < gesamt and belohnt:
            con.execute("DELETE FROM routine_belohnt WHERE routine_id = ? AND tag = ?", (rid, tag))
            punkte = A.punkte_bewegen(con, r["person_id"], -r["punkte"], f"{r['emoji']} {r['name']} – zurückgenommen", "routine",
                                      von=current_user.id)
        con.execute("DELETE FROM routine_haken WHERE tag < date('now','localtime','-60 days')")
        con.commit()
        return jsonify({"ok": True, "erledigt": an, "fertig": fertig, "gesamt": gesamt, "punkte": punkte,
                        "geschafft": fertig >= gesamt, "name": (r["pname"] or "").split(" ")[0]})
    finally:
        con.close()


@A.app.route("/routinen/verwalten", methods=["POST"])
@login_required
def routinen_verwalten():
    if not current_user.ist_eltern:
        abort(403)
    f = request.form
    aktion = f.get("aktion")
    con = db.verbindung()
    pid = f.get("person_id", "")
    try:
        _tabellen(con)
        if aktion == "neu" and pid.isdigit():
            v = VORLAGEN.get(f.get("vorlage"), ("✅", "Neue Routine", "06:00", "20:00", ["✅ Erster Schritt"]))
            con.execute("INSERT INTO routinen (person_id, emoji, name, von, bis, schritte) VALUES (?, ?, ?, ?, ?, ?)",
                        (int(pid), v[0], v[1], v[2], v[3], "\n".join(v[4])))
        elif aktion in ("speichern", "loeschen") and (f.get("id") or "").isdigit():
            r = con.execute("SELECT * FROM routinen WHERE id = ?", (int(f["id"]),)).fetchone()
            if not r:
                abort(404)
            pid = str(r["person_id"])
            if aktion == "loeschen":
                con.execute("DELETE FROM routinen WHERE id = ?", (r["id"],))
                con.execute("DELETE FROM routine_haken WHERE routine_id = ?", (r["id"],))
                con.execute("DELETE FROM routine_belohnt WHERE routine_id = ?", (r["id"],))
            else:
                von, bis = f.get("von", r["von"]), f.get("bis", r["bis"])
                try:
                    pk = max(0, min(50, int(f.get("punkte") or 0)))
                except ValueError:
                    pk = r["punkte"]
                schritte = "\n".join(s["text"] for s in schritte_liste(f.get("schritte", "")))
                con.execute("UPDATE routinen SET name = ?, emoji = ?, von = ?, bis = ?, punkte = ?, schritte = ?, aktiv = ? WHERE id = ?",
                            ((" ".join((f.get("name") or r["name"]).split()))[:40], (f.get("emoji") or r["emoji"]).strip()[:4],
                             von if _zeit_ok(von) else r["von"], bis if _zeit_ok(bis) else r["bis"], pk,
                             schritte or r["schritte"], 1 if f.get("aktiv") else 0, r["id"]))
                if schritte != r["schritte"]:   # Schritte geändert → heutige Haken gelten nicht mehr sicher
                    con.execute("DELETE FROM routine_haken WHERE routine_id = ? AND tag = ?", (r["id"], _date.today().isoformat()))
        con.commit()
    finally:
        con.close()
    from flask import flash
    flash("🌅 Gespeichert.")
    return _redirect(f"/routinen?p={pid}")


A.app.jinja_env.globals.update(routinen_jetzt=routinen_jetzt)

try:   # Kurztext + Suchwörter; Ort/Name im Menü: menue.py (C2)
    from neu_funktionen import STICHWORTE as _ST
    A.EINST_TEXTE["/routinen"] = "Feste Abläufe zum Abhaken mit großen Knöpfen – z. B. morgens Zähne putzen, anziehen, Ranzen. Gibt Punkte."
    _ST["/routinen"] = "routine routinen morgen abend ablauf zähne putzen anziehen ranzen abhaken knöpfe checkliste"
except Exception as _x:   # noqa: BLE001
    print("Routinen: Kurztext fehlgeschlagen:", _x)

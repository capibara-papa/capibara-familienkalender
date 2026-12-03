"""bereich_punkte.py – 🔄 Punkte zurücksetzen mit Rückgängig (29.11.2026, Papa: „Punkte komplett aus“ + „zurücksetzen“).

ZWECK:   Eltern setzen den Kontostand (= Summe der punkte_buchungen) für alle oder eine Person auf 0 – per Ausgleichs-
         buchung (Art „zurueckgesetzt“), es wird nichts gelöscht. Podest-Monat, Abzeichen, Team-Ziel und Verlauf bleiben
         (sie zählen diese Arten nicht mit). Danach „↩ Rückgängig“: gibt die abgezogenen Mengen zurück (Art
         „zurueckgesetzt_rueck“); was seitdem neu verdient wurde, bleibt. Nur der LETZTE Schnappschuss, nur einmal.
SPERRE:  Solange wartende Beloni-Wünsche (einloesungen.status = 'angefragt') der betroffenen Personen da sind, geht
         Zurücksetzen nicht – sonst scheitert der Wunsch später an fehlenden Punkten (Papa-Entscheidung D: kein
         automatisches Ablehnen).
SEITE:   /punkte-zuruecksetzen – nur Eltern. Bewusst NICHT unter /punkte/…: /punkte ist bei Belohnungen AUS oder Punkte
         AUS gesperrt (auch alles darunter), Zurücksetzen soll aber immer gehen. Menü: menue.py („Aufgaben & Punkte“).
SCHNITTSTELLE (Aufrufer macht con.commit()):
         zuruecksetzen(con, pids, von, wer) → reset_id oder None (alle Stände schon 0)
         rueckgaengig(con, reset_id, von)   → {person_id: menge} oder None (nicht der letzte / schon zurückgenommen)
         offene_wuensche(con, pids)         → Anzahl wartender Beloni-Wünsche
         letzter(con)                       → letzte Zeile aus punkte_reset oder None
DATEN:   Tabelle punkte_reset (angelegt in punkte_migration.py). Buchungen nur über app.punkte_bewegen().
IMPORTE: app (punkte_bewegen, punkte_stand, sperre, protokoll), db, flask.
"""
import json

import app as A
import db
from flask import abort, flash, render_template, request
from flask import redirect as _redirect
from flask_login import current_user, login_required

PFAD = "/punkte-zuruecksetzen"


def _zeit(t):
    """'JJJJ-MM-TT HH:MM:SS' → 'TT.MM.JJJJ HH:MM'."""
    t = str(t or "")
    return f"{t[8:10]}.{t[5:7]}.{t[0:4]} {t[11:16]}" if len(t) >= 16 else t


def _leute(con):
    return con.execute("SELECT id, name, emoji, rolle FROM personen WHERE coalesce(archiviert, 0) = 0 "
                       "ORDER BY rolle DESC, name").fetchall()


def _auswahl(con, wer):
    """'alle' oder eine Personen-ID → Liste der Personen-IDs (nur aktive), sonst None."""
    ids = [p["id"] for p in _leute(con)]
    if wer == "alle":
        return ids
    if str(wer).isdigit() and int(wer) in ids:
        return [int(wer)]
    return None


def offene_wuensche(con, pids):
    if not pids:
        return 0
    platz = ",".join("?" * len(pids))
    return con.execute(f"SELECT count(*) FROM einloesungen WHERE status = 'angefragt' AND person_id IN ({platz})",
                       list(pids)).fetchone()[0]


def zuruecksetzen(con, pids, von, wer):
    """Stand jeder Person in pids per Ausgleichsbuchung auf 0. Merkt die Mengen als Schnappschuss."""
    A.sperre(con)
    mengen = {}
    for pid in pids:
        stand = A.punkte_stand(con, pid)
        if stand > 0:
            A.punkte_bewegen(con, pid, -stand, "🔄 Punkte zurückgesetzt", "zurueckgesetzt", von)
            mengen[str(pid)] = stand
    if not mengen:
        return None
    cur = con.execute("INSERT INTO punkte_reset (von, wer, mengen) VALUES (?, ?, ?)", (von, str(wer), json.dumps(mengen)))
    return cur.lastrowid


def letzter(con):
    return con.execute("SELECT * FROM punkte_reset ORDER BY id DESC LIMIT 1").fetchone()


def rueckgaengig(con, reset_id, von):
    """Gibt die Mengen des LETZTEN, noch nicht zurückgenommenen Schnappschusses zurück (genau einmal)."""
    A.sperre(con)
    z = letzter(con)
    if not z or z["id"] != reset_id or z["rueckgaengig_am"]:
        return None
    cur = con.execute("UPDATE punkte_reset SET rueckgaengig_am = datetime('now','localtime'), rueckgaengig_von = ? "
                      "WHERE id = ? AND rueckgaengig_am IS NULL", (von, reset_id))
    if cur.rowcount != 1:
        return None
    zurueck = {}
    for pid, menge in json.loads(z["mengen"] or "{}").items():
        if int(menge) > 0 and con.execute("SELECT 1 FROM personen WHERE id = ?", (int(pid),)).fetchone():
            A.punkte_bewegen(con, int(pid), int(menge), "↩ Zurücksetzen rückgängig", "zurueckgesetzt_rueck", von)
            zurueck[int(pid)] = int(menge)
    return zurueck


def _namen(con):
    return {p["id"]: f"{p['emoji'] or ''} {p['name']}".strip() for p in con.execute("SELECT id, name, emoji FROM personen")}


@A.app.route(PFAD, methods=["GET", "POST"])
@login_required
def punkte_zuruecksetzen_seite():
    if not current_user.ist_eltern:
        abort(403)
    con = db.verbindung()
    try:
        namen = _namen(con)
        if request.method == "POST":
            aktion = request.form.get("aktion")
            if aktion == "zuruecksetzen":
                wer = request.form.get("wer", "")
                pids = _auswahl(con, wer)
                if pids is None:
                    flash("Bitte auswählen, wessen Punkte zurückgesetzt werden.")
                    return _redirect(PFAD)
                A.sperre(con)
                n = offene_wuensche(con, pids)
                if n:
                    con.rollback()
                    flash(f"Erst {n} offene Beloni-Wünsche entscheiden – dann geht das Zurücksetzen.")
                    return _redirect(PFAD + f"?wer={wer}")
                rid = zuruecksetzen(con, pids, current_user.name, wer)
                mengen = json.loads(letzter(con)["mengen"]) if rid else {}
                con.commit()
                if not rid:
                    flash("Nichts zurückzusetzen – die Punkte stehen schon auf 0.")
                    return _redirect(PFAD)
                text = ", ".join(f"{namen.get(int(p), p)} {m} → 0" for p, m in mengen.items())
                A.protokoll("hat Punkte zurückgesetzt", "alle" if wer == "alle" else namen.get(int(wer)), "Punkte", text, "0")
                flash(f"🔄 Zurückgesetzt: {text}. Podest, Abzeichen und Team-Ziel bleiben.")
            elif aktion == "rueckgaengig":
                try:
                    rid = int(request.form.get("reset_id") or 0)
                except ValueError:
                    rid = 0
                zurueck = rueckgaengig(con, rid, current_user.name)
                con.commit()
                if zurueck is None:
                    flash("Das wurde schon rückgängig gemacht (oder es gibt ein neueres Zurücksetzen).")
                    return _redirect(PFAD)
                text = ", ".join(f"{namen.get(p, p)} +{m}" for p, m in zurueck.items())
                A.protokoll("hat Zurücksetzen der Punkte rückgängig gemacht", None, "Punkte", None, text)
                flash(f"↩ Rückgängig gemacht: {text}." if text else "↩ Rückgängig gemacht.")
            return _redirect(PFAD)

        leute = [dict(p, stand=A.punkte_stand(con, p["id"])) for p in _leute(con)]
        wer = request.args.get("wer", "")
        pids = _auswahl(con, wer) if wer else None
        vorschau = [p for p in leute if pids and p["id"] in pids and p["stand"] > 0] if pids else []
        wuensche = offene_wuensche(con, pids) if pids else 0
        z = letzter(con)
        letzt = None
        if z:
            mengen = json.loads(z["mengen"] or "{}")
            letzt = {"id": z["id"], "zeit": _zeit(z["zeit"]), "von": z["von"], "zurueck": _zeit(z["rueckgaengig_am"])
                     if z["rueckgaengig_am"] else "", "text": ", ".join(f"{namen.get(int(p), p)} {m}" for p, m in mengen.items())}
    finally:
        con.close()
    import neu_funktionen as N
    return render_template("neu_punkte_zuruecksetzen.html", leute=leute, wer=wer, gewaehlt=pids is not None,
                           vorschau=vorschau, wuensche=wuensche, letzt=letzt, beloni_an=N.bereich_an("beloni"))


try:   # Kurztext + Suchwörter; Ort/Name im Menü: menue.py (C2)
    from neu_funktionen import STICHWORTE as _ST
    A.EINST_TEXTE[PFAD] = "Punktestand für alle oder eine Person auf 0 setzen – mit Rückgängig. Podest und Abzeichen bleiben."
    _ST[PFAD] = "punkte zurücksetzen zuruecksetzen reset null löschen kontostand neu anfangen sterne rückgängig"
except Exception as _x:   # noqa: BLE001
    print("Punkte zurücksetzen: Kurztext fehlgeschlagen:", _x)

"""
bereich_essen_einkauf.py – 🛒 Essen antippen → Zutaten auf die Einkaufsliste (29.11.2026; Papa: „ich klicke auf das Essens-Symbol
und kann dann sagen: auf die Einkaufsliste“ – Nr. 8 der Gesamtliste, Vorbilder Paprika/Skylight).

Das gemeinsame Fenster „Essen planen“ (templates/essen_fenster.html + static/essen_fenster.js, Wand und Handy) zeigt oben
die Zutaten des Rezepts zum Abwählen und ein Feld für weitere Sachen. Hier die beiden kleinen Schnittstellen dafür.

Seit 29.11.2026 (Idee #8, Papa): Kasten „🍽 Gerichte“ oben auf /einkauf (templates/einkauf_gerichte.html).
SCHNITTSTELLE
    wochen_grenzen(woche="diese"|"naechste", heute=None) -> (montag, sonntag)
    geplante_gerichte(von, bis) -> [{iso, tag ("Mo 30.11."), emoji, titel, rezept_id|None, zutaten (Anzahl), schon_drauf}]
    POST /einkauf/gerichte        Felder rid (mehrfach), woche – je Rezept A.einkauf_hinzufuegen(zutaten, titel).
                                  Doppel-Sperre: steht der Titel schon als „quelle“ einer offenen Zeile, wird übersprungen.
    POST /einkauf/kinder-recht    nur Eltern; Feld an=1 → Einstellung A.EINKAUF_KINDER_SCHALTER (Standard „0“).
    Jinja: einkauf_gerichte_box(woche), einkauf_kinder_an()
RECHTE  A.einkauf_darf_steuern(): Eltern immer, Kinder nur bei Schalter „1“ (gilt auch für „Liste schicken“ in app.py).
"""
from datetime import date as _date
from datetime import timedelta as _td

import app as A
import db
import neu_funktionen as N
from flask import abort, flash, jsonify, redirect, request
from flask_login import current_user, login_required


@A.app.route("/essen/zutaten/<int:rid>.json")
@login_required
def essen_zutaten(rid):
    con = db.verbindung()
    try:
        r = con.execute("SELECT titel, zutaten FROM rezepte WHERE id = ?", (rid,)).fetchone()
    finally:
        con.close()
    if not r:
        return jsonify({"titel": "", "zutaten": []}), 404
    return jsonify({"titel": r["titel"], "zutaten": [" ".join(z.split()) for z in (r["zutaten"] or "").splitlines() if z.strip()][:60]})


@A.app.route("/essen/einkauf", methods=["POST"])
@login_required
def essen_einkauf():
    d = request.get_json(silent=True) or {}
    texte = [str(t)[:120] for t in (d.get("texte") or []) if str(t).strip()][:80]
    if not texte:
        return jsonify({"ok": False, "fehler": "Nichts ausgewählt."}), 400
    quelle = " ".join(str(d.get("quelle") or "").split())[:60] or "Essensplan"
    n = A.einkauf_hinzufuegen(texte, quelle)
    try:
        A.protokoll("hat Zutaten auf die Einkaufsliste gesetzt", None, quelle, None, f"{n} Sachen")
    except Exception:
        pass
    return jsonify({"ok": True, "anzahl": n, "wer": current_user.name})


# ----------------------------------------------------------------------------------------------------------------------
# 🍽 Gerichte der Woche → Einkaufsliste (Idee #8, 29.11.2026)
# ----------------------------------------------------------------------------------------------------------------------
WOCHEN = ("diese", "naechste")
_KURZ = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]


def wochen_grenzen(woche="diese", heute=None):
    """Montag und Sonntag dieser oder der nächsten Woche (Woche = Montag–Sonntag)."""
    heute = heute or _date.today()
    montag = heute - _td(days=heute.weekday()) + _td(days=7 if woche == "naechste" else 0)
    return montag, montag + _td(days=6)


def _zutaten(text):
    return [t.strip(" -•\t") for t in (text or "").splitlines() if t.strip(" -•\t")]


def _offene_quellen(con):
    """Alle Gerichts-Titel, die schon als „quelle“ an einer offenen Einkaufszeile stehen."""
    drauf = set()
    for (q,) in con.execute("SELECT quelle FROM einkauf WHERE erledigt = 0 AND coalesce(quelle, '') != ''").fetchall():
        drauf.update(x.strip() for x in q.split(", ") if x.strip())
    return drauf


def geplante_gerichte(von, bis):
    """Geplante Tage des Essensplans von `von` bis `bis` (je einschließlich), nach Datum sortiert."""
    con = db.verbindung()
    try:
        A.plan_verbinden(con)   # Freitext → passendes Rezept (bringt dann Zutaten mit)
        zeilen = con.execute("SELECT e.datum, e.text, e.rezept_id, r.titel, r.emoji, r.zutaten FROM essen_plan e "
                             "LEFT JOIN rezepte r ON r.id = e.rezept_id WHERE e.datum BETWEEN ? AND ? ORDER BY e.datum",
                             (von.isoformat(), bis.isoformat())).fetchall()
        drauf = _offene_quellen(con)
    finally:
        con.close()
    aus = []
    for z in zeilen:
        try:
            d = _date.fromisoformat(str(z["datum"])[:10])
        except ValueError:
            continue
        rezept = bool(z["rezept_id"] and z["titel"])
        titel = (z["titel"] if rezept else (z["text"] or "")).strip()
        if not titel:
            continue
        ba = None if rezept else A.bestell_art(titel)
        aus.append({"iso": d.isoformat(), "tag": f"{_KURZ[d.weekday()]} {d.strftime('%d.%m.')}",
                    "emoji": (z["emoji"] or "🍽") if rezept else (ba["emoji"] if ba else "🍽"),
                    "titel": titel, "rezept_id": z["rezept_id"] if rezept else None,
                    "zutaten": len(_zutaten(z["zutaten"])) if rezept else 0,
                    "schon_drauf": rezept and titel in drauf})
    return aus


def _woche_aus(wert):
    return wert if wert in WOCHEN else "diese"


def einkauf_gerichte_box(woche="diese"):
    """Daten für den Kasten „🍽 Gerichte“ auf /einkauf."""
    woche = _woche_aus(woche)
    von, bis = wochen_grenzen(woche)
    return {"woche": woche, "von": von.strftime("%d.%m."), "bis": bis.strftime("%d.%m.%Y"),
            "gerichte": geplante_gerichte(von, bis), "darf": A.einkauf_darf_steuern()}


def einkauf_kinder_an():
    return A.einst_wert(A.EINKAUF_KINDER_SCHALTER, "0") == "1"


A.app.jinja_env.globals.update(einkauf_gerichte_box=einkauf_gerichte_box, einkauf_kinder_an=einkauf_kinder_an)
N.STICHWORTE["/einstellungen/rechte"] = (N.STICHWORTE.get("/einstellungen/rechte", "") +
                                         " einkauf einkaufsliste gerichte übernehmen schicken").strip()


@A.app.route("/einkauf/gerichte", methods=["POST"])
@login_required
def einkauf_gerichte():
    """Angehakte Gerichte der gewählten Woche mit ihren Zutaten auf die Einkaufsliste (jedes Gericht nur einmal)."""
    if not A.einkauf_darf_steuern():
        abort(403)
    woche = _woche_aus(request.form.get("woche", ""))
    zurueck = redirect("/einkauf" + ("?woche=naechste" if woche == "naechste" else ""))
    von, bis = wochen_grenzen(woche)
    geplant = {g["rezept_id"]: g for g in geplante_gerichte(von, bis) if g["rezept_id"]}
    rids = []
    for r in request.form.getlist("rid"):
        if r.isdigit() and int(r) in geplant and int(r) not in rids:   # nur Gerichte dieser Woche, jedes einmal
            rids.append(int(r))
    if not rids:
        flash("Bitte mindestens ein Gericht mit Zutaten anhaken.")
        return zurueck
    con = db.verbindung()
    try:
        drauf = _offene_quellen(con)
        rezepte = {z["id"]: z for z in con.execute(f"SELECT id, titel, zutaten FROM rezepte WHERE id IN ({','.join('?' * len(rids))})",
                                                    rids).fetchall()}
    finally:
        con.close()
    neu, doppelt, leer, anzahl = [], [], [], 0
    for rid in rids:
        r = rezepte.get(rid)
        if not r:
            continue
        if r["titel"] in drauf:
            doppelt.append(r["titel"])
            continue
        teile = _zutaten(r["zutaten"])
        if not teile:
            leer.append(r["titel"])
            continue
        anzahl += A.einkauf_hinzufuegen(teile, r["titel"])
        neu.append(r["titel"])
    meldung = []
    if neu:
        meldung.append(f"🛒 {anzahl} Zutaten aus {len(neu)} {'Gericht' if len(neu) == 1 else 'Gerichten'} übernommen.")
        try:
            A.protokoll("hat Gerichte auf die Einkaufsliste übernommen", None, ", ".join(neu)[:200], None, f"{anzahl} Sachen")
        except Exception:
            pass
    if doppelt:
        meldung.append("Schon drauf: " + ", ".join(doppelt) + ".")
    if leer:
        meldung.append("Keine Zutaten hinterlegt: " + ", ".join(leer) + ".")
    flash(" ".join(meldung))
    return zurueck


@A.app.route("/einkauf/kinder-recht", methods=["POST"])
@login_required
def einkauf_kinder_recht():
    """Eltern-Schalter: Kinder dürfen Gerichte übernehmen und die Einkaufsliste schicken (Standard: nein)."""
    if not current_user.ist_eltern:
        abort(403)
    an = request.form.get("an") == "1"
    A.einst_setzen({A.EINKAUF_KINDER_SCHALTER: "1" if an else "0"})
    try:
        A.protokoll("hat Einkauf für Kinder " + ("erlaubt" if an else "gesperrt"), None, "Einkaufsliste")
    except Exception:
        pass
    flash("Gespeichert: Kinder dürfen Gerichte übernehmen und die Liste schicken." if an
          else "Gespeichert: Nur Eltern übernehmen Gerichte und schicken die Liste.")
    return redirect("/einstellungen/rechte#einkaufRecht")

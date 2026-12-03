"""
bereich_schoner_termin.py – 🕐 Uhr + nächster Termin über der Diashow (29.11.2026; Recherche „andere Kalender“, Platz 13 –
Kritik an Skylight: „im Foto-Modus sieht man nicht, was als Nächstes ansteht“).

Über der Uhr des Bildschirmschoners steht ein kleiner Kasten „Als Nächstes“ mit den nächsten zwei Terminen (heute und morgen,
ohne ganztägige, Hausaufgaben und Müll): „🏊 Schwimmen · in 25 Min.“. Die Seite holt /schoner/naechste.json alle 5 Minuten,
die Restzeit zählt sie jede Minute selbst weiter. Schalter: Module & Bereiche → „Nächster Termin im Bildschirmschoner“.
"""
from datetime import datetime as _dt
from datetime import timedelta as _td

import app as A
import db
import kern_termine as KT  # D3: Termine eines Zeitraums nur hier lesen
from flask import jsonify, request
from flask_login import current_user


def naechste_termine(jetzt=None, anzahl=2):
    jetzt = jetzt or _dt.now()
    heute = jetzt.date()
    bis = heute + _td(days=1)
    con = db.verbindung()
    try:
        namen = {z["id"]: dict(z) for z in con.execute("SELECT id, name, emoji, farbe FROM personen")}
        # D3 (29.11.2026): Termine kommen aus kern_termine (Serienregel an einer Stelle); Person wie bisher = person_id
        # des Termins bzw. die Person des eingebundenen Kalenders (nicht termin_personen).
        liste = [(z["start"].replace("T", " ")[:16], z["titel"],
                  z["person_id"] if z["art"] == "t" else (z["personen"][0] if z["personen"] else None))
                 for z in KT.termine_zeitraum(heute, bis, con=con, nur_mit_uhrzeit=True, ohne_muell=True, ohne_ha_hinweis=True)]
    finally:
        con.close()
    raus = []
    for start, titel, pid in sorted(liste):
        try:
            b = _dt.fromisoformat(start)
        except ValueError:
            continue
        if b < jetzt - _td(minutes=5) or start[11:16] == "00:00":
            continue
        p = namen.get(pid, {})
        raus.append({"titel": titel, "beginn": b.isoformat(timespec="minutes"), "uhr": b.strftime("%H:%M"),
                     "morgen": b.date() > heute, "emoji": p.get("emoji") or "👨‍👩‍👧‍👦", "farbe": p.get("farbe") or "#bbb"})
        if len(raus) >= anzahl:
            break
    return raus


@A.app.route("/schoner/naechste.json")
def schoner_naechste():
    if request.remote_addr not in ("127.0.0.1", "::1") and not getattr(current_user, "is_authenticated", False):
        return jsonify({"liste": []}), 403
    try:
        from neu_funktionen import bereich_an
        if not bereich_an("schoner_termin"):
            return jsonify({"liste": [], "aus": True})
    except Exception:
        pass
    return jsonify({"liste": naechste_termine()})


# Schalter unter „Module & Bereiche“: steht seit G1a (29.11.2026) in module_liste.py

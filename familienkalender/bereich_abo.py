"""
bereich_abo.py – 📲 Kalender-Abo: unsere Termine im normalen Handy-Kalender (29.11.2026; Recherche „andere Kalender“, Platz 7).

WAS:   Je Person ein geheimer Link …/abo/<schlüssel>.ics (ihre Termine + Familien-Termine + ihre eingebundenen Kalender) und einer
       für die ganze Familie. Das Handy (iPhone: „Abonnierter Kalender“, Android: App ICSx⁵) oder Home Assistant holt ihn regelmäßig.
       Nur lesen – geändert wird weiter im Familienkalender. Zeitraum: 30 Tage zurück bis 1 Jahr voraus, Serien ausgerechnet.
GRENZE: Der Kalender steht nur im Heimnetz → das Handy holt Neues nur im WLAN zu Hause (unterwegs bleibt der letzte Stand).
SICHER: Der Schlüssel ist zufällig (kein Login nötig, wie bei allen Kalender-Abos). „Neuer Schlüssel“ macht alte Links ungültig.
SEITE: /abo – jeder sieht seinen Link (+ QR-Code), Eltern alle und den Familien-Link.
"""
import secrets as _secrets
from datetime import date as _date
from datetime import datetime as _dt
from datetime import timedelta as _td

import app as A
import db
import kern_termine as KT  # D3: Termine eines Zeitraums nur hier lesen
from flask import Response, abort, render_template, request
from flask import redirect as _redirect
from flask_login import current_user, login_required

ZURUECK, VORAUS = 30, 365


def _schluessel(con, wer, neu=False):
    """Geheimer Schlüssel für 'familie' oder eine Personen-ID (wird beim ersten Mal angelegt)."""
    k = f"abo_schluessel_{wer}"
    z = con.execute("SELECT wert FROM einstellungen WHERE schluessel = ?", (k,)).fetchone()
    if z and z[0] and not neu:
        return z[0]
    w = _secrets.token_urlsafe(18)
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", (k, w))
    con.commit()
    return w


def _wer_zu(con, schluessel):
    for z in con.execute("SELECT schluessel, wert FROM einstellungen WHERE schluessel LIKE 'abo\\_schluessel\\_%' ESCAPE '\\'"):
        if z["wert"] and _secrets.compare_digest(z["wert"], schluessel):
            return z["schluessel"][len("abo_schluessel_"):]
    return None


def _esc(t):
    return (t or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r", "").replace("\n", "\\n")


def _zeile(k, v):
    """iCal-Zeile mit Umbruch nach 73 Zeichen (Pflicht im Format)."""
    s = f"{k}:{v}"
    teile = []
    while len(s.encode("utf-8")) > 73:
        n = 73
        while len(s[:n].encode("utf-8")) > 73:
            n -= 1
        teile.append(s[:n])
        s = " " + s[n:]
    teile.append(s)
    return "\r\n".join(teile)


def _zeit(s, ganz, ende=False):
    s = (s or "").replace("T", " ")
    if ganz:
        d = _date.fromisoformat(s[:10]) + (_td(days=1) if ende else _td())
        return ";VALUE=DATE", d.strftime("%Y%m%d")
    return ";TZID=Europe/Berlin", _dt.fromisoformat(s[:16]).strftime("%Y%m%dT%H%M00")


def ereignisse(wer):
    """Termine für 'familie' oder eine Personen-ID: [{uid, titel, start, ende, ganz, ort, text}]."""
    heute = _date.today()
    von, bis = heute - _td(days=ZURUECK), heute + _td(days=VORAUS)
    pid = None if wer == "familie" else int(wer)
    # D3 (29.11.2026): gelesen wird über kern_termine (Serienregel an einer Stelle). Person: ihre Termine + Familien-Termine
    # + ihre und die gemeinsamen eingebundenen Kalender. Müll bleibt drin (das Abo exportiert alles). Ende/UID wie bisher.
    liste = KT.termine_zeitraum(von, bis, person=pid, mit_original=True)
    liste.sort(key=lambda z: (z["art"] != "t", z["id"], z["datum"]))   # Reihenfolge wie bisher: eigene je Termin, dann eingebundene
    raus = []
    for z in liste:
        if z["art"] == "t":
            st, en = z["start_original"] or "", z["ende_original"] or ""
            if len(en) >= 16 and len(st) >= 16:
                dauer = _dt.fromisoformat(en[:16].replace("T", " ")) - _dt.fromisoformat(st[:16].replace("T", " "))
            else:
                dauer = _td()
            s = z["start"][:16]
            e = (_dt.fromisoformat(s.replace("T", " ")) + dauer).strftime("%Y-%m-%d %H:%M") if len(s) >= 16 else s
            raus.append({"uid": f"t{z['id']}-{z['datum']}", "titel": z["titel"], "start": s, "ende": e,
                         "ganz": bool(z["ganztaegig"]), "ort": z.get("ort", ""), "text": z["beschreibung"] or ""})
        else:
            raus.append({"uid": f"e{z['quelle_id']}-{z['start']}-{abs(hash(z['titel'])) % 10**8}", "titel": z["titel"], "start": z["start"],
                         "ende": z["ende"], "ganz": bool(z["ganztaegig"]), "ort": z["ort"] or "", "text": z["beschreibung"] or ""})
    return raus


def ics_text(wer, name):
    jetzt = _dt.utcnow().strftime("%Y%m%dT%H%M%SZ")
    z = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Familienkalender//Abo//DE", "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
         _zeile("X-WR-CALNAME", _esc(name)), "X-WR-TIMEZONE:Europe/Berlin", "REFRESH-INTERVAL;VALUE=DURATION:PT30M",
         "X-PUBLISHED-TTL:PT30M",
         "BEGIN:VTIMEZONE", "TZID:Europe/Berlin",
         "BEGIN:DAYLIGHT", "TZOFFSETFROM:+0100", "TZOFFSETTO:+0200", "TZNAME:MESZ", "DTSTART:19700329T020000",
         "RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=-1SU", "END:DAYLIGHT",
         "BEGIN:STANDARD", "TZOFFSETFROM:+0200", "TZOFFSETTO:+0100", "TZNAME:MEZ", "DTSTART:19701025T030000",
         "RRULE:FREQ=YEARLY;BYMONTH=10;BYDAY=-1SU", "END:STANDARD", "END:VTIMEZONE"]
    for e in ereignisse(wer):
        try:
            a, av = _zeit(e["start"], e["ganz"])
            en = (e["ende"] or e["start"]).replace("T", " ")
            if e["ganz"] and en[:10] > e["start"][:10] and en[11:16] in ("", "00:00"):
                b, bv = ";VALUE=DATE", en[:10].replace("-", "")   # Ende steht schon als „Tag danach“ drin
            else:
                b, bv = _zeit(en, e["ganz"], ende=True)
        except ValueError:
            continue
        z += ["BEGIN:VEVENT", _zeile("UID", _esc(e["uid"]) + "@familienkalender"), "DTSTAMP:" + jetzt,
              f"DTSTART{a}:{av}", f"DTEND{b}:{bv}", _zeile("SUMMARY", _esc(e["titel"]))]
        if e["ort"]:
            z.append(_zeile("LOCATION", _esc(e["ort"])))
        if e["text"]:
            z.append(_zeile("DESCRIPTION", _esc(e["text"][:1000])))
        z.append("END:VEVENT")
    z.append("END:VCALENDAR")
    return "\r\n".join(z) + "\r\n"


@A.app.route("/abo/<schluessel>.ics")
def abo_datei(schluessel):
    con = db.verbindung()
    try:
        wer = _wer_zu(con, schluessel)
        if not wer:
            abort(404)
        if wer == "familie":
            name = "Familienkalender"
        else:
            p = con.execute("SELECT name FROM personen WHERE id = ? AND coalesce(archiviert,0) = 0", (int(wer),)).fetchone()
            if not p:
                abort(404)
            name = f"Familienkalender – {p['name'].split(' ')[0]}"
    finally:
        con.close()
    return Response(ics_text(wer, name), mimetype="text/calendar",
                    headers={"Content-Disposition": "inline; filename=familienkalender.ics", "Cache-Control": "no-cache"})


@A.app.route("/abo", methods=["GET", "POST"])
@login_required
def abo_seite():
    import segno
    from bereich_anmeldung import _qr_basis
    con = db.verbindung()
    try:
        if request.method == "POST":
            wer = request.form.get("neu", "")
            if wer == "familie" and not current_user.ist_eltern:
                abort(403)
            if wer != "familie" and (not wer.isdigit() or (not current_user.ist_eltern and int(wer) != current_user.id)):
                abort(403)
            _schluessel(con, wer, neu=True)
            from flask import flash
            flash("🔑 Neuer Schlüssel – der alte Link geht nicht mehr. Im Handy den neuen Link eintragen.")
            return _redirect("/abo")
        leute = [dict(z) for z in con.execute("SELECT id, name, emoji, farbe FROM personen WHERE coalesce(archiviert,0) = 0 "
                                               "ORDER BY rolle, name")]
        if not current_user.ist_eltern:
            leute = [p for p in leute if p["id"] == current_user.id]
        basis = _qr_basis()
        links = []
        for p in ([{"id": "familie", "name": "Ganze Familie", "emoji": "👨‍👩‍👧‍👦", "farbe": "#888"}] if current_user.ist_eltern else []) + leute:
            url = f"{basis}/abo/{_schluessel(con, str(p['id']))}.ics"
            links.append({**p, "url": url, "webcal": "webcal://" + url.split("://", 1)[1],
                          "qr": segno.make(url, error="m").svg_inline(scale=4, border=2, dark="#111", light="#fff")})
    finally:
        con.close()
    return render_template("neu_abo.html", abo_links=links)


try:   # Kurztext + Suchwörter; Ort/Name im Menü: menue.py (C2)
    from neu_funktionen import STICHWORTE as _ST
    A.EINST_TEXTE["/abo"] = "Die Termine im normalen Handy-Kalender (iPhone/Android) oder in Home Assistant anzeigen – per Abo-Link."
    _ST["/abo"] = "abo abonnieren ical ics webcal handy iphone android kalender app google apple home assistant link export"
except Exception as _x:   # noqa: BLE001
    print("Abo: Kurztext fehlgeschlagen:", _x)

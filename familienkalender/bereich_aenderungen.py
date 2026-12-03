"""
bereich_aenderungen.py – 🔔 Änderungs-Hinweis an der Wand + Verlauf (29.11.2026; Recherche „andere Kalender“, Platz 4,
Vorbilder Cozi/TimeTree/FamilyWall: „Papa hat Training auf 17 Uhr verschoben“).

WIE:   Die Datenbank selbst schreibt jede echte Termin-Änderung mit (Trigger auf der Tabelle termine: neu, verschoben,
       geändert, gelöscht – nur wenn sich Titel, Zeit, Person oder „ganztägig“ wirklich ändern). So fällt kein Weg durch
       (Formular, Verschieben, Kopieren, Serien …). Wer es war, trägt der Kalender direkt nach der Anfrage nach.
WAND:  Oben in der Wochenansicht schwebt ein kleiner Hinweis mit der neuesten Änderung der letzten 24 Stunden
       („🔁 Papa hat „Training“ verschoben: Mi 17:00 → Do 18:00“). Antippen → Verlauf, ✕ → ausblenden (merkt sich der Browser).
SEITE: /verlauf – die letzten 100 Änderungen, nach Tagen. Schalter: Familie & Zugang → Module & Bereiche → „Änderungs-Hinweis“.
"""
from datetime import datetime as _dt
from datetime import timedelta as _td

import app as A
import db
from flask import g, render_template, request
from flask_login import current_user, login_required

TAGE = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
SPALTEN = "titel, start, ende, person_id, ganztaegig"


def einrichten(con):
    con.execute("CREATE TABLE IF NOT EXISTS termin_aenderungen (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "zeit TEXT NOT NULL DEFAULT (datetime('now','localtime')), termin_id INTEGER, wer INTEGER, art TEXT NOT NULL, "
                "titel TEXT, alt_start TEXT, neu_start TEXT, alt_person INTEGER, neu_person INTEGER, ganztaegig INTEGER)")
    con.execute("CREATE TRIGGER IF NOT EXISTS aend_neu AFTER INSERT ON termine BEGIN "
                "INSERT INTO termin_aenderungen (termin_id, art, titel, neu_start, neu_person, ganztaegig) "
                "VALUES (new.id, 'neu', new.titel, new.start, new.person_id, new.ganztaegig); END")
    con.execute("CREATE TRIGGER IF NOT EXISTS aend_aendern AFTER UPDATE OF " + SPALTEN + " ON termine "
                "WHEN old.titel IS NOT new.titel OR old.start IS NOT new.start OR old.ende IS NOT new.ende "
                "OR old.person_id IS NOT new.person_id OR old.ganztaegig IS NOT new.ganztaegig BEGIN "
                "INSERT INTO termin_aenderungen (termin_id, art, titel, alt_start, neu_start, alt_person, neu_person, ganztaegig) "
                "VALUES (new.id, CASE WHEN old.start IS NOT new.start THEN 'verschoben' ELSE 'geaendert' END, new.titel, "
                "old.start, new.start, old.person_id, new.person_id, new.ganztaegig); END")
    con.execute("CREATE TRIGGER IF NOT EXISTS aend_loeschen AFTER DELETE ON termine BEGIN "
                "INSERT INTO termin_aenderungen (termin_id, art, titel, alt_start, alt_person, ganztaegig) "
                "VALUES (old.id, 'geloescht', old.titel, old.start, old.person_id, old.ganztaegig); END")
    # alte Einträge (älter als 60 Tage) wegräumen
    con.execute("DELETE FROM termin_aenderungen WHERE zeit < datetime('now','localtime','-60 days')")


try:
    _c = db.verbindung()
    einrichten(_c)
    _c.commit()
    _c.close()
except Exception as _x:   # noqa: BLE001
    print("Änderungs-Hinweis: Einrichten fehlgeschlagen:", _x)


# ------------------------------------------------------------------ wer war es? (nach jeder Schreib-Anfrage nachtragen)
@A.app.before_request
def _aend_merken():
    if request.method in ("POST", "PUT", "DELETE", "PATCH"):
        try:
            con = db.verbindung()
            g._aend_max = con.execute("SELECT COALESCE(MAX(id), 0) FROM termin_aenderungen").fetchone()[0]
            con.close()
        except Exception:
            g._aend_max = None


@A.app.after_request
def _aend_wer(antwort):
    m = getattr(g, "_aend_max", None)
    if m is not None and getattr(current_user, "is_authenticated", False):
        try:
            con = db.verbindung()
            con.execute("UPDATE termin_aenderungen SET wer = ? WHERE id > ? AND wer IS NULL", (current_user.id, m))
            con.commit()
            con.close()
        except Exception:
            pass
    return antwort


# ------------------------------------------------------------------ Texte
def _zeit(s, ganz):
    """'2026-12-03 17:00' → 'Mi 03.12. 17:00' (ganztägig ohne Uhrzeit)."""
    if not s:
        return ""
    try:
        d = _dt.fromisoformat(s[:16].replace("T", " ")) if len(s) >= 16 else _dt.fromisoformat(s[:10])
    except ValueError:
        return s
    t = f"{TAGE[d.weekday()]} {d:%d.%m.}"
    return t if ganz or len(s) < 16 or s[11:16] == "00:00" else f"{t} {d:%H:%M}"


def _text(z, namen):
    wer = namen.get(z["wer"], {}).get("name") or "Jemand"
    t = "„" + (z["titel"] or "Termin") + "“"
    ganz = bool(z["ganztaegig"])
    if z["art"] == "neu":
        return "🆕", f"{wer} hat {t} eingetragen: {_zeit(z['neu_start'], ganz)}"
    if z["art"] == "geloescht":
        return "🗑", f"{wer} hat {t} ({_zeit(z['alt_start'], ganz)}) gelöscht"
    if z["art"] == "verschoben":
        a, n = _zeit(z["alt_start"], ganz), _zeit(z["neu_start"], ganz)
        if a[:9] == n[:9] and len(n) > 9:   # gleicher Tag → nur die Uhrzeit nennen
            return "🔁", f"{wer} hat {t} auf {n[10:]} Uhr verschoben ({a[:9]}, vorher {a[10:] or 'ganztägig'})"
        return "🔁", f"{wer} hat {t} verschoben: {a} → {n}"
    if z["alt_person"] != z["neu_person"]:
        fuer = namen.get(z["neu_person"], {}).get("name") or "die Familie"
        return "✏️", f"{wer} hat {t} jetzt für {fuer} eingetragen ({_zeit(z['neu_start'], ganz)})"
    return "✏️", f"{wer} hat {t} geändert ({_zeit(z['neu_start'], ganz)})"


def _namen(con):
    return {z["id"]: dict(z) for z in con.execute("SELECT id, name, emoji, farbe FROM personen")}


def aenderungen(grenze=100, seit_stunden=None, ab_heute=False):
    """Neueste zuerst: [{id, zeit, symbol, text, wer_farbe}] – Hilfsfunktion für Wand und Verlauf."""
    con = db.verbindung()
    try:
        einrichten(con)
        sql = "SELECT * FROM termin_aenderungen WHERE 1 = 1"
        par = []
        if seit_stunden:
            sql += " AND zeit >= ?"
            par.append((_dt.now() - _td(hours=seit_stunden)).strftime("%Y-%m-%d %H:%M:%S"))
        if ab_heute:   # an der Wand nur Termine, die noch kommen (vorbei = egal)
            sql += " AND substr(COALESCE(neu_start, alt_start), 1, 10) >= ?"
            par.append(_dt.now().strftime("%Y-%m-%d"))
        rows = con.execute(sql + " ORDER BY id DESC LIMIT ?", par + [grenze]).fetchall()
        namen = _namen(con)
    finally:
        con.close()
    raus = []
    for z in rows:
        sym, txt = _text(z, namen)
        raus.append({"id": z["id"], "zeit": z["zeit"], "symbol": sym, "text": txt, "art": z["art"],
                     "farbe": namen.get(z["wer"], {}).get("farbe") or "#888"})
    return raus


def aenderungs_hinweis():
    """Für die Wochenansicht: {neueste, anzahl} der letzten 24 Stunden – oder None (nichts / ausgeschaltet)."""
    try:
        from neu_funktionen import bereich_an
        if not bereich_an("aenderungs_hinweis"):
            return None
        a = aenderungen(grenze=20, seit_stunden=24, ab_heute=True)
    except Exception:
        return None
    return {"neueste": a[0], "anzahl": len(a), "ids": [x["id"] for x in a]} if a else None


@A.app.route("/verlauf")
@login_required
def verlauf_seite():
    tage = []
    for e in aenderungen(100):
        tag = e["zeit"][:10]
        if not tage or tage[-1]["tag"] != tag:
            d = _dt.fromisoformat(tag)
            tage.append({"tag": tag, "titel": f"{['Montag', 'Dienstag', 'Mittwoch', 'Donnerstag', 'Freitag', 'Samstag', 'Sonntag'][d.weekday()]}, {d:%d.%m.%Y}", "liste": []})
        tage[-1]["liste"].append(e)
    return render_template("neu_verlauf.html", tage=tage)


A.app.jinja_env.globals.update(aenderungs_hinweis=aenderungs_hinweis)

try:   # Schalter „Änderungs-Hinweis“: module_liste.py (G1a); Ort im Menü: menue.py
    import neu_funktionen as _N
    A.EINST_TEXTE["/verlauf"] = "Wer hat welchen Termin eingetragen, verschoben oder gelöscht – die letzten 100 Änderungen."
    _N.STICHWORTE["/verlauf"] = "verlauf änderung aenderung geändert verschoben gelöscht neu hinweis glocke wer hat termin"
except Exception as _x:   # noqa: BLE001
    print("Änderungs-Hinweis: Einrichtung fehlgeschlagen:", _x)

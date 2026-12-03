"""Bereich muell – aus neu_funktionen.py herausgelöst am 26.11.2026 (Neuordnung).

Wird am Ende von neu_funktionen.py geladen; Importe rechnet werkzeuge/bereich_verschieben.py aus.
"""

# --- Importe aus anderen Teilen (automatisch, werkzeuge/bereich_verschieben.py) ---
import app as A
import db
import json as _json
import re as _re
import secrets
from bereich_nachrichten import (_nachrichten_tabelle)  # noqa: E501
from datetime import date as _date
from datetime import datetime as _datetime
from datetime import timedelta as _timedelta
from flask import abort
from flask import flash as _flash
from flask import redirect as _redirect
from flask import render_template
from flask import request
from flask_login import current_user
from flask_login import login_required
from neu_funktionen import (_nur_eltern, _personen_liste)  # noqa: E501
# --- Ende der automatischen Importe ---

TONNEN_PUNKTE = {"", "⚫", "🟤", "🔵", "🟡", "🟢", "🔴", "🟠", "🟣", "⚪", "🗑️", "🗑"}   # diese zeigen eine Tonne


def _tonne_gesicht(f):
    """Gesicht je Farbe wie auf der Vorlage: grau lächelt, gelb grinst, blau lacht, grün staunt, braun mit Bäckchen."""
    r, g, b = (int(f[i:i + 2], 16) for i in (1, 3, 5))
    hoch, tief = max(r, g, b), min(r, g, b)
    if hoch - tief < 40:
        return "grau"
    if r >= g and r >= b:
        return "gelb" if g > 150 else ("braun" if g < 140 and b < 110 and hoch < 210 else "rot")
    if g >= r and g >= b:
        return "gelb" if r > 180 else "gruen"
    return "blau"


def tonne_bild(farbe, groesse="1.15em"):
    """Kleine Comic-Mülltonne (Umriss, Deckel, Räder, Gesicht) in der Farbe der Tonne – nach der Vorlage des Nutzers."""
    from markupsafe import Markup
    f = farbe if _re.fullmatch(r"#[0-9a-fA-F]{6}", farbe or "") else "#78909c"
    k = "#222"
    augen = f'<circle cx="9.5" cy="11.6" r=".8" fill="{k}"/><circle cx="14.5" cy="11.6" r=".8" fill="{k}"/>'
    lacheln = f'<path d="M9.3 14.2Q12 16.8 14.7 14.2" fill="none" stroke="{k}" stroke-width=".9" stroke-linecap="round"/>'
    art = _tonne_gesicht(f)
    if art == "gelb":      # breites Grinsen
        gesicht = augen + f'<path d="M8.9 13.6Q12 17.6 15.1 13.6" fill="none" stroke="{k}" stroke-width="1" stroke-linecap="round"/>'
    elif art == "blau":    # lacht mit offenem Mund
        gesicht = (f'<path d="M8.7 11.9Q9.5 10.9 10.3 11.9M13.7 11.9Q14.5 10.9 15.3 11.9" fill="none" stroke="{k}" '
                   f'stroke-width=".85" stroke-linecap="round"/><path d="M9.4 13.6H14.6Q14.4 16.9 12 16.9Q9.6 16.9 9.4 13.6Z" '
                   f'fill="{k}"/><path d="M10.8 16.2Q12 15.2 13.2 16.2Q12.6 16.9 12 16.9Q11.4 16.9 10.8 16.2Z" fill="#e57373"/>')
    elif art == "gruen":   # staunt
        gesicht = augen + f'<ellipse cx="12" cy="15.2" rx="1.3" ry="1.6" fill="{k}"/>'
    elif art == "braun":   # lächelt mit roten Bäckchen
        gesicht = (augen + lacheln + '<ellipse cx="7.9" cy="13.6" rx="1.1" ry=".7" fill="rgba(255,120,140,.75)"/>'
                   '<ellipse cx="16.1" cy="13.6" rx="1.1" ry=".7" fill="rgba(255,120,140,.75)"/>')
    else:
        gesicht = augen + lacheln
    return Markup(
        f'<svg class="tonne-bild" viewBox="0 0 24 24" width="{groesse}" height="{groesse}" aria-hidden="true" '
        f'style="vertical-align:-0.2em; flex:0 0 auto; --tv:-{sum(map(ord, f)) % 37 / 10:.1f}s;">'
        f'<circle cx="6.3" cy="20.6" r="1.9" fill="#3a3a3a" stroke="{k}" stroke-width=".7"/>'
        f'<circle cx="17.7" cy="20.6" r="1.9" fill="#3a3a3a" stroke="{k}" stroke-width=".7"/>'
        f'<path data-f d="M4.7 6.3H19.3L18.2 19.4Q18.1 20.4 17.1 20.4H6.9Q5.9 20.4 5.8 19.4Z" fill="{f}" '
        f'stroke="{k}" stroke-width=".95" stroke-linejoin="round"/>'
        f'<rect data-f x="9" y="1.5" width="6" height="1.8" rx=".9" fill="{f}" stroke="{k}" stroke-width=".85"/>'
        f'<rect data-f x="2.9" y="2.9" width="18.2" height="3.5" rx="1.3" fill="{f}" stroke="{k}" stroke-width=".95"/>'
        f'<rect x="3.9" y="3.5" width="16.2" height=".7" rx=".35" fill="rgba(255,255,255,.35)"/>'
        f'{gesicht}</svg>')


def _tonnen_farben():
    """Name der Tonne -> Farbe (einmal je Seitenaufruf gelesen)."""
    from flask import g, has_request_context
    if has_request_context() and hasattr(g, "_tonnen_farben"):
        return g._tonnen_farben
    try:
        con = db.verbindung()
        f = {z["tonne"]: z["farbe"] for z in con.execute("SELECT tonne, farbe FROM muell_tonnen")}
        con.close()
    except Exception:
        f = {}
    if has_request_context():
        g._tonnen_farben = f
    return f


def muell_titel(titel):
    """Aufgaben-Titel „🗑️ Biotonne rausstellen“ -> Comic-Tonne in Tonnenfarbe + „Biotonne rausstellen“."""
    from markupsafe import Markup, escape
    t = str(titel or "")
    m = _re.match(r"^\U0001F5D1\uFE0F?\s*(.+?) rausstellen$", t)
    farbe = _tonnen_farben().get(m.group(1)) if m else None
    if not farbe:
        return escape(t)
    return tonne_bild(farbe, "1.6em") + Markup(" ") + escape(f"{m.group(1)} rausstellen")


def tonnen_bilder():
    """Für das Aufgaben-Fenster (JavaScript): Name der Tonne -> fertiges Bild."""
    return {name: str(tonne_bild(f, "1.6em")) for name, f in _tonnen_farben().items()}


A.app.jinja_env.filters["muell_titel"] = muell_titel


def tonne_zeichen(titel, nicht_raus=False):
    """22.11.2026 (Wunsch „bei den Tonnen ein abgehakt- oder ✕-Zeichen sehen“): erledigte Tonne in der Tages-Kachel –
    Comic-Tonne + Name + grünes ✓ (rausgestellt) bzw. rotes ✕ (bewusst nicht rausgestellt)."""
    from markupsafe import Markup, escape
    t = str(titel or "")
    m = _re.match(r"^🗑️?\s*(.+?) rausstellen$", t)
    name = m.group(1) if m else t
    farbe = _tonnen_farben().get(name) if m else None
    bild = tonne_bild(farbe, "1.4em") if farbe else Markup("🗑️")
    zeichen = Markup('<b class="tz-nein">✕</b>') if nicht_raus else Markup('<b class="tz-ok">✓</b>')
    titel_text = "bewusst nicht rausgestellt" if nicht_raus else "rausgestellt"
    return Markup('<span class="tonnen-zeichen" title="') + escape(f"{name}: {titel_text}") + Markup('">') + bild +         Markup(" ") + escape(name) + Markup(" ") + zeichen + Markup("</span>")


A.app.jinja_env.filters["tonne_zeichen"] = tonne_zeichen
A.app.jinja_env.globals.update(tonnen_bilder=tonnen_bilder)


def tonne_symbol(emoji, farbe, groesse="1.15em"):
    """Für Seiten: farbige Tonne – außer jemand hat ein eigenes Emoji gewählt (z. B. 🛋️ für Sperrmüll)."""
    from markupsafe import escape
    return tonne_bild(farbe, groesse) if (emoji or "").strip() in TONNEN_PUNKTE else escape(emoji)


def tonne_text(emoji):
    """Für Text (Nachricht, Aufgabe): dort geht kein Bild – Punkte werden zu 🗑️."""
    return "🗑️" if (emoji or "").strip() in TONNEN_PUNKTE else emoji


A.app.jinja_env.globals.update(tonne_bild=tonne_bild, tonne_symbol=tonne_symbol)


TONNEN_FARBEN = [("Restmüll", "#5f6b73", "#7a7f85"), ("Biotonne", "#8d6e63", "#9c5a32"),
                 # 23.11.2026 (Wunsch „Papiertonne bitte in blau“): grün → blau (vorher umgekehrt)
                 ("Papiertonne", "#2e8b57", "#1e88e5"), ("Gelbe Tonne", "#fbc02d", "#f6b800")]
try:   # Wunsch 15.11.: Farben wie bei euren Tonnen – eigene Änderungen bleiben unberührt
    _c = db.verbindung()
    for _name, _alt, _neu in TONNEN_FARBEN:
        _c.execute("UPDATE muell_tonnen SET farbe = ? WHERE tonne = ? AND lower(farbe) = ?", (_neu, _name, _alt))
    _c.commit()
    _c.close()
except Exception:
    pass


def muell_tonnen(con):
    """Alle Tonnen mit zuständiger Person (falls zugewiesen)."""
    try:
        return [dict(z) for z in con.execute(
            "SELECT t.*, p.name AS pname, p.emoji AS pemoji FROM muell_tonnen t "
            "LEFT JOIN personen p ON p.id = t.person_id ORDER BY t.reihenfolge, t.id")]
    except Exception:
        return []


def muell_tonne_fuer(titel, liste):
    """Welche Tonne ist gemeint? Erkennt sie an Wörtern im Titel („Gelber Sack“ → Gelbe Tonne)."""
    klein = (titel or "").lower()
    for e in liste:
        if any(m.strip() and m.strip() in klein for m in (e["muster"] or "").split("|")):
            return e
    return None


def muell_aufbereiten(con, liste):
    """Für den Kalender: Müll-Termine zeigen Emoji + Tonnenname, Tonnenfarbe und wer zuständig ist."""
    try:
        muell = {z[0] for z in con.execute("SELECT id FROM kalender_quellen WHERE art = 'muell'")}
    except Exception:
        return liste
    if not muell:
        return liste
    tonnen = muell_tonnen(con)
    aus = muell_ausgeblendet()
    als_aufgabe = A._einst_wert("muell_aufgabe") != "0"
    neu, gesehen = [], set()
    for e in liste:
        e = dict(e)
        if e.get("quelle_id") in muell:
            if (e["titel"] or "").strip().lower() in aus:
                continue                                   # Abfuhrart ausgeblendet (Müll-Seite)
            tn = muell_tonne_fuer(e["titel"], tonnen)
            if tn and tn.get("person_id") and als_aufgabe:
                continue                                   # steht als Aufgabe „… rausstellen“ am Vorabend im Kalender
            schl = (e["start"][:10], tn["tonne"] if tn else e["titel"])
            if schl in gesehen:
                continue                                   # z. B. „Gelbe Tonne“ + „Gelber Sack“ am selben Tag: einmal zeigen
            gesehen.add(schl)
            e.update(ganztaegig=1, start=e["start"][:10] + "T00:00", ende=e["start"][:10] + "T23:59")   # Abfuhr: ganzer Tag
            if tn:
                if (tn["emoji"] or "").strip() in TONNEN_PUNKTE:   # kleine Tonne in Tonnenfarbe vor dem Namen
                    e.update(titel=tn["tonne"], tonne_farbe=tn["farbe"])
                else:
                    e.update(titel=f"{tn['emoji']} {tn['tonne']}")
                e.update(pfarbe=tn["farbe"], pname=tn["pname"], pemoji=tn["pemoji"])
            else:
                e["titel"] = "🗑️ " + e["titel"]
            e["muell"] = True
        neu.append(e)
    return neu


def muell_naechste(con, tage=14, ab=None):
    """Kommende Abfuhren (je Tag und Tonne nur einmal)."""
    ab = ab or _date.today()
    tonnen = muell_tonnen(con)
    aus, gesehen = [], set()
    try:
        zeilen = con.execute(
            "SELECT e.titel, e.start FROM externe_termine e JOIN kalender_quellen q ON q.id = e.quelle_id "
            "WHERE q.art = 'muell' AND substr(e.start,1,10) BETWEEN ? AND ? ORDER BY e.start",
            (ab.isoformat(), (ab + _timedelta(days=tage)).isoformat())).fetchall()
    except Exception:
        return []
    weg = muell_ausgeblendet()
    for z in zeilen:
        if (z["titel"] or "").strip().lower() in weg:
            continue
        tn = muell_tonne_fuer(z["titel"], tonnen) or {"id": None, "tonne": z["titel"], "emoji": "🗑️",
                                                      "farbe": "#78909c", "person_id": None, "pname": None, "pemoji": None}
        schl = (z["start"][:10], tn["tonne"])
        if schl in gesehen:
            continue
        gesehen.add(schl)
        aus.append({"datum": z["start"][:10], "titel": z["titel"],
                    **{k: tn.get(k) for k in ("id", "tonne", "emoji", "farbe", "person_id", "pname", "pemoji")}})
    return aus


def muell_ausgeblendet():
    """Abfuhrarten (Titel aus dem Abfuhrkalender, klein geschrieben), die nicht angezeigt werden sollen."""
    try:
        return set(_json.loads(A._einst_wert("muell_ausgeblendet") or "[]"))
    except Exception:
        return set()


def muell_einstellungen():
    """Erinnerung am Vorabend: Standard AN um 18:00, zusätzlich Aufgabe für die zuständige Person (Standard AN)."""
    return {"erinnerung": A._einst_wert("muell_erinnerung") != "0",
            "uhrzeit": A._einst_wert("muell_erinnerung_uhrzeit") or "18:00",
            "aufgabe": A._einst_wert("muell_aufgabe") != "0"}


def muell_aufgaben_anlegen(jetzt=None):
    """Am Vorabend ab der eingestellten Uhrzeit erinnern – je Abfuhrtag und Tonne nur einmal (Merker in einstellungen):
    Nachricht an die zuständige Person (ohne Zuständige: an die Eltern), dazu – wenn eingeschaltet – die Aufgabe
    „… rausstellen“ für die zuständige Person. Rückgabe: Namen der Tonnen, an die neu erinnert wurde."""
    jetzt = jetzt or _datetime.now()
    e = muell_einstellungen()
    if not e["erinnerung"] or jetzt.strftime("%H:%M") < e["uhrzeit"]:
        return []
    morgen = jetzt.date() + _timedelta(days=1)
    _nachrichten_tabelle()
    con = db.verbindung()
    neu, an = [], {}
    try:
        eltern = [z[0] for z in con.execute("SELECT id FROM personen WHERE rolle = 'eltern' AND coalesce(archiviert, 0) = 0")]
        for ab in muell_naechste(con, 0, morgen):
            merker = f"muell_aufgabe_{ab['datum']}_{ab['id'] or ab['tonne']}"
            if con.execute("SELECT 1 FROM einstellungen WHERE schluessel = ?", (merker,)).fetchone():
                continue
            con.execute("INSERT INTO einstellungen (schluessel, wert) VALUES (?, '1')", (merker,))
            name = ab["tonne"] if tonne_text(ab["emoji"]) == "🗑️" else f"{ab['emoji']} {ab['tonne']}"
            for pid in ([ab["person_id"]] if ab["person_id"] else eltern):
                an.setdefault(pid, []).append(name)
            neu.append(ab["tonne"])
        for pid, namen in an.items():   # Absender 0 = der Kalender selbst
            con.execute("INSERT INTO test003_nachrichten (von, an, text) VALUES (0, ?, ?)",
                        (pid, f"🗑️ Morgen ist Abfuhr: {' + '.join(namen)} – bitte heute Abend rausstellen."))
        con.execute("DELETE FROM einstellungen WHERE schluessel LIKE 'muell\\_aufgabe\\_%' ESCAPE '\\' AND schluessel < ?",
                    (f"muell_aufgabe_{(jetzt.date() - _timedelta(days=30)).isoformat()}",))
        con.commit()
    finally:
        con.close()
    return neu


def muell_aufgaben_planen(heute=None, tage=14):
    """Für jede Abfuhr der nächsten Tage mit zuständiger Person eine Aufgabe „… rausstellen“ am Vorabend
    (zur Erinnerungs-Uhrzeit). Merker muell_plan_<datum>_<tonne> = Aufgaben-ID. Ändert sich die Zuständige, wandert
    die Aufgabe mit; fällt eine Abfuhr weg (ausgeblendet, entfernt), verschwindet die noch offene Aufgabe.
    Rückgabe: Anzahl neu angelegter Aufgaben."""
    heute = heute or _date.today()
    e = muell_einstellungen()
    con = db.verbindung()
    neu = 0
    try:
        soll = {}
        if e["aufgabe"]:
            for ab in muell_naechste(con, tage, heute):
                if ab["person_id"] and ab["id"]:
                    soll[f"muell_plan_{ab['datum']}_{ab['id']}"] = ab
        ist = {z["schluessel"]: z["wert"] for z in con.execute(
            "SELECT schluessel, wert FROM einstellungen WHERE schluessel LIKE 'muell\\_plan\\_%' ESCAPE '\\' AND schluessel >= ?",
            (f"muell_plan_{heute.isoformat()}",))}
        for merker, aid in ist.items():          # weggefallen -> offene Aufgabe weg
            if merker not in soll:
                con.execute("DELETE FROM aufgaben WHERE id = ? AND erledigt = 0", (aid,))
                con.execute("DELETE FROM einstellungen WHERE schluessel = ?", (merker,))
        for merker, ab in soll.items():
            tag = _date.fromisoformat(ab["datum"])
            faellig = max(tag - _timedelta(days=1), heute).isoformat()
            titel = f"{tonne_text(ab['emoji'])} {ab['tonne']} rausstellen"
            text = f"Am {tag.strftime('%d.%m.')} wird abgeholt: {ab['tonne']}. Bitte am Abend vorher rausstellen."
            aid = ist.get(merker)
            z = con.execute("SELECT id, person_id, erledigt FROM aufgaben WHERE id = ?", (aid,)).fetchone() if aid else None
            if z:
                if not z["erledigt"]:   # Zuständige oder Uhrzeit geändert -> offene Aufgabe zieht mit
                    con.execute("UPDATE aufgaben SET person_id = ?, uhrzeit = ? WHERE id = ?", (ab["person_id"], e["uhrzeit"], z["id"]))
                continue
            aid = con.execute("INSERT INTO aufgaben (titel, beschreibung, person_id, faellig, uhrzeit, punkte, erstellt_am, frei) "
                              "VALUES (?, ?, ?, ?, ?, 1, datetime('now','localtime'), 0)",
                              (titel, text, ab["person_id"], faellig, e["uhrzeit"])).lastrowid
            con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", (merker, str(aid)))
            neu += 1
        con.execute("DELETE FROM einstellungen WHERE schluessel LIKE 'muell\\_plan\\_%' ESCAPE '\\' AND schluessel < ?",
                    (f"muell_plan_{(heute - _timedelta(days=30)).isoformat()}",))
        con.commit()
    finally:
        con.close()
    return neu


_MUELL_ZULETZT = [0.0]


@A.app.before_request
def _muell_vorabend():
    """In test003 laufen keine Zeitpläne – darum beim Öffnen der Übersicht nachsehen (höchstens einmal pro Minute)."""
    import time
    if request.method != "GET" or request.path not in ("/", "/woche", "/aufgaben"):
        return
    if time.time() - _MUELL_ZULETZT[0] < 60:
        return
    _MUELL_ZULETZT[0] = time.time()
    try:
        muell_aufgaben_planen()
        muell_aufgaben_anlegen()
    except Exception:
        pass


@A.app.route("/muell", methods=["GET", "POST"])
@login_required
def neu_muell():
    _nur_eltern()
    con = db.verbindung()
    if request.method == "POST":
        aktion = request.form.get("aktion")
        if aktion == "link":
            name = (request.form.get("name") or "").strip()[:60] or "Müllabfuhr"
            url = (request.form.get("url") or "").strip()
            if not url.lower().startswith(("http://", "https://", "webcal://")):
                _flash("Bitte einen gültigen Link (https:// oder webcal://) eingeben.")
            else:
                qid = con.execute("INSERT INTO kalender_quellen (name, url, person_id, art) VALUES (?, ?, NULL, 'muell')",
                                  (name, url)).lastrowid
                con.commit()
                import kalender_sync
                _flash(kalender_sync.sync_quelle(qid))
                A.protokoll("hat Müll-Kalender eingebunden", None, name)
        elif aktion == "tonnen":
            farbe_ok = _re.compile(r"^#[0-9a-fA-F]{6}$")
            for tid in request.form.getlist("tid"):
                f = lambda k: (request.form.get(f"{k}_{tid}") or "").strip()  # noqa: E731
                if f("weg"):
                    con.execute("DELETE FROM muell_tonnen WHERE id = ?", (tid,))
                    continue
                muster = "|".join(w.strip().lower() for w in _re.split(r"[,|]", f("muster")) if w.strip())
                if tid == "neu":
                    if not f("tonne") or not muster:
                        continue
                    con.execute("INSERT INTO muell_tonnen (muster, tonne, farbe, emoji, reihenfolge, person_id) "
                                "VALUES (?, ?, ?, ?, (SELECT coalesce(max(reihenfolge), 0) + 1 FROM muell_tonnen), ?)",
                                (muster, f("tonne")[:30], f("farbe") if farbe_ok.match(f("farbe")) else "#78909c",
                                 f("emoji")[:4] or "🗑️", f("person") or None))
                elif f("tonne") and muster:
                    con.execute("UPDATE muell_tonnen SET muster = ?, tonne = ?, farbe = ?, emoji = ?, person_id = ? WHERE id = ?",
                                (muster, f("tonne")[:30], f("farbe") if farbe_ok.match(f("farbe")) else "#78909c",
                                 f("emoji")[:4] or "🗑️", f("person") or None, tid))
            _flash("Tonnen gespeichert.")
        elif aktion == "erinnerung":
            uhr = request.form.get("uhrzeit") or ""
            if _re.match(r"^([01]\d|2[0-3]):[0-5]\d$", uhr):
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('muell_erinnerung_uhrzeit', ?)", (uhr,))
            for k in ("erinnerung", "aufgabe"):
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)",
                            (f"muell_{k}", "1" if request.form.get(k) else "0"))
            _flash("Erinnerung gespeichert.")
        elif aktion == "arten":
            alle = {x.strip().lower() for x in request.form.getlist("titel")}
            zeigen = {x.strip().lower() for x in request.form.getlist("zeigen")}
            aus = (muell_ausgeblendet() - alle) | (alle - zeigen)   # Arten, die gerade nicht in der Liste stehen, bleiben wie sie sind
            con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('muell_ausgeblendet', ?)",
                        (_json.dumps(sorted(aus), ensure_ascii=False),))
            _flash("Gespeichert – ausgeblendete Abfuhren erscheinen nicht mehr im Kalender.")
        con.commit()
        con.close()
        try:
            muell_aufgaben_planen()
        except Exception:
            pass
        return _redirect("/muell")
    try:
        muell_aufgaben_planen()     # z. B. nach neu geladenem Abfuhrkalender
    except Exception:
        pass
    quellen = con.execute("SELECT * FROM kalender_quellen WHERE art = 'muell' ORDER BY name").fetchall()
    tonnen = muell_tonnen(con)
    aus = muell_ausgeblendet()
    arten = [{"titel": z["titel"], "anzahl": z["n"], "an": z["titel"].strip().lower() not in aus,
              "tonne": muell_tonne_fuer(z["titel"], tonnen)} for z in con.execute(
        "SELECT e.titel, count(*) AS n FROM externe_termine e JOIN kalender_quellen q ON q.id = e.quelle_id "
        "WHERE q.art = 'muell' GROUP BY e.titel ORDER BY e.titel")]
    daten = {"quellen": quellen, "tonnen": tonnen, "leute": _personen_liste(con), "naechste": muell_naechste(con),
             "arten": arten, "abfall_dienste": ABFALL_DIENSTE, "tonnen_punkte": TONNEN_PUNKTE, **muell_einstellungen()}
    con.close()
    return render_template("neu_muell.html", **daten)

# Entsorger mit abfall.io-Widget (z. B. „MüllALARM“-Seiten): Name + Widget-Schlüssel eintragen. Den Schlüssel findest du im
# Quelltext der Abfuhrkalender-Seite deines Entsorgers (Liste auch im Projekt „hacs_waste_collection_schedule“, abfall_io.md).
# Leer = Karte „Direkt vom Entsorger holen“ ist ausgeblendet; iCal-Links vom Entsorger gehen immer.
ABFALL_DIENSTE = {
    # "mein_entsorger": {"name": "Mein Entsorger", "key": "…32 Zeichen…"},
}
_AIO_MODUS = "d6c5855a62cf32a4dadbc2831f0f295f"
_AIO_REIHE = ["f_id_kommune", "f_id_bezirk", "f_id_strasse", "f_id_strasse_hnr"]
_AIO_SCHRITT = {"f_id_kommune": "auswahl_kommune_set", "f_id_bezirk": "auswahl_bezirk_set",
                "f_id_strasse": "auswahl_strasse_set", "f_id_strasse_hnr": "auswahl_hnr_set"}
_AIO_NAMEN = {"f_id_kommune": "Gemeinde", "f_id_bezirk": "Ortsteil", "f_id_strasse": "Straße", "f_id_strasse_hnr": "Hausnummer"}


def _aio_post(key, waction, daten=None):
    import requests
    r = requests.post("https://api.abfall.io", params={"key": key, "modus": _AIO_MODUS, "waction": waction},
                      data=daten or {}, headers={"user-agent": "Mozilla/5.0 (Familienkalender)"}, timeout=30)
    r.raise_for_status()
    r.encoding = "utf-8"
    return r.text


def _aio_lesen(text):
    """Aus der Antwort: versteckte Felder (Zustand), nächstes Auswahlfeld mit Optionen, Abfallarten."""
    import html
    versteckt = dict(_re.findall(r'<input type="hidden" name="([^"]+)" value="([^"]*)"', text))
    feld, optionen = None, []
    m = _re.search(r'<select[^>]*name="([^"]+)"', text)
    if m:
        feld = m.group(1)
        optionen = [(v, html.unescape(nm).strip()) for v, nm in _re.findall(r'<option[^>]*value="([^"]*)"[^>]*>([^<]*)', text)
                    if v not in ("", "0")]
    arten = []
    for cb in _re.finditer(r'<input type="checkbox" id="([^"]+)" name="f_id_abfalltyp_\d+" value="(\d+)"', text):
        lab = _re.search(r'<label for="' + _re.escape(cb.group(1)) + r'">(?:<span[^>]*>[^<]*</span>)?([^<]+)', text)
        arten.append((cb.group(2), html.unescape(lab.group(1)).strip() if lab else cb.group(2)))
    return versteckt, feld, optionen, arten


def aio_durchlauf(key, auswahl):
    """Die Auswahl von vorn Schritt für Schritt durchgehen (der Entsorger merkt sich die Schritte im Zustand)."""
    text = _aio_post(key, "init")
    zustand = _aio_lesen(text)[0]
    for f in _AIO_REIHE:
        if auswahl.get(f):
            zustand[f] = str(auswahl[f])
            text = _aio_post(key, _AIO_SCHRITT[f], zustand)
            zustand.update(_aio_lesen(text)[0])
    return zustand, text


def aio_ics(key, auswahl, arten=None):
    """Fertigen Abfuhrkalender (.ics, ein Jahr) holen."""
    zustand, text = aio_durchlauf(key, auswahl)
    arten = [str(a) for a in (arten or [])] or [a for a, _ in _aio_lesen(text)[3]]
    for i, v in enumerate(arten):
        zustand[f"f_id_abfalltyp_{i}"] = v
    zustand["f_abfallarten_index_max"] = len(arten)
    zustand["f_abfallarten"] = ",".join(arten)
    heute = _date.today()
    zustand["f_zeitraum"] = f"{heute:%Y%m%d}-{heute + _timedelta(days=365):%Y%m%d}"
    ics = _re.sub(r"<br.*|<b.*", "", _aio_post(key, "export_ics", zustand))
    if "BEGIN:VCALENDAR" not in ics:
        raise ValueError("Der Entsorger hat keinen Kalender geliefert.")
    return ics.encode("utf-8")


@A.app.route("/muell/dienst/schritt", methods=["POST"])
@login_required
def neu_muell_dienst_schritt():
    """Nächste Auswahl beim Entsorger (für die Klick-Auswahl auf der Müll-Seite)."""
    from flask import jsonify
    _nur_eltern()
    d = request.get_json(silent=True) or {}
    dienst = ABFALL_DIENSTE.get(d.get("dienst"))
    if not dienst:
        return jsonify({"fehler": "Unbekannter Entsorger."}), 400
    auswahl = {k: str(v) for k, v in (d.get("auswahl") or {}).items() if k in _AIO_REIHE and v}
    try:
        _, text = aio_durchlauf(dienst["key"], auswahl)
    except Exception:
        return jsonify({"fehler": "Der Entsorger ist gerade nicht erreichbar. Bitte später noch einmal."}), 502
    _, feld, optionen, arten = _aio_lesen(text)
    if feld and feld not in _AIO_REIHE:
        feld = None
    return jsonify({"feld": feld if not arten else None, "name": _AIO_NAMEN.get(feld, ""),
                    "optionen": optionen if not arten else [], "arten": arten})


@A.app.route("/muell/dienst/uebernehmen", methods=["POST"])
@login_required
def neu_muell_dienst_uebernehmen():
    """Auswahl speichern, Kalender holen und einlesen. Danach hält der Pi ihn von selbst aktuell."""
    from flask import jsonify
    from familyos import quellen as Q
    _nur_eltern()
    d = request.get_json(silent=True) or {}
    dienst = ABFALL_DIENSTE.get(d.get("dienst"))
    auswahl = {k: str(v) for k, v in (d.get("auswahl") or {}).items() if k in _AIO_REIHE and v}
    arten = [str(a) for a in (d.get("arten") or []) if str(a).isdigit()]
    if not dienst or not auswahl.get("f_id_kommune") or not auswahl.get("f_id_strasse"):
        return jsonify({"fehler": "Bitte Gemeinde und Straße auswählen."}), 400
    try:
        ics = aio_ics(dienst["key"], auswahl, arten)
    except Exception:
        return jsonify({"fehler": "Der Entsorger ist gerade nicht erreichbar. Bitte später noch einmal."}), 502
    name = (str(d.get("name") or "").strip() or "Müllabfuhr")[:60]
    token = secrets.token_urlsafe(24)
    ordner = Q._ics_ordner()
    ordner.mkdir(parents=True, exist_ok=True)
    (ordner / f"{token}.ics").write_bytes(ics)
    adresse = (A._einst_wert("familyos_adresse") or "http://127.0.0.1:8000").rstrip("/")
    con = db.verbindung()
    qid = con.execute("INSERT INTO kalender_quellen (name, url, person_id, art, datei_token, abruf) VALUES (?, ?, NULL, 'muell', ?, ?)",
                      (name, f"{adresse}/api/v1/ics/{token}.ics", token,
                       _json.dumps({"dienst": d.get("dienst"), "auswahl": auswahl, "arten": arten}))).lastrowid
    con.commit()
    meldung = Q.datei_einlesen(con, con.execute("SELECT * FROM kalender_quellen WHERE id = ?", (qid,)).fetchone())
    con.close()
    A.protokoll("hat Müll-Kalender eingebunden", None, f"{name} ({dienst['name']})")
    _flash(meldung + " Wird ab jetzt jeden Tag von selbst aktualisiert.")
    return jsonify({"ok": True, "meldung": meldung})


# ----------------------------------------------------------------------------------------------------------------------
# 22.11.2026 (Wunsch): Tonnen-Aufgabe „… rausstellen“ – ✕-Knopf direkt in der Aufgabe: bewusst NICHT rausgestellt.
# Die Aufgabe gilt dann als erledigt (keine Mahnung, nicht überfällig), gibt aber KEINE Punkte (aufgaben.uebersprungen
# = 1). „↩ Zurückstellen“ macht sie wieder offen, ohne Punkte abzuziehen (siehe aufgabe_rueckgaengig in app.py).
# Erlaubt: die zuständige Person und Eltern.
# ----------------------------------------------------------------------------------------------------------------------
def _uebersprungen_spalte():
    try:
        con = db._neue_verbindung()
        if "uebersprungen" not in [z[1] for z in con.execute("PRAGMA table_info(aufgaben)")]:
            con.execute("ALTER TABLE aufgaben ADD COLUMN uebersprungen INTEGER NOT NULL DEFAULT 0")
            con.commit()
        con.close()
    except Exception as e:   # nie den Start verhindern
        print("Spalte uebersprungen:", e)


_uebersprungen_spalte()


def ist_muell_aufgabe(titel):
    t = titel or ""
    return t.startswith("🗑") and t.endswith(" rausstellen")


@A.app.route("/aufgaben/<int:aufgabe_id>/nicht-raus", methods=["POST"])
@login_required
def aufgabe_nicht_raus(aufgabe_id):
    from flask import flash, redirect
    con = db.verbindung()
    try:
        a = con.execute("SELECT * FROM aufgaben WHERE id = ?", (aufgabe_id,)).fetchone()
        if not a or not ist_muell_aufgabe(a["titel"]):
            abort(404)
        if not current_user.ist_eltern and a["person_id"] != current_user.id:
            abort(403)
        cur = con.execute("UPDATE aufgaben SET erledigt = 1, uebersprungen = 1, erledigt_am = ? WHERE id = ? AND erledigt = 0",
                          (_datetime.now().strftime("%Y-%m-%d %H:%M:%S"), aufgabe_id))
        con.commit()
        geaendert = cur.rowcount == 1
    finally:
        con.close()
    if geaendert:
        A.protokoll("hat die Tonne bewusst nicht rausgestellt", A.person_name(a["person_id"]), a["titel"])
        flash(f"✕ „{a['titel']}“: bewusst nicht rausgestellt – keine Mahnung, keine Punkte.")
    return redirect("/woche" if request.form.get("zurueck") == "woche" else "/aufgaben")

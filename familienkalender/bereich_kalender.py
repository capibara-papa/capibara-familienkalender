"""Bereich kalender – aus neu_funktionen.py herausgelöst am 26.11.2026 (Neuordnung).

Wird am Ende von neu_funktionen.py geladen; Importe rechnet werkzeuge/bereich_verschieben.py aus.
"""

# --- Importe aus anderen Teilen (automatisch, werkzeuge/bereich_verschieben.py) ---
import app as A
import db
import json as _json
import kalender_sync as _ks
import secrets
import threading as _threading
import time as _time
from bereich_muell import (ABFALL_DIENSTE, aio_ics, muell_aufbereiten)  # noqa: E501
from bereich_nachrichten import (_nachrichten_tabelle)  # noqa: E501
from datetime import date as _date
from datetime import datetime as _datetime
from datetime import timedelta as _timedelta
from flask import abort
from flask import flash as _flash
from flask import redirect as _redirect
from flask import request
from flask_login import login_required
from neu_funktionen import (_nur_eltern)  # noqa: E501
# --- Ende der automatischen Importe ---

def _fahrzeit_regeln_lesen(wert):
    try:
        return [r for r in _json.loads(wert or "[]") if r.get("wort") and int(r.get("min", 0)) > 0]
    except Exception:
        return []


def fahrzeiten_anwenden(con, liste):
    """Eingebundene Termine bekommen eine Fahrzeit, wenn ein Wort aus den Regeln ihres Kalenders im Titel steht
    (erste passende Regel zählt). Ganztägige Einträge nie. Die Wochenansicht zeigt dann „🚗 Abfahrt …“."""
    try:
        regeln = {z["id"]: _fahrzeit_regeln_lesen(z["fahrzeiten"])
                  for z in con.execute("SELECT id, fahrzeiten FROM kalender_quellen WHERE fahrzeiten IS NOT NULL")}
    except Exception:
        return liste
    regeln = {k: v for k, v in regeln.items() if v}
    if not regeln:
        return liste
    neu = []
    for e in liste:
        e = dict(e)
        rs = regeln.get(e.get("quelle_id"))
        if rs and not e.get("ganztaegig") and not e.get("fahrzeit"):
            klein = (e.get("titel") or "").lower()
            for r in rs:
                if r["wort"].lower() in klein:
                    e["fahrzeit"] = int(r["min"])
                    break
        neu.append(e)
    return neu


def ext_aufbereiten(con, liste):
    return hausaufgaben_markieren(con, fahrzeiten_anwenden(con, muell_aufbereiten(con, liste)))


from kern_termine import HA_ANFANG  # noqa: E402,F401  D2: steht jetzt in kern_termine (alter Name bleibt nutzbar)


def ha_schluessel(quelle_id, start, titel):
    """26.11.2026: fester Schlüssel einer WebUntis-Hausaufgabe – die Einträge werden bei jedem Abruf neu geschrieben."""
    return f"{quelle_id}|{(start or '')[:10]}|{titel}"[:300]


def hausaufgaben_markieren(con, liste):
    """26.11.2026 (Wunsch): „⚠️ Für morgen“-Einträge zum Abhaken – ha_key, ha_fertig und der Vorname fürs „SUPER, …!“."""
    try:
        fertig = {z[0] for z in con.execute("SELECT schluessel FROM hausaufgaben_haken")}
    except Exception:
        fertig = set()
    neu = []
    for e in liste:
        e = dict(e)
        if (e.get("titel") or "").startswith(HA_ANFANG) and e.get("quelle_id"):
            e["ha_key"] = ha_schluessel(e["quelle_id"], e.get("start"), e["titel"])
            e["ha_fertig"] = e["ha_key"] in fertig
            e["ha_name"] = (e.get("pname") or "").split(" ")[0]
        neu.append(e)
    return neu


A._ext_aufbereiten = ext_aufbereiten


def fahrzeit_regeln(qid):
    """Für die Kalender-Seite: Regeln eines Kalenders mit Anzahl der kommenden Termine, auf die sie passen."""
    con = db.verbindung()
    try:
        z = con.execute("SELECT fahrzeiten FROM kalender_quellen WHERE id = ?", (qid,)).fetchone()
        aus = []
        for r in _fahrzeit_regeln_lesen(z["fahrzeiten"] if z else None):
            n_ = con.execute("SELECT count(*) FROM externe_termine WHERE quelle_id = ? AND ganztaegig = 0 "
                             "AND instr(lower(titel), lower(?)) > 0 AND start >= ?",
                             (qid, r["wort"], _date.today().isoformat())).fetchone()[0]
            aus.append({"wort": r["wort"], "min": int(r["min"]), "treffer": n_})
        return aus
    except Exception:
        return []
    finally:
        con.close()


A.app.jinja_env.globals.update(fahrzeit_regeln=fahrzeit_regeln)


@A.app.route("/kalender/<int:qid>/fahrzeiten", methods=["POST"])
@login_required
def neu_kalender_fahrzeiten(qid):
    """Fahrzeit-Regeln eines eingebundenen Kalenders speichern (Wort im Titel -> Minuten)."""
    _nur_eltern()
    regeln = []
    for wort, minuten in zip(request.form.getlist("wort"), request.form.getlist("min")):
        wort = (wort or "").strip()[:40]
        try:
            minuten = int(minuten)
        except (TypeError, ValueError):
            continue
        if wort and 0 < minuten <= 600:
            regeln.append({"wort": wort, "min": minuten})
    con = db.verbindung()
    con.execute("UPDATE kalender_quellen SET fahrzeiten = ? WHERE id = ?",
                (_json.dumps(regeln, ensure_ascii=False) if regeln else None, qid))
    con.commit()
    con.close()
    _flash("Fahrzeiten gespeichert – im Kalender steht jetzt die Abfahrtszeit." if regeln else "Fahrzeiten entfernt.")
    return _redirect("/kalender#q" + str(qid))


@A.app.route("/kalender/datei", methods=["POST"])
@login_required
def neu_kalender_datei():
    """.ics-Datei hochladen (z. B. Export aus WEB.DE, GMX oder einer Müll-App). Liegt danach als Quelle mit Datei vor."""
    from familyos import quellen as Q
    _nur_eltern()
    art = "muell" if request.form.get("art") == "muell" else "kalender"
    zurueck = "/muell" if art == "muell" else "/kalender"
    name = (request.form.get("name") or "").strip()[:60] or ("Müllabfuhr" if art == "muell" else "Kalender")
    datei = request.files.get("datei")
    inhalt = datei.read(Q.MAX_DATEI + 1) if datei else b""
    if not inhalt:
        _flash("Bitte eine .ics-Datei auswählen.")
        return _redirect(zurueck)
    if len(inhalt) > Q.MAX_DATEI:
        _flash("Die Datei ist größer als 2 MB.")
        return _redirect(zurueck)
    if b"BEGIN:VCALENDAR" not in inhalt[:2000]:
        _flash("Das ist keine Kalender-Datei (.ics).")
        return _redirect(zurueck)
    token = secrets.token_urlsafe(24)
    ordner = Q._ics_ordner()
    ordner.mkdir(parents=True, exist_ok=True)
    (ordner / f"{token}.ics").write_bytes(inhalt)
    adresse = (A._einst_wert("familyos_adresse") or "http://127.0.0.1:8000").rstrip("/")
    pid = (request.form.get("person_id") or None) if art == "kalender" else None
    con = db.verbindung()
    qid = con.execute("INSERT INTO kalender_quellen (name, url, person_id, art, datei_token) VALUES (?, ?, ?, ?, ?)",
                      (name, f"{adresse}/api/v1/ics/{token}.ics", pid, art, token)).lastrowid
    con.commit()
    _flash(Q.datei_einlesen(con, con.execute("SELECT * FROM kalender_quellen WHERE id = ?", (qid,)).fetchone()))
    datei_gueltig_merken(con, qid)
    con.close()
    A.protokoll("hat Kalender eingebunden", None, f"{name} (Datei)")
    return _redirect(zurueck)


def _kal_zurueck():
    return "/muell" if request.form.get("zurueck") == "/muell" else "/kalender"


@login_required
def neu_kalender_aktualisieren(qid):
    """Wie vorher – aber hochgeladene Dateien werden direkt gelesen und es geht zur richtigen Seite zurück."""
    _nur_eltern()
    con = db.verbindung()
    try:
        _flash(quelle_neu_laden(con, qid))
    except Exception as e:
        _flash(f"Konnte nicht aktualisieren ({str(e)[:120]}).")
    con.close()
    return _redirect(_kal_zurueck())


@login_required
def neu_kalender_loeschen(qid):
    """Entfernt die Quelle samt ihren Terminen (und die hochgeladene Datei)."""
    from familyos import quellen as Q
    _nur_eltern()
    con = db.verbindung()
    z = con.execute("SELECT name, datei_token FROM kalender_quellen WHERE id = ?", (qid,)).fetchone()
    if z:
        con.execute("DELETE FROM externe_termine WHERE quelle_id = ?", (qid,))
        con.execute("DELETE FROM kalender_quellen WHERE id = ?", (qid,))
        con.commit()
        if z["datei_token"]:
            (Q._ics_ordner() / f"{z['datei_token']}.ics").unlink(missing_ok=True)
        A.protokoll("hat Kalender entfernt", None, z["name"])
        _flash("Kalender entfernt.")
    con.close()
    return _redirect(_kal_zurueck())


A.app.view_functions["kalender_aktualisieren"] = neu_kalender_aktualisieren
A.app.view_functions["kalender_loeschen"] = neu_kalender_loeschen


def quelle_neu_laden(con, qid):
    """Eine Quelle aktualisieren: Entsorger-Abruf neu holen, sonst wie bisher (Link oder Datei)."""
    from familyos import quellen as Q
    z = con.execute("SELECT * FROM kalender_quellen WHERE id = ?", (qid,)).fetchone()
    if z is None:
        return "Kalender nicht gefunden."
    abruf = z["abruf"] if "abruf" in z.keys() else None
    if abruf and z["datei_token"]:
        try:
            a = _json.loads(abruf)
            ics = aio_ics(ABFALL_DIENSTE[a["dienst"]]["key"], a["auswahl"], a.get("arten"))
            (Q._ics_ordner() / f"{z['datei_token']}.ics").write_bytes(ics)
        except Exception as e:   # Entsorger nicht erreichbar: alte Termine bleiben, Fehler wird angezeigt
            con.execute("UPDATE kalender_quellen SET fehler = ? WHERE id = ?", (f"Entsorger: {str(e)[:150]}", qid))
            con.commit()
            return f"{z['name']}: Entsorger gerade nicht erreichbar – die bisherigen Termine bleiben."
    return Q.laden(con, qid)


# ---- automatisch aktuell halten (in test003 laufen keine Zeitpläne: beim Öffnen der Übersicht, im Hintergrund) ----
_AUTO = {"zuletzt": 0.0, "laeuft": False}
AUTO_ALTER_STD = 12   # Links und Entsorger-Abrufe, die älter als 12 Stunden sind, werden neu geholt


def kalender_auto_aktualisieren():
    """Alle Link- und Entsorger-Quellen, die zu alt sind, neu laden. Hochgeladene Dateien bleiben, wie sie sind."""
    grenze = (_datetime.now() - _timedelta(hours=AUTO_ALTER_STD)).strftime("%Y-%m-%d %H:%M:%S")
    con = db.verbindung()
    try:
        import kalender_sync as _ks
        ids = [z["id"] for z in con.execute(
            "SELECT * FROM kalender_quellen WHERE (datei_token IS NULL OR abruf IS NOT NULL) "
            "AND (letzte_aktualisierung IS NULL OR letzte_aktualisierung < ?)", (grenze,))
            # 21.11.2026: „montags einmal“ / „einmal am Tag“ gilt auch hier (Müll nur montags)
            if _ks.takt(con, z) not in ("tag", "montag") or _ks.faellig(con, z)]
        for qid in ids:
            try:
                quelle_neu_laden(con, qid)
            except Exception:
                pass
        return ids
    finally:
        con.close()


@A.app.before_request
def _kalender_auto():
    import time
    if request.method != "GET" or request.path not in ("/", "/woche") or _AUTO["laeuft"]:
        return
    if time.time() - _AUTO["zuletzt"] < 600:
        return
    _AUTO["zuletzt"], _AUTO["laeuft"] = time.time(), True

    def arbeit():
        try:
            with A.app.app_context():
                kalender_auto_aktualisieren()
        except Exception:
            pass
        finally:
            _AUTO["laeuft"] = False
    _threading.Thread(target=arbeit, daemon=True).start()


# ---------------------------------------------------------------------------
# test003 (Wunsch 16.11.): Hochgeladene iCal-Datei wie ein Abo – mit Ablaufdatum (letzter Termin in der Datei),
# neuer Datei für dieselbe Quelle (Einstellungen bleiben) und Erinnerung an die Eltern rechtzeitig vor dem Ablauf.
# ---------------------------------------------------------------------------
DATEI_VORLAUF_TAGE = 21


def datei_letzter_termin(token):
    """Datum des letzten Termins in einer hochgeladenen Datei (Serien bis 3 Jahre im Voraus gerechnet) oder None."""
    import icalendar
    import recurring_ical_events
    from familyos import quellen as Q
    try:
        cal = icalendar.Calendar.from_ical((Q._ics_ordner() / f"{token}.ics").read_bytes())
        letzter = None
        for ev in recurring_ical_events.of(cal).between(_date.today() - _timedelta(days=400), _date.today() + _timedelta(days=1100)):
            d = ev.decoded("DTSTART")
            d = d.date() if isinstance(d, _datetime) else d
            letzter = d if letzter is None or d > letzter else letzter
        return letzter.isoformat() if letzter else None
    except Exception:
        return None


def datei_gueltig_merken(con, qid):
    z = con.execute("SELECT datei_token, abruf FROM kalender_quellen WHERE id = ?", (qid,)).fetchone()
    if z and z["datei_token"] and not z["abruf"]:
        con.execute("UPDATE kalender_quellen SET gueltig_bis = ? WHERE id = ?", (datei_letzter_termin(z["datei_token"]), qid))
        con.commit()


def datei_info(q):
    """Für die Seiten: nur bei hochgeladenen Dateien (nicht beim Entsorger-Abruf) – bis wann, wie viele Tage, Ampel."""
    try:
        if not q["datei_token"] or ("abruf" in q.keys() and q["abruf"]):
            return None
        bis = q["gueltig_bis"] if "gueltig_bis" in q.keys() else None
    except Exception:
        return None
    if not bis:
        con = db.verbindung()
        datei_gueltig_merken(con, q["id"])
        bis = (con.execute("SELECT gueltig_bis FROM kalender_quellen WHERE id = ?", (q["id"],)).fetchone() or [None])[0]
        con.close()
    if not bis:
        return {"bis": None, "tage": None, "stufe": "rot", "text": "keine kommenden Termine in der Datei"}
    tage = (_date.fromisoformat(bis) - _date.today()).days
    stufe = "rot" if tage < 0 else ("gelb" if tage <= DATEI_VORLAUF_TAGE else "gruen")
    text = (f"abgelaufen seit {bis[8:10]}.{bis[5:7]}.{bis[0:4]}" if tage < 0 else
            f"Termine bis {bis[8:10]}.{bis[5:7]}.{bis[0:4]}" + (f" – noch {tage} Tage" if tage <= DATEI_VORLAUF_TAGE else ""))
    return {"bis": bis, "tage": tage, "stufe": stufe, "text": text}


A.app.jinja_env.globals.update(datei_info=datei_info)


@A.app.route("/kalender/<int:qid>/neue-datei", methods=["POST"])
@login_required
def neu_kalender_neue_datei(qid):
    """Neue .ics-Datei für eine bestehende Datei-Quelle: Name, Person, Fahrzeiten usw. bleiben erhalten."""
    from familyos import quellen as Q
    _nur_eltern()
    con = db.verbindung()
    q = con.execute("SELECT * FROM kalender_quellen WHERE id = ?", (qid,)).fetchone()
    zurueck = "/muell" if q and q["art"] == "muell" else "/kalender"
    datei = request.files.get("datei")
    inhalt = datei.read(Q.MAX_DATEI + 1) if datei else b""
    if not q or not q["datei_token"]:
        _flash("Diese Quelle ist keine hochgeladene Datei.")
    elif not inhalt or len(inhalt) > Q.MAX_DATEI or b"BEGIN:VCALENDAR" not in inhalt[:2000]:
        _flash("Das ist keine passende Kalender-Datei (.ics, höchstens 2 MB).")
    else:
        (Q._ics_ordner() / f"{q['datei_token']}.ics").write_bytes(inhalt)
        _flash(Q.datei_einlesen(con, q) + " (neue Datei)")
        datei_gueltig_merken(con, qid)
        A.protokoll("hat neue Kalender-Datei eingespielt", None, q["name"])
    con.close()
    return _redirect(zurueck)


def datei_ablauf_erinnern(heute=None):
    """Einmal je Quelle und Ablaufdatum: Nachricht an die Eltern, wenn eine hochgeladene Datei bald keine Termine mehr hat.
    Rückgabe: Namen der Quellen, an die erinnert wurde."""
    heute = heute or _date.today()
    _nachrichten_tabelle()
    con = db.verbindung()
    neu = []
    try:
        eltern = [z[0] for z in con.execute("SELECT id FROM personen WHERE rolle = 'eltern' AND coalesce(archiviert, 0) = 0")]
        for q in con.execute("SELECT * FROM kalender_quellen WHERE datei_token IS NOT NULL AND abruf IS NULL").fetchall():
            info = datei_info(q)
            if not info or info["tage"] is None or info["tage"] > DATEI_VORLAUF_TAGE:
                continue
            merker = f"datei_erinnert_{q['id']}_{info['bis']}"
            if con.execute("SELECT 1 FROM einstellungen WHERE schluessel = ?", (merker,)).fetchone():
                continue
            con.execute("INSERT INTO einstellungen (schluessel, wert) VALUES (?, '1')", (merker,))
            seite = "Müll-Abfuhr" if q["art"] == "muell" else "Kalender einbinden"
            text = (f"📅 Der Kalender „{q['name']}“ (hochgeladene Datei) {info['text'].replace('Termine bis', 'hat nur noch Termine bis')}. "
                    f"Bitte die neue Datei holen und unter Einstellungen → {seite} bei „📄 Neue Datei“ einspielen.")
            for pid in eltern:
                con.execute("INSERT INTO test003_nachrichten (von, an, text) VALUES (0, ?, ?)", (pid, text))
            neu.append(q["name"])
        con.commit()
    finally:
        con.close()
    return neu


_DATEI_ZULETZT = [0.0]


@A.app.before_request
def _datei_ablauf():
    if request.method != "GET" or request.path not in ("/", "/woche"):
        return
    if _time.time() - _DATEI_ZULETZT[0] < 3600:      # höchstens einmal pro Stunde nachsehen
        return
    _DATEI_ZULETZT[0] = _time.time()
    try:
        datei_ablauf_erinnern()
    except Exception:
        pass


def details_aus_ics(con, qid, inhalt):
    """Beschreibung und Link je Termin (Titel + Starttag) aus dem Kalendertext nachtragen."""
    import icalendar
    import recurring_ical_events
    cal = icalendar.Calendar.from_ical(inhalt)
    for ev in recurring_ical_events.of(cal).between(_date.today() - _timedelta(days=7), _date.today() + _timedelta(days=270)):
        beschr = str(ev.get("DESCRIPTION", "") or "").strip()[:4000]
        link = str(ev.get("URL", "") or "").strip()[:500]
        if not beschr and not link:
            continue
        st = ev.decoded("DTSTART")
        tag = (st.date() if isinstance(st, _datetime) else st).isoformat()
        con.execute("UPDATE externe_termine SET beschreibung = ?, url = ? WHERE quelle_id = ? AND titel = ? "
                    "AND substr(start, 1, 10) >= ?", (beschr or None, link or None, qid, str(ev.get("SUMMARY", "(ohne Titel)")), tag))
    con.commit()


def _datei_mit_details(urspruenglich):
    def datei_einlesen(con, z):
        from familyos import quellen as Q
        meldung = urspruenglich(con, z)
        try:   # 26.11.2026: gestrichene Termine auch beim Hochladen einer Datei weglassen (wie beim Abgleich)
            con.execute("DELETE FROM externe_termine WHERE quelle_id = ? AND lower(titel) LIKE '%gestrichen%'", (z["id"],)); con.commit()
        except Exception:
            pass
        try:
            details_aus_ics(con, z["id"], (Q._ics_ordner() / f"{z['datei_token']}.ics").read_bytes())
        except Exception:
            pass
        return meldung
    return datei_einlesen


try:
    from familyos import quellen as _Q
    if not getattr(_Q.datei_einlesen, "_mit_details", False):
        _Q.datei_einlesen = _datei_mit_details(_Q.datei_einlesen)
        _Q.datei_einlesen._mit_details = True
except Exception:
    pass


def abruf_takt(qid):
    con = db.verbindung()
    try:
        q = con.execute("SELECT * FROM kalender_quellen WHERE id = ?", (int(qid),)).fetchone()
        return _ks.takt(con, q) if q else "30"
    finally:
        con.close()


A.app.jinja_env.globals.update(abruf_takt=abruf_takt, abruf_takte=_ks.TAKTE)


@A.app.route("/kalender/<int:qid>/takt", methods=["POST"])
@login_required
def neu_kalender_takt(qid):
    _nur_eltern()
    t = request.form.get("takt", "")
    if t not in _ks.TAKTE:
        abort(400)
    con = db.verbindung()
    try:
        z = con.execute("SELECT name FROM kalender_quellen WHERE id = ?", (qid,)).fetchone()
        if not z:
            abort(404)
        con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", (f"abruf_takt_q{qid}", t))
        con.commit()
    finally:
        con.close()
    A.protokoll("hat Abruf-Takt geändert", None, f"{z['name']}: {_ks.TAKTE[t]}")
    _flash(f"{z['name']}: wird jetzt {_ks.TAKTE[t]} geholt.")
    return _redirect(_kal_zurueck())

"""Datenschnittstelle (API) für die FamilyOS-Oberflächen.

ZWECK:          JSON-Schnittstelle unter /api/v1 für Flutter (Kiosk und Browser) und später den
                MCP-Server: Sitzung, Kalender, Termin-Vorschläge, Aufgaben, Protokoll.
VERANTWORTUNG:  Eingaben prüfen, Grundregeln über regeln.py durchsetzen, Protokoll schreiben,
                Push-Nachrichten auslösen. Keine Regel wird hier neu erfunden.
ZUSAMMENSPIEL:  Wird von familyos.einbinden() registriert. Nutzt Funktionen der bestehenden App
                ("Bestand": Punkte buchen, Folgeaufgaben, Serien, Push, Anmeldesperre), damit
                alte und neue Oberfläche identisch rechnen. Regeln: regeln.py, Protokoll: audit.py.
GRUNDREGELN:    1 (Module), 2 (Vorschläge), 3 (Löschen nur Eltern, Abhak-Push), 4 (Vergangenheit),
                5 (Protokoll), 6 (serverseitige Sitzung, Schoner beendet sie), 7 (Rechte).
"""

import json
import secrets
import sqlite3
import sys
from datetime import date, datetime, timedelta
from functools import wraps

from flask import Blueprint, current_app, g, jsonify, request, session
from flask_login import current_user, login_user, logout_user
from werkzeug.security import check_password_hash

from . import audit, regeln
from .regeln import RegelVerstoss

bp = Blueprint("familyos_api", __name__, url_prefix="/api/v1")

WIEDERHOLUNGEN = ("taeglich", "woechentlich", "zweiwoechentlich", "monatlich", "jaehrlich", "alle_n_tage")
MAX_TAGE = 62


# ---------------------------------------------------------------------------
# Hilfen
# ---------------------------------------------------------------------------

def bestand():
    """Das Modul der bestehenden App (app.py) – dort liegen Punkte, Serien, Push usw."""
    return sys.modules[current_app.import_name]


def _con():
    return current_app.config["FAMILYOS_VERBINDUNG"]()


def _punkte_an(con):
    """29.11.2026: Modul „⭐ Punkte“ (app.punkte_an) – fehlt es (alte App), gelten Punkte als an."""
    f = getattr(bestand(), "punkte_an", None)
    return True if f is None else bool(f(con))


def fehler(code, text):
    return jsonify({"fehler": text, "code": code}), code


@bp.errorhandler(RegelVerstoss)
def _regelverstoss(e):
    return fehler(e.code, e.text)


@bp.errorhandler(sqlite3.IntegrityError)
def _trigger(e):
    """Die Datenbank-Trigger sind die zweite Sicherung: ihre Meldung wird als 403 weitergegeben."""
    text = str(e)
    if "Grundregel" in text or "schreibgeschuetzt" in text:
        return fehler(403, text.replace("schreibgeschuetzt", "schreibgeschützt"))
    return fehler(400, "Ungültige Daten.")


@bp.before_request
def _schutz():
    """CSRF-Schutz: schreibende Aufrufe nur mit eigener Kopfzeile (kann keine fremde Webseite senden)."""
    if request.method in ("POST", "PATCH", "PUT", "DELETE") and request.headers.get("X-FamilyOS") != "1":
        return fehler(403, "Anfrage ohne FamilyOS-Kennung abgelehnt.")
    return None


def _person_zeile(con, pid):
    return con.execute("SELECT * FROM personen WHERE id = ?", (pid,)).fetchone()


def _sitzung_gueltig(con):
    """Prüft die serverseitige Sitzung (Grundregel 6) und frischt die Aktivität auf."""
    token = session.get("fos_token")
    if not token or not current_user.is_authenticated:
        return False
    z = con.execute("SELECT * FROM familyos_sitzungen WHERE token = ?", (token,)).fetchone()
    if z is None or z["beendet"] or z["person_id"] != int(current_user.get_id()):
        return False
    minuten = _einstellung_zahl(con, "api_sitzung_minuten", 30, 1, 24 * 60)
    zuletzt = datetime.fromisoformat(z["letzte_aktivitaet"])
    if datetime.now() - zuletzt > timedelta(minutes=minuten):
        _sitzung_beenden(con, token, "Zeitablauf")
        return False
    con.execute("UPDATE familyos_sitzungen SET letzte_aktivitaet = datetime('now','localtime') WHERE token = ?",
                (token,))
    con.commit()
    return True


def _sitzung_beenden(con, token, grund):
    con.execute("UPDATE familyos_sitzungen SET beendet = datetime('now','localtime'), grund = ? "
                "WHERE token = ? AND beendet IS NULL", (grund, token))
    con.commit()


def _mcp_person(con, schluessel):
    """MCP-Zugang (J1, Stufe S8): gültiger Schlüssel + eingeschaltet → Papas Personenzeile, sonst None.
    Gespeichert ist nur der SHA-256-Hash des Schlüssels (Einstellung mcp_token_hash)."""
    import hashlib
    import hmac
    if _einstellung(con, "mcp_aktiv", "0") != "1":
        return None
    soll = _einstellung(con, "mcp_token_hash", "") or ""
    ist = hashlib.sha256(str(schluessel).encode()).hexdigest()
    if not soll or not hmac.compare_digest(soll, ist):
        return None
    return con.execute("SELECT * FROM personen WHERE ist_papa = 1 ORDER BY id LIMIT 1").fetchone()


def angemeldet(f):
    """Nur mit gültiger serverseitiger Sitzung; stellt g.ich (Personenzeile) bereit.
    Alternativ: MCP-Schlüssel im Kopf „X-FamilyOS-MCP“ → handelt als Papa (alle Regeln und Rechte gelten),
    jede Aktion steht mit „(über MCP)“ im Protokoll."""
    @wraps(f)
    def huelle(*args, **kwargs):
        con = _con()
        mcp = request.headers.get("X-FamilyOS-MCP")
        if mcp:
            person = _mcp_person(con, mcp)
            if person is None:
                return fehler(401, "MCP-Zugang ungültig oder ausgeschaltet.")
            login_user(bestand().Person(person), remember=False)  # nur für diese Anfrage (Protokoll der alten App)
            g.ich = person
            g.mcp = True
            return f(*args, **kwargs)
        if not _sitzung_gueltig(con):
            if current_user.is_authenticated:
                logout_user()
            session.pop("fos_token", None)
            return fehler(401, "Bitte anmelden.")
        g.ich = _person_zeile(con, int(current_user.get_id()))
        if g.ich is None:
            return fehler(401, "Bitte anmelden.")
        return f(*args, **kwargs)
    return huelle


def nur_eltern(f):
    @wraps(f)
    def huelle(*args, **kwargs):
        if g.ich["rolle"] != "eltern":
            return fehler(403, "Nur für Eltern.")
        return f(*args, **kwargs)
    return huelle


def _einstellung(con, schluessel, standard=None):
    z = con.execute("SELECT wert FROM einstellungen WHERE schluessel = ?", (schluessel,)).fetchone()
    return z["wert"] if z else standard


def _einstellung_zahl(con, schluessel, standard, klein, gross):
    try:
        return max(klein, min(gross, int(_einstellung(con, schluessel, ""))))
    except (TypeError, ValueError):
        return standard


def _protokoll(aktion, betroffen=None, objekt=None, alt=None, neu=None):
    """Protokoll über die bestehende Funktion (beachtet die Aufbewahrung), dann versiegeln."""
    if g.get("mcp"):
        aktion = f"{aktion} (über MCP)"  # B5.3: MCP-Aktionen erkennbar protokollieren
    bestand().protokoll(aktion, betroffen, objekt, alt, neu)
    con = _con()
    audit.versiegeln(con)
    con.commit()


def _push_an(personen_ids, titel, text, wichtig=False):
    """Push an bestimmte Personen über deren eigenen ntfy-Kanal (wie die bestehende App)."""
    B = bestand()
    if not B.ntfy_einstellungen()["aktiv"]:
        return 0
    con = _con()
    gesendet = 0
    for pid in personen_ids:
        kanal = _einstellung(con, f"ntfy_kanal_{pid}")
        if kanal and B.ntfy_senden(titel, text, wichtig, kanal):
            gesendet += 1
    return gesendet


def _eltern_ids(con):
    return [z["id"] for z in con.execute("SELECT id FROM personen WHERE rolle = 'eltern' "
                                          "AND coalesce(archiviert, 0) = 0")]


def _person_json(z, mit_rechten=False, con=None):
    d = {"id": z["id"], "name": z["name"], "rolle": z["rolle"], "farbe": z["farbe"],
         "emoji": z["emoji"], "hat_bild": bool(z["bild"]),
         "ist_papa": bool(z["ist_papa"]) if "ist_papa" in z.keys() else False}
    if mit_rechten:
        d["rechte"] = {r["schluessel"]: regeln.darf(con, z, r["schluessel"])
                       for r in con.execute("SELECT schluessel FROM rechte ORDER BY schluessel")}
        d["tour_erledigt"] = bool(z["tour_erledigt"])
    return d


def _datum_param(name, standard):
    wert = request.args.get(name)
    if not wert:
        return standard
    try:
        return date.fromisoformat(wert)
    except ValueError:
        raise RegelVerstoss(400, f"Ungültiges Datum: {name}")


def _daten():
    d = request.get_json(silent=True)
    if not isinstance(d, dict):
        raise RegelVerstoss(400, "JSON-Daten erwartet.")
    return d


# ---------------------------------------------------------------------------
# Sitzung (Grundregel 6)
# ---------------------------------------------------------------------------

@bp.get("/personen")
def personen():
    """Öffentliche Kurzliste für den Anmeldebildschirm (wie die bestehende Anmeldeseite)."""
    con = _con()
    return jsonify([_person_json(z) for z in con.execute(
        "SELECT * FROM personen WHERE coalesce(archiviert, 0) = 0 ORDER BY id")])  # archivierte nicht zeigen


@bp.post("/anmelden")
def anmelden():
    """Anmeldung mit Passwort; nutzt Sperre und Fehlerprotokoll der bestehenden App."""
    B = bestand()
    d = _daten()
    con = _con()
    try:
        zeile = _person_zeile(con, int(d.get("person_id")))
    except (TypeError, ValueError):
        zeile = None
    if zeile and "archiviert" in zeile.keys() and zeile["archiviert"]:
        zeile = None  # archivierte Mitglieder können sich nicht anmelden
    if not zeile:
        B.login_fehlgeschlagen(zeile, "")
        return fehler(401, "Passwort falsch.")
    # 30.11.2026 (Gate 2 Sicherheit): Prüfen und Zählen je Person nacheinander – sonst umgehen gleichzeitige
    # Anfragen die 5er-Sperre (gemessen: 20 parallele Versuche wurden alle gezählt und geprüft)
    with B.anmelde_schloss(zeile["name"]):
        if B.zu_viele_versuche(zeile["name"]):
            return fehler(429, "Zu viele falsche Versuche. Bitte 5 Minuten warten.")
        if not check_password_hash(zeile["passwort_hash"], str(d.get("passwort", ""))):
            B.login_fehlgeschlagen(zeile, "")
            return fehler(401, "Passwort falsch.")
    login_user(B.Person(zeile), remember=False)  # kein "angemeldet bleiben" (Grundregel 6)
    token = secrets.token_urlsafe(24)
    con.execute("INSERT INTO familyos_sitzungen (token, person_id, geraet) VALUES (?, ?, ?)",
                (token, zeile["id"], request.remote_addr))
    con.commit()
    session["fos_token"] = token
    _protokoll("hat sich angemeldet", None, f"FamilyOS, Gerät {request.remote_addr}")
    return jsonify({"ich": _person_json(_person_zeile(con, zeile["id"]), True, con)})


def _abmelden(grund):
    con = _con()
    token = session.pop("fos_token", None)
    if token:
        _sitzung_beenden(con, token, grund)
    gast = session.pop("fos_gast", None)  # auch der Gäste-Modus endet (Grundregel 6)
    if gast:
        con.execute("UPDATE familyos_gast_sitzungen SET beendet = datetime('now','localtime'), grund = ? "
                    "WHERE token = ? AND beendet IS NULL", (grund, gast))
        con.commit()
    if current_user.is_authenticated:
        _protokoll("wurde abgemeldet", None, grund)
        logout_user()
    return jsonify({"ok": True})


@bp.post("/abmelden")
def abmelden():
    return _abmelden("Abmelden")


@bp.post("/schoner")
def schoner():
    """Der Bildschirmschoner startet: Sitzung endgültig beenden (Pflicht-Neuanmeldung)."""
    return _abmelden("Bildschirmschoner")


UHR_STILE = ("weiss", "neon", "regenbogen", "flip")  # flip = Retro-Klappzahlen-Uhr
# Erfolgs-Animationen (F6). "konfetti"/"feuerwerk"/"zufall" kennt auch die bestehende App
# (Einstellung feier_art_p<ID>); neue Arten zeigt sie als Zufall – beide Oberflächen vertragen sich.
FEIER_ARTEN = ("konfetti", "feuerwerk", "ninja", "energiekugel", "sakura", "lampions", "bausteine",
               "aura", "flugzeug", "handball", "ski")
FEIER_STUFEN = ("aus", "klein", "mittel", "gross")


def _feier(con, pid):
    stufe = _einstellung(con, f"feier_stufe_p{pid}", "mittel")
    art = _einstellung(con, f"feier_art_p{pid}", "zufall")
    auswahl = [a for a in (_einstellung(con, f"feier_auswahl_p{pid}", "") or "").split(",") if a in FEIER_ARTEN]
    return {"stufe": stufe if stufe in FEIER_STUFEN else "mittel",
            "art": art if art in FEIER_ARTEN or art == "zufall" else "zufall",
            "auswahl": auswahl or list(FEIER_ARTEN)}


def _meine_oberflaeche(con, pid):
    """Persönliche Anzeige-Einstellungen (Begrüßungsseite, Uhr, Feier, automatische Abmeldung)."""
    tage = _einstellung_zahl(con, f"begruessung_tage_p{pid}", 3, 0, 14)
    uhr = _einstellung(con, f"uhr_stil_p{pid}", "regenbogen")
    return {"begruessung_tage": tage, "uhr_stil": uhr if uhr in UHR_STILE else "regenbogen",
            "abmelde_sek": bestand().abmelde_zeit(), "feier": _feier(con, pid),
            "jingle": _einstellung(con, f"jingle_p{pid}", "1") == "1"}


@bp.get("/ich")
@angemeldet
def ich():
    con = _con()
    module = [dict(z) for z in con.execute("SELECT schluessel, name, aktiv, position, fest FROM module "
                                           "ORDER BY position")]
    return jsonify({"ich": _person_json(g.ich, True, con), "module": module,
                    "oberflaeche": _meine_oberflaeche(con, g.ich["id"]),
                    "jetzt": datetime.now().isoformat(timespec="seconds")})


@bp.patch("/ich/oberflaeche")
@angemeldet
def ich_oberflaeche():
    """Eigene Anzeige ändern: Vorschau-Tage der Begrüßungsseite (0–14) und Uhr-Stil."""
    d = _daten()
    con = _con()
    if "begruessung_tage" in d:
        try:
            tage = int(d["begruessung_tage"])
        except (TypeError, ValueError):
            raise RegelVerstoss(400, "Tage: Zahl von 0 bis 14.")
        if not 0 <= tage <= 14:
            raise RegelVerstoss(400, "Tage: Zahl von 0 bis 14.")
        con.execute("INSERT OR REPLACE INTO einstellungen VALUES (?, ?)", (f"begruessung_tage_p{g.ich['id']}", str(tage)))
    if "uhr_stil" in d:
        if d["uhr_stil"] not in UHR_STILE:
            raise RegelVerstoss(400, "Uhr-Stil: weiss, neon, regenbogen oder flip.")
        con.execute("INSERT OR REPLACE INTO einstellungen VALUES (?, ?)", (f"uhr_stil_p{g.ich['id']}", d["uhr_stil"]))
    pid = g.ich["id"]
    if "jingle" in d:  # Anmelde-Jingle (S7 Medien)
        con.execute("INSERT OR REPLACE INTO einstellungen VALUES (?, ?)", (f"jingle_p{pid}", "1" if d["jingle"] else "0"))
    if "feier_stufe" in d:
        if d["feier_stufe"] not in FEIER_STUFEN:
            raise RegelVerstoss(400, "Stärke: aus, klein, mittel oder gross.")
        con.execute("INSERT OR REPLACE INTO einstellungen VALUES (?, ?)", (f"feier_stufe_p{pid}", d["feier_stufe"]))
    if "feier_art" in d:
        if d["feier_art"] not in FEIER_ARTEN and d["feier_art"] != "zufall":
            raise RegelVerstoss(400, "Unbekannte Animation.")
        con.execute("INSERT OR REPLACE INTO einstellungen VALUES (?, ?)", (f"feier_art_p{pid}", d["feier_art"]))
    if "feier_auswahl" in d:
        auswahl = d["feier_auswahl"]
        if not isinstance(auswahl, list) or not auswahl or any(a not in FEIER_ARTEN for a in auswahl):
            raise RegelVerstoss(400, "Bitte mindestens eine bekannte Animation wählen.")
        con.execute("INSERT OR REPLACE INTO einstellungen VALUES (?, ?)",
                    (f"feier_auswahl_p{pid}", ",".join(dict.fromkeys(auswahl))))
    con.commit()
    return jsonify(_meine_oberflaeche(con, g.ich["id"]))


@bp.get("/oberflaeche")
def oberflaeche():
    """Öffentliche Anzeige-Einstellungen für den Wandbildschirm (auch ohne Anmeldung nötig)."""
    B = bestand()
    w = B.schoner_einstellungen()
    con = _con()
    fotos = [z["id"] for z in con.execute("SELECT id FROM diashow_fotos WHERE aktiv = 1 ORDER BY position, id")]
    try:
        sekunden = max(3, int(w["schoner_sekunden"]))
    except (TypeError, ValueError):
        sekunden = 15
    return jsonify({"schoner_aktiv": w["schoner_aktiv"] == "1", "schoner_start_sek": B.schoner_start_sek(),
                    "foto_sekunden": sekunden, "fotos": fotos, "auto_zurueck_sek": 30,
                    "uhr_stil": (lambda u: u if u in UHR_STILE else "regenbogen")(
                        _einstellung(con, "uhr_stil_display", "regenbogen")),
                    "flip_klack": _einstellung(con, "flip_klack", "0") == "1",
                    "display_schlaf": _einstellung(con, "display_schlaf", "") or "",
                    "emoji_kinder_aus": [k for k in (_einstellung(con, "emoji_kinder_aus", "") or "").split(",") if k],
                    "kw": date.today().isocalendar()[1]})


# ---------------------------------------------------------------------------
# Kalender
# ---------------------------------------------------------------------------

def _termin_personen(con, termin):
    ids = [z["person_id"] for z in con.execute(
        "SELECT person_id FROM termin_personen WHERE termin_id = ? ORDER BY person_id", (termin["id"],))]
    if ids:
        return ids
    return [termin["person_id"]] if termin["person_id"] is not None else None  # None = alle


def _tage(con, t, von, bis, std_land):
    """Vorkommen eines Termins im Zeitraum – Serien rechnet die bestehende App (termin_tage)."""
    if t["wiederholung"] == "alle_n_tage":
        n = t["intervall_tage"] or 0
        s0 = date.fromisoformat(t["start"][:10])
        if n < 1:
            return [s0] if von <= s0 <= bis else []
        tage, d = [], max(von, s0)
        while d <= bis:
            if (d - s0).days % n == 0 and not (t["wiederholung_bis"] and d.isoformat() > t["wiederholung_bis"]):
                tage.append(d)
            d += timedelta(days=1)
        return tage
    return bestand().termin_tage(t, von, bis, con, std_land)


_NIEMAND = {"id": 0, "rolle": "niemand"}  # ohne Anmeldung: nur lesen, keine Rechte


def _ich_oder_niemand():
    """Angemeldete Person – oder 'niemand' (Wandbildschirm ohne Anmeldung, Entscheidung E6)."""
    con = _con()
    if _sitzung_gueltig(con):
        z = _person_zeile(con, int(current_user.get_id()))
        if z is not None:
            return z
    return _NIEMAND


@bp.get("/termine")
def termine_liste():
    """Alle Vorkommen im Zeitraum (höchstens 62 Tage) – mit Kennzeichen 'vergangen'/'aenderbar'.

    Lesen geht auch ohne Anmeldung (der Kalender ist im Heimnetz sichtbar, E6); dann ist nichts
    änderbar. Gleiches gilt heute für die Wochenansicht der bestehenden App.
    """
    g.ich = _ich_oder_niemand()
    heute = date.today()
    von = _datum_param("von", heute - timedelta(days=1))  # Grundregel 4: gestern ist dabei
    bis = _datum_param("bis", von + timedelta(days=13))
    if bis < von or (bis - von).days > MAX_TAGE:
        raise RegelVerstoss(400, f"Zeitraum ungültig (höchstens {MAX_TAGE} Tage).")
    con = _con()
    std_land = _einstellung(con, "ferien_land", "DE-NW")
    zeilen = con.execute(
        "SELECT t.*, p.ferien_land AS pland FROM termine t LEFT JOIN personen p ON p.id = t.person_id "
        "WHERE substr(t.start,1,10) <= ? AND (substr(t.ende,1,10) >= ? OR length(coalesce(t.wiederholung,'')) > 0)",
        (bis.isoformat(), von.isoformat())).fetchall()
    darf_bearbeiten = regeln.darf(con, g.ich, "termine_bearbeiten")
    darf_loeschen = regeln.darf(con, g.ich, "termine_loeschen")
    ergebnis = []
    for t in zeilen:
        ausnahmen = {z["datum"]: z for z in con.execute("SELECT * FROM termin_ausnahmen WHERE termin_id = ?",
                                                        (t["id"],))}
        personen_ids = _termin_personen(con, t)
        aenderbar = regeln.termin_aenderbar(t)
        dauer = datetime.fromisoformat(t["ende"]) - datetime.fromisoformat(t["start"])
        for tag in _tage(con, t, von, bis, std_land):
            a = ausnahmen.get(tag.isoformat())
            if a is not None and a["art"] == "entfaellt":
                continue
            if a is not None and a["art"] == "verschoben" and a["neu_start"]:
                start, ende = a["neu_start"], a["neu_ende"] or a["neu_start"]
            else:
                s = datetime.combine(tag, datetime.fromisoformat(t["start"]).time())
                start, ende = s.isoformat(timespec="minutes"), (s + dauer).isoformat(timespec="minutes")
            vergangen = regeln.ist_vergangen(start, heute)
            ergebnis.append({
                "termin_id": t["id"], "titel": t["titel"], "beschreibung": t["beschreibung"],
                "datum": start[:10], "start": start, "ende": ende, "ganztaegig": bool(t["ganztaegig"]),
                "personen": personen_ids, "wiederholung": t["wiederholung"], "serie": bool(t["wiederholung"]),
                "wichtigkeit": t["wichtigkeit"], "fahrzeit": t["fahrzeit"],
                "erinnerung1_min": t["erinnerung1_min"], "erinnerung2_min": t["erinnerung2_min"],
                "vergangen": vergangen,
                "aenderbar": aenderbar and not vergangen and darf_bearbeiten,
                "loeschbar": aenderbar and darf_loeschen,
            })
    ergebnis.extend(_externe_termine(con, von, bis, heute, ergebnis))
    ergebnis.sort(key=lambda x: (x["start"], x["titel"]))
    return jsonify({"von": von.isoformat(), "bis": bis.isoformat(), "termine": ergebnis})


def _externe_termine(con, von, bis, heute, eigene):
    """Termine aus eingebundenen Kalendern (nur lesen). Doppelte (gleicher Titel + Beginn wie ein
    eigener oder schon gelisteter Termin) werden ausgelassen. Müll-Abfuhren tragen ihre Tonne."""
    from .quellen import tonne_fuer, tonnen
    gesehen = {(t["titel"].strip().lower(), t["start"]) for t in eigene}
    liste_tonnen = None
    ergebnis = []
    for e in con.execute(
            "SELECT e.*, q.name AS quelle, q.art, q.person_id AS qperson FROM externe_termine e "
            "JOIN kalender_quellen q ON q.id = e.quelle_id "
            "WHERE substr(e.start,1,10) >= ? AND substr(e.start,1,10) <= ? ORDER BY e.start",
            (von.isoformat(), bis.isoformat())):
        schluessel = (e["titel"].strip().lower(), e["start"])
        if schluessel in gesehen:
            continue
        gesehen.add(schluessel)
        tonne = None
        if e["art"] == "muell":
            liste_tonnen = liste_tonnen if liste_tonnen is not None else tonnen(con)
            tonne = tonne_fuer(e["titel"], liste_tonnen) or {"tonne": e["titel"], "farbe": "#78909c", "emoji": "🗑️"}
        ergebnis.append({
            "termin_id": -e["id"], "titel": e["titel"], "beschreibung": e["ort"] or None,
            "datum": e["start"][:10], "start": e["start"], "ende": e["ende"], "ganztaegig": bool(e["ganztaegig"]),
            "personen": None if e["art"] == "muell" or e["qperson"] is None else [e["qperson"]],
            "wiederholung": None, "serie": False, "wichtigkeit": 4, "fahrzeit": None,
            "erinnerung1_min": None, "erinnerung2_min": None,
            "vergangen": regeln.ist_vergangen(e["start"], heute), "aenderbar": False, "loeschbar": False,
            "extern": True, "quelle": e["quelle"], "art": e["art"], "tonne": tonne,
        })
    return ergebnis


def _termin_aus_daten(d):
    """Liest und prüft Termin-Felder (gleiche Grenzen wie die bestehende Eingabemaske)."""
    titel = str(d.get("titel", "")).strip()
    if not titel:
        raise RegelVerstoss(400, "Bitte einen Titel angeben.")
    ganztaegig = bool(d.get("ganztaegig"))
    datum = str(d.get("datum", ""))
    von = "00:00" if ganztaegig else str(d.get("von") or "00:00")
    bis = "23:59" if ganztaegig else str(d.get("bis") or "23:59")
    try:
        start = datetime.fromisoformat(f"{datum}T{von}")
        ende = datetime.fromisoformat(f"{datum}T{bis}")
    except ValueError:
        raise RegelVerstoss(400, "Datum oder Uhrzeit ungültig.")
    if ende < start:
        raise RegelVerstoss(400, "Das Ende liegt vor dem Beginn.")
    wdh = d.get("wiederholung") or None
    if wdh is not None and wdh not in WIEDERHOLUNGEN:
        raise RegelVerstoss(400, "Unbekannte Wiederholung.")
    intervall = d.get("intervall_tage")
    if wdh == "alle_n_tage":
        try:
            intervall = int(intervall)
        except (TypeError, ValueError):
            raise RegelVerstoss(400, "Bitte angeben, alle wie viele Tage.")
        if not 2 <= intervall <= 365:
            raise RegelVerstoss(400, "Intervall: 2 bis 365 Tage.")
    else:
        intervall = None
    wochentage = ",".join(str(x) for x in d.get("wochentage") or [] if str(x) in "0123456" and str(x) != "")
    bis_datum = d.get("wiederholung_bis") or None
    if bis_datum:
        date.fromisoformat(bis_datum)
    personen_ids = d.get("personen")  # None = alle (Familienbalken)
    if personen_ids is not None:
        try:
            personen_ids = sorted({int(x) for x in personen_ids})
        except (TypeError, ValueError):
            raise RegelVerstoss(400, "Personen ungültig.")
        if not personen_ids:
            raise RegelVerstoss(400, "Bitte mindestens eine Person wählen.")
    try:
        wichtigkeit = int(d.get("wichtigkeit", 4))
        e1 = int(d["erinnerung1_min"]) if d.get("erinnerung1_min") not in (None, "") else None
        e2 = int(d["erinnerung2_min"]) if d.get("erinnerung2_min") not in (None, "") else None
        fahrzeit = int(d["fahrzeit"]) if d.get("fahrzeit") not in (None, "") else None
    except (TypeError, ValueError):
        raise RegelVerstoss(400, "Zahl ungültig.")
    if not 1 <= wichtigkeit <= 6:
        raise RegelVerstoss(400, "Wichtigkeit 1 bis 6.")
    if fahrzeit is not None and fahrzeit not in range(10, 125, 5):
        raise RegelVerstoss(400, "Fahrzeit 10 bis 120 Minuten in 5er-Schritten.")
    return {"titel": titel, "beschreibung": str(d.get("beschreibung", "")).strip(), "start": start,
            "ende": ende, "ganztaegig": int(ganztaegig), "wiederholung": wdh, "intervall_tage": intervall,
            "wochentage": wochentage or None, "wiederholung_bis": bis_datum,
            "ferien_pausieren": int(bool(d.get("ferien_pausieren"))), "personen": personen_ids,
            "wichtigkeit": wichtigkeit, "erinnerung1_min": e1, "erinnerung2_min": e2, "fahrzeit": fahrzeit}


def _termin_eintragen(con, t, ersteller_id):
    personen_ids = t["personen"]
    haupt = None if personen_ids is None else personen_ids[0]  # alte Oberfläche zeigt die erste Person
    cur = con.execute(
        "INSERT INTO termine (titel, beschreibung, person_id, start, ende, ganztaegig, wichtigkeit, "
        "erinnerung1_min, erinnerung2_min, erstellt_von, wiederholung, wochentage, wiederholung_bis, "
        "ferien_pausieren, fahrzeit, intervall_tage) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (t["titel"], t["beschreibung"], haupt, t["start"].isoformat(timespec="minutes"),
         t["ende"].isoformat(timespec="minutes"), t["ganztaegig"], t["wichtigkeit"], t["erinnerung1_min"],
         t["erinnerung2_min"], ersteller_id, t["wiederholung"], t["wochentage"], t["wiederholung_bis"],
         t["ferien_pausieren"], t["fahrzeit"], t["intervall_tage"]))
    tid = cur.lastrowid
    if personen_ids is not None and len(personen_ids) > 1:
        con.executemany("INSERT INTO termin_personen VALUES (?, ?)", [(tid, p) for p in personen_ids])
    return tid


def _namen(con, ids):
    if ids is None:
        return "alle"
    return ", ".join(z["name"] for z in con.execute(
        f"SELECT name FROM personen WHERE id IN ({','.join('?' * len(ids))}) ORDER BY name", ids))


@bp.post("/termine")
@angemeldet
def termin_anlegen():
    """Kinder-Termin-Gesetz: direkt eintragen oder als Vorschlag an die Eltern."""
    t = _termin_aus_daten(_daten())
    con = _con()
    art = regeln.termin_anlegen_entscheiden(con, g.ich, t["personen"], t["start"])
    fehler_zeit = bestand().termin_zeit_pruefen(t["start"], t["ganztaegig"], t["wiederholung"],
                                                t["erinnerung1_min"], t["erinnerung2_min"])
    if fehler_zeit:
        raise RegelVerstoss(400, fehler_zeit)
    if art == "direkt":
        tid = _termin_eintragen(con, t, g.ich["id"])
        con.commit()
        _protokoll("hat Termin eingefügt", _namen(con, t["personen"]), t["titel"])
        return jsonify({"art": "direkt", "termin_id": tid}), 201
    daten = dict(t, start=t["start"].isoformat(timespec="minutes"), ende=t["ende"].isoformat(timespec="minutes"))
    cur = con.execute("INSERT INTO event_proposals (ersteller_id, daten_json) VALUES (?, ?)",
                      (g.ich["id"], json.dumps(daten, ensure_ascii=False)))
    con.commit()
    _protokoll("hat Termin vorgeschlagen", _namen(con, t["personen"]), t["titel"])
    _push_an(_eltern_ids(con), f"📅 Vorschlag von {g.ich['name']}",
             f"„{t['titel']}“ am {t['start']:%d.%m.%Y %H:%M} – bitte freigeben", wichtig=True)
    return jsonify({"art": "vorschlag", "vorschlag_id": cur.lastrowid}), 202


def _termin_laden(con, tid):
    t = con.execute("SELECT * FROM termine WHERE id = ?", (tid,)).fetchone()
    if t is None:
        raise RegelVerstoss(404, "Termin nicht gefunden.")
    return t


@bp.patch("/termine/<int:tid>")
@angemeldet
def termin_aendern(tid):
    con = _con()
    alt = _termin_laden(con, tid)
    regeln.termin_aendern_pruefen(con, g.ich, alt)
    d = _daten()
    basis = {"titel": alt["titel"], "beschreibung": alt["beschreibung"], "datum": alt["start"][:10],
             "von": alt["start"][11:16], "bis": alt["ende"][11:16], "ganztaegig": alt["ganztaegig"],
             "wiederholung": alt["wiederholung"], "intervall_tage": alt["intervall_tage"],
             "wochentage": (alt["wochentage"] or "").split(",") if alt["wochentage"] else [],
             "wiederholung_bis": alt["wiederholung_bis"], "ferien_pausieren": alt["ferien_pausieren"],
             "personen": _termin_personen(con, alt), "wichtigkeit": alt["wichtigkeit"],
             "erinnerung1_min": alt["erinnerung1_min"], "erinnerung2_min": alt["erinnerung2_min"],
             "fahrzeit": alt["fahrzeit"]}
    basis.update({k: v for k, v in d.items() if k in basis})
    t = _termin_aus_daten(basis)
    if t["start"].isoformat(timespec="minutes") != alt["start"] and regeln.ist_vergangen(t["start"]):
        raise RegelVerstoss(400, "Ein Termin kann nicht in die Vergangenheit verschoben werden.")
    personen_ids = t["personen"]
    con.execute("UPDATE termine SET titel=?, beschreibung=?, person_id=?, start=?, ende=?, ganztaegig=?, "
                "wichtigkeit=?, erinnerung1_min=?, erinnerung2_min=?, wiederholung=?, wochentage=?, "
                "wiederholung_bis=?, ferien_pausieren=?, fahrzeit=?, intervall_tage=? WHERE id=?",
                (t["titel"], t["beschreibung"], None if personen_ids is None else personen_ids[0],
                 t["start"].isoformat(timespec="minutes"), t["ende"].isoformat(timespec="minutes"),
                 t["ganztaegig"], t["wichtigkeit"], t["erinnerung1_min"], t["erinnerung2_min"],
                 t["wiederholung"], t["wochentage"], t["wiederholung_bis"], t["ferien_pausieren"],
                 t["fahrzeit"], t["intervall_tage"], tid))
    con.execute("DELETE FROM termin_personen WHERE termin_id = ?", (tid,))
    if personen_ids is not None and len(personen_ids) > 1:
        con.executemany("INSERT INTO termin_personen VALUES (?, ?)", [(tid, p) for p in personen_ids])
    con.commit()
    _protokoll("hat Termin geändert", _namen(con, personen_ids), t["titel"], alt["titel"], t["titel"])
    return jsonify({"ok": True})


@bp.delete("/termine/<int:tid>")
@angemeldet
def termin_loeschen(tid):
    """Grundregel 3: nur Eltern (sonst 403). Grundregel 4: Vergangenes bleibt."""
    con = _con()
    regeln.loeschen_pruefen(con, g.ich, "termin")  # erst das Recht – Kinder erfahren nichts über den Termin
    t = _termin_laden(con, tid)
    regeln.loeschen_pruefen(con, g.ich, "termin", t)
    con.execute("DELETE FROM termine WHERE id = ?", (tid,))
    con.commit()
    _protokoll("hat Termin gelöscht", None, t["titel"])
    return jsonify({"ok": True})


@bp.post("/termine/<int:tid>/ausnahme")
@angemeldet
def termin_ausnahme(tid):
    """Ein einzelnes Vorkommen einer Serie absagen oder verschieben (z. B. ein Handball-Training)."""
    con = _con()
    t = _termin_laden(con, tid)
    if not t["wiederholung"]:
        raise RegelVerstoss(400, "Das ist kein Serientermin.")
    if not regeln.darf(con, g.ich, "termine_bearbeiten"):
        raise RegelVerstoss(403, "Du darfst Termine nicht bearbeiten.")
    d = _daten()
    datum = str(d.get("datum", ""))
    art = d.get("art")
    if art not in ("entfaellt", "verschoben"):
        raise RegelVerstoss(400, "Art: entfaellt oder verschoben.")
    if regeln.ist_vergangen(datum):
        raise RegelVerstoss(403, "Vergangene Tage sind schreibgeschützt.")
    neu_start = d.get("neu_start") if art == "verschoben" else None
    neu_ende = d.get("neu_ende") if art == "verschoben" else None
    if art == "verschoben" and (not neu_start or regeln.ist_vergangen(neu_start)):
        raise RegelVerstoss(400, "Bitte einen neuen Zeitpunkt ab heute angeben.")
    con.execute("INSERT OR REPLACE INTO termin_ausnahmen VALUES (?, ?, ?, ?, ?)",
                (tid, datum, art, neu_start, neu_ende))
    con.commit()
    _protokoll("hat Serientermin " + ("abgesagt" if art == "entfaellt" else "verschoben"), None,
               f"{t['titel']} am {datum}")
    return jsonify({"ok": True})


# ---------------------------------------------------------------------------
# Termin-Vorschläge (Grundregel 2)
# ---------------------------------------------------------------------------

def _vorschlag_json(con, z):
    d = json.loads(z["daten_json"])
    return {"id": z["id"], "status": z["status"], "erstellt": z["erstellt"],
            "ersteller": {"id": z["ersteller_id"], "name": z["ersteller_name"]},
            "titel": d["titel"], "start": d["start"], "ende": d["ende"], "personen": d["personen"],
            "personen_namen": _namen(con, d["personen"]), "termin_id": z["termin_id"],
            "antwort": z["antwort"] if "antwort" in z.keys() else None}


@bp.get("/vorschlaege")
@angemeldet
def vorschlaege():
    """Eltern sehen alle, Kinder nur ihre eigenen."""
    con = _con()
    status = request.args.get("status", "offen")
    sql = ("SELECT v.*, p.name AS ersteller_name FROM event_proposals v "
           "JOIN personen p ON p.id = v.ersteller_id WHERE v.status = ?")
    args = [status]
    if not regeln.darf(con, g.ich, "vorschlaege_entscheiden"):
        sql += " AND v.ersteller_id = ?"
        args.append(g.ich["id"])
    return jsonify([_vorschlag_json(con, z) for z in con.execute(sql + " ORDER BY v.erstellt", args)])


def _vorschlag_offen(con, vid):
    if not regeln.darf(con, g.ich, "vorschlaege_entscheiden"):
        raise RegelVerstoss(403, "Nur Eltern entscheiden über Vorschläge.")
    z = con.execute("SELECT v.*, p.name AS ersteller_name FROM event_proposals v "
                    "JOIN personen p ON p.id = v.ersteller_id WHERE v.id = ?", (vid,)).fetchone()
    if z is None:
        raise RegelVerstoss(404, "Vorschlag nicht gefunden.")
    if z["status"] != "offen":
        raise RegelVerstoss(409, "Über diesen Vorschlag wurde schon entschieden.")
    return z


@bp.post("/vorschlaege/<int:vid>/annehmen")
@angemeldet
def vorschlag_annehmen(vid):
    """1-Klick-Freigabe: Termin wird angelegt, das Kind bekommt Bescheid."""
    con = _con()
    z = _vorschlag_offen(con, vid)
    d = json.loads(z["daten_json"])
    d["start"], d["ende"] = datetime.fromisoformat(d["start"]), datetime.fromisoformat(d["ende"])
    if regeln.ist_vergangen(d["start"]):
        raise RegelVerstoss(409, "Der Termin liegt inzwischen in der Vergangenheit.")
    tid = _termin_eintragen(con, d, z["ersteller_id"])
    con.execute("UPDATE event_proposals SET status='angenommen', entschieden_von=?, "
                "entschieden_am=datetime('now','localtime'), termin_id=? WHERE id=?", (g.ich["id"], tid, vid))
    con.commit()
    _protokoll("hat Vorschlag freigegeben", z["ersteller_name"], d["titel"])
    _push_an([z["ersteller_id"]], "✅ Termin freigegeben", f"„{d['titel']}“ steht jetzt im Kalender.")
    return jsonify({"ok": True, "termin_id": tid})


@bp.post("/vorschlaege/<int:vid>/ablehnen")
@angemeldet
def vorschlag_ablehnen(vid):
    con = _con()
    z = _vorschlag_offen(con, vid)
    titel = json.loads(z["daten_json"])["titel"]
    # 29.11.2026 (B1): optionaler Grund („Da sind wir bei Oma“) – das Kind sieht ihn in der Liste und in der Nachricht
    antwort = str((request.get_json(silent=True) or {}).get("antwort") or "").strip()[:200] or None
    con.execute("UPDATE event_proposals SET status='abgelehnt', entschieden_von=?, "
                "entschieden_am=datetime('now','localtime'), antwort=? WHERE id=?", (g.ich["id"], antwort, vid))
    con.commit()
    _protokoll("hat Vorschlag abgelehnt", z["ersteller_name"], titel)
    _push_an([z["ersteller_id"]], "Termin nicht freigegeben",
             f"„{titel}“ wurde abgelehnt." + (f" Grund: {antwort}" if antwort else ""))
    return jsonify({"ok": True})


# ---------------------------------------------------------------------------
# Aufgaben
# ---------------------------------------------------------------------------

def _ampel(a, jetzt, gelb_std=60, rot_std=0):
    """Ampel (F4): Grün = erledigt/im Plan, Gelb = Erinnerung fällig, Rot = überfällig.

    Zeitgrenzen je Aufgabe (gelb_ab_min / rot_ab_min) oder aus den Einstellungen
    (ampel_gelb_min / ampel_rot_min). Geschlummert = Gelb bis zum Ende des Schlummerns.
    """
    if a["erledigt"]:
        return "gruen"
    if a["schlummer_bis"] and a["schlummer_bis"] > jetzt.isoformat(timespec="seconds"):
        return "gelb"
    faellig = datetime.fromisoformat(f"{a['faellig']}T{a['uhrzeit'] or '23:59'}")
    rot = timedelta(minutes=a["rot_ab_min"] if a["rot_ab_min"] is not None else rot_std)
    gelb = timedelta(minutes=a["gelb_ab_min"] if a["gelb_ab_min"] is not None else gelb_std)
    if jetzt > faellig + rot:
        return "rot"
    if jetzt > faellig - gelb:
        return "gelb"
    return "gruen"


@bp.get("/aufgaben")
@angemeldet
def aufgaben():
    con = _con()
    jetzt = datetime.now()
    sql = ("SELECT a.*, p.name AS pname FROM aufgaben a LEFT JOIN personen p ON p.id = a.person_id "
           "WHERE (a.erledigt = 0 OR date(a.erledigt_am) >= date('now','localtime','-1 day'))")
    args = []
    if request.args.get("person"):
        sql += " AND (a.person_id = ? OR a.person_id IS NULL)"
        args.append(int(request.args["person"]))
    liste = []
    gelb_std = _einstellung_zahl(con, "ampel_gelb_min", 60, 0, 24 * 60)
    rot_std = _einstellung_zahl(con, "ampel_rot_min", 0, 0, 24 * 60)
    punkte_an = _punkte_an(con)   # 29.11.2026: Modul „⭐ Punkte“ aus → 0 Punkte zeigen
    for a in con.execute(sql + " ORDER BY a.erledigt, a.faellig, a.uhrzeit", args):
        eingefroren = bool(a["erledigt"] and a["erledigt_am"] and regeln.ist_vergangen(a["erledigt_am"]))
        try:
            regeln.abhaken_pruefen(con, g.ich, a)
            darf_abhaken = a["person_id"] is not None and not a["erledigt"]
        except RegelVerstoss:
            darf_abhaken = False
        liste.append({"id": a["id"], "titel": a["titel"], "beschreibung": a["beschreibung"],
                      "person_id": a["person_id"], "person": a["pname"], "frei": bool(a["frei"]),
                      "faellig": a["faellig"], "uhrzeit": a["uhrzeit"], "punkte": a["punkte"] if punkte_an else 0,
                      "punkte_an": punkte_an,
                      "erledigt": bool(a["erledigt"]), "erledigt_am": a["erledigt_am"],
                      "ampel": _ampel(a, jetzt, gelb_std, rot_std), "schlummer_bis": a["schlummer_bis"],
                      "darf_schlummern": darf_abhaken, "eingefroren": eingefroren, "darf_abhaken": darf_abhaken,
                      "loeschbar": regeln.darf(con, g.ich, "aufgaben_loeschen") and not eingefroren})
    return jsonify(liste)


@bp.post("/aufgaben/<int:aid>/erledigt")
@angemeldet
def aufgabe_erledigt(aid):
    """Abhaken wie in der bestehenden App (Punkte, Folgeaufgabe) + Eltern-Push mit Zeitstempel."""
    B = bestand()
    con = _con()
    a = con.execute("SELECT * FROM aufgaben WHERE id = ?", (aid,)).fetchone()
    if a is None:
        raise RegelVerstoss(404, "Aufgabe nicht gefunden.")
    if a["person_id"] is None:
        raise RegelVerstoss(409, "Diese freie Aufgabe muss erst jemand übernehmen.")
    regeln.abhaken_pruefen(con, g.ich, a)
    if a["erledigt"]:
        return jsonify({"ok": True, "schon_erledigt": True})
    B.sperre(con)
    cur = con.execute("UPDATE aufgaben SET erledigt = 1, erledigt_am = datetime('now','localtime') "
                      "WHERE id = ? AND erledigt = 0", (aid,))
    gewonnen = cur.rowcount == 1  # Doppel-Tipp zählt nur einmal
    if gewonnen:
        f = getattr(B, "punkte_aufgabe_gutschrift", None)   # 29.11.: nur, was zu dieser Aufgabe noch fehlt
        menge = f(con, aid, a["punkte"], a["person_id"]) if f else a["punkte"]
        B.punkte_bewegen(con, a["person_id"], menge, a["titel"], "aufgabe", g.ich["name"], aid)
    con.commit()
    if not gewonnen:
        return jsonify({"ok": True, "schon_erledigt": True})
    zeitpunkt = datetime.now()
    besitzer = _person_zeile(con, a["person_id"])
    _protokoll("hat Aufgabe abgehakt", besitzer["name"], a["titel"], None,
               zeitpunkt.isoformat(timespec="seconds"))
    if a["wiederholung"]:
        nd = B.naechstes_datum(a["faellig"], a["wiederholung"])
        if nd:
            cur = con.execute(
                "INSERT INTO aufgaben (titel, beschreibung, person_id, faellig, uhrzeit, punkte, erstellt_am, "
                "erstellt_von, wiederholung, frei) VALUES (?, ?, ?, ?, ?, ?, datetime('now','localtime'), ?, ?, ?)",
                (a["titel"], a["beschreibung"], None if a["frei"] else a["person_id"], nd.isoformat(),
                 a["uhrzeit"], a["punkte"], a["erstellt_von"], a["wiederholung"], a["frei"]))
            con.execute("UPDATE aufgaben SET folge_id = ? WHERE id = ?", (cur.lastrowid, aid))
            con.commit()
    gesendet = 0
    if g.ich["rolle"] == "kind":  # Grundregel 3: Eltern erfahren es sofort, mit exaktem Zeitstempel
        titel, text = regeln.abhak_nachricht(g.ich["name"], a["titel"], zeitpunkt)
        gesendet = _push_an(_eltern_ids(con), titel, text)
    punkte_an = _punkte_an(con)   # AUS: punkte_bewegen hat nichts gebucht
    return jsonify({"ok": True, "punkte": a["punkte"] if punkte_an else 0, "punkte_an": punkte_an,
                    "zeitpunkt": zeitpunkt.isoformat(timespec="seconds"),
                    "push_gesendet": gesendet})


@bp.post("/aufgaben/<int:aid>/schlummern")
@angemeldet
def aufgabe_schlummern(aid):
    """Ampel: Erinnerung 15 Minuten schlummern (einstellbar über ampel_schlummer_min)."""
    con = _con()
    a = con.execute("SELECT * FROM aufgaben WHERE id = ?", (aid,)).fetchone()
    if a is None:
        raise RegelVerstoss(404, "Aufgabe nicht gefunden.")
    if a["person_id"] is None:
        raise RegelVerstoss(409, "Diese freie Aufgabe muss erst jemand übernehmen.")
    regeln.abhaken_pruefen(con, g.ich, a)  # wer abhaken darf, darf auch schlummern
    if a["erledigt"]:
        raise RegelVerstoss(409, "Die Aufgabe ist schon erledigt.")
    minuten = _einstellung_zahl(con, "ampel_schlummer_min", 15, 1, 120)
    bis = (datetime.now() + timedelta(minutes=minuten)).isoformat(timespec="seconds")
    con.execute("UPDATE aufgaben SET schlummer_bis = ? WHERE id = ?", (bis, aid))
    con.commit()
    _protokoll("hat Erinnerung geschlummert", _person_zeile(con, a["person_id"])["name"], a["titel"], None, bis)
    return jsonify({"ok": True, "schlummer_bis": bis, "minuten": minuten})


@bp.delete("/aufgaben/<int:aid>")
@angemeldet
def aufgabe_loeschen(aid):
    con = _con()
    regeln.loeschen_pruefen(con, g.ich, "aufgabe")
    a = con.execute("SELECT * FROM aufgaben WHERE id = ?", (aid,)).fetchone()
    if a is None:
        raise RegelVerstoss(404, "Aufgabe nicht gefunden.")
    regeln.loeschen_pruefen(con, g.ich, "aufgabe", a)
    con.execute("DELETE FROM aufgaben WHERE id = ?", (aid,))
    con.commit()
    _protokoll("hat Aufgabe gelöscht", None, a["titel"])
    return jsonify({"ok": True})


# ---------------------------------------------------------------------------
# Module (Grundregel 1) und Protokoll (Grundregel 5)
# ---------------------------------------------------------------------------

@bp.patch("/module/<schluessel>")
@angemeldet
@nur_eltern
def modul_schalten(schluessel):
    con = _con()
    aktiv = bool(_daten().get("aktiv"))
    regeln.modul_schalten_pruefen(con, schluessel, aktiv)
    con.execute("UPDATE module SET aktiv = ? WHERE schluessel = ?", (int(aktiv), schluessel))
    con.commit()
    _protokoll("hat Modul " + ("eingeschaltet" if aktiv else "ausgeschaltet"), None, schluessel)
    return jsonify({"ok": True})


@bp.get("/protokoll")
@angemeldet
@nur_eltern
def protokoll():
    con = _con()
    try:
        anzahl = max(1, min(500, int(request.args.get("anzahl", 100))))
    except ValueError:
        anzahl = 100
    zeilen = [dict(z) for z in con.execute("SELECT * FROM historie ORDER BY id DESC LIMIT ?", (anzahl,))]
    return jsonify(zeilen)


@bp.get("/protokoll/pruefen")
@angemeldet
@nur_eltern
def protokoll_pruefen():
    con = _con()
    neu = audit.versiegeln(con)
    con.commit()
    befunde = audit.pruefen(con)
    return jsonify({"neu_versiegelt": neu, "in_ordnung": not befunde, "befunde": befunde})

"""Verwaltung: Kompetenz-Matrix, Module, Gäste-/Opa-Modus, Hinweis-Karten, Einstellungszentrale.

ZWECK:          Schnittstelle für die Einstellungszentrale (Eltern) und den Gäste-Modus.
VERANTWORTUNG:  Rechte je Rolle/Person ändern (feste Rechte bleiben fest), Module schalten, Gäste mit
                eigener, nur lesender Sitzung, Hinweis-Karten, Gäste-Notizen mit Eltern-Push,
                ausgewählte Einstellungen mit Prüfung, Export der Einstellungen ohne Geheimnisse.
ZUSAMMENSPIEL:  Hängt an dem Blueprint aus api.py (/api/v1) und nutzt dessen Hilfen. Regeln: regeln.py.
GRUNDREGELN:    1 (Kalender bleibt fest), 3 (Gäste können nichts löschen – sie haben gar keine
                Schreibwege außer der Notiz), 5 (alles im Protokoll), 6 (Gast-Sitzung endet mit dem
                Schoner), 7 (Rechte, Module, Gäste-Hinweise in der Datenbank).
"""

import re
import secrets
from datetime import date, datetime, timedelta
from functools import wraps

from flask import g, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from . import regeln
from .api import (_con, _daten, _einstellung, _einstellung_zahl, _eltern_ids, _person_json, _person_zeile,
                  _protokoll, _push_an, _tage, angemeldet, bp)
from .regeln import RegelVerstoss

GAST_ARTEN = ("opa", "oma", "babysitter", "gast")


def verwalter(f):
    """Nur mit dem Recht 'einstellungen_verwalten' (Startwert: Eltern)."""
    @wraps(f)
    def huelle(*args, **kwargs):
        if not regeln.darf(_con(), g.ich, "einstellungen_verwalten"):
            raise RegelVerstoss(403, "Nur für Eltern.")
        return f(*args, **kwargs)
    return huelle


# ---------------------------------------------------------------------------
# Kompetenz-Matrix (D7, Grundregel 7)
# ---------------------------------------------------------------------------

@bp.get("/rechte")
@angemeldet
@verwalter
def rechte_matrix():
    con = _con()
    rechte = [dict(z) for z in con.execute("SELECT * FROM rechte ORDER BY fest DESC, schluessel")]
    rollen = {}
    for z in con.execute("SELECT * FROM rollen_rechte"):
        rollen.setdefault(z["rolle"], {})[z["recht"]] = bool(z["erlaubt"])
    personen = []
    for p in con.execute("SELECT * FROM personen WHERE coalesce(archiviert, 0) = 0 ORDER BY id"):
        eigen = {z["recht"]: bool(z["erlaubt"]) for z in con.execute(
            "SELECT recht, erlaubt FROM person_rechte WHERE person_id = ?", (p["id"],))}
        personen.append({"person": _person_json(p), "eigen": eigen,
                         "wirksam": {r["schluessel"]: regeln.darf(con, p, r["schluessel"]) for r in rechte}})
    return jsonify({"rechte": rechte, "rollen": rollen, "personen": personen})


@bp.put("/rechte/person/<int:pid>/<recht>")
@angemeldet
@verwalter
def recht_person(pid, recht):
    """erlaubt: true/false = Ausnahme für diese Person, null = wieder wie die Rolle."""
    con = _con()
    p = _person_zeile(con, pid)
    r = con.execute("SELECT * FROM rechte WHERE schluessel = ?", (recht,)).fetchone()
    if p is None or r is None:
        raise RegelVerstoss(404, "Person oder Recht unbekannt.")
    if r["fest"]:
        raise RegelVerstoss(403, "Dieses Recht ist durch eine Grundregel festgelegt.")
    erlaubt = _daten().get("erlaubt")
    if recht == "einstellungen_verwalten" and p["ist_papa"] and erlaubt is False:
        raise RegelVerstoss(403, "Papa behält die Verwaltung (Schutz vor Aussperren).")
    if erlaubt is None:
        con.execute("DELETE FROM person_rechte WHERE person_id = ? AND recht = ?", (pid, recht))
    else:
        con.execute("INSERT OR REPLACE INTO person_rechte VALUES (?, ?, ?)", (pid, recht, int(bool(erlaubt))))
    con.commit()
    _protokoll("hat Recht geändert", p["name"], recht, None,
               "wie Rolle" if erlaubt is None else ("erlaubt" if erlaubt else "verboten"))
    return jsonify({"ok": True, "wirksam": regeln.darf(con, p, recht)})


@bp.put("/rechte/rolle/<rolle>/<recht>")
@angemeldet
@verwalter
def recht_rolle(rolle, recht):
    con = _con()
    if rolle not in ("eltern", "kind"):
        raise RegelVerstoss(404, "Unbekannte Rolle.")
    r = con.execute("SELECT * FROM rechte WHERE schluessel = ?", (recht,)).fetchone()
    if r is None:
        raise RegelVerstoss(404, "Recht unbekannt.")
    if r["fest"]:
        raise RegelVerstoss(403, "Dieses Recht ist durch eine Grundregel festgelegt.")
    erlaubt = bool(_daten().get("erlaubt"))
    con.execute("INSERT OR REPLACE INTO rollen_rechte VALUES (?, ?, ?)", (rolle, recht, int(erlaubt)))
    con.commit()
    _protokoll("hat Rollenrecht geändert", rolle, recht, None, "erlaubt" if erlaubt else "verboten")
    return jsonify({"ok": True})


# ---------------------------------------------------------------------------
# Module (Grundregel 1)
# ---------------------------------------------------------------------------

@bp.get("/module")
def module_liste():
    con = _con()
    return jsonify([dict(z) for z in con.execute("SELECT * FROM module ORDER BY position")])


# ---------------------------------------------------------------------------
# Gäste-/Opa-Modus (D5)
# ---------------------------------------------------------------------------

def _gast_json(con, z, voll=False):
    d = {"id": z["id"], "name": z["name"], "art": z["art"], "emoji": z["emoji"], "hat_pin": bool(z["pin_hash"])}
    if voll:
        d["aktiv"] = bool(z["aktiv"])
        d["spalten"] = [s["person_id"] for s in con.execute(
            "SELECT person_id FROM gaeste_spalten WHERE gast_id = ? ORDER BY person_id", (z["id"],))]
    return d


@bp.get("/gaeste")
def gaeste_oeffentlich():
    """Kacheln für den Wandbildschirm (ohne Geheimnisse)."""
    con = _con()
    return jsonify([_gast_json(con, z) for z in con.execute("SELECT * FROM gaeste WHERE aktiv = 1 ORDER BY id")])


@bp.get("/gaeste/alle")
@angemeldet
@verwalter
def gaeste_alle():
    con = _con()
    return jsonify([_gast_json(con, z, True) for z in con.execute("SELECT * FROM gaeste ORDER BY id")])


def _gast_felder(d, neu):
    felder = {}
    if neu or "name" in d:
        name = str(d.get("name", "")).strip()
        if not name:
            raise RegelVerstoss(400, "Bitte einen Namen angeben.")
        felder["name"] = name[:40]
    if "art" in d or neu:
        art = d.get("art", "gast")
        if art not in GAST_ARTEN:
            raise RegelVerstoss(400, "Art: opa, oma, babysitter oder gast.")
        felder["art"] = art
    if "emoji" in d:
        felder["emoji"] = str(d["emoji"])[:8] or "🧓"
    if "aktiv" in d:
        felder["aktiv"] = int(bool(d["aktiv"]))
    if "pin" in d:
        pin = d["pin"]
        if pin in (None, ""):
            felder["pin_hash"] = None
        elif not (isinstance(pin, str) and pin.isdigit() and 4 <= len(pin) <= 8):
            raise RegelVerstoss(400, "PIN: 4 bis 8 Ziffern.")
        else:
            felder["pin_hash"] = generate_password_hash(pin)
    return felder


def _spalten_setzen(con, gid, spalten):
    if spalten is None:
        return
    try:
        ids = {int(x) for x in spalten}
    except (TypeError, ValueError):
        raise RegelVerstoss(400, "Spalten ungültig.")
    con.execute("DELETE FROM gaeste_spalten WHERE gast_id = ?", (gid,))
    con.executemany("INSERT INTO gaeste_spalten VALUES (?, ?)", [(gid, p) for p in sorted(ids)])


@bp.post("/gaeste")
@angemeldet
@verwalter
def gast_anlegen():
    d = _daten()
    f = _gast_felder(d, True)
    con = _con()
    cur = con.execute(f"INSERT INTO gaeste ({', '.join(f)}) VALUES ({', '.join('?' * len(f))})", tuple(f.values()))
    _spalten_setzen(con, cur.lastrowid, d.get("spalten", []))
    con.commit()
    _protokoll("hat Gast angelegt", None, f["name"])
    return jsonify(_gast_json(con, con.execute("SELECT * FROM gaeste WHERE id = ?", (cur.lastrowid,)).fetchone(), True)), 201


@bp.patch("/gaeste/<int:gid>")
@angemeldet
@verwalter
def gast_aendern(gid):
    d = _daten()
    con = _con()
    z = con.execute("SELECT * FROM gaeste WHERE id = ?", (gid,)).fetchone()
    if z is None:
        raise RegelVerstoss(404, "Gast nicht gefunden.")
    f = _gast_felder(d, False)
    if f:
        con.execute(f"UPDATE gaeste SET {', '.join(k + ' = ?' for k in f)} WHERE id = ?", (*f.values(), gid))
    _spalten_setzen(con, gid, d.get("spalten"))
    if f.get("aktiv") == 0 or "pin_hash" in f:  # Sperren/PIN-Wechsel beendet laufende Gast-Sitzungen
        con.execute("UPDATE familyos_gast_sitzungen SET beendet = datetime('now','localtime'), grund = 'geändert' "
                    "WHERE gast_id = ? AND beendet IS NULL", (gid,))
    con.commit()
    _protokoll("hat Gast geändert", None, z["name"])
    return jsonify(_gast_json(con, con.execute("SELECT * FROM gaeste WHERE id = ?", (gid,)).fetchone(), True))


@bp.delete("/gaeste/<int:gid>")
@angemeldet
@verwalter
def gast_loeschen(gid):
    con = _con()
    z = con.execute("SELECT * FROM gaeste WHERE id = ?", (gid,)).fetchone()
    if z is None:
        raise RegelVerstoss(404, "Gast nicht gefunden.")
    con.execute("DELETE FROM gaeste WHERE id = ?", (gid,))
    con.commit()
    _protokoll("hat Gast entfernt", None, z["name"])
    return jsonify({"ok": True})


def _gast_sitzung(con):
    token = session.get("fos_gast")
    if not token:
        return None
    s = con.execute("SELECT * FROM familyos_gast_sitzungen WHERE token = ?", (token,)).fetchone()
    if s is None or s["beendet"]:
        return None
    minuten = _einstellung_zahl(con, "api_sitzung_minuten", 30, 1, 24 * 60)
    if datetime.now() - datetime.fromisoformat(s["letzte_aktivitaet"]) > timedelta(minutes=minuten):
        con.execute("UPDATE familyos_gast_sitzungen SET beendet = datetime('now','localtime'), grund = 'Zeitablauf' "
                    "WHERE token = ?", (token,))
        con.commit()
        return None
    gast = con.execute("SELECT * FROM gaeste WHERE id = ? AND aktiv = 1", (s["gast_id"],)).fetchone()
    if gast is None:
        return None
    con.execute("UPDATE familyos_gast_sitzungen SET letzte_aktivitaet = datetime('now','localtime') WHERE token = ?",
                (token,))
    con.commit()
    return gast


def gast_noetig(f):
    @wraps(f)
    def huelle(*args, **kwargs):
        con = _con()
        gast = _gast_sitzung(con)
        if gast is None:
            session.pop("fos_gast", None)
            raise RegelVerstoss(401, "Bitte als Gast anmelden.")
        g.gast = gast
        return f(*args, **kwargs)
    return huelle


@bp.post("/gast/anmelden")
def gast_anmelden():
    """Gast-Kachel antippen (optional mit Gäste-PIN, Sperre nach 3 Fehlversuchen für 5 Minuten)."""
    d = _daten()
    con = _con()
    try:
        gast = con.execute("SELECT * FROM gaeste WHERE id = ? AND aktiv = 1", (int(d.get("gast_id")),)).fetchone()
    except (TypeError, ValueError):
        gast = None
    if gast is None:
        raise RegelVerstoss(404, "Gast nicht gefunden.")
    jetzt = datetime.now()
    if gast["pin_gesperrt_bis"] and datetime.fromisoformat(gast["pin_gesperrt_bis"]) > jetzt:
        raise RegelVerstoss(429, "Zu viele falsche Versuche. Bitte 5 Minuten warten.")
    if gast["pin_hash"] and not check_password_hash(gast["pin_hash"], str(d.get("pin", ""))):
        fehler = gast["pin_fehler"] + 1
        sperre = (jetzt + timedelta(minutes=5)).isoformat(timespec="seconds") if fehler >= 3 else None
        con.execute("UPDATE gaeste SET pin_fehler = ?, pin_gesperrt_bis = ? WHERE id = ?",
                    (0 if sperre else fehler, sperre, gast["id"]))
        con.execute("INSERT INTO historie (benutzer, aktion, betroffen, objekt) VALUES (?, ?, ?, ?)",
                    (gast["name"], "Gäste-PIN falsch", None, f"Gerät {request.remote_addr}"))
        con.commit()
        raise RegelVerstoss(401, "PIN falsch.")
    token = secrets.token_urlsafe(24)
    con.execute("UPDATE gaeste SET pin_fehler = 0, pin_gesperrt_bis = NULL WHERE id = ?", (gast["id"],))
    con.execute("INSERT INTO familyos_gast_sitzungen (token, gast_id) VALUES (?, ?)", (token, gast["id"]))
    con.execute("INSERT INTO historie (benutzer, aktion, betroffen, objekt) VALUES (?, ?, ?, ?)",
                (gast["name"], "Gäste-Modus geöffnet", None, f"Gerät {request.remote_addr}"))
    con.commit()
    session["fos_gast"] = token
    return jsonify({"gast": _gast_json(con, gast)})


@bp.post("/gast/abmelden")
def gast_abmelden():
    con = _con()
    token = session.pop("fos_gast", None)
    if token:
        con.execute("UPDATE familyos_gast_sitzungen SET beendet = datetime('now','localtime'), grund = ? "
                    "WHERE token = ? AND beendet IS NULL", (str((request.get_json(silent=True) or {}).get("grund", "Fertig")), token))
        con.commit()
    return jsonify({"ok": True})


@bp.get("/gast/ansicht")
@gast_noetig
def gast_ansicht():
    """Nur Lesen: freigegebene Spalten, Familientermine, Hinweis-Karten."""
    con = _con()
    gast = g.gast
    spalten = [z["person_id"] for z in con.execute("SELECT person_id FROM gaeste_spalten WHERE gast_id = ?", (gast["id"],))]
    personen = [_person_json(p) for p in con.execute(
        f"SELECT * FROM personen WHERE id IN ({','.join('?' * len(spalten)) or 'NULL'}) ORDER BY id", spalten)]
    karten = [dict(z) for z in con.execute(
        "SELECT id, titel, text, emoji FROM hinweis_karten WHERE gast_id IS NULL OR gast_id = ? "
        "ORDER BY reihenfolge, id", (gast["id"],))]
    heute = date.today()
    bis = heute + timedelta(days=6)
    std_land = _einstellung(con, "ferien_land", "DE-NW")
    termine = []
    for t in con.execute(
            "SELECT t.*, p.ferien_land AS pland FROM termine t LEFT JOIN personen p ON p.id = t.person_id "
            "WHERE substr(t.start,1,10) <= ? AND (substr(t.ende,1,10) >= ? OR length(coalesce(t.wiederholung,'')) > 0)",
            (bis.isoformat(), heute.isoformat())):
        ids = [z["person_id"] for z in con.execute("SELECT person_id FROM termin_personen WHERE termin_id = ?", (t["id"],))]
        ids = ids or ([t["person_id"]] if t["person_id"] is not None else None)
        if ids is not None and not set(ids) & set(spalten):
            continue  # nicht freigegebene Personen bleiben verborgen
        sichtbar = None if ids is None else [i for i in ids if i in spalten]
        ausnahmen = {z["datum"]: z["art"] for z in con.execute("SELECT datum, art FROM termin_ausnahmen WHERE termin_id = ?", (t["id"],))}
        for tag in _tage(con, t, heute, bis, std_land):
            if ausnahmen.get(tag.isoformat()) == "entfaellt":
                continue
            start = datetime.combine(tag, datetime.fromisoformat(t["start"]).time())
            termine.append({"titel": t["titel"], "start": start.isoformat(timespec="minutes"),
                            "ganztaegig": bool(t["ganztaegig"]), "personen": sichtbar})
    termine.sort(key=lambda x: x["start"])
    return jsonify({"gast": _gast_json(con, gast), "personen": personen, "hinweise": karten, "termine": termine})


@bp.post("/gast/notiz")
@gast_noetig
def gast_notiz():
    """Rückmelde-Notiz an die Eltern (ntfy-Info + Protokoll)."""
    text = str(_daten().get("text", "")).strip()
    if not text:
        raise RegelVerstoss(400, "Bitte etwas schreiben.")
    con = _con()
    gast = g.gast
    con.execute("INSERT INTO gast_notizen (gast_id, gast_name, text) VALUES (?, ?, ?)", (gast["id"], gast["name"], text[:1000]))
    con.execute("INSERT INTO historie (benutzer, aktion, betroffen, objekt) VALUES (?, ?, ?, ?)",
                (gast["name"], "Gäste-Notiz an die Eltern", None, text[:200]))
    con.commit()
    gesendet = _push_an(_eltern_ids(con), f"📝 Nachricht von {gast['name']}", text[:300])
    return jsonify({"ok": True, "push_gesendet": gesendet}), 201


@bp.get("/gast-notizen")
@angemeldet
@verwalter
def gast_notizen():
    con = _con()
    return jsonify([dict(z) for z in con.execute("SELECT * FROM gast_notizen ORDER BY id DESC LIMIT 100")])


@bp.post("/gast-notizen/gelesen")
@angemeldet
@verwalter
def gast_notizen_gelesen():
    con = _con()
    con.execute("UPDATE gast_notizen SET gelesen = 1 WHERE gelesen = 0")
    con.commit()
    return jsonify({"ok": True})


# ---------------------------------------------------------------------------
# Hinweis-Karten (D5) – Abholzeiten, Allergien, WLAN, Notfallnummern …
# ---------------------------------------------------------------------------

@bp.get("/hinweise")
@angemeldet
@verwalter
def hinweise():
    con = _con()
    return jsonify([dict(z) for z in con.execute("SELECT * FROM hinweis_karten ORDER BY reihenfolge, id")])


def _hinweis_felder(d, neu):
    f = {}
    for feld, laenge in (("titel", 80), ("text", 2000)):
        if neu or feld in d:
            wert = str(d.get(feld, "")).strip()
            if not wert:
                raise RegelVerstoss(400, "Titel und Text angeben.")
            f[feld] = wert[:laenge]
    if "emoji" in d:
        f["emoji"] = str(d["emoji"])[:8] or "📌"
    if "reihenfolge" in d:
        f["reihenfolge"] = int(d["reihenfolge"])
    if "gast_id" in d:
        f["gast_id"] = None if d["gast_id"] in (None, "") else int(d["gast_id"])
    return f


@bp.post("/hinweise")
@angemeldet
@verwalter
def hinweis_anlegen():
    f = _hinweis_felder(_daten(), True)
    con = _con()
    cur = con.execute(f"INSERT INTO hinweis_karten ({', '.join(f)}) VALUES ({', '.join('?' * len(f))})", tuple(f.values()))
    con.commit()
    _protokoll("hat Hinweis-Karte angelegt", None, f["titel"])
    return jsonify(dict(con.execute("SELECT * FROM hinweis_karten WHERE id = ?", (cur.lastrowid,)).fetchone())), 201


@bp.patch("/hinweise/<int:hid>")
@angemeldet
@verwalter
def hinweis_aendern(hid):
    f = _hinweis_felder(_daten(), False)
    con = _con()
    if con.execute("SELECT 1 FROM hinweis_karten WHERE id = ?", (hid,)).fetchone() is None:
        raise RegelVerstoss(404, "Karte nicht gefunden.")
    if f:
        con.execute(f"UPDATE hinweis_karten SET {', '.join(k + ' = ?' for k in f)} WHERE id = ?", (*f.values(), hid))
        con.commit()
    _protokoll("hat Hinweis-Karte geändert", None, f.get("titel", str(hid)))
    return jsonify(dict(con.execute("SELECT * FROM hinweis_karten WHERE id = ?", (hid,)).fetchone()))


@bp.delete("/hinweise/<int:hid>")
@angemeldet
@verwalter
def hinweis_loeschen(hid):
    con = _con()
    z = con.execute("SELECT titel FROM hinweis_karten WHERE id = ?", (hid,)).fetchone()
    if z is None:
        raise RegelVerstoss(404, "Karte nicht gefunden.")
    con.execute("DELETE FROM hinweis_karten WHERE id = ?", (hid,))
    con.commit()
    _protokoll("hat Hinweis-Karte gelöscht", None, z["titel"])
    return jsonify({"ok": True})


# ---------------------------------------------------------------------------
# Einstellungszentrale: ausgewählte Werte mit Prüfung, Export ohne Geheimnisse
# ---------------------------------------------------------------------------

LAENDER = ("DE-BW", "DE-BY", "DE-BE", "DE-BB", "DE-HB", "DE-HH", "DE-HE", "DE-MV", "DE-NI", "DE-NW", "DE-RP",
           "DE-SL", "DE-SN", "DE-ST", "DE-SH", "DE-TH")

# Kategorien der Emoji-Auswahl (App: bausteine/emoji_auswahl.dart) – Eltern können sie für Kinder ausblenden (D9)
EMOJI_KATEGORIEN = ("gesichter", "gesten", "tiere", "essen", "feiern", "sport", "reisen", "natur", "dinge", "symbole")

# Schlüssel → (Prüfung, Beschreibung). Nur diese Werte sind über die Zentrale änderbar.
EINSTELLBAR = {
    "schoner_aktiv": (lambda v: v in ("0", "1"), "Bildschirmschoner an/aus"),
    "schoner_start": (lambda v: v.isdigit() and 30 <= int(v) <= 3600, "Sekunden bis zum Bildschirmschoner (30–3600)"),
    "ampel_gelb_min": (lambda v: v.isdigit() and 0 <= int(v) <= 1440, "Gelb: Minuten vor Fälligkeit"),
    "ampel_rot_min": (lambda v: v.isdigit() and 0 <= int(v) <= 1440, "Rot: Minuten nach Fälligkeit"),
    "ampel_schlummer_min": (lambda v: v.isdigit() and 1 <= int(v) <= 120, "Schlummern in Minuten"),
    "historie_tage": (lambda v: v.isdigit() and 7 <= int(v) <= 365, "Protokoll aufbewahren (Tage, 7–365)"),
    "api_sitzung_minuten": (lambda v: v.isdigit() and 1 <= int(v) <= 1440, "Abmeldung ohne Aktivität (Minuten)"),
    "ferien_land": (lambda v: v in LAENDER, "Bundesland für Ferien und Feiertage"),
    "uhr_stil_display": (lambda v: v in ("weiss", "neon", "regenbogen", "flip"),
                         "Uhr am Wanddisplay (ohne Anmeldung) und im Bildschirmschoner"),
    "cover_suche_online": (lambda v: v in ("0", "1"), "Musik: fehlende Cover online suchen (iTunes, kostenlos)"),
    "flip_klack": (lambda v: v in ("0", "1"), "Flip-Uhr: leises Klack-Geräusch beim Umklappen"),
    "schoner_bild_des_tages": (lambda v: v in ("aus", "mit", "nur"),
                               "Bildschirmschoner: Bild des Tages (Wikimedia) – aus, mit Familienfotos, nur"),
    "elternbrief_scan": (lambda v: v in ("0", "1"), "Elternbrief-Scan (Texterkennung offline auf dem Pi)"),
    "emoji_kinder_aus": (lambda v: v == "" or all(k in EMOJI_KATEGORIEN for k in v.split(",")),
                         "Emoji-Kategorien, die Kinder nicht sehen (D9; durch Komma getrennt, leer = alle erlaubt)"),
    "display_schlaf": (lambda v: v == "" or bool(re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d-([01]\d|2[0-3]):[0-5]\d", v)),
                       "Display-Schlaf nachts (z. B. 22:30-06:00, leer = aus)"),
}
STANDARD = {"schoner_aktiv": "1", "schoner_start": "60", "ampel_gelb_min": "60", "ampel_rot_min": "0",
            "ampel_schlummer_min": "15", "historie_tage": "365", "api_sitzung_minuten": "30", "ferien_land": "DE-NW",
            "uhr_stil_display": "regenbogen", "cover_suche_online": "1",
            "flip_klack": "0", "schoner_bild_des_tages": "mit",
            "display_schlaf": "",
            "emoji_kinder_aus": "", "elternbrief_scan": "1"}
GEHEIM = ("ntfy_kanal", "alexa_code", "alexa_vm_token", "sudo_", "mcp_", "ansage_auftrag_")  # Kanalnamen und Alexa-Zugangscode wirken wie Passwörter


@bp.get("/einstellungen")
@angemeldet
@verwalter
def einstellungen_lesen():
    con = _con()
    werte = {k: _einstellung(con, k, STANDARD[k]) for k in EINSTELLBAR}
    ntfy = [{"person": p["name"], "kanal_eingerichtet": bool(_einstellung(con, f"ntfy_kanal_{p['id']}"))}
            for p in con.execute("SELECT id, name FROM personen WHERE coalesce(archiviert, 0) = 0 ORDER BY id")]
    return jsonify({"werte": werte, "beschreibung": {k: v[1] for k, v in EINSTELLBAR.items()},
                    "laender": LAENDER, "ntfy": ntfy, "ntfy_aktiv": _einstellung(con, "ntfy_aktiv", "0") == "1"})


@bp.patch("/einstellungen")
@angemeldet
@verwalter
def einstellungen_aendern():
    d = _daten()
    con = _con()
    for k, v in d.items():
        if k not in EINSTELLBAR:
            raise RegelVerstoss(400, f"Nicht über die Zentrale einstellbar: {k}")
        v = str(v)
        if not EINSTELLBAR[k][0](v):
            raise RegelVerstoss(400, f"Ungültiger Wert für „{EINSTELLBAR[k][1]}“.")
    for k, v in d.items():
        alt = _einstellung(con, k, STANDARD[k])
        con.execute("INSERT OR REPLACE INTO einstellungen VALUES (?, ?)", (k, str(v)))
        con.commit()
        _protokoll("hat Einstellung geändert", None, k, alt, str(v))
    return einstellungen_lesen()


@bp.get("/einstellungen/export")
@angemeldet
@verwalter
def einstellungen_export():
    """JSON-Export (K4): Einstellungen, Module, Rechte, Gäste, Hinweise – ohne Geheimnisse."""
    con = _con()
    einst = {z["schluessel"]: z["wert"] for z in con.execute("SELECT * FROM einstellungen")
             if not z["schluessel"].startswith(GEHEIM)}
    daten = {
        "familyos_export": 1, "erstellt": datetime.now().isoformat(timespec="seconds"),
        "einstellungen": einst,
        "module": [dict(z) for z in con.execute("SELECT * FROM module ORDER BY position")],
        "rollen_rechte": [dict(z) for z in con.execute("SELECT * FROM rollen_rechte")],
        "person_rechte": [dict(z) for z in con.execute("SELECT * FROM person_rechte")],
        "gaeste": [_gast_json(con, z, True) for z in con.execute("SELECT * FROM gaeste")],
        "hinweis_karten": [dict(z) for z in con.execute("SELECT * FROM hinweis_karten")],
    }
    _protokoll("hat Einstellungen exportiert", None, "JSON")
    antwort = jsonify(daten)
    antwort.headers["Content-Disposition"] = f"attachment; filename=familyos-einstellungen-{date.today()}.json"
    return antwort


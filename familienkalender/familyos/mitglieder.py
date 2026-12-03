"""Mitglieder verwalten (Auftrag „alle Funktionen wie beim alten“, Bereich 1 von docs/BESTAND-ALT-NEU.md).

ZWECK:          Wie die alte Seite /personen – und mehr: Mitglieder anlegen, Name/Rolle/Farbe/Emoji/Geburtstag
                ändern, Passwort setzen, Profilbild hochladen/entfernen, Mitglieder löschen bzw. archivieren und
                wieder zurückholen. Jede Person darf ihr eigenes Bild, Emoji, ihre Farbe und ihr Passwort ändern.
VERANTWORTUNG:  - Verwalten nur mit Recht „einstellungen_verwalten“ (Startwert: Eltern), wie die alte Seite (Eltern).
                - Löschen: nie sich selbst, nie das Papa-/Admin-Konto, nie das letzte Eltern-Konto. Vorher
                  automatisch eine Sicherungskopie der Datenbank. Hat die Person Vergangenheit, die durch die
                  Grundregeln geschützt ist (vergangene Termine, erledigte Aufgaben, Protokoll), wird sie ARCHIVIERT:
                  aus allen Listen und der Anmeldung entfernt (Passwort unbrauchbar), künftige Termine gelöscht,
                  die Geschichte bleibt. Sonst wird sie ganz gelöscht.
                - Profilbilder genau wie die alte App: quadratisch 300 px, JPEG, ~/familie/fotos/profil_<id>.jpg.
ZUSAMMENSPIEL:  migration.py (v13: personen.archiviert), api.py (/personen ohne Archivierte), App:
                bausteine/mitglieder_verwaltung.dart, seiten/meine_einstellungen.dart.
GRUNDREGELN:    3 (Löschen nur Eltern), 4/5 (Vergangenheit und Protokoll bleiben), Sicherheit.
"""

import re
import secrets
import sqlite3
from datetime import date, datetime
from pathlib import Path

from flask import g, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

from . import regeln
from .api import _con, _daten, _protokoll, angemeldet, bestand, bp
from .regeln import RegelVerstoss

ROLLEN = ("eltern", "kind")
MAX_BILD = 12 * 1024 * 1024


def _verwalten(con):
    if not regeln.darf(con, g.ich, "einstellungen_verwalten"):
        raise RegelVerstoss(403, "Mitglieder verwalten dürfen nur Eltern.")


def _person(con, pid):
    z = con.execute("SELECT * FROM personen WHERE id = ?", (pid,)).fetchone()
    if z is None:
        raise RegelVerstoss(404, "Mitglied nicht gefunden.")
    return z


def _foto_ordner():
    return Path(getattr(bestand(), "FOTO_DIR", Path.home() / "familie" / "fotos"))


def _json(z):
    return {"id": z["id"], "name": z["name"], "benutzername": z["benutzername"], "rolle": z["rolle"],
            "farbe": z["farbe"], "emoji": z["emoji"] or "🙂", "geburtstag": z["geburtstag"] or "",
            "hat_bild": bool(z["bild"]), "bild_stand": z["bild"] or "", "ist_papa": bool(z["ist_papa"]),
            "archiviert": bool(z["archiviert"])}


def _farbe(v):
    v = str(v or "#4f8cff")
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", v):
        raise RegelVerstoss(400, "Farbe bitte als #RRGGBB.")
    return v


def _geburtstag(v):
    v = str(v or "").strip()
    if not v:
        return None
    try:
        d = date.fromisoformat(v)
    except ValueError:
        raise RegelVerstoss(400, "Das Geburtsdatum ist ungültig.")
    if d > date.today():
        raise RegelVerstoss(400, "Das Geburtsdatum liegt in der Zukunft.")
    return v


@bp.get("/mitglieder")
@angemeldet
def mitglieder_liste():
    con = _con()
    _verwalten(con)
    return jsonify([_json(z) for z in con.execute(
        "SELECT * FROM personen ORDER BY archiviert, rolle, name")])


@bp.post("/mitglieder")
@angemeldet
def mitglied_anlegen():
    con = _con()
    _verwalten(con)
    d = _daten()
    name = str(d.get("name", "")).strip()[:40]
    rolle = d.get("rolle")
    passwort = str(d.get("passwort", ""))
    if not name:
        raise RegelVerstoss(400, "Bitte einen Namen angeben.")
    if rolle not in ROLLEN:
        raise RegelVerstoss(400, "Rolle: Eltern oder Kind.")
    if len(passwort) < 4:
        raise RegelVerstoss(400, "Das Passwort braucht mindestens 4 Zeichen.")
    if con.execute("SELECT 1 FROM personen WHERE lower(name) = lower(?) AND archiviert = 0", (name,)).fetchone():
        raise RegelVerstoss(400, f"„{name}“ gibt es schon.")
    basis = re.sub(r"[^a-z0-9]", "", name.lower().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue")
                   .replace("ß", "ss")) or "person"
    benutzer, n = basis, 1
    while con.execute("SELECT 1 FROM personen WHERE benutzername = ?", (benutzer,)).fetchone():
        n += 1
        benutzer = f"{basis}{n}"
    cur = con.execute("INSERT INTO personen (name, benutzername, passwort_hash, rolle, emoji, farbe, geburtstag) "
                      "VALUES (?, ?, ?, ?, ?, ?, ?)",
                      (name, benutzer, generate_password_hash(passwort), rolle, str(d.get("emoji") or "🙂")[:8],
                       _farbe(d.get("farbe")), _geburtstag(d.get("geburtstag"))))
    con.commit()
    _protokoll("hat Mitglied angelegt", name, name)
    return jsonify(_json(_person(con, cur.lastrowid))), 201


@bp.patch("/mitglieder/<int:pid>")
@angemeldet
def mitglied_aendern(pid):
    """Eltern ändern alles; jede Person darf bei sich selbst Emoji und Farbe ändern."""
    con = _con()
    selbst = pid == g.ich["id"]
    if not selbst:
        _verwalten(con)
    z = _person(con, pid)
    d = _daten()
    erlaubt = {"emoji", "farbe"} if selbst and not regeln.darf(con, g.ich, "einstellungen_verwalten") else \
        {"name", "emoji", "farbe", "geburtstag", "rolle"}
    unerlaubt = set(d) - erlaubt
    if unerlaubt:
        raise RegelVerstoss(403, "Das dürfen nur Eltern ändern.")
    if "name" in d:
        name = str(d["name"]).strip()[:40]
        if not name:
            raise RegelVerstoss(400, "Der Name darf nicht leer sein.")
        con.execute("UPDATE personen SET name = ? WHERE id = ?", (name, pid))
    if "emoji" in d:
        con.execute("UPDATE personen SET emoji = ? WHERE id = ?", (str(d["emoji"] or "🙂")[:8], pid))
    if "farbe" in d:
        con.execute("UPDATE personen SET farbe = ? WHERE id = ?", (_farbe(d["farbe"]), pid))
    if "geburtstag" in d:
        con.execute("UPDATE personen SET geburtstag = ? WHERE id = ?", (_geburtstag(d["geburtstag"]), pid))
    if "rolle" in d and d["rolle"] != z["rolle"]:
        if d["rolle"] not in ROLLEN:
            raise RegelVerstoss(400, "Rolle: Eltern oder Kind.")
        if z["ist_papa"] or selbst:
            raise RegelVerstoss(400, "Die eigene Rolle und die des Admin-Kontos bleiben.")
        if d["rolle"] == "kind" and _eltern_anzahl(con) <= 1:
            raise RegelVerstoss(400, "Es muss mindestens ein Eltern-Konto geben.")
        con.execute("UPDATE personen SET rolle = ? WHERE id = ?", (d["rolle"], pid))
    con.commit()
    _protokoll("hat Profil geändert", z["name"], z["name"])
    return jsonify(_json(_person(con, pid)))


def _eltern_anzahl(con):
    return con.execute("SELECT count(*) FROM personen WHERE rolle = 'eltern' AND archiviert = 0").fetchone()[0]


@bp.post("/mitglieder/<int:pid>/passwort")
@angemeldet
def mitglied_passwort(pid):
    """Eltern setzen Passwörter (wie die alte App); jede Person ändert ihr eigenes mit dem bisherigen Passwort."""
    con = _con()
    d = _daten()
    z = _person(con, pid)
    if pid == g.ich["id"] and not regeln.darf(con, g.ich, "einstellungen_verwalten"):
        if not check_password_hash(z["passwort_hash"], str(d.get("alt", ""))):
            raise RegelVerstoss(403, "Das bisherige Passwort stimmt nicht.")
    elif pid != g.ich["id"]:
        _verwalten(con)
    neu = str(d.get("passwort", ""))
    if len(neu) < 4:
        raise RegelVerstoss(400, "Das neue Passwort braucht mindestens 4 Zeichen.")
    con.execute("UPDATE personen SET passwort_hash = ? WHERE id = ?", (generate_password_hash(neu), pid))
    con.commit()
    _protokoll("hat Passwort geändert", z["name"], z["name"])
    return jsonify({"ok": True})


@bp.post("/mitglieder/<int:pid>/bild")
@angemeldet
def mitglied_bild(pid):
    """Profilbild (Eltern für alle, jede Person für sich): quadratisch zugeschnitten, 300 px – wie die alte App."""
    con = _con()
    if pid != g.ich["id"]:
        _verwalten(con)
    z = _person(con, pid)
    datei = request.files.get("bild")
    if datei is None:
        raise RegelVerstoss(400, "Bitte ein Bild auswählen.")
    roh = datei.read(MAX_BILD + 1)
    if len(roh) > MAX_BILD:
        raise RegelVerstoss(400, "Das Bild ist größer als 12 MB.")
    try:
        import io
        from PIL import Image, ImageOps
        img = Image.open(io.BytesIO(roh))
        img = ImageOps.exif_transpose(img).convert("RGB")
        img = ImageOps.fit(img, (300, 300))
    except Exception:
        raise RegelVerstoss(400, "Das Bild konnte nicht gelesen werden. Bitte JPG oder PNG verwenden.")
    ordner = _foto_ordner()
    ordner.mkdir(parents=True, exist_ok=True)
    img.save(ordner / f"profil_{pid}.jpg", "JPEG", quality=85)
    con.execute("UPDATE personen SET bild = ? WHERE id = ?", (datetime.now().strftime("%Y%m%d%H%M%S"), pid))
    con.commit()
    _protokoll("hat Profilbild geändert", z["name"], z["name"])
    return jsonify(_json(_person(con, pid)))


@bp.delete("/mitglieder/<int:pid>/bild")
@angemeldet
def mitglied_bild_weg(pid):
    con = _con()
    if pid != g.ich["id"]:
        _verwalten(con)
    z = _person(con, pid)
    (_foto_ordner() / f"profil_{pid}.jpg").unlink(missing_ok=True)
    con.execute("UPDATE personen SET bild = NULL WHERE id = ?", (pid,))
    con.commit()
    _protokoll("hat Profilbild entfernt", z["name"], z["name"])
    return jsonify(_json(_person(con, pid)))


def _db_pfad(con):
    return Path(con.execute("PRAGMA database_list").fetchone()[2])


# Tabellen mit person_id, deren Zeilen beim vollständigen Löschen mit weg müssen (Rest: Fremdschlüssel/SET NULL)
_MIT_WEG = ["termin_personen", "aufgabe_personen", "punkte_buchungen", "einloesungen", "belohnung_ideen",
            "mitnehmen", "essen_wuensche", "essen_daumen", "essen_wunsch_daumen", "essen_umfrage_stimmen",
            "stundenplan", "hausaufgaben", "pack_haken", "person_rechte", "familyos_sitzungen", "gaeste_spalten"]


def _vorhanden(con, tabelle):
    return con.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (tabelle,)).fetchone()


def _hat_vergangenheit(con, pid, heute):
    """Gibt es Geschichte, die nach den Grundregeln 4/5 bleiben muss? Dann wird archiviert statt gelöscht."""
    pruefungen = [
        ("SELECT 1 FROM termine WHERE person_id = ? AND date(start) < ?", (pid, heute)),
        ("SELECT 1 FROM termin_personen tp JOIN termine t ON t.id = tp.termin_id "
         "WHERE tp.person_id = ? AND date(t.start) < ?", (pid, heute)),
        ("SELECT 1 FROM aufgaben WHERE person_id = ? AND (erledigt = 1 OR date(faellig) < ?)", (pid, heute)),
        ("SELECT 1 FROM punkte_buchungen WHERE person_id = ?", (pid,)),
        ("SELECT 1 FROM einloesungen WHERE person_id = ?", (pid,)),
    ]
    for sql, args in pruefungen:
        try:
            if con.execute(sql + " LIMIT 1", args).fetchone():
                return True
        except sqlite3.OperationalError:
            continue  # Tabelle/Spalte gibt es in dieser Fassung nicht
    return False


@bp.delete("/mitglieder/<int:pid>")
@angemeldet
def mitglied_loeschen(pid):
    con = _con()
    _verwalten(con)
    z = _person(con, pid)
    if pid == g.ich["id"]:
        raise RegelVerstoss(400, "Du kannst dich nicht selbst löschen.")
    if z["ist_papa"]:
        raise RegelVerstoss(400, "Das Admin-Konto (Papa) kann nicht gelöscht werden.")
    if z["rolle"] == "eltern" and not z["archiviert"] and _eltern_anzahl(con) <= 1:
        raise RegelVerstoss(400, "Das letzte Eltern-Konto kann nicht gelöscht werden.")
    # Sicherheitskopie der ganzen Datenbank vor dem Löschen
    quelle = _db_pfad(con)
    kopie = quelle.with_name(f"familie.vor_loeschen_{z['benutzername']}_{datetime.now():%Y%m%d_%H%M%S}.db")
    ziel = sqlite3.connect(kopie)
    con.backup(ziel)
    ziel.close()
    heute = date.today().isoformat()
    con.execute("SAVEPOINT loeschen")
    try:
        if _hat_vergangenheit(con, pid, heute):
            raise sqlite3.IntegrityError("Vergangenheit vorhanden")
        # ganz löschen – die Grundregeln-Sperren der Datenbank prüfen zusätzlich – scheitert an geschützter Vergangenheit (Grundregeln 4/5)
        for t in _MIT_WEG:
            if _vorhanden(con, t):
                con.execute(f"DELETE FROM {t} WHERE person_id = ?", (pid,))
        con.execute("DELETE FROM aufgaben WHERE person_id = ?", (pid,))
        con.execute("DELETE FROM termine WHERE person_id = ?", (pid,))
        con.execute("DELETE FROM event_proposals WHERE ersteller_id = ?", (pid,))
        for t, s in (("termine", "erstellt_von"), ("kalender_quellen", "person_id"),
                     ("termin_kommentare", "person_id"), ("feature_requests", "person_id"),
                     ("event_proposals", "entschieden_von")):
            con.execute(f"UPDATE {t} SET {s} = NULL WHERE {s} = ?", (pid,))
        con.execute("DELETE FROM personen WHERE id = ?", (pid,))
        con.execute("RELEASE loeschen")
        art = "geloescht"
    except sqlite3.DatabaseError:
        con.execute("ROLLBACK TO loeschen")
        con.execute("RELEASE loeschen")
        # archivieren: aus allen Listen und der Anmeldung, künftige Termine weg, Geschichte bleibt
        con.execute("UPDATE personen SET archiviert = 1, passwort_hash = ?, pin_hash = NULL WHERE id = ?",
                    (generate_password_hash(secrets.token_urlsafe(32)), pid))
        con.execute("DELETE FROM termin_personen WHERE person_id = ? AND termin_id IN "
                    "(SELECT id FROM termine WHERE date(start) >= ?)", (pid, heute))
        try:
            con.execute("DELETE FROM termine WHERE person_id = ? AND date(start) >= ? "
                        "AND coalesce(wiederholung, '') = ''", (pid, heute))
        except sqlite3.DatabaseError:
            pass
        for t in ("familyos_sitzungen", "person_rechte", "stundenplan", "pack_haken"):
            if _vorhanden(con, t):
                con.execute(f"DELETE FROM {t} WHERE person_id = ?", (pid,))
        art = "archiviert"
    con.execute("DELETE FROM einstellungen WHERE schluessel = ?", (f"ntfy_kanal_{pid}",))
    con.commit()
    if art == "geloescht":
        (_foto_ordner() / f"profil_{pid}.jpg").unlink(missing_ok=True)
    _protokoll("hat Mitglied gelöscht" if art == "geloescht" else "hat Mitglied archiviert", z["name"], z["name"])
    return jsonify({"art": art, "sicherung": kopie.name})


@bp.post("/mitglieder/<int:pid>/zurueckholen")
@angemeldet
def mitglied_zurueckholen(pid):
    """Archiviertes Mitglied wieder aktiv machen – mit neuem Passwort."""
    con = _con()
    _verwalten(con)
    z = _person(con, pid)
    if not z["archiviert"]:
        raise RegelVerstoss(400, "Das Mitglied ist nicht archiviert.")
    passwort = str(_daten().get("passwort", ""))
    if len(passwort) < 4:
        raise RegelVerstoss(400, "Bitte ein neues Passwort (mindestens 4 Zeichen).")
    con.execute("UPDATE personen SET archiviert = 0, passwort_hash = ? WHERE id = ?",
                (generate_password_hash(passwort), pid))
    con.commit()
    _protokoll("hat Mitglied zurückgeholt", z["name"], z["name"])
    return jsonify(_json(_person(con, pid)))


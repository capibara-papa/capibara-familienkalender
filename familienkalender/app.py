"""Familienkalender – Grundstock (Flask-App). Überblick über das Ganze: siehe ARCHITEKTUR.md im selben Ordner.

ZWECK:          Anmeldung, Wochenansicht, Termine, Aufgaben/Punkte, Essen, Einstellungen – der „alte“ Kalender, auf dem
                alles aufbaut. Spätere Funktionen stehen in neu_funktionen.py; dort werden viele Funktionen dieser Datei
                ERSETZT (A.funktion = neue_funktion) – bei einer Suche immer beide Dateien ansehen.
GLIEDERUNG:     Die Datei wuchs Schritt für Schritt („Schritt 68“ …), deshalb stehen die Abschnitte nicht in Zahlenfolge.
                Jeder Abschnitt beginnt mit einer Zeile „# ===== Schritt …: Titel =====“ – danach kann man suchen.
DATEN:          SQLite ~/familie/daten/familie.db über db.py; Einstellungen: Schlüssel (Familie) und Schlüssel_p<ID> (Person).
SICHERHEIT:     Der Sitzungsschlüssel liegt in daten/geheim.key (nie im Code). Kinder dürfen weniger (ist_eltern-Abfragen).

INHALT (Abschnitte in der Reihenfolge der Datei):
  - Schritt 68: Countdowns (Ansicht, Neu, Einstellungen)
  - Schritt 69: Hilfsfunktionen für die neue Wochenansicht
  - Schritt 70: Beloni
  - Schritt 71: Beloni bestätigen, Kollisionen, Verschieben
  - Schritt 74: Farbe für den heutigen Tag
  - Schritt 75: Einstellungsseite der Wochenansicht
  - Schritt 76: Farbe für die übrigen Tage
  - Schritt 78: Höhe der Tageskacheln
  - Schritt 80: persönliche Ansicht (Farben, Höhe)
  - Schritt 83: Höhe "Angepasst" (0) und Auf-/Zuklappen
  - Schritt 84: Fotos und Countdown-Schalter für Geburtstage
  - Schritt 85: Urlaube und "nächste Auszeit" in der Kopfzeile
  - Schritt 86: Mitreisende bei Urlauben
  - Schritt 86b: Spalte für die Farbe eines Urlaubs
  - Schritt 87: Einstellungen der Zeitleiste
  - Schritt 88: Fahrzeiten
  - Schritt 90: eigene Seite für Urlaube
  - Schritt 96: Animierte Emojis (Noto Animated Emoji, Google, CC BY 4.0)
  - Schritt 97: Darstellung der Emojis pro Bereich
  - Schritt 103: Bild des Familienkalenders (statt 🏠)
  - Schritt 106: Form und Größe des Kalender-Bildes
  - Schritt 107: Farbe der Leiste
  - Schritt 112: Uhr im Bildschirmschoner
  - Schritt 113: Zeit bis zur automatischen Abmeldung (pro Person)
  - Schritt 115: Startzeit des Bildschirmschoners in Sekunden
  - Schritt 124: Stärke des Nachwippens bei den Animationen
  - Schritt 218: schnell eintragen (langer Druck auf einen Tag)
  - Schritt 216: Turbo-Modus
  - Schritt 207: Essen verlegen oder löschen (aus der Wochenansicht)
  - Schritt 201: Handy-Oberfläche
  - Schritt 198: Fotos des Bildschirmschoners bearbeiten
  - Schritt 197: Geburtstags-Kachel (Foto und Torte)
  - Schritt 196: Wackel-Animationen einzeln ein-/ausschaltbar
  - Schritt 125: Hintergrund (Farbe + Foto mit Schleier)
  - Schritt 126: Großschreibung in der Anzeige
  - Schritt 137: Größe der Kacheln unten (persönlich einstellbar)
  - Schritt 143: Rahmen für "heute" und graue vergangene Tage (persönlich)
  - Schritt 144: Foto der angemeldeten Person oben links
  - Schritt 153: nächste Ferien / nächster Urlaub als Countdown-Kachel unten
  - Schritt 154: Wetter (Open-Meteo)
  - Schritt 159: nach einer Weile ohne Bedienung zurück zur Startseite
  - Schritt 160: Heute mitnehmen
  - Schritt 161: Feier beim Abhaken (Konfetti / Feuerwerk)
  - Schritt 164/206: Diagnose der Seitenwechsel (ausgebaut, Route nur noch still)
  - Schritt 168: Nachtmodus
  - Schritt 173: Einstellungen - Bereiche und Seiten
  - Schritt 174: Menü links + angedocktes Einstellungs-Fenster
  - Schritt 180: senkrechte Wochenansicht
  - Schritt 181: Sichtbereich der senkrechten Ansicht
  - Schritt 184: Essensplan, Rezepte, Wünsche, Einkaufsliste
  - Schritt 190: Einfärben
  - Schritt 191: Einkaufsliste
  - Schritt 193: Überfällige Aufgaben werden immer dringlicher
"""
import secrets
from pathlib import Path
from flask import Flask, render_template, request, redirect, url_for, flash
from flask_login import (LoginManager, UserMixin, login_user,
                         logout_user, login_required, current_user)
from werkzeug.security import generate_password_hash, check_password_hash
import db
import kern_einstellungen as K  # D1: Einstellungen nur hier lesen
import kern_termine  # D2: Serienregel und Termine eines Zeitraums

app = Flask(__name__)

schluessel_datei = Path.home() / "familie" / "daten" / "geheim.key"
if not schluessel_datei.exists():
    schluessel_datei.write_text(secrets.token_hex(32))
app.secret_key = schluessel_datei.read_text()

db.initialisieren()

# Schritt 228: Punkte-Buchungen einmalig abgleichen (läuft nur beim ersten Mal wirklich)
import punkte_migration
_pcon = db.verbindung()
punkte_migration.ausfuehren(_pcon)
_pcon.close()

# Schritt 229: Tabelle "aufgaben" für freie Aufgaben vorbereiten (arbeitet nur beim ersten Mal)
import aufgaben_migration
_acon = db.verbindung()
aufgaben_migration.ausfuehren(_acon)
_acon.close()

# FamilyOS Stufe 1: Datenbank-Erweiterung (Grundregeln 1-5, 7)
import familyos
familyos.einbinden(app, db.verbindung)

# Schritt 240: Am Ende jedes Seitenaufrufs die gemeinsame Verbindung schließen
app.teardown_appcontext(db.schliessen)

login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "Bitte melde dich zuerst an."   # 18.11.2026: vorher englisch („Please log in …“)
login_manager.login_message_category = "info"


class Person(UserMixin):
    def __init__(self, zeile):
        self.id = zeile["id"]
        self.name = zeile["name"]
        self.benutzername = zeile["benutzername"]
        self.rolle = zeile["rolle"]
        self.farbe = zeile["farbe"]
        self.emoji = zeile["emoji"]

    @property
    def ist_eltern(self):
        return self.rolle == "eltern"


@login_manager.user_loader
def lade_person(user_id):
    con = db.verbindung()
    zeile = con.execute("SELECT * FROM personen WHERE id = ?", (user_id,)).fetchone()
    con.close()
    return Person(zeile) if zeile else None


def gibt_es_personen():
    con = db.verbindung()
    anzahl = con.execute("SELECT COUNT(*) FROM personen").fetchone()[0]
    con.close()
    return anzahl > 0


@app.route("/")
def start():
    if handy_umleiten():  # Schritt 201
        return redirect(url_for("handy"))
    return redirect(url_for("woche"))


@app.route("/einrichtung", methods=["GET", "POST"])
def einrichtung():
    if gibt_es_personen():
        return redirect(url_for("login"))
    if request.method == "POST":
        name = request.form["name"].strip()
        benutzername = request.form["benutzername"].strip().lower()
        passwort = request.form["passwort"]
        if not name or not benutzername or len(passwort) < 6:
            flash("Bitte alles ausfüllen, Passwort mindestens 6 Zeichen.")
        else:
            con = db.verbindung()
            con.execute(
                "INSERT INTO personen (name, benutzername, passwort_hash, rolle, emoji) "
                "VALUES (?, ?, ?, 'eltern', '👩')",
                (name, benutzername, generate_password_hash(passwort)))
            # 03.12.2026 (Papa: „beim Einrichten … an oder aus“): Leistung + Bewegungsmelder gleich mit festlegen
            con.execute("CREATE TABLE IF NOT EXISTS einstellungen (schluessel TEXT PRIMARY KEY, wert TEXT NOT NULL)")   # Gate 2: frische DB
            leistung = request.form.get("leistung") if request.form.get("leistung") in ("ruhig", "spar", "voll") else "ruhig"
            con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('kiosk_leistung', ?)", (leistung,))
            con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('bewegung_an', ?)",
                        ("1" if request.form.get("bewegung") == "an" else "0",))
            con.commit()
            con.close()
            flash("Eltern-Konto angelegt. Bitte anmelden.")
            return redirect(url_for("login"))
    return render_template("einrichtung.html")


# ⚠ HINWEIS (Neuordnung 7b, 26.11.2026): „login“ wird beim Start ersetzt durch bereich_anmeldung.login_mit_pin (davor login_mit_muster) (Anmeldung per PIN/Muster/Karte). Änderungen DORT machen.
@app.route("/login", methods=["GET", "POST"])
def login():
    if not gibt_es_personen():
        return redirect(url_for("einrichtung"))
    if request.method == "POST":
        pid = request.form.get("person_id", "")
        con = db.verbindung()
        if pid.isdigit():
            zeile = con.execute("SELECT * FROM personen WHERE id = ?", (int(pid),)).fetchone()
        else:
            benutzername = request.form.get("benutzername", "").strip().lower()
            zeile = con.execute("SELECT * FROM personen WHERE benutzername = ?",
                                (benutzername,)).fetchone()
        con.close()
        if zeile and zu_viele_versuche(zeile["name"]):
            flash(sperr_text(zeile["name"]))
            return redirect(url_for("login", p=zeile["id"]))
        if zeile and check_password_hash(zeile["passwort_hash"], request.form.get("passwort", "")):
            login_user(Person(zeile), remember=True)
            session["rolltor"] = 1  # Schritt 98: Rolltor-Animation auf der nächsten Seite
            return redirect(url_for("start"))
        login_fehlgeschlagen(zeile, request.form.get("benutzername", ""))
        flash(fehl_text(zeile["name"], "Falsches Muster" if request.form.get("muster") else "Falsches Passwort")
              if zeile else "Benutzername oder Passwort falsch.")
    gewaehlt = None
    p = request.args.get("p", "") or request.form.get("person_id", "")
    if p.isdigit():
        con = db.verbindung()
        gewaehlt = con.execute("SELECT id, name, emoji, farbe, bild FROM personen WHERE id = ?",
                               (int(p),)).fetchone()
        con.close()
    return render_template("login.html", gewaehlt=gewaehlt)


@app.route("/logout")
def logout():
    logout_user()
    return redirect(url_for("woche"))


@app.route("/personen", methods=["GET", "POST"])
@login_required
def personen():
    if not current_user.ist_eltern:
        from flask import abort
        abort(403)
    con = db.verbindung()
    if request.method == "POST":
        name = request.form["name"].strip()
        benutzername = request.form["benutzername"].strip().lower()
        passwort = request.form["passwort"]
        rolle = request.form["rolle"]
        emoji = request.form["emoji"].strip() or "🙂"
        farbe = request.form["farbe"]
        if rolle not in ("eltern", "kind") or not name or not benutzername or len(passwort) < 4:
            flash("Bitte alles ausfüllen, Passwort mindestens 4 Zeichen.")
        else:
            try:
                con.execute(
                    "INSERT INTO personen (name, benutzername, passwort_hash, rolle, emoji, farbe) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (name, benutzername, generate_password_hash(passwort), rolle, emoji, farbe))
                con.commit()
                flash(f"{name} wurde angelegt.")
            except Exception:
                flash("Dieser Benutzername ist schon vergeben.")
    alle = con.execute("SELECT * FROM personen ORDER BY rolle, name").fetchall()
    con.close()
    return render_template("personen.html", alle=alle)


@app.route("/personen/<int:person_id>/passwort", methods=["POST"])
@login_required
def passwort_zuruecksetzen(person_id):
    if not current_user.ist_eltern:
        from flask import abort
        abort(403)
    neu = request.form["neues_passwort"]
    if len(neu) < 4:
        flash("Das neue Passwort muss mindestens 4 Zeichen haben.")
        return redirect(url_for("personen"))
    con = db.verbindung()
    zeile = con.execute("SELECT name FROM personen WHERE id = ?", (person_id,)).fetchone()
    if zeile:
        con.execute("UPDATE personen SET passwort_hash = ? WHERE id = ?",
                    (generate_password_hash(neu), person_id))
        con.commit()
        flash(f"Passwort von {zeile['name']} wurde geändert.")
    con.close()
    return redirect(url_for("personen"))


from datetime import date


@app.route("/personen/<int:person_id>/profil", methods=["POST"])
@login_required
def profil_speichern(person_id):
    if not current_user.ist_eltern:
        from flask import abort
        abort(403)
    name = request.form["name"].strip()
    emoji = request.form["emoji"].strip() or "🙂"
    farbe = request.form["farbe"]
    geburtstag = request.form["geburtstag"].strip()
    if geburtstag:
        try:
            date.fromisoformat(geburtstag)
        except ValueError:
            flash("Das Geburtsdatum ist ungültig.")
            return redirect(url_for("personen"))
    if not name:
        flash("Der Name darf nicht leer sein.")
        return redirect(url_for("personen"))
    con = db.verbindung()
    con.execute("UPDATE personen SET name = ?, emoji = ?, farbe = ?, geburtstag = ? WHERE id = ?",
                (name, emoji, farbe, geburtstag or None, person_id))
    con.commit()
    con.close()
    flash(f"Profil von {name} gespeichert.")
    return redirect(url_for("personen"))


def naechster_geburtstag(geb_text, heute):
    try:
        jahr_geb, monat, tag = map(int, geb_text.split("-"))
    except Exception:
        return None
    for jahr in (heute.year, heute.year + 1):
        try:
            d = date(jahr, monat, tag)
        except ValueError:
            d = date(jahr, 3, 1)
        if d >= heute:
            return d, jahr - jahr_geb
    return None


@app.context_processor
def geburtstage_einfuegen():
    liste = []
    if True:
        heute = date.today()
        con = db.verbindung()
        zeilen = con.execute(
            "SELECT name, emoji, farbe, geburtstag FROM personen "
            "WHERE coalesce(archiviert, 0) = 0 AND geburtstag IS NOT NULL AND geburtstag != ''").fetchall()
        con.close()
        for z in zeilen:
            erg = naechster_geburtstag(z["geburtstag"], heute)
            if erg:
                d, alter = erg
                liste.append({"name": z["name"], "emoji": z["emoji"], "farbe": z["farbe"],
                              "datum": d.strftime("%d.%m.%Y"), "tage": (d - heute).days,
                              "alter": alter})
        liste.sort(key=lambda x: x["tage"])
    return {"geburtstage": liste}


from datetime import datetime


# ⚠ HINWEIS (Neuordnung 7b, 26.11.2026): „kind_termine_eigene“ wird beim Start ersetzt durch bereich_einstellungen.kind_termine_eigene (Kinder-Termine). Änderungen DORT machen.
def kind_termine_eigene():
    """test003: darf das angemeldete Kind eigene Termine eintragen? (wird in neu_funktionen belegt)"""
    return False


# ⚠ HINWEIS (Neuordnung 7b, 26.11.2026): „podest_mit_eltern“ wird beim Start ersetzt durch bereich_einstellungen.podest_mit_eltern (Podest mit Eltern). Änderungen DORT machen.
def podest_mit_eltern():
    """test003: stehen Eltern mit auf dem Podest? (wird in neu_funktionen belegt)"""
    return False


def _personen_aus_formular():
    """test003: „Für wen?“ als Mehrfachauswahl → (erste Person oder None für Familie, Liste aller Personen)."""
    if current_user.is_authenticated and not current_user.ist_eltern:   # Kinder: nur für sich selbst
        return current_user.id, [current_user.id]
    wahl = request.form.getlist("personen") or [request.form.get("person_id") or ""]
    pids = [] if "familie" in wahl or "" in wahl else sorted({int(x) for x in wahl if str(x).isdigit()})
    return (pids[0] if pids else None), pids


def _termin_personen_setzen(con, tid, pids):
    """test003: mehrere Personen wie im neuen FamilyOS in termin_personen (bei 0/1 Person leer)."""
    con.execute("DELETE FROM termin_personen WHERE termin_id = ?", (tid,))
    if len(pids) > 1:
        con.executemany("INSERT INTO termin_personen VALUES (?, ?)", [(tid, p) for p in pids])


@app.route("/termine", methods=["GET", "POST"])
@login_required
def termine():
    from flask import abort
    con = db.verbindung()
    if request.method == "POST":
        if not current_user.ist_eltern:
            con.close()
            abort(403)
        titel = request.form["titel"].strip()[:200]   # Audit 26.11.2026: Längengrenze (vorher unbegrenzt, 10.000 Zeichen gingen durch)
        beschreibung = request.form.get("beschreibung", "").strip()
        datum = request.form["datum"]
        ganztaegig = 1 if request.form.get("ganztaegig") else 0
        von = request.form.get("von") or "00:00"
        bis = request.form.get("bis") or "23:59"
        person_id, _pids = _personen_aus_formular()  # test003: Mehrfachauswahl
        wichtigkeit = int(request.form.get("wichtigkeit", 4))
        e1 = erinnerung_minuten(request.form.get("erinnerung1"))
        e2 = erinnerung_minuten(request.form.get("erinnerung2"))
        wdh = request.form.get("wiederholung", "")
        if wdh not in ("taeglich", "woechentlich", "zweiwoechentlich", "monatlich", "jaehrlich"):
            wdh = None
        wtage = ",".join(x for x in request.form.getlist("wochentage") if x in list("0123456"))
        if wtage and not wdh:
            wdh = "woechentlich"
        wdh_bis = request.form.get("wdh_bis") or None
        try:
            if wdh_bis:
                date.fromisoformat(wdh_bis)
        except ValueError:
            wdh_bis = None
        ferien_p = 1 if request.form.get("ferien_pausieren") else 0
        if ganztaegig:
            von, bis = "00:00", "23:59"
        try:
            start = datetime.fromisoformat(f"{datum}T{von}")
            ende = datetime.fromisoformat(f"{datum}T{bis}")
        except ValueError:
            start = ende = None
        fehler = termin_zeit_pruefen(start, ganztaegig, wdh, e1, e2)
        if fehler:
            con.close()
            flash(fehler)
            return redirect(url_for("termine"))
        if not titel or start is None or ende < start or not 1 <= wichtigkeit <= 6:
            flash("Bitte Titel, Datum und gültige Zeiten angeben.")
        else:
            con.execute(
                "INSERT INTO termine (titel, beschreibung, person_id, start, ende, ganztaegig, "
                "wichtigkeit, erinnerung1_min, erinnerung2_min, erstellt_von, "
                "wiederholung, wochentage, wiederholung_bis, ferien_pausieren) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (titel, beschreibung, person_id, start.isoformat(timespec="minutes"),
                 ende.isoformat(timespec="minutes"), ganztaegig, wichtigkeit,
                 e1, e2, current_user.id,
                 wdh, wtage or None, wdh_bis, ferien_p))
            _tid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
            con.execute("UPDATE termine SET fahrzeit = ? WHERE id = ?", (fahrzeit_aus_formular(), _tid))  # Schritt 88
            con.execute("UPDATE termine SET ort = ? WHERE id = ?", ((request.form.get("ort") or "").strip()[:200] or None, _tid))  # test003: Adresse
            _termin_personen_setzen(con, _tid, _pids)  # test003
            con.commit()
            flash("Termin gespeichert." + (f" ({len(_pids)} Personen)" if len(_pids) > 1 else ""))
            protokoll("hat Termin eingefügt", None, titel)
        con.close()
        return redirect(url_for("termine"))
    heute = date.today().isoformat()
    liste = con.execute(
        "SELECT t.*, p.name AS pname, p.farbe AS pfarbe, p.emoji AS pemoji "
        "FROM termine t LEFT JOIN personen p ON p.id = t.person_id "
        "WHERE substr(t.start,1,10) >= ? OR (length(t.wiederholung) > 0 AND (t.wiederholung_bis IS NULL OR length(t.wiederholung_bis) = 0 OR t.wiederholung_bis >= ?)) ORDER BY t.start LIMIT 100", (heute, heute)).fetchall()
    alle = con.execute("SELECT id, name, emoji FROM personen WHERE coalesce(archiviert, 0) = 0 ORDER BY name").fetchall()
    con.close()
    return render_template("termine.html", liste=liste, alle=alle)


@app.route("/termine/<int:termin_id>/loeschen", methods=["POST"])
@login_required
def termin_loeschen(termin_id):
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    import sqlite3 as _sq
    con = db.verbindung()
    z = con.execute("SELECT titel, wiederholung FROM termine WHERE id = ?", (termin_id,)).fetchone()
    nur = (request.form.get("nur") or "")[:10]   # test003 (Wunsch 16.11.): bei Serien nur diesen einen Tag
    zurueck = request.form.get("zurueck") or url_for("termine")
    if not zurueck.startswith("/"):
        zurueck = url_for("termine")
    try:
        if z and z["wiederholung"] and len(nur) == 10 and nur < date.today().isoformat():
            flash("Vergangene Termine können nicht gelöscht werden.")
        elif z and z["wiederholung"] and len(nur) == 10:
            con.execute("INSERT OR REPLACE INTO termin_ausnahmen (termin_id, datum, art) VALUES (?, ?, 'entfaellt')",
                        (termin_id, nur))
            con.commit()
            protokoll("hat einen Termin der Serie gelöscht", None, f"{z['titel']} am {nur[8:10]}.{nur[5:7]}.")
            flash(f"Termin am {nur[8:10]}.{nur[5:7]}. gelöscht – die übrige Serie bleibt.")
        else:
            con.execute("DELETE FROM termine WHERE id = ?", (termin_id,))
            con.commit()
            if z:
                protokoll("hat Termin gelöscht" if not z["wiederholung"] else "hat eine Terminserie gelöscht", None, z["titel"])
            flash("Serie gelöscht." if z and z["wiederholung"] else "Termin gelöscht.")
    except _sq.DatabaseError:
        flash("Vergangene Termine können nicht gelöscht werden.")
    finally:
        con.close()
    return redirect(zurueck)


# D2 (29.11.2026): steht jetzt in kern_termine – der alte Name bleibt als Weiterleitung.
termin_entfaellt = kern_termine.termin_entfaellt



# ⚠ HINWEIS (Neuordnung 7b, 26.11.2026): „_ext_aufbereiten“ wird beim Start ersetzt durch bereich_kalender.ext_aufbereiten (Müll/Fahrzeiten in eingebundenen Kalendern). Änderungen DORT machen.
def _ext_aufbereiten(con, liste):
    """Externe Termine vor der Anzeige aufbereiten – test003 (neu_funktionen) ersetzt das für die Müll-Tonnen."""
    return liste



# ⚠ HINWEIS (Neuordnung 7b, 26.11.2026): „_termine_aufbereiten“ wird beim Start ersetzt durch bereich_wege (Wegzeiten) + bereich_termine.dienst_folgen (Wegzeiten und Dienstfolgen). Änderungen DORT machen.
def _termine_aufbereiten(zeilen):
    """Termine vor der Anzeige ergänzen – test003 (neu_funktionen) setzt hier die berechnete Wegzeit."""
    return zeilen


# 01.12.2026 (Papa, Foto eines Dienstplans: „wenn ein Termin in den nächsten Tag geht, soll dieser zerlegt werden und dann nur
# bis zum Termin-Ende angezeigt werden“): Termine MIT Uhrzeit, die über Mitternacht gehen, erscheinen an jedem Tag als
# eigener Teil – erster Tag „20:10–24:00“, mittlere Tage „00:00–24:00“, letzter Tag „00:00–21:55“. Die echten Felder
# start/ende bleiben unverändert (Details, Bearbeiten, Grau-werden), nur anzeige_von/anzeige_bis kommen dazu.
UEBER_NACHT_MAX_TAGE = 14
UEBER_NACHT_SQL = ("OR (coalesce({t}.ganztaegig, 0) = 0 AND substr({t}.start,1,10) >= ? AND substr({t}.start,1,10) < ? "
                   "AND substr({t}.ende,1,10) >= ?)")


def _ueber_nacht_werte(erster_tag):
    """SQL-Werte: Termine, die bis zu 14 Tage VOR dem ersten Tag begannen und erst ab ihm enden."""
    from datetime import timedelta
    return ((erster_tag - timedelta(days=UEBER_NACHT_MAX_TAGE)).isoformat(), erster_tag.isoformat(), erster_tag.isoformat())


def termine_nach_tagen(zeilen, erster, letzter):
    """{ 'JJJJ-MM-TT': [termin, …] } – Reihenfolge wie zeilen; Teile über Mitternacht stehen am Folgetag nach den ganztägigen."""
    from datetime import date as _d, timedelta
    je_tag, folge = {}, {}
    for z in zeilen:
        s10, ende = z["start"][:10], (z.get("ende") or "")
        e10, e_uhr = ende[:10], ende[11:16]
        mehr = (not z.get("ganztaegig")) and len(e10) == 10 and e10 > s10 and len(z["start"]) >= 16
        if not mehr:
            je_tag.setdefault(s10, []).append(z)
            continue
        try:
            a, b = _d.fromisoformat(s10), _d.fromisoformat(e10)
        except ValueError:
            je_tag.setdefault(s10, []).append(z)
            continue
        if e_uhr in ("", "00:00"):            # endet genau um Mitternacht → kein Teil am Endtag
            b -= timedelta(days=1)
        b = min(b, a + timedelta(days=UEBER_NACHT_MAX_TAGE))
        if b <= a:                            # z. B. 22:00 bis 00:00 → nur ein Tag, „bis 24:00“
            je_tag.setdefault(s10, []).append(dict(z, anzeige_bis="24:00"))
            continue
        je_tag.setdefault(s10, []).append(dict(z, anzeige_bis="24:00"))
        d = a + timedelta(days=1)
        while d <= b:
            if erster <= d <= letzter:
                letzt = d == b and e_uhr not in ("", "00:00")
                folge.setdefault(d.isoformat(), []).append(dict(z, anzeige_von="00:00", anzeige_bis=e_uhr if letzt else "24:00",
                                                                folgeteil=True, fahrzeit=None))
            d += timedelta(days=1)
    for tag, teile in folge.items():
        teile.sort(key=lambda x: x["ende"])          # was früher endet, steht oben
        alt = je_tag.get(tag, [])
        ganz = [x for x in alt if x.get("ganztaegig")]
        je_tag[tag] = ganz + teile + [x for x in alt if not x.get("ganztaegig")]
    return je_tag


@app.route("/woche")
def woche():
    from datetime import timedelta
    if not request.environ.get("handy_daten") and handy_umleiten():  # Schritt 201
        return redirect(url_for("handy"))
    try:
        versatz = int(request.args.get("w", 0))
    except ValueError:
        versatz = 0
    heute = date.today()
    montag = heute - timedelta(days=heute.weekday()) + timedelta(weeks=versatz)
    sonntag = montag + timedelta(days=6)
    # Schritt 69: Kopfzeile zeigt die aktuelle Woche, der Slider umfasst mehr Tage
    montag_anzeige, sonntag_anzeige = montag, sonntag
    montag = heute   # 20.11.2026 (Wunsch): keine vergangenen Tage mehr – die Ansicht beginnt immer mit heute
    sonntag = heute + timedelta(days=183)  # Schritt 202: ein halbes Jahr nach vorne blättern
    con = db.verbindung()
    zeilen = con.execute(
        "SELECT t.*, p.name AS pname, p.farbe AS pfarbe, p.emoji AS pemoji "
        "FROM termine t LEFT JOIN personen p ON p.id = t.person_id "
        "WHERE substr(t.start,1,10) BETWEEN ? AND ? " + UEBER_NACHT_SQL.format(t="t") + " ORDER BY t.start",
        (montag.isoformat(), sonntag.isoformat(), *_ueber_nacht_werte(montag))).fetchall()
    wiederk = con.execute(
        "SELECT t.*, p.name AS pname, p.farbe AS pfarbe, p.emoji AS pemoji, "
        "p.ferien_land AS pland FROM termine t LEFT JOIN personen p ON p.id = t.person_id "
        "WHERE length(t.wiederholung) > 0 AND substr(t.start,1,10) <= ? "
        "AND (t.wiederholung_bis IS NULL OR length(t.wiederholung_bis) = 0 OR t.wiederholung_bis >= ?)",
        (sonntag.isoformat(), montag.isoformat())).fetchall()
    std_land = K.ferienland(con=con)
    zeilen = [dict(z) for z in zeilen if not z["wiederholung"]]
    # 30.11.2026: Serienregel nur noch in kern_termine.termin_tage (Ferien + gelöschte Serientage einmal vorgeladen,
    # statt je Tag und Serie zwei Abfragen). Ergebnis gleich – geprüft in tests/test_woche_gleich_30_11.py.
    vorrat = kern_termine.ferien_und_ausnahmen(con)
    for rt in wiederk:
        rt = dict(rt)
        for d in kern_termine.termin_tage(rt, montag, sonntag, con, std_land, vorrat):
            iso_d = d.isoformat()
            zeilen.append({**rt, "start": iso_d + rt["start"][10:],
                           "ende": iso_d + rt["ende"][10:]})
    ext = con.execute(
        "SELECT e.*, p.name AS pname, p.farbe AS pfarbe, p.emoji AS pemoji, q.name AS qname "
        "FROM externe_termine e JOIN kalender_quellen q ON q.id = e.quelle_id "
        "LEFT JOIN personen p ON p.id = q.person_id "
        "WHERE substr(e.start,1,10) BETWEEN ? AND ? " + UEBER_NACHT_SQL.format(t="e"),
        (montag.isoformat(), sonntag.isoformat(), *_ueber_nacht_werte(montag))).fetchall()
    ext = _ext_aufbereiten(con, ext)   # test003: Müll-Abfuhren mit Tonne, Farbe und zuständiger Person
    zeilen = sorted(
        list(zeilen) + [{**dict(x), "wichtigkeit": 4, "erinnerung1_min": None,
                         "erinnerung2_min": None} for x in ext],
        key=lambda z: z["start"])
    # test003: Termine für mehrere Personen (Tabelle termin_personen) – in jeder Spalte zeigen, alle Namen nennen
    tp = {}
    try:
        for z in con.execute("SELECT tp.termin_id, p.name, p.emoji FROM termin_personen tp JOIN personen p "
                             "ON p.id = tp.person_id ORDER BY p.rolle, p.name"):
            tp.setdefault(z["termin_id"], []).append(z)
    except Exception:
        tp = {}
    zeilen = [dict(z) for z in zeilen]
    zeilen = _termine_aufbereiten(zeilen)   # test003: berechnete Wegzeit von zu Hause
    for z in zeilen:
        if "erstellt_von" in z and z.get("id") in tp:
            z["pnamen"] = [x["name"] for x in tp[z["id"]]]
            z["pbeschr"] = ", ".join(f"{x['emoji'] or ''} {x['name']}".strip() for x in tp[z["id"]])
    pers = con.execute(
        "SELECT name, emoji, farbe, geburtstag FROM personen "
        "WHERE coalesce(archiviert, 0) = 0 AND geburtstag IS NOT NULL AND geburtstag != ''").fetchall()
    alle = con.execute("SELECT name, emoji, farbe FROM personen WHERE coalesce(archiviert, 0) = 0 ORDER BY rolle, name").fetchall()
    con.close()
    # Schritt 84: eigene Geburtstage auch im Kalender
    _c = db.verbindung()
    eigene_geb = [x for x in alle_geburtstage(_c) if x["quelle"] == "e"]
    _c.close()
    namen = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
    frei = frei_tage(montag, sonntag)   # 30.11.2026: Ferien/Feiertage einmal für den Zeitraum statt je Tag
    je_tag = termine_nach_tagen(zeilen, montag, sonntag)   # 01.12.2026: über Mitternacht = je Tag ein Teil
    tage = []
    for i in range((sonntag - montag).days + 1):
        d = montag + timedelta(days=i)
        iso = d.isoformat()
        geb = []
        for p in pers:
            if p["geburtstag"][5:10] == iso[5:10]:
                geb.append({"name": p["name"], "emoji": p["emoji"], "farbe": p["farbe"],
                            "alter": d.year - int(p["geburtstag"][0:4])})
        for x in eigene_geb:
            if x["monat"] == d.month and x["tag"] == d.day:
                geb.append({"name": x["name"], "emoji": x["emoji"], "farbe": "#e91e63", "bild": x["bild"],
                            "alter": d.year - x["jahr"] if x["jahr"] else None})
        tage.append({"datum": d, "name": namen[d.weekday()], "heute": d == heute,
                     "termine": list(je_tag.get(iso, ())),
                     "geburtstage": geb, "frei": frei[iso]})
    grenze = heute.isoformat()
    con = db.verbindung()
    sql_a = ("SELECT a.*, p.name AS pname, p.emoji AS pemoji, p.farbe AS pfarbe "
             "FROM aufgaben a JOIN personen p ON p.id = a.person_id "
             "WHERE a.faellig <= ? AND (a.faellig >= ? OR (a.erledigt = 0 AND a.faellig < ?))")
    par_a = [sonntag.isoformat(), montag.isoformat(), grenze]
    if current_user.is_authenticated and not current_user.ist_eltern:
        # 19.11.2026 (Idee #5 von Lena): Kinder sehen ihre Aufgaben – und zusätzlich, wer welche Tonne rausstellt
        sql_a += " AND (a.person_id = ? OR a.titel LIKE '🗑%rausstellen')"
        par_a.append(current_user.id)
    sql_a += " ORDER BY p.name, a.uhrzeit, a.id"
    auf = [dict(x) for x in con.execute(sql_a, par_a).fetchall()]
    sql_w = ("SELECT a.*, p.name AS pname, p.emoji AS pemoji, p.farbe AS pfarbe "
             "FROM aufgaben a JOIN personen p ON p.id = a.person_id "
             "WHERE a.erledigt = 0 AND length(a.wiederholung) > 0")
    par_w = []
    if current_user.is_authenticated and not current_user.ist_eltern:
        sql_w += " AND (a.person_id = ? OR a.titel LIKE '🗑%rausstellen')"   # 19.11.: Tonnen aller sichtbar
        par_w.append(current_user.id)
    for x in con.execute(sql_w, par_w).fetchall():
        for dd in vorschau_tage(x["faellig"], x["wiederholung"], montag, sonntag):
            v = dict(x)
            v["faellig"] = dd.isoformat()
            v["virtuell"] = True
            auf.append(v)
    con.close()
    daten = {}
    for tg in tage:
        iso = tg["datum"].isoformat()
        gruppen = {}
        for a in auf:
            if a["faellig"] == iso or (iso == grenze and a["erledigt"] == 0 and a["faellig"] < grenze):
                g = gruppen.get(a["person_id"])
                if g is None:
                    g = {"key": iso + "|" + str(a["person_id"]), "pid": a["person_id"], "name": a["pname"],  # Schritt 180: pid
                         "emoji": a["pemoji"], "farbe": a["pfarbe"],
                         "datum": tg["datum"].strftime("%d.%m.%Y"),
                         "anzahl": 0, "offen": 0, "aufgaben": []}
                    gruppen[a["person_id"]] = g
                g["anzahl"] += 1
                if not a["erledigt"]:
                    g["offen"] += 1
                g["aufgaben"].append({
                    "id": a["id"], "titel": a["titel"],
                    "beschreibung": a["beschreibung"] or "",
                    "uhrzeit": a["uhrzeit"] or "", "punkte": a["punkte"],
                    "virtuell": bool(a.get("virtuell")),
                    "erledigt": bool(a["erledigt"]),
                    "uebersprungen": bool(a.get("uebersprungen")),   # 22.11.: Tonne bewusst nicht rausgestellt
                    "muell": (a["titel"] or "").startswith("🗑") and (a["titel"] or "").endswith(" rausstellen")
                             and not a.get("virtuell"),
                    "erledigt_am": (a["erledigt_am"] or "")[11:16],
                    "ueberfaellig": a["faellig"] < iso or a["faellig"] < grenze,
                    "faellig": a["faellig"][8:10] + "." + a["faellig"][5:7] + "."})
        tg["aufgaben"] = list(gruppen.values())
        for g in tg["aufgaben"]:
            daten[g["key"]] = g
    if request.environ.get("handy_daten"):  # Schritt 201: nur die Daten für /handy
        return {"tage": tage}
    return render_template("woche.html", tage=tage, daten=daten, versatz=versatz, alle=alle,
                           kw=montag_anzeige.isocalendar()[1], montag=montag_anzeige, sonntag=sonntag_anzeige)


@app.route("/aufgaben", methods=["GET", "POST"])
@login_required
def aufgaben():
    from flask import abort
    con = db.verbindung()
    if request.method == "POST":
        if not current_user.ist_eltern:
            con.close()
            abort(403)
        titel = request.form["titel"].strip()[:200]   # Audit 26.11.2026: Längengrenze (vorher unbegrenzt, 10.000 Zeichen gingen durch)
        beschreibung = request.form.get("beschreibung", "").strip()
        uhrzeit = request.form.get("uhrzeit", "").strip() or None
        faellig = request.form["faellig"]
        wdh = request.form.get("wiederholung", "")
        if wdh not in ("taeglich", "werktags", "woechentlich", "monatlich"):
            wdh = None
        frei = request.form.get("person_id") == "frei"  # Schritt 229: Aufgabe ohne feste Person
        try:
            person_id = None if frei else int(request.form["person_id"])
            punkte = max(0, int(request.form.get("punkte", 0) or 0))
            date.fromisoformat(faellig)
        except ValueError:
            titel = ""
        if not titel or not (frei or person_name(person_id)):   # Audit 26.11.2026: unbekannte Person → Meldung statt Serverfehler
            flash("Bitte Titel, Person, Datum und gültige Punkte angeben.")
        else:
            con.execute(
                "INSERT INTO aufgaben (titel, beschreibung, person_id, faellig, uhrzeit, punkte, "
                "erstellt_am, erstellt_von, wiederholung, frei) "
                "VALUES (?, ?, ?, ?, ?, ?, datetime('now','localtime'), ?, ?, ?)",
                (titel, beschreibung, person_id, faellig, uhrzeit, punkte, current_user.id, wdh,
                 1 if frei else 0))
            con.commit()
            flash("Freie Aufgabe gespeichert." if frei else "Aufgabe gespeichert.")
            protokoll("hat Aufgabe eingefügt", "frei für alle" if frei else person_name(person_id), titel)
        con.close()
        return redirect(url_for("aufgaben"))
    heute = date.today().isoformat()
    sql = ("SELECT a.*, p.name AS pname, p.farbe AS pfarbe, p.emoji AS pemoji "
           "FROM aufgaben a JOIN personen p ON p.id = a.person_id "
           "WHERE ((a.erledigt = 0 AND a.faellig <= ?) "
           "OR (a.erledigt = 1 AND substr(a.erledigt_am,1,10) = ?))")
    params = [heute, heute]
    if not current_user.ist_eltern:
        sql += " AND a.person_id = ?"
        params.append(current_user.id)
    sql += " ORDER BY a.erledigt, a.faellig, a.uhrzeit"
    liste = con.execute(sql, params).fetchall()
    geplant = []
    if current_user.ist_eltern:
        geplant = con.execute(
            "SELECT a.*, p.name AS pname, p.emoji AS pemoji FROM aufgaben a "
            "JOIN personen p ON p.id = a.person_id "
            "WHERE a.erledigt = 0 AND a.faellig > ? ORDER BY a.faellig", (heute,)).fetchall()
    leute = con.execute("SELECT id, name, emoji, farbe FROM personen WHERE coalesce(archiviert, 0) = 0 ORDER BY rolle, name").fetchall()
    # Schritt 229: freie Aufgaben, die noch niemand hat (Kinder sehen sie ab dem Fälligkeitstag)
    sql_f = "SELECT * FROM aufgaben WHERE frei = 1 AND person_id IS NULL AND erledigt = 0"
    par_f = []
    if not current_user.ist_eltern:
        sql_f += " AND faellig <= ?"
        par_f.append(heute)
    frei_offen = con.execute(sql_f + " ORDER BY faellig, uhrzeit, id", par_f).fetchall()
    con.close()
    return render_template("aufgaben.html", liste=liste, geplant=geplant,
                           leute=leute, heute=heute, frei_offen=frei_offen)


@app.route("/aufgaben/<int:aufgabe_id>/erledigt", methods=["POST"])
@login_required
def aufgabe_erledigt(aufgabe_id):
    from flask import abort
    con = db.verbindung()
    a = con.execute("SELECT * FROM aufgaben WHERE id = ?", (aufgabe_id,)).fetchone()
    if not a:
        con.close()
        abort(404)
    if a["person_id"] is None:  # Schritt 229: freie Aufgabe ohne Person - erst übernehmen
        con.close()
        flash("Diese freie Aufgabe muss erst jemand übernehmen.")
        return redirect(url_for("aufgaben"))
    if not current_user.ist_eltern and a["person_id"] != current_user.id:
        con.close()
        abort(403)
    gewonnen = False  # Schritt 228: True nur für den Klick, der die Aufgabe wirklich abhakt
    if not a["erledigt"]:
        sperre(con)
        cur0 = con.execute("UPDATE aufgaben SET erledigt = 1, "
                           "erledigt_am = datetime('now','localtime') "
                           "WHERE id = ? AND erledigt = 0", (aufgabe_id,))
        gewonnen = cur0.rowcount == 1  # ein zweiter (Doppel-)Klick trifft keine Zeile mehr
        if gewonnen:
            punkte_bewegen(con, a["person_id"], punkte_aufgabe_gutschrift(con, aufgabe_id, a["punkte"], a["person_id"]), a["titel"],
                           "aufgabe", current_user.name, aufgabe_id)
        con.commit()
    if gewonnen:
        protokoll("hat Aufgabe abgehakt", person_name(a["person_id"]), a["titel"])
        if a["wiederholung"]:
            nd = naechstes_datum(a["faellig"], a["wiederholung"])
            if nd:
                cur = con.execute(
                    "INSERT INTO aufgaben (titel, beschreibung, person_id, faellig, uhrzeit, punkte, "
                    "erstellt_am, erstellt_von, wiederholung, frei) "
                    "VALUES (?, ?, ?, ?, ?, ?, datetime('now','localtime'), ?, ?, ?)",
                    (a["titel"], a["beschreibung"], None if a["frei"] else a["person_id"], nd.isoformat(),
                     a["uhrzeit"], a["punkte"], a["erstellt_von"], a["wiederholung"],
                     a["frei"]))  # Schritt 229: freie Aufgabe bleibt beim nächsten Mal frei
                con.execute("UPDATE aufgaben SET folge_id = ? WHERE id = ?",
                            (cur.lastrowid, aufgabe_id))
                con.commit()
    con.close()
    return redirect(url_for("aufgaben"))


# ---- Schritt 229: Freie Aufgaben -------------------------------------------
def _aufgabe_antwort(ok, meldung):
    """Antwort für Übernehmen/Freigeben: fürs Handy als Daten, sonst als Meldung auf der Seite."""
    if request.args.get("json"):
        from flask import jsonify
        return jsonify({"ok": ok, "meldung": meldung})
    flash(meldung)
    return redirect(url_for("aufgaben"))


@app.route("/aufgaben/<int:aufgabe_id>/uebernehmen", methods=["POST"])
@login_required
def aufgabe_uebernehmen(aufgabe_id):
    if not current_user.ist_eltern and not aufgaben_regeln()["uebernehmen"]:  # Schritt 232
        return _aufgabe_antwort(False, "Freie Aufgaben verteilen gerade nur Mama und Papa.")
    con = db.verbindung()
    sperre(con)  # zwei gleichzeitige Tipper laufen nacheinander
    # Die Bedingung steht im Befehl selbst: nur wer die Zeile wirklich ändert, hat die Aufgabe.
    # Fest zugewiesene Aufgaben (frei = 0) trifft der Befehl nie.
    cur = con.execute("UPDATE aufgaben SET person_id = ?, uebernommen_am = datetime('now','localtime') "
                      "WHERE id = ? AND frei = 1 AND person_id IS NULL AND erledigt = 0",
                      (current_user.id, aufgabe_id))
    geklappt = cur.rowcount == 1
    a = con.execute("SELECT titel FROM aufgaben WHERE id = ?", (aufgabe_id,)).fetchone()
    con.commit()
    con.close()
    if not geklappt:
        return _aufgabe_antwort(False, "Diese Aufgabe ist nicht mehr frei – jemand war schneller.")
    protokoll("hat freie Aufgabe übernommen", current_user.name, a["titel"])
    return _aufgabe_antwort(True, f"🙋 „{a['titel']}“ gehört jetzt dir.")


@app.route("/aufgaben/<int:aufgabe_id>/freigeben", methods=["POST"])
@login_required
def aufgabe_freigeben(aufgabe_id):
    if not current_user.ist_eltern and not aufgaben_regeln()["freigeben"]:  # Schritt 232
        return _aufgabe_antwort(False, "Abgeben darfst du eine übernommene Aufgabe nur mit Mama oder Papa.")
    con = db.verbindung()
    sperre(con)
    # Nur ursprünglich freie, noch nicht erledigte Aufgaben - und nur die eigene (Eltern: jede)
    sql = ("UPDATE aufgaben SET person_id = NULL, uebernommen_am = NULL "
           "WHERE id = ? AND frei = 1 AND erledigt = 0 AND person_id IS NOT NULL")
    par = [aufgabe_id]
    if not current_user.ist_eltern:
        sql += " AND person_id = ?"
        par.append(current_user.id)
    vorher = con.execute("SELECT titel, person_id FROM aufgaben WHERE id = ?", (aufgabe_id,)).fetchone()
    geklappt = con.execute(sql, par).rowcount == 1
    con.commit()
    con.close()
    if not geklappt:
        return _aufgabe_antwort(False, "Diese Aufgabe kann nicht freigegeben werden.")
    protokoll("hat Aufgabe wieder freigegeben", person_name(vorher["person_id"]), vorher["titel"])
    return _aufgabe_antwort(True, f"↩ „{vorher['titel']}“ ist wieder frei.")


def freie_aufgaben():
    """Für die Vorlagen (z. B. Handy): offene freie Aufgaben und die, die ich freigeben darf."""
    leer = {"offen": [], "meine": []}
    if not current_user.is_authenticated:
        return leer
    try:
        con = db.verbindung()
        offen = [dict(z) for z in con.execute(
            "SELECT id, titel, beschreibung, punkte, faellig, uhrzeit FROM aufgaben "
            "WHERE frei = 1 AND person_id IS NULL AND erledigt = 0 AND faellig <= ? "
            "ORDER BY faellig, uhrzeit, id", (date.today().isoformat(),)).fetchall()]
        sql = "SELECT id FROM aufgaben WHERE frei = 1 AND erledigt = 0 AND person_id IS NOT NULL"
        par = []
        if not current_user.ist_eltern:
            sql += " AND person_id = ?"
            par.append(current_user.id)
        meine = [z[0] for z in con.execute(sql, par).fetchall()]
        con.close()
        return {"offen": offen, "meine": meine}
    except Exception:
        return leer  # die Seite soll auch dann laden, wenn hier etwas schiefgeht


app.jinja_env.globals["freie_aufgaben"] = freie_aufgaben


@app.route("/aufgaben/<int:aufgabe_id>/rueckgaengig", methods=["POST"])
@login_required
def aufgabe_rueckgaengig(aufgabe_id):
    from flask import abort
    con = db.verbindung()
    a = con.execute("SELECT * FROM aufgaben WHERE id = ?", (aufgabe_id,)).fetchone()
    # 21.11.2026 (Wunsch): wer aus Versehen abgehakt hat, darf seine EIGENE Aufgabe zurückstellen; Eltern alle
    if not current_user.ist_eltern and not (a and a["person_id"] == current_user.id):
        con.close()
        abort(403)
    zurueck = False  # Schritt 228: True nur für den Klick, der wirklich zurücknimmt
    if a and a["erledigt"]:
        sperre(con)
        cur0 = con.execute("UPDATE aufgaben SET erledigt = 0, erledigt_am = NULL "
                           "WHERE id = ? AND erledigt = 1", (aufgabe_id,))
        zurueck = cur0.rowcount == 1
        uebersprungen = "uebersprungen" in a.keys() and bool(a["uebersprungen"])   # 22.11.: Tonne nicht rausgestellt
        if zurueck and uebersprungen:   # dafür gab es keine Punkte → auch keine abziehen
            con.execute("UPDATE aufgaben SET uebersprungen = 0 WHERE id = ?", (aufgabe_id,))
        elif zurueck:
            # So viele Punkte gab es beim letzten Abhaken (die Aufgabe kann inzwischen geändert sein) –
            # 29.11.2026 (Punkte aus/an): höchstens, was zu dieser Aufgabe noch gutgeschrieben ist (Netto aller
            # Buchungen). Abgehakt bei Punkte AUS = nichts gebucht = beim Zurücknehmen auch nichts abziehen.
            menge = punkte_aufgabe_rest(con, aufgabe_id, a["person_id"])
            punkte_bewegen(con, a["person_id"], -menge, "Rückgängig: " + a["titel"],
                           "aufgabe_zurueck", current_user.name, aufgabe_id)
        con.commit()
    if zurueck:
        protokoll("hat Abhaken rückgängig gemacht", person_name(a["person_id"]), a["titel"])
        if a["folge_id"]:
            con.execute("DELETE FROM aufgaben WHERE id = ? AND erledigt = 0", (a["folge_id"],))
            con.execute("UPDATE aufgaben SET folge_id = NULL WHERE id = ?", (aufgabe_id,))
            con.commit()
    con.close()
    if zurueck:
        flash(f"↩ „{a['titel']}“ ist wieder offen.")
    if request.form.get("zurueck") == "woche":   # 21.11.2026: aus der Wochenansicht → zurück in die Wochenansicht
        return redirect(url_for("woche"))
    return redirect(url_for("aufgaben"))


@app.route("/aufgaben/<int:aufgabe_id>/loeschen", methods=["POST"])
@login_required
def aufgabe_loeschen(aufgabe_id):
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    con = db.verbindung()
    z = con.execute("SELECT titel, person_id FROM aufgaben WHERE id = ?", (aufgabe_id,)).fetchone()
    con.execute("DELETE FROM aufgaben WHERE id = ?", (aufgabe_id,))
    con.commit()
    con.close()
    if z:
        protokoll("hat Aufgabe gelöscht", person_name(z["person_id"]), z["titel"])
    flash("Aufgabe gelöscht.")
    return redirect(url_for("aufgaben"))


def person_name(pid):
    con = db.verbindung()
    z = con.execute("SELECT name FROM personen WHERE id = ?", (pid,)).fetchone()
    con.close()
    return z["name"] if z else None


def protokoll(aktion, betroffen=None, objekt=None, alt=None, neu=None):
    con = db.verbindung()
    con.execute("INSERT INTO historie (benutzer, aktion, betroffen, objekt, alt, neu) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (current_user.name, aktion, betroffen, objekt, alt, neu))
    con.execute("DELETE FROM historie WHERE zeit < datetime('now','localtime','-' || ? || ' days')",
                (historie_tage(),))
    con.commit()
    con.close()


# ---- Schritt 228: Punkte-Buchhaltung -------------------------------------
# Punkte werden NUR noch über punkte_bewegen() geändert. So stimmen Punktestand
# und Verlauf immer überein.
def sperre(con):
    """Schreibsperre holen, damit zwei gleichzeitige Klicks nacheinander laufen."""
    if not con.in_transaction:
        con.execute("BEGIN IMMEDIATE")


def punkte_stand(con, pid):
    """Punktestand = Summe aller Buchungen dieser Person."""
    return con.execute("SELECT COALESCE(SUM(punkte), 0) FROM punkte_buchungen "
                       "WHERE person_id = ?", (pid,)).fetchone()[0]


def punkte_an(con=None):
    """29.11.2026 (Modul „⭐ Punkte“, module_liste.py): Gibt es überhaupt Punkte? Aus = einstellungen.bereich_aus_punkte = '1'.
    Aus heißt: punkte_bewegen() bucht nichts (außer Zurücksetzen/Rückgängig) und nirgends steht ein ⭐."""
    try:
        return K.lesen("bereich_aus_punkte", con=con) != "1"
    except Exception:
        return True


# Diese Buchungen gehen auch bei Punkte AUS (Zurücksetzen ist auch dann erlaubt) – bereich_punkte.py
PUNKTE_ARTEN_IMMER = ("zurueckgesetzt", "zurueckgesetzt_rueck")


def punkte_aufgabe_netto(con, aufgabe_id, pid=None):
    """Was zu dieser Aufgabe gerade gutgeschrieben ist: Netto aller Buchungen „aufgabe“ + „aufgabe_zurueck“ (gewünschte
    Mengen). Bei normalem Betrieb 0 (offen) bzw. die Punkte (abgehakt)."""
    return con.execute("SELECT COALESCE(SUM(COALESCE(gewuenscht, punkte)), 0) FROM punkte_buchungen "
                       "WHERE aufgabe_id = ? AND art IN ('aufgabe', 'aufgabe_zurueck')" + (" AND person_id = ?" if pid else ""),
                       (aufgabe_id, pid) if pid else (aufgabe_id,)).fetchone()[0]   # Prüfer Runde 2: je Person


def punkte_aufgabe_gutschrift(con, aufgabe_id, punkte, pid=None):
    """29.11.2026 (Prüfer, Runde 1): Abhaken bucht nur, was noch fehlt – max(0, punkte − Netto). Sonst gäbe es nach
    „AN abhaken → AUS zurücknehmen (kein Abzug) → AN abhaken“ die Punkte doppelt."""
    return max(0, int(punkte or 0) - punkte_aufgabe_netto(con, aufgabe_id, pid))


def punkte_aufgabe_rest(con, aufgabe_id, pid=None):
    """Was beim Zurücknehmen einer Aufgabe abgezogen wird: die Menge des letzten Abhakens, aber höchstens das Netto aller
    Buchungen dieser Aufgabe (gewünschte Mengen) – nie unter 0. Ohne Buchung (z. B. bei Punkte AUS abgehakt): 0."""
    g = con.execute("SELECT COALESCE(gewuenscht, punkte) AS menge FROM punkte_buchungen "
                    "WHERE aufgabe_id = ? AND art = 'aufgabe'" + (" AND person_id = ?" if pid else "") + " ORDER BY id DESC LIMIT 1",
                    (aufgabe_id, pid) if pid else (aufgabe_id,)).fetchone()
    return max(0, min(g["menge"] if g else 0, punkte_aufgabe_netto(con, aufgabe_id, pid)))


def punkte_bewegen(con, pid, delta, grund, art, von=None, aufgabe_id=None):
    """Bucht Punkte (plus oder minus) und gibt die wirklich gebuchte Menge zurück.

    Der Stand fällt nie unter 0: Ist weniger da als abgezogen werden soll, wird nur
    der vorhandene Rest gebucht und die gewünschte Menge in 'gewuenscht' gemerkt.
    Der Aufrufer macht anschließend con.commit().
    29.11.2026: Punkte AUS (punkte_an) ⇒ keine Buchung, Rückgabe 0 – außer PUNKTE_ARTEN_IMMER.
    """
    delta = int(delta)
    if delta == 0:
        return 0
    if art not in PUNKTE_ARTEN_IMMER and not punkte_an(con):
        return 0
    sperre(con)
    stand = punkte_stand(con, pid)
    echt = delta if stand + delta >= 0 else -stand
    con.execute("INSERT INTO punkte_buchungen (person_id, punkte, grund, art, von, aufgabe_id, gewuenscht) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (pid, echt, grund, art, von, aufgabe_id, delta if echt != delta else None))
    # Die Zahl bei der Person ist nur noch eine Kopie der Summe (für schnelle Anzeige)
    con.execute("UPDATE personen SET punkte = ? WHERE id = ?", (stand + echt, pid))
    return echt


app.jinja_env.globals["punkte_an"] = punkte_an   # 29.11.2026: Vorlagen blenden ⭐/Punkte bei AUS aus


@app.route("/historie")
@login_required
def historie():
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    f_person = request.args.get("person", "")
    f_aktion = request.args.get("aktion", "")
    f_datum = request.args.get("datum", "")
    sql = "SELECT * FROM historie WHERE 1=1"
    params = []
    if f_person:
        sql += " AND (benutzer = ? OR betroffen = ?)"
        params += [f_person, f_person]
    if f_aktion:
        sql += " AND aktion LIKE ?"
        params.append("%" + f_aktion + "%")
    if f_datum:
        sql += " AND substr(zeit,1,10) = ?"
        params.append(f_datum)
    sql += " ORDER BY id DESC LIMIT 200"
    con = db.verbindung()
    eintraege = con.execute(sql, params).fetchall()
    namen = con.execute("SELECT name FROM personen WHERE coalesce(archiviert, 0) = 0 ORDER BY name").fetchall()
    con.close()
    return render_template("historie.html", eintraege=eintraege, namen=namen,
                           f_person=f_person, f_aktion=f_aktion, f_datum=f_datum)


@app.route("/kalender", methods=["GET", "POST"])
@login_required
def kalender():
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    if request.method == "POST":
        name = request.form["name"].strip()
        url = request.form["url"].strip()
        pid = request.form.get("person_id") or None
        if not name or not url.lower().startswith(("http://", "https://", "webcal://")):
            flash("Bitte einen Namen und einen gültigen Link (https:// oder webcal://) eingeben.")
            return redirect(url_for("kalender"))
        con = db.verbindung()
        cur = con.execute("INSERT INTO kalender_quellen (name, url, person_id) VALUES (?, ?, ?)",
                          (name, url, pid))
        qid = cur.lastrowid
        con.commit()
        con.close()
        import kalender_sync
        flash(kalender_sync.sync_quelle(qid))
        protokoll("hat Kalender verbunden", person_name(pid) if pid else None, name)
        return redirect(url_for("kalender"))
    con = db.verbindung()
    quellen = con.execute(
        "SELECT q.id, q.name, q.letzte_aktualisierung, q.fehler, q.anzahl, q.datei_token, q.abruf, q.gueltig_bis, "
        "p.name AS pname, p.emoji AS pemoji FROM kalender_quellen q "
        "LEFT JOIN personen p ON p.id = q.person_id WHERE coalesce(q.art, 'kalender') != 'muell' "   # Müll: eigene Seite
        "ORDER BY q.name").fetchall()
    leute = con.execute("SELECT id, name, emoji FROM personen WHERE coalesce(archiviert, 0) = 0 ORDER BY rolle, name").fetchall()
    con.close()
    return render_template("kalender.html", quellen=quellen, leute=leute)


# ⚠ HINWEIS (Neuordnung 7b, 26.11.2026): „kalender_aktualisieren“ wird beim Start ersetzt durch bereich_kalender.neu_kalender_aktualisieren (Kalender neu laden). Änderungen DORT machen.
@app.route("/kalender/<int:qid>/aktualisieren", methods=["POST"])
@login_required
def kalender_aktualisieren(qid):
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    import kalender_sync
    flash(kalender_sync.sync_quelle(qid))
    return redirect(url_for("kalender"))


# ⚠ HINWEIS (Neuordnung 7b, 26.11.2026): „kalender_loeschen“ wird beim Start ersetzt durch bereich_kalender.neu_kalender_loeschen (Kalender löschen). Änderungen DORT machen.
@app.route("/kalender/<int:qid>/loeschen", methods=["POST"])
@login_required
def kalender_loeschen(qid):
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    con = db.verbindung()
    z = con.execute("SELECT name FROM kalender_quellen WHERE id = ?", (qid,)).fetchone()
    con.execute("DELETE FROM kalender_quellen WHERE id = ?", (qid,))
    con.commit()
    con.close()
    if z:
        protokoll("hat Kalender entfernt", None, z["name"])
        flash("Kalender entfernt.")
    return redirect(url_for("kalender"))


LAENDER = [("DE-BW", "Baden-Württemberg"), ("DE-BY", "Bayern"), ("DE-BE", "Berlin"),
           ("DE-BB", "Brandenburg"), ("DE-HB", "Bremen"), ("DE-HH", "Hamburg"),
           ("DE-HE", "Hessen"), ("DE-MV", "Mecklenburg-Vorpommern"),
           ("DE-NI", "Niedersachsen"), ("DE-NW", "Nordrhein-Westfalen"),
           ("DE-RP", "Rheinland-Pfalz"), ("DE-SL", "Saarland"), ("DE-SN", "Sachsen"),
           ("DE-ST", "Sachsen-Anhalt"), ("DE-SH", "Schleswig-Holstein"),
           ("DE-TH", "Thüringen")]


@app.route("/ferien", methods=["GET", "POST"])
@login_required
def ferien_einstellungen():
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    gueltig = dict(LAENDER)
    con = db.verbindung()
    if request.method == "POST":
        land = request.form.get("land", "DE-NW")
        if land not in gueltig:
            land = "DE-NW"
        con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) "
                    "VALUES ('ferien_land', ?)", (land,))
        for p in con.execute("SELECT id FROM personen WHERE coalesce(archiviert, 0) = 0").fetchall():
            pl = request.form.get("p_" + str(p["id"]), "")
            if pl not in gueltig or pl == land:
                pl = None
            con.execute("UPDATE personen SET ferien_land = ? WHERE id = ?", (pl, p["id"]))
        con.commit()
        con.close()
        import ferien_sync
        ferien_sync.alle_aktualisieren()
        protokoll("hat Ferien-Bundesland geändert", None, gueltig[land])
        flash("Gespeichert. Ferien und Feiertage wurden neu geladen.")
        return redirect(url_for("ferien_einstellungen"))
    land = K.ferienland(con=con)
    leute = con.execute("SELECT id, name, emoji, ferien_land FROM personen "
                        "WHERE coalesce(archiviert, 0) = 0 ORDER BY rolle, name").fetchall()
    liste = con.execute("SELECT * FROM ferien WHERE land = ? AND ende >= ? "
                        "ORDER BY start LIMIT 30", (land, date.today().isoformat())).fetchall()
    con.close()
    return render_template("ferien.html", land=land, laender=LAENDER, leute=leute, liste=liste)



def frei_an(iso):
    con = db.verbindung()
    land = K.ferienland(con=con)
    zeilen = con.execute("SELECT name, art FROM ferien WHERE land = ? AND start <= ? AND ende >= ? "
                         "ORDER BY art DESC", (land, iso, iso)).fetchall()
    con.close()
    return [dict(z) for z in zeilen]


def frei_tage(von, bis):
    """30.11.2026: frei_an für jeden Tag von `von` bis `bis` (date, je einschließlich) – mit EINER Abfrage.

    Liefert {"JJJJ-MM-TT": [{"name", "art"} ...]} für jeden Tag des Zeitraums (auch leere Listen);
    je Tag genau das, was frei_an(tag) liefert (gleiche Bedingung, gleiche Reihenfolge art DESC).
    """
    from datetime import timedelta
    con = db.verbindung()
    land = K.ferienland(con=con)
    zeilen = con.execute("SELECT name, art, start, ende FROM ferien WHERE land = ? AND start <= ? AND ende >= ? "
                         "ORDER BY art DESC", (land, bis.isoformat(), von.isoformat())).fetchall()
    con.close()
    aus = {}
    d = von
    while d <= bis:
        iso = d.isoformat()
        aus[iso] = [{"name": z["name"], "art": z["art"]} for z in zeilen if z["start"] <= iso and z["ende"] >= iso]
        d += timedelta(days=1)
    return aus


@app.route("/punkte")
@login_required
def punkte_seite():
    if not current_user.ist_eltern:  # Schritt 81: Kinder nutzen Beloni
        return redirect(url_for("beloni"))
    con = db.verbindung()
    if current_user.ist_eltern:
        kinder = con.execute("SELECT id, name, emoji, farbe, punkte FROM personen "
                             "WHERE coalesce(archiviert, 0) = 0 AND rolle = 'kind' ORDER BY name").fetchall()
        offen = con.execute("SELECT e.*, p.name AS pname, p.emoji AS pemoji FROM einloesungen e "
                            "JOIN personen p ON p.id = e.person_id "
                            "WHERE e.status = 'angefragt' ORDER BY e.id").fetchall()
        verlauf = con.execute("SELECT b.*, p.name AS pname FROM punkte_buchungen b "
                              "JOIN personen p ON p.id = b.person_id "
                              "ORDER BY b.zeit DESC, b.id DESC LIMIT 50").fetchall()
    else:
        kinder = con.execute("SELECT id, name, emoji, farbe, punkte FROM personen WHERE id = ?",
                             (current_user.id,)).fetchall()
        offen = con.execute("SELECT e.*, p.name AS pname, p.emoji AS pemoji FROM einloesungen e "
                            "JOIN personen p ON p.id = e.person_id "
                            "WHERE e.status = 'angefragt' AND e.person_id = ? ORDER BY e.id",
                            (current_user.id,)).fetchall()
        verlauf = con.execute("SELECT b.*, p.name AS pname FROM punkte_buchungen b "
                              "JOIN personen p ON p.id = b.person_id WHERE b.person_id = ? "
                              "ORDER BY b.zeit DESC, b.id DESC LIMIT 50", (current_user.id,)).fetchall()
    belohnungen = con.execute("SELECT * FROM belohnungen WHERE aktiv = 1 ORDER BY kosten").fetchall()
    con.close()
    kontostand = kinder[0]["punkte"] if (not current_user.ist_eltern and kinder) else 0
    return render_template("punkte.html", kinder=kinder, offen=offen, verlauf=verlauf,
                           belohnungen=belohnungen, kontostand=kontostand)


@app.route("/punkte/buchen", methods=["POST"])
@login_required
def punkte_buchen():
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    try:
        pid = int(request.form["person_id"])
        menge = abs(int(request.form["punkte"]))
    except ValueError:
        flash("Bitte eine gültige Punktezahl eingeben.")
        return redirect(url_for("punkte_seite"))
    art = "abzug" if request.form.get("art") == "abzug" else "bonus"
    grund = request.form.get("grund", "").strip()[:100] or ("Abzug" if art == "abzug" else "Bonus")
    delta = -menge if art == "abzug" else menge
    name = person_name(pid)
    if not name or menge == 0:
        flash("Bitte Person und Punkte prüfen.")
        return redirect(url_for("punkte_seite"))
    con = db.verbindung()
    sperre(con)
    # Schritt 228: Schutz vor Doppeltippen - dieselbe Buchung innerhalb von 5 Sekunden zählt nur einmal
    doppelt = con.execute(
        "SELECT 1 FROM punkte_buchungen WHERE person_id = ? AND art = ? AND grund = ? "
        "AND COALESCE(gewuenscht, punkte) = ? AND zeit >= datetime('now','localtime','-5 seconds')",
        (pid, art, grund, delta)).fetchone()
    if doppelt:
        con.rollback()
        con.close()
        flash("Diese Buchung wurde gerade schon gespeichert.")
        return redirect(url_for("punkte_seite"))
    echt = punkte_bewegen(con, pid, delta, grund, art, current_user.name)
    con.commit()
    con.close()
    protokoll("hat Punkte " + ("abgezogen" if art == "abzug" else "gutgeschrieben"),
              name, grund, None, f"{echt:+d}")
    if echt != delta:
        # Es war weniger da als abgezogen werden sollte
        flash(f"{name}: nur {abs(echt)} von {abs(delta)} Punkten abgezogen – mehr war nicht da.")
    else:
        flash(f"{name}: {delta:+d} Punkte gebucht.")
    return redirect(url_for("punkte_seite"))


@app.route("/punkte/belohnung/neu", methods=["POST"])
@login_required
def belohnung_neu():
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    titel = request.form["titel"].strip()[:80]
    try:
        kosten = int(request.form["kosten"])
    except ValueError:
        kosten = 0
    if not titel or kosten < 1:
        flash("Bitte Titel und Preis (mindestens 1 Punkt) angeben.")
    else:
        con = db.verbindung()
        con.execute("INSERT INTO belohnungen (titel, kosten) VALUES (?, ?)", (titel, kosten))
        con.commit()
        con.close()
        protokoll("hat Belohnung eingefügt", None, titel, None, str(kosten) + " Punkte")
        flash("Belohnung gespeichert.")
    return redirect(url_for("punkte_seite"))


@app.route("/punkte/belohnung/<int:bid>/loeschen", methods=["POST"])
@login_required
def belohnung_loeschen(bid):
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    con = db.verbindung()
    con.execute("UPDATE belohnungen SET aktiv = 0 WHERE id = ?", (bid,))
    con.commit()
    con.close()
    flash("Belohnung entfernt.")
    return redirect(url_for("punkte_seite"))


@app.route("/punkte/einloesen/<int:bid>", methods=["POST"])
@login_required
def punkte_einloesen(bid):
    from flask import abort
    if current_user.ist_eltern:
        abort(403)
    return redirect(url_for("beloni"))  # Schritt 81: Einlösen nur noch über Beloni
    con = db.verbindung()
    b = con.execute("SELECT * FROM belohnungen WHERE id = ? AND aktiv = 1", (bid,)).fetchone()
    p = con.execute("SELECT punkte FROM personen WHERE id = ?", (current_user.id,)).fetchone()
    if not b:
        con.close()
        abort(404)
    if p["punkte"] < b["kosten"]:
        flash("Dafür reichen die Punkte noch nicht.")
    else:
        con.execute("INSERT INTO einloesungen (person_id, titel, kosten) VALUES (?, ?, ?)",
                    (current_user.id, b["titel"], b["kosten"]))
        con.commit()
        protokoll("möchte Belohnung einlösen", current_user.name, b["titel"], None,
                  str(b["kosten"]) + " Punkte")
        flash("Anfrage gesendet. Mama oder Papa bestätigen sie.")
    con.close()
    return redirect(url_for("punkte_seite"))


@app.route("/punkte/einloesung/<int:eid>/<aktion>", methods=["POST"])
@login_required
def einloesung_entscheiden(eid, aktion):
    from flask import abort
    if not current_user.ist_eltern or aktion not in ("bestaetigen", "ablehnen"):
        abort(403)
    con = db.verbindung()
    e = con.execute("SELECT * FROM einloesungen WHERE id = ? AND status = 'angefragt'",
                    (eid,)).fetchone()
    if not e:
        con.close()
        flash("Diese Anfrage ist schon entschieden.")
        return redirect(url_for("punkte_seite"))
    name = person_name(e["person_id"])
    if aktion == "bestaetigen":
        p = con.execute("SELECT punkte FROM personen WHERE id = ?", (e["person_id"],)).fetchone()
        if p["punkte"] < e["kosten"]:
            con.close()
            flash("Es sind nicht mehr genug Punkte vorhanden.")
            return redirect(url_for("punkte_seite"))
        # Schritt 228: erst die Anfrage "gewinnen", dann abbuchen - beides in einem Schritt
        sperre(con)
        cur0 = con.execute("UPDATE einloesungen SET status = 'bestaetigt', entschieden_von = ? "
                           "WHERE id = ? AND status = 'angefragt'", (current_user.name, eid))
        echt = (punkte_bewegen(con, e["person_id"], -e["kosten"], e["titel"], "einloesung",
                               current_user.name) if cur0.rowcount == 1 else None)
        if echt != -e["kosten"]:
            con.rollback()  # schon entschieden oder Punkte reichen nicht mehr: nichts ändern
            con.close()
            flash("Diese Anfrage ist schon entschieden oder die Punkte reichen nicht mehr.")
            return redirect(url_for("punkte_seite"))
        flash(f"Bestätigt: {name} hat „{e['titel']}“ eingelöst.")
    else:
        con.execute("UPDATE einloesungen SET status = 'abgelehnt', entschieden_von = ? WHERE id = ?",
                    (current_user.name, eid))
        flash("Anfrage abgelehnt. Die Punkte bleiben erhalten.")
    con.commit()
    con.close()
    protokoll("hat Einlösung " + ("bestätigt" if aktion == "bestaetigen" else "abgelehnt"),
              name, e["titel"])
    return redirect(url_for("punkte_seite"))


MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August",
          "September", "Oktober", "November", "Dezember"]
SPRUECHE = {1: "👑 Aufgaben-Champion! Alle verneigen sich.",
            2: "🥈 Fast ganz oben! Noch ein Zimmer aufräumen und die Krone gehört dir.",
            3: "🥉 Bronze glänzt auch schön. Da geht noch was!"}


@app.route("/podest")
@login_required
def podest():
    from datetime import timedelta
    heute = date.today()
    try:
        m = request.args.get("m", "")
        jahr, mon = int(m[:4]), int(m[5:7])
        date(jahr, mon, 1)
    except (ValueError, TypeError):
        jahr, mon = heute.year, heute.month
    if (jahr, mon) > (heute.year, heute.month):
        jahr, mon = heute.year, heute.month
    monat = f"{jahr:04d}-{mon:02d}"
    vor = date(jahr, mon, 1) - timedelta(days=1)
    nach = (date(jahr, mon, 28) + timedelta(days=4)).replace(day=1)
    con = db.verbindung()
    kinder = con.execute("SELECT id, name, emoji, farbe, bild FROM personen WHERE coalesce(archiviert, 0) = 0 "
                         "AND (rolle = 'kind' OR (? AND rolle = 'eltern'))", (1 if podest_mit_eltern() else 0,)).fetchall()
    ergebnis = []
    for k in kinder:
        a = con.execute("SELECT COALESCE(SUM(punkte),0), COUNT(*) FROM aufgaben "
                        "WHERE person_id = ? AND erledigt = 1 AND substr(erledigt_am,1,7) = ?",
                        (k["id"], monat)).fetchone()
        b = con.execute("SELECT COALESCE(SUM(punkte),0) FROM punkte_buchungen "
                        "WHERE person_id = ? AND art IN ('aufgabe','aufgabe_zurueck','bonus','abzug') "
                        "AND substr(zeit,1,7) = ?",  # Schritt 228: Aufgaben kommen aus den Buchungen
                        (k["id"], monat)).fetchone()
        ergebnis.append({"id": k["id"], "bild": k["bild"], "name": k["name"], "emoji": k["emoji"], "farbe": k["farbe"],
                         "punkte": b[0], "aufgaben": a[1]})
    con.close()
    ergebnis.sort(key=lambda x: (-x["punkte"], x["name"]))
    letzter = None
    for i, e in enumerate(ergebnis):
        if letzter is not None and e["punkte"] == letzter["punkte"]:
            e["platz"] = letzter["platz"]
        else:
            e["platz"] = i + 1
        letzter = e
        e["spruch"] = SPRUECHE.get(e["platz"], "🛋 Das Sofa wartet schon auf dich ...")
    top = [e for e in ergebnis if e["platz"] <= 3][:3]
    rest = [e for e in ergebnis if e not in top]
    slots = [None, None, None]
    for e in top:
        slots[{1: 1, 2: 0, 3: 2}[e["platz"]] if slots[{1: 1, 2: 0, 3: 2}[e["platz"]]] is None else
              [i for i in (1, 0, 2) if slots[i] is None][0]] = e
    alle_null = bool(ergebnis) and all(e["punkte"] <= 0 for e in ergebnis)
    return render_template("podest.html", slots=slots, rest=rest, monat_name=MONATE[mon - 1],
                           jahr=jahr, vor=f"{vor.year:04d}-{vor.month:02d}",
                           nach=f"{nach.year:04d}-{nach.month:02d}",
                           ist_aktuell=(monat == f"{heute.year:04d}-{heute.month:02d}"),
                           alle_null=alle_null, keine=not ergebnis)


FOTO_DIR = Path.home() / "familie" / "fotos"
app.config["MAX_CONTENT_LENGTH"] = 12 * 1024 * 1024


# 30.11.2026 (Papa: „Namensschilder schauen trostlos aus“): Wer noch kein eigenes Foto hat, bekommt ein Capibara
# (Maskottchen, 10 Bilder von ChatGPT, static/capibara). Feste Zuordnung je Person – kein Zufall, sonst wirkt die
# Seite für den Live-Kanal ständig „geändert“.
def capi_nr(person_id):
    return (max(1, int(person_id)) - 1) % 10 + 1


def capi_bild(person_id):
    return f"/static/capibara/capi_{capi_nr(person_id)}.jpg"


app.jinja_env.globals["capi_bild"] = capi_bild


@app.route("/bild/<int:person_id>")
def profilbild(person_id):
    from flask import send_from_directory
    pfad = FOTO_DIR / f"profil_{person_id}.jpg"
    if not pfad.exists():   # Foto fehlt (neue Person, Probe-/Demo-Kopie) → Capibara statt kaputtem Bild
        return send_from_directory(Path(app.static_folder) / "capibara", f"capi_{capi_nr(person_id)}.jpg", max_age=3600)
    return send_from_directory(FOTO_DIR, pfad.name, max_age=86400)


@app.route("/personen/<int:person_id>/bild", methods=["POST"])
@login_required
def profilbild_hochladen(person_id):
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    name = person_name(person_id)
    datei = request.files.get("bild")
    if not name or not datei or not datei.filename:
        flash("Bitte ein Bild auswählen.")
        return redirect(url_for("personen"))
    try:
        from PIL import Image, ImageOps
        img = Image.open(datei.stream)
        img = ImageOps.exif_transpose(img).convert("RGB")
        img = ImageOps.fit(img, (300, 300))
        FOTO_DIR.mkdir(parents=True, exist_ok=True)
        img.save(FOTO_DIR / f"profil_{person_id}.jpg", "JPEG", quality=85)
    except Exception:
        flash("Das Bild konnte nicht gelesen werden. Bitte JPG oder PNG verwenden.")
        return redirect(url_for("personen"))
    con = db.verbindung()
    con.execute("UPDATE personen SET bild = ? WHERE id = ?",
                (datetime.now().strftime("%Y%m%d%H%M%S"), person_id))
    con.commit()
    con.close()
    protokoll("hat Profilbild geändert", name, name)
    flash(f"Profilbild von {name} gespeichert.")
    return redirect(url_for("personen"))


@app.route("/personen/<int:person_id>/bild/entfernen", methods=["POST"])
@login_required
def profilbild_entfernen(person_id):
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    (FOTO_DIR / f"profil_{person_id}.jpg").unlink(missing_ok=True)
    con = db.verbindung()
    con.execute("UPDATE personen SET bild = NULL WHERE id = ?", (person_id,))
    con.commit()
    con.close()
    flash("Profilbild entfernt.")
    return redirect(url_for("personen"))


@app.route("/ping", methods=["POST"])
@login_required
def ping():
    con = db.verbindung()
    con.execute("UPDATE personen SET zuletzt_aktiv = datetime('now','localtime') WHERE id = ?",
                (current_user.id,))
    con.commit()
    con.close()
    return ("", 204)


@app.context_processor
def kreise_einfuegen():
    con = db.verbindung()
    zeilen = con.execute(
        "SELECT id, name, emoji, farbe, bild, "
        "(zuletzt_aktiv IS NOT NULL AND zuletzt_aktiv >= datetime('now','localtime','-2 minutes')) AS aktiv "
        "FROM personen WHERE coalesce(archiviert, 0) = 0 ORDER BY rolle, name").fetchall()
    ph = {r["schluessel"]: r["wert"] for r in con.execute(
        "SELECT schluessel, wert FROM einstellungen WHERE schluessel LIKE 'platzhalter\\_p%' ESCAPE '\\'")}
    con.close()
    # Schritt 91/144: alle grau. test003 (Wunsch): die angemeldete Person ist nach oben links gewandert –
    # an ihrem Platz in der Reihe steht ein Platzhalter mit (verrücktem) Emoji, einstellbar unter „Meine Ansicht“
    ich = current_user.id if current_user.is_authenticated else None
    zeilen = [dict(z, aktiv=False, ich=(z["id"] == ich),
                   platzhalter=platzhalter_emoji(z["id"], ph.get(f"platzhalter_p{z['id']}"))) for z in zeilen]
    return {"kreise": zeilen}


# test003: Platzhalter-Emojis für den freien Platz der angemeldeten Person
PLATZHALTER_EMOJIS = ["🤪", "🥴", "🤡", "👽", "🙃", "😵‍💫", "🦄", "🤖", "👻", "🐙", "🦖", "🥸", "🙈", "💨"]


def platzhalter_emoji(pid, wert=None):
    """Gewähltes Emoji der Person; „zufall“ = jeden Tag ein anderes (fest für den Tag)."""
    import random
    if wert == "zufall":
        return random.Random(f"{date.today()}-{pid}").choice(PLATZHALTER_EMOJIS)
    return wert if wert in PLATZHALTER_EMOJIS else "🤪"


app.jinja_env.globals.update(platzhalter_emojis=PLATZHALTER_EMOJIS,
                             platzhalter_wahl=lambda: _einst_wert(f"platzhalter_p{current_user.id}") or "🤪")



def naechstes_datum(faellig_iso, wdh):
    from datetime import timedelta
    f = date.fromisoformat(faellig_iso)
    basis = max(f, date.today())
    if wdh == "taeglich":
        return basis + timedelta(days=1)
    if wdh == "werktags":
        d = basis + timedelta(days=1)
        while d.weekday() >= 5:
            d += timedelta(days=1)
        return d
    if wdh == "woechentlich":
        d = f + timedelta(days=7)
        while d <= basis:
            d += timedelta(days=7)
        return d
    if wdh == "monatlich":
        d = f
        while d <= basis:
            m = d.month % 12 + 1
            j = d.year + (1 if d.month == 12 else 0)
            tag = f.day
            while True:
                try:
                    d = date(j, m, tag)
                    break
                except ValueError:
                    tag -= 1
        return d
    return None



def vorschau_tage(faellig_iso, wdh, von, bis):
    tage = []
    nd = naechstes_datum(faellig_iso, wdh)
    n = 0
    while nd and nd <= bis and n < 400:
        if nd >= von:
            tage.append(nd)
        nd = naechstes_datum(nd.isoformat(), wdh)
        n += 1
    return tage


@app.route("/aufgaben/<int:aufgabe_id>/bearbeiten", methods=["GET", "POST"])
@login_required
def aufgabe_bearbeiten(aufgabe_id):
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    con = db.verbindung()
    a = con.execute("SELECT * FROM aufgaben WHERE id = ?", (aufgabe_id,)).fetchone()
    if not a:
        con.close()
        abort(404)
    if a["erledigt"]:
        con.close()
        flash("Erledigte Aufgaben lassen sich nicht ändern. Bitte erst rückgängig machen.")
        return redirect(url_for("aufgaben"))
    if request.method == "POST":
        titel = request.form["titel"].strip()[:200]   # Audit 26.11.2026: Längengrenze (vorher unbegrenzt, 10.000 Zeichen gingen durch)
        beschreibung = request.form.get("beschreibung", "").strip()
        uhrzeit = request.form.get("uhrzeit", "").strip() or None
        faellig = request.form["faellig"]
        wdh = request.form.get("wiederholung", "")
        if wdh not in ("taeglich", "werktags", "woechentlich", "monatlich"):
            wdh = None
        person_id = a["person_id"]
        frei_wahl = request.form.get("person_id") == "frei"  # Schritt 229
        try:
            person_id = None if frei_wahl else int(request.form["person_id"])
            # 29.11.2026: fehlt das Feld (Punkte AUS blendet es aus), bleibt der alte Wert – nie still auf 0
            punkte = max(0, int(request.form.get("punkte", a["punkte"]) or 0))
            date.fromisoformat(faellig)
        except ValueError:
            titel = ""
        if not titel or not (frei_wahl or person_name(person_id)):
            con.close()
            flash("Bitte Titel, Person, Datum und gültige Punkte angeben.")
            return redirect(url_for("aufgabe_bearbeiten", aufgabe_id=aufgabe_id))
        # Schritt 229: "frei" gewählt -> freie Aufgabe ohne Person; andere Person gewählt -> fest
        # zugewiesen; Person unverändert -> bleibt, wie sie war
        if frei_wahl:
            frei_neu = 1
        elif person_id == a["person_id"]:
            frei_neu = a["frei"]
        else:
            frei_neu = 0
        con.execute("UPDATE aufgaben SET titel = ?, beschreibung = ?, person_id = ?, faellig = ?, "
                    "uhrzeit = ?, punkte = ?, wiederholung = ?, frei = ?, "
                    "uebernommen_am = CASE WHEN ? = 1 THEN uebernommen_am ELSE NULL END WHERE id = ?",
                    (titel, beschreibung, person_id, faellig, uhrzeit, punkte, wdh, frei_neu,
                     1 if (frei_neu and person_id is not None) else 0, aufgabe_id))
        con.commit()
        con.close()
        pk_an = punkte_an()   # 29.11.2026: Punkte AUS → keine Punkte im Verlaufstext
        alt = f"{a['titel']} · {a['faellig'][8:10]}.{a['faellig'][5:7]}." + (f" · {a['punkte']} Punkte" if pk_an else "")
        neu = f"{titel} · {faellig[8:10]}.{faellig[5:7]}." + (f" · {punkte} Punkte" if pk_an else "")
        protokoll("hat Aufgabe geändert", "frei für alle" if frei_wahl else person_name(person_id),
                  titel, alt, neu)
        flash("Aufgabe geändert.")
        return redirect(url_for("aufgaben"))
    leute = con.execute("SELECT id, name, emoji FROM personen WHERE coalesce(archiviert, 0) = 0 ORDER BY rolle, name").fetchall()
    con.close()
    return render_template("aufgabe_bearbeiten.html", a=a, leute=leute)



@app.route("/termine/<int:termin_id>/bearbeiten", methods=["GET", "POST"])
@login_required
def termin_bearbeiten(termin_id):
    from flask import abort
    if not current_user.ist_eltern and not kind_termine_eigene():
        abort(403)
    con = db.verbindung()
    t = con.execute("SELECT * FROM termine WHERE id = ?", (termin_id,)).fetchone()
    if not t:
        con.close()
        abort(404)
    if not current_user.ist_eltern and t["erstellt_von"] != current_user.id:   # test003: Kinder nur ihre eigenen
        con.close()
        abort(403)
    if request.method == "POST":
        titel = request.form["titel"].strip()[:200]   # Audit 26.11.2026: Längengrenze (vorher unbegrenzt, 10.000 Zeichen gingen durch)
        beschreibung = request.form.get("beschreibung", "").strip()
        datum = request.form["datum"]
        ganztaegig = 1 if request.form.get("ganztaegig") else 0
        von = request.form.get("von") or "00:00"
        bis = request.form.get("bis") or "23:59"
        person_id, _pids = _personen_aus_formular()  # test003: Mehrfachauswahl
        try:
            wichtigkeit = int(request.form.get("wichtigkeit", 4))
        except ValueError:
            wichtigkeit = 0
        e1 = erinnerung_minuten(request.form.get("erinnerung1"))
        e2 = erinnerung_minuten(request.form.get("erinnerung2"))
        wdh = request.form.get("wiederholung", "")
        if wdh not in ("taeglich", "woechentlich", "zweiwoechentlich", "monatlich", "jaehrlich"):
            wdh = None
        wtage = ",".join(x for x in request.form.getlist("wochentage") if x in list("0123456"))
        if wtage and not wdh:
            wdh = "woechentlich"
        wdh_bis = request.form.get("wdh_bis") or None
        try:
            if wdh_bis:
                date.fromisoformat(wdh_bis)
        except ValueError:
            wdh_bis = None
        ferien_p = 1 if request.form.get("ferien_pausieren") else 0
        if ganztaegig:
            von, bis = "00:00", "23:59"
        try:
            start = datetime.fromisoformat(datum + "T" + von)
            ende = datetime.fromisoformat(datum + "T" + bis)
        except ValueError:
            start = ende = None
        fehler = termin_zeit_pruefen(start, ganztaegig, wdh, e1, e2, t["start"])
        if fehler:
            con.close()
            flash(fehler)
            return redirect(url_for("termin_bearbeiten", termin_id=termin_id))
        if not titel or start is None or ende < start or not 1 <= wichtigkeit <= 6:
            con.close()
            flash("Bitte Titel, Datum und gültige Zeiten angeben.")
            return redirect(url_for("termin_bearbeiten", termin_id=termin_id))
        con.execute(
            "UPDATE termine SET titel = ?, beschreibung = ?, person_id = ?, start = ?, ende = ?, "
            "ganztaegig = ?, wichtigkeit = ?, erinnerung1_min = ?, erinnerung2_min = ?, "
            "wiederholung = ?, wochentage = ?, wiederholung_bis = ?, ferien_pausieren = ? WHERE id = ?",
            (titel, beschreibung, person_id, start.isoformat(timespec="minutes"),
             ende.isoformat(timespec="minutes"), ganztaegig, wichtigkeit,
             e1, e2, wdh, wtage or None,
             wdh_bis, ferien_p, termin_id))
        _termin_personen_setzen(con, termin_id, _pids)  # test003
        con.commit()
        con.close()
        alt = t["titel"] + " · " + t["start"][8:10] + "." + t["start"][5:7] + ". " + t["start"][11:16]
        neu = titel + " · " + datum[8:10] + "." + datum[5:7] + ". " + von
        protokoll("hat Termin geändert", person_name(person_id) if person_id else None,
                  titel, alt, neu)
        _c = db.verbindung()  # Schritt 88: Fahrzeit
        _c.execute("UPDATE termine SET fahrzeit = ? WHERE id = ?", (fahrzeit_aus_formular(), termin_id))
        if "ort" in request.form:   # test003: Adresse
            _c.execute("UPDATE termine SET ort = ? WHERE id = ?", ((request.form.get("ort") or "").strip()[:200] or None, termin_id))
        _c.commit()
        _c.close()
        # Schritt 71: Beloni-Termin verschoben? Kind und Begleitung per Handy informieren
        beloni_verschoben(termin_id, t["start"], start.isoformat(timespec="minutes"))
        if request.args.get("zurueck") == "woche":  # Schritt 93
            # test003 (Wunsch): statt Meldung oben eine kurze Info-Blase am geänderten Termin
            from flask import session as _sitzung
            _sitzung["test003_blase"] = {"text": "✅ Erfolgreich geändert", "termine": [termin_id], "aufgaben": []}
            return redirect(url_for("woche"))
        flash("Termin geändert.")
        return redirect(url_for("termine"))
    leute = con.execute("SELECT id, name, emoji FROM personen WHERE coalesce(archiviert, 0) = 0 ORDER BY name").fetchall()
    con.close()
    _c = db.verbindung()  # test003: gewählte Personen (mehrere oder eine; leer = Familie)
    gewaehlt = [z[0] for z in _c.execute("SELECT person_id FROM termin_personen WHERE termin_id = ?", (termin_id,))]
    _c.close()
    if not gewaehlt and t["person_id"] is not None:
        gewaehlt = [t["person_id"]]
    return render_template("termin_bearbeiten.html", t=t, leute=leute, gewaehlt=gewaehlt)



def login_fehlgeschlagen(zeile, eingabe):
    ip = request.remote_addr or "unbekannt"
    if zeile:
        benutzer = zeile["name"]
        objekt = "falsches Passwort, Gerät " + ip
    else:
        benutzer = (eingabe.strip()[:40] or "(leer)")
        objekt = "unbekannter Benutzer, Gerät " + ip
    con = db.verbindung()
    # 29.11.2026: Zeit von derselben Uhr wie die Sperr-Prüfung (anmelde_stand) – gleiches Format wie der Standardwert
    con.execute("INSERT INTO historie (zeit, benutzer, aktion, betroffen, objekt) VALUES (?, ?, ?, ?, ?)",
                (_sperre_jetzt(con).strftime("%Y-%m-%d %H:%M:%S"), benutzer, "Anmeldung fehlgeschlagen", None, objekt))
    con.execute("DELETE FROM historie WHERE zeit < datetime('now','localtime','-' || ? || ' days')",
                (historie_tage(),))
    con.commit()
    con.close()



from flask import session


GESCHUETZT = ("/personen", "/historie", "/kalender", "/ferien", "/fotos", "/system", "/sicherung", "/benachrichtigungen", "/geburtstage", "/countdowns/einstellungen", "/einstellungen")
PIN_NUR_NOCH = ("/system",)   # 21.11.2026: nur hier wird nach der Anmeldung noch einmal nach der PIN gefragt


# 29.11.2026 (Papa): EINE Sperr-Regel für alle Anmeldewege (PIN, Passwort, Muster, alte PIN, Eltern-PIN vor /system):
#   - SPERRE_VERSUCHE (5) Fehlversuche innerhalb von SPERRE_MINUTEN (5) Minuten → gesperrt,
#   - die Sperre dauert höchstens 5 Minuten ab dem letzten (5.) Fehlversuch, danach gibt es wieder volle 5 Versuche
#     (die Fehlversuche vor der Sperre zählen nicht weiter mit),
#   - es gibt KEINE 24-h-Sperre mehr (die Regel „30 in 24 h“ und der Merker anm_ok_* sind weg).
# Gezählt wird nur aus der Historie (Einträge „Anmeldung fehlgeschlagen…“ der Person); während der Sperre wird nichts
# geprüft und nichts gezählt.
SPERRE_VERSUCHE = 5
SPERRE_MINUTEN = 5
_FEHL_AKTIONEN = ("Anmeldung fehlgeschlagen", "Anmeldung fehlgeschlagen (PIN)")


def _sperre_jetzt(con):
    """Jetzt (Ortszeit) – dieselbe Uhr, mit der die Historie schreibt. Eigene Funktion, damit Prüfungen die Zeit vorstellen
    können (die Historie ist schreibgeschützt, ihre Zeiten lassen sich nicht zurückdrehen)."""
    from datetime import datetime as _dt
    return _dt.strptime(con.execute("SELECT datetime('now','localtime')").fetchone()[0], "%Y-%m-%d %H:%M:%S")


def anmelde_stand(name):
    """Sperr-Stand einer Person: {"gesperrt", "rest_versuche", "rest_minuten"} (rest_minuten aufgerundet, 1–5; 0 = frei)."""
    from datetime import datetime as _dt, timedelta as _td
    import math
    fenster = _td(minutes=SPERRE_MINUTEN)
    con = db.verbindung()
    try:
        jetzt = _sperre_jetzt(con)
        # eine Stunde zurück reicht: eine Sperre, die jetzt noch gilt, kann nur aus den letzten 10 Minuten stammen
        zeilen = con.execute("SELECT zeit FROM historie WHERE benutzer = ? AND aktion IN (?, ?) AND zeit > ? ORDER BY zeit",
                             (name, *_FEHL_AKTIONEN, (jetzt - _td(minutes=60)).strftime("%Y-%m-%d %H:%M:%S"))).fetchall()
    finally:
        con.close()
    gruppe, sperre_bis = [], None
    for (zeit,) in zeilen:
        try:
            t = _dt.strptime(str(zeit)[:19].replace("T", " "), "%Y-%m-%d %H:%M:%S")
        except ValueError:
            continue
        gruppe = [g for g in gruppe if g > t - fenster] + [t]
        if len(gruppe) >= SPERRE_VERSUCHE:
            sperre_bis, gruppe = t + fenster, []        # Sperre ab dem 5. Fehlversuch, danach wieder bei null
    if sperre_bis and sperre_bis > jetzt:
        minuten = max(1, min(SPERRE_MINUTEN, math.ceil((sperre_bis - jetzt).total_seconds() / 60)))
        return {"gesperrt": True, "rest_versuche": 0, "rest_minuten": minuten}
    offen = [g for g in gruppe if g > jetzt - fenster]
    return {"gesperrt": False, "rest_versuche": max(0, SPERRE_VERSUCHE - len(offen)), "rest_minuten": 0}


def zu_viele_versuche(name):
    """True, solange die Person gesperrt ist (Regel siehe oben: 5 Fehlversuche in 5 Minuten → höchstens 5 Minuten)."""
    return anmelde_stand(name)["gesperrt"]


# S3 (Sicherheitsprüfung 30.11.2026): Prüfen („gesperrt?“), PIN vergleichen und Fehlversuch aufschreiben müssen für EINE
# Person nacheinander passieren. Sonst könnten viele gleichzeitige Anfragen alle noch „nicht gesperrt“ sehen und so mehr
# als 5 Versuche bekommen. Der Kalender läuft mit 2 Arbeitsprozessen (gunicorn -w 2) → Datei-Sperre (fcntl, Linux)
# plus Thread-Sperre. Verschachtelt (z. B. /login → Muster → Passwort) sperrt nur die äußerste Stelle.
import threading as _anm_threading
from contextlib import contextmanager as _contextmanager

_ANM_SCHLOESSER = {}
_ANM_SCHLOESSER_ZUGRIFF = _anm_threading.Lock()


@_contextmanager
def anmelde_schloss(name):
    import hashlib
    from flask import g, has_app_context
    schluessel = hashlib.sha256(str(name).encode("utf-8")).hexdigest()[:16]
    gehalten = g.setdefault("_anm_schloesser", set()) if has_app_context() else set()
    if schluessel in gehalten:          # schon von einer äußeren Stelle gesperrt
        yield
        return
    with _ANM_SCHLOESSER_ZUGRIFF:
        sperre = _ANM_SCHLOESSER.setdefault(schluessel, _anm_threading.Lock())
    sperre.acquire()
    datei = None
    try:
        try:
            import fcntl
            ordner = db.DB_PFAD.parent / "anmelde_sperren"
            ordner.mkdir(exist_ok=True)
            datei = open(ordner / (schluessel + ".lock"), "a")
            fcntl.flock(datei, fcntl.LOCK_EX)    # wird beim Schließen (auch bei Absturz des Prozesses) freigegeben
        except (ImportError, OSError):
            pass                                 # Windows/kein Schreibrecht: nur die Thread-Sperre
        gehalten.add(schluessel)
        yield
    finally:
        gehalten.discard(schluessel)
        if datei is not None:
            datei.close()
        sperre.release()


def anmelde_rolle(name):
    """Rolle („eltern“/„kind“) der Person mit diesem Namen – für die passenden Anmelde-Texte (G2c, 29.11.2026)."""
    try:
        con = db.verbindung()
        try:
            z = con.execute("SELECT rolle FROM personen WHERE name = ? ORDER BY coalesce(archiviert, 0), id DESC LIMIT 1",
                            (name,)).fetchone()
        finally:
            con.close()
        return z["rolle"] if z else None
    except Exception:
        return None


# G2c (29.11.2026): ALLE Anmelde-Texte an dieser einen Stelle. Kinder bekommen freundliche Texte, Eltern die sachlichen.
# Die Oberfläche erkennt die Sperre an „Zu viele“ bzw. „Kurze Pause“ (templates/basis.html, static/basis/49_…js).
def sperr_text(name, rolle=None):
    """Meldung für die Sperre mit Restzeit: Eltern „⏳ Zu viele Versuche – bitte 3 Minuten warten.“,
    Kinder „Kurze Pause – frag Mama oder Papa 🙂 (3 Minuten)“."""
    m = anmelde_stand(name)["rest_minuten"] or SPERRE_MINUTEN
    minuten = f"{m} Minute{'n' if m != 1 else ''}"
    if (rolle or anmelde_rolle(name)) == "kind":
        return f"Kurze Pause – frag Mama oder Papa 🙂 ({minuten})"
    return f"⏳ Zu viele Versuche – bitte {minuten} warten."


def fehl_text(name, was="Falsche PIN", rolle=None):
    """Meldung nach einem Fehlversuch (der schon in der Historie steht): Eltern „❌ Falsche PIN – noch 4 von 5 Versuchen.“,
    Kinder „Nochmal probieren 🙂 – noch 4 von 5“; nach dem 5. Fehlversuch die Sperr-Meldung."""
    rolle = rolle or anmelde_rolle(name)
    s = anmelde_stand(name)
    if s["gesperrt"]:
        return sperr_text(name, rolle)
    n = s["rest_versuche"]
    if rolle == "kind":
        return f"Nochmal probieren 🙂 – noch {n} von {SPERRE_VERSUCHE}"
    return f"❌ {was} – noch {n} von {SPERRE_VERSUCHE} Versuchen."


@app.before_request
def elternbereich_pruefen():
    import time
    # 21.11.2026 (Wunsch): Anmeldung nur noch mit PIN; danach fragt der Kalender NUR vor Neustart/Herunterfahren
    # (Seite /system) noch einmal nach der PIN – alle anderen Eltern-Seiten sind direkt offen (GESCHUETZT bleibt als
    # Liste der Eltern-Seiten erhalten).
    if not any(request.path == p or request.path.startswith(p + "/") for p in PIN_NUR_NOCH):   # nicht /systemstatus
        return None
    if not current_user.is_authenticated or not current_user.ist_eltern:
        return None
    bis = session.get("pin_bis", 0)
    if bis > time.time():
        session["pin_bis"] = time.time() + pin_sekunden()
        return None
    return redirect(url_for("pin", weiter=request.path))


@app.route("/pin", methods=["GET", "POST"])
@login_required
def pin():
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    with anmelde_schloss(current_user.name):   # S3 (30.11.2026): Prüfen + Vergleichen + Zählen nacheinander
        return _pin_ablauf()


def _pin_ablauf():
    import time
    weiter = request.values.get("weiter", "/personen")
    if not weiter.startswith("/") or weiter.startswith("//"):
        weiter = "/personen"
    con = db.verbindung()
    z = con.execute("SELECT pin_hash FROM personen WHERE id = ?", (current_user.id,)).fetchone()
    neu = not z["pin_hash"]
    # 29.11.2026: dieselbe Sperr-Regel wie bei der Anmeldung (zu_viele_versuche, Historie) – die alten Zähler
    # pin_fehler/pin_gesperrt_bis werden nicht mehr gelesen (nur beim Erfolg weiter auf 0/leer gesetzt).
    if not neu and zu_viele_versuche(current_user.name):
        con.close()
        flash(sperr_text(current_user.name))
        # 29.11.2026: echte Restzeit statt festem „in 5 Minuten“ (gleiche Quelle wie sperr_text)
        rest = anmelde_stand(current_user.name)["rest_minuten"] or SPERRE_MINUTEN
        return render_template("pin.html", neu=False, weiter=weiter, gesperrt=True, rest_minuten=rest)
    if request.method == "POST":
        eingabe = request.form.get("pin", "").strip()
        if neu:
            wieder = request.form.get("pin2", "").strip()
            if not (eingabe.isdigit() and 4 <= len(eingabe) <= 6) or eingabe != wieder:   # 21.11.: 4–6 Ziffern
                flash("Bitte 4 bis 6 Ziffern eingeben, beide Eingaben müssen gleich sein.")
            else:
                con.execute("UPDATE personen SET pin_hash = ?, pin_fehler = 0, pin_laenge = ? WHERE id = ?",
                            (generate_password_hash(eingabe), len(eingabe), current_user.id))
                con.commit()
                con.close()
                session["pin_bis"] = time.time() + pin_sekunden()
                protokoll("hat Eltern-PIN festgelegt", None, current_user.name)
                return redirect(weiter)
        elif check_password_hash(z["pin_hash"], eingabe):
            con.execute("UPDATE personen SET pin_fehler = 0, pin_gesperrt_bis = NULL, pin_laenge = ? WHERE id = ?",
                        (len(eingabe), current_user.id))   # 23.11.2026: Länge merken (Tastatur schickt dann von selbst ab)
            con.commit()
            con.close()
            session["pin_bis"] = time.time() + pin_sekunden()
            return redirect(weiter)
        else:
            con.execute("INSERT INTO historie (zeit, benutzer, aktion, objekt) VALUES (?, ?, ?, ?)",
                        (_sperre_jetzt(con).strftime("%Y-%m-%d %H:%M:%S"), current_user.name, "Anmeldung fehlgeschlagen (PIN)",
                         "falsche Eltern-PIN, Gerät " + (request.remote_addr or "unbekannt")))
            con.commit()
            con.close()
            flash(fehl_text(current_user.name))
            return redirect(url_for("pin", weiter=weiter))
    con.close()
    return render_template("pin.html", neu=neu, weiter=weiter, gesperrt=False)



# S5 (Sicherheitsprüfung 30.11.2026): Grenze für hochgeladene Daten bleibt GLOBAL 12 MB (oben gesetzt). Größer nur hier:
#   Hörspiele/MP3 (Grenze 400 MB in familyos/medien.py), mehrere Fotos auf einmal, Elternbrief-Scan (15 MB in scan.py),
#   Stimmen-Aufnahme. Vorher galten 420 MB für ALLE Anfragen (seit 18.11.).
UPLOAD_GRENZEN = {
    "/api/v1/audio": 420 * 1024 * 1024,
    "/fotos/hochladen": 100 * 1024 * 1024,
    "/schnell/mehr": 100 * 1024 * 1024,
    "/api/v1/scan": 16 * 1024 * 1024,
    "/scan/termine": 16 * 1024 * 1024,   # Gate 2: Termin-Scan erlaubt laut bereich_termine bis 15 MB
    "/system/stimmen/aufnahme": 64 * 1024 * 1024,
}


def upload_grenze(pfad):
    return UPLOAD_GRENZEN.get(pfad, app.config["MAX_CONTENT_LENGTH"])


@app.before_request
def _upload_grenze_pruefen():
    from flask import abort
    if request.method not in ("POST", "PUT", "PATCH"):
        return None
    grenze = upload_grenze(request.path)
    if request.content_length is not None and request.content_length > grenze:
        abort(413)
    try:
        request.max_content_length = grenze   # Flask ≥ 3.1: Grenze je Anfrage (auch ohne Content-Length-Angabe)
    except AttributeError:
        pass
    return None


# S2 (Sicherheitsprüfung 30.11.2026): Schutz gegen untergeschobene Formulare (CSRF). Schickt ein Browser eine ändernde
# Anfrage und sagt dabei (Kopfzeile Origin, ersatzweise Referer), dass sie von einer FREMDEN Seite kommt → 403.
# Ohne beide Angaben wird durchgelassen: so senden Kiosk-Skripte, curl, Home Assistant (rest_command), Werkzeuge.
# Ausnahmen (geprüft 30.11.): /api/v1/ hat einen eigenen Schutz (Kopfzeile X-FamilyOS, die fremde Seiten nicht setzen
# können). Weitere fremde Absender mit Origin gibt es nicht (HA: keine Automationen/Skripte mit der Kalender-Adresse;
# anonym_zugriffe.log: kein fremder POST).
HERKUNFT_AUSNAHMEN = ("/api/v1/",)


def herkunft_fremd():
    """True, wenn der Browser angibt, dass die Anfrage von einer anderen Adresse (Host:Port) kommt."""
    from urllib.parse import urlsplit
    angabe = request.headers.get("Origin") or request.headers.get("Referer")
    if not angabe:
        return False
    try:
        netloc = urlsplit(angabe).netloc.lower()
    except ValueError:
        return True
    return netloc != (request.host or "").lower()      # auch „Origin: null“ (leer) gilt als fremd


@app.before_request
def _herkunft_pruefen():
    from flask import abort
    if request.method not in ("POST", "PUT", "PATCH", "DELETE") or request.path.startswith(HERKUNFT_AUSNAHMEN):
        return None
    if herkunft_fremd():
        app.logger.warning("Fremde Herkunft abgewiesen: %s %s von %s (Origin=%r, Referer=%r)", request.method,
                           request.path[:120], request.remote_addr, request.headers.get("Origin", "")[:120],
                           request.headers.get("Referer", "")[:120])
        abort(403)
    return None

SCHONER_STANDARD = {"schoner_aktiv": "1", "schoner_minuten": "5",
                    "schoner_sekunden": "15", "schoner_zufall": "0"}


def schoner_einstellungen():
    werte = dict(SCHONER_STANDARD)
    con = db.verbindung()
    for z in con.execute("SELECT schluessel, wert FROM einstellungen "
                         "WHERE schluessel LIKE 'schoner\\_%' ESCAPE '\\'").fetchall():   # E2: genau „schoner_…“
        werte[z["schluessel"]] = z["wert"]
    con.close()
    return werte


def fotos_erlaubt():
    """P1 (Papa „j“ 30.11.2026): Familienfotos nur für den Wandbildschirm (localhost) oder Angemeldete –
    nicht mehr für jedes Gerät im Heimnetz. Profilbilder, Kopf- und Hintergrundbild bleiben offen (Anmeldeseite)."""
    return request.remote_addr in ("127.0.0.1", "::1") or current_user.is_authenticated


@app.route("/diashow/liste.json")
def diashow_liste():
    from flask import jsonify
    w = schoner_einstellungen()
    ids = []
    if fotos_erlaubt():   # P1: Abgemeldete bekommen dieselben Einstellungen, aber keine Fotos (Schoner fällt auf Szenen zurück)
        con = db.verbindung()
        ids = [z["id"] for z in con.execute(
            "SELECT id FROM diashow_fotos WHERE aktiv = 1 ORDER BY position, id").fetchall()]
        con.close()
    try:
        minuten = max(1, int(w["schoner_minuten"]))
        sekunden = max(3, int(w["schoner_sekunden"]))
    except ValueError:
        minuten, sekunden = 5, 15
    return jsonify({"aktiv": w["schoner_aktiv"] == "1", "minuten": minuten,
                    "sekunden": sekunden, "zufall": w["schoner_zufall"] == "1", "start_sek": schoner_start_sek(),
                    "fotos": ids})


@app.route("/diashow/<int:fid>.jpg")
def diashow_foto(fid):
    from flask import send_from_directory, abort
    pfad = FOTO_DIR / f"diashow_{fid}.jpg"
    if not fotos_erlaubt():   # P1 (30.11.2026)
        abort(403)
    if not pfad.exists():
        abort(404)
    return send_from_directory(FOTO_DIR, pfad.name, max_age=0)


@app.route("/diashow/<int:fid>_t.jpg")
def diashow_vorschau(fid):
    from flask import send_from_directory, abort
    pfad = FOTO_DIR / f"diashow_{fid}_t.jpg"
    if not fotos_erlaubt():   # P1 (30.11.2026)
        abort(403)
    if not pfad.exists():
        abort(404)
    return send_from_directory(FOTO_DIR, pfad.name, max_age=0)


@app.route("/fotos")
@login_required
def fotos():
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    con = db.verbindung()
    liste = con.execute("SELECT * FROM diashow_fotos ORDER BY position, id").fetchall()
    con.close()
    return render_template("fotos.html", liste=liste, w=schoner_einstellungen())


@app.route("/fotos/einstellungen", methods=["POST"])
@login_required
def fotos_einstellungen():
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    try:
        minuten = int(request.form.get("minuten", "5"))
        sekunden = int(request.form.get("sekunden", "15"))
    except ValueError:
        minuten, sekunden = 5, 15
    if minuten not in (1, 2, 5, 10, 15, 30, 60):
        minuten = 5
    if sekunden not in (5, 10, 15, 30, 60):
        sekunden = 15
    werte = {"schoner_aktiv": "1" if request.form.get("aktiv") else "0",
             "schoner_minuten": str(minuten), "schoner_sekunden": str(sekunden),
             "schoner_zufall": "1" if request.form.get("zufall") == "1" else "0"}
    try:  # Schritt 115: Startzeit in Sekunden vom Zahlrad
        start = int(request.form.get("start", ""))
        if start in schoner_start_werte():
            werte["schoner_start"] = str(start)
    except ValueError:
        pass
    con = db.verbindung()
    for k, v in werte.items():
        con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", (k, v))
    con.commit()
    con.close()
    protokoll("hat Bildschirmschoner-Einstellungen geändert", None, "Bildschirmschoner")
    flash("Einstellungen gespeichert.")
    return redirect(url_for("fotos"))


@app.route("/fotos/hochladen", methods=["POST"])
@login_required
def fotos_hochladen():
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    from PIL import Image, ImageOps
    FOTO_DIR.mkdir(parents=True, exist_ok=True)
    con = db.verbindung()
    pos = con.execute("SELECT COALESCE(MAX(position), 0) FROM diashow_fotos").fetchone()[0]
    ok = 0
    for d in request.files.getlist("fotos"):
        if not d or not d.filename:
            continue
        try:
            img = Image.open(d.stream)
            img = ImageOps.exif_transpose(img).convert("RGB")
        except Exception:
            continue
        pos += 1
        fid = con.execute("INSERT INTO diashow_fotos (position) VALUES (?)", (pos,)).lastrowid
        img.thumbnail((1920, 1080))
        img.save(FOTO_DIR / f"diashow_{fid}.jpg", "JPEG", quality=85)
        img.thumbnail((320, 320))
        img.save(FOTO_DIR / f"diashow_{fid}_t.jpg", "JPEG", quality=80)
        ok += 1
    con.commit()
    con.close()
    if ok:
        protokoll("hat Fotos hochgeladen", None, str(ok) + " Foto(s) für die Diashow")
        flash(str(ok) + " Foto(s) hochgeladen.")
    else:
        flash("Es konnte kein Foto gelesen werden. Bitte JPG oder PNG verwenden.")
    return redirect(url_for("fotos"))


@app.route("/fotos/<int:fid>/umschalten", methods=["POST"])
@login_required
def foto_umschalten(fid):
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    con = db.verbindung()
    con.execute("UPDATE diashow_fotos SET aktiv = 1 - aktiv WHERE id = ?", (fid,))
    con.commit()
    con.close()
    return redirect(url_for("fotos"))


@app.route("/fotos/<int:fid>/verschieben/<richtung>", methods=["POST"])
@login_required
def foto_verschieben(fid, richtung):
    from flask import abort
    if not current_user.ist_eltern or richtung not in ("hoch", "runter"):
        abort(403)
    con = db.verbindung()
    ids = [z["id"] for z in con.execute(
        "SELECT id FROM diashow_fotos ORDER BY position, id").fetchall()]
    if fid in ids:
        i = ids.index(fid)
        j = i - 1 if richtung == "hoch" else i + 1
        if 0 <= j < len(ids):
            ids[i], ids[j] = ids[j], ids[i]
        for n, x in enumerate(ids):
            con.execute("UPDATE diashow_fotos SET position = ? WHERE id = ?", (n + 1, x))
        con.commit()
    con.close()
    return redirect(url_for("fotos"))


@app.route("/fotos/<int:fid>/loeschen", methods=["POST"])
@login_required
def foto_loeschen(fid):
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    con = db.verbindung()
    con.execute("DELETE FROM diashow_fotos WHERE id = ?", (fid,))
    con.commit()
    con.close()
    (FOTO_DIR / f"diashow_{fid}.jpg").unlink(missing_ok=True)
    (FOTO_DIR / f"diashow_{fid}_t.jpg").unlink(missing_ok=True)
    (FOTO_DIR / f"diashow_{fid}_o.jpg").unlink(missing_ok=True)  # Schritt 198: aufgehobenes Original
    protokoll("hat Foto gelöscht", None, "Diashow-Foto " + str(fid))
    flash("Foto gelöscht.")
    return redirect(url_for("fotos"))



def system_befehl_pruefen(aktion):
    import subprocess
    cmd = "poweroff" if aktion in ("herunterfahren", "sichern_aus") else "reboot"  # Schritt 92
    r = subprocess.run(["sudo", "-n", "-l", "/usr/bin/systemctl", cmd],
                       capture_output=True, text=True)
    return cmd, r.returncode == 0


@app.route("/system")
@login_required
def system_seite():
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    return render_template("system.html", aktion=None)


@app.route("/system/<aktion>", methods=["GET", "POST"])
@login_required
def system_ausfuehren(aktion):
    import subprocess
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    if aktion not in ("herunterfahren", "neustart", "sichern_aus"):  # Schritt 92
        abort(404)
    if request.method == "GET":
        return redirect(url_for("system_seite"))
    cmd, erlaubt = system_befehl_pruefen(aktion)
    if not erlaubt:
        flash("Das ist auf diesem Pi nicht erlaubt. Bitte die Berechtigung prüfen.")
        return redirect(url_for("system_seite"))
    sicherung_text = None
    if aktion == "sichern_aus":  # Schritt 92: erst sichern, dann ausschalten
        try:
            r = subprocess.run(["bash", str(Path.home() / "familie" / "sicherung.sh")],
                               capture_output=True, text=True, timeout=180)
            ok = r.returncode == 0
            sicherung_text = ((r.stdout or "") + ("" if ok else "\n" + (r.stderr or ""))).strip()
        except Exception as fehler:  # z. B. Zeitüberschreitung
            ok, sicherung_text = False, str(fehler)
        if not ok:
            protokoll("Sicherung vor dem Ausschalten fehlgeschlagen", None, "Kalender-Rechner")
            flash("⚠️ Die Sicherung hat nicht geklappt, der Kalender-Rechner bleibt an. " + sicherung_text[-200:])
            return redirect(url_for("system_seite"))
        protokoll("hat den Kalender-Rechner gesichert", None, "Kalender-Rechner")
    protokoll("hat den Kalender-Rechner " + ("heruntergefahren" if cmd == "poweroff" else "neu gestartet"),
              None, "Kalender-Rechner")
    try:   # 23.11.2026: für die Abschalt-Nachricht an die Eltern (melde_aus.py) – wer hat es ausgelöst?
        import json as _j
        import time as _t
        (Path.home() / "familie" / "daten" / "aus_durch.json").write_text(
            _j.dumps({"name": current_user.name, "art": aktion, "zeit": _t.time()}), encoding="utf-8")
    except Exception:
        pass
    subprocess.Popen(["sh", "-c", "sleep 3; sudo -n /usr/bin/systemctl " + cmd],
                     start_new_session=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return render_template("system.html", aktion=aktion, sicherung=sicherung_text)  # Schritt 92



# ---- Schritt 230: Systemstatus (Wächter) und Updates auf Knopfdruck ----------
WAECHTER_STATUS = Path.home() / "familie" / "daten" / "waechter_status.json"
WAECHTER_LOG = Path.home() / "familie" / "daten" / "waechter_log.txt"
UPDATE_SKRIPT = "/usr/local/sbin/familie-update"   # gehört root, wird einmalig mit sudo eingerichtet
UPDATE_LOG = Path("/var/log/familie-update.log")


def _benutzer_umgebung():
    """Umgebung, mit der 'systemctl --user' aus dem Kalender-Dienst heraus funktioniert."""
    import os
    return dict(os.environ, XDG_RUNTIME_DIR=f"/run/user/{os.getuid()}")


def update_erlaubt():
    """True, wenn der Kalender das Update-Skript ohne Passwort starten darf."""
    import subprocess
    try:
        r = subprocess.run(["sudo", "-n", "-l", UPDATE_SKRIPT], capture_output=True, text=True, timeout=10)
        return r.returncode == 0
    except Exception:
        return False


def update_laeuft():
    """True, solange die Updates installiert werden."""
    import subprocess
    try:
        r = subprocess.run(["systemctl", "--user", "is-active", "familie-update.service"],
                           capture_output=True, text=True, timeout=10, env=_benutzer_umgebung())
        return r.stdout.strip() in ("active", "activating")
    except Exception:
        return False


def waechter_notiz(stufe, text):
    """Eine Zeile ins Protokoll des Wächters schreiben (z. B. wer Updates gestartet hat)."""
    try:
        with open(WAECHTER_LOG, "a", encoding="utf-8") as f:
            f.write(f"{datetime.now():%Y-%m-%d %H:%M} | {stufe} | {text}\n")
    except OSError:
        pass


@app.route("/systemstatus")
@login_required
def systemstatus():
    import json
    import time
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    try:
        st = json.loads(WAECHTER_STATUS.read_text(encoding="utf-8"))
    except Exception:
        st = None  # der Wächter hat noch nie geprüft
    alt_min = int((time.time() - st["zeit"]) / 60) if st else None
    try:
        log = WAECHTER_LOG.read_text(encoding="utf-8").splitlines()[-20:][::-1]  # neueste zuerst
    except OSError:
        log = []
    try:
        update_log = "\n".join(UPDATE_LOG.read_text(encoding="utf-8", errors="replace").splitlines()[-40:])
    except OSError:
        update_log = ""
    laeuft = update_laeuft()
    # Schritt 242: Ist seit der letzten Paketprüfung ein Update gelaufen? Dann die Liste
    # einmal neu lesen lassen, damit installierte Pakete nicht mehr als offen erscheinen
    try:
        geprueft = ((st or {}).get("updates") or {}).get("geprueft", 0)
        if st and not laeuft and UPDATE_LOG.exists() and UPDATE_LOG.stat().st_mtime > geprueft:
            import subprocess
            import sys
            subprocess.run([sys.executable, str(Path(__file__).resolve().parent / "waechter.py"),
                            "--still", "--updates"], capture_output=True, text=True, timeout=200)
            st = json.loads(WAECHTER_STATUS.read_text(encoding="utf-8"))
    except Exception:
        pass
    # Schritt 242: Kernel-Pakete von normalen Updates trennen
    pakete = (((st or {}).get("updates") or {}).get("pakete")) or []
    kern = [p for p in pakete if p.startswith(("linux-", "raspi-firmware"))]
    normal = [p for p in pakete if p not in kern]
    return render_template("systemstatus.html", st=st, alt_min=alt_min, log=log,
                           update_ok=update_erlaubt(), laeuft=laeuft, update_log=update_log,
                           kern=kern, normal=normal)


@app.route("/systemstatus/pruefen", methods=["POST"])
@login_required
def systemstatus_pruefen():
    import subprocess
    import sys
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    try:
        # --still: keine Handy-Nachricht, --updates: auch die Update-Liste neu lesen
        subprocess.run([sys.executable, str(Path(__file__).resolve().parent / "waechter.py"), "--still", "--updates"],
                       capture_output=True, text=True, timeout=200)
    except Exception:
        flash("Die Prüfung hat nicht geklappt.")
    return redirect(url_for("systemstatus"))


@app.route("/systemstatus/update", methods=["POST"])
@login_required
def systemstatus_update():
    import subprocess
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    if not update_erlaubt():
        flash("Der Update-Knopf ist auf diesem Pi noch nicht freigeschaltet.")
        return redirect(url_for("systemstatus"))
    if update_laeuft():
        flash("Die Updates laufen schon.")
        return redirect(url_for("systemstatus"))
    # 1) Immer erst sichern - ohne Sicherung kein Update
    try:
        r = subprocess.run(["bash", str(Path.home() / "familie" / "sicherung.sh")],
                           capture_output=True, text=True, timeout=180)
        gesichert = r.returncode == 0
    except Exception:
        gesichert = False
    if not gesichert:
        waechter_notiz("fehler", "Updates nicht gestartet: Sicherung fehlgeschlagen")
        flash("⚠️ Die Sicherung hat nicht geklappt. Es wurde nichts installiert.")
        return redirect(url_for("systemstatus"))
    # 2) Updates außerhalb des Kalender-Dienstes starten, damit sie auch weiterlaufen,
    #    falls der Kalender währenddessen neu gestartet wird
    try:
        # Schritt 242: Modus "voll" = Systemkern (full-upgrade), sonst normale Updates
        modus = ["voll"] if request.form.get("modus") == "voll" else []
        r = subprocess.run(["systemd-run", "--user", "--unit=familie-update", "--collect",
                            "sudo", "-n", UPDATE_SKRIPT] + modus,
                           capture_output=True, text=True, timeout=20, env=_benutzer_umgebung())
        gestartet = r.returncode == 0
    except Exception:
        gestartet = False
    if not gestartet:
        waechter_notiz("fehler", "Updates konnten nicht gestartet werden")
        flash("⚠️ Die Updates konnten nicht gestartet werden.")
        return redirect(url_for("systemstatus"))
    art = "Systemkern-Update" if request.form.get("modus") == "voll" else "Updates"  # Schritt 242
    protokoll(f"hat {art} gestartet", None, "Kalender-Rechner")
    waechter_notiz("update", f"Sicherung erstellt, {art} gestartet von {current_user.name}")
    flash(f"Sicherung erstellt. {art} wird jetzt installiert.")
    return redirect(url_for("systemstatus"))


# ---- Schritt 232: allgemeine Einstellungen lesen und schreiben ---------------
def einst_wert(schluessel, standard=""):
    """Einen Wert aus der Tabelle "einstellungen" lesen (oder den Standard)."""
    try:
        w = K.lesen(schluessel)
        return w if w is not None else standard
    except Exception:
        return standard


def einst_zahl(schluessel, standard, klein, gross):
    """Zahl aus den Einstellungen, immer innerhalb der erlaubten Grenzen."""
    try:
        return max(klein, min(gross, int(einst_wert(schluessel, ""))))
    except (TypeError, ValueError):
        return standard


def einst_setzen(paare):
    con = db.verbindung()
    for k, v in paare.items():
        con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", (k, str(v)))
    con.commit()
    con.close()


def pin_sekunden():
    """Wie lange der Elternbereich ohne neue PIN-Abfrage offen bleibt."""
    return einst_zahl("pin_minuten", 10, 1, 120) * 60


def historie_tage():
    """Wie viele Tage die Historie aufbewahrt wird."""
    return einst_zahl("historie_tage", 14, 7, 365)


def aufgaben_regeln():
    """Regeln für Aufgaben: Standard-Punkte und die Rechte der Kinder."""
    return {"punkte": einst_zahl("aufg_punkte", 1, 0, 100),
            "uebernehmen": einst_wert("aufg_frei_uebernehmen", "1") == "1",
            "freigeben": einst_wert("aufg_frei_freigeben", "1") == "1"}


app.jinja_env.globals["aufgaben_regeln"] = aufgaben_regeln


@app.route("/einstellungen")
@login_required
def einstellungen_uebersicht():
    """Übersicht: alle Einstellungen nach Themen, mit kurzer Erklärung."""
    gruppen = []
    for g in einst_bereiche():
        gruppen.append({"name": g["name"],
                        "seiten": [dict(s, text=EINST_TEXTE.get(s["pfad"], "")) for s in g["seiten"]]})
    return render_template("einstellungen.html", gruppen=gruppen)


@app.route("/einstellungen/aufgaben", methods=["GET", "POST"])
@login_required
def einst_aufgaben():
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    if request.method == "POST":
        try:
            punkte = max(0, min(100, int(request.form.get("punkte", 1) or 0)))
        except ValueError:
            punkte = aufgaben_regeln()["punkte"]
        einst_setzen({"aufg_punkte": punkte,
                      "aufg_frei_uebernehmen": "1" if request.form.get("uebernehmen") else "0",
                      "aufg_frei_freigeben": "1" if request.form.get("freigeben") else "0"})
        protokoll("hat die Aufgaben-Regeln geändert", None, "Einstellungen")
        flash("Aufgaben-Regeln gespeichert.")
        return redirect(url_for("einst_aufgaben"))
    return render_template("einst_aufgaben.html", r=aufgaben_regeln())


@app.route("/einstellungen/sicherheit", methods=["GET", "POST"])
@login_required
def einst_sicherheit():
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    if request.method == "POST":
        neu = {}
        try:
            neu["pin_minuten"] = max(1, min(120, int(request.form.get("pin_minuten", 10) or 10)))
        except ValueError:
            pass
        try:
            neu["historie_tage"] = max(7, min(365, int(request.form.get("historie_tage", 14) or 14)))
        except ValueError:
            pass
        if neu:
            einst_setzen(neu)
            protokoll("hat Datenschutz-Einstellungen geändert", None, "Einstellungen")
            flash("Gespeichert.")
        return redirect(url_for("einst_sicherheit"))
    con = db.verbindung()
    log = con.execute("SELECT zeit, benutzer, aktion, objekt FROM historie "
                      "WHERE aktion IN ('Anmeldung fehlgeschlagen', 'Zugriff verweigert') "
                      "ORDER BY zeit DESC LIMIT 12").fetchall()
    con.close()
    return render_template("einst_sicherheit.html", log=log,
                           pin_minuten=pin_sekunden() // 60, historie_tage=historie_tage())


@app.errorhandler(403)
def zugriff_verweigert(e):
    wer = current_user.name if current_user.is_authenticated else "Gast"
    pfad = request.path
    ip = request.remote_addr or "unbekannt"
    con = db.verbindung()
    doppelt = con.execute(
        "SELECT 1 FROM historie WHERE aktion = 'Zugriff verweigert' AND benutzer = ? "
        "AND objekt LIKE ? AND zeit > datetime('now','localtime','-10 seconds')",
        (wer, pfad + "%")).fetchone()
    if not doppelt:
        con.execute("INSERT INTO historie (benutzer, aktion, betroffen, objekt) VALUES (?, ?, ?, ?)",
                    (wer, "Zugriff verweigert", None, pfad + " (Gerät " + ip + ")"))
        con.execute("DELETE FROM historie WHERE zeit < datetime('now','localtime','-' || ? || ' days')",
                    (historie_tage(),))
        con.commit()
    con.close()
    return render_template("fehler403.html"), 403



SICHERUNG_DIR = Path.home() / "familie" / "sicherungen"


def sicherungen_liste():
    import re
    liste = []
    if SICHERUNG_DIR.exists():
        for p in sorted(SICHERUNG_DIR.glob("familie_*.tar.gz"), reverse=True):
            m = re.match(r"familie_(\d{4})-(\d{2})-(\d{2})_(\d{2})(\d{2})(\d{2})\.tar\.gz$", p.name)
            if not m:
                continue
            groesse = p.stat().st_size / 1024 / 1024
            liste.append({"name": p.name,
                          "datum": f"{m.group(3)}.{m.group(2)}.{m.group(1)} {m.group(4)}:{m.group(5)} Uhr",
                          "groesse": f"{groesse:.1f} MB"})
    return liste


@app.route("/sicherung")
@login_required
def sicherung_seite():
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    return render_template("sicherung.html", liste=sicherungen_liste(), usb=usb_status(), vorgang=usb_vorgang())


@app.route("/sicherung/jetzt", methods=["POST"])
@login_required
def sicherung_jetzt():
    import subprocess
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    r = subprocess.run([str(Path.home() / "familie" / "sicherung.sh")],
                       capture_output=True, text=True, timeout=120)
    if r.returncode == 0:
        protokoll("hat eine Sicherung erstellt", None, "Datensicherung")
        if "Kopie auf USB-Stick gelegt." in r.stdout:
            flash("Sicherung erstellt. Eine Kopie liegt auch auf dem USB-Stick.")
        elif "WARNUNG" in r.stdout:
            flash("Sicherung erstellt, aber das Kopieren auf den USB-Stick ist fehlgeschlagen.")
        else:
            flash("Sicherung erstellt.")
    else:
        flash("Die Sicherung ist fehlgeschlagen.")
    return redirect(url_for("sicherung_seite"))


@app.route("/sicherung/<name>")
@login_required
def sicherung_download(name):
    from flask import abort, send_from_directory
    if not current_user.ist_eltern:
        abort(403)
    if name not in [x["name"] for x in sicherungen_liste()]:
        abort(404)
    protokoll("hat eine Sicherung heruntergeladen", None, name)
    return send_from_directory(SICHERUNG_DIR, name, as_attachment=True)



USB_MOUNT = Path("/mnt/familie-usb")
USB_STATUS = Path.home() / "familie" / "daten" / "usb_status.txt"
USB_LOG = Path.home() / "familie" / "daten" / "usb_log.txt"


def usb_status():
    import json
    import shutil as sh
    import subprocess
    try:
        r = subprocess.run(["lsblk", "-J", "-b", "-o",
                            "NAME,PATH,SIZE,FSTYPE,LABEL,MODEL,TRAN,TYPE,MOUNTPOINTS"],
                           capture_output=True, text=True, timeout=10)
        daten = json.loads(r.stdout)
    except Exception:
        return {"fehler": True, "sticks": []}
    sticks = []
    for d in daten.get("blockdevices", []):
        if d.get("type") != "disk" or d.get("tran") != "usb":
            continue
        teile = [d] + (d.get("children") or [])
        labels = [t.get("label") for t in teile if t.get("label")]
        fstypes = []
        for t in teile:
            if t.get("fstype") and t.get("fstype") not in fstypes:
                fstypes.append(t.get("fstype"))
        try:
            gb = round(int(d.get("size") or 0) / 1000000000, 1)
        except (TypeError, ValueError):
            gb = 0
        modell = (d.get("model") or "").strip().replace("_", " ")
        stick = {"pfad": d.get("path"),
                 "name": labels[0] if labels else (modell or "Unbenannt"),
                 "modell": modell,
                 "groesse": str(gb).replace(".", ",") + " GB",
                 "dateisystem": ", ".join(x.upper() for x in fstypes) or "unbekannt",
                 "bereit": "FAMILIESICH" in labels,
                 "frei": None, "anzahl": 0, "letzte": None}
        if stick["bereit"]:
            try:
                u = sh.disk_usage(str(USB_MOUNT))
                stick["frei"] = str(round(u.free / 1000000000, 1)).replace(".", ",") + " GB frei von " + str(round(u.total / 1000000000, 1)).replace(".", ",") + " GB"
                ordner = USB_MOUNT / "familie-sicherung"
                dateien = sorted(ordner.glob("familie_*.tar.gz"), key=lambda p: p.stat().st_mtime, reverse=True)
                stick["anzahl"] = len(dateien)
                if dateien:
                    stick["letzte"] = datetime.fromtimestamp(dateien[0].stat().st_mtime).strftime("%d.%m.%Y %H:%M Uhr")
            except Exception:
                stick["frei"] = "Der Stick konnte nicht gelesen werden."
        sticks.append(stick)
    return {"fehler": False, "sticks": sticks}


def usb_vorgang():
    import time
    try:
        s = USB_STATUS.read_text(encoding="utf-8").strip()
        alter = time.time() - USB_STATUS.stat().st_mtime
    except Exception:
        return None
    if s == "laeuft" and alter < 900:
        return "laeuft"
    if s in ("fertig", "fehler") and alter < 600:
        return s
    return None


@app.route("/sicherung/usb/abgleich", methods=["POST"])
@login_required
def usb_abgleich():
    """17.11.2026: alle Sicherungen, die auf dem Stick noch fehlen, vom NUC auf den USB-Stick übertragen."""
    import subprocess
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    skript = Path(__file__).resolve().parent / "usb_abgleich.sh"
    try:
        r = subprocess.run(["bash", str(skript)], capture_output=True, text=True, timeout=600)
        text = (r.stdout or "").strip().splitlines()[-1:] or ["Fertig."]
        if r.returncode == 0:
            protokoll("hat Sicherungen auf den USB-Stick übertragen", None, text[0])
            flash("✅ " + text[0])
        elif r.returncode == 3:
            flash("⚠ Kein Sicherungs-Stick eingesteckt. Stick einstecken – die Übertragung startet dann von selbst.")
        else:
            flash("⚠ " + text[0])
    except Exception:
        flash("⚠ Die Übertragung auf den USB-Stick hat nicht geklappt.")
    return redirect(url_for("sicherung_seite"))


@app.route("/sicherung/usb/formatieren", methods=["POST"])
@login_required
def usb_formatieren():
    import shlex
    import subprocess
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    if request.form.get("bestaetigung", "").strip().upper() not in ("LÖSCHEN", "LOESCHEN"):
        flash("Zum Bestätigen bitte das Wort LÖSCHEN eintippen. Es wurde nichts verändert.")
        return redirect(url_for("sicherung_seite"))
    if usb_vorgang() == "laeuft":
        flash("Es läuft gerade schon eine Vorbereitung.")
        return redirect(url_for("sicherung_seite"))
    pfad = request.form.get("geraet", "")
    stick = next((s for s in usb_status()["sticks"] if s["pfad"] == pfad), None)
    if not stick:
        flash("Dieser Stick wurde nicht gefunden. Es wurde nichts verändert.")
        return redirect(url_for("sicherung_seite"))
    protokoll("hat USB-Stick vorbereitet", None, stick["name"] + " (" + stick["groesse"] + ")",
              stick["dateisystem"], "exFAT FAMILIESICH")
    befehl = ("echo laeuft > {s}; "
              "if sudo -n /usr/local/sbin/familie-usb-format {d} > {l} 2>&1; then "
              "sleep 3; {b} >> {l} 2>&1; echo fertig > {s}; "
              "else echo fehler > {s}; fi").format(
        s=shlex.quote(str(USB_STATUS)), d=shlex.quote(pfad), l=shlex.quote(str(USB_LOG)),
        b=shlex.quote(str(Path.home() / "familie" / "sicherung.sh")))
    subprocess.Popen(["sh", "-c", befehl], start_new_session=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    flash("Der Stick wird vorbereitet. Das dauert etwa eine Minute.")
    return redirect(url_for("sicherung_seite"))



# D2 (29.11.2026): die Serienregel steht nur noch in kern_termine.termin_tage – der alte Name bleibt als
# Weiterleitung, alle Aufrufer (auch A.termin_tage in den Bereichen) bleiben unverändert.
# Achtung: die Wochenansicht (woche) hat bis Phase D5 noch ihre eigene Kopie der Regel.
termin_tage = kern_termine.termin_tage


@app.route("/erinnerungen.json")
def erinnerungen_json():
    import math
    from datetime import timedelta
    from flask import jsonify
    jetzt = datetime.now()
    heute = jetzt.date()
    bis = heute + timedelta(days=2)
    con = db.verbindung()
    # D3 (29.11.2026): Termine mit Erinnerung über kern_termine (Serienregel an einer Stelle); je Termin und Tag
    # sortiert wie bisher die Abfrage, damit bei gleicher Beginnzeit die Reihenfolge gleich bleibt.
    zeilen = sorted(kern_termine.termine_zeitraum(heute, bis, con=con, nur_mit_erinnerung=True),
                    key=lambda z: (z["id"], z["datum"]))
    liste = []
    for rt in zeilen:
        d = date.fromisoformat(rt["datum"])
        if rt["ganztaegig"]:
            beginn = datetime.fromisoformat(d.isoformat() + "T08:00")
        else:
            beginn = datetime.fromisoformat(d.isoformat() + rt["start"][10:16])
        mins = [m for m in (rt["erinnerung1_min"], rt["erinnerung2_min"]) if m is not None]
        # 22.11.: „Zum Beginn“ (0 Min.) gilt noch 10 Minuten nach dem Anfang, sonst nur vor dem Anfang
        if beginn <= jetzt and not (0 in mins and jetzt - beginn < timedelta(minutes=10)):
            continue
        aktiv = [m for m in mins if beginn - timedelta(minutes=m) <= jetzt]
        if not aktiv:
            continue
        m = min(aktiv)
        if d == heute:
            tag = "Heute"
        elif d == heute + timedelta(days=1):
            tag = "Morgen"
        else:
            tag = d.strftime("%d.%m.")
        liste.append({
            "key": f"{rt['id']}|{d.isoformat()}|{m}",
            "titel": rt["titel"],
            "person_id": rt["person_id"],
            "person": rt["pname"] or "",
            "emoji": rt["pemoji"] or "",
            "farbe": rt["pfarbe"] or "#4f8cff",
            "beginn": beginn.isoformat(timespec="minutes"),
            "rest_min": max(0, math.ceil((beginn - jetzt).total_seconds() / 60)),
            "tag": tag,
            "uhr": beginn.strftime("%H:%M"),
            "ganztaegig": bool(rt["ganztaegig"]),
            "wichtig": rt["wichtigkeit"] <= 2})
    liste.extend(geburtstag_erinnerungen(con, jetzt))
    con.close()
    liste.sort(key=lambda x: x["beginn"])
    return jsonify(liste=liste)



NTFY_SERVER = "https://ntfy.sh"


def ntfy_einstellungen():
    con = db.verbindung()
    w = {z["schluessel"]: z["wert"] for z in con.execute(
        "SELECT schluessel, wert FROM einstellungen WHERE schluessel LIKE 'ntfy\\_%' ESCAPE '\\'").fetchall()}
    if not w.get("ntfy_kanal"):
        w["ntfy_kanal"] = "familie-" + secrets.token_hex(8)
        con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)",
                    ("ntfy_kanal", w["ntfy_kanal"]))
        con.commit()
    con.close()
    return {"aktiv": w.get("ntfy_aktiv") == "1", "kanal": w["ntfy_kanal"]}


def ntfy_senden(titel, text, wichtig=False, kanal=None):
    import json
    import urllib.request
    if not kanal:
        kanal = ntfy_einstellungen()["kanal"]
    daten = json.dumps({"topic": kanal, "title": titel, "message": text,
                        "priority": 4 if wichtig else 3, "tags": ["bell"]}).encode("utf-8")
    req = urllib.request.Request(NTFY_SERVER + "/", data=daten, method="POST",
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return 200 <= r.status < 300
    except Exception:
        return False


def erinnerung_texte(e):
    if e.get("art") == "geburtstag":
        return f"{e['tag']}: {e['titel']}", e.get("unter", "")
    r = e["rest_min"]
    if e["ganztaegig"]:
        wann = e["tag"] + " ganztägig"
    elif r <= 0:
        wann = "Beginnt jetzt"
    elif r < 60:
        wann = f"In {r} Min."
    elif r < 180:
        h, m = divmod(r, 60)
        wann = f"In {h} Std." + (f" {m} Min." if m else "")
    else:
        wann = f"{e['tag']} um {e['uhr']} Uhr"
    titel = f"{wann}: {e['titel']}"
    text = (f"{e['emoji']} {e['person']} · " if e["person"] else "") + e["tag"] + \
        (", ganztägig" if e["ganztaegig"] else f", {e['uhr']} Uhr")
    return titel, text


def erinnerung_minuten(wert):
    """22.11.2026: Termin-Erinnerung aus dem Formular – leer = keine, 0 = zum Beginn, sonst frei wählbare Minuten
    vorher (höchstens 4 Wochen = 40320). Ungültiges wird zu „keine“."""
    try:
        n = int(str(wert).strip())
    except (TypeError, ValueError):
        return None
    return n if 0 <= n <= 40320 else None


def erinnerungen_versenden():
    if not ntfy_einstellungen()["aktiv"]:
        return 0
    with app.test_request_context():
        liste = erinnerungen_json().get_json()["liste"]
    kanaele = ntfy_kanaele()
    con = db.verbindung()
    con.execute("CREATE TABLE IF NOT EXISTS ntfy_gesendet (schluessel TEXT PRIMARY KEY, "
                "zeit TEXT NOT NULL DEFAULT (datetime('now','localtime')))")
    con.execute("DELETE FROM ntfy_gesendet WHERE zeit < datetime('now','localtime','-3 days')")
    con.commit()
    n = 0
    for e in liste:
        pid = e.get("person_id")
        ziele = [k for k in kanaele if k["id"] == pid] if pid else kanaele
        titel, text = erinnerung_texte(e)
        for k in ziele:
            schl = e["key"] + "|" + str(k["id"])
            if con.execute("SELECT 1 FROM ntfy_gesendet WHERE schluessel = ?", (schl,)).fetchone():
                continue
            if ntfy_senden(titel, text, e["wichtig"], k["kanal"]):
                con.execute("INSERT OR IGNORE INTO ntfy_gesendet (schluessel) VALUES (?)", (schl,))
                con.commit()
                n += 1
    con.close()
    return n


@app.route("/benachrichtigungen", methods=["GET", "POST"])
@login_required
def benachrichtigungen():
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    e = ntfy_einstellungen()
    if request.method == "POST":
        aktion = request.form.get("aktion")
        con = db.verbindung()
        if aktion == "speichern":
            aktiv = "1" if request.form.get("aktiv") else "0"
            con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('ntfy_aktiv', ?)",
                        (aktiv,))
            con.commit()
            protokoll("hat Handy-Erinnerungen " + ("eingeschaltet" if aktiv == "1" else "ausgeschaltet"),
                      None, "Handy-Erinnerungen")
            flash("Gespeichert: Handy-Erinnerungen sind " +
                  ("eingeschaltet." if aktiv == "1" else "ausgeschaltet."))
        elif aktion == "neuer_kanal":
            pk = person_kanal(request.form.get("person_id"))
            if pk:
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)",
                            (f"ntfy_kanal_{pk['id']}", kanal_name(pk["name"])))
                con.commit()
            protokoll("hat einen neuen Kanal für Handy-Erinnerungen erzeugt", None, "Handy-Erinnerungen")
            flash("Neuer Kanalname erzeugt. Bitte auf allen Handys den neuen Namen abonnieren.")
        con.close()
        if aktion == "test":
            pk = person_kanal(request.form.get("person_id"))
            if pk and ntfy_senden("Test vom Familienkalender",
                                  f"Hallo {pk['name']}, wenn du das liest, klappt es! 🎉", False, pk["kanal"]):
                flash("Testnachricht verschickt. Sie sollte in wenigen Sekunden auf den Handys erscheinen.")
            else:
                flash("Senden fehlgeschlagen. Hat der Pi gerade Internet?")
        return redirect(url_for("benachrichtigungen"))
    return render_template("benachrichtigungen.html", e=e, kanaele=ntfy_kanaele())



def termin_zeit_pruefen(start, ganztaegig, wdh, e1, e2, alt_start=None):
    from datetime import timedelta
    if start is None:
        return None
    neu = start.isoformat(timespec="minutes")
    if alt_start and (neu == alt_start or (wdh and neu[:10] == alt_start[:10])):
        return None
    jetzt = datetime.now()
    if ganztaegig:
        if start.date() < jetzt.date():
            return "Der Termin liegt in der Vergangenheit. Bitte ein Datum ab heute wählen."
        basis = start.replace(hour=8, minute=0)
    else:
        if start < jetzt:
            return "Der Termin liegt in der Vergangenheit. Bitte Datum und Uhrzeit ab jetzt wählen."
        basis = start
    if not wdh:
        namen = {15: "15 Minuten", 60: "1 Stunde", 120: "2 Stunden", 1440: "1 Tag"}
        for m in (e1, e2):
            if m and basis - timedelta(minutes=int(m)) < jetzt:
                text = namen.get(int(m), str(m) + " Minuten")
                return f"Die Erinnerung „{text} vorher“ läge schon in der Vergangenheit. Bitte eine spätere Erinnerung wählen."
    return None



def kanal_name(name):
    slug = name.lower()
    for x, y in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        slug = slug.replace(x, y)
    slug = "".join(c for c in slug if c.isascii() and c.isalnum()) or "person"
    return slug + "-" + secrets.token_hex(6)


def ntfy_kanaele():
    con = db.verbindung()
    leute = con.execute("SELECT id, name, emoji, rolle FROM personen WHERE coalesce(archiviert, 0) = 0 ORDER BY rolle, name").fetchall()
    w = {z["schluessel"]: z["wert"] for z in con.execute(
        "SELECT schluessel, wert FROM einstellungen WHERE schluessel LIKE 'ntfy\\_kanal\\_%' ESCAPE '\\'").fetchall()}
    liste = []
    for p in leute:
        sk = f"ntfy_kanal_{p['id']}"
        if not w.get(sk):
            w[sk] = kanal_name(p["name"])
            con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", (sk, w[sk]))
        liste.append({"id": p["id"], "name": p["name"], "emoji": p["emoji"] or "🙂",
                      "rolle": p["rolle"], "kanal": w[sk]})
    con.commit()
    con.close()
    return liste


def person_kanal(pid):
    for k in ntfy_kanaele():
        if str(k["id"]) == str(pid):
            return k
    return None



GEB_ERINNERUNG = {0: "am Tag (8 Uhr)", 1: "1 Tag vorher", 3: "3 Tage vorher",
                  7: "1 Woche vorher", 14: "2 Wochen vorher"}


def geb_naechstes(monat, tag, heute):
    for jahr in (heute.year, heute.year + 1):
        t = tag
        if monat == 2 and tag == 29 and not (jahr % 4 == 0 and (jahr % 100 != 0 or jahr % 400 == 0)):
            t = 28
        d = date(jahr, monat, t)
        if d >= heute:
            return d
    return date(heute.year + 1, monat, min(tag, 28))


def alle_geburtstage(con):
    con.execute("CREATE TABLE IF NOT EXISTS geburtstage (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "name TEXT NOT NULL, emoji TEXT, monat INTEGER NOT NULL, tag INTEGER NOT NULL, "
                "jahr INTEGER, erinnerung1_tage INTEGER, erinnerung2_tage INTEGER)")
    con.commit()
    liste = []
    for g in con.execute("SELECT * FROM geburtstage").fetchall():
        liste.append({"quelle": "e", "id": g["id"], "name": g["name"], "emoji": g["emoji"] or "🎂",
                      "monat": g["monat"], "tag": g["tag"], "jahr": g["jahr"],
                      "e1": g["erinnerung1_tage"], "e2": g["erinnerung2_tage"],
                      "bild": f"/geburtstag-bild/{g['id']}?v={g['bild']}" if g["bild"] else "",
                      "im_counter": 1 if g["im_counter"] is None else g["im_counter"]})
    for p in con.execute("SELECT id, name, emoji, geburtstag, bild FROM personen "
                         "WHERE coalesce(archiviert, 0) = 0 AND geburtstag IS NOT NULL AND geburtstag != ''").fetchall():
        try:
            d = date.fromisoformat(p["geburtstag"][:10])
        except ValueError:
            continue
        liste.append({"quelle": "p", "id": p["id"], "name": p["name"], "emoji": p["emoji"] or "🎂",
                      "monat": d.month, "tag": d.day, "jahr": d.year, "e1": 7, "e2": 0,
                      "bild": f"/bild/{p['id']}?v={p['bild']}" if p["bild"] else "", "im_counter": 1})
    return liste


def geburtstag_erinnerungen(con, jetzt):
    from datetime import timedelta
    heute = jetzt.date()
    raus = []
    for g in alle_geburtstage(con):
        d = geb_naechstes(g["monat"], g["tag"], heute)
        tage = (d - heute).days
        aktiv = [m for m in (g["e1"], g["e2"]) if m is not None and
                 datetime.combine(d - timedelta(days=m), datetime.min.time()).replace(hour=8) <= jetzt]
        if not aktiv:
            continue
        m = min(aktiv)
        alter = d.year - g["jahr"] if g["jahr"] else None
        if tage == 0:
            tag = "Heute"
        elif tage == 1:
            tag = "Morgen"
        else:
            tag = f"In {tage} Tagen"
        titel = f"{name_gross(g['name'])} wird {alter} Jahre jung" if alter else f"Geburtstag von {name_gross(g['name'])}"
        raus.append({
            "key": f"g|{g['quelle']}{g['id']}|{d.isoformat()}|{m}",
            "art": "geburtstag", "titel": "🎂 " + titel, "person_id": None,
            "person": "", "emoji": g["emoji"], "farbe": "#e91e63",
            "beginn": d.isoformat() + "T00:00", "rest_min": tage * 1440,
            "tag": tag, "uhr": "", "ganztaegig": True, "wichtig": False,
            "unter": f"{g['emoji']} {d.strftime('%d.%m.%Y')}" + (f" · {alter}. Geburtstag" if alter else "")})
    return raus


def geb_opt(v):
    try:
        v = int(v)
    except (TypeError, ValueError):
        return None
    return v if v in GEB_ERINNERUNG else None


@app.route("/geburtstage", methods=["GET", "POST"])
@login_required
def geburtstage_seite():
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    con = db.verbindung()
    if request.method == "POST":
        aktion = request.form.get("aktion")
        if aktion in ("neu", "speichern"):
            name = request.form.get("name", "").strip()[:60]
            emoji = request.form.get("emoji", "").strip()[:8] or "🎂"
            try:
                d = date.fromisoformat(request.form.get("datum", ""))
            except ValueError:
                d = None
            if not name or d is None:
                con.close()
                flash("Bitte Name und Geburtsdatum angeben.")
                return redirect(url_for("geburtstage_seite"))
            jahr = None if request.form.get("ohne_jahr") else d.year
            werte = (name, emoji, d.month, d.day, jahr,
                     geb_opt(request.form.get("e1")), geb_opt(request.form.get("e2")))
            if aktion == "neu":
                gid_neu = con.execute("INSERT INTO geburtstage (name, emoji, monat, tag, jahr, erinnerung1_tage, "
                            "erinnerung2_tage) VALUES (?, ?, ?, ?, ?, ?, ?)", werte).lastrowid
                con.commit()  # patch55b
                geb_bild_und_counter(con, gid_neu)  # Schritt 84
                protokoll("hat einen Geburtstag eingetragen", None, name)
                flash(f"Geburtstag von {name} gespeichert.")
            else:
                con.execute("UPDATE geburtstage SET name = ?, emoji = ?, monat = ?, tag = ?, jahr = ?, "
                            "erinnerung1_tage = ?, erinnerung2_tage = ? WHERE id = ?",
                            werte + (request.form.get("gid"),))
                con.commit()  # patch55b
                geb_bild_und_counter(con, request.form.get("gid"))  # Schritt 84
                protokoll("hat einen Geburtstag geändert", None, name)
                flash(f"Geburtstag von {name} geändert.")
            con.commit()
        elif aktion == "loeschen":
            z = con.execute("SELECT name FROM geburtstage WHERE id = ?", (request.form.get("gid"),)).fetchone()
            if z:
                con.execute("DELETE FROM geburtstage WHERE id = ?", (request.form.get("gid"),))
                con.commit()
                protokoll("hat einen Geburtstag gelöscht", None, z["name"])
                flash(f"Geburtstag von {z['name']} gelöscht.")
        con.close()
        if request.form.get("zurueck") == "termine":  # Schritt 84
            return redirect(url_for("termine"))
        return redirect(url_for("geburtstage_seite"))
    heute = date.today()
    liste = []
    for g in alle_geburtstage(con):
        d = geb_naechstes(g["monat"], g["tag"], heute)
        g["tage"] = (d - heute).days
        g["alter"] = d.year - g["jahr"] if g["jahr"] else None
        g["datum_text"] = f"{g['tag']:02d}.{g['monat']:02d}." + (str(g["jahr"]) if g["jahr"] else "")
        g["e_text"] = ", ".join(GEB_ERINNERUNG[m] for m in (g["e1"], g["e2"]) if m is not None) or "keine Erinnerung"
        liste.append(g)
    liste.sort(key=lambda x: (x["tage"], x["name"]))
    b = None
    if request.args.get("b"):
        z = con.execute("SELECT * FROM geburtstage WHERE id = ?", (request.args.get("b"),)).fetchone()
        if z:
            b = {"id": z["id"], "name": z["name"], "emoji": z["emoji"] or "", "jahr": z["jahr"],
                 "datum": f"{z['jahr'] or 2000}-{z['monat']:02d}-{z['tag']:02d}",
                 "w1": "" if z["erinnerung1_tage"] is None else str(z["erinnerung1_tage"]),
                 "w2": "" if z["erinnerung2_tage"] is None else str(z["erinnerung2_tage"]),
                 "bild": z["bild"], "im_counter": 1 if z["im_counter"] is None else z["im_counter"]}
    con.close()
    opts = [("", "Keine")] + [(str(k), v) for k, v in GEB_ERINNERUNG.items()]
    return render_template("geburtstage.html", liste=liste, b=b, opts=opts,
                           w1=b["w1"] if b else "7", w2=b["w2"] if b else "0")



def countdown_tabelle():
    con = db.verbindung()
    con.execute("CREATE TABLE IF NOT EXISTS countdowns (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "titel TEXT NOT NULL, emoji TEXT, farbe TEXT, datum TEXT NOT NULL, "
                "jaehrlich INTEGER NOT NULL DEFAULT 0, anzeigen INTEGER NOT NULL DEFAULT 1)")
    try:  # patch61
        spalten = [z[1] for z in con.execute("PRAGMA table_info(countdowns)").fetchall()]
        if "erstellt_von" not in spalten:
            con.execute("ALTER TABLE countdowns ADD COLUMN erstellt_von INTEGER")
    except Exception:
        pass
    con.commit()
    con.close()


countdown_tabelle()


def countdown_liste(nur_anzeigen=False):
    heute = date.today()
    con = db.verbindung()
    sql = "SELECT * FROM countdowns" + (" WHERE anzeigen = 1" if nur_anzeigen else "")
    zeilen = con.execute(sql).fetchall()
    con.close()
    liste = []
    for c in zeilen:
        try:
            d0 = date.fromisoformat(c["datum"])
        except ValueError:
            continue
        if c["jaehrlich"]:
            d = geb_naechstes(d0.month, d0.day, heute)
            if d < d0:
                d = d0
            tage = (d - heute).days
            n = d.year - d0.year
            richtung = "heute" if tage == 0 else "noch"
            zusatz = f"jährlich · {n}. Mal" if n > 0 else "jährlich"
        else:
            d = d0
            diff = (d0 - heute).days
            richtung = "heute" if diff == 0 else ("noch" if diff > 0 else "seit")
            tage = abs(diff)
            zusatz = ""
        liste.append({"id": c["id"], "erstellt_von": c["erstellt_von"], "titel": c["titel"], "emoji": c["emoji"] or "⏳",
                      "farbe": c["farbe"] or "#4f8cff", "datum": c["datum"],
                      "jaehrlich": bool(c["jaehrlich"]), "anzeigen": bool(c["anzeigen"]),
                      "tage": tage, "zahl": f"{tage:,}".replace(",", "."), "richtung": richtung,
                      "zusatz": zusatz, "datum_text": d.strftime("%d.%m.%Y"),
                      "sort": (1 if richtung == "seit" else 0, tage)})
    liste.sort(key=lambda x: x["sort"])
    return liste


@app.context_processor
def countdowns_einfuegen():
    try:
        return {"countdown_kacheln": countdown_liste(nur_anzeigen=True), "countdown_position": countdown_pos()}
    except Exception:
        return {"countdown_kacheln": [], "countdown_position": "oben"}





def countdown_pos():
    con = db.verbindung()
    z = con.execute("SELECT wert FROM einstellungen WHERE schluessel = 'countdown_position'").fetchone()
    con.close()
    return z["wert"] if z and z["wert"] in ("oben", "links", "rechts", "unten") else "oben"



# Schritt 66a: erledigte Aufgaben für die Erledigt-Spalte der Wochenansicht
def erledigte_aufgaben(von, bis):
    tage = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
    con = db.verbindung()
    zeilen = con.execute(
        "SELECT a.titel, a.punkte, a.erledigt_am, p.name, p.emoji, p.farbe "
        "FROM aufgaben a JOIN personen p ON p.id = a.person_id "
        "WHERE a.erledigt = 1 AND a.erledigt_am IS NOT NULL "
        "AND substr(a.erledigt_am, 1, 10) BETWEEN ? AND ? "
        "ORDER BY a.erledigt_am DESC LIMIT 100",
        (von.isoformat(), bis.isoformat())).fetchall()
    con.close()
    liste = []
    for z in zeilen:
        try:
            t = datetime.fromisoformat(z["erledigt_am"])
            zeit = f"{tage[t.weekday()]} {t.strftime('%d.%m.%Y')} · {t.strftime('%H:%M')}"
        except ValueError:
            zeit = z["erledigt_am"]
        liste.append({"titel": z["titel"], "punkte": z["punkte"], "zeit": zeit,
                      "name": z["name"], "emoji": z["emoji"] or "🙂", "farbe": z["farbe"] or "#4caf50"})
    return liste


# In allen Vorlagen als erledigte_aufgaben(montag, sonntag) aufrufbar
app.jinja_env.globals["erledigte_aufgaben"] = erledigte_aufgaben






# ===== Schritt 68: Countdowns (Ansicht, Neu, Einstellungen) =====

def countdown_ansicht_liste():
    """Countdowns, Geburtstage und die nächsten Schulferien als gemeinsame Liste."""
    heute = date.today()
    wt = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]

    def tag_text(d):
        return f"{wt[d.weekday()]} {d.strftime('%d.%m.%Y')}"

    def einheit(richtung, tage):
        if tage == 1:
            return "Tag"
        return "Tagen" if richtung == "seit" else "Tage"

    eintraege = []
    # 1) Alle Countdowns (auch ausgeblendete)
    for c in countdown_liste():
        d = datetime.strptime(c["datum_text"], "%d.%m.%Y").date()
        eintraege.append({
            "emoji": c["emoji"], "titel": c["titel"], "farbe": c["farbe"], "schild": "Countdown",
            "unter": tag_text(d) + (f" · {c['zusatz']}" if c["zusatz"] else ""),
            "hinweis": "" if c["anzeigen"] else "nicht auf dem Bildschirm",
            "richtung": c["richtung"], "tage": c["tage"], "zahl": c["zahl"],
            "einheit": einheit(c["richtung"], c["tage"])})
    # 2) Alle Geburtstage (eigene Einträge und Familienmitglieder)
    con = db.verbindung()
    for g in alle_geburtstage(con):
        d = geb_naechstes(g["monat"], g["tag"], heute)
        tage = (d - heute).days
        if not g.get("im_counter", 1):  # Schritt 84
            continue
        alter = d.year - g["jahr"] if g["jahr"] else None
        eintraege.append({
            "emoji": g["emoji"], "bild": g.get("bild", ""), "farbe": "#e91e63", "schild": "Geburtstag",
            "titel": f"{name_gross(g['name'])} wird {alter} Jahre jung" if alter else f"Geburtstag von {name_gross(g['name'])}",
            "unter": tag_text(d), "hinweis": "",
            "richtung": "heute" if tage == 0 else "noch", "tage": tage, "zahl": str(tage),
            "einheit": einheit("noch", tage)})
    # 3) Die nächsten (oder gerade laufenden) Schulferien
    land = K.ferienland(con=con)
    f = con.execute("SELECT name, start, ende FROM ferien WHERE land = ? AND art = 'ferien' "
                    "AND ende >= ? ORDER BY start LIMIT 1", (land, heute.isoformat())).fetchone()
    con.close()
    if f:
        fs = date.fromisoformat(f["start"][:10])
        fe = date.fromisoformat(f["ende"][:10])
        unter = f"{tag_text(fs)} bis {fe.strftime('%d.%m.%Y')}"
        if fs > heute:  # Ferien kommen noch
            tage = (fs - heute).days
            eintraege.append({"emoji": ferien_emoji(f["name"]), "titel": f["name"], "farbe": "#1d9e75", "schild": "Schulferien",
                              "unter": unter, "hinweis": "", "richtung": "noch", "tage": tage,
                              "zahl": str(tage), "einheit": einheit("noch", tage)})
        else:  # Ferien laufen gerade: verbleibende Ferientage zeigen
            tage = (fe - heute).days + 1
            eintraege.append({"emoji": ferien_emoji(f["name"]), "titel": f"{f['name']} laufen", "farbe": "#1d9e75",
                              "schild": "Schulferien", "unter": unter, "hinweis": "", "richtung": "noch",
                              "tage": tage, "zahl": str(tage), "einheit": "Ferientag" if tage == 1 else "Ferientage"})
    # Schritt 85: Urlaube (nur mit Haken "im Countdown")
    for u in urlaube_alle(nur_kommende=True):
        if not u["im_counter"]:
            continue
        unter = f"{tag_text(u['start_d'])} bis {u['ende_d'].strftime('%d.%m.%Y')} · {u['dauer']} Tage"
        if u["start_d"] > heute:
            tage = (u["start_d"] - heute).days
            eintraege.append({"emoji": u["emoji"], "titel": u["titel"], "farbe": u["farbe"], "schild": "Urlaub",
                              "unter": unter, "hinweis": "", "richtung": "noch", "tage": tage,
                              "zahl": str(tage), "einheit": einheit("noch", tage)})
        else:
            tage = (u["ende_d"] - heute).days + 1
            eintraege.append({"emoji": u["emoji"], "titel": f"{u['titel']} läuft", "farbe": u["farbe"],
                              "schild": "Urlaub", "unter": unter, "hinweis": "", "richtung": "noch",
                              "tage": tage, "zahl": str(tage),
                              "einheit": "Urlaubstag" if tage == 1 else "Urlaubstage"})
    # Sortierung: was als Nächstes kommt zuerst, "seit"-Countdowns ans Ende
    eintraege.sort(key=lambda e: (1 if e["richtung"] == "seit" else 0, e["tage"]))
    return eintraege


@app.route("/countdowns", methods=["GET", "POST"])
@login_required
def countdowns_seite():
    import re
    eltern = current_user.ist_eltern
    if request.method == "POST":
        aktion = request.form.get("aktion")
        cid = request.form.get("cid")
        meldung = None
        log = None
        con = db.verbindung()
        z = con.execute("SELECT * FROM countdowns WHERE id = ?", (cid,)).fetchone() if cid else None
        eigen = z is not None and z["erstellt_von"] == current_user.id
        # Neu anlegen (alle) oder ändern (nur Eltern)
        if aktion == "neu" or (aktion == "speichern" and eltern and z):
            titel = request.form.get("titel", "").strip()[:60]
            emoji = request.form.get("emoji", "").strip()[:8] or "⏳"
            farbe = request.form.get("farbe", "")
            if not re.fullmatch(r"#[0-9a-fA-F]{6}", farbe):
                farbe = "#4f8cff"
            datum = request.form.get("datum", "")
            try:
                date.fromisoformat(datum)
            except ValueError:
                datum = ""
            if not titel or not datum:
                meldung = "Bitte Titel und Datum angeben."
            else:
                jaehrlich = 1 if request.form.get("jaehrlich") else 0
                # Kinder-Countdowns sind erst ausgeblendet, bis Eltern sie freigeben
                anzeigen = (1 if request.form.get("anzeigen") else 0) if eltern else 0
                if aktion == "neu":
                    con.execute("INSERT INTO countdowns (titel, emoji, farbe, datum, jaehrlich, anzeigen, "
                                "erstellt_von) VALUES (?, ?, ?, ?, ?, ?, ?)",
                                (titel, emoji, farbe, datum, jaehrlich, anzeigen, current_user.id))
                    log = ("hat einen Countdown angelegt", titel)
                    meldung = f"Countdown „{titel}“ gespeichert."
                    if not eltern:
                        meldung += " Er erscheint auf dem Bildschirm, sobald Mama oder Papa ihn freigeben."
                else:
                    con.execute("UPDATE countdowns SET titel = ?, emoji = ?, farbe = ?, datum = ?, "
                                "jaehrlich = ?, anzeigen = ? WHERE id = ?",
                                (titel, emoji, farbe, datum, jaehrlich, anzeigen, cid))
                    log = ("hat einen Countdown geändert", titel)
                    meldung = f"Countdown „{titel}“ gespeichert."
        # Löschen: Eltern alles, Kinder nur eigene
        elif aktion == "loeschen" and z and (eltern or eigen):
            con.execute("DELETE FROM countdowns WHERE id = ?", (cid,))
            log = ("hat einen Countdown gelöscht", z["titel"])
            meldung = f"Countdown „{z['titel']}“ gelöscht."
        # Position in der Wochenansicht (nur Eltern)
        elif aktion == "position" and eltern:
            pos = request.form.get("wert")
            if pos in ("oben", "links", "rechts", "unten"):
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) "
                            "VALUES ('countdown_position', ?)", (pos,))
                meldung = "Position der Countdown-Kacheln gespeichert."
        # Anzeigen/Ausblenden (nur Eltern)
        elif aktion == "heute_farbe" and eltern:
            farbe = request.form.get("wert", "")
            if re.fullmatch(r"#[0-9a-fA-F]{6}", farbe):
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) "
                            "VALUES ('heute_farbe', ?)", (farbe,))
                meldung = "Farbe für „heute“ gespeichert."
        elif aktion == "tag_farbe" and eltern:
            farbe = request.form.get("wert", "")
            if request.form.get("standard"):
                con.execute("DELETE FROM einstellungen WHERE schluessel = 'tag_farbe'")
                meldung = "Die anderen Tage sehen wieder aus wie vorher."
            elif re.fullmatch(r"#[0-9a-fA-F]{6}", farbe):
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) "
                            "VALUES ('tag_farbe', ?)", (farbe,))
                meldung = "Farbe für die anderen Tage gespeichert."
        elif aktion == "tag_hoehe" and eltern:
            try:
                hoehe = int(request.form.get("wert", "160"))
            except ValueError:
                hoehe = 160
            if hoehe in (0, 160, 220, 280, 340, 420):
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) "
                            "VALUES ('tag_hoehe', ?)", (str(hoehe),))
                meldung = "Höhe der Tageskacheln gespeichert."
        elif aktion == "tag_inhalt" and eltern:
            if request.form.get("wert") in ("auf", "zu"):
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) "
                            "VALUES ('tag_inhalt', ?)", (request.form.get("wert"),))
                meldung = "Gespeichert."
        elif aktion == "zeitleiste" and eltern:  # Schritt 87
            werte = {"zl_an": "1" if request.form.get("an") else "0"}
            for k in ("von", "bis", "px"):
                if request.form.get(k, "").isdigit():
                    werte["zl_" + k] = request.form.get(k)
            for k, v in werte.items():
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", (k, v))
            meldung = "Zeitleiste gespeichert."
        elif aktion == "rueckkehr" and eltern:
            try:
                sek = int(request.form.get("wert", "30"))
            except ValueError:
                sek = 30
            if sek in (10, 30, 60, 120, 300):
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) "
                            "VALUES ('woche_rueckkehr', ?)", (str(sek),))
                meldung = "Wartezeit für die Wochenansicht gespeichert."
        elif aktion == "umschalten" and eltern and z:
            con.execute("UPDATE countdowns SET anzeigen = 1 - anzeigen WHERE id = ?", (cid,))
        else:
            meldung = "Das dürfen nur Eltern."
        con.commit()
        con.close()
        if log:
            protokoll(log[0], None, log[1])
        if meldung:
            flash(meldung)
        # Zurück zu der Seite, von der das Formular kam
        ziel = request.form.get("zurueck")
        if ziel == "einstellungen":
            return redirect(url_for("countdown_einstellungen"))
        if ziel == "neu":
            return redirect(url_for("countdown_neu"))
        if ziel == "woche":  # Schritt 75
            return redirect(url_for("woche_einstellungen"))
        return redirect(url_for("countdowns_seite"))
    return render_template("countdowns.html", eintraege=countdown_ansicht_liste())


@app.route("/countdowns/neu")
@login_required
def countdown_neu():
    # Eigene Countdowns der angemeldeten Person (zum Löschen)
    eigene = [c for c in countdown_liste() if c["erstellt_von"] == current_user.id]
    return render_template("countdown_neu.html", eigene=eigene)


@app.route("/countdowns/einstellungen")
@login_required
def countdown_einstellungen():
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    liste = countdown_liste()
    con = db.verbindung()
    namen = {p["id"]: p["name"] for p in con.execute("SELECT id, name FROM personen").fetchall()}
    con.close()
    for c in liste:
        c["ersteller"] = namen.get(c["erstellt_von"], "")
    # Zu bearbeitender Countdown (über ?b=ID)
    b = None
    for c in liste:
        if str(c["id"]) == request.args.get("b", ""):
            b = c
    return render_template("countdown_einstellungen.html", liste=liste, b=b)



# ===== Schritt 69: Hilfsfunktionen für die neue Wochenansicht =====

def geburtstag_kacheln():
    """Geburtstage der nächsten 7 Tage (eigene Einträge und Familie) für die Kacheln."""
    heute = date.today()
    con = db.verbindung()
    liste = []
    for g in alle_geburtstage(con):
        d = geb_naechstes(g["monat"], g["tag"], heute)
        tage = (d - heute).days
        if tage > 7 or not g.get("im_counter", 1):  # Schritt 84
            continue
        alter = d.year - g["jahr"] if g["jahr"] else None
        liste.append({"tage": tage, "emoji": g["emoji"], "bild": g.get("bild", ""), "datum_text": d.strftime("%d.%m.%Y"), "geb_text": (f"{d.day:02d}.{d.month:02d}.{g['jahr']}" if g["jahr"] else ""),  # Schritt 110
                      "titel": f"{name_gross(g['name'])} wird {alter} Jahre jung" if alter else f"Geburtstag von {name_gross(g['name'])}",
                      "ziel": f"/geburtstage?b={g['id']}" if g.get("quelle") == "e" else "/personen"})  # Schritt 225
    con.close()
    liste.sort(key=lambda x: x["tage"])
    return liste


def woche_rueckkehr():
    """Sekunden ohne Berührung, bis "heute" wieder in die Mitte rutscht (Standard 30)."""
    con = db.verbindung()
    z = con.execute("SELECT wert FROM einstellungen WHERE schluessel = 'woche_rueckkehr'").fetchone()
    con.close()
    try:
        s = int(z["wert"]) if z else 30
    except ValueError:
        s = 30
    return s if s in (10, 30, 60, 120, 300) else 30


# In allen Vorlagen aufrufbar
app.jinja_env.globals.update(geburtstag_kacheln=geburtstag_kacheln, woche_rueckkehr=woche_rueckkehr)



# ===== Schritt 70: Beloni =====

def beloni_tabellen():
    """Neue Tabelle für Ideen und zusätzliche Spalten (nur einmal nötig)."""
    con = db.verbindung()
    con.execute("CREATE TABLE IF NOT EXISTS belohnung_ideen (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "person_id INTEGER NOT NULL REFERENCES personen(id) ON DELETE CASCADE, "
                "titel TEXT NOT NULL, emoji TEXT, notiz TEXT, kosten INTEGER, "
                "status TEXT NOT NULL DEFAULT 'offen', "
                "zeit TEXT NOT NULL DEFAULT (datetime('now','localtime')))")
    neue_spalten = (("belohnungen", "emoji", "TEXT"),
                    ("einloesungen", "begleitung", "INTEGER"),
                    ("einloesungen", "wunsch_datum", "TEXT"),
                    ("einloesungen", "wunsch_zeit", "TEXT"),
                    ("einloesungen", "notiz", "TEXT"),
                    ("einloesungen", "termin_id", "INTEGER"),
                    ("einloesungen", "termin_text", "TEXT"))
    for tabelle, spalte, typ in neue_spalten:
        vorhanden = [z[1] for z in con.execute(f"PRAGMA table_info({tabelle})").fetchall()]
        if spalte not in vorhanden:
            try:
                con.execute(f"ALTER TABLE {tabelle} ADD COLUMN {spalte} {typ}")
            except Exception:
                pass  # hat ein anderer Prozess gerade schon angelegt
    con.commit()
    con.close()


beloni_tabellen()


def beloni_handy(titel, text, personen=None):
    """Handy-Nachricht über ntfy. personen=None -> an alle Eltern, sonst an diese Personen-IDs."""
    try:
        if not ntfy_einstellungen()["aktiv"]:
            return
        for k in ntfy_kanaele():
            if (personen is None and k["rolle"] == "eltern") or (personen is not None and k["id"] in personen):
                ntfy_senden(titel, text, False, k["kanal"])
    except Exception:
        pass  # Handy-Nachricht ist nur ein Zusatz, darf nie die Seite stören


def punkte_frei(con, pid):
    """Punkte minus die Punkte, die in wartenden Anfragen reserviert sind."""
    p = con.execute("SELECT punkte FROM personen WHERE id = ?", (pid,)).fetchone()
    r = con.execute("SELECT COALESCE(SUM(kosten), 0) AS s FROM einloesungen "
                    "WHERE person_id = ? AND status = 'angefragt'", (pid,)).fetchone()
    return (p["punkte"] if p else 0) - r["s"]


@app.route("/beloni")
@login_required
def beloni():
    con = db.verbindung()
    katalog = con.execute("SELECT * FROM belohnungen WHERE aktiv = 1 ORDER BY kosten, titel").fetchall()
    leute = con.execute("SELECT id, name, emoji, rolle, punkte FROM personen WHERE coalesce(archiviert, 0) = 0 ORDER BY rolle, name").fetchall()
    namen = {p["id"]: p for p in leute}

    def mit_name(e):
        """Anfrage als dict mit dem Namen der Begleitperson."""
        d = dict(e)
        p = namen.get(e["begleitung"]) if e["begleitung"] else None
        d["mit_name"] = p["name"] if p else ""
        return d

    if current_user.ist_eltern:
        # Elternansicht: Kinder, offene Anfragen, offene Ideen, Katalog
        kinder = [p for p in leute if p["rolle"] == "kind"]
        frei = {k["id"]: punkte_frei(con, k["id"]) for k in kinder}
        anfragen = [mit_name(e) for e in con.execute(
            "SELECT e.*, p.name AS pname, p.emoji AS pemoji FROM einloesungen e "
            "JOIN personen p ON p.id = e.person_id WHERE e.status = 'angefragt' ORDER BY e.id").fetchall()]
        ideen = con.execute("SELECT i.*, p.name AS pname, p.emoji AS pemoji FROM belohnung_ideen i "
                            "JOIN personen p ON p.id = i.person_id WHERE i.status = 'offen' ORDER BY i.id").fetchall()
        con.close()
        return render_template("beloni.html", eltern=True, leute=leute, katalog=katalog, kinder=kinder,
                               frei=frei, anfragen=anfragen, ideen=ideen)

    # Kinderansicht: eigener Punktestand, Katalog, eigene Anfragen und Ideen
    frei = punkte_frei(con, current_user.id)
    punkte = namen[current_user.id]["punkte"] if current_user.id in namen else 0
    meine = [mit_name(e) for e in con.execute(
        "SELECT * FROM einloesungen WHERE person_id = ? ORDER BY id DESC LIMIT 10",
        (current_user.id,)).fetchall()]
    meine_ideen = con.execute("SELECT * FROM belohnung_ideen WHERE person_id = ? ORDER BY id DESC LIMIT 10",
                              (current_user.id,)).fetchall()
    con.close()
    begleiter = [p for p in leute if p["id"] != current_user.id]
    # Ausgewählte Belohnung zum Einlösen (?b=ID), nur wenn die Punkte reichen
    wahl = None
    for k in katalog:
        if str(k["id"]) == request.args.get("b", "") and k["kosten"] <= frei:
            wahl = k
    return render_template("beloni.html", eltern=False, katalog=katalog, punkte=punkte, frei=frei,
                           meine=meine, meine_ideen=meine_ideen, begleiter=begleiter, wahl=wahl)


@app.route("/beloni/einloesen", methods=["POST"])
@login_required
def beloni_einloesen():
    import re
    if current_user.ist_eltern:
        flash("Einlösen können nur die Kinder.")
        return redirect(url_for("beloni"))
    con = db.verbindung()
    bel = con.execute("SELECT * FROM belohnungen WHERE id = ? AND aktiv = 1",
                      (request.form.get("bid"),)).fetchone()
    if not bel:
        con.close()
        flash("Diese Belohnung gibt es nicht mehr.")
        return redirect(url_for("beloni"))
    if punkte_frei(con, current_user.id) < bel["kosten"]:
        con.close()
        flash("Dafür reichen deine Punkte noch nicht.")
        return redirect(url_for("beloni"))
    # Begleitperson, Wunschtag, Uhrzeit und Notiz prüfen
    mit = request.form.get("mit") or None
    mit_p = con.execute("SELECT id, name FROM personen WHERE id = ?", (mit,)).fetchone() if mit else None
    wdatum = request.form.get("wunsch_datum") or None
    if wdatum:
        try:
            date.fromisoformat(wdatum)
        except ValueError:
            wdatum = None
    wzeit = request.form.get("wunsch_zeit") or None
    if wzeit and not re.fullmatch(r"\d{2}:\d{2}", wzeit):
        wzeit = None
    notiz = request.form.get("notiz", "").strip()[:100] or None
    con.execute("INSERT INTO einloesungen (person_id, titel, kosten, begleitung, wunsch_datum, "
                "wunsch_zeit, notiz) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (current_user.id, bel["titel"], bel["kosten"], mit_p["id"] if mit_p else None,
                 wdatum, wzeit, notiz))
    con.commit()
    con.close()
    protokoll("möchte Belohnung einlösen", current_user.name, bel["titel"], None, f"{bel['kosten']} Punkte")
    # Handy-Nachricht an die Eltern
    text = f"{current_user.name} möchte „{bel['titel']}“ einlösen ({bel['kosten']} Punkte)"
    if mit_p:
        text += f", mit {mit_p['name']}"
    if wdatum:
        text += f", Wunsch: {wdatum[8:10]}.{wdatum[5:7]}." + (f" um {wzeit} Uhr" if wzeit else "")
    if notiz:
        text += f" – „{notiz}“"
    beloni_handy("🎁 Neue Beloni-Anfrage", text)
    flash("Anfrage gesendet. Mama oder Papa melden sich.")
    return redirect(url_for("beloni"))


@app.route("/beloni/anfrage/<int:eid>/zurueckziehen", methods=["POST"])
@login_required
def beloni_zurueckziehen(eid):
    con = db.verbindung()
    e = con.execute("SELECT * FROM einloesungen WHERE id = ? AND status = 'angefragt'", (eid,)).fetchone()
    if e and (e["person_id"] == current_user.id or current_user.ist_eltern):
        con.execute("UPDATE einloesungen SET status = 'zurueckgezogen' WHERE id = ?", (eid,))
        con.commit()
        con.close()
        protokoll("hat eine Beloni-Anfrage zurückgezogen", person_name(e["person_id"]), e["titel"])
        flash("Anfrage zurückgezogen, die Punkte sind wieder frei.")
    else:
        con.close()
    return redirect(url_for("beloni"))


@app.route("/beloni/anfrage/<int:eid>/ablehnen", methods=["POST"])
@login_required
def beloni_ablehnen(eid):
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    con = db.verbindung()
    e = con.execute("SELECT * FROM einloesungen WHERE id = ? AND status = 'angefragt'", (eid,)).fetchone()
    if not e:
        con.close()
        flash("Diese Anfrage ist schon entschieden.")
        return redirect(url_for("beloni"))
    con.execute("UPDATE einloesungen SET status = 'abgelehnt', entschieden_von = ? WHERE id = ?",
                (current_user.name, eid))
    con.commit()
    con.close()
    name = person_name(e["person_id"])
    protokoll("hat Einlösung abgelehnt", name, e["titel"])
    beloni_handy("🎁 Beloni-Anfrage abgelehnt",
                 f"„{e['titel']}“ wurde leider abgelehnt. Deine Punkte bleiben erhalten.", [e["person_id"]])
    flash(f"Anfrage von {name} abgelehnt. Die Punkte bleiben erhalten.")
    return redirect(url_for("beloni"))


@app.route("/beloni/idee", methods=["POST"])
@login_required
def beloni_idee():
    titel = request.form.get("titel", "").strip()[:80]
    emoji = request.form.get("emoji", "").strip()[:8] or None
    notiz = request.form.get("notiz", "").strip()[:150] or None
    if not titel:
        flash("Bitte schreib auf, was du dir wünschst.")
        return redirect(url_for("beloni"))
    con = db.verbindung()
    con.execute("INSERT INTO belohnung_ideen (person_id, titel, emoji, notiz) VALUES (?, ?, ?, ?)",
                (current_user.id, titel, emoji, notiz))
    con.commit()
    con.close()
    protokoll("hat eine Beloni-Idee vorgeschlagen", current_user.name, titel)
    beloni_handy("💡 Neue Beloni-Idee",
                 f"{current_user.name} schlägt vor: {titel}" + (f" – „{notiz}“" if notiz else ""))
    flash("Danke für deine Idee! Mama oder Papa schauen sie sich an.")
    return redirect(url_for("beloni"))


@app.route("/beloni/idee/<int:iid>/<aktion>", methods=["POST"])
@login_required
def beloni_idee_entscheiden(iid, aktion):
    from flask import abort
    if not current_user.ist_eltern or aktion not in ("uebernehmen", "ablehnen"):
        abort(403)
    con = db.verbindung()
    i = con.execute("SELECT * FROM belohnung_ideen WHERE id = ? AND status = 'offen'", (iid,)).fetchone()
    if not i:
        con.close()
        flash("Diese Idee ist schon entschieden.")
        return redirect(url_for("beloni"))
    if aktion == "uebernehmen":
        try:
            kosten = int(request.form.get("kosten", "0"))
        except ValueError:
            kosten = 0
        if kosten < 1:
            con.close()
            flash("Bitte einen Preis von mindestens 1 Punkt angeben.")
            return redirect(url_for("beloni"))
        con.execute("INSERT INTO belohnungen (titel, kosten, emoji) VALUES (?, ?, ?)",
                    (i["titel"], kosten, i["emoji"]))
        con.execute("UPDATE belohnung_ideen SET status = 'uebernommen', kosten = ? WHERE id = ?", (kosten, iid))
        text = f"Deine Idee „{i['titel']}“ ist jetzt im Beloni-Katalog: {kosten} Punkte."
    else:
        con.execute("UPDATE belohnung_ideen SET status = 'abgelehnt' WHERE id = ?", (iid,))
        text = f"Deine Idee „{i['titel']}“ wurde leider abgelehnt."
    con.commit()
    con.close()
    protokoll("hat eine Beloni-Idee " + ("übernommen" if aktion == "uebernehmen" else "abgelehnt"),
              person_name(i["person_id"]), i["titel"])
    beloni_handy("💡 Deine Beloni-Idee", text, [i["person_id"]])
    flash(text.replace("Deine Idee", "Die Idee"))
    return redirect(url_for("beloni"))


@app.route("/beloni/katalog", methods=["POST"])
@login_required
def beloni_katalog():
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    aktion = request.form.get("aktion")
    bid = request.form.get("bid")
    titel = request.form.get("titel", "").strip()[:80]
    emoji = request.form.get("emoji", "").strip()[:8] or None
    try:
        kosten = int(request.form.get("kosten", "0"))
    except ValueError:
        kosten = 0
    con = db.verbindung()
    log = None
    if aktion in ("neu", "aendern"):
        if not titel or kosten < 1:
            con.close()
            flash("Bitte Titel und Preis (mindestens 1 Punkt) angeben.")
            return redirect(url_for("beloni") + "#katalog")
        if aktion == "neu":
            con.execute("INSERT INTO belohnungen (titel, kosten, emoji) VALUES (?, ?, ?)", (titel, kosten, emoji))
            log = ("hat Belohnung eingefügt", titel)
        else:
            con.execute("UPDATE belohnungen SET titel = ?, kosten = ?, emoji = ? WHERE id = ?",
                        (titel, kosten, emoji, bid))
            log = ("hat Belohnung geändert", titel)
    elif aktion == "entfernen":
        z = con.execute("SELECT titel FROM belohnungen WHERE id = ?", (bid,)).fetchone()
        con.execute("UPDATE belohnungen SET aktiv = 0 WHERE id = ?", (bid,))
        log = ("hat Belohnung entfernt", z["titel"] if z else "")
    con.commit()
    con.close()
    if log:
        protokoll(log[0], None, log[1], None, f"{kosten} Punkte" if kosten else None)
        flash("Katalog gespeichert.")
    return redirect(url_for("beloni") + "#katalog")



# ===== Schritt 71: Beloni bestätigen, Kollisionen, Verschieben =====

WT_KURZ = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]


def beloni_kollisionen(con, datum, von, bis, pids):
    """Termine am Tag 'datum', die sich mit von–bis überschneiden – nur für die
    Personen in pids und Termine der ganzen Familie (inkl. wiederkehrender Termine)."""
    d = date.fromisoformat(datum)
    std_land = K.ferienland(con=con)
    platz = ",".join("?" for _ in pids)
    zeilen = con.execute(
        "SELECT t.*, p.name AS pname, p.ferien_land AS pland FROM termine t "
        "LEFT JOIN personen p ON p.id = t.person_id "
        f"WHERE (t.person_id IN ({platz}) OR t.person_id IS NULL) "
        "AND substr(t.start,1,10) <= ? AND (substr(t.start,1,10) = ? OR length(t.wiederholung) > 0)",
        (*pids, datum, datum)).fetchall()
    treffer = []
    for rt in zeilen:
        if d not in termin_tage(rt, d, d, con, std_land):
            continue  # findet an diesem Tag nicht statt (z. B. anderer Wochentag, Ferien)
        if rt["ganztaegig"]:
            zeit = "ganztägig"
        else:
            tv, tb = rt["start"][11:16], rt["ende"][11:16]
            if not (tv < bis and von < tb):
                continue  # keine zeitliche Überschneidung
            zeit = f"{tv}–{tb}"
        treffer.append({"titel": rt["titel"], "person": rt["pname"] or "Familie", "zeit": zeit})
    return treffer


@app.route("/beloni/kollision")
@login_required
def beloni_kollision():
    """Wird vom Bestätigen-Formular aufgerufen, um Überschneidungen live anzuzeigen."""
    import re
    from flask import abort, jsonify
    if not current_user.ist_eltern:
        abort(403)
    datum = request.args.get("datum", "")
    von = request.args.get("von", "")
    bis = request.args.get("bis", "")
    try:
        date.fromisoformat(datum)
        pids = [int(x) for x in request.args.get("personen", "").split(",") if x]
    except ValueError:
        return jsonify(treffer=[])
    if not pids or not re.fullmatch(r"\d{2}:\d{2}", von) or not re.fullmatch(r"\d{2}:\d{2}", bis) or bis <= von:
        return jsonify(treffer=[])
    con = db.verbindung()
    treffer = beloni_kollisionen(con, datum, von, bis, pids)
    con.close()
    return jsonify(treffer=treffer)


@app.route("/beloni/anfrage/<int:eid>/bestaetigen", methods=["POST"])
@login_required
def beloni_bestaetigen(eid):
    import re
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    con = db.verbindung()
    e = con.execute("SELECT * FROM einloesungen WHERE id = ? AND status = 'angefragt'", (eid,)).fetchone()
    if not e:
        con.close()
        flash("Diese Anfrage ist schon entschieden.")
        return redirect(url_for("beloni"))
    # Reichen die Punkte noch?
    p = con.execute("SELECT punkte FROM personen WHERE id = ?", (e["person_id"],)).fetchone()
    if not p or p["punkte"] < e["kosten"]:
        con.close()
        flash("Es sind nicht mehr genug Punkte vorhanden.")
        return redirect(url_for("beloni"))
    kind = person_name(e["person_id"])
    mit_id = request.form.get("mit") or None
    mit = con.execute("SELECT id, name FROM personen WHERE id = ?", (mit_id,)).fetchone() if mit_id else None
    termin_id = None
    termin_text = None
    titel_t = f"🎁 {e['titel']}" + (f" mit {mit['name']}" if mit else "")
    if not request.form.get("ohne_termin"):
        # Tag und Zeiten prüfen
        datum = request.form.get("datum", "")
        von = request.form.get("von", "")
        bis = request.form.get("bis", "")
        try:
            start_dt = datetime.fromisoformat(f"{datum}T{von}")
            ok = bool(re.fullmatch(r"\d{2}:\d{2}", bis)) and bis > von
        except ValueError:
            ok = False
        if not ok:
            con.close()
            flash("Bitte Tag, Beginn und Ende angeben (Ende nach Beginn) – oder „Ohne Termin“ anhaken.")
            return redirect(url_for("beloni"))
        if start_dt < datetime.now():
            con.close()
            flash("Der Termin liegt in der Vergangenheit. Bitte einen späteren Zeitpunkt wählen.")
            return redirect(url_for("beloni"))
        # Kollisionsprüfung nur für die Beteiligten
        pids = [e["person_id"]] + ([mit["id"]] if mit else [])
        treffer = beloni_kollisionen(con, datum, von, bis, pids)
        if treffer and not request.form.get("trotzdem"):
            con.close()
            liste = ", ".join(f"{x['titel']} ({x['person']}, {x['zeit']})" for x in treffer)
            flash(f"⚠️ Überschneidung mit: {liste}. Bitte Zeit ändern oder „Trotzdem eintragen“ anhaken.")
            return redirect(url_for("beloni"))
        # Termin beim Kind eintragen (Erinnerungen 1 Tag und 1 Stunde vorher)
        cur = con.execute(
            "INSERT INTO termine (titel, beschreibung, person_id, start, ende, ganztaegig, wichtigkeit, "
            "erinnerung1_min, erinnerung2_min, erstellt_von) VALUES (?, ?, ?, ?, ?, 0, 3, 60, 1440, ?)",
            (titel_t, e["notiz"], e["person_id"], f"{datum}T{von}", f"{datum}T{bis}", current_user.id))
        termin_id = cur.lastrowid
        termin_text = f"{WT_KURZ[start_dt.weekday()]}, {start_dt.strftime('%d.%m.%Y')} um {von} Uhr"
    # Punkte abziehen, buchen und Anfrage als bestätigt markieren
    # Schritt 228: erst die Anfrage "gewinnen", dann abbuchen - beides in einem Schritt
    sperre(con)
    cur0 = con.execute("UPDATE einloesungen SET status = 'bestaetigt', entschieden_von = ?, begleitung = ?, "
                       "termin_id = ?, termin_text = ? WHERE id = ? AND status = 'angefragt'",
                       (current_user.name, mit["id"] if mit else None, termin_id, termin_text, eid))
    echt = (punkte_bewegen(con, e["person_id"], -e["kosten"], e["titel"], "einloesung",
                           current_user.name) if cur0.rowcount == 1 else None)
    if echt != -e["kosten"]:
        con.rollback()  # nimmt auch den eben eingetragenen Termin wieder zurück
        con.close()
        flash("Diese Anfrage ist schon entschieden oder die Punkte reichen nicht mehr.")
        return redirect(url_for("beloni"))
    con.commit()
    con.close()
    # Historie
    protokoll("hat Einlösung bestätigt", kind, e["titel"], None, termin_text or "ohne Termin")
    if termin_id:
        protokoll("hat Termin eingefügt", kind, titel_t)
    # Handy-Nachrichten an das Kind und die Begleitperson
    text = (f"„{e['titel']}“ ist bestätigt" + (f": {termin_text}" if termin_text else "")
            + (f", mit {mit['name']}" if mit else "") + f". {e['kosten']} Punkte wurden abgezogen.")
    beloni_handy("🎁 Beloni bestätigt!", text, [e["person_id"]])
    if mit:
        beloni_handy("🎁 Beloni-Termin",
                     f"{kind} löst „{e['titel']}“ mit dir ein" + (f": {termin_text}" if termin_text else "")
                     + (f" – „{e['notiz']}“" if e["notiz"] else "") + ".", [mit["id"]])
    flash(f"Bestätigt: {kind} – {e['titel']}" + (f", {termin_text}" if termin_text else "") + ".")
    return redirect(url_for("beloni"))


def beloni_verschoben(termin_id, alt_start, neu_start):
    """Wird nach dem Bearbeiten eines Termins aufgerufen: Beloni-Termin verschoben -> informieren."""
    if alt_start == neu_start:
        return
    con = db.verbindung()
    e = con.execute("SELECT * FROM einloesungen WHERE termin_id = ? AND status = 'bestaetigt'",
                    (termin_id,)).fetchone()
    if not e:
        con.close()
        return
    s = datetime.fromisoformat(neu_start)
    text_t = f"{WT_KURZ[s.weekday()]}, {s.strftime('%d.%m.%Y')} um {s.strftime('%H:%M')} Uhr"
    con.execute("UPDATE einloesungen SET termin_text = ? WHERE id = ?", (text_t, e["id"]))
    con.commit()
    con.close()
    protokoll("hat Beloni-Termin verschoben", person_name(e["person_id"]), e["titel"],
              alt_start.replace("T", " "), neu_start.replace("T", " "))
    empfaenger = [e["person_id"]] + ([e["begleitung"]] if e["begleitung"] else [])
    beloni_handy("🎁 Beloni-Termin verschoben", f"„{e['titel']}“ ist jetzt am {text_t}.", empfaenger)



# ===== Schritt 74: Farbe für den heutigen Tag =====
def heute_farbe():
    """Eingestellte Farbe für "heute" im Wochen-Slider (Standard: Blau)."""
    import re
    con = db.verbindung()
    z = con.execute("SELECT wert FROM einstellungen WHERE schluessel = 'heute_farbe'").fetchone()
    con.close()
    return z["wert"] if z and re.fullmatch(r"#[0-9a-fA-F]{6}", z["wert"]) else "#4f8cff"



# ===== Schritt 75: Einstellungsseite der Wochenansicht =====
@app.route("/einstellungen/woche")
@login_required
def woche_einstellungen():
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    return render_template("woche_einstellungen.html")



# ===== Schritt 76: Farbe für die übrigen Tage =====
def tag_farbe():
    """Eingestellte Farbe für die übrigen Tage; leer = bisheriges Aussehen."""
    import re
    con = db.verbindung()
    z = con.execute("SELECT wert FROM einstellungen WHERE schluessel = 'tag_farbe'").fetchone()
    con.close()
    return z["wert"] if z and re.fullmatch(r"#[0-9a-fA-F]{6}", z["wert"]) else ""



# ===== Schritt 80: persönliche Ansicht (Farben, Höhe) =====
# Die bisherigen Funktionen liefern ab jetzt den Standard
_heute_farbe_std, _tag_farbe_std = heute_farbe, tag_farbe
PERS_SCHLUESSEL = ("heute_farbe", "tag_farbe", "tag_hoehe", "tag_inhalt", "zl_an", "zl_von", "zl_bis", "zl_px",
                   "anim_emoji", "timeout")  # Schritt 96/113


def _persoenlich(schluessel):
    """Eigener Wert der angemeldeten Person (z. B. heute_farbe_p4) oder None."""
    try:
        if not current_user.is_authenticated:
            return None
        con = db.verbindung()
        z = con.execute("SELECT wert FROM einstellungen WHERE schluessel = ?",
                        (f"{schluessel}_p{current_user.id}",)).fetchone()
        con.close()
        return z["wert"] if z else None
    except Exception:
        return None


def heute_farbe():
    import re
    p = _persoenlich("heute_farbe")
    return p if p and re.fullmatch(r"#[0-9a-fA-F]{6}", p) else _heute_farbe_std()


def tag_farbe():
    import re
    p = _persoenlich("tag_farbe")
    return p if p and re.fullmatch(r"#[0-9a-fA-F]{6}", p) else _tag_farbe_std()


app.jinja_env.globals.update(heute_farbe=heute_farbe, tag_farbe=tag_farbe,
                             heute_farbe_std=_heute_farbe_std, tag_farbe_std=_tag_farbe_std)


@app.route("/meine-ansicht", methods=["GET", "POST"])
@login_required
def meine_ansicht():
    import re
    if request.method == "POST":
        aktion = request.form.get("aktion")
        wert = request.form.get("wert", "")
        con = db.verbindung()
        meldung = None
        farb_log = None  # Schritt 89: (alte Farbe, neue Farbe) für die Historie
        eltern_log = None  # Schritt 103: Historie-Text für Eltern-Aktionen

        def setzen(k, v):
            con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)",
                        (f"{k}_p{current_user.id}", v))

        def loeschen(k):
            con.execute("DELETE FROM einstellungen WHERE schluessel = ?", (f"{k}_p{current_user.id}",))

        if aktion in ("heute_farbe", "tag_farbe"):
            if request.form.get("standard"):
                loeschen(aktion)
                meldung = "Wieder wie der Standard."
            elif re.fullmatch(r"#[0-9a-fA-F]{6}", wert):
                setzen(aktion, wert)
                meldung = "Farbe gespeichert."
        elif aktion == "tag_hoehe" and wert in ("0", "160", "220", "280", "340", "420"):
            setzen("tag_hoehe", wert)
            meldung = "Höhe gespeichert."
        elif aktion == "tag_inhalt" and wert in ("auf", "zu"):
            setzen("tag_inhalt", wert)
            meldung = "Gespeichert."
        elif aktion == "zeitleiste":  # Schritt 87
            setzen("zl_an", "1" if request.form.get("an") else "0")
            for k in ("von", "bis", "px"):
                if request.form.get(k, "").isdigit():
                    setzen("zl_" + k, request.form.get(k))
            meldung = "Zeitleiste gespeichert."
        elif aktion == "meine_farbe" and re.fullmatch(r"#[0-9a-fA-F]{6}", wert):  # Schritt 89
            neu = wert.lower()
            # Nur die eigene Zeile (id = angemeldete Person) wird geändert
            con.execute("UPDATE personen SET farbe = ? WHERE id = ?", (neu, current_user.id))
            farb_log = (current_user.farbe, neu)
            # Hinweis, falls jemand anderes schon dieselbe Farbe hat
            gleiche = [z["name"] for z in con.execute(
                "SELECT name FROM personen WHERE coalesce(archiviert, 0) = 0 AND lower(farbe) = ? AND id != ?", (neu, current_user.id))]
            meldung = "Deine Farbe ist gespeichert."
            if gleiche:
                meldung += " Achtung: " + ", ".join(gleiche) + " hat dieselbe Farbe."
        elif aktion == "platzhalter" and (wert in PLATZHALTER_EMOJIS or wert == "zufall"):  # test003
            setzen("platzhalter", wert)
            meldung = "Platzhalter: " + ("🎲 jeden Tag ein anderes" if wert == "zufall" else wert)
        elif aktion == "anim_emoji" and wert in ("1", "0", "std"):  # Schritt 96
            if wert == "std":
                loeschen("anim_emoji")
                meldung = "Animierte Emojis wie der Standard."
            else:
                setzen("anim_emoji", wert)
                meldung = "Animierte Emojis " + ("an." if wert == "1" else "aus.")
        elif aktion == "timeout" and wert.isdigit() and 30 <= int(wert) <= 120:  # Schritt 113
            setzen("timeout", wert)
            meldung = f"Du wirst jetzt nach {wert} Sekunden ohne Bedienung abgemeldet."
        elif aktion == "kalender_bild" and current_user.ist_eltern:  # Schritt 103
            pfad = FOTO_DIR / "kalender_bild.png"
            if request.form.get("bild_weg"):
                pfad.unlink(missing_ok=True)
                con.execute("DELETE FROM einstellungen WHERE schluessel = 'kalender_bild'")
                meldung, eltern_log = "Bild entfernt, oben steht wieder 🏠.", "hat das Kalender-Bild entfernt"
            else:
                datei = request.files.get("bild")
                if datei and datei.filename:
                    try:
                        from PIL import Image, ImageOps
                        img = ImageOps.exif_transpose(Image.open(datei.stream)).convert("RGBA")
                        img.thumbnail((256, 256))  # Seitenverhältnis bleibt, Transparenz auch
                        FOTO_DIR.mkdir(parents=True, exist_ok=True)
                        img.save(pfad, "PNG")
                        con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('kalender_bild', ?)",
                                    (datetime.now().strftime("%Y%m%d%H%M%S"),))
                        meldung, eltern_log = "Kalender-Bild gespeichert.", "hat das Kalender-Bild geändert"
                    except Exception:
                        meldung = "Das Bild konnte nicht gelesen werden. Bitte JPG oder PNG verwenden."
        elif aktion == "hintergrund" and current_user.ist_eltern:  # Schritt 125: Hintergrund
            pfad = FOTO_DIR / "hintergrund.jpg"
            if request.form.get("standard"):
                for k in ("hg_farbe", "hg_bild", "hg_schleier"):
                    con.execute("DELETE FROM einstellungen WHERE schluessel = ?", (k,))
                pfad.unlink(missing_ok=True)
                meldung, eltern_log = "Hintergrund wieder wie am Anfang.", "hat den Hintergrund zurückgesetzt"
            else:
                def merken(k, v):
                    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", (k, v))
                if re.fullmatch(r"#[0-9a-fA-F]{6}", wert):
                    merken("hg_farbe", wert)
                try:
                    merken("hg_schleier", str(min(85, max(0, int(request.form.get("schleier", "40"))))))
                except ValueError:
                    pass
                if request.form.get("bild_weg"):
                    pfad.unlink(missing_ok=True)
                    con.execute("DELETE FROM einstellungen WHERE schluessel = 'hg_bild'")
                datei = request.files.get("bild")
                if datei and datei.filename:
                    try:
                        from PIL import Image, ImageOps
                        img = ImageOps.exif_transpose(Image.open(datei.stream)).convert("RGB")
                        img.thumbnail((1920, 1920))  # groß genug für den Bildschirm, klein genug für den Pi
                        FOTO_DIR.mkdir(parents=True, exist_ok=True)
                        img.save(pfad, "JPEG", quality=85)
                        merken("hg_bild", datetime.now().strftime("%Y%m%d%H%M%S"))
                    except Exception:
                        meldung = "Das Foto konnte nicht gelesen werden. Bitte JPG oder PNG verwenden."
                meldung = meldung or "Hintergrund gespeichert."
                eltern_log = "hat den Hintergrund geändert"
        elif aktion == "leiste_farbe" and current_user.ist_eltern:  # Schritt 107: Farbe der Leiste
            if request.form.get("standard"):
                con.execute("DELETE FROM einstellungen WHERE schluessel = 'leiste_farbe'")
                meldung, eltern_log = "Leiste wieder in Standard-Blau.", "hat die Farbe der Leiste zurückgesetzt"
            elif re.fullmatch(r"#[0-9a-fA-F]{6}", wert):
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('leiste_farbe', ?)", (wert,))
                meldung, eltern_log = "Farbe der Leiste gespeichert.", "hat die Farbe der Leiste geändert"
        elif aktion == "kopfbild_stil" and current_user.ist_eltern:  # Schritt 106: Form und Größe
            form = "eckig" if request.form.get("form") == "eckig" else "rund"
            try:
                groesse = min(90, max(24, int(request.form.get("groesse", "38"))))
            except ValueError:
                groesse = 38
            con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('kopfbild_form', ?)", (form,))
            con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('kopfbild_groesse', ?)", (str(groesse),))
            meldung, eltern_log = "Form und Größe gespeichert.", "hat Form/Größe des Kalender-Bildes geändert"
        elif aktion == "darstellung" and current_user.ist_eltern:  # Schritt 103 (vorher eigene Seite)
            alle = request.form.get("alle")
            for k, _, _ in EMOJI_BEREICHE:
                w = alle if alle in EMOJI_STUFEN else request.form.get(k)
                if w in EMOJI_STUFEN:
                    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)",
                                ("emodus_" + k, w))
            su = request.form.get("schoner_uhr")  # Schritt 112: Uhr im Bildschirmschoner (test003: + flip)
            bdt = request.form.get("schoner_bild_des_tages")  # test003: Bild des Tages im Schoner
            if request.form.get("schoner_quellen_formular"):   # test003: Quellen frei kombinierbar
                gewaehlt = [q for q in request.form.getlist("schoner_quelle")
                            if q in ("eigene", "bdt", "landschaft", "blumen", "tiere", "weltraum")] or ["eigene"]
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('schoner_quellen', ?)",
                            (",".join(gewaehlt),))
                bdt = ("mit" if "eigene" in gewaehlt else "nur") if "bdt" in gewaehlt else "aus"   # für die FamilyOS-App
            if bdt in ("aus", "mit", "nur"):
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('schoner_bild_des_tages', ?)", (bdt,))
            if su in ("digital", "analog", "flip"):
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('schoner_uhr', ?)", (su,))
            if request.form.get("schoner_bewegung") in ("aus", "leicht", "deutlich") and current_user.ist_eltern:   # test003
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('schoner_bewegung', ?)", (request.form.get("schoner_bewegung"),))
            if request.form.get("anmelde_animation") in ("gleiten", "solitaer", "trichter") and current_user.ist_eltern:   # test003
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('anmelde_animation', ?)", (request.form.get("anmelde_animation"),))
            if request.form.get("cd_schrift") in ("auto", "schwarz", "weiss", "regenbogen") and current_user.ist_eltern:   # test003
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('cd_schrift', ?)", (request.form.get("cd_schrift"),))
            if request.form.get("schoner_band_bild") in ("emoji", "foto"):   # test003: Laufband mit Emoji oder Profilfoto
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('schoner_band_bild', ?)",
                            (request.form.get("schoner_band_bild"),))
            wk = request.form.get("wackeln")  # Schritt 124: Stärke des Nachwippens
            if wk in ("0", "1", "2", "3", "4"):
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('wackeln', ?)", (wk,))
            for k, _, _ in WACKEL_SCHALTER:  # Schritt 196: Häkchen gesetzt = Animation an
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)",
                            ("wackel_an_" + k, "1" if request.form.get("wk_" + k) else "0"))
            meldung, eltern_log = "Darstellung gespeichert.", "hat die Darstellung geändert"
        elif aktion == "gb_kachel" and current_user.ist_eltern:  # Schritt 197: Geburtstags-Kachel
            f, t = request.form.get("gb_foto"), request.form.get("gb_torte")
            if f in dict(GB_FOTO_STUFEN):
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('gb_foto', ?)", (f,))
            if t in dict(GB_TORTE_STUFEN):
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('gb_torte', ?)", (t,))
            meldung, eltern_log = "Geburtstags-Kachel gespeichert.", "hat die Geburtstags-Kachel geändert"
        elif aktion == "kachel_groesse":  # Schritt 137: Größe der Kacheln unten
            if wert.isdigit() and int(wert) in dict(KACHEL_GROESSEN):
                setzen("kachel_groesse", wert)
                meldung = "Größe der Kacheln gespeichert."
        elif aktion == "heute_rahmen" and wert in HEUTE_RAHMEN:  # Schritt 143
            setzen("heute_rahmen", wert)
            meldung = "Rahmen für heute: " + HEUTE_RAHMEN[wert] + "."
        elif aktion == "alte_grau" and wert in ("1", "0"):  # Schritt 143
            setzen("alte_grau", wert)
            meldung = "Vergangene Tage " + ("werden grau." if wert == "1" else "bleiben farbig.")
        elif aktion == "wetter_ort" and current_user.ist_eltern:  # Schritt 154: Ort für das Wetter
            treffer = wetter_ort_suchen(request.form.get("ort", ""))
            if treffer:
                for k, v in zip(("wetter_ort", "wetter_lat", "wetter_lon"), treffer):
                    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", (k, str(v)))
                _WETTER_CACHE["daten"] = None  # neu laden
                meldung, eltern_log = "Wetter für " + treffer[0] + ".", "hat den Wetter-Ort geändert"
            else:
                meldung = "Diesen Ort habe ich nicht gefunden. Bitte anders schreiben (z. B. mit PLZ oder Stadtname)."
        elif aktion == "zurueck_start" and wert in ("0", "30", "60", "120", "300"):  # Schritt 159
            setzen("zurueck_start", wert)
            meldung = "Zurück zur Startseite: " + {"0": "aus", "30": "nach 30 Sekunden", "60": "nach 1 Minute",
                                                   "120": "nach 2 Minuten", "300": "nach 5 Minuten"}[wert] + "."
        elif aktion == "mitnehmen_an" and wert in ("1", "0"):  # Schritt 160
            setzen("mitnehmen_an", wert)
            meldung = "„Heute mitnehmen“ wird " + ("angezeigt." if wert == "1" else "ausgeblendet.")
        elif aktion == "feier" and wert in FEIER_STUFEN:  # Schritt 161: Stärke
            setzen("feier_stufe", wert)
            meldung = "Feier beim Abhaken: " + FEIER_STUFEN[wert] + "."
        elif aktion == "feier_art" and wert in FEIER_ARTEN:  # Schritt 161: Konfetti / Feuerwerk / Zufall
            setzen("feier_art", wert)
            meldung = "Feier-Art: " + FEIER_ARTEN[wert] + "."
        elif aktion == "nachtmodus" and current_user.ist_eltern:  # Schritt 168
            import re as _re
            werte = {"nacht_an": "1" if request.form.get("an") else "0",
                     "nacht_modus": "aus" if request.form.get("modus") == "aus" else "dimmen"}
            for k in ("von", "bis"):
                v = request.form.get(k, "")
                if _re.fullmatch(r"[0-2][0-9]:[0-5][0-9]", v):
                    werte["nacht_" + k] = v
            if request.form.get("aus_min") in ("1", "5", "10", "15", "30", "60"):
                werte["nacht_aus_min"] = request.form.get("aus_min")
            for k, v in werte.items():
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", (k, v))
            meldung, eltern_log = "Nachtmodus gespeichert.", "hat den Nachtmodus geändert"
        elif aktion == "menue_lage" and wert in ("links", "rechts", "unten", "feld_links", "feld_rechts", "oben"):  # Schritt 174 (test003: + rechts/unten/Feld)
            setzen("menue_lage", wert)
            meldung = "Menü " + {"links": "links als Leiste.", "rechts": "rechts als Leiste.", "unten": "unten als Leiste.",
                                 "feld_links": "als Feld unten links.", "feld_rechts": "als Feld unten rechts."}.get(wert, "oben in der Leiste.")
        elif aktion == "wochen_ansicht" and wert in ("waagerecht", "senkrecht"):  # Schritt 180
            setzen("wochen_ansicht", wert)
            if current_user.ist_eltern:  # Schritt 181: Eltern-Wahl gilt auch für den Kiosk
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", ("wochen_ansicht", wert))
            meldung = "Wochenansicht: " + ("Tage nebeneinander." if wert == "waagerecht" else "Tage untereinander, jede Person eine Spalte.")
        elif aktion == "sk_hoehe" and wert in ("auto", "klein", "mittel", "gross"):  # Schritt 180
            setzen("sk_hoehe", wert)
            if current_user.ist_eltern:  # Schritt 181: Eltern-Wahl gilt auch für den Kiosk
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", ("sk_hoehe", wert))
            meldung = "Zeilenhöhe gespeichert."
        elif aktion in ("sk_sicht", "sk_breite") and wert in ("auto", "40", "55", "70", "85", "voll", "90", "75", "60"):  # Schritt 181
            setzen(aktion, wert)
            if current_user.ist_eltern:  # Schritt 181: Eltern-Wahl gilt auch für den Kiosk
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", (aktion, wert))
            meldung = "Größe der Ansicht gespeichert."
        elif aktion == "essen_form" and wert in ("kreis", "eckig"):  # Schritt 184
            setzen("essen_form", wert)
            if current_user.ist_eltern:  # Eltern-Wahl gilt auch für den Kiosk
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", ("essen_form", wert))
            meldung = "Form des Essen-Symbols gespeichert."
        elif (aktion == "heute_fuellung" and wert in ("aus", "leicht", "kraeftig")) or (aktion == "pers_farbig" and wert in ("0", "1")):  # Schritt 190
            setzen(aktion, wert)
            if current_user.ist_eltern:  # Eltern-Wahl gilt auch für den Kiosk
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", (aktion, wert))
            meldung = "Farben gespeichert."
        elif aktion == "kiosk_ansicht" and wert in ("waagerecht", "senkrecht") and current_user.ist_eltern:  # Schritt 180
            con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('wochen_ansicht', ?)", (wert,))
            meldung = "Kiosk zeigt jetzt die Woche " + wert + "."
        elif aktion == "alles_standard":
            for k in PERS_SCHLUESSEL:
                loeschen(k)
            meldung = "Deine Ansicht ist wieder wie der Standard."
        con.commit()
        con.close()
        if farb_log and farb_log[0] != farb_log[1]:  # Schritt 89: Farbwechsel protokollieren
            protokoll("hat die eigene Farbe geändert", current_user.name, "Farbe", farb_log[0], farb_log[1])
        if eltern_log:  # Schritt 103
            protokoll(eltern_log, None, "Gestaltung")
        if meldung:
            flash(meldung)
        return redirect(url_for("meine_ansicht"))
    # Schritt 89: alle Personen mit Farbe für die Anzeige "Farben der anderen"
    con = db.verbindung()
    personen = con.execute("SELECT id, name, emoji, farbe FROM personen WHERE coalesce(archiviert, 0) = 0 ORDER BY id").fetchall()
    con.close()
    return render_template("meine_ansicht.html", personen=personen)



# ===== Schritt 83: Höhe "Angepasst" (0) und Auf-/Zuklappen =====
def _einstellung(schluessel):
    return K.lesen(schluessel)


def _tag_inhalt_std():
    return "zu" if _einstellung("tag_inhalt") == "zu" else "auf"


def tag_inhalt():
    """Bei "Angepasst": "auf" = alle Infos, "zu" = nur Titel."""
    p = _persoenlich("tag_inhalt")
    return p if p in ("auf", "zu") else _tag_inhalt_std()


app.jinja_env.globals.update(tag_inhalt=tag_inhalt, tag_inhalt_std=_tag_inhalt_std)



# ===== Schritt 84: Fotos und Countdown-Schalter für Geburtstage =====
def geb_spalten():
    """Neue Spalten bild und im_counter (nur einmal nötig)."""
    con = db.verbindung()
    vorhanden = [z[1] for z in con.execute("PRAGMA table_info(geburtstage)").fetchall()]
    for spalte, typ in (("bild", "TEXT"), ("im_counter", "INTEGER DEFAULT 1")):
        if spalte not in vorhanden:
            try:
                con.execute(f"ALTER TABLE geburtstage ADD COLUMN {spalte} {typ}")
            except Exception:
                pass
    con.commit()
    con.close()


alle_geburtstage(db.verbindung())  # stellt sicher, dass die Tabelle existiert
geb_spalten()


def geb_bild_und_counter(con, gid):
    """Speichert Schalter "im Countdown" und ggf. ein neues Foto bzw. entfernt es."""
    try:
        gid = int(gid)
    except (TypeError, ValueError):
        return
    con.execute("UPDATE geburtstage SET im_counter = ? WHERE id = ?",
                (1 if request.form.get("im_counter") else 0, gid))
    pfad = FOTO_DIR / f"geburtstag_{gid}.jpg"
    if request.form.get("bild_weg"):
        pfad.unlink(missing_ok=True)
        con.execute("UPDATE geburtstage SET bild = NULL WHERE id = ?", (gid,))
    datei = request.files.get("bild")
    if datei and datei.filename:
        try:
            from PIL import Image, ImageOps
            img = Image.open(datei.stream)
            img = ImageOps.exif_transpose(img).convert("RGB")
            img = ImageOps.fit(img, (300, 300))  # quadratisch, wie die Profilbilder
            FOTO_DIR.mkdir(parents=True, exist_ok=True)
            img.save(pfad, "JPEG", quality=85)
            con.execute("UPDATE geburtstage SET bild = ? WHERE id = ?",
                        (datetime.now().strftime("%Y%m%d%H%M%S"), gid))
        except Exception:
            flash("Das Foto konnte nicht gelesen werden. Bitte JPG oder PNG verwenden.")
    con.commit()


@app.route("/geburtstag-bild/<int:gid>")
def geburtstag_bild(gid):
    """Foto eines eigenen Geburtstags (auch für den Kiosk ohne Anmeldung)."""
    from flask import send_from_directory, abort
    pfad = FOTO_DIR / f"geburtstag_{gid}.jpg"
    if not pfad.exists():
        abort(404)
    return send_from_directory(FOTO_DIR, pfad.name, max_age=86400)



# ===== Schritt 85: Urlaube und "nächste Auszeit" in der Kopfzeile =====
def urlaub_tabelle():
    con = db.verbindung()
    con.execute("CREATE TABLE IF NOT EXISTS urlaube (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "titel TEXT NOT NULL, emoji TEXT, start TEXT NOT NULL, ende TEXT NOT NULL, "
                "im_counter INTEGER NOT NULL DEFAULT 1)")
    con.commit()
    con.close()


urlaub_tabelle()


def urlaube_alle(nur_kommende=False):
    """Urlaube ab einer Woche vor heute (bzw. nur laufende/kommende), sortiert nach Beginn."""
    from datetime import timedelta
    heute = date.today()
    grenze = heute if nur_kommende else heute - timedelta(days=7)
    con = db.verbindung()
    zeilen = con.execute("SELECT * FROM urlaube WHERE ende >= ? ORDER BY start", (grenze.isoformat(),)).fetchall()
    con.close()
    liste = []
    for z in zeilen:
        try:
            s, e = date.fromisoformat(z["start"]), date.fromisoformat(z["ende"])
        except ValueError:
            continue
        liste.append({"id": z["id"], "titel": z["titel"], "emoji": z["emoji"] or "🏝",
                      "start": z["start"], "ende": z["ende"], "start_d": s, "ende_d": e,
                      "dauer": (e - s).days + 1, "im_counter": z["im_counter"],
                      "personen": [int(x) for x in (z["personen"] or "").split(",") if x],
                      "farbe": z["farbe"] or "#ff8c42"})
    return liste


def urlaub_holen(uid):
    """Ein Urlaub zum Bearbeiten (über ?u=ID)."""
    for u in urlaube_alle():
        if str(u["id"]) == str(uid):
            return u
    return None


def naechste_auszeit():
    """Text für die blaue Leiste: laufende oder nächste Schulferien bzw. nächster Urlaub."""
    heute = date.today()
    kandidaten = []
    con = db.verbindung()
    land = K.ferienland(con=con)
    f = con.execute("SELECT name, start, ende FROM ferien WHERE land = ? AND art = 'ferien' AND ende >= ? "
                    "ORDER BY start LIMIT 1", (land, heute.isoformat())).fetchone()
    con.close()
    if f:
        kandidaten.append((ferien_emoji(f["name"]), f["name"], date.fromisoformat(f["start"][:10]), date.fromisoformat(f["ende"][:10]), None))
    for u in urlaube_alle(nur_kommende=True)[:1]:
        kandidaten.append((u["emoji"], u["titel"], u["start_d"], u["ende_d"], u["dauer"]))
    if not kandidaten:
        return ""
    emoji, name, s, e, dauer = min(kandidaten, key=lambda k: k[2])  # was zuerst beginnt
    if s <= heute:  # läuft gerade
        rest = (e - heute).days + 1
        return f"{emoji} {name}: " + ("letzter Tag" if rest == 1 else f"noch {rest} Tage")
    tage = (s - heute).days
    text = f"{emoji} {name} " + ("morgen" if tage == 1 else f"in {tage} Tagen")
    return text + (f" · {dauer} Tage" if dauer else "")


app.jinja_env.globals.update(urlaube_alle=urlaube_alle, urlaub_holen=urlaub_holen,
                             naechste_auszeit=naechste_auszeit)


@app.route("/urlaube", methods=["POST"])
@login_required
def urlaube_speichern():
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    aktion = request.form.get("aktion")
    uid = request.form.get("uid")
    con = db.verbindung()
    meldung, log = None, None
    if aktion in ("neu", "speichern"):
        titel = request.form.get("titel", "").strip()[:60]
        emoji = request.form.get("emoji", "").strip()[:8] or "🏝"
        try:
            s = date.fromisoformat(request.form.get("start", ""))
            e = date.fromisoformat(request.form.get("ende", ""))
            ok = bool(titel) and e >= s
        except ValueError:
            ok = False
        if not ok:
            meldung = "Bitte Titel, Beginn und Ende angeben (Ende nicht vor Beginn)."
        else:
            im = 1 if request.form.get("im_counter") else 0
            pers = ",".join(x for x in request.form.getlist("personen") if x.isdigit())  # Schritt 86
            import re  # Schritt 86b: Farbe der Leiste
            farbe = request.form.get("farbe", "")
            farbe = farbe if re.fullmatch(r"#[0-9a-fA-F]{6}", farbe) else "#ff8c42"
            if aktion == "neu":
                con.execute("INSERT INTO urlaube (titel, emoji, start, ende, im_counter, personen, farbe) VALUES (?, ?, ?, ?, ?, ?, ?)",
                            (titel, emoji, s.isoformat(), e.isoformat(), im, pers, farbe))
                log = "hat einen Urlaub eingetragen"
            else:
                con.execute("UPDATE urlaube SET titel = ?, emoji = ?, start = ?, ende = ?, im_counter = ?, personen = ?, farbe = ? WHERE id = ?",
                            (titel, emoji, s.isoformat(), e.isoformat(), im, pers, farbe, uid))
                log = "hat einen Urlaub geändert"
            meldung = f"Urlaub „{titel}“ gespeichert ({(e - s).days + 1} Tage)."
            log = (log, titel)
    elif aktion == "loeschen":
        z = con.execute("SELECT titel FROM urlaube WHERE id = ?", (uid,)).fetchone()
        if z:
            con.execute("DELETE FROM urlaube WHERE id = ?", (uid,))
            log = ("hat einen Urlaub gelöscht", z["titel"])
            meldung = f"Urlaub „{z['titel']}“ gelöscht."
    con.commit()
    con.close()
    if log:
        protokoll(log[0], None, log[1])
    if meldung:
        flash(meldung)
    return redirect(url_for("urlaub_seite") + "#urlaub")  # Schritt 90



# ===== Schritt 86: Mitreisende bei Urlauben =====
def urlaub_spalte_personen():
    con = db.verbindung()
    if "personen" not in [z[1] for z in con.execute("PRAGMA table_info(urlaube)").fetchall()]:
        try:
            con.execute("ALTER TABLE urlaube ADD COLUMN personen TEXT")
        except Exception:
            pass
    con.commit()
    con.close()


urlaub_spalte_personen()


def alle_personen():
    """Alle Familienmitglieder mit Profilbild-Adresse (für Auswahl und Anzeige)."""
    con = db.verbindung()
    zeilen = con.execute("SELECT id, name, emoji, bild FROM personen WHERE coalesce(archiviert, 0) = 0 ORDER BY rolle, name").fetchall()
    con.close()
    return [{"id": z["id"], "name": z["name"], "emoji": z["emoji"] or "🙂",
             "bild": f"/bild/{z['id']}?v={z['bild']}" if z["bild"] else ""} for z in zeilen]


app.jinja_env.globals["alle_personen"] = alle_personen



# ===== Schritt 86b: Spalte für die Farbe eines Urlaubs =====
def urlaub_spalte_farbe():
    con = db.verbindung()
    if "farbe" not in [z[1] for z in con.execute("PRAGMA table_info(urlaube)").fetchall()]:
        try:
            con.execute("ALTER TABLE urlaube ADD COLUMN farbe TEXT")
        except Exception:
            pass
    con.commit()
    con.close()


urlaub_spalte_farbe()



# ===== Schritt 88: Fahrzeiten =====
def termine_spalte_fahrzeit():
    con = db.verbindung()
    if "fahrzeit" not in [z[1] for z in con.execute("PRAGMA table_info(termine)").fetchall()]:
        try:
            con.execute("ALTER TABLE termine ADD COLUMN fahrzeit INTEGER")
        except Exception:
            pass
    con.commit()
    con.close()


termine_spalte_fahrzeit()


def fahrzeit_aus_formular():
    """Fahrzeit in Minuten (10–120 in 5er-Schritten) oder None."""
    try:
        f = int(request.form.get("fahrzeit", ""))
    except ValueError:
        return None
    return f if f in range(10, 125, 5) else None



# ===== Schritt 90: eigene Seite für Urlaube =====
@app.route("/urlaub")
@login_required
def urlaub_seite():
    """Urlaube ansehen (alle), anlegen/bearbeiten (nur Eltern, Prüfung in /urlaube)."""
    return render_template("urlaub.html")



# ===== Schritt 96: Animierte Emojis (Noto Animated Emoji, Google, CC BY 4.0) =====
EMOJI_DIR = Path.home() / "familie" / "emoji"
EMOJI_QUELLE = "https://fonts.gstatic.com/s/e/notoemoji/latest/{}/512.webp"


def emoji_verkleinern(daten, kante=128):
    """Animiertes WebP auf kante x kante verkleinern (spart Platz und Rechenzeit am Kiosk)."""
    import io
    from PIL import Image, ImageSequence
    bild = Image.open(io.BytesIO(daten))
    bilder, dauer = [], []
    for f in ImageSequence.Iterator(bild):
        dauer.append(f.info.get("duration", 40))
        bilder.append(f.convert("RGBA").resize((kante, kante), Image.LANCZOS))
    aus = io.BytesIO()
    bilder[0].save(aus, "WEBP", save_all=True, append_images=bilder[1:],
                   duration=dauer, loop=0, quality=80, method=4)
    return aus.getvalue()


@app.route("/emoji/<code>.webp")
def emoji_bild(code):
    """Liefert ein animiertes Emoji aus dem Speicher; fehlt es, wird es einmal geladen."""
    import re
    import time
    import urllib.error
    import urllib.request
    from flask import send_from_directory, abort
    # nur gültige Codes wie 1f600 oder 1f468_200d_1f469 zulassen
    if not re.fullmatch(r"[0-9a-f]{2,6}(_[0-9a-f]{2,6}){0,9}", code):
        abort(404)
    EMOJI_DIR.mkdir(parents=True, exist_ok=True)
    pfad = EMOJI_DIR / f"{code}.webp"
    fehlt = EMOJI_DIR / f"{code}.fehlt"  # Merker: dazu gibt es keine Animation
    if not pfad.exists():
        if fehlt.exists() and time.time() - fehlt.stat().st_mtime < 7 * 86400:
            # erst nach einer Woche erneut versuchen; 20.11.2026: der Browser darf sich das „gibt es nicht“ einen Tag
            # merken (sonst fragt er auf jeder Seite Dutzende fehlende Animationen neu an)
            return "", 404, {"Cache-Control": "public, max-age=86400"}
        try:
            anfrage = urllib.request.Request(EMOJI_QUELLE.format(code),
                                             headers={"User-Agent": "Familienkalender"})
            with urllib.request.urlopen(anfrage, timeout=10) as r:
                daten = r.read()
        except urllib.error.HTTPError:
            fehlt.touch()  # keine Animation vorhanden -> normales Emoji bleibt
            abort(404)
        except Exception:
            abort(404)  # kein Internet: später nochmal versuchen
        try:
            daten = emoji_verkleinern(daten)
        except Exception:
            pass  # Verkleinern klappt nicht -> Original verwenden
        tmp = pfad.with_suffix(".tmp")
        tmp.write_bytes(daten)
        tmp.replace(pfad)  # erst fertig geschrieben, dann sichtbar
    return send_from_directory(EMOJI_DIR, pfad.name, max_age=30 * 86400)


@app.route("/emoji/still/<code>.webp")
def emoji_still(code):
    """test003 (17.11.): dasselbe Emoji als stehendes Bild (erstes Einzelbild) – für den ruhigen Kiosk."""
    import io
    import re
    from flask import send_from_directory, abort
    from PIL import Image
    if not re.fullmatch(r"[0-9a-f]{2,6}(_[0-9a-f]{2,6}){0,9}", code):
        abort(404)
    ordner = EMOJI_DIR / "still"
    ordner.mkdir(parents=True, exist_ok=True)
    pfad = ordner / f"{code}.webp"
    if not pfad.exists():
        quelle = EMOJI_DIR / f"{code}.webp"
        if not quelle.exists():
            emoji_bild(code)   # lädt das bewegte Emoji einmal (oder 404)
        try:
            bild = Image.open(quelle)
            bild.seek(0)
            aus = io.BytesIO()
            bild.convert("RGBA").save(aus, "WEBP", quality=85, method=4)
            tmp = pfad.with_suffix(".tmp")
            tmp.write_bytes(aus.getvalue())
            tmp.replace(pfad)
        except Exception:
            abort(404)
    return send_from_directory(ordner, pfad.name, max_age=30 * 86400)


def _einst_wert(schluessel):
    """Liest einen Wert aus der Tabelle einstellungen (oder None)."""
    return K.lesen(schluessel)


def anim_emoji_std():
    """Standard für Kiosk und alle ohne eigene Einstellung (ohne Eintrag: an)."""
    return (_einst_wert("anim_emoji") or "1") == "1"


def anim_emoji_pers():
    """Eigene Einstellung der angemeldeten Person: '1', '0' oder None (= Standard)."""
    if not current_user.is_authenticated:
        return None
    return _einst_wert(f"anim_emoji_p{current_user.id}")


app.jinja_env.globals.update(anim_emoji_std=anim_emoji_std, anim_emoji_pers=anim_emoji_pers)


@app.route("/einstellungen/emoji", methods=["POST"])
@login_required
def emoji_standard_speichern():
    """Eltern: Standard für Kiosk und alle ohne eigene Einstellung."""
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    wert = "1" if request.form.get("wert") == "1" else "0"
    con = db.verbindung()
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('anim_emoji', ?)", (wert,))
    con.commit()
    con.close()
    protokoll("hat animierte Emojis für den Kiosk " + ("eingeschaltet" if wert == "1" else "ausgeschaltet"),
              None, "Gestaltung")
    flash("Standard gespeichert: animierte Emojis " + ("an." if wert == "1" else "aus."))
    return redirect(url_for("meine_ansicht"))



# ===== Schritt 97: Darstellung der Emojis pro Bereich =====
# (Schlüssel, Name, Erklärung) - Reihenfolge = Reihenfolge auf der Seite
EMOJI_BEREICHE = [
    ("kopf", "Kopfzeile", "Name, Uhr, nächste Auszeit"),
    ("kreise", "Kreise oben", "Personen-Kreise ohne Foto (Wand/Anmeldung zeigen seit 30.11. ein Capibara)"),
    ("menue", "Menü", "Leiste oben und Krone"),
    ("woche", "Wochenansicht", "Tage, Termine, Aufgaben-Chips"),
    ("countdowns", "Countdowns", "Countdown- und Geburtstags-Kacheln, Countdown-Seite"),
    ("termine", "Termine", "Seite Termine"),
    ("aufgaben", "Aufgaben", "Seite Aufgaben"),
    ("urlaub", "Urlaub", "Seite Urlaub"),
    ("beloni", "Beloni & Podest", "Beloni, Punkte, Podest"),
    ("fenster", "Fenster", "Termin- und Aufgaben-Fenster, Hinweise"),
    ("einstellungen", "Einstellungen", "alle übrigen Seiten"),
]
EMOJI_STUFEN = ("bewegt", "normal", "aus")


# ⚠ HINWEIS (Neuordnung 7b, 26.11.2026): „emoji_modi“ wird beim Start ersetzt durch neu_funktionen (Kiosk: Emojis immer bewegt) (Emoji-Bewegung). Änderungen DORT machen.
def emoji_modi():
    """Stufe je Bereich aus der Datenbank (ohne Eintrag: bewegt)."""
    con = db.verbindung()
    werte = {z["schluessel"][7:]: z["wert"] for z in
             con.execute("SELECT schluessel, wert FROM einstellungen WHERE schluessel LIKE 'emodus\\_%' ESCAPE '\\'")}
    con.close()
    return {k: (werte.get(k) if werte.get(k) in EMOJI_STUFEN else "bewegt") for k, _, _ in EMOJI_BEREICHE}


# ⚠ HINWEIS (Neuordnung 7b, 26.11.2026): „anim_emoji_an“ wird beim Start ersetzt durch neu_funktionen (Kiosk: Emojis immer bewegt) (Emoji-Bewegung). Änderungen DORT machen.
def anim_emoji_an():
    """Persönlich: bewegte Emojis nur aus, wenn die Person sie für sich ausgeschaltet hat."""
    return anim_emoji_pers() != "0"


app.jinja_env.globals.update(emoji_modi=emoji_modi, anim_emoji_an=anim_emoji_an)


# 29.11.2026 (Papa: „ja“): alte Seite /einstellungen/darstellung entfernt – Emoji-Stufen speichert „Meine Gestaltung“ (/meine-ansicht).



# ===== Schritt 103: Bild des Familienkalenders (statt 🏠) =====
def kalender_bild():
    """Versionsstempel des Kalender-Bildes oder None (dann 🏠)."""
    v = _einst_wert("kalender_bild")
    return v if v and (FOTO_DIR / "kalender_bild.png").exists() else None


@app.route("/kopfbild")  # Schritt 105: "/kalender..." ist PIN-geschützt
def kalender_bild_datei():
    """Kalender-Bild für die blaue Leiste (auch für den Kiosk ohne Anmeldung)."""
    from flask import send_from_directory, abort
    # Schritt 144: angemeldete Person sieht oben ihr eigenes Foto
    p = request.args.get("p", "")
    if p and current_user.is_authenticated and p == str(current_user.id):
        eigen = FOTO_DIR / f"profil_{current_user.id}.jpg"
        if eigen.exists():
            return send_from_directory(FOTO_DIR, eigen.name, max_age=86400)
    if not (FOTO_DIR / "kalender_bild.png").exists():
        abort(404)
    return send_from_directory(FOTO_DIR, "kalender_bild.png", max_age=86400)


app.jinja_env.globals.update(kalender_bild=kalender_bild, emoji_bereiche=EMOJI_BEREICHE)



# ===== Schritt 106: Form und Größe des Kalender-Bildes =====
def kopfbild_stil():
    """{'form': 'rund'|'eckig', 'groesse': Pixel} - ohne Eintrag: rund, 38 px."""
    form = _einst_wert("kopfbild_form") or "rund"
    try:
        groesse = min(90, max(24, int(_einst_wert("kopfbild_groesse") or 38)))
    except ValueError:
        groesse = 38
    return {"form": form if form in ("rund", "eckig") else "rund", "groesse": groesse}


app.jinja_env.globals.update(kopfbild_stil=kopfbild_stil)



# ===== Schritt 107: Farbe der Leiste =====
def leiste_farbe():
    """Farbe der Leiste oben (ohne Eintrag: Standard-Blau)."""
    return _einst_wert("leiste_farbe") or "#4f8cff"


app.jinja_env.globals.update(leiste_farbe=leiste_farbe)



# ===== Schritt 112: Uhr im Bildschirmschoner =====
def schoner_uhr():
    """'digital' (Standard), 'analog' oder 'flip' (test003: Flip-Uhr aus FamilyOS)."""
    w = _einst_wert("schoner_uhr")
    return w if w in ("digital", "analog", "flip") else "digital"


def schoner_bdt():
    """test003: Bild des Tages im Schoner – 'aus', 'mit' (Standard, abwechselnd mit Familienfotos) oder 'nur'."""
    w = _einst_wert("schoner_bild_des_tages")
    return w if w in ("aus", "mit", "nur") else "mit"


app.jinja_env.globals.update(schoner_bdt=schoner_bdt)


app.jinja_env.globals.update(schoner_uhr=schoner_uhr)



# ===== Schritt 113: Zeit bis zur automatischen Abmeldung (pro Person) =====
def abmelde_zeit():
    """Sekunden ohne Bedienung bis zur Abmeldung (30-120, Standard 120)."""
    if current_user.is_authenticated:
        w = _einst_wert(f"timeout_p{current_user.id}")
        if w and w.isdigit() and 30 <= int(w) <= 120:
            return int(w)
    return 120


app.jinja_env.globals.update(abmelde_zeit=abmelde_zeit)



# ===== Schritt 115: Startzeit des Bildschirmschoners in Sekunden =====
def schoner_start_werte():
    """Mögliche Werte: 30 s bis 5 min (30-s-Schritte), dann 6 bis 60 min (Minuten-Schritte)."""
    return list(range(30, 125, 5))  # Schritt 116: 30-120 s in 5er-Schritten


def schoner_start_sek():
    """Gespeicherte Startzeit; ohne Eintrag aus den alten Minuten übernommen."""
    w = schoner_einstellungen()
    try:
        s = int(w.get("schoner_start") or int(w.get("schoner_minuten", 5)) * 60)
    except ValueError:
        s = 300
    s = min(120, max(30, int(round(s / 5.0)) * 5))  # alte Werte (z. B. 5 Minuten) passend begrenzen
    return s


app.jinja_env.globals.update(schoner_start_werte=schoner_start_werte, schoner_start_sek=schoner_start_sek)



# ===== Schritt 124: Stärke des Nachwippens bei den Animationen =====
WACKEL_STUFEN = [("kein", 0), ("leicht", 0.5), ("mittel", 1), ("stark", 1.7), ("sehr stark", 2.6)]


def wackel_stufe():
    """0 = kein ... 4 = sehr stark (Standard: 3 = stark)."""
    w = _einst_wert("wackeln")
    return int(w) if w in ("0", "1", "2", "3", "4") else 3


import shutil  # Schritt 198b: zum Aufheben/Wiederherstellen des Originals


# ===== Schritt 218: schnell eintragen (langer Druck auf einen Tag) =====
@app.route("/schnell/eintragen", methods=["POST"])
@login_required
def schnell_eintragen():
    """art = termin | aufgabe | geburtstag. Antwort als JSON; bei Erfolg zusätzlich eine Meldung für die Woche."""
    from flask import abort, jsonify
    f = request.form
    art = f.get("art", "")
    if not current_user.ist_eltern and not (art == "termin" and kind_termine_eigene()):   # test003: Kinder-Termine
        abort(403)
    titel = (f.get("titel") or "").strip()[:80]
    try:
        datum = date.fromisoformat((f.get("datum") or "")[:10])
    except ValueError:
        return jsonify({"ok": False, "fehler": "Bitte ein gültiges Datum wählen."})
    if not titel:
        return jsonify({"ok": False, "fehler": "Bitte einen Titel bzw. Namen eingeben."})
    notiz = (f.get("notiz") or "").strip()[:500]
    meldung, eintrag = "", None
    con = db.verbindung()
    try:
        if art == "termin":
            ganz = 1 if f.get("ganztaegig") else 0
            von, bis = ("00:00", "23:59") if ganz else ((f.get("von") or "00:00"), (f.get("bis") or "23:59"))
            try:
                start = datetime.fromisoformat(f"{datum.isoformat()}T{von}")
                ende = datetime.fromisoformat(f"{datum.isoformat()}T{bis}")
            except ValueError:
                return jsonify({"ok": False, "fehler": "Bitte gültige Uhrzeiten angeben."})
            if ende < start:
                return jsonify({"ok": False, "fehler": "Das Ende liegt vor dem Anfang."})
            e1 = erinnerung_minuten(f.get("erinnerung1"))
            e2 = erinnerung_minuten(f.get("erinnerung2"))   # 24.11.2026: wie beim Bearbeiten
            try:
                wicht = int(f.get("wichtigkeit") or 4)
            except ValueError:
                wicht = 4
            wicht = wicht if 1 <= wicht <= 6 else 4
            # test003 (18.11.): Serie direkt beim schnellen Eintragen (z. B. jede Woche Mo + Di)
            wdh = f.get("t_wdh", "")
            wdh = wdh if wdh in ("taeglich", "woechentlich", "zweiwoechentlich", "monatlich", "jaehrlich") else None
            wtage = ",".join(sorted({x for x in f.getlist("wochentage") if x in list("0123456")}))
            if wtage and not wdh:
                wdh = "woechentlich"
            if wdh not in ("woechentlich", "zweiwoechentlich"):
                wtage = ""
            wdh_bis = (f.get("wdh_bis") or "")[:10] or None
            try:
                if wdh_bis and date.fromisoformat(wdh_bis) < datum:
                    return jsonify({"ok": False, "fehler": "„Wiederholen bis“ liegt vor dem ersten Termin."})
            except ValueError:
                wdh_bis = None
            if not wdh:
                wdh_bis = None
            fehler = termin_zeit_pruefen(start, ganz, None, e1, e2)
            if fehler:
                return jsonify({"ok": False, "fehler": fehler})
            # test003: mehrere Personen möglich (wie FamilyOS: erste Person am Termin, alle in termin_personen)
            wahl = f.getlist("personen") or [f.get("person_id") or ""]
            pids = [] if "familie" in wahl or "" in wahl else sorted({int(x) for x in wahl if x.isdigit()})
            if not current_user.ist_eltern:   # test003: Kinder tragen nur für sich selbst ein
                pids = [current_user.id]
            cur = con.execute("INSERT INTO termine (titel, beschreibung, person_id, start, ende, ganztaegig, wichtigkeit, "
                              "erinnerung1_min, erinnerung2_min, erstellt_von) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                              (titel, notiz, pids[0] if pids else None, start.isoformat(timespec="minutes"),
                               ende.isoformat(timespec="minutes"), ganz, wicht, e1, e2, current_user.id))
            if fahrzeit_aus_formular():   # 24.11.2026: Hinfahrt wie beim Bearbeiten
                con.execute("UPDATE termine SET fahrzeit = ? WHERE id = ?", (fahrzeit_aus_formular(), cur.lastrowid))
            if len(pids) > 1:
                con.executemany("INSERT INTO termin_personen VALUES (?, ?)", [(cur.lastrowid, p) for p in pids])
            if (f.get("ort") or "").strip():   # test003: Adresse
                con.execute("UPDATE termine SET ort = ? WHERE id = ?", (f.get("ort").strip()[:200], cur.lastrowid))
            if wdh:
                con.execute("UPDATE termine SET wiederholung = ?, wochentage = ?, wiederholung_bis = ?, ferien_pausieren = ? WHERE id = ?",
                            (wdh, wtage or None, wdh_bis, 1 if f.get("ferien_pausieren") else 0, cur.lastrowid))
            meldung = ("🔁 Serientermin gespeichert." if wdh else "📅 Termin gespeichert.") + (f" ({len(pids)} Personen)" if len(pids) > 1 else "")
            eintrag = ("hat Termin eingefügt", ", ".join(person_name(p) for p in pids) or None, titel)
        elif art == "aufgabe":
            # test003: mehrere Personen möglich – jede bekommt ihre eigene Aufgabe (jeder hakt selbst ab)
            wahl = f.getlist("personen") or [f.get("person_id") or ""]
            frei = "frei" in wahl   # Schritt 239: Aufgabe ohne feste Person
            pids = sorted({int(x) for x in wahl if x.isdigit()})
            if not frei and not pids:
                return jsonify({"ok": False, "fehler": "Bitte auswählen, für wen die Aufgabe ist."})
            try:
                punkte = max(0, min(100, int(f.get("punkte") or 0)))
            except ValueError:
                punkte = 0
            wdh = f.get("wiederholung", "")
            wdh = wdh if wdh in ("taeglich", "werktags", "woechentlich", "monatlich") else None
            for ziel in ([None] if frei else pids):
                con.execute("INSERT INTO aufgaben (titel, beschreibung, person_id, faellig, uhrzeit, punkte, erstellt_am, erstellt_von, wiederholung, frei) "
                            "VALUES (?, ?, ?, ?, ?, ?, datetime('now','localtime'), ?, ?, ?)",
                            (titel, notiz, ziel, datum.isoformat(), (f.get("uhrzeit") or None),
                             punkte, current_user.id, wdh, 1 if frei else 0))
            meldung = "🆓 Freie Aufgabe gespeichert." if frei else (
                f"📝 Aufgabe für {len(pids)} Personen gespeichert." if len(pids) > 1 else "📝 Aufgabe gespeichert.")
            eintrag = ("hat Aufgabe eingefügt", "frei für alle" if frei else ", ".join(person_name(p) for p in pids), titel)
        elif art == "geburtstag":
            emoji = (f.get("emoji") or "").strip()[:8] or "🎂"
            jahr = None if f.get("ohne_jahr") else datum.year
            gid = con.execute("INSERT INTO geburtstage (name, emoji, monat, tag, jahr, erinnerung1_tage, erinnerung2_tage, im_counter) "
                              "VALUES (?, ?, ?, ?, ?, 7, 0, 1)", (titel[:60], emoji, datum.month, datum.day, jahr)).lastrowid
            # Schritt 222: Foto direkt mitgeschickt? -> quadratisch speichern wie auf der Geburtstage-Seite
            datei = request.files.get("bild")
            if datei and datei.filename and _quadrat_foto(datei, FOTO_DIR / f"geburtstag_{gid}.jpg"):
                con.execute("UPDATE geburtstage SET bild = ? WHERE id = ?", (datetime.now().strftime("%Y%m%d%H%M%S"), gid))
            meldung, eintrag = f"🎂 Geburtstag von {titel} gespeichert.", ("hat einen Geburtstag eingetragen", None, titel)
        else:
            return jsonify({"ok": False, "fehler": "Unbekannte Art."})
        con.commit()
    finally:
        con.close()
    protokoll(*eintrag)  # erst nach dem Speichern (sonst ist die Datenbank kurz gesperrt)
    flash(meldung)
    return jsonify({"ok": True})


# ===== Schritt 216: Turbo-Modus =====
def turbo_an():
    """True, wenn Eltern den Turbo-Modus eingeschaltet haben (gilt für alle Geräte)."""
    try:
        return _einst_wert("turbo") == "1"
    except Exception:
        return False


app.jinja_env.globals.update(turbo_an=turbo_an)


@app.route("/turbo", methods=["POST"])
@login_required
def turbo_umschalten():
    """Turbo an/aus (nur Eltern); danach zurück zur Seite, von der man kam."""
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    # 03.12.2026: Wunsch-Zustand mitgeschickt (an=1/0) → ein versehentlicher zweiter Tipp schaltet nicht zurück
    neu = request.form.get("an") if request.form.get("an") in ("0", "1") else ("0" if turbo_an() else "1")
    if neu == ("1" if turbo_an() else "0"):
        return redirect(url_for("woche")) if not request.headers.get("X-Turbo") else ("", 204)
    con = db.verbindung()
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('turbo', ?)", (neu,))
    con.commit()
    con.close()
    protokoll("hat den Turbo-Modus " + ("eingeschaltet" if neu == "1" else "ausgeschaltet"), None, "Darstellung")
    zurueck = request.referrer or url_for("woche")
    return redirect(zurueck if zurueck.startswith(request.host_url) else url_for("woche"))


# ===== Schritt 207: Essen verlegen oder löschen (aus der Wochenansicht) =====
@app.route("/essen/tag", methods=["POST"])
@login_required
def essen_tag():
    """aktion=verlegen (von -> nach, bei belegtem Ziel wird getauscht) oder aktion=weg (von)."""
    from flask import abort, jsonify
    if not current_user.ist_eltern:
        abort(403)
    aktion = request.form.get("aktion", "")
    try:
        von = date.fromisoformat(request.form.get("von", "")[:10]).isoformat()
        nach = date.fromisoformat(request.form.get("nach", "")[:10]).isoformat() if aktion == "verlegen" else None
    except ValueError:
        return jsonify({"ok": False, "fehler": "Datum ungültig"}), 400
    con = db.verbindung()
    alt = con.execute("SELECT datum, rezept_id, text FROM essen_plan WHERE datum = ?", (von,)).fetchone()
    if not alt:
        con.close()
        return jsonify({"ok": False, "fehler": "Kein Essen an diesem Tag"}), 404
    notiz = None
    if aktion == "weg":
        con.execute("DELETE FROM essen_plan WHERE datum = ?", (von,))
        notiz = ("hat ein Essen gelöscht", von)
    elif aktion == "verlegen" and nach != von:
        ziel = con.execute("SELECT datum, rezept_id, text FROM essen_plan WHERE datum = ?", (nach,)).fetchone()
        con.execute("DELETE FROM essen_plan WHERE datum IN (?, ?)", (von, nach))
        con.execute("INSERT INTO essen_plan (datum, rezept_id, text) VALUES (?, ?, ?)", (nach, alt["rezept_id"], alt["text"]))
        if ziel:  # Ziel war belegt -> tauschen
            con.execute("INSERT INTO essen_plan (datum, rezept_id, text) VALUES (?, ?, ?)", (von, ziel["rezept_id"], ziel["text"]))
        notiz = ("hat ein Essen verlegt", f"{von} -> {nach}" + (" (getauscht)" if ziel else ""))
    con.commit()
    con.close()
    if notiz:  # Schritt 207b: erst nach dem Speichern ins Protokoll
        protokoll(notiz[0], None, notiz[1])
    return jsonify({"ok": True})


# ===== Schritt 201: Handy-Oberfläche =====
def ist_handy():
    """Handy oder kleines Tablet? (der Kiosk und PCs nicht)"""
    ua = request.headers.get("User-Agent") or ""
    return any(x in ua for x in ("iPhone", "iPod", "Android", "Mobile"))


def handy_umleiten():
    """Auf dem Handy zur Handy-Ansicht - außer man hat bewusst die große Ansicht gewählt."""
    try:
        return ist_handy() and not session.get("gross")
    except Exception:
        return False


app.jinja_env.globals.update(ist_handy=ist_handy)


@app.route("/handy")
@login_required
def handy():
    from datetime import timedelta
    session.pop("gross", None)  # wer hier ist, möchte wieder die Handy-Ansicht
    from flask import get_flashed_messages
    get_flashed_messages()  # Meldungen der kleinen Aktionen hier nicht für später aufheben
    request.environ["handy_daten"] = True
    tage = woche()["tage"]  # gleiche Daten wie die große Wochenansicht (inkl. Wiederholungen, Abos)
    heute_d = date.today()
    heute = next((t for t in tage if t["datum"] == heute_d), None)
    morgen = next((t for t in tage if t["datum"] == heute_d + timedelta(days=1)), None)
    aufgaben = heute["aufgaben"] if heute else []
    offen = sum(1 for gr in aufgaben for x in gr["aufgaben"] if not x["erledigt"] and not x["virtuell"])
    # Einkaufsliste
    con = db.verbindung()
    ek = [{**dict(z), "anzeige": _ek_anzeige(z)} for z in con.execute("SELECT * FROM einkauf ORDER BY id").fetchall()]
    bild = con.execute("SELECT bild FROM personen WHERE id = ?", (current_user.id,)).fetchone()
    con.close()
    # Mittagessen der nächsten 7 Tage
    wt = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
    karte = essen_karte(heute_d, heute_d + timedelta(days=6))
    essen = []
    for i in range(7):
        d = heute_d + timedelta(days=i)
        e = karte.get(d.isoformat())
        if e:
            essen.append({**e, "heute": i == 0,
                          "tag": "Heute" if i == 0 else ("Morgen" if i == 1 else f"{wt[d.weekday()]} {d.strftime('%d.%m.')}")})
    # die nächsten Countdowns (ohne "seit")
    try:
        cds = [c for c in countdown_ansicht_liste() if c["richtung"] != "seit"][:6]
    except Exception:
        cds = []
    namen = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
    # Schritt 220: die nächsten 7 Tage, Essen für alle 7 Tage (auch leere), Rezepte und Personen zum Bearbeiten
    woche7 = [t for t in tage if heute_d <= t["datum"] < heute_d + timedelta(days=7)]
    essen7 = []
    for i in range(7):
        d = heute_d + timedelta(days=i)
        e = karte.get(d.isoformat()) or {}
        essen7.append({**e, "iso": d.isoformat(),
                       "tag": "Heute" if i == 0 else ("Morgen" if i == 1 else f"{wt[d.weekday()]} {d.strftime('%d.%m.')}")})
    con = db.verbindung()
    try:
        rezepte = [dict(r) for r in con.execute("SELECT id, titel, emoji FROM rezepte ORDER BY titel").fetchall()]
    except Exception:
        rezepte = []
    con.close()
    return render_template("handy.html", heute=heute, morgen=morgen, aufgaben=aufgaben, offen=offen,
                           woche7=woche7, essen7=essen7, rezepte=rezepte, personen=alle_personen(), gebs=handy_geburtstage(),
                           ek_offen=[z for z in ek if not z["erledigt"]], ek_erledigt=[z for z in ek if z["erledigt"]],
                           essen=essen, countdowns=cds, farbe=leiste_farbe(),
                           heute_text=f"{namen[heute_d.weekday()]}, {heute_d.strftime('%d.%m.%Y')}",
                           ich_bild=f"/bild/{current_user.id}?v={bild['bild']}" if bild and bild["bild"] else "")


@app.route("/handy/gross")
@login_required
def handy_gross():
    """Bewusst zur großen Ansicht wechseln (bleibt so, bis man wieder 📱 tippt)."""
    session["gross"] = 1
    return redirect(url_for("woche"))


@app.route("/manifest.json")
def handy_manifest():
    """Beschreibung für "Zum Startbildschirm hinzufügen" (Name, Symbol, Vollbild)."""
    from flask import jsonify
    farbe = leiste_farbe()
    antwort = jsonify({
        "name": "Familienkalender", "short_name": "Familie", "lang": "de",
        "start_url": "/handy", "scope": "/", "display": "standalone",
        "background_color": "#eef1f7", "theme_color": farbe,
        "icons": [{"src": f"/handy-icon.png?g={g}", "sizes": f"{g}x{g}", "type": "image/png", "purpose": "any"}
                  for g in (192, 512)]})
    antwort.headers["Content-Type"] = "application/manifest+json"
    return antwort


@app.route("/handy-icon.png")
def handy_icon():
    """App-Symbol: Kalender-Bild (oder 🏠) auf der Farbe der Leiste."""
    import io
    from flask import send_file
    from PIL import Image
    try:
        g = int(request.args.get("g", "192"))
    except ValueError:
        g = 192
    g = g if g in (180, 192, 512) else 192
    farbe = leiste_farbe().lstrip("#")
    try:
        rgb = tuple(int(farbe[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        rgb = (79, 140, 255)
    bild = Image.new("RGB", (g, g), rgb)
    quelle = FOTO_DIR / "kalender_bild.png" if kalender_bild() else EMOJI_DIR / "1f3e0.webp"
    try:
        motiv = Image.open(quelle).convert("RGBA")  # bei bewegten Emojis das erste Bild
        gr = int(g * (0.72 if quelle.name == "kalender_bild.png" else 0.6))
        motiv.thumbnail((gr, gr))
        bild.paste(motiv, ((g - motiv.width) // 2, (g - motiv.height) // 2), motiv)
    except Exception:
        pass
    puffer = io.BytesIO()
    bild.save(puffer, "PNG")
    puffer.seek(0)
    return send_file(puffer, mimetype="image/png", max_age=3600)


# ===== Schritt 198: Fotos des Bildschirmschoners bearbeiten =====
def foto_bearbeitet(fid):
    """True, wenn zu diesem Foto ein aufgehobenes Original existiert."""
    return (FOTO_DIR / f"diashow_{fid}_o.jpg").exists()


app.jinja_env.globals.update(foto_bearbeitet=foto_bearbeitet)


def _diashow_vorschau_neu(fid):
    """Kleines Vorschaubild aus dem aktuellen Foto neu erzeugen."""
    from PIL import Image
    img = Image.open(FOTO_DIR / f"diashow_{fid}.jpg")
    img.thumbnail((320, 320))
    img.save(FOTO_DIR / f"diashow_{fid}_t.jpg", "JPEG", quality=80)


@app.route("/diashow/<int:fid>_o.jpg")
def diashow_original(fid):
    """Aufgehobenes Original (Ausgangspunkt für jede weitere Bearbeitung)."""
    from flask import send_from_directory, abort
    pfad = FOTO_DIR / f"diashow_{fid}_o.jpg"
    if not fotos_erlaubt():   # P1 (30.11.2026)
        abort(403)
    if not pfad.exists():
        abort(404)
    return send_from_directory(FOTO_DIR, pfad.name, max_age=0)


@app.route("/fotos/<int:fid>/bearbeiten", methods=["POST"])
@login_required
def foto_bearbeiten(fid):
    """Bearbeitetes Foto (fertig gerendert im Browser, 1920 x 1080) speichern."""
    from flask import abort, jsonify
    from PIL import Image
    if not current_user.ist_eltern:
        abort(403)
    pfad, orig = FOTO_DIR / f"diashow_{fid}.jpg", FOTO_DIR / f"diashow_{fid}_o.jpg"
    datei = request.files.get("bild")
    if not pfad.exists() or not datei:
        abort(404)
    try:
        img = Image.open(datei.stream).convert("RGB")
    except Exception:
        return jsonify({"ok": False}), 400
    if not orig.exists():
        shutil.copy(pfad, orig)  # Original nur beim ersten Mal aufheben
    img.thumbnail((1920, 1080))
    img.save(pfad, "JPEG", quality=88)
    _diashow_vorschau_neu(fid)
    protokoll("hat ein Foto bearbeitet", None, "Diashow-Foto " + str(fid))
    return jsonify({"ok": True})


@app.route("/fotos/<int:fid>/original", methods=["POST"])
@login_required
def foto_original(fid):
    """Bearbeitung verwerfen: das aufgehobene Original wird wieder das Foto."""
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    orig = FOTO_DIR / f"diashow_{fid}_o.jpg"
    if orig.exists():
        shutil.move(orig, FOTO_DIR / f"diashow_{fid}.jpg")
        _diashow_vorschau_neu(fid)
        flash("Original wiederhergestellt.")
    return redirect(url_for("fotos"))


# ===== Schritt 197: Geburtstags-Kachel (Foto und Torte) =====
GB_FOTO_STUFEN = [("aus", "🚫 kein Foto"), ("klein", "klein"), ("mittel", "mittel"), ("gross", "groß"),
                  ("voll", "🖼 füllt die Kachel")]
GB_TORTE_STUFEN = [("neben", "neben dem Foto"), ("unter", "unter dem Foto"), ("aus", "🚫 keine Torte")]


def gb_kachel_stil():
    """{'foto': aus/klein/mittel/gross/voll, 'torte': neben/unter/aus} - Standard: mittel + neben."""
    f, t = _einst_wert("gb_foto"), _einst_wert("gb_torte")
    return {"foto": f if f in dict(GB_FOTO_STUFEN) else "mittel",
            "torte": t if t in dict(GB_TORTE_STUFEN) else "neben"}


app.jinja_env.globals.update(gb_kachel_stil=gb_kachel_stil, gb_foto_stufen=GB_FOTO_STUFEN,
                             gb_torte_stufen=GB_TORTE_STUFEN)


# ===== Schritt 196: Wackel-Animationen einzeln ein-/ausschaltbar =====
WACKEL_SCHALTER = [  # (Schlüssel, Name, Erklärung)
    ("anmelden", "🤔 Anmelden", "Fragezeichen-Kreis wackelt, Zeigefinger hüpft"),
    ("geburtstag", "🎂 Geburtstag", "Torte und Luftballon schaukeln"),
    ("krone", "👑 Siegerpodest", "Krone schaukelt"),
    ("mahnung", "😡 Überfällige Aufgaben", "Aufgabe, Gesicht und Banner wackeln (Farben bleiben)"),
]


def wackel_an():
    """{Schlüssel: True/False} - Standard: alles an."""
    return {k: (_einst_wert("wackel_an_" + k) or "1") == "1" for k, _, _ in WACKEL_SCHALTER}


# ⚠ HINWEIS (Neuordnung 7b, 26.11.2026): „wackel_aus_klassen“ wird beim Start ersetzt durch neu_funktionen._wackel_kiosk (Wackeln am Kiosk). Änderungen DORT machen.
def wackel_aus_klassen():
    """Klassen für <html>, z. B. 'wk-aus-krone wk-aus-mahnung'."""
    return " ".join("wk-aus-" + k for k, an in wackel_an().items() if not an)


app.jinja_env.globals.update(wackel_schalter=WACKEL_SCHALTER, wackel_an=wackel_an, wackel_aus_klassen=wackel_aus_klassen)


app.jinja_env.globals.update(wackel_stufe=wackel_stufe, wackel_stufen=WACKEL_STUFEN)



# ===== Schritt 125: Hintergrund (Farbe + Foto mit Schleier) =====
def hintergrund():
    """{'farbe', 'bild' (Versionsstempel oder None), 'schleier' (0-85 %)}."""
    bild = _einst_wert("hg_bild")
    if bild and not (FOTO_DIR / "hintergrund.jpg").exists():
        bild = None
    try:
        schleier = min(85, max(0, int(_einst_wert("hg_schleier") or 40)))
    except ValueError:
        schleier = 40
    return {"farbe": _einst_wert("hg_farbe") or "#f4f6fb", "bild": bild, "schleier": schleier}


def hintergrund_stil():
    """CSS für <body>: Farbe, darüber das Foto mit weißem Schleier."""
    h = hintergrund()
    css = f"background-color: {h['farbe']};"
    if h["bild"]:
        s = h["schleier"] / 100
        css += (f" background-image: linear-gradient(rgba(255,255,255,{s}), rgba(255,255,255,{s})), "
                f"url('/hintergrund-bild?v={h['bild']}'); background-size: cover; "
                f"background-position: center; background-attachment: fixed;")
    return css


@app.route("/hintergrund-bild")
def hintergrund_bild():
    """Hintergrund-Foto (auch für den Kiosk ohne Anmeldung)."""
    from flask import send_from_directory, abort
    if not (FOTO_DIR / "hintergrund.jpg").exists():
        abort(404)
    return send_from_directory(FOTO_DIR, "hintergrund.jpg", max_age=86400)


app.jinja_env.globals.update(hintergrund=hintergrund, hintergrund_stil=hintergrund_stil)



# ===== Schritt 126: Großschreibung in der Anzeige =====
def name_gross(n):
    """Jedes Wort eines Namens beginnt groß: 'oma inge' -> 'Oma Inge'."""
    return " ".join(w[:1].upper() + w[1:] for w in (n or "").split(" "))


app.jinja_env.filters["gross"] = lambda s: (s[:1].upper() + s[1:]) if s else s  # erster Buchstabe groß



# ===== Schritt 137: Größe der Kacheln unten (persönlich einstellbar) =====
# Breite in Pixel und Name der Stufe; 240 war die ursprüngliche Größe
KACHEL_GROESSEN = ((88, "Mini"), (150, "Klein"), (175, "Mittel"), (210, "Groß"), (240, "Sehr groß"))
KACHEL_STD = 88  # Standard, wenn die Person nichts eingestellt hat (19.11.2026, Wunsch „halb so groß, für alle“; vorher 175)
# "Alles wie Standard" setzt auch diese Einstellung zurück
PERS_SCHLUESSEL = PERS_SCHLUESSEL + ("kachel_groesse",)


def kachel_groesse():
    """Kachelbreite der angemeldeten Person in Pixel (sonst der Standard)."""
    p = _persoenlich("kachel_groesse")
    try:
        g = int(p) if p else 0
    except ValueError:
        g = 0
    return g if g in dict(KACHEL_GROESSEN) else KACHEL_STD


app.jinja_env.globals.update(kachel_groesse=kachel_groesse, kachel_groessen=KACHEL_GROESSEN,
                             kachel_std=KACHEL_STD)



# ===== Schritt 143: Rahmen für "heute" und graue vergangene Tage (persönlich) =====
HEUTE_RAHMEN = {"atmen": "atmen", "regenbogen": "Regenbogen im Kreis", "puls": "pulsierend (kräftig)", "farbe": "Farbwechsel", "ruhig": "ruhig"}  # test003: atmen + Regenbogen (Wunsch 16.11.)
PERS_SCHLUESSEL = PERS_SCHLUESSEL + ("heute_rahmen", "alte_grau")  # "Alles wie Standard" setzt sie zurück


def heute_rahmen():
    """Art des Rahmens um die Kachel "heute" (Standard: pulsierend)."""
    p = _persoenlich("heute_rahmen")
    return p if p in HEUTE_RAHMEN else "atmen"


def alte_grau():
    """True, wenn vergangene Tage grau erscheinen sollen (Standard: ja)."""
    return (_persoenlich("alte_grau") or "1") == "1"


app.jinja_env.globals.update(heute_rahmen=heute_rahmen, heute_rahmen_arten=HEUTE_RAHMEN, alte_grau=alte_grau)



# ===== Schritt 144: Foto der angemeldeten Person oben links =====
def kopf_person():
    """Zusatz für die Adresse des Kopfbildes: "&p=<id>&b=<Fotostand>", wenn die angemeldete Person ein Foto hat."""
    try:
        if not current_user.is_authenticated:
            return ""
        con = db.verbindung()
        z = con.execute("SELECT bild FROM personen WHERE id = ?", (current_user.id,)).fetchone()
        con.close()
        if z and z["bild"] and (FOTO_DIR / f"profil_{current_user.id}.jpg").exists():
            return f"&p={current_user.id}&b={z['bild']}"
    except Exception:
        pass
    return ""


app.jinja_env.globals.update(kopf_person=kopf_person)



# ===== Schritt 153: nächste Ferien / nächster Urlaub als Countdown-Kachel unten =====
def auszeit_kachel():
    """Wie naechste_auszeit(), aber als Daten für countdown_kachel.html (oder None)."""
    heute = date.today()
    kandidaten = []
    con = db.verbindung()
    land = K.ferienland(con=con)
    f = con.execute("SELECT name, start, ende FROM ferien WHERE land = ? AND art = 'ferien' AND ende >= ? "
                    "ORDER BY start LIMIT 1", (land, heute.isoformat())).fetchone()
    con.close()
    if f:
        kandidaten.append((ferien_emoji(f["name"]), f["name"], date.fromisoformat(f["start"][:10]), date.fromisoformat(f["ende"][:10]), None, "/ferien"))
    for u in urlaube_alle(nur_kommende=True)[:1]:
        kandidaten.append((u["emoji"], u["titel"], u["start_d"], u["ende_d"], u["dauer"], f"/urlaub?u={u['id']}#urlaub"))
    if not kandidaten:
        return None
    emoji, name, s, e, dauer, ziel = min(kandidaten, key=lambda k: k[2])  # was zuerst beginnt
    if s <= heute:  # läuft gerade: Tage bis zum Ende
        rest = (e - heute).days + 1
        return {"farbe": "#26a69a", "emoji": emoji, "richtung": "noch", "zahl": rest, "tage": rest,
                "titel": name + " (läuft)", "datum_text": "bis " + e.strftime("%d.%m.%Y"), "zusatz": None, "ziel": ziel}
    tage = (s - heute).days
    return {"farbe": "#26a69a", "emoji": emoji, "richtung": "noch", "zahl": tage, "tage": tage,
            "titel": name, "datum_text": s.strftime("%d.%m.%Y"), "zusatz": f"{dauer} Tage" if dauer else None, "ziel": ziel}


app.jinja_env.globals.update(auszeit_kachel=auszeit_kachel)



# ===== Schritt 154: Wetter (Open-Meteo) =====
import json as _json
import time as _time
import urllib.parse as _uparse
import urllib.request as _ureq

WETTER_STD = ("Köln", 50.9375, 6.9603)            # Standard-Ort
_WETTER_CACHE = {"zeit": 0, "daten": None, "ort": None}  # je Arbeitsprozess, 30 Minuten gültig


def wetter_ort():
    """Eingestellter Ort als (Name, Breite, Länge)."""
    con = db.verbindung()
    z = {r["schluessel"]: r["wert"] for r in con.execute(
        "SELECT schluessel, wert FROM einstellungen WHERE schluessel IN ('wetter_ort','wetter_lat','wetter_lon')")}
    con.close()
    try:
        return z["wetter_ort"], float(z["wetter_lat"]), float(z["wetter_lon"])
    except (KeyError, ValueError):
        return WETTER_STD


def _plz_suchen(plz, name):
    """Deutsche PLZ -> (Name, Breite, Länge) über zippopotam.us (kostenlos, ohne Schlüssel), sonst None."""
    try:
        with _ureq.urlopen("https://api.zippopotam.us/de/" + plz, timeout=8) as r:
            orte = _json.loads(r.read().decode("utf-8")).get("places") or []
    except Exception:
        return None
    if not orte:
        return None
    klein = (name or "").lower()
    t = next((o for o in orte if klein and o["place name"].lower() in klein), orte[0])   # passender Ortsteil, sonst erster
    return f"{t['place name']} ({plz})", round(float(t["latitude"]), 4), round(float(t["longitude"]), 4)


def _ort_suchen(name, land):
    q = {"name": name, "count": 1, "language": "de", "format": "json"}
    if land:
        q["countryCode"] = land
    try:
        with _ureq.urlopen("https://geocoding-api.open-meteo.com/v1/search?" + _uparse.urlencode(q), timeout=8) as r:
            d = _json.loads(r.read().decode("utf-8"))
    except Exception:
        return None
    t = (d.get("results") or [None])[0]
    if not t:
        return None
    anzeige = t["name"] + (f" ({t['admin1']})" if t.get("admin1") else "")
    return anzeige, round(t["latitude"], 4), round(t["longitude"], 4)


def wetter_ort_suchen(name):
    """Ortsname und/oder PLZ -> (Name, Breite, Länge), sonst None.
    21.11.2026 (Meldung „Musterstadt 12345 wird nicht übernommen“): die Ortssuche von Open-Meteo kennt keine PLZ und suchte
    weltweit (so landete einmal „Hyden (Kentucky)“ im Kalender). Jetzt: steht eine 5-stellige PLZ drin → zuerst über die
    PLZ; sonst den Namen (ohne Ziffern) zuerst in Deutschland, erst danach weltweit."""
    import re as _re
    name = (name or "").strip()
    if not name:
        return None
    plz = _re.search(r"\b(\d{5})\b", name)
    rest = _re.sub(r"\d+", " ", name).strip(" ,;-")
    rest = _re.sub(r"\s+", " ", rest)
    if plz:
        t = _plz_suchen(plz.group(1), rest)
        if t:
            return t
    if not rest:
        return None
    return _ort_suchen(rest, "DE") or _ort_suchen(rest, None)


@app.route("/wetter.json")
def wetter_json():
    """Wetterdaten für die Leiste (auch ohne Anmeldung, für den Kiosk)."""
    from flask import jsonify
    name, lat, lon = wetter_ort()
    c = _WETTER_CACHE
    if c["daten"] is None or _time.time() - c["zeit"] > 1800 or c["ort"] != (lat, lon):
        url = "https://api.open-meteo.com/v1/forecast?" + _uparse.urlencode({
            "latitude": lat, "longitude": lon, "timezone": "Europe/Berlin", "forecast_days": 4,  # Schritt 155: 4 Tage
            "current": "temperature_2m,weather_code,is_day",
            "hourly": "temperature_2m,precipitation_probability,weather_code",
            "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max"})
        try:
            with _ureq.urlopen(url, timeout=8) as r:
                c.update(zeit=_time.time(), daten=_json.loads(r.read().decode("utf-8")), ort=(lat, lon))
        except Exception:
            if c["daten"] is None:  # noch nie geladen: nichts anzeigen
                return jsonify({"ok": False})
    return jsonify({"ok": True, "ort": name, "daten": c["daten"]})


app.jinja_env.globals.update(wetter_ort=wetter_ort)



# ===== Schritt 159: nach einer Weile ohne Bedienung zurück zur Startseite =====
PERS_SCHLUESSEL = PERS_SCHLUESSEL + ("zurueck_start",)


def zurueck_start():
    """Sekunden bis zur Rückkehr zur Startseite (0 = aus, Standard 60)."""
    p = _persoenlich("zurueck_start")
    return int(p) if p in ("0", "30", "60", "120", "300") else 60


app.jinja_env.globals.update(zurueck_start=zurueck_start)



# ===== Schritt 160: Heute mitnehmen =====
WOCHENTAGE_KURZ = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]
GESCHUETZT = GESCHUETZT + ("/mitnehmen",)            # Einstellseite nur mit Eltern-PIN
PERS_SCHLUESSEL = PERS_SCHLUESSEL + ("mitnehmen_an",)


from datetime import timedelta  # noqa: E402  (test003: Mitnehmen – Rhythmus und nächster Tag)


def mitnehmen_tabellen():
    """Tabellen anlegen: was (Text) wer (Person) an welchen Tagen (z. B. "1,3" = Di, Do); Haken je Datum.
    test003 (Wunsch 16.11.): dazu Zeitraum (ab/bis), Rhythmus (1 = jede Woche, 2 = jede 2. Woche ab „ab“),
    Pause (pausiert, optional bis Datum) und „in Ferien/Feiertagen aussetzen“."""
    con = db.verbindung()
    con.execute("CREATE TABLE IF NOT EXISTS mitnehmen (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "person_id INTEGER NOT NULL, tage TEXT NOT NULL, text TEXT NOT NULL)")
    con.execute("CREATE TABLE IF NOT EXISTS mitnehmen_haken (eintrag_id INTEGER NOT NULL, datum TEXT NOT NULL, "
                "PRIMARY KEY (eintrag_id, datum))")
    da = [z[1] for z in con.execute("PRAGMA table_info(mitnehmen)")]
    for spalte, art in (("ab", "TEXT"), ("bis", "TEXT"), ("rhythmus", "INTEGER NOT NULL DEFAULT 1"),
                        ("pausiert", "INTEGER NOT NULL DEFAULT 0"), ("pause_bis", "TEXT"),
                        ("ferien_aus", "INTEGER NOT NULL DEFAULT 1")):
        if spalte not in da:
            con.execute(f"ALTER TABLE mitnehmen ADD COLUMN {spalte} {art}")
    con.commit()
    con.close()


mitnehmen_tabellen()


def mitnehmen_an():
    """Soll die angemeldete Person (bzw. der Kiosk) die Liste sehen? Standard: ja."""
    return (_persoenlich("mitnehmen_an") or "1") == "1"


def mitnehmen_gilt(z, tag, frei):
    """Gilt ein Mitnehmen-Eintrag an diesem Tag? frei = Liste der Ferien/Feiertage an diesem Tag."""
    iso = tag.isoformat()
    if str(tag.weekday()) not in (z["tage"] or "").split(","):
        return False
    if z["ab"] and iso < z["ab"]:
        return False
    if z["bis"] and iso > z["bis"]:
        return False
    if z["pausiert"] and (not z["pause_bis"] or iso <= z["pause_bis"]):
        return False
    if z["ferien_aus"] and frei:
        return False
    if (z["rhythmus"] or 1) > 1:
        anker = date.fromisoformat(z["ab"]) if z["ab"] else tag
        wochen = ((tag - timedelta(days=tag.weekday())) - (anker - timedelta(days=anker.weekday()))).days // 7
        if wochen % z["rhythmus"]:
            return False
    return True


def mitnehmen_heute():
    """Liste für heute, nach Person gruppiert: [{name, emoji, farbe, bild, dinge: [{id, text, erledigt}]}]."""
    heute = date.today()
    con = db.verbindung()
    zeilen = con.execute(
        "SELECT m.*, p.id AS pid, p.name, p.emoji, p.farbe, p.bild, "
        "(SELECT 1 FROM mitnehmen_haken h WHERE h.eintrag_id = m.id AND h.datum = ?) AS erledigt "
        "FROM mitnehmen m JOIN personen p ON p.id = m.person_id ORDER BY p.name, m.id", (heute.isoformat(),)).fetchall()
    con.close()
    frei = frei_an(heute.isoformat())
    gruppen = {}
    for z in zeilen:
        if not mitnehmen_gilt(z, heute, frei):
            continue
        g = gruppen.setdefault(z["pid"], {"pid": z["pid"], "name": z["name"], "emoji": z["emoji"], "farbe": z["farbe"],
                                          "bild": f"/bild/{z['pid']}?v={z['bild']}" if z["bild"] else None, "dinge": []})
        g["dinge"].append({"id": z["id"], "text": z["text"], "erledigt": bool(z["erledigt"])})
    return list(gruppen.values())


def mitnehmen_naechste(z, ab=None, tage=60):
    """Nächster Tag, an dem der Eintrag gilt (für die Übersicht), oder None."""
    tag = ab or date.today()
    for _ in range(tage):
        if mitnehmen_gilt(z, tag, frei_an(tag.isoformat()) if z["ferien_aus"] else []):
            return tag
        tag += timedelta(days=1)
    return None


@app.route("/haken-mitnehmen/<int:eid>", methods=["POST"])
def mitnehmen_haken(eid):
    """Abhaken bzw. Haken entfernen (für heute). Absichtlich ohne Anmeldung: Kinder haken am Kiosk ab."""
    from flask import jsonify
    heute = date.today().isoformat()
    con = db.verbindung()
    if not con.execute("SELECT 1 FROM mitnehmen WHERE id = ?", (eid,)).fetchone():   # Audit 26.11.2026: unbekannte Nummer abweisen
        con.close()
        return jsonify({"ok": False}), 404
    if con.execute("SELECT 1 FROM mitnehmen_haken WHERE eintrag_id = ? AND datum = ?", (eid, heute)).fetchone():
        con.execute("DELETE FROM mitnehmen_haken WHERE eintrag_id = ? AND datum = ?", (eid, heute))
        an = False
    else:
        con.execute("INSERT INTO mitnehmen_haken (eintrag_id, datum) VALUES (?, ?)", (eid, heute))
        an = True
    con.execute("DELETE FROM mitnehmen_haken WHERE datum < date('now', '-14 days')")  # alte Haken aufräumen
    con.commit()
    con.close()
    return jsonify({"ok": True, "erledigt": an})


def _datum_oder_none(wert):
    try:
        return date.fromisoformat(wert).isoformat() if wert else None
    except ValueError:
        return None


@app.route("/mitnehmen", methods=["GET", "POST"])
@login_required
def mitnehmen_seite():
    """Einstellseite (nur Eltern): Dinge pro Person und Wochentag anlegen, bearbeiten, pausieren und löschen."""
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    con = db.verbindung()
    if request.method == "POST":
        eid = request.form.get("id", "")
        if request.form.get("loeschen"):
            con.execute("DELETE FROM mitnehmen WHERE id = ?", (request.form.get("loeschen"),))
            con.execute("DELETE FROM mitnehmen_haken WHERE eintrag_id = ?", (request.form.get("loeschen"),))
            flash("Eintrag gelöscht.")
        elif request.form.get("pause"):          # ⏸ / ▶ direkt in der Liste
            z = con.execute("SELECT pausiert, text FROM mitnehmen WHERE id = ?", (request.form.get("pause"),)).fetchone()
            if z:
                an = 0 if z["pausiert"] else 1
                con.execute("UPDATE mitnehmen SET pausiert = ?, pause_bis = NULL WHERE id = ?", (an, request.form.get("pause")))
                flash(f"„{z['text']}“ " + ("pausiert." if an else "läuft wieder."))
        else:
            text = request.form.get("text", "").strip()[:60]
            tage = ",".join(t for t in request.form.getlist("tage") if t in "0123456")
            pids = [p for p in request.form.getlist("person_id") if p.isdigit()]
            ab, bis = _datum_oder_none(request.form.get("ab")), _datum_oder_none(request.form.get("bis"))
            rhythmus = 2 if request.form.get("rhythmus") == "2" else 1
            if rhythmus == 2 and not ab:
                ab = date.today().isoformat()          # „jede 2. Woche“ braucht eine Startwoche
            pausiert = 1 if request.form.get("pausiert") else 0
            pause_bis = _datum_oder_none(request.form.get("pause_bis")) if pausiert else None
            ferien_aus = 1 if request.form.get("ferien_aus") else 0
            if not (text and tage and pids):
                flash("Bitte Person, mindestens einen Tag und einen Text angeben.")
            elif ab and bis and bis < ab:
                flash("„Bis“ liegt vor „Ab“ – bitte prüfen.")
            elif eid.isdigit():
                con.execute("UPDATE mitnehmen SET person_id = ?, tage = ?, text = ?, ab = ?, bis = ?, rhythmus = ?, "
                            "pausiert = ?, pause_bis = ?, ferien_aus = ? WHERE id = ?",
                            (int(pids[0]), tage, text, ab, bis, rhythmus, pausiert, pause_bis, ferien_aus, int(eid)))
                flash(f"„{text}“ geändert.")
            else:
                for pid in pids:
                    con.execute("INSERT INTO mitnehmen (person_id, tage, text, ab, bis, rhythmus, pausiert, pause_bis, ferien_aus) "
                                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                                (int(pid), tage, text, ab, bis, rhythmus, pausiert, pause_bis, ferien_aus))
                flash(f"„{text}“ gespeichert" + (f" (für {len(pids)} Personen)." if len(pids) > 1 else "."))
        con.commit()
        con.close()
        return redirect(url_for("mitnehmen_seite"))
    personen = con.execute("SELECT id, name, emoji, farbe, rolle FROM personen WHERE coalesce(archiviert, 0) = 0 ORDER BY rolle DESC, name").fetchall()
    eintraege = [dict(z) for z in con.execute("SELECT m.*, p.name, p.emoji, p.farbe FROM mitnehmen m JOIN personen p ON p.id = m.person_id "
                                              "ORDER BY p.name, m.id").fetchall()]
    con.close()
    for e in eintraege:
        e["naechste"] = mitnehmen_naechste(e)
    return render_template("mitnehmen.html", personen=personen, eintraege=eintraege, tage_kurz=WOCHENTAGE_KURZ,
                           heute=date.today())


app.jinja_env.globals.update(mitnehmen_an=mitnehmen_an, mitnehmen_heute=mitnehmen_heute)



# ===== Schritt 161: Feier beim Abhaken (Konfetti / Feuerwerk) =====
FEIER_STUFEN = {"aus": "aus", "klein": "klein", "mittel": "mittel", "gross": "groß"}
FEIER_ARTEN = {"zufall": "🎲 Zufall", "konfetti": "🎊 Konfetti", "feuerwerk": "🎆 Feuerwerk"}
PERS_SCHLUESSEL = PERS_SCHLUESSEL + ("feier_stufe", "feier_art")


def feier():
    """Persönliche Feier-Einstellung für die Seite: {"stufe": ..., "art": ...}."""
    s, art = _persoenlich("feier_stufe"), _persoenlich("feier_art")
    return {"stufe": s if s in FEIER_STUFEN else "mittel", "art": art if art in FEIER_ARTEN else "zufall"}


app.jinja_env.globals.update(feier=feier, feier_stufen=FEIER_STUFEN, feier_arten=FEIER_ARTEN)



# ===== Schritt 164/206: Diagnose der Seitenwechsel (ausgebaut, Route nur noch still) =====
@app.route("/vt-log", methods=["POST"])
def vt_log():
    """Nimmt eine kurze Meldung der Seite entgegen und schreibt sie ins Protokoll."""
    return ("", 204)  # Schritt 206: Diagnose beendet - nimmt alte Meldungen nur noch still an



# ===== Schritt 168: Nachtmodus =====
def nacht_einstellungen():
    """Nachtmodus-Einstellungen (für alle gleich, Standard: aus, 21:00-06:30, gedimmt)."""
    w = {"nacht_an": "0", "nacht_von": "21:00", "nacht_bis": "06:30", "nacht_modus": "dimmen", "nacht_aus_min": "15"}
    con = db.verbindung()
    for z in con.execute("SELECT schluessel, wert FROM einstellungen WHERE schluessel LIKE 'nacht\\_%' ESCAPE '\\'"):
        w[z["schluessel"]] = z["wert"]
    con.close()
    return {"an": w["nacht_an"] == "1", "von": w["nacht_von"], "bis": w["nacht_bis"],
            "modus": w["nacht_modus"], "aus_min": int(w["nacht_aus_min"])}


def naechster_termin():
    """Text des nächsten Termins in den kommenden 2 Tagen (z. B. "Morgen, 08:00: 🙂 Zahnarzt") oder None."""
    from datetime import timedelta
    jetzt = datetime.now()
    heute = jetzt.date()
    bis = heute + timedelta(days=2)
    con = db.verbindung()
    # D3 (29.11.2026): über kern_termine; je Termin und Tag sortiert wie bisher (bei gleicher Zeit gewinnt der erste)
    zeilen = sorted(kern_termine.termine_zeitraum(heute, bis, con=con, mit_extern=False), key=lambda z: (z["id"], z["datum"]))
    beste = None
    for rt in zeilen:
        d = date.fromisoformat(rt["datum"])
        if rt["ganztaegig"]:
            beginn = datetime.fromisoformat(d.isoformat() + "T23:59")  # ganztägige nach den Uhrzeit-Terminen
        else:
            beginn = datetime.fromisoformat(d.isoformat() + rt["start"][10:16])
            if beginn <= jetzt:
                continue
        if beste is None or beginn < beste[0]:
            beste = (beginn, rt)
    con.close()
    if not beste:
        return None
    b, rt = beste
    tag = "Heute" if b.date() == heute else ("Morgen" if b.date() == heute + timedelta(days=1) else "Übermorgen")
    zeit = "ganztägig" if rt["ganztaegig"] else b.strftime("%H:%M")
    return f"{tag}, {zeit}: {rt['pemoji'] or ''} {rt['titel']}".replace("  ", " ")


@app.route("/nacht.json")
def nacht_json():
    """Einstellungen und nächster Termin für den Nachtbildschirm."""
    from flask import jsonify
    return jsonify({"einst": nacht_einstellungen(), "termin": naechster_termin()})


@app.route("/monitor/<zustand>", methods=["POST"])
def monitor_schalten(zustand):
    """Monitor an/aus - nur vom Kiosk auf dem Pi selbst erlaubt."""
    import subprocess
    from flask import jsonify, abort
    if request.remote_addr not in ("127.0.0.1", "::1") or zustand not in ("an", "aus"):
        abort(403)
    try:
        r = subprocess.run([str(Path.home() / "familie" / "monitor.sh"), zustand], capture_output=True, text=True, timeout=10)
        weg = r.stdout.strip()
    except Exception as x:
        weg = "fehler: " + str(x)
    print("MONITOR", zustand, weg, flush=True)
    return jsonify({"ok": weg not in ("keiner", "") and not weg.startswith("fehler"), "weg": weg})


app.jinja_env.globals.update(nacht_einstellungen=nacht_einstellungen)



# ===== Schritt 173: Einstellungen - Bereiche und Seiten =====
EINST_BEREICHE = [  # Schritt 232: nach Themen gegliedert
    # (Bereich, nur Eltern?, [(Pfad, Symbol, Name), ...])
    ("🙂 Für mich", False, [("/meine-ansicht", "🎨", "Gestaltung")]),
    ("✅ Aufgaben & Punkte", True, [("/einstellungen/aufgaben", "📝", "Aufgaben-Regeln"),
                                   ("/punkte", "⭐", "Punkte & Belohnungen"),
                                   ("/mahnung", "😠", "Überfällige Aufgaben"),
                                   ("/mitnehmen", "🎒", "Mitnehmen")]),
    ("📅 Kalender", True, [("/kalender", "🔗", "Kalender einbinden"), ("/ferien", "🏖", "Ferien"),
                          ("/countdowns/einstellungen", "⏳", "Countdowns")]),
    ("🔔 Benachrichtigungen", True, [("/benachrichtigungen", "📱", "Handy-Erinnerungen")]),
    ("🖥 Darstellung & Bedienung", True, [("/einstellungen/woche", "🗓", "Wochenansicht"),
                                         ("/fotos", "🖼", "Bildschirmschoner & Fotos")]),
    # test003 (Wunsch 15.11.): „Benutzer & Rechte“ und „Datenschutz & Sicherheit“ stehen jetzt unter „System & Wartung“
    ("🔧 System & Wartung", True, [("/personen", "👤", "Personen, Passwörter & PIN"),
                                  ("/geburtstage", "🎂", "Geburtstage"),
                                  ("/einstellungen/sicherheit", "🔒", "Datenschutz & Sicherheit"),
                                  ("/historie", "📖", "Historie"),
                                  ("/systemstatus", "🩺", "Systemstatus & Updates"),
                                  ("/sicherung", "💾", "Sicherung & Wiederherstellung"),
                                  ("/system", "🔌", "Ausschalten / Neustart")]),
]

# Kurztext je Seite für die Übersicht unter /einstellungen
EINST_TEXTE = {
    "/meine-ansicht": "Farben, Kreise und was dir im Kalender angezeigt wird.",
    "/ich/bedienung": "Abmeldezeit, Rückkehr zur Startseite, Feier beim Abhaken.",   # 20.11.2026
    "/personen": "Wer gehört zur Familie, wer ist Kind, wer Elternteil. Passwörter und Eltern-PIN.",
    "/geburtstage": "Geburtstage pflegen und wann vorher erinnert wird.",
    "/einstellungen/aufgaben": "Standard-Punkte und wer freie Aufgaben übernehmen und freigeben darf.",
    "/punkte": "Bonus und Abzüge buchen, Belohnungen anlegen, Verlauf ansehen.",
    "/mahnung": "Ab wann an überfällige Aufgaben erinnert und gemahnt wird.",
    "/mitnehmen": "Was an welchem Wochentag mitzunehmen ist.",
    "/kalender": "Fremde Kalender (z. B. Schule oder Verein) einbinden.",
    "/ferien": "Bundesland für die Schulferien.",
    "/countdowns/einstellungen": "Countdowns anlegen und ihre Anzeige einstellen.",
    "/benachrichtigungen": "Erinnerungen aufs Handy über die ntfy-App.",
    "/einstellungen/woche": "Aufbau der Wochenansicht auf dem großen Bildschirm.",
    "/fotos": "Bildschirmschoner, Diashow und Familienfotos.",
    "/einstellungen/sicherheit": "PIN-Zeit, Aufbewahrung der Historie, wo eure Daten liegen.",
    "/historie": "Wer hat wann was geändert.",
    "/systemstatus": "Läuft alles? Updates installieren und Protokoll ansehen.",
    "/sicherung": "Sicherungen erstellen, herunterladen und wiederherstellen.",
    "/system": "Den Kalender-Rechner neu starten oder ausschalten.",
}


def einst_navigation():
    """Liste der Bereiche für die linke Spalte - nur auf Einstellungsseiten, sonst None."""
    try:
        if not current_user.is_authenticated:
            return None
        pfad = request.path
        alle = [p for _, _, seiten in EINST_BEREICHE for p, _, _ in seiten]
        if pfad not in alle:
            return None
        return [{"name": n, "seiten": [{"pfad": p, "symbol": s, "name": t, "aktiv": p == pfad} for p, s, t in seiten]}
                for n, eltern, seiten in EINST_BEREICHE if current_user.ist_eltern or not eltern]
    except Exception:
        return None


app.jinja_env.globals.update(einst_navigation=einst_navigation)



# ===== Schritt 174: Menü links + angedocktes Einstellungs-Fenster =====
PERS_SCHLUESSEL = PERS_SCHLUESSEL + ("menue_lage",)


def menue_lage():
    """Wo steht das Menü: "links" (Standard), "rechts", "unten", "feld_links", "feld_rechts" (test003) oder "oben"."""
    p = _persoenlich("menue_lage")
    return p if p in ("links", "rechts", "unten", "feld_links", "feld_rechts", "oben") else "links"


def einst_bereiche():
    """Alle Einstellungs-Bereiche für die angemeldete Person (mit Markierung der offenen Seite)."""
    try:
        if not current_user.is_authenticated:
            return []
        return [{"name": n, "eltern": eltern, "seiten": [{"pfad": p, "symbol": s, "name": t, "aktiv": p == request.path} for p, s, t in seiten]}
                for n, eltern, seiten in EINST_BEREICHE if current_user.ist_eltern or not eltern]
    except Exception:
        return []


app.jinja_env.globals.update(menue_lage=menue_lage, einst_bereiche=einst_bereiche)



# ===== Schritt 180: senkrechte Wochenansicht =====
PERS_SCHLUESSEL = PERS_SCHLUESSEL + ("wochen_ansicht", "sk_hoehe")


def _allgemein(schluessel):
    """Familienweiter Wert (gilt z. B. für den Kiosk, wenn niemand angemeldet ist)."""
    con = db.verbindung()
    z = con.execute("SELECT wert FROM einstellungen WHERE schluessel = ?", (schluessel,)).fetchone()
    if not z:  # Schritt 182: kein Familienwert -> Wahl eines Elternteils übernehmen
        z = con.execute("SELECT e.wert FROM einstellungen e JOIN personen p ON e.schluessel = ? || '_p' || p.id "
                        "WHERE p.rolle = 'eltern' ORDER BY p.id LIMIT 1", (schluessel,)).fetchone()
    con.close()
    return z["wert"] if z else None


def wochen_ansicht():
    """'waagerecht' (Tage nebeneinander) oder 'senkrecht' (Tage untereinander, Personen als Spalten)."""
    return "senkrecht"   # 19.11.2026 (Wunsch): die Quer-Ansicht ist entfernt – immer senkrecht


def kiosk_ansicht():
    """Was der Kiosk zeigt, wenn niemand angemeldet ist."""
    return "senkrecht"   # 19.11.2026: nur noch senkrecht


def sk_hoehe():
    """Zeilenhöhe der senkrechten Ansicht: auto (nach Terminen), klein, mittel, gross."""
    h = _persoenlich("sk_hoehe") or _allgemein("sk_hoehe")
    return h if h in ("auto", "klein", "mittel", "gross") else "auto"


def sk_personen():
    """Alle Personen für die Spalten (mit Farbe und Bild)."""
    con = db.verbindung()
    zeilen = con.execute("SELECT id, name, emoji, bild, farbe FROM personen WHERE coalesce(archiviert, 0) = 0 ORDER BY rolle, name").fetchall()
    con.close()
    return [{"id": z["id"], "name": z["name"], "emoji": z["emoji"] or "🙂", "farbe": z["farbe"] or "#4f8cff",
             "bild": f"/bild/{z['id']}?v={z['bild']}" if z["bild"] else ""} for z in zeilen]


app.jinja_env.globals.update(wochen_ansicht=wochen_ansicht, kiosk_ansicht=kiosk_ansicht, sk_hoehe=sk_hoehe, sk_personen=sk_personen)



# ===== Schritt 181: Sichtbereich der senkrechten Ansicht =====
PERS_SCHLUESSEL = PERS_SCHLUESSEL + ("sk_sicht", "sk_breite")


def sk_sicht():
    """Höhe des Sichtbereichs: 'auto' (bis über die Kacheln unten) oder Prozent der Bildschirmhöhe."""
    h = _persoenlich("sk_sicht") or _allgemein("sk_sicht")
    return h if h in ("auto", "40", "55", "70", "85") else "auto"


def sk_breite():
    """Breite des Sichtbereichs: 'voll' oder Prozent."""
    b = _persoenlich("sk_breite") or _allgemein("sk_breite")
    return b if b in ("voll", "90", "75", "60") else "voll"


app.jinja_env.globals.update(sk_sicht=sk_sicht, sk_breite=sk_breite)


# ===== Schritt 184: Essensplan, Rezepte, Wünsche, Einkaufsliste =====
REZEPT_DIR = FOTO_DIR / "rezepte"
PERS_SCHLUESSEL = PERS_SCHLUESSEL + ("essen_form",)


def essen_tabellen():
    """Tabellen: Rezepte, Plan (ein Essen pro Tag), Wünsche."""
    con = db.verbindung()
    con.execute("CREATE TABLE IF NOT EXISTS rezepte (id INTEGER PRIMARY KEY AUTOINCREMENT, titel TEXT NOT NULL, "
                "emoji TEXT, bild TEXT, zutaten TEXT, anleitung TEXT, quelle TEXT, portionen TEXT)")
    con.execute("CREATE TABLE IF NOT EXISTS essen_plan (datum TEXT PRIMARY KEY, rezept_id INTEGER, text TEXT)")
    con.execute("CREATE TABLE IF NOT EXISTS essen_wuensche (id INTEGER PRIMARY KEY AUTOINCREMENT, person_id INTEGER NOT NULL, "
                "rezept_id INTEGER, text TEXT, erstellt TEXT)")
    con.commit()
    con.close()


essen_tabellen()


def rezept_bild_url(r):
    """Adresse des Rezeptfotos (mit Version gegen alten Zwischenspeicher) oder ''."""
    return f"/rezeptbild/{r['id']}?v={r['bild']}" if r and r["bild"] else ""


def _rezept_name(t):
    return " ".join((t or "").lower().replace("‘", "'").replace("’", "'").split())


def rezept_passend(con, text, rezepte=None):
    """test003 (18.11.): Rezept, dessen Titel zum Freitext passt – gleich oder fast gleich (Tippfehler wie
    „Erpsensuppe“ → „Erbsensuppe“). Gibt die Rezept-ID oder None zurück."""
    import difflib
    t = _rezept_name(text)
    if len(t) < 4:
        return None
    beste, wert = None, 0.0
    for r in (rezepte if rezepte is not None else con.execute("SELECT id, titel FROM rezepte ORDER BY id").fetchall()):
        n = _rezept_name(r["titel"])
        q = 1.0 if n == t else difflib.SequenceMatcher(None, t, n).ratio()
        if q > wert:
            beste, wert = r["id"], q
    return beste if wert >= 0.85 else None


def plan_verbinden(con):
    """Geplante Tage mit Freitext (ab vor 7 Tagen) mit dem passenden Rezept verbinden – z. B. wenn das Rezept erst
    nach dem Planen angelegt wurde. Danach gibt es Bild, Rezept-Link und Zutaten für die Einkaufsliste."""
    try:
        rezepte = con.execute("SELECT id, titel FROM rezepte ORDER BY id").fetchall()
        if not rezepte:
            return 0
        n = 0
        for z in con.execute("SELECT datum, text FROM essen_plan WHERE rezept_id IS NULL AND coalesce(text, '') != '' "
                             "AND datum >= date('now', '-7 days')").fetchall():
            rid = rezept_passend(con, z["text"], rezepte)
            if rid:
                con.execute("UPDATE essen_plan SET rezept_id = ?, text = '' WHERE datum = ?", (rid, z["datum"]))
                n += 1
        if n:
            con.commit()
        return n
    except Exception:
        return 0


# test003 (18.11., Idee „Bestellservice“): Küchen fürs Bestellen – Emoji (wo möglich eines, das sich bewegt), Landesfarben
BESTELL_ARTEN = [
    {"name": "Italienisch", "emoji": "🍕", "flagge": "🇮🇹", "gerichte": "Pizza · Pasta · Antipasti", "farben": ["#009246", "#f4f5f0", "#ce2b37"]},
    {"name": "Griechisch", "emoji": "🥙", "flagge": "🇬🇷", "gerichte": "Gyros · Souvlaki · Tzatziki", "farben": ["#0d5eaf", "#ffffff", "#0d5eaf"]},
    {"name": "Chinesisch", "emoji": "🥢", "flagge": "🇨🇳", "gerichte": "Ente · Frühlingsrollen · Bami Goreng", "farben": ["#de2910", "#ffde00", "#de2910"]},
    {"name": "Türkisch", "emoji": "🌯", "flagge": "🇹🇷", "gerichte": "Döner · Lahmacun · Pide", "farben": ["#e30a17", "#ffffff", "#e30a17"]},
    {"name": "Asiatisch", "emoji": "🍜", "flagge": "🇹🇭", "gerichte": "Pho · Pad Thai · Curry", "farben": ["#2d2a4a", "#f4f5f8", "#a51931"]},
    {"name": "Japanisch", "emoji": "🍣", "flagge": "🇯🇵", "gerichte": "Sushi · Ramen · Tempura", "farben": ["#ffffff", "#ffe4e8", "#bc002d"]},
    {"name": "Indisch", "emoji": "🍛", "flagge": "🇮🇳", "gerichte": "Butter Chicken · Naan · Curry", "farben": ["#ff9933", "#ffffff", "#138808"]},
    {"name": "Mexikanisch", "emoji": "🌮", "flagge": "🇲🇽", "gerichte": "Tacos · Burritos · Nachos", "farben": ["#006847", "#ffffff", "#ce1126"]},
    {"name": "Burger", "emoji": "🍔", "flagge": "🇺🇸", "gerichte": "Burger · Pommes · Wings", "farben": ["#3c3b6e", "#ffffff", "#b22234"]},
    {"name": "Deutsch & Imbiss", "emoji": "🍗", "flagge": "🇩🇪", "gerichte": "Schnitzel · Hähnchen · Currywurst", "farben": ["#000000", "#dd0000", "#ffce00"]},
    {"name": "Salat & Bowl", "emoji": "🥗", "flagge": "🌿", "gerichte": "Bowls · Salate · Wraps", "farben": ["#2e7d32", "#c5e1a5", "#33691e"]},
]


def _emoji_code(e):
    return "_".join(f"{ord(c):x}" for c in e if ord(c) != 0xFE0F)


# bewegte Varianten (/emoji/<code>.webp) gibt es nicht für alle – sonst steht das normale Emoji im Kalender
BESTELL_BEWEGT = {"🍕", "🥢", "🌯", "🍜", "🌮", "🍔", "🍗", "🥗", "🛵"} - {"🛵"}


def bestell_art(text):
    """„🛵 Griechisch · Mykonos“ -> Küche (oder None)."""
    t = (text or "").strip()
    if not t.startswith("🛵"):
        return None
    rest = t[1:].strip().lower()
    for a in BESTELL_ARTEN:
        if rest.startswith(a["name"].lower()):
            return a
    return {"name": "Bestellen", "emoji": "🛵"}


app.jinja_env.globals.update(bestell_arten=BESTELL_ARTEN)


# ⚠ HINWEIS (Neuordnung 7b, 26.11.2026): „essen_karte“ wird beim Start ersetzt durch bereich_essen.essen_karte_neu (+ Hülle „Bereich Essen aus“) (Essen-Anzeige im Kalender). Änderungen DORT machen.
def essen_karte(von=None, bis=None):
    """Geplantes Essen je Tag: {"2026-11-08": {titel, emoji, bild, rezept_id, text}}."""
    from datetime import timedelta
    heute = date.today()
    von = von or heute - timedelta(days=7)
    bis = bis or heute + timedelta(days=183)  # Schritt 202: wie die Wochenansicht
    try:
        con = db.verbindung()
        plan_verbinden(con)   # test003 (18.11.): Freitext → passendes Rezept (mit Bild)
        zeilen = con.execute("SELECT e.datum, e.text, e.rezept_id, r.id, r.titel, r.emoji, r.bild FROM essen_plan e "
                             "LEFT JOIN rezepte r ON r.id = e.rezept_id WHERE e.datum BETWEEN ? AND ?",
                             (von.isoformat(), bis.isoformat())).fetchall()
        con.close()
    except Exception:
        return {}
    karte = {}
    for z in zeilen:
        if z["rezept_id"] and z["titel"]:
            karte[z["datum"]] = {"titel": z["titel"], "emoji": z["emoji"] or "🍽", "bild": rezept_bild_url(z),
                                 "rezept_id": z["rezept_id"], "text": ""}
        elif z["text"]:
            ba = bestell_art(z["text"])   # test003 (18.11.): Bestellung – Bild der Küche (bewegtes Emoji)
            karte[z["datum"]] = {"titel": z["text"], "emoji": ba["emoji"] if ba else "🍽",
                                 "bild": f"/emoji/{_emoji_code(ba['emoji'])}.webp" if ba and ba["emoji"] in BESTELL_BEWEGT else "",
                                 "rezept_id": None, "text": z["text"], "bestellt": bool(ba)}
    return karte


def essen_form():
    """Form des Essen-Symbols auf den Tageskacheln: 'kreis' oder 'eckig'."""
    f = _persoenlich("essen_form") or _allgemein("essen_form")
    return f if f in ("kreis", "eckig") else "kreis"


app.jinja_env.globals.update(essen_karte=essen_karte, essen_form=essen_form)


def _rezepte_liste(con):
    return [{**dict(r), "bild_url": rezept_bild_url(r)} for r in
            con.execute("SELECT * FROM rezepte ORDER BY titel COLLATE NOCASE").fetchall()]


def _rezeptfoto_speichern(rid, bild_daten=None, datei=None):
    """Foto verkleinern (600x450) und speichern; gibt die neue Versionsnummer zurück oder None."""
    try:
        import io
        from PIL import Image, ImageOps
        img = Image.open(io.BytesIO(bild_daten) if bild_daten else datei.stream)
        img = ImageOps.exif_transpose(img).convert("RGB")
        img = ImageOps.fit(img, (600, 450))
        REZEPT_DIR.mkdir(parents=True, exist_ok=True)
        img.save(REZEPT_DIR / f"rezept_{rid}.jpg", "JPEG", quality=85)
        return datetime.now().strftime("%Y%m%d%H%M%S")
    except Exception:
        return None


@app.route("/rezeptbild/<int:rid>")
def rezept_bild(rid):
    from flask import send_from_directory
    return send_from_directory(REZEPT_DIR, f"rezept_{rid}.jpg", max_age=86400 * 30)


@app.route("/essen", methods=["GET", "POST"])
@login_required
def essen_seite():
    """Essensplan: alle sehen und wünschen, Eltern planen, pflegen Rezepte und schicken die Einkaufsliste."""
    from datetime import timedelta
    eltern = current_user.ist_eltern
    con = db.verbindung()
    plan_verbinden(con)   # test003 (18.11.): Freitext → passendes Rezept
    einkauf = ""
    if request.method == "POST":
        aktion = request.form.get("aktion", "")
        if request.form.get("einkauf_tag"):   # 24.11.2026: 🛒-Knopf im Tagesformular (das schickt sonst „planen“)
            aktion = "einkauf_tag"
        rid = request.form.get("rezept_id", "")
        text = request.form.get("text", "").strip()[:60]
        if aktion == "planen" and eltern:
            datum = request.form.get("datum", "")[:10]
            if rid.isdigit() or text:
                con.execute("INSERT OR REPLACE INTO essen_plan (datum, rezept_id, text) VALUES (?, ?, ?)",
                            (datum, int(rid) if rid.isdigit() else None, "" if rid.isdigit() else text))
                flash("Essen eingeplant.")
            else:
                con.execute("DELETE FROM essen_plan WHERE datum = ?", (datum,))
                flash("Tag geleert.")
        elif aktion == "wunsch":
            if rid.isdigit() or text:
                con.execute("INSERT INTO essen_wuensche (person_id, rezept_id, text, erstellt) VALUES (?, ?, ?, ?)",
                            (current_user.id, int(rid) if rid.isdigit() else None, "" if rid.isdigit() else text,
                             datetime.now().isoformat(timespec="minutes")))
                was = text
                if rid.isdigit():
                    z = con.execute("SELECT titel FROM rezepte WHERE id = ?", (int(rid),)).fetchone()
                    was = z["titel"] if z else "ein Rezept"
                if not eltern:  # Eltern bekommen Bescheid aufs Handy
                    ntfy_senden("💭 Essenswunsch", f"{current_user.name} wünscht sich: {was}")
                flash("Wunsch gespeichert – mal sehen, wann es das gibt! 😋")
            else:
                flash("Bitte ein Rezept auswählen oder etwas eintippen.")
        elif aktion == "wunsch_weg":
            wid = request.form.get("wunsch_id", "")
            if eltern:
                con.execute("DELETE FROM essen_wuensche WHERE id = ?", (wid,))
            else:
                con.execute("DELETE FROM essen_wuensche WHERE id = ? AND person_id = ?", (wid, current_user.id))
        elif aktion == "wunsch_einplanen" and eltern:
            w = con.execute("SELECT * FROM essen_wuensche WHERE id = ?", (request.form.get("wunsch_id", ""),)).fetchone()
            datum = request.form.get("datum", "")[:10]
            if w and datum:
                con.execute("INSERT OR REPLACE INTO essen_plan (datum, rezept_id, text) VALUES (?, ?, ?)",
                            (datum, w["rezept_id"], w["text"] or ""))
                con.execute("DELETE FROM essen_wuensche WHERE id = ?", (w["id"],))
                flash("Wunsch eingeplant. 🎉")
        elif aktion == "einkauf_tag" and eltern:   # 24.11.2026 (Wunsch): 🛒 je Tag – Zutaten dieses Rezepts auf die Einkaufsliste
            plan_verbinden(con)
            z = con.execute("SELECT r.titel, r.zutaten FROM essen_plan e JOIN rezepte r ON r.id = e.rezept_id WHERE e.datum = ?",
                            (request.form.get("datum", "")[:10],)).fetchone()
            teile = [t.strip(" -•	") for t in ((z["zutaten"] if z else "") or "").splitlines() if t.strip(" -•	")]
            if teile:
                n = einkauf_hinzufuegen(teile, z["titel"])
                flash(f"🛒 {n} Zutaten für „{z['titel']}“ auf die Einkaufsliste gesetzt.")
            else:
                flash("Für dieses Essen sind keine Zutaten hinterlegt.")
        elif aktion == "einkauf" and eltern:
            plan_verbinden(con)   # test003 (18.11.): auch frisch geplanter Freitext bringt seine Zutaten mit
            n = int(request.form.get("tage", "7")) if request.form.get("tage", "7").isdigit() else 7
            heute = date.today()
            zeilen = con.execute("SELECT e.datum, r.titel, r.zutaten FROM essen_plan e JOIN rezepte r ON r.id = e.rezept_id "
                                 "WHERE e.datum BETWEEN ? AND ? ORDER BY e.datum",
                                 (heute.isoformat(), (heute + timedelta(days=n - 1)).isoformat())).fetchall()
            # gleiche Zutaten zusammenfassen (ohne Groß-/Kleinschreibung), Reihenfolge bleibt
            menge = {}
            for z in zeilen:
                for teil in (z["zutaten"] or "").splitlines():
                    teil = teil.strip(" -•\t")
                    if teil:
                        k = teil.lower()
                        menge.setdefault(k, [teil, 0])[1] += 1
            if menge:
                alle = [t for t, n2 in menge.values() for _ in range(n2)]  # Schritt 191: sammeln statt senden
                n = einkauf_hinzufuegen(alle, ", ".join(z["titel"] for z in zeilen))
                flash(f"🛒 {n} Zutaten aus {len(zeilen)} Gerichten auf die Einkaufsliste gesetzt.")
            else:
                flash("In diesem Zeitraum sind keine Rezepte mit Zutaten geplant.")
        con.commit()
        if not einkauf:
            con.close()
            return redirect(url_for("essen_seite"))
    # Seite aufbauen
    heute = date.today()
    karte = essen_karte(heute, heute + timedelta(days=6))  # test003: nur eine Woche
    tage = []
    for i in range(7):  # test003: nur eine Woche
        d = heute + timedelta(days=i)
        tage.append({"datum": d, "iso": d.isoformat(), "kurz": WOCHENTAGE_KURZ[d.weekday()], "heute": i == 0,
                     "essen": karte.get(d.isoformat())})
    rezepte = _rezepte_liste(con)
    wuensche = con.execute("SELECT w.*, p.name AS pname, p.emoji AS pemoji, p.farbe, r.titel AS rtitel, r.emoji AS remoji "
                           "FROM essen_wuensche w JOIN personen p ON p.id = w.person_id "
                           "LEFT JOIN rezepte r ON r.id = w.rezept_id ORDER BY w.id DESC").fetchall()
    con.close()
    return render_template("essen.html", tage=tage, rezepte=rezepte, wuensche=wuensche, eltern=eltern, einkauf=einkauf)


@app.route("/rezept/<rid>", methods=["GET", "POST"])
@login_required
def rezept_seite(rid):
    """Rezept ansehen (alle) bzw. anlegen/bearbeiten/löschen (Eltern). rid = Zahl oder 'neu'."""
    from flask import abort
    eltern = current_user.ist_eltern
    con = db.verbindung()
    r = None
    if rid != "neu":
        if not rid.isdigit():
            abort(404)
        r = con.execute("SELECT * FROM rezepte WHERE id = ?", (int(rid),)).fetchone()
        if not r:
            con.close()
            abort(404)
    elif not eltern:
        abort(403)
    if request.method == "POST":
        if not eltern:
            abort(403)
        if request.form.get("einkauf") and r:  # Schritt 186: angehakte Zutaten aufs Handy
            dinge = [z.strip() for z in request.form.getlist("z") if z.strip()]
            if dinge:
                n = einkauf_hinzufuegen(dinge, r["titel"])  # Schritt 191: sammeln statt sofort senden
                flash(f"🛒 {n} Zutaten auf die Einkaufsliste gesetzt.")
            else:
                flash("Bitte mindestens eine Zutat anhaken.")
            con.close()
            return redirect(f"/rezept/{r['id']}")
        if request.form.get("loeschen") and r:
            con.execute("DELETE FROM rezepte WHERE id = ?", (r["id"],))
            con.execute("DELETE FROM essen_plan WHERE rezept_id = ?", (r["id"],))
            con.execute("UPDATE essen_wuensche SET rezept_id = NULL, text = ? WHERE rezept_id = ?", (r["titel"], r["id"]))
            con.commit()
            con.close()
            flash(f"„{r['titel']}“ gelöscht.")
            return redirect(url_for("essen_seite"))
        f = request.form
        werte = (f.get("titel", "").strip()[:80] or "Rezept", (f.get("rz_emoji") or f.get("emoji", "")).strip()[:8] or "🍽",
                 f.get("zutaten", "").strip()[:5000], f.get("anleitung", "").strip()[:20000],
                 f.get("quelle", "").strip()[:500], f.get("portionen", "").strip()[:30])
        if r:
            con.execute("UPDATE rezepte SET titel=?, emoji=?, zutaten=?, anleitung=?, quelle=?, portionen=? WHERE id=?", werte + (r["id"],))
            neu_id = r["id"]
        else:
            neu_id = con.execute("INSERT INTO rezepte (titel, emoji, zutaten, anleitung, quelle, portionen) VALUES (?,?,?,?,?,?)", werte).lastrowid
        datei = request.files.get("bild")
        if datei and datei.filename:
            v = _rezeptfoto_speichern(neu_id, datei=datei)
            if v:
                con.execute("UPDATE rezepte SET bild = ? WHERE id = ?", (v, neu_id))
            else:
                flash("Das Foto konnte nicht gelesen werden (bitte JPG oder PNG).")
        con.commit()
        con.close()
        flash("Rezept gespeichert. 👩‍🍳")
        return redirect(f"/rezept/{neu_id}")
    daten = {**dict(r), "bild_url": rezept_bild_url(r)} if r else {"id": None, "emoji": "🍽"}
    con.close()
    return render_template("rezept.html", r=daten, eltern=eltern)


# ⚠ HINWEIS (Neuordnung 7b, 26.11.2026): „rezept_import“ wird beim Start ersetzt durch bereich_essen._rezept_import_neu (Rezept-Import). Änderungen DORT machen.
@app.route("/rezept/import", methods=["POST"])
@login_required
def rezept_import():
    """Rezept von einer Webseite holen (Chefkoch & Co.) - liest die eingebetteten Rezeptdaten (schema.org/Recipe)."""
    import json
    import re
    import html as htmlmod
    import urllib.request
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    url = request.form.get("url", "").strip()
    if not url.startswith(("http://", "https://")):
        flash("Bitte einen vollständigen Link einfügen.")
        return redirect(url_for("essen_seite"))
    kopf = {"User-Agent": "Mozilla/5.0 (X11; Linux) Familienkalender", "Accept-Language": "de-DE,de;q=0.9"}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=kopf), timeout=15) as antwort:
            seite = antwort.read(3_000_000).decode("utf-8", "replace")
    except Exception:
        flash("Die Seite konnte nicht geladen werden. Stimmt der Link?")
        return redirect(url_for("essen_seite"))

    # alle JSON-LD-Blöcke durchsuchen und das Rezept finden (auch in Listen oder "@graph")
    def finden(obj):
        if isinstance(obj, list):
            for x in obj:
                f = finden(x)
                if f:
                    return f
        elif isinstance(obj, dict):
            typ = obj.get("@type")
            if typ == "Recipe" or (isinstance(typ, list) and "Recipe" in typ):
                return obj
            if "@graph" in obj:
                return finden(obj["@graph"])
        return None
    rezept = None
    for block in re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', seite, re.S | re.I):
        try:
            rezept = finden(json.loads(block.strip()))
        except Exception:
            continue
        if rezept:
            break
    if not rezept:
        flash("Auf dieser Seite wurde kein Rezept gefunden.")
        return redirect(url_for("essen_seite"))

    def text(x):
        return htmlmod.unescape(re.sub(r"<[^>]+>", "", str(x or ""))).strip()
    schritte = rezept.get("recipeInstructions") or ""
    if isinstance(schritte, list):  # Liste aus Schritten (oder Abschnitten mit Schritten)
        teile = []
        for s in schritte:
            if isinstance(s, dict) and s.get("itemListElement"):
                teile += [text(t.get("text") if isinstance(t, dict) else t) for t in s["itemListElement"]]
            else:
                teile.append(text(s.get("text") if isinstance(s, dict) else s))
        anleitung = "\n\n".join(t for t in teile if t)
    else:
        anleitung = text(schritte)
    zutaten = "\n".join(text(z) for z in (rezept.get("recipeIngredient") or []) if text(z))
    portionen = rezept.get("recipeYield")
    if isinstance(portionen, list):
        portionen = portionen[0] if portionen else ""
    titel = text(rezept.get("name"))[:80] or "Rezept"
    con = db.verbindung()
    rid = con.execute("INSERT INTO rezepte (titel, emoji, zutaten, anleitung, quelle, portionen) VALUES (?,?,?,?,?,?)",
                      (titel, "🍽", zutaten[:5000], anleitung[:20000], url[:500], text(portionen)[:30])).lastrowid
    # Foto mitnehmen
    bild = rezept.get("image")
    if isinstance(bild, list):
        bild = bild[0] if bild else None
    if isinstance(bild, dict):
        bild = bild.get("url")
    if isinstance(bild, str) and bild.startswith("http"):
        try:
            with urllib.request.urlopen(urllib.request.Request(bild, headers=kopf), timeout=15) as b:
                v = _rezeptfoto_speichern(rid, bild_daten=b.read(8_000_000))
            if v:
                con.execute("UPDATE rezepte SET bild = ? WHERE id = ?", (v, rid))
        except Exception:
            pass
    con.commit()
    con.close()
    flash(f"„{titel}“ übernommen. Prüf kurz die Angaben und wähle ein passendes Emoji. 👩‍🍳")
    return redirect(f"/rezept/{rid}")



# ===== Schritt 190: Einfärben =====
PERS_SCHLUESSEL = PERS_SCHLUESSEL + ("heute_fuellung", "pers_farbig")


def heute_fuellung():
    """Wie kräftig "heute" eingefärbt wird: aus, leicht (Standard), kraeftig."""
    f = _persoenlich("heute_fuellung") or _allgemein("heute_fuellung")
    return f if f in ("aus", "leicht", "kraeftig") else "leicht"


def pers_farbig():
    """Termine/Spalten in der Personenfarbe einfärben? '1' (Standard) oder '0'."""
    f = _persoenlich("pers_farbig") or _allgemein("pers_farbig")
    return f if f in ("0", "1") else "1"


app.jinja_env.globals.update(heute_fuellung=heute_fuellung, pers_farbig=pers_farbig)


# ===== Schritt 191: Einkaufsliste =====
import re as _re_ek
EK_MUSTER = _re_ek.compile(r"^\s*(\d+(?:[.,]\d+)?|½|¼|¾)\s*(kg|g|mg|l|ml|cl|dl|EL|TL|Msp\.?|Prisen?|Pck\.?|Päckchen|Becher|Dosen?|Bund|Zehen?|Scheiben?|Stück|Stk\.?|Tassen?|Gläser|Glas|Liter)?\.?\s+(.+)$", _re_ek.I)
EK_BRUCH = {"½": 0.5, "¼": 0.25, "¾": 0.75}


def einkauf_tabelle():
    con = db.verbindung()
    con.execute("CREATE TABLE IF NOT EXISTS einkauf (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, menge REAL, "
                "einheit TEXT, anzahl INTEGER NOT NULL DEFAULT 1, quelle TEXT, erledigt INTEGER NOT NULL DEFAULT 0, erstellt TEXT)")
    con.commit()
    con.close()


einkauf_tabelle()


def _ek_zerlegen(text):
    """'400 g Mehl' -> (400.0, 'g', 'Mehl'); 'Milch' -> (None, '', 'Milch')."""
    m = EK_MUSTER.match(text)
    if not m:
        return None, "", text.strip()
    zahl = m.group(1)
    menge = EK_BRUCH.get(zahl) or float(zahl.replace(",", "."))
    return menge, (m.group(2) or ""), m.group(3).strip()


def _ek_zahl(x):
    return str(int(x)) if x == int(x) else f"{x:.1f}".replace(".", ",")


def einkauf_hinzufuegen(texte, quelle=""):
    """Dinge auf die Liste setzen; Gleiches (Name + Einheit) wird zusammengefasst. Gibt die Anzahl zurück."""
    con = db.verbindung()
    n = 0
    for t in texte:
        t = (t or "").strip(" -•\t")[:120]
        if not t:
            continue
        menge, einheit, name = _ek_zerlegen(t)
        alt = con.execute("SELECT * FROM einkauf WHERE erledigt = 0 AND lower(name) = lower(?) AND lower(coalesce(einheit,'')) = lower(?)",
                          (name, einheit)).fetchone()
        if alt:
            q = alt["quelle"] or ""
            if quelle and quelle not in q.split(", "):
                q = (q + ", " + quelle).strip(", ")
            if menge is not None and alt["menge"] is not None:
                con.execute("UPDATE einkauf SET menge = menge + ?, quelle = ? WHERE id = ?", (menge, q[:200], alt["id"]))
            else:
                con.execute("UPDATE einkauf SET anzahl = anzahl + 1, quelle = ? WHERE id = ?", (q[:200], alt["id"]))
        else:
            con.execute("INSERT INTO einkauf (name, menge, einheit, quelle, erstellt) VALUES (?, ?, ?, ?, ?)",
                        (name, menge, einheit, quelle[:200], datetime.now().isoformat(timespec="minutes")))
        n += 1
    con.commit()
    con.close()
    return n


def _ek_anzeige(z):
    teile = []
    if z["menge"] is not None:
        teile.append(_ek_zahl(z["menge"]) + (" " + z["einheit"] if z["einheit"] else ""))
    teile.append(z["name"])
    s = " ".join(teile)
    return s + (f" ({z['anzahl']}×)" if z["anzahl"] > 1 else "")


EINKAUF_KINDER_SCHALTER = "einkauf_kinder_duerfen"   # 29.11.2026 (Idee #8): Standard „0“ = nur Eltern


def einkauf_darf_steuern(person=None):
    """Darf diese Person Gerichte übernehmen und die Liste schicken? Eltern immer, Kinder nur bei Schalter „1“."""
    person = person or current_user
    return bool(person.ist_eltern) or einst_wert(EINKAUF_KINDER_SCHALTER, "0") == "1"


@app.route("/einkauf", methods=["GET", "POST"])
@login_required
def einkauf_seite():
    """Einkaufsliste: alle dürfen ergänzen und abhaken, Eltern (oder Kinder per Schalter) schicken sie aufs Handy."""
    eltern = current_user.ist_eltern
    darf_senden = einkauf_darf_steuern()
    con = db.verbindung()
    if request.method == "POST":
        aktion = request.form.get("aktion", "")
        eid = request.form.get("id", "")
        if aktion == "senden" and not darf_senden:   # 29.11.2026: klare Absage statt stillem Zurückleiten
            from flask import abort
            con.close()
            abort(403)
        if aktion == "neu":
            texte = [x for x in _re_ek.split(r"[,\n;]", request.form.get("text", "")) if x.strip()]
            con.close()
            n = einkauf_hinzufuegen(texte)
            flash(f"🛒 {n} {'Ding' if n == 1 else 'Dinge'} hinzugefügt.")
            return redirect(url_for("einkauf_seite"))
        if aktion == "haken" and eid.isdigit():
            con.execute("UPDATE einkauf SET erledigt = 1 - erledigt WHERE id = ?", (int(eid),))
        elif aktion == "weg" and eid.isdigit():
            con.execute("DELETE FROM einkauf WHERE id = ?", (int(eid),))
        elif aktion == "aufraeumen":
            con.execute("DELETE FROM einkauf WHERE erledigt = 1")
        elif aktion == "leeren" and eltern:
            con.execute("DELETE FROM einkauf")
            flash("Liste geleert.")
        elif aktion == "senden":
            offen = con.execute("SELECT * FROM einkauf WHERE erledigt = 0 ORDER BY id").fetchall()
            if offen:
                # test003: mehrere Personen einzeln anwählbar (oder ganze Familie)
                an = request.form.getlist("an") or ["familie"]
                text = "\n".join("☐ " + _ek_anzeige(z) for z in offen)
                ziele = [(None, "die Familie")] if "familie" in an else \
                    [(k["kanal"], k["name"]) for k in ntfy_kanaele() if str(k["id"]) in an]
                if not ziele:
                    flash("Bitte mindestens eine Person anhaken.")
                else:
                    ok = [wer for kanal, wer in ziele if ntfy_senden("🛒 Einkaufsliste", text, kanal=kanal)]
                    fehl = [wer for _, wer in ziele if wer not in ok]
                    flash((f"📲 Liste an {', '.join(ok)} geschickt." if ok else "") +
                          (f" Nicht geklappt bei: {', '.join(fehl)}." if fehl else ""))
            else:
                flash("Die Liste ist leer – nichts zu schicken.")
        con.commit()
        con.close()
        return redirect(url_for("einkauf_seite"))
    zeilen = [{**dict(z), "anzeige": _ek_anzeige(z)} for z in con.execute("SELECT * FROM einkauf ORDER BY id").fetchall()]
    con.close()
    return render_template("einkauf.html", offen=[z for z in zeilen if not z["erledigt"]],
                           erledigt=[z for z in zeilen if z["erledigt"]], eltern=eltern, darf_senden=darf_senden,
                           kanaele=ntfy_kanaele() if darf_senden else [])


# ===== Schritt 193: Überfällige Aufgaben werden immer dringlicher =====
MAHN_STD = {"m1_an": "1", "m1_std": "0", "m2_an": "1", "m2_std": "3", "m2_kind": "1",
            "m3_an": "1", "m3_std": "24", "m3_kind": "1", "m3_eltern": "1", "ohne_uhr": "18:00",
            "text": "Ey, {name} hat die Aufgabe „{aufgabe}“ nicht gemacht! 😠"}
GESCHUETZT = GESCHUETZT + ("/mahnung",)


def mahn_einst():
    """Einstellungen der Mahnstufen (familienweit)."""
    con = db.verbindung()
    w = {z["schluessel"][6:]: z["wert"] for z in con.execute(
        "SELECT schluessel, wert FROM einstellungen WHERE schluessel LIKE 'mahn\\_%' ESCAPE '\\'").fetchall()}
    con.close()
    return {k: w.get(k, v) for k, v in MAHN_STD.items()}


# ⚠ HINWEIS (Neuordnung 7b, 26.11.2026): „mahn_liste“ wird beim Start ersetzt durch neu_funktionen.mahn_liste_neu (Aufgaben: Schlummern). Änderungen DORT machen.
def mahn_liste(e=None):
    """Alle überfälligen offenen Aufgaben mit ihrer Stufe (0 = noch keine Stufe erreicht)."""
    e = e or mahn_einst()
    jetzt = datetime.now()
    con = db.verbindung()
    zeilen = con.execute("SELECT a.id, a.titel, a.faellig, a.uhrzeit, a.person_id, p.name, p.emoji AS pemoji, p.rolle "
                         "FROM aufgaben a JOIN personen p ON p.id = a.person_id "
                         "WHERE a.erledigt = 0 AND a.faellig <= ?", (date.today().isoformat(),)).fetchall()
    con.close()
    liste = []
    for z in zeilen:
        try:
            uhr = (z["uhrzeit"] or e["ohne_uhr"] or "18:00")[:5]
            faellig = datetime.fromisoformat(f"{z['faellig']}T{uhr}")
        except ValueError:
            continue
        std = (jetzt - faellig).total_seconds() / 3600
        if std <= 0:
            continue
        stufe = 0
        for s in (1, 2, 3):
            try:
                ab = float(e[f"m{s}_std"] or 0)
            except ValueError:
                ab = 0
            if e[f"m{s}_an"] == "1" and std >= ab:
                stufe = s
        tage, rest = divmod(int(std), 24)
        liste.append({**dict(z), "stufe": stufe, "stunden": std, "faellig_zeit": faellig,
                      "ueber_text": (f"{tage} Tag{'en' if tage > 1 else ''} " if tage else "") + f"{rest} Std."})
    return sorted(liste, key=lambda x: -x["stunden"])


def mahn_stufen():
    """Für die Anzeige: {"aufgaben": {id: stufe}, "personen": {pid: höchste stufe}} - einmal pro Seitenaufruf."""
    from flask import g as fg
    if hasattr(fg, "_mahn"):
        return fg._mahn
    erg = {"aufgaben": {}, "personen": {}}
    try:
        for m in mahn_liste():
            if m["stufe"]:
                erg["aufgaben"][m["id"]] = m["stufe"]
                erg["personen"][m["person_id"]] = max(erg["personen"].get(m["person_id"], 0), m["stufe"])
    except Exception:
        pass
    fg._mahn = erg
    return erg


def mahn_gruppe(gruppe):
    """Höchste Stufe der offenen Aufgaben einer Aufgaben-Gruppe (für die Kachel)."""
    ms = mahn_stufen()["aufgaben"]
    return max((ms.get(x["id"], 0) for x in gruppe.get("aufgaben", []) if not x.get("erledigt")), default=0)


app.jinja_env.globals.update(mahn_stufen=mahn_stufen, mahn_gruppe=mahn_gruppe, mahn_liste=mahn_liste)


def mahnung_versenden():
    """Läuft jede Minute (über erinnerung_senden.py): Nachrichten für Stufe 2 und 3, jeweils nur einmal."""
    if not ntfy_einstellungen()["aktiv"]:
        return 0
    e = mahn_einst()
    kanaele = ntfy_kanaele()
    eltern = [k for k in kanaele if k["rolle"] == "eltern"]
    con = db.verbindung()
    con.execute("CREATE TABLE IF NOT EXISTS ntfy_gesendet (schluessel TEXT PRIMARY KEY, "
                "zeit TEXT NOT NULL DEFAULT (datetime('now','localtime')))")
    n = 0

    def einmal(schl, titel, text, wichtig, kanal):
        nonlocal n
        if con.execute("SELECT 1 FROM ntfy_gesendet WHERE schluessel = ?", (schl,)).fetchone():
            return
        if ntfy_senden(titel, text, wichtig, kanal):
            con.execute("INSERT OR IGNORE INTO ntfy_gesendet (schluessel) VALUES (?)", (schl,))
            con.commit()
            n += 1
    for m in mahn_liste(e):
        kind = [k for k in kanaele if k["id"] == m["person_id"]]
        basis = f"mahn|{m['id']}|{m['faellig']}"
        if m["stufe"] >= 2 and e["m2_kind"] == "1" and kind:
            einmal(basis + "|2", "⏰ Aufgabe überfällig!", f"„{m['titel']}“ wartet noch – bitte jetzt erledigen! 😠", False, kind[0]["kanal"])
        if m["stufe"] >= 3:
            if e["m3_kind"] == "1" and kind:
                einmal(basis + "|3k", "🚨 Jetzt aber schnell!",
                       f"„{m['titel']}“ ist seit {m['ueber_text']} überfällig. Die Eltern wissen Bescheid! 😡", True, kind[0]["kanal"])
            if e["m3_eltern"] == "1" and m["rolle"] != "eltern":
                text = (e["text"] or MAHN_STD["text"]).replace("{name}", m["name"]).replace("{aufgabe}", m["titel"])
                for k in eltern:
                    einmal(basis + f"|3e{k['id']}", "😠 Aufgabe nicht gemacht", text + f" (seit {m['ueber_text']})", True, k["kanal"])
    con.close()
    return n


@app.route("/mahnung", methods=["GET", "POST"])
@login_required
def mahnung_seite():
    """Einstellseite (nur Eltern): Stufen, Zeiten und Nachrichten für überfällige Aufgaben."""
    from flask import abort
    if not current_user.ist_eltern:
        abort(403)
    if request.method == "POST":
        f = request.form
        werte = {}
        for k in ("m1_an", "m2_an", "m2_kind", "m3_an", "m3_kind", "m3_eltern"):
            werte[k] = "1" if f.get(k) else "0"
        for k in ("m1_std", "m2_std", "m3_std"):
            v = f.get(k, "0").strip()
            werte[k] = v if v.replace(".", "", 1).isdigit() else MAHN_STD[k]
        uhr = f.get("ohne_uhr", "18:00")[:5]
        werte["ohne_uhr"] = uhr if len(uhr) == 5 and uhr[2] == ":" else "18:00"
        werte["text"] = f.get("text", "").strip()[:160] or MAHN_STD["text"]
        con = db.verbindung()
        for k, v in werte.items():
            con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", ("mahn_" + k, v))
        con.commit()
        con.close()
        flash("Mahnstufen gespeichert. 😈")
        return redirect(url_for("mahnung_seite"))
    return render_template("mahnung.html", e=mahn_einst(), liste=mahn_liste())



# ---------- Schritt 222: Essen und Fotos vom Handy aus ----------
from flask import jsonify  # JSON-Antworten fürs Handy
def _quadrat_foto(datei, pfad, groesse=300):
    """Foto drehen (EXIF), quadratisch zuschneiden und als JPG speichern. True = hat geklappt."""
    try:
        from PIL import Image, ImageOps
        img = ImageOps.exif_transpose(Image.open(datei.stream)).convert("RGB")
        FOTO_DIR.mkdir(parents=True, exist_ok=True)
        ImageOps.fit(img, (groesse, groesse)).save(pfad, "JPEG", quality=85)
        return True
    except Exception:
        return False


def handy_geburtstage():
    """Kurze Liste aller Geburtstage (id, name, emoji) für die Foto-Auswahl auf dem Handy."""
    con = db.verbindung()
    try:
        return [dict(g) for g in con.execute("SELECT id, name, emoji FROM geburtstage ORDER BY name").fetchall()]
    except Exception:
        return []
    finally:
        con.close()


@app.route("/schnell/mehr", methods=["POST"])
@login_required
def schnell_mehr():
    """art=essen: Rezept neu / vorhanden / freier Text, optional an einem Tag einplanen.
       art=foto : Foto(s) für Bildschirmschoner, Profilbild, Geburtstag oder Rezept. Antwort als JSON."""
    if not current_user.ist_eltern:
        return jsonify({"ok": False, "fehler": "Nur für Eltern."}), 403
    f, art = request.form, request.form.get("art", "")
    jetzt = datetime.now().strftime("%Y%m%d%H%M%S")      # Versionsnummer, damit das neue Bild sofort angezeigt wird

    if art == "essen":
        wahl = f.get("rezept_id", "")
        datum = None
        if f.get("datum"):
            try:
                datum = date.fromisoformat(f.get("datum")[:10]).isoformat()
            except ValueError:
                return jsonify({"ok": False, "fehler": "Bitte ein gültiges Datum wählen."})
        con = db.verbindung()
        try:
            rid, text, name = None, "", ""
            if wahl == "neu":                                   # ganz neues Rezept anlegen
                name = f.get("rname", "").strip()[:80]
                if not name:
                    return jsonify({"ok": False, "fehler": "Bitte einen Namen für das Essen eingeben."})
                rid = con.execute("INSERT INTO rezepte (titel, emoji, zutaten, anleitung, quelle, portionen) VALUES (?,?,?,?,?,?)",
                                  (name, (f.get("remoji") or "").strip()[:8] or "🍽", f.get("zutaten", "").strip()[:5000],
                                   f.get("anleitung", "").strip()[:20000], "", "")).lastrowid
                datei = request.files.get("rbild")
                if datei and datei.filename:
                    v = _rezeptfoto_speichern(rid, datei=datei)
                    if v:
                        con.execute("UPDATE rezepte SET bild = ? WHERE id = ?", (v, rid))
            elif wahl.isdigit():                                # vorhandenes Rezept
                rid = int(wahl)
                zeile = con.execute("SELECT titel FROM rezepte WHERE id = ?", (rid,)).fetchone()
                name = zeile["titel"] if zeile else "Rezept"
            elif wahl == "frei":                                # nur ein Stichwort, z. B. "Reste"
                text = name = f.get("ftext", "").strip()[:60]
                if not text:
                    return jsonify({"ok": False, "fehler": "Bitte etwas eintragen (z. B. Reste)."})
            if datum:                                           # einplanen (ersetzt, was dort stand)
                con.execute("INSERT OR REPLACE INTO essen_plan (datum, rezept_id, text) VALUES (?, ?, ?)", (datum, rid, text))
            elif wahl != "neu":
                return jsonify({"ok": False, "fehler": "Bitte einen Tag wählen."})
            con.commit()
        finally:
            con.close()
        protokoll("hat Essen eingetragen", None, name)          # erst nach dem Speichern
        return jsonify({"ok": True, "meldung": "🍽 " + (name + " eingeplant" if datum else name + " als Rezept gespeichert")})

    if art == "foto":
        ziel = f.get("ziel", "diashow")
        dateien = [d for d in request.files.getlist("fotos") if d and d.filename]
        if not dateien:
            return jsonify({"ok": False, "fehler": "Bitte ein Foto auswählen."})
        con = db.verbindung()
        try:
            if ziel == "diashow":                               # Bildschirmschoner: alle gewählten Fotos
                from PIL import Image, ImageOps
                pos = con.execute("SELECT COALESCE(MAX(position), 0) FROM diashow_fotos").fetchone()[0]
                ok = 0
                for d in dateien:
                    try:
                        img = ImageOps.exif_transpose(Image.open(d.stream)).convert("RGB")
                    except Exception:
                        continue
                    pos += 1
                    fid = con.execute("INSERT INTO diashow_fotos (position) VALUES (?)", (pos,)).lastrowid
                    FOTO_DIR.mkdir(parents=True, exist_ok=True)
                    img.thumbnail((1920, 1080)); img.save(FOTO_DIR / f"diashow_{fid}.jpg", "JPEG", quality=85)
                    img.thumbnail((320, 320)); img.save(FOTO_DIR / f"diashow_{fid}_t.jpg", "JPEG", quality=80)
                    ok += 1
                if not ok:
                    return jsonify({"ok": False, "fehler": "Das Foto konnte nicht gelesen werden."})
                meldung = f"🖼 {ok} Foto(s) für den Bildschirmschoner"
            elif ziel[:2] in ("p:", "g:", "r:") and ziel[2:].isdigit():
                nr, d = int(ziel[2:]), dateien[0]
                if ziel[0] == "p":                              # Profilbild
                    if not _quadrat_foto(d, FOTO_DIR / f"profil_{nr}.jpg"):
                        return jsonify({"ok": False, "fehler": "Das Foto konnte nicht gelesen werden."})
                    con.execute("UPDATE personen SET bild = ? WHERE id = ?", (jetzt, nr))
                    meldung = "👤 Profilbild gespeichert"
                elif ziel[0] == "g":                            # Geburtstagsfoto
                    if not _quadrat_foto(d, FOTO_DIR / f"geburtstag_{nr}.jpg"):
                        return jsonify({"ok": False, "fehler": "Das Foto konnte nicht gelesen werden."})
                    con.execute("UPDATE geburtstage SET bild = ? WHERE id = ?", (jetzt, nr))
                    meldung = "🎂 Geburtstagsfoto gespeichert"
                else:                                           # Rezeptfoto
                    v = _rezeptfoto_speichern(nr, datei=d)
                    if not v:
                        return jsonify({"ok": False, "fehler": "Das Foto konnte nicht gelesen werden."})
                    con.execute("UPDATE rezepte SET bild = ? WHERE id = ?", (v, nr))
                    meldung = "🍽 Rezeptfoto gespeichert"
            else:
                return jsonify({"ok": False, "fehler": "Bitte auswählen, wofür das Foto ist."})
            con.commit()
        finally:
            con.close()
        protokoll("hat ein Foto hochgeladen", None, meldung)
        return jsonify({"ok": True, "meldung": meldung})

    return jsonify({"ok": False, "fehler": "Unbekannte Art."})


def ferien_emoji(name):
    """test003 (18.11.): je Ferienart ein Emoji, das es auch bewegt gibt (🏖 hat keine Animation)."""
    n = (name or "").lower()
    for wort, e in (("weihnacht", "⛄"), ("winter", "❄️"), ("oster", "🐣"), ("pfingst", "🌷"), ("sommer", "😎"), ("herbst", "🍂")):
        if wort in n:
            return e
    return "🥳"


# FamilyOS: Handy-Nachrichten zusätzlich an Alexa/Lautsprecher, Wächter-Filter (nur wenn in den Einstellungen eingeschaltet)
familyos.alexa_einhaengen(globals())

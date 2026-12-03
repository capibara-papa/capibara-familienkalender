"""test003: Funktionen des neuen FamilyOS im alten Familienkalender (Auftrag 14.11.2026).

ZWECK:          Bringt alles, was nur das neue FamilyOS konnte, in Seiten im Stil des alten Kalenders
                (basis.html, Karten, Knöpfe). Die Logik und alle Regeln stecken bereits im FamilyOS-Server
                (/api/v1, mit 134 Tests geprüft) – die neuen Seiten benutzen ihn über static/neu.js.
VERANTWORTUNG:  - Brücke: Wer im alten Kalender angemeldet ist, ist automatisch auch bei /api/v1 angemeldet.
                - Neue Seiten (/schule, …) und ihre Einträge in der linken Leiste und im Einstellungs-Menü.
ZUSAMMENSPIEL:  wsgi_test003.py lädt dieses Modul; templates/neu_*.html; static/neu.js; familyos/*.py.
ERSETZT:        Viele Funktionen aus app.py werden hier überschrieben (A.funktion = …) oder als Jinja-Global neu gesetzt –
                wer etwas in app.py sucht, sollte auch hier nachsehen. Überblick über das Ganze: ARCHITEKTUR.md.
WICHTIG (seit 19.11.): Seitenwechsel ohne Neuladen + Live-Kanal (/live) – neue Tabellen mit sichtbaren Daten in
                LIVE_TABELLEN eintragen; keine Zufallswerte ins HTML (sonst „ändert“ sich jede Seite ständig).

INHALT (Abschnitte in der Reihenfolge der Datei – jeder beginnt mit einer Linie „# ----“ und dieser Überschrift):
  - Brücke: alte Anmeldung → Sitzung der neuen Schnittstelle
  - 1. Schule: Stundenplan, Hausaufgaben, Packliste, Packregeln
  - 2. Essen-Extras: Anzeige im Wochenkalender (Foto+Schrift / nur Schrift / nur Bild)
  - 3. Terminvorschläge der Kinder (Kinder-Termin-Gesetz: Eltern geben frei)
  - 5. Aufgaben: Schlummern (die Mahnstufen des alten Kalenders sind die Ampel)
  - 6. Gäste-Modus (Oma/Opa/Babysitter ohne Konto), Hinweis-Karten, Nachrichten von Gästen
  - 7. Wer darf was? (Rechte je Rolle/Person) und Module an/aus
  - 8. Musik (MP3-Bibliothek mit Cover, Abspielen; MP3s bewusst nicht in der Sicherung)
  - 9. Ideen-Kasten (Wünsche an Papa, mit Stand und Antwort)
  - 10. Elternbrief-Scan (Foto/PDF → Text → Terminvorschläge zum Übernehmen)
  - 11b. Putzmodus: Bildschirm kurz sperren zum Abwischen
  - 15. Animierte Hintergründe (gleiche Pakete und Einstellungen wie die FamilyOS-App)
  - 16. Rezept-Browser: Chefkoch im Kalender durchsuchen, Rezept ansehen, mit einem Tipp übernehmen
  - 17. Suche in den Einstellungen (Seiten, Beschreibungen, Stichwörter – Unterpunkte liest die Seite selbst ein)
  - 18. Musik: Ordner und Art (Musik / Hörspiel) – eigene kleine Tabelle, FamilyOS-Daten bleiben unverändert
  - 19. Kurznachrichten Kinder ↔ Eltern (max. 100 Zeichen, Empfänger wählbar)
  - 20. Bildschirmschoner: Bildquellen frei kombinierbar
  - 21. ntfy-Kanal je Person als QR-Code (jede Person – auch neu angelegte – bekommt automatisch einen eigenen Kanal)
  - 21. Termin ↔ Aufgabe umwandeln (Wunsch: „grad erstellter Termin sollte eigentlich eine Aufgabe sein“)
  - 22. Hintergrund-Einstellung direkt in der Seite (kein Nachladen -> kein Aufblitzen beim Seitenwechsel)
  - 23. Info-Blase am geänderten Eintrag (Wunsch: statt Meldung oben – kurz am Termin/der Aufgabe, dann davonfliegen)
  - 24. Alexa & Lautsprecher-Ansagen (Nr. 14 der Liste) – Einstellungen im alten Aussehen.
  - 25. Bildschirmschoner: wer hat noch offene Aufgaben? (Wunsch: „seitlich dezent: Ey Lena, es warten noch x Aufgaben“)
  - 26. System: Raspberry-Pi-Werte live (Wunsch: „bei System soll der Raspi erscheinen mit Temp, Auslastung etc.“)
  - test003 (Wunsch 15.11.): Müll-Abfuhr mit zuweisbaren Tonnen, Kalender als Datei hochladen (WEB.DE, GMX),
  - test003 (Wunsch 15.11. „so wie bei Chefkoch“): Abfuhrtermine direkt beim Entsorger holen.
  - test003 (Wunsch 15.11.): Flugnummern erkennen – z. B. „LH 1128 FRA–BCN“ im Dienstplan oder im Urlaubs-Termin.
  - test003 (Wunsch 16.11.): Hochgeladene iCal-Datei wie ein Abo – mit Ablaufdatum (letzter Termin in der Datei),
  - test003 (Wunsch 16.11.): Radio mit Schlaf-Timer. Senderliste der Familie in der Datenbank; Stream-Adressen kommen
  - test003 (Wunsch 16.11.): „Ideen für Claude“ – Eltern schreiben Ideen (auf Wunsch mit Bild) hinein. Claude liest die
  - test003 (Wunsch 16.11.): Flugdaten mit Zugang – direkt im Kalender einrichten (wie Chefkoch/Müll).
  - test003: Skriptfehler aus den Browsern der Familie sammeln (daten/js_fehler.log), damit Claude Fehler findet,
  - test003 (Wunsch 16.11.): Radiotext – der aktuelle Titel steckt im Senderstrom (ICY „StreamTitle“).
  - test003 (Wunsch 16.11.): alle Angaben eingebundener Termine behalten – Beschreibung und Link (z. B. Handball:
  - test003 (Wunsch 16.11.): eigene Termine mit Adresse – öffnet Google Maps im Termin-Fenster
  - test003 (Wunsch 16.11.): Titel-Vorschläge – „zimmeraufräumen“ findet „Zimmer aufräumen“
  - test003 (Wunsch 16.11.): Wegzeit von zu Hause im Hintergrund berechnen.
  - test003 (Wunsch 17.11.): Bereiche ein-/ausschalten – nur Eltern, unter „System & Wartung“.
  - test003 (Wunsch 17.11.): Nachrichten aufs Handy (eigener Schalter) und Verbinden-Seite für den QR-Code –
  - test003 (Wunsch 17.11.): Kinder dürfen eigene Termine eintragen und nur ihre eigenen bearbeiten.
  - test003 (17.11., Kiosk weich): Messwerte der Kiosk-Seite (nur vom Pi selbst) – Bildrate, Ruckler, lange Aufgaben,
  - test003 (17.11., Umzug auf den NUC): Leistung des Geräts, auf dem der Kalender läuft. Der Pi 4 (ARM) braucht die
  - 17.11.2026 (Wunsch): Der Monitor am Kalender-Rechner (Kiosk, ruft über localhost auf) zeigt alles bewegt; im Browse
  - 17.11.2026 (Wunsch): Mamas Dienstplan – zwischen Diensten, die dicht aufeinander folgen (Umlauf mit Übernachtung,
  - 18.11.2026 (Wunsch): deutlich machen, für wen eine Wochenansicht-Einstellung gilt. Eigene Werte (… _p<ID>)
  - 19.11.2026 (Wunsch): Podcasts im Bereich Musik. Suche im öffentlichen Podcast-Verzeichnis von Apple (kostenlos, ohn
  - 19.11.2026 (Wunsch „flüssig aus einem Guss“): Live-Kanal. Jeder Bildschirm hält eine ruhige Verbindung (/live) offe
  - Nur Änderungen an Dingen, die man sieht, zählen (nicht Systemwerte, Protokolle, Anmeldungen, Einstellungen).
  - 19.11.2026 (Wunsch): Anmelden mit Muster (3 × 3 Punkte, mind. 4) – gespeichert nur verschlüsselt (wie ein Passwort)
  - 19.11.2026 (Wunsch): Heizung – Kachel + Seite /heizung (26.11.2026 auf Wunsch wieder entfernt, Papa nutzt Home Assistant).
  - 20.11.2026 (Wunsch): Tageskacheln für ALLE immer „klein und passt sich den Terminen an“ (früher wählbar: Klein bis
  - 20.11.2026 (Wunsch): Podest als Kachel unten im Kalender (mit Gesichtern). Gleiche Rechnung wie die Seite /podest
  - 20.11.2026 (Wunsch „minimalistische Ausgabe für den Browser“): im Browser (nicht Kiosk, nicht Handy-Ansicht) standa
"""
import os
import secrets

from flask import abort, render_template, request, session
from flask_login import current_user, login_required

import app as A
import db

# Neue Hauptseiten: erscheinen in der linken Leiste und oben (Pfad, Symbol, Name, nur Eltern?)
NEU_LEISTE = [   # Reihenfolge (Wunsch 17.11.): Start, Planen, Küche, Nachrichten – danach der Rest
    ("/nachrichten", "💬", "Nachrichten", False),
    ("/musik", "🎵", "Musik", False),
    ("/schule", "🎒", "Rucksack", False),        # Wunsch: Stundenplan kommt aus WebUntis → nur Packliste & Co.
    ("/vorschlaege", "💡", "Vorschläge", False),  # Eltern: steckt im Knopf „Planen“ (siehe basis.html)
]

# Knopf „📋 Planen“ (nur Eltern): fasst Termine, Aufgaben, Urlaub und Vorschläge zusammen
PLANEN = [("/termine", "📅", "Termine"), ("/aufgaben", "📝", "Aufgaben"), ("/urlaub", "🏝", "Urlaub"),
          ("/vorschlaege", "💡", "Vorschläge")]

# Neue Einstellungsseiten (Bereich im Zahnrad-Menü)
NEU_EINSTELLUNGEN = [   # C2 (29.11.2026): wirksam ist nur noch der Kurztext – Bereich/Symbol/Name im Menü stehen in menue.py
    # (Bereich im alten Menü, Pfad, Symbol, Name, Kurztext)
    ("🔧 System & Wartung", "/einstellungen/gaeste", "👴", "Gäste & Hinweis-Karten",
     "Oma, Opa, Babysitter ohne eigenes Konto: was sie sehen dürfen, Hinweis-Karten, ihre Nachrichten."),
    ("🙂 Für mich", "/ideen", "📮", "Ideen-Kasten",
     "Wünsche und Ideen für den Familienkalender einreichen – Papa antwortet."),
    ("🙂 Für mich", "/hintergruende", "🎨", "Hintergrund & Farbe",   # 22.11.2026: vorher „Animierte Hintergründe“ (Wunsch)
     "Eigene Farbe (z. B. Schwarz) oder bewegte Hintergründe wie Weltraum, Dinos, Zeichenregen – für dich oder (Eltern) für alle."),
    ("🙂 Für mich", "/ich/bedienung", "🕹", "Bedienung",
     "Wie lange du angemeldet bleibst, Rückkehr zur Startseite, Feier beim Abhaken."),
    ("🙂 Für mich", "/putzmodus", "🧽", "Putzmodus",
     "Bildschirm 30 Sekunden sperren, um ihn abzuwischen, ohne etwas anzutippen."),
    ("🔧 System & Wartung", "/einstellungen/rechte", "🧭", "Wer darf was?",
     "Was Kinder und Eltern dürfen (auch einzeln je Person)."),
    ("🔔 Benachrichtigungen", "/einstellungen/sprache", "🔊", "Alexa & Lautsprecher",
     "Nachrichten zusätzlich auf dem Echo (Alexa) und als Ansage auf Google-Nest- oder Apple-HomePod-Lautsprechern."),
]


# Stichwörter für die Suche in den Einstellungen – Grundhilfe: viele Abschnitte und Bereiche ergänzen sie beim Laden.
STICHWORTE = {
    "/ich/bedienung": "abmelden abmeldung zeit sekunden angemeldet bleiben startseite zurück feier abhaken konfetti feuerwerk bedienung",
    "/meine-ansicht": "laufband aufgaben profilfoto bildschirmschoner schoner bilder fotos farbe farben design aussehen gestaltung uhr regenbogen analog flip kopfbild bild kacheln menü leiste links rechts "
                      "oben wackeln animation emoji schrift heute rahmen abmelden zeit hintergrund",
    "/hintergruende": "hintergrund hintergründe animiert bewegt farbe farben regenbogen weltraum matrix dinos natur schleier tempo schwarz starr eigene farbe anthrazit nachtblau creme "
                      "helligkeit wallpaper",
    "/personen": "person personen mitglied mitglieder kind kinder eltern passwort pin profilbild bild foto emoji farbe geburtstag "
                 "anlegen löschen entfernen archiv benutzer",
    "/geburtstage": "geburtstag geburtstage erinnerung luftballon",
    "/einstellungen/sprache": "alexa echo amazon voice monkey durchsage google nest home homepod apple airplay lautsprecher ansage "
                              "sprache stimme vorlesen laut ruhezeit lautstärke",
    "/einstellungen/gaeste": "gast gäste oma opa babysitter besuch hinweis karte allergie wlan notfall nachricht pin",
    "/einstellungen/rechte": "rechte erlaubnis darf dürfen kinder eltern module modul ausschalten einschalten essen schule musik",
    "/einstellungen/aufgaben": "aufgabe aufgaben punkte frei übernehmen freigeben",
    "/punkte": "punkte belohnung belohnungen sterne buchen bonus abzug einlösen",
    "/mahnung": "mahnung mahnen überfällig erinnerung ampel schlummern böse",
    "/mitnehmen": "mitnehmen packliste rucksack schule sport tasche",
    "/kalender": "kalender einbinden webuntis schule verein ics abo link fremde termine",
    "/ferien": "ferien bundesland schulferien feiertage urlaub",
    "/countdowns/einstellungen": "countdown countdowns tage bis urlaub weihnachten",
    "/benachrichtigungen": "benachrichtigung push handy ntfy nachricht erinnerung alarm",
    "/einstellungen/woche": "woche wochenansicht spalten senkrecht waagerecht tage kacheln anzeigen wetter ort wetterort stadt postleitzahl",
    "/fotos": "foto fotos bild bilder bildschirmschoner schoner diashow hintergrund bild des tages uhr nachtmodus nacht dunkel dimmen monitor aus",
    "/einstellungen/sicherheit": "sicherheit datenschutz pin zeit abmelden historie aufbewahrung daten",
    "/historie": "historie protokoll verlauf wer hat was geändert",
    "/systemstatus": "system status update aktualisieren wartung protokoll",
    "/sicherung": "sicherung backup usb stick wiederherstellen herunterladen",
    "/system": "ausschalten neustart neu starten herunterfahren pi",
    "/ideen": "idee ideen wunsch wünsche vorschlag papa",
    "/putzmodus": "putzen putzmodus sperren bildschirm abwischen reinigen",
}


# 26.11.2026 (Neuordnung 7c): die Skripte der Grundseite stehen in static/basis/*.js. Der Änderungsstand der Datei hängt
# an der Adresse (?v=…) – so nimmt kein Browser (auch nicht der Wandbildschirm) nach dem Aufspielen eine alte Fassung.
_BASIS_JS_V = {}


def basis_js(name):
    v = _BASIS_JS_V.get(name)
    if v is None:
        try:
            v = int(os.path.getmtime(os.path.join(A.app.static_folder, "basis", name + ".js")))
        except OSError:
            v = 0
        _BASIS_JS_V[name] = v
    return f"/static/basis/{name}.js?v={v}"


A.app.jinja_env.globals.update(basis_js=basis_js)


def ungelesene_nachrichten():
    try:
        con = db.verbindung()
        n = con.execute("SELECT count(*) FROM test003_nachrichten WHERE an = ? AND gelesen IS NULL",
                        (current_user.id,)).fetchone()[0]
        con.close()
        return n
    except Exception:
        return 0


def _offene_vorschlaege():
    try:
        con = db.verbindung()
        n = con.execute("SELECT count(*) FROM event_proposals WHERE status = 'offen'").fetchone()[0]
        con.close()
        return n
    except Exception:
        return 0


# 29.11.2026 (Strukturierung B1): Das doppelte „🙋 Termin vorschlagen“ (/vorschlag, bereich_vorschlaege.py) ist entfernt.
# Seine Extras stecken jetzt hier: Hinweis an der Wand für Eltern + Grund beim Ablehnen (api.py, neu_vorschlaege.html).
def vorschlaege_offen():
    """Für die Wochenansicht: wie viele Vorschläge warten? (nur für angemeldete Eltern, sonst 0)"""
    try:
        return _offene_vorschlaege() if current_user.is_authenticated and current_user.ist_eltern else 0
    except Exception:
        return 0


A.app.jinja_env.globals.update(vorschlaege_offen=vorschlaege_offen)


@A.app.route("/vorschlag")
def alte_vorschlag_adresse():
    from flask import redirect
    return redirect("/vorschlaege")


def neu_leiste():
    try:
        if not current_user.is_authenticated:
            return []
        zahl = _offene_vorschlaege() if current_user.ist_eltern else 0
        aus = set(neu_aus_pfade())
        neu_n = ungelesene_nachrichten()
        # 19.11.2026: Zahl als kleiner Punkt am Symbol (nicht im Namen – sonst wird er zweizeilig und die Leiste verrutscht)
        return [{"pfad": p, "symbol": s, "name": n,
                 "zahl": (zahl if p == "/vorschlaege" else neu_n if p == "/nachrichten" else 0) or 0,
                 "aktiv": request.path.startswith(p)}
                for p, s, n, eltern in NEU_LEISTE if (current_user.ist_eltern or not eltern) and p not in aus
                and not (current_user.ist_eltern and p == "/vorschlaege")]  # Eltern: im Knopf „Planen“
    except Exception:
        return []


def planen_liste():
    """Für den Knopf „📋 Planen“: Einträge mit Markierung der offenen Seite und Zahl offener Vorschläge."""
    try:
        zahl = _offene_vorschlaege()
        return {"zahl": zahl, "aktiv": any(request.path.startswith(p) for p, _, _ in PLANEN),
                "eintraege": [{"pfad": p, "symbol": s, "name": n + (f" ({zahl})" if p == "/vorschlaege" and zahl else ""),
                               "aktiv": request.path.startswith(p)} for p, s, n in PLANEN]}
    except Exception:
        return {"zahl": 0, "aktiv": False, "eintraege": []}


def chefkoch_lesezeichen():
    """Lesezeichen für die Lesezeichen-Leiste: auf einer Chefkoch-Seite anklicken → Rezept landet hier."""
    ziel = request.host_url.rstrip("/") + "/rezept/holen?url="
    return "javascript:location.href='" + ziel + "'+encodeURIComponent(location.href)"


def heute_datum():
    from datetime import date
    return date.today()


A.app.jinja_env.globals.update(neu_leiste=neu_leiste, planen_liste=planen_liste, heute_datum=heute_datum,
                               chefkoch_lesezeichen=chefkoch_lesezeichen)


def _menue_texte():
    """Kurztexte der Einstellungsseiten aus NEU_EINSTELLUNGEN. Ort, Name und Sichtbarkeit im Menü: menue.py (C2, 29.11.2026)."""
    for _bereich, pfad, _symbol, _name, text in NEU_EINSTELLUNGEN:
        A.EINST_TEXTE[pfad] = text


# ---------------------------------------------------------------------------
# Brücke: alte Anmeldung → Sitzung der neuen Schnittstelle
# ---------------------------------------------------------------------------

@A.app.before_request
def _bruecke():
    if not request.path.startswith("/api/v1/") or not current_user.is_authenticated:
        return
    if request.path in ("/api/v1/anmelden", "/api/v1/abmelden"):
        return
    con = db.verbindung()
    try:
        token = session.get("fos_token")
        z = con.execute("SELECT person_id, beendet FROM familyos_sitzungen WHERE token = ?",
                        (token,)).fetchone() if token else None
        if z is None or z["beendet"] or z["person_id"] != int(current_user.get_id()):
            token = secrets.token_urlsafe(24)
            con.execute("INSERT INTO familyos_sitzungen (token, person_id, geraet) VALUES (?, ?, ?)",
                        (token, int(current_user.get_id()), request.remote_addr))
            con.commit()
            session["fos_token"] = token
        else:  # Aktivität auffrischen – abgemeldet wird nach den Regeln des alten Kalenders
            con.execute("UPDATE familyos_sitzungen SET letzte_aktivitaet = datetime('now','localtime') "
                        "WHERE token = ?", (token,))
            con.commit()
    finally:
        con.close()


def _personen(nur_kinder=False):
    con = db.verbindung()
    sql = "SELECT id, name, emoji, farbe, rolle, bild FROM personen WHERE coalesce(archiviert, 0) = 0"
    if nur_kinder:
        sql += " AND rolle = 'kind'"
    zeilen = [dict(z) for z in con.execute(sql + " ORDER BY rolle DESC, name")]
    con.close()
    return zeilen


# ---------------------------------------------------------------------------
# 3. Terminvorschläge der Kinder (Kinder-Termin-Gesetz: Eltern geben frei)
# ---------------------------------------------------------------------------

@A.app.route("/vorschlaege")
@login_required
def neu_vorschlaege():
    return render_template("neu_vorschlaege.html", eltern=current_user.ist_eltern, personen=_personen(),
                           ich=current_user.id)



# ---------------------------------------------------------------------------
# 5. Aufgaben: Schlummern (die Mahnstufen des alten Kalenders sind die Ampel)
# ---------------------------------------------------------------------------

_mahn_liste_alt = A.mahn_liste


def mahn_liste_neu(*args, **kwargs):
    """Wie bisher – aber geschlummerte Aufgaben werden bis zum Ende des Schlummerns nicht gemahnt."""
    liste = _mahn_liste_alt(*args, **kwargs)
    try:
        from datetime import datetime
        con = db.verbindung()
        jetzt = datetime.now().isoformat(timespec="seconds")
        schlaeft = {z["id"] for z in con.execute("SELECT id FROM aufgaben WHERE schlummer_bis > ?", (jetzt,))}
        con.close()
    except Exception:
        return liste
    for m in liste:
        if m.get("id") in schlaeft:
            m["stufe"] = 0
    return liste


A.mahn_liste = mahn_liste_neu
A.app.jinja_env.globals.update(mahn_liste=mahn_liste_neu)



# ---------------------------------------------------------------------------
# 7. Wer darf was? (Rechte je Rolle/Person) und Module an/aus
# ---------------------------------------------------------------------------

import module_liste as ML  # noqa: E402  (G1a, 29.11.2026: EINE Quelle für alle Module – dort pflegen, nicht hier)

# Welche Menüpunkte (alt und neu) ein ausgeschaltetes Modul (Tabelle „module“) verschwinden lässt
MODUL_PFADE = ML.alt_modul_pfade()


def neu_aus_pfade():
    try:
        con = db.verbindung()
        aus = [z["schluessel"] for z in con.execute("SELECT schluessel FROM module WHERE aktiv = 0")]
        con.close()
    except Exception:
        return []
    return [p for m in aus for p in MODUL_PFADE.get(m, [])]


A.app.jinja_env.globals.update(neu_aus_pfade=neu_aus_pfade)



# ---------------------------------------------------------------------------
# 10. Elternbrief-Scan (Foto/PDF → Text → Terminvorschläge zum Übernehmen)
# ---------------------------------------------------------------------------

@A.app.route("/brief")
@login_required
def neu_brief():
    """Der Brief-Scan steckt jetzt im Rucksack (Wunsch des Nutzers)."""
    from flask import redirect
    return redirect("/schule#brief")



# ---------------------------------------------------------------------------
# 11b. Putzmodus: Bildschirm kurz sperren zum Abwischen
# ---------------------------------------------------------------------------

@A.app.route("/putzmodus")
def neu_putzmodus():
    return render_template("neu_putzmodus.html")


# ---------------------------------------------------------------------------
# 20. Bildschirmschoner: Bildquellen frei kombinierbar
# ---------------------------------------------------------------------------




# ---------------------------------------------------------------------------
# 26. System: Raspberry-Pi-Werte live (Wunsch: „bei System soll der Raspi erscheinen mit Temp, Auslastung etc.“)
# ---------------------------------------------------------------------------

@A.app.route("/systemstatus/pi.json")
@login_required
def neu_pi_werte():
    """Messwerte direkt vom Pi (nur lesen) + Verlauf der letzten 24 h. Der Verlauf kommt aus der Datenbank des echten
    Kalenders (nur lesend geöffnet), weil dort rund um die Uhr gemessen wird; sonst aus der Kopie."""
    import os
    import pwd
    import sqlite3
    from pathlib import Path
    from flask import jsonify
    from familyos.ueberwachung import live_werte
    if not current_user.ist_eltern:
        abort(403)
    sql = ("SELECT zeit, temperatur, last, ram_frei FROM system_verlauf "
           "WHERE zeit >= strftime('%Y-%m-%dT%H:%M', 'now', 'localtime', '-1 day') ORDER BY zeit")
    verlauf = []
    echt = Path(pwd.getpwuid(os.getuid()).pw_dir) / "familie" / "daten" / "familie.db"
    try:
        con = sqlite3.connect(f"file:{echt}?mode=ro", uri=True, timeout=2)
        verlauf = [dict(zip(("zeit", "temperatur", "last", "ram_frei"), z)) for z in con.execute(sql)]
        con.close()
    except Exception:
        try:
            con = db.verbindung()
            verlauf = [dict(z) for z in con.execute(sql)]
            con.close()
        except Exception:
            verlauf = []
    return jsonify({"live": live_werte(), "verlauf": verlauf})

_menue_texte()


# ---------------------------------------------------------------------------
# test003 (Wunsch 15.11.): Müll-Abfuhr mit zuweisbaren Tonnen, Kalender als Datei hochladen (WEB.DE, GMX),
# Einstellungs-Menü nach Themen (Kinder sehen nur, was sie selbst einstellen dürfen)
# ---------------------------------------------------------------------------
import re as _re  # noqa: E402
from datetime import datetime as _datetime  # noqa: E402
from flask import flash as _flash, redirect as _redirect  # noqa: E402

try:   # Tonne einer Person zuweisen: neue Spalte (nur in dieser Kopie)
    _c = db.verbindung()
    if "person_id" not in [z[1] for z in _c.execute("PRAGMA table_info(muell_tonnen)")]:
        _c.execute("ALTER TABLE muell_tonnen ADD COLUMN person_id INTEGER REFERENCES personen(id) ON DELETE SET NULL")
        _c.commit()
    _c.close()
except Exception:
    pass


try:   # Fahrzeit-Regeln je eingebundenem Kalender (nur in dieser Kopie)
    _c = db.verbindung()
    if "fahrzeiten" not in [z[1] for z in _c.execute("PRAGMA table_info(kalender_quellen)")]:
        _c.execute("ALTER TABLE kalender_quellen ADD COLUMN fahrzeiten TEXT")
        _c.commit()
    _c.close()
except Exception:
    pass


def _nur_eltern():
    if not current_user.ist_eltern:
        abort(403)


def _personen_liste(con):
    return con.execute("SELECT id, name, emoji FROM personen WHERE coalesce(archiviert, 0) = 0 ORDER BY rolle, name").fetchall()
A.GESCHUETZT = A.GESCHUETZT + ("/muell",)   # wie /kalender: nur mit Eltern-PIN

# ---- Einstellungs-Menü nach Themen ----
# C2 (29.11.2026): Ort, Name und Sichtbarkeit im ⚙️-Menü stehen NUR noch in menue.py (dort auch die Regeln für neue Seiten).
# Hier bleiben die Kurztexte. NUR_ELTERN_SEITEN wird von menue.py gefüllt (nur Anzeige – den Seitenschutz machen _nur_eltern/abort).
NUR_ELTERN_SEITEN = set()
A.EINST_TEXTE["/hintergruende-familie"] = "Hintergrund für die ganze Familie und den Kiosk: Bild, Farbe, Tempo, Helligkeit."
A.EINST_TEXTE["/gestaltung-familie"] = "Leiste oben, Kalender-Bild, Geburtstags-Kachel und Darstellung – für alle."
A.EINST_TEXTE["/sprache-toene"] = "Der Wandbildschirm spricht: 6 Stimmen, Begrüßung, Erinnerungen, Tests, Kacheln, Spiele – je an/aus."
A.EINST_TEXTE["/webuntis"] = "Stundenplan von Lena und Max aus WebUntis in den Kalender – je Kind an/aus."
A.EINST_TEXTE["/muell"] = "Abfuhrkalender einbinden, Tonnen erkennen und einer Person zuweisen, Vorabend-Aufgabe."
A.EINST_TEXTE["/kalender"] = "Kalender von Google, iCloud, Outlook, WEB.DE, GMX, WebUntis & Co. einbinden."
# 22.11.2026: Suche findet die neuen Familien-Seiten
STICHWORTE["/hintergruende-familie"] = (STICHWORTE.get("/hintergruende", "") + " für alle familie kiosk tempo helligkeit intensität schleier leistung").strip()
STICHWORTE["/gestaltung-familie"] = ("leiste oben farbe der leiste kalenderbild kalender-bild bild ausschnitt geburtstag geburtstags-kachel torte "
                                     "darstellung emojis bewegt animiert familie für alle kiosk")
STICHWORTE["/webuntis"] = "webuntis untis stundenplan schule stunde stunden lehrer raum vertretung ausfall entfällt hausaufgaben klassenarbeit"
STICHWORTE["/muell"] = "müll tonne tonnen abfall abfuhr gelber sack gelbe biotonne papier restmüll altglas sperrmüll rausstellen"
STICHWORTE["/kalender"] = (STICHWORTE.get("/kalender", "") + " ical ics google icloud outlook web.de gmx webuntis untis "
                           "stundenplan nextcloud yahoo proton cozi datei hochladen").strip()



# ---------------------------------------------------------------------------
# test003 (Wunsch 15.11. „so wie bei Chefkoch“): Abfuhrtermine direkt beim Entsorger holen.
# Viele Entsorger (z. B. „MüllALARM“) holen ihre Daten bei abfall.io. Der Pi fragt dort Schritt für Schritt
# (Gemeinde → Ortsteil → Straße → Hausnummer → Abfallarten) und lädt den fertigen Kalender (.ics).
# Gesendet wird nur diese Auswahl – keine Namen, keine Konten. Ablauf nach dem quelloffenen Projekt
# „hacs_waste_collection_schedule“ (MIT-Lizenz), Quelle abfall_io.py.
# ---------------------------------------------------------------------------
try:   # gespeicherte Auswahl beim Entsorger (nur in dieser Kopie)
    _c = db.verbindung()
    if "abruf" not in [z[1] for z in _c.execute("PRAGMA table_info(kalender_quellen)")]:
        _c.execute("ALTER TABLE kalender_quellen ADD COLUMN abruf TEXT")
        _c.commit()
    _c.close()
except Exception:
    pass


# ---------------------------------------------------------------------------
# test003 (Wunsch 15.11.): Flugnummern erkennen – z. B. „LH 1128 FRA–BCN“ im Dienstplan oder im Urlaubs-Termin.
# Flughäfen: OurAirports (gemeinfrei) als static/flughaefen.json auf dem Pi. Live-Position: OpenSky Network
# (frei, ohne Konto; es wird nur der Kartenausschnitt der Strecke abgefragt, keine Namen). Findet OpenSky das
# Flugzeug nicht (z. B. weil die Airline ein anderes Funk-Rufzeichen nutzt), zeigt der Kalender den Stand laut Flugplan.
# ---------------------------------------------------------------------------


def foto_stand(fid):
    """Stand eines Vorschaubilds (Änderungszeit) – damit der Browser es zwischenspeichert, aber nach dem Bearbeiten neu holt."""
    try:
        return int((A.FOTO_DIR / f"diashow_{int(fid)}_t.jpg").stat().st_mtime)
    except Exception:
        return 0


A.app.jinja_env.globals.update(foto_stand=foto_stand)

try:
    _c = db.verbindung()
    if "gueltig_bis" not in [z[1] for z in _c.execute("PRAGMA table_info(kalender_quellen)")]:
        _c.execute("ALTER TABLE kalender_quellen ADD COLUMN gueltig_bis TEXT")
        _c.commit()
    _c.close()
except Exception:
    pass


# ---------------------------------------------------------------------------
# test003 (Wunsch 16.11.): Radio mit Schlaf-Timer. Senderliste der Familie in der Datenbank; Stream-Adressen kommen
# aus dem freien Senderverzeichnis radio-browser.info (gesendet wird nur der gesuchte Sendername).
# ---------------------------------------------------------------------------
RADIO_VORGABE = ["1LIVE", "WDR 2 Rheinland", "SWR3", "Bayern 3", "NDR 2", "Antenne Bayern",
                 "Radio Teddy - Livestream", "Deutschlandfunk", "Deutschlandfunk Nova", "Klassik Radio"]


def farbe_hell(farbe):
    """Ist die (erste) Farbe hell? Dann braucht der Stempel dunkle Schrift (z. B. gelbe Kachel)."""
    m = _re.search(r"#([0-9a-fA-F]{6})", str(farbe or ""))
    if not m:
        return False
    r, g, b = (int(m.group(1)[i:i + 2], 16) for i in (0, 2, 4))
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255 > 0.68


A.app.jinja_env.globals.update(farbe_hell=farbe_hell)

# Ideen für Claude: Kurztext, Schutz, Suchwörter (Ort im Menü: menue.py)
A.EINST_TEXTE["/claude-ideen"] = "Ideen und Wünsche für Claude aufschreiben (auch mit Bild) – Claude liest sie und antwortet hier."
A.GESCHUETZT = A.GESCHUETZT + ("/claude-ideen",)
STICHWORTE["/claude-ideen"] = "claude ki idee ideen wunsch wünsche verbesserung fehler melden vorschlag"


CD_SCHRIFT = {"auto": "🪄 Automatisch", "schwarz": "⚫ Schwarz", "weiss": "⚪ Weiß", "regenbogen": "🌈 Regenbogen"}


def cd_schrift():
    """Schrift auf den Countdown-Karten (für die ganze Familie): auto | schwarz | weiss | regenbogen."""
    w = A._einst_wert("cd_schrift")
    return w if w in CD_SCHRIFT else "auto"


def cd_schrift_klasse(farbe):
    """CSS-Klasse für eine Karte: bei „auto“ dunkle Schrift auf hellen Karten, sonst weiße."""
    m = cd_schrift()
    if m == "auto":
        return "dunkel" if farbe_hell(farbe) else "hell"
    return {"schwarz": "dunkel", "weiss": "hell"}.get(m, "regenbogen")


A.app.jinja_env.globals.update(cd_schrift=cd_schrift, cd_schrift_klasse=cd_schrift_klasse, cd_schrift_wahl=CD_SCHRIFT)


A.EINST_TEXTE["/flugdaten"] = "Flugnummern im Kalender: Verspätung, Gate und Terminal über einen kostenlosen Zugang ohne Kreditkarte (AirLabs, aviationstack)."
A.GESCHUETZT = A.GESCHUETZT + ("/flugdaten",)
STICHWORTE["/flugdaten"] = "flug flüge flugnummer airlabs flightaware aeroapi lufthansa verspätung gate terminal abflug ankunft aviationstack dienstplan"


# ---------------------------------------------------------------------------
# test003: Skriptfehler aus den Browsern der Familie sammeln (daten/js_fehler.log), damit Claude Fehler findet,
# die nur auf einem Gerät auftreten (z. B. Firefox). Gespeichert wird nur Fehlertext, Seite, Zeile und Browser.
# ---------------------------------------------------------------------------
@A.app.route("/js-fehler", methods=["POST"])
def neu_js_fehler():
    from pathlib import Path
    d = request.get_json(silent=True, force=True) or {}
    zeile = " | ".join(str(d.get(k, ""))[:300].replace("\n", " ") for k in ("seite", "text", "quelle", "zeile", "browser"))
    p = Path.home() / "familie" / "daten" / "js_fehler.log"
    try:
        alt_ = p.read_text(encoding="utf-8").splitlines()[-199:] if p.exists() else []
        p.write_text("\n".join(alt_ + [_datetime.now().strftime("%Y-%m-%d %H:%M:%S") + " | " + zeile]) + "\n", encoding="utf-8")
    except Exception:
        pass
    return ("", 204)


# ---------------------------------------------------------------------------
# test003 (Wunsch 16.11.): alle Angaben eingebundener Termine behalten – Beschreibung und Link (z. B. Handball:
# Liga, Spieltag, Spielnummer, Link zum Spiel). Die Kopie von kalender_sync speichert sie mit; für hochgeladene
# Dateien (und den Entsorger-Abruf) werden sie hier nach dem Einlesen ergänzt.
# ---------------------------------------------------------------------------
try:
    _c = db.verbindung()
    _sp = [z[1] for z in _c.execute("PRAGMA table_info(externe_termine)")]
    for _n_, _t_ in (("beschreibung", "TEXT"), ("url", "TEXT")):
        if _n_ not in _sp:
            _c.execute(f"ALTER TABLE externe_termine ADD COLUMN {_n_} {_t_}")
    _c.commit()
    _c.close()
except Exception:
    pass


# ---------------------------------------------------------------------------
# test003 (Wunsch 16.11.): eigene Termine mit Adresse – öffnet Google Maps im Termin-Fenster
# ---------------------------------------------------------------------------
try:
    _c = db.verbindung()
    if "ort" not in [z[1] for z in _c.execute("PRAGMA table_info(termine)")]:
        _c.execute("ALTER TABLE termine ADD COLUMN ort TEXT")
        _c.commit()
    _c.close()
except Exception:
    pass

try:
    _c = db.verbindung()
    _c.execute("CREATE TABLE IF NOT EXISTS ortszeiten (ort TEXT PRIMARY KEY, lat REAL, lon REAL, minuten INTEGER, km REAL, "
               "stand TEXT NOT NULL DEFAULT (datetime('now','localtime')), fehler TEXT)")
    _c.commit()
    _c.close()
except Exception:
    pass




# ---------------------------------------------------------------------------
# test003 (Wunsch 17.11.): Bereiche ein-/ausschalten – nur Eltern, unter „System & Wartung“.
# Ausgeschaltet heißt: für alle unsichtbar (Menüs, Kalender, Handy-Ansicht, Auswahlen) und die Seiten sind gesperrt.
# Gespeichert als einstellungen.bereich_aus_<name> = '1'. Daten bleiben erhalten – einschalten holt alles zurück.
# ---------------------------------------------------------------------------
# G1a (29.11.2026): Liste kommt aus module_liste.py (früher hier + Ergänzungen per append in bereich_*.py)
BEREICHE = ML.bereiche()
_BEREICH_PFADE = {k: p for k, _, _, _, p in BEREICHE}


def bereich_an_roh(name):
    """Nur der eigene Schalter des Bereichs (ohne Abhängigkeiten)."""
    try:
        return A._einst_wert("bereich_aus_" + name) != "1"
    except Exception:
        return True


def _hhmm(w):
    w = (w or "").strip()
    import re as _r
    return w if _r.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", w) else ""


def spielfenster(jetzt=None):
    """03.12.2026 (Papa: „ab 18:30 keine Spiele mehr … variabel einstellbar … die Spiele für heute“).
    Einstellungen spiele_fenster_bis (HH:MM, leer = keine Abend-Sperre), spiele_fenster_von (wieder ab, Standard 06:00),
    spiele_fenster_heute_aus (= heutiges Datum → heute keine Spiele mehr). Fenster über Mitternacht geht auch.
    Deutsche Zeit (Europe/Berlin). Eine einzige Datenbank-Abfrage (bereich_an läuft bei jeder Anfrage)."""
    from datetime import datetime as _dt
    from zoneinfo import ZoneInfo
    jetzt = jetzt or _dt.now(ZoneInfo("Europe/Berlin"))
    try:
        w = A.K.lesen_viele("spiele_fenster_")
    except Exception:
        w = {}
    bis, von = _hhmm(w.get("spiele_fenster_bis")), _hhmm(w.get("spiele_fenster_von")) or "06:00"
    heute_aus = (w.get("spiele_fenster_heute_aus") or "") == jetzt.date().isoformat()
    uhr = jetzt.strftime("%H:%M")
    if not bis or bis == von:
        im_fenster = True
    elif von < bis:
        im_fenster = von <= uhr < bis
    else:                      # über Mitternacht (z. B. bis 02:00, wieder ab 10:00)
        im_fenster = uhr >= von or uhr < bis
    return {"von": von, "bis": bis, "heute_aus": heute_aus, "erlaubt": im_fenster and not heute_aus}


def bereich_an(name):
    """Bereich wirklich an? Eigener Schalter UND (falls in module_liste „braucht“ steht) der Bereich, an dem er hängt –
    29.11.2026: Punkte aus ⇒ Belohnungen (Beloni, Podest, /punkte) rechnerisch mit aus.
    03.12.2026: „Spiele“ zusätzlich nur im Spielfenster (spielfenster()) – dann greifen alle Spiel-Sperren."""
    if not bereich_an_roh(name):
        return False
    if name == "spiele" and not spielfenster()["erlaubt"]:
        return False
    noetig = ML.braucht().get(name)
    return noetig is None or bereich_an(noetig)


def bereiche_aus_pfade():
    return [p for k, pf in _BEREICH_PFADE.items() if not bereich_an(k) for p in pf]


def _pfad_aus(pfad):
    return any(pfad == p or pfad.startswith(p + "/") or pfad.startswith(p + "?") or
               (p in ("/rezept", "/essen") and pfad.startswith(p)) for p in bereiche_aus_pfade())


_neu_aus_pfade_alt = neu_aus_pfade


def neu_aus_pfade():   # Module (alt) + ausgeschaltete Bereiche: verschwinden aus Leisten und Menüs
    return list(dict.fromkeys(_neu_aus_pfade_alt() + bereiche_aus_pfade()))


def modul_an_liste(module=None):
    """G1a: {schluessel: an?} für die Module (Standard: alle aus module_liste) – Bereich-Schalter bzw. Tabelle „module“
    (Zeile fehlt = an)."""
    module = ML.MODULE if module is None else module
    try:
        con = db.verbindung()
        try:
            aktiv = {z["schluessel"]: z["aktiv"] for z in con.execute("SELECT schluessel, aktiv FROM module")}
        finally:
            con.close()
    except Exception:
        aktiv = {}
    def _an(m):
        if m["schalter"] == "bereich":
            return bereich_an(m["schluessel"])
        if m["schalter"] == "einstellung":   # G1c: vorhandener Haupt-Schalter (z. B. sprache_an) – keine Zeile = an
            try:
                return (A._einst_wert(m["einst"]) or "1") == "1"
            except Exception:
                return True
        return bool(aktiv.get(m["schluessel"], 1))
    return {m["schluessel"]: _an(m) for m in module}


def module_aus_einstellungen():
    """G1a: Menüpfade („Einstellungen dazu“) der ausgeschalteten Module – menue.py blendet sie im ⚙️-Menü aus."""
    mit = [m for m in ML.MODULE if m["einstellungen"]]
    return ML.einstellungs_pfade({k for k, an in modul_an_liste(mit).items() if not an})


def _aus_wenn(name, leer, f):
    def huelle(*a, **k):
        return f(*a, **k) if bereich_an(name) else leer
    huelle.__name__ = getattr(f, "__name__", "huelle")
    return huelle


_g = A.app.jinja_env.globals
_g["geburtstag_kacheln"] = _aus_wenn("countdowns", [], _g["geburtstag_kacheln"])
_g["auszeit_kachel"] = _aus_wenn("countdowns", None, _g["auszeit_kachel"])
_g.update(neu_aus_pfade=neu_aus_pfade, bereich_an=bereich_an, bereiche_aus_pfade=bereiche_aus_pfade)


@A.app.context_processor
def _bereiche_countdowns():
    """Countdowns aus: keine Kacheln (überschreibt den Kontext von app.countdowns_einfuegen)."""
    try:
        return {} if bereich_an("countdowns") else {"countdown_kacheln": []}
    except Exception:
        return {}


@A.app.before_request
def _bereich_gesperrt():
    """Ausgeschaltete Bereiche: Seiten und Abrufe gesperrt (auch per direktem Link)."""
    try:
        if not _pfad_aus(request.path):
            return None
    except Exception:
        return None
    from flask import jsonify
    if request.method != "GET" or request.accept_mimetypes.best == "application/json" or request.is_json:
        return jsonify({"fehler": "Dieser Bereich ist ausgeschaltet."}), 404
    _flash("Dieser Bereich ist ausgeschaltet (Einstellungen → Familie & Zugang → Module & Bereiche).")
    return _redirect("/")


# Module der Tabelle „module“, die keinen eigenen Bereich oben haben (G1a: aus module_liste.py)
MODUL_EIGENE = ML.modul_eigene()


A.EINST_TEXTE["/einstellungen/bereiche"] = "Module und Bereiche (Aufgaben, Essen, Belohnungen, Nachrichten, Rucksack, Countdowns, Musik, Stimme, Spiele, Schoner-Szenen …) für alle ein- oder ausschalten."
STICHWORTE["/einstellungen/bereiche"] = ("bereich bereiche ausschalten einschalten abschalten ausblenden module modul essen einkaufen beloni podest "
                                         "nachrichten rucksack countdowns kacheln belohnungen punkte stimme sprache spiele spiel schoner szenen")


# ---------------------------------------------------------------------------
# test003 (Wunsch 17.11.): Kinder dürfen eigene Termine eintragen und nur ihre eigenen bearbeiten.
# Recht „termine_eigene_anlegen“ (Wer darf was?) – für Kinder jetzt standardmäßig aus, je Kind einschaltbar.
# Löschen bleibt nach Grundregel 3 den Eltern vorbehalten.
# ---------------------------------------------------------------------------
try:
    _c = db.verbindung()
    if not _c.execute("SELECT 1 FROM einstellungen WHERE schluessel = 'mig_kind_termine_aus'").fetchone():
        _c.execute("UPDATE rollen_rechte SET erlaubt = 0 WHERE rolle = 'kind' AND recht = 'termine_eigene_anlegen'")
        _c.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('mig_kind_termine_aus', '1')")
        _c.commit()
    _c.close()
except Exception:
    pass


# ---------------------------------------------------------------------------
# test003 (17.11., Umzug auf den NUC): Leistung des Geräts, auf dem der Kalender läuft. Der Pi 4 (ARM) braucht die
# gemessenen Sparmaßnahmen am Bildschirm; ein Intel-Rechner (NUC) schafft alles in vollem Takt.
# ---------------------------------------------------------------------------
def kiosk_sparsam():
    """Sparsam rechnen am Wandbildschirm. 23.11.2026: auch am NUC ab Werk sparsam (er wurde 96 °C heiß);
    „voll“ nur, wenn auf der System-Seite ausdrücklich gewählt."""
    import platform
    if platform.machine().lower() not in ("x86_64", "amd64"):
        return True
    return kiosk_leistung_stufe() != "voll"


KIOSK_STUFEN = ("ruhig", "spar", "voll")


def kiosk_leistung_stufe():
    """03.12.2026 (Papa: „hau das Sparprogramm rein als an“): ruhig (Standard) | spar | voll.
    ruhig = sparsam + nach 30 s ohne Tippen stehen alle Animationen und der Seiten-Hintergrund still (Schoner/Spiele nicht)."""
    w = A._einst_wert("kiosk_leistung") or "ruhig"
    return w if w in KIOSK_STUFEN else "ruhig"


def kiosk_ruhig():
    return kiosk_leistung_stufe() == "ruhig"


@A.app.route("/system/kiosk-leistung", methods=["POST"])
@login_required
def system_kiosk_leistung():
    _nur_eltern()
    w = request.form.get("leistung") if request.form.get("leistung") in KIOSK_STUFEN else "ruhig"
    con = db.verbindung()
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('kiosk_leistung', ?)", (w,))
    con.execute("UPDATE test003_live SET zaehler = zaehler + 1 WHERE id = 1")
    con.commit()
    con.close()
    _flash("⚡ Wandbildschirm: " + {"voll": "volle Leistung", "spar": "sparsam (kühler, leiser)",
                                     "ruhig": "❄️ ganz ruhig (am kühlsten)"}[w])
    return _redirect("/system")


A.app.jinja_env.globals.update(kiosk_sparsam=kiosk_sparsam, kiosk_ruhig=kiosk_ruhig, kiosk_leistung_stufe=kiosk_leistung_stufe)


# ---------------------------------------------------------------------------
# 17.11.2026 (Wunsch): Der Monitor am Kalender-Rechner (Kiosk, ruft über localhost auf) zeigt alles bewegt; im Browser
# auf Handy und PC geht alles ohne Animation, Hintergrund schwarz. Auf dem Handy außerdem keine Countdowns.
# ---------------------------------------------------------------------------
def ist_kiosk():
    try:
        return request.remote_addr in ("127.0.0.1", "::1")
    except Exception:
        return False


A.app.jinja_env.globals.update(ist_kiosk=ist_kiosk)


def _ohne_countdowns_auf_handy(f, leer):
    def huelle(*a, **k):
        try:
            if A.ist_handy():
                return leer
        except Exception:
            pass
        return f(*a, **k)
    return huelle


_g2 = A.app.jinja_env.globals
_g2["geburtstag_kacheln"] = _ohne_countdowns_auf_handy(_g2["geburtstag_kacheln"], [])
_g2["auszeit_kachel"] = _ohne_countdowns_auf_handy(_g2["auszeit_kachel"], None)


@A.app.context_processor
def _handy_ohne_countdowns():
    try:
        return {"countdown_kacheln": []} if A.ist_handy() else {}
    except Exception:
        return {}


# 17.11.2026 (Wunsch „im Kiosk alles wieder auf Dynamik und wackelnde Emojis“): Die Wackel-Schalter wurden zu Pi-Zeiten
# abgeschaltet, um ihn zu entlasten. Am NUC-Kiosk wackelt deshalb immer alles; im Browser gilt ohnehin „ruhig“.
_wackel_alt = A.app.jinja_env.globals["wackel_aus_klassen"]


def _wackel_kiosk():
    try:
        if ist_kiosk() and not kiosk_sparsam():
            # 18.11.: der neue Schalter „Termin beginnt“ gilt auch am Kiosk
            return "" if A.wackel_an().get("termin_start", True) else "wk-aus-termin_start"
    except Exception:
        pass
    return _wackel_alt()


A.app.jinja_env.globals["wackel_aus_klassen"] = _wackel_kiosk


# 17.11.2026 (Wunsch „Emojis im Kiosk alle wieder an“): Am NUC-Kiosk bewegen sich alle Emojis immer – unabhängig
# von persönlichen Schaltern (z. B. aus Pi-Zeiten) und Bereichs-Stufen. Browser/Handy bleiben wie eingestellt.
def _emoji_kiosk_voll():
    try:
        return ist_kiosk() and not kiosk_sparsam()
    except Exception:
        return False


_anim_emoji_alt = A.app.jinja_env.globals["anim_emoji_an"]
_emoji_modi_alt = A.app.jinja_env.globals["emoji_modi"]
A.app.jinja_env.globals["anim_emoji_an"] = lambda: True if _emoji_kiosk_voll() else _anim_emoji_alt()
A.app.jinja_env.globals["emoji_modi"] = lambda: ({k: "bewegt" for k in _emoji_modi_alt()}
                                                 if _emoji_kiosk_voll() and not request.path.startswith(("/meine-ansicht", "/einstellungen"))
                                                 else _emoji_modi_alt())   # Einstellungsseiten zeigen die echten Werte


# 18.11.2026 (Wunsch): Termin beginnt – hüpft einmal groß heraus und leuchtet, solange er läuft (abschaltbar)
if all(k != "termin_start" for k, _, _ in A.WACKEL_SCHALTER):
    A.WACKEL_SCHALTER.append(("termin_start", "▶️ Termin beginnt",
                              "Beim Start wird der Termin einmal groß und wackelt; solange er läuft, leuchtet er mit „▶ läuft“"))



# ---------------------------------------------------------------------------
# 19.11.2026 (Wunsch): Podcasts im Bereich Musik. Suche im öffentlichen Podcast-Verzeichnis von Apple (kostenlos, ohne
# Konto – gesendet wird nur der Suchbegriff), Abos je Person, Folgen aus dem RSS-Feed des Podcasts. Abgespielt wird
# direkt von der Adresse des Podcasts (nichts wird heruntergeladen oder gesichert).
# ---------------------------------------------------------------------------



# 19.11.2026: Kennung für den Seitenwechsel ohne Neuladen (static/seitenwechsel.js). Alles, was außerhalb von <main>
# gezeichnet wird und sich ändern kann, steckt hier drin – ist sie anders, lädt der Browser die Seite ganz normal neu.
import time as _time  # noqa: E402
_START = str(int(_time.time()))   # neuer Programmstand (Aufspielen/Neustart) -> einmal richtig neu laden


def _hg_kennung():
    """24.11.2026 (Meldung „Hintergrund auf Schwarz gestellt, aber der Zeichenregen bleibt bis zum Ab-/Anmelden“): der gültige
    Hintergrund gehört zur Seiten-Kennung – ändert er sich, lädt der nächste Seitenwechsel die Seite einmal ganz."""
    try:
        d = hg_daten()
        e = d["display"]
        # 01.12.2026 (Idee #15): auch abgewählte Spiele und „Spiele aus“ gehören dazu
        aus = ",".join(sorted(e.get("pakete_aus") or []))
        return (d["persoenlich"] or (e["paket"] if e["an"] else "aus")) + ("|s0" if d.get("spiele_aus") else "") + ("|" + aus if aus else "")
    except Exception:
        return ""


def seiten_basis():
    try:
        if not current_user.is_authenticated:
            return "gast|" + _hg_kennung() + "|" + _START
        return "|".join(str(x) for x in (current_user.id, current_user.ist_eltern, ist_kiosk(), A.menue_lage(), A.turbo_an(),
                                         A.leiste_farbe(), _hg_kennung(), _START))
    except Exception:
        return ""


A.app.jinja_env.globals.update(seiten_basis=seiten_basis)


# ---------------------------------------------------------------------------
# 19.11.2026 (Wunsch „flüssig aus einem Guss“): Live-Kanal. Jeder Bildschirm hält eine ruhige Verbindung (/live) offen;
# sobald irgendwo etwas gespeichert wird (egal ob Kiosk, Handy, Kalender-Abgleich), meldet der Kalender „geändert“ –
# der Bildschirm frischt dann nur den Inhalt auf (ohne Neuladen). Erkannt wird das an der SQLite-Kennzahl
# „data_version“, die sich bei jedem Speichern ändert. Läuft ohne Anmeldung (es wird nur „geändert“ gemeldet).
# Braucht gunicorn mit Threads (--worker-class gthread), sonst blockiert die offene Verbindung einen Arbeitsprozess.
# ---------------------------------------------------------------------------
# Nur Änderungen an Dingen, die man sieht, zählen (nicht Systemwerte, Protokolle, Anmeldungen, Einstellungen).
# Kleine „Trigger“ in der Datenbank zählen bei jedem Speichern in diesen Tabellen einen Zähler hoch.
LIVE_TABELLEN = ("termine", "termin_personen", "termin_ausnahmen", "termin_kommentare", "externe_termine", "aufgaben",
                 "aufgabe_personen", "punkte_buchungen", "einloesungen", "belohnungen", "essen_plan", "rezepte", "einkauf",
                 "countdowns", "urlaube", "geburtstage", "mitnehmen", "mitnehmen_haken", "test003_nachrichten", "personen",
                 "muell_tonnen", "ferien", "hausaufgaben", "stundenplan", "event_proposals", "claude_ideen")


def live_einrichten():
    try:
        con = db._neue_verbindung()
        con.execute("CREATE TABLE IF NOT EXISTS test003_live (id INTEGER PRIMARY KEY, zaehler INTEGER NOT NULL DEFAULT 0)")
        con.execute("INSERT OR IGNORE INTO test003_live (id, zaehler) VALUES (1, 0)")
        da = {z[0] for z in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        # 24.11.2026 (Meldung „bis eine Minute nach dem Anmelden zuckt es“): Lebenszeichen (zuletzt_aktiv, alle 45 s) und
        # PIN-Zähler sind keine sichtbaren Änderungen – bei „personen“ zählen nur Änderungen an sichtbaren Spalten.
        if "personen" in da:
            spalten = [z[1] for z in con.execute("PRAGMA table_info(personen)")]
            sichtbar = [c for c in spalten if c not in ("zuletzt_aktiv", "pin_fehler", "pin_gesperrt_bis", "pin_laenge", "passwort_hash",
                                                        "pin_hash", "muster_hash", "tour_erledigt")]
            con.execute("DROP TRIGGER IF EXISTS t3live_personen_update")
            con.execute(f"CREATE TRIGGER t3live_personen_update AFTER UPDATE OF {', '.join(sichtbar)} ON personen "
                        f"BEGIN UPDATE test003_live SET zaehler = zaehler + 1 WHERE id = 1; END")
        for t in LIVE_TABELLEN:
            if t not in da:
                continue
            for art in ("INSERT", "UPDATE", "DELETE"):
                con.execute(f"CREATE TRIGGER IF NOT EXISTS t3live_{t}_{art.lower()} AFTER {art} ON {t} "
                            f"BEGIN UPDATE test003_live SET zaehler = zaehler + 1 WHERE id = 1; END")
        con.commit()
        con.close()
    except Exception as e:   # nie den Start verhindern
        print("Live-Kanal: Einrichten fehlgeschlagen:", e)


live_einrichten()


# Audit 26.11.2026 (bestätigter Fehler HOCH): Jede offene Seite hält hier einen Server-Platz (2 × 16). Verlassene Seiten
# merkte der Server erst beim nächsten Lebenszeichen (früher alle 20 s) – bei zügigem Blättern stauten sich bis zu 26
# verwaiste Verbindungen, und ALLE Geräte warteten bis zu 32 s. Jetzt: Lebenszeichen alle 3 s und höchstens LIVE_MAX
# Live-Verbindungen je Server-Teil (darüber: „in 5 s nochmal versuchen“). Beim Neuverbinden schickt der Browser den
# zuletzt gesehenen Stand mit (Last-Event-ID) – hat sich inzwischen etwas geändert, kommt die Meldung sofort.
import threading as _threading  # noqa: E402
LIVE_MAX = 10
_live_plaetze = _threading.BoundedSemaphore(LIVE_MAX)


@A.app.route("/live")
def live_kanal():
    import sqlite3
    import time
    from flask import Response, stream_with_context
    zuletzt = request.headers.get("Last-Event-ID", "")

    def strom():
        if not _live_plaetze.acquire(blocking=False):   # alle Live-Plätze belegt → später nochmal
            yield "retry: 5000\n\n"
            return
        con = None
        try:
            con = sqlite3.connect(f"file:{db.DB_PFAD}?mode=ro", uri=True, check_same_thread=False)

            def zaehler():
                z = con.execute("SELECT zaehler FROM test003_live WHERE id = 1").fetchone()
                return z[0] if z else 0
            dv, stand = con.execute("PRAGMA data_version").fetchone()[0], zaehler()
            yield f"retry: 3000\nid: {stand}\n\n"
            if zuletzt.isdigit() and int(zuletzt) != stand:   # während des Neuverbindens hat sich etwas geändert
                yield f"id: {stand}\nevent: geaendert\ndata: {stand}\n\n"
            beginn = letzter_ping = time.time()
            while time.time() - beginn < 300:        # nach 5 Minuten neu verbinden (räumt Threads auf)
                time.sleep(1)
                neu_dv = con.execute("PRAGMA data_version").fetchone()[0]
                if neu_dv != dv:                     # irgendwo wurde gespeichert – war es etwas Sichtbares?
                    dv = neu_dv
                    neu = zaehler()
                    if neu != stand:
                        stand = neu
                        yield f"id: {neu}\nevent: geaendert\ndata: {neu}\n\n"
                        continue
                if time.time() - letzter_ping >= 3:   # Audit: früher 20 s – so merkt der Server verlassene Seiten schnell
                    letzter_ping = time.time()
                    yield ": ping\n\n"
        finally:
            if con is not None:
                con.close()
            _live_plaetze.release()

    return Response(stream_with_context(strom()), mimetype="text/event-stream",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


# ---------------------------------------------------------------------------



# ---------------------------------------------------------------------------
# 20.11.2026 (Wunsch): Tageskacheln für ALLE immer „klein und passt sich den Terminen an“ (früher wählbar: Klein bis
# Riesig) – die Wahl „aufgeklappt / zugeklappt“ bleibt. Die Zeitleiste ist entfernt (immer aus).
# ---------------------------------------------------------------------------
def tag_hoehe_fest():
    return 0   # 0 = angepasst (wächst mit den Terminen)


def zeitleiste_aus():
    return {"an": False, "von": 8, "bis": 20, "px": 48}


A.tag_hoehe = A._tag_hoehe_std83 = tag_hoehe_fest
A.zeitleiste = A.zeitleiste_std = zeitleiste_aus
A.app.jinja_env.globals.update(tag_hoehe=tag_hoehe_fest, tag_hoehe_std=tag_hoehe_fest,
                               zeitleiste=zeitleiste_aus, zeitleiste_std=zeitleiste_aus)



def personen_bilder():
    """20.11.2026: Foto-Adresse je Person (für die Handy-Liste: Foto statt Emoji). Einmal je Seitenaufruf gelesen."""
    from flask import g
    try:
        if not hasattr(g, "_personen_bilder"):
            g._personen_bilder = {}
            for z in db.verbindung().execute("SELECT id, name, bild FROM personen WHERE bild IS NOT NULL AND bild != ''"):
                url = f"/bild/{z['id']}?v={z['bild']}"
                g._personen_bilder[z["id"]] = url
                g._personen_bilder[z["name"]] = url   # eingebundene Kalender kennen die Person nur über den Namen
        return g._personen_bilder
    except Exception:
        return {}


A.app.jinja_env.globals.update(personen_bilder=personen_bilder)


# ----------------------------------------------------------------------------------------------------------------------
# 20.11.2026 (Wunsch): Kiosk zeigt ganz leicht unten rechts, auf welchem Rechner er läuft (Modell + IP-Adressen).
# Hilft nach dem Umzug NUC6 -> NUC7 (der alte bleibt als Reserve): man sieht sofort, welcher gerade läuft.
# Werte werden 60 s zwischengespeichert; bei Fehlern bleibt die Anzeige einfach leer.
# ----------------------------------------------------------------------------------------------------------------------
import subprocess as _subprocess  # noqa: E402

_RECHNER_CACHE = {"zeit": 0.0, "text": ""}


def rechner_adressen():
    jetzt = _time.time()
    if jetzt - _RECHNER_CACHE["zeit"] < 60:
        return _RECHNER_CACHE["text"]
    # 21.11.2026 (Wunsch „unten rechts nur die WLAN-Adresse dieses NUC“): kein Modell, kein Kabel/Docker – nur WLAN (wl…)
    teile = []
    try:
        aus = _subprocess.run(["ip", "-4", "-o", "addr", "show", "scope", "global"],
                              capture_output=True, text=True, timeout=2).stdout
        for zeile in aus.splitlines():
            f = zeile.split()
            if len(f) >= 4 and f[1].startswith("wl"):
                teile.append(f[3].split("/")[0])
    except (OSError, _subprocess.SubprocessError):
        pass
    _RECHNER_CACHE.update(zeit=jetzt, text=" · ".join(teile))
    return _RECHNER_CACHE["text"]


A.app.jinja_env.globals.update(rechner_adressen=rechner_adressen)


# ----------------------------------------------------------------------------------------------------------------------
# 20.11.2026 (Wunsch): PV-Kachel „Sonnenbogen“ – aktuelle PV-Gesamtleistung + Tagesverlauf als Strahlen am Sonnenbogen.
# Quelle: Home Assistant (nur LESEN) – dieselben Sensoren und derselbe Zugang wie die PV-Kachel.
# Der Zugangsschlüssel steht NICHT im Code: er wird zur Laufzeit aus ~/familie/daten/home_assistant.env gelesen.
# Abruf im Hintergrund (Seite wartet nie auf HA); ist HA nicht erreichbar bzw. sind die Werte älter als 5 Minuten,
# liefert pv_stand() None → die Kachel erscheint nicht (Wunsch).
# ----------------------------------------------------------------------------------------------------------------------


# ----------------------------------------------------------------------------------------------------------------------
# 20.11.2026 (Wunsch „im Browser muss alles sehr schnell sein“): Antworten gepackt (gzip) verschicken. Die Wochenseite
# ist ungepackt ~900 KB, gepackt nur einen Bruchteil – spürbar am Handy/Laptop über WLAN. Nur Text-Antworten über 1,4 KB;
# nie Datenströme (/live), nie schon gepackte Dateien, nie Dateien direkt von der Platte (static, Bilder).
# ----------------------------------------------------------------------------------------------------------------------
import gzip as _gzip  # noqa: E402

_PACK_ARTEN = ("text/html", "application/json", "text/css", "application/javascript", "text/javascript", "text/plain",
               "image/svg+xml")


@A.app.after_request
def _gepackt_senden(antwort):
    try:
        if (antwort.direct_passthrough or antwort.is_streamed or antwort.status_code < 200 or antwort.status_code >= 300
                or antwort.headers.get("Content-Encoding") or antwort.mimetype not in _PACK_ARTEN
                or "gzip" not in (request.headers.get("Accept-Encoding") or "").lower()):
            return antwort
        daten = antwort.get_data()
        if len(daten) < 1400:
            return antwort
        antwort.set_data(_gzip.compress(daten, compresslevel=5))
        antwort.headers["Content-Encoding"] = "gzip"
        antwort.headers["Content-Length"] = str(len(antwort.get_data()))
        vary = antwort.headers.get("Vary")
        antwort.headers["Vary"] = (vary + ", Accept-Encoding") if vary else "Accept-Encoding"
    except Exception:
        pass   # im Zweifel ungepackt – Hauptsache, die Seite kommt an
    return antwort


# ----------------------------------------------------------------------------------------------------------------------
# 21.11.2026 (Wunsch): Stundenplan von Lena und Max aus WebUntis als Termine im Kalender (Uhrzeit, Fach, Raum, Lehrer,
# Ausfall, Vertretung, Klassenarbeit, Hausaufgaben) – KEINE Kachel. Je Kind einzeln an/aus. Logik: webuntis.py;
# der 30-Minuten-Abgleich (kalender_sync) holt die Stunden. Der Schlüssel wird hier nur gespeichert, nie angezeigt.
# ----------------------------------------------------------------------------------------------------------------------
import webuntis as _wu  # noqa: E402

A.GESCHUETZT = A.GESCHUETZT + ("/webuntis",)   # wie /kalender: Eltern


# ----------------------------------------------------------------------------------------------------------------------
# 21.11.2026 (Wunsch): Abruf-Takt je Kalender wählbar (Müll montags einmal, Mamas Dienstplan stündlich).
# Die Regel steht in kalender_sync.takt()/faellig(); hier nur Anzeige und Speichern.
# ----------------------------------------------------------------------------------------------------------------------
import kalender_sync as _ks  # noqa: E402


# ----------------------------------------------------------------------------------------------------------------------
# 23.11.2026 (Papas Wunsch „Kinder kennen die PIN – anders anmelden, abschaltbar unter System mit PIN“):
#  • Karte/Chip (RFID/NFC): USB-Leser am Wandbildschirm tippt die feste Kartennummer + Enter → sofort angemeldet.
#    Gespeichert wird nur ein Fingerabdruck (SHA-256) der Nummer, nie die Nummer selbst. Nur vom Wandbildschirm (localhost).
#  • Handy (QR): Wandbildschirm zeigt einen QR-Code (2 Minuten gültig); das eigene, angemeldete Handy bestätigt →
#    der Wandbildschirm meldet genau diese Person an. Der Code gilt nur für das Gerät, das ihn angefordert hat.
#  • Anmelde-Nachricht: jede Anmeldung → Handy-Nachricht an die Person („Du hast dich angemeldet …“), auf Wunsch auch an die Eltern.
#  • Die PIN bleibt immer. Schalter unter System & Wartung → 🔐 Anmeldung (/system/anmeldung, nur mit PIN).
# ----------------------------------------------------------------------------------------------------------------------


# ----------------------------------------------------------------------------------------------------------------------


# ----------------------------------------------------------------------------------------------------------------------


# ----------------------------------------------------------------------------------------------------------------------


# ----------------------------------------------------------------------------------------------------------------------


# ----------------------------------------------------------------------------------------------------------------------


# ----------------------------------------------------------------------------------------------------------------------


# ----------------------------------------------------------------------------------------------------------------------


# ----------------------------------------------------------------------------------------------------------------------


# ----------------------------------------------------------------------------------------------------------------------


# ----------------------------------------------------------------------------------------------------------------------


# ----------------------------------------------------------------------------------------------------------------------


# ----------------------------------------------------------------------------------------------------------------------


# ----------------------------------------------------------------------------------------------------------------------


# ----------------------------------------------------------------------------------------------------------------------


# ----------------------------------------------------------------------------------------------------------------------


# ----------------------------------------------------------------------------------------------------------------------


# ----------------------------------------------------------------------------------------------------------------------


# ----------------------------------------------------------------------------------------------------------------------


# ----------------------------------------------------------------------------------------------------------------------


# ----------------------------------------------------------------------------------------------------------------------


# ----------------------------------------------------------------------------------------------------------------------


# ----------------------------------------------------------------------------------------------------------------------


# ----------------------------------------------------------------------------------------------------------------------


# ----------------------------------------------------------------------------------------------------------------------
# --- Bereiche laden (automatisch, werkzeuge/bereich_verschieben.py) ---
# Die Bereiche stehen in eigenen Dateien (bereich_*.py) und werden hier am Ende geladen, damit alle Hilfen
# oben schon bereitstehen. Ihre Namen bleiben über neu_funktionen erreichbar (z. B. neu_funktionen.monitor_anwenden).
# fmt: off
from bereich_anmeldung import *  # noqa: E402,F401,F403
from bereich_anmeldung import _pin_schreiben  # noqa: E402,F401
from bereich_einstellungen import *  # noqa: E402,F401,F403
from bereich_energie import *  # noqa: E402,F401,F403
from bereich_energie import _pv_zugang  # noqa: E402,F401
from bereich_essen import *  # noqa: E402,F401,F403
from bereich_flug import *  # noqa: E402,F401,F403
from bereich_flug import _FLUG_CACHE, _LH_TOKEN, _OPENSKY, _ADSBFI  # noqa: E402,F401
from bereich_ideen import *  # noqa: E402,F401,F403
from bereich_kalender import *  # noqa: E402,F401,F403
from bereich_kopf import *  # noqa: E402,F401,F403
from bereich_kopf import _kopf_cd_wahl  # noqa: E402,F401
from bereich_muell import *  # noqa: E402,F401,F403
from bereich_muell import _tonne_gesicht  # noqa: E402,F401
from bereich_musik import *  # noqa: E402,F401,F403
from bereich_musik import _RADIOTEXT, _dauer_text, _oeffentliche_adresse  # noqa: E402,F401
from bereich_nachrichten import *  # noqa: E402,F401,F403
from bereich_schule import *  # noqa: E402,F401,F403
from bereich_spiele import *  # noqa: E402,F401,F403
import bereich_sprache  # noqa: E402,F401  (26.11.2026: 🔊 Sprache & Töne)
import bereich_stimmen_test  # noqa: E402,F401  (27.11.2026: 🎙 Stimmen-Testlabor unter System)
import bereich_lernplan  # noqa: E402,F401  (29.11.2026: 📚 Lernplan vor Tests)
import bereich_claude_arbeit  # noqa: E402,F401  (29.11.2026: 🤖 Was macht Claude gerade?)
import bereich_serien  # noqa: E402,F401  (29.11.2026: 🔥 Serien + 🤝 Team-Ziel)
import bereich_aenderungen  # noqa: E402,F401  (29.11.2026: 🔔 Änderungs-Hinweis + Verlauf)
import bereich_losfahren  # noqa: E402,F401  (29.11.2026: 🚗 Jetzt losfahren aufs Handy)
import bereich_routinen  # noqa: E402,F401  (29.11.2026: 🌅 Morgen-/Abend-Routinen)
import bereich_abo  # noqa: E402,F401  (29.11.2026: 📲 Kalender-Abo)
import bereich_essen_einkauf  # noqa: E402,F401  (29.11.2026: 🛒 Essen → Einkaufsliste)
import bereich_erfolge  # noqa: E402,F401  (29.11.2026: 🏅 Stufen, Abzeichen, Rückblick)
import bereich_stimmung  # noqa: E402,F401  (29.11.2026: 😊 Stimmung des Tages)
import bereich_schoner_termin  # noqa: E402,F401  (29.11.2026: 🕐 nächster Termin über der Diashow)
import bereich_punkte  # noqa: E402,F401  (29.11.2026: 🔄 Punkte zurücksetzen mit Rückgängig)
import bereich_controller  # noqa: E402,F401  (30.11.2026: 🎮 Spiele-Controller an der Wand)
from bereich_termine import *  # noqa: E402,F401,F403
from bereich_wandbildschirm import *  # noqa: E402,F401,F403
from bereich_wege import *  # noqa: E402,F401,F403
from bereich_wege import _geo_varianten  # noqa: E402,F401
import menue  # noqa: E402,F401  (29.11.2026, C1: ⚙️-Menü an EINER Stelle – muss als LETZTES geladen werden)

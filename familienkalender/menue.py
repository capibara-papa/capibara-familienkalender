"""menue.py – das ⚙️-Einstellungs-Menü an EINER Stelle (Strukturierung C1, 29.11.2026).

ZWECK:   Legt den Menübaum fest: 8 Abschnitte, je höchstens 8 Einträge, Sichtbarkeit JE EINTRAG.
         Plan: strukturierung/C1_PLAN.md (geprüft von Team-Prüfer, Gate 1).
LADEN:   Ganz am Ende von neu_funktionen.py. anwenden() baut A.EINST_BEREICHE neu. Seit C2 (29.11.2026) schreibt KEINE
         andere Datei mehr ins Menü (Wächter-Test test_menue_nur_an_einer_stelle) – bereich_* liefern nur Seite,
         Kurztext (A.EINST_TEXTE) und Suchwörter (STICHWORTE).
SICHT:   "alle" = auch Kinder sehen den Eintrag, "eltern" = nur Eltern. Der Merker je Abschnitt in EINST_BEREICHE
         bedeutet ab jetzt nur noch „Gruppe Allgemein“ (Kopfzeile „🏠 Allgemein“ + Farbe), NICHT mehr Sichtbarkeit.
RECHTE:  Das Menü regelt nur, was man SIEHT. Wer eine Seite öffnen darf, prüfen die Seiten selbst (_nur_eltern, GESCHUETZT).
NUR LINK: Seiten aus NUR_LINK stehen im Menü, gelten aber nicht als Einstellungsseite (kein festes Einstellungs-Fenster
         links) – Rucksack und Vorschläge bleiben an der Wand so breit wie bisher.
NEUE SEITE? Hier eintragen (Regeln: strukturierung/02_menue_navigation.md Abschnitt 4). Hat sie einen Kurztext, aber
         keinen Eintrag hier, schlägt test_menue_jede_einstellungsseite_eingetragen Alarm (Ausnahmen: OHNE_MENUE).
MODULE:  Ausgeschaltete Module (module_liste.py) blenden ihre Seiten UND ihre „Einstellungen dazu“ hier aus (G1a).
"""
from flask import request
from flask_login import current_user

import app as A
import neu_funktionen as N

ICH, ALLE = False, True
MITMACHEN = "🌟 Mitmachen"   # Abschnitt für die Handy-Knöpfe (C3) – über den Namen, nicht die Stelle   # Gruppe: False = „gilt nur für dich“, True = „🏠 Allgemein“
MENUE = [
    ("🙂 Meine Einstellungen", ICH, [
        ("/hintergruende", "🎨", "Hintergrund & Farbe", "alle"),
        ("/meine-ansicht", "🖌", "Meine Gestaltung", "alle"),
        ("/ich/bedienung", "🕹", "Bedienung & PIN", "alle"),
        ("/sprache-toene", "🗣", "Sprache & Stimme", "alle"),
        ("/abo", "📲", "Kalender aufs Handy (Abo)", "alle"),
        ("/ideen", "📮", "Ideen an Papa", "alle"),
    ]),
    (MITMACHEN, ALLE, [
        ("/routinen", "🌅", "Morgen- & Abend-Routinen", "alle"),
        ("/lernplan", "📚", "Lernplan (Tests & Arbeiten)", "alle"),
        ("/stimmung", "😊", "Stimmung des Tages", "alle"),
        ("/erfolge", "🏅", "Erfolge & Rückblick", "alle"),
        ("/teamziel", "🤝", "Team-Ziel", "alle"),
        ("/vorschlaege", "💡", "Termin vorschlagen", "alle"),
        ("/schule", "🎒", "Rucksack", "alle"),
        ("/mitnehmen", "🧳", "Mitnehmen (Eltern)", "eltern"),
    ]),
    ("📅 Kalender & Termine", ALLE, [
        ("/kalender", "🔗", "Kalender einbinden", "eltern"),
        ("/webuntis", "🏫", "WebUntis (Stundenplan)", "eltern"),
        ("/flugdaten", "✈️", "Flugdaten", "eltern"),
        ("/muell", "🗑️", "Müll-Abfuhr & Tonnen", "eltern"),
        ("/ferien", "🏖", "Ferien", "eltern"),
        ("/geburtstage", "🎂", "Geburtstage", "eltern"),
        ("/countdowns/einstellungen", "⏳", "Countdowns", "eltern"),
        ("/verlauf", "🕓", "Termin-Verlauf", "alle"),   # 29.11.: Papa – Kinder sehen es auch (transparent)
    ]),
    ("✅ Aufgaben & Punkte", ALLE, [
        ("/einstellungen/aufgaben", "📝", "Aufgaben-Regeln", "eltern"),
        ("/punkte", "⭐", "Punkte & Belohnungen", "eltern"),
        ("/mahnung", "😠", "Überfällige Aufgaben", "eltern"),
        ("/punkte-zuruecksetzen", "🔄", "Punkte zurücksetzen", "eltern"),   # 29.11.: bleibt auch bei Punkte AUS sichtbar
    ]),
    ("🖥 Wandbildschirm", ALLE, [
        ("/wandbildschirm", "🖥", "Übersicht", "eltern"),
        ("/einstellungen/woche", "🗓", "Wochenansicht", "eltern"),
        ("/hintergruende-familie", "🌄", "Hintergrund für alle", "eltern"),
        ("/gestaltung-familie", "🎛", "Gestaltung für alle", "eltern"),
        ("/fotos", "🖼", "Bildschirm­schoner & Fotos", "eltern"),
        ("/system/bewegungsmelder", "👀", "Bewegungs­melder", "eltern"),
        ("/putzmodus", "🧽", "Putzmodus", "alle"),
        ("/einstellungen/spiele", "👾", "Spiele", "eltern"),   # 01.12.2026 (Idee #15): alle/einzeln abschaltbar – hinten, damit die Nummern bleiben
    ]),
    ("🔔 Ton & Nachrichten", ALLE, [
        ("/benachrichtigungen", "📱", "Handy-Erinnerungen", "eltern"),
        ("/einstellungen/sprache", "🔊", "Alexa & Lautsprecher", "eltern"),
        ("/system/stimmen", "🎙", "Stimmen-Testlabor", "eltern"),
    ]),
    ("👪 Familie & Zugang", ALLE, [
        ("/personen", "👤", "Personen, Passwörter & PIN", "eltern"),
        ("/einstellungen/gaeste", "👴", "Gäste & Hinweis-Karten", "eltern"),
        ("/einstellungen/rechte", "🧭", "Wer darf was?", "eltern"),
        ("/einstellungen/bereiche", "🧩", "Module & Bereiche", "eltern"),
        ("/system/anmeldung", "🔐", "Anmeldung (Karte, Handy)", "eltern"),
        ("/einstellungen/sicherheit", "🔒", "Datenschutz & Sicherheit", "eltern"),
    ]),
    ("🔧 System & Wartung", ALLE, [
        ("/systemstatus", "🩺", "Systemstatus & Updates", "eltern"),
        ("/sicherung", "💾", "Sicherung & Wieder­herstellung", "eltern"),
        ("/historie", "📖", "Einstellungs-Protokoll", "eltern"),
        ("/claude-ideen", "🤖", "Ideen für Claude", "eltern"),
        ("/claude-arbeit", "🛠", "Was macht Claude gerade?", "eltern"),
        ("/system/radar", "📡", "Radar", "eltern"),   # 30.11.2026 (Papa: gehört zu System & Wartung)
        ("/system/controller", "🎮", "Controller", "eltern"),   # 30.11.2026 (Papa: „PS4 Controller als Option ein/aus“)
        ("/system", "🔌", "Ausschalten / Neustart", "eltern"),   # immer Letzter (rot)
    ]),
]
NUR_LINK = {"/schule", "/vorschlaege"}
KURZTEXTE = {
    "/schule": "Was muss heute und morgen in den Rucksack? Packliste je Kind.",
    "/vorschlaege": "Kinder schlagen Termine vor, Eltern nehmen sie an oder lehnen mit Grund ab.",
    "/claude-arbeit": "Woran Claude gerade arbeitet – Stand und letzte Schritte.",
}

# Seiten MIT Kurztext (A.EINST_TEXTE), die bewusst NICHT im ⚙️-Menü stehen (Test prüft: alles andere steht in MENUE)
OHNE_MENUE = set()

FUER_KINDER = set()   # Pfade mit Sicht „alle“
REST = []             # Einträge der Grundliste in app.py, die im Plan fehlen (Test meldet sie)


def _routen():
    return {r.rule for r in A.app.url_map.iter_rules()}


def anwenden():
    vorrat = {p: (p, s, n) for _, _, seiten in A.EINST_BEREICHE for p, s, n in seiten}
    routen = _routen()
    neu, geplant = [], set()
    FUER_KINDER.clear()
    eltern_pfade = set()
    for titel, gruppe, eintraege in MENUE:
        seiten = []
        for p, s, n, sicht in eintraege:
            geplant.add(p)
            if p not in vorrat and p not in routen:
                continue   # Seite gibt es (noch) nicht – nichts Totes ins Menü
            seiten.append((p, s, n))
            (FUER_KINDER if sicht == "alle" else eltern_pfade).add(p)
        neu.append((titel, gruppe, seiten))
    REST[:] = [v for p, v in vorrat.items() if p not in geplant]
    if REST:   # nichts geht verloren: vor „Ausschalten“, nur Eltern
        system = neu[-1][2]
        stelle = next((i for i, x in enumerate(system) if x[0] == "/system"), len(system))
        system[stelle:stelle] = REST
        eltern_pfade |= {p for p, _, _ in REST}
    A.EINST_BEREICHE[:] = [b for b in neu if b[2]]
    N.NUR_ELTERN_SEITEN.clear()           # nur zur Auskunft (wird seit C2 nirgends mehr ausgewertet)
    N.NUR_ELTERN_SEITEN.update(eltern_pfade)
    for p, t in KURZTEXTE.items():
        A.EINST_TEXTE.setdefault(p, t)


def _sichtbar(pfad):
    return current_user.ist_eltern or pfad in FUER_KINDER


def _menue_pfad():
    """01.12.2026 (Idee #16, Papa: „geht man auf 2.6, geht das Menü weg“): welcher Menüpunkt gerade „aktiv“ ist.
    - PIN-Abfrage vor System-Seiten (/pin?weiter=/system/radar) zählt als die Seite dahinter → Menü bleibt offen.
    - NUR_LINK-Seiten (Rucksack, Vorschläge) nur dann, wenn sie AUS DEM MENÜ geöffnet wurden (?menue=1) – über den
      Kreis links bleiben sie breit wie bisher."""
    p = request.path
    if p == "/pin":
        w = (request.args.get("weiter") or "").split("?", 1)[0]
        if w.startswith("/") and not w.startswith("//"):
            return w
    if p in NUR_LINK and request.args.get("menue") != "1":
        return None
    return p


def einst_bereiche():
    """Alle Abschnitte für die angemeldete Person – Sichtbarkeit je Eintrag, ausgeschaltete Bereiche fehlen."""
    try:
        if not current_user.is_authenticated:
            return []
        aus = set(N.neu_aus_pfade())
        aus |= set(N.module_aus_einstellungen())   # G1a: „Einstellungen dazu“ ausgeschalteter Module (module_liste.py)
        liste, jetzt = [], _menue_pfad()
        # 29.11.2026 (Papa: „Menü bitte nummerieren“): feste Nummern aus dem ganzen Baum – „5.7 Putzmodus“ heißt für alle gleich
        for i, (n, gruppe, seiten) in enumerate(A.EINST_BEREICHE, 1):
            s = [{"pfad": p, "symbol": sy, "name": t, "nr": f"{i}.{j}", "aktiv": p == jetzt,
                  "href": p + "?menue=1" if p in NUR_LINK else p}
                 for j, (p, sy, t) in enumerate(seiten, 1) if _sichtbar(p) and p not in aus]
            if s:
                liste.append({"name": f"{i}. {n}", "titel": n, "eltern": gruppe, "seiten": s})
        return liste
    except Exception:
        return []


def einst_navigation():
    """Linke Spalte – nur auf Einstellungsseiten (NUR_LINK-Seiten nur aus dem Menü geöffnet, siehe _menue_pfad), sonst None."""
    try:
        if not current_user.is_authenticated:
            return None
        liste = einst_bereiche()
        if not any(s["aktiv"] for g in liste for s in g["seiten"]):
            return None
        return [{"name": g["name"], "seiten": g["seiten"]} for g in liste]
    except Exception:
        return None


def mitmachen_knoepfe():
    """C3 (29.11.2026): Knöpfe „🌟 Mitmachen“ fürs Handy – dieselben Einträge und dieselbe Filterung wie im ⚙️-Menü
    (Kinder-Sicht, ausgeschaltete Bereiche). Neue Mitmachen-Seiten kommen so von selbst aufs Handy."""
    try:
        return next((g["seiten"] for g in einst_bereiche() if g["titel"] == MITMACHEN), [])
    except Exception:
        return []


anwenden()
A.app.jinja_env.globals.update(mitmachen_knoepfe=mitmachen_knoepfe)
A.einst_bereiche, A.einst_navigation = einst_bereiche, einst_navigation
N.einst_bereiche, N.einst_navigation = einst_bereiche, einst_navigation
A.app.jinja_env.globals.update(einst_bereiche=einst_bereiche, einst_navigation=einst_navigation)

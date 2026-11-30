"""module_liste.py – EINE Quelle für alle ein-/ausschaltbaren Module (Strukturierung G1a, 29.11.2026).

ZWECK:   Steckbrief je Modul: Schlüssel, Symbol, Titel, Beschreibung, welche Seiten gesperrt/ausgeblendet werden und
         welche Einstellungsseiten (Menüpfade aus menue.MENUE) dazugehören. Die Seite /einstellungen/bereiche zeigt
         die Module in GENAU dieser Reihenfolge als Karten.
ABLEITUNG: neu_funktionen.BEREICHE, _BEREICH_PFADE, MODUL_PFADE, MODUL_EIGENE und der Abgleich mit der alten
         Tabelle `module` (früher gleiches={…} in bereich_einstellungen) werden HIER herausgelesen – nirgends sonst
         gepflegt (Test: tests/test_module.py, alte Werte als Kopie == neue).
FELDER:  schalter     "bereich" = gespeichert als einstellungen.bereich_aus_<schluessel> = '1'
                      "modul"   = nur Tabelle `module` (aktiv 0/1), kein eigener Bereichs-Schalter
                      "einstellung" = ein schon vorhandener Haupt-Schalter (Feld einst, z. B. sprache_an): '0' = aus,
                                  '1' oder keine Zeile = an. So gibt es keine zweite Wahrheit (G1c).
         einst        nur bei schalter "einstellung": Schlüssel in der Tabelle einstellungen
         seiten       Bereich aus: Seiten gesperrt (auch per direktem Link) und aus Leisten/Menüs ausgeblendet
         alt_modul    Schlüssel in der Tabelle `module`, der beim Schalten mitgeschaltet wird (oder None)
         alt_seiten   Tabelle `module` aus: diese Seiten verschwinden aus Leisten/Menüs (nicht gesperrt)
         einstellungen Menüpfade (menue.MENUE), die zu diesem Modul gehören: auf der Modul-Seite als Links
                      „Einstellungen dazu“, bei „aus“ fehlen sie im ⚙️-Menü. Jeder Menüpfad gehört höchstens EINEM Modul.
         braucht      (freiwillig, nur schalter "bereich") Schlüssel eines anderen Bereichs: ist der aus, gilt dieses Modul
                      rechnerisch auch als aus – sein eigener Schalter bleibt aber gespeichert (z. B. beloni braucht punkte).
NEUES MODUL? Hier einen Eintrag anlegen (keine Liste in einem bereich_*.py ergänzen). Der Kalender selbst ist kein
         Modul (immer an).
IMPORTE: keine (reine Daten + kleine Lese-Funktionen).
"""

MODULE = [
    {"schluessel": "aufgaben", "symbol": "✅", "titel": "Aufgaben & Punkte",
     "text": "Aufgaben, Punkte – und damit auch Beloni & Podest.",
     "schalter": "modul", "seiten": [], "alt_modul": "aufgaben", "alt_seiten": ["/aufgaben", "/beloni", "/podest", "/punkte"],
     "einstellungen": ["/einstellungen/aufgaben", "/mahnung"]},   # G1c: „/punkte“ gehört jetzt zu „beloni“
    # 29.11.2026 (Papa „Punkte komplett aus“): Haupt-Schalter für ALLE Punkte. Aus: punkte_bewegen() bucht nichts mehr,
    # keine ⭐-Anzeige (Jinja punkte_an(), window.PUNKTE_AN). Belohnungen hängen daran („braucht“ bei beloni).
    # „Punkte zurücksetzen“ (/punkte-zuruecksetzen, bereich_punkte.py) bleibt bewusst auch bei AUS erreichbar.
    {"schluessel": "punkte", "symbol": "⭐", "titel": "Punkte",
     "text": "Punkte für Aufgaben, Routinen und den Lernplan – dazu Erfolge und das Team-Ziel. Aus: Es gibt keine Punkte "
             "mehr und nirgends steht ein ⭐ (Aufgaben, Handy, Wand, Routinen, Lernplan). Belohnungen, Podest, Erfolge und "
             "Team-Ziel sind mit aus. Die Stände bleiben gespeichert – beim Einschalten geht es ab dort weiter.",
     "schalter": "bereich", "seiten": ["/teamziel", "/erfolge"], "alt_modul": None, "alt_seiten": [],
     "einstellungen": ["/teamziel", "/erfolge"]},
    {"schluessel": "essen", "symbol": "🍽", "titel": "Essen & Einkaufen",
     "text": "Essensplan, Rezepte und Einkaufsliste – auch das Essen an den Tagen im Kalender.",
     "schalter": "bereich", "seiten": ["/essen", "/einkauf", "/rezept"], "alt_modul": "essen",
     "alt_seiten": ["/essen", "/einkauf"], "einstellungen": []},
    # G1c (29.11.2026, Papa „Punkte schaltbar“): Punkte stecken in Aufgaben, Routinen, Erfolgen, Handy und Wand (viele
    # Stellen) – deshalb schaltet dieses Modul nur das Drumherum: Beloni, Podest und die Seite „Punkte & Belohnungen“.
    {"schluessel": "beloni", "symbol": "🎁", "titel": "Belohnungen (Beloni & Podest)",
     "text": "Punkte gegen Belohnungen einlösen (Beloni), die Punkte-Rangliste (Podest) und die Seite „Punkte & "
             "Belohnungen“. Aus: diese Seiten sind gesperrt und verschwinden aus Menü und Leisten. Aufgaben bringen "
             "weiter Punkte – sie zählen still weiter und sind beim Einschalten wieder da.",
     "schalter": "bereich", "seiten": ["/beloni", "/podest", "/punkte"], "alt_modul": None, "alt_seiten": [],
     "einstellungen": ["/punkte"], "braucht": "punkte"},   # Punkte aus ⇒ auch aus (eigener Schalter bleibt gespeichert)
    {"schluessel": "nachrichten", "symbol": "💬", "titel": "Nachrichten",
     "text": "Kurznachrichten in der Familie und der Hinweis auf neue Nachrichten.",
     "schalter": "bereich", "seiten": ["/nachrichten"], "alt_modul": None, "alt_seiten": [], "einstellungen": []},
    {"schluessel": "rucksack", "symbol": "🎒", "titel": "Rucksack",
     "text": "Packliste, Hausaufgaben, Packregeln und Elternbrief-Scan.",
     "schalter": "bereich", "seiten": ["/schule", "/brief"], "alt_modul": "schule", "alt_seiten": ["/schule"],
     "einstellungen": ["/schule"]},
    {"schluessel": "countdowns", "symbol": "⏳", "titel": "Countdowns",
     "text": "Countdown-, Geburtstags- und Ferien-Kacheln unter dem Kalender. Aus: Der Kalender wird um die Kacheln größer.",
     "schalter": "bereich", "seiten": ["/countdowns"], "alt_modul": "geburtstage", "alt_seiten": ["/countdowns"],
     "einstellungen": ["/countdowns/einstellungen"]},
    {"schluessel": "musik", "symbol": "🎵", "titel": "Musik",
     "text": "MP3s, Hörspiele und Radio.",
     "schalter": "modul", "seiten": [], "alt_modul": "musik", "alt_seiten": ["/musik", "/podcasts"], "einstellungen": []},
    # G1c (29.11.2026): Stimme = GENAU der vorhandene Haupt-Schalter „Sprache am Wandbildschirm“ (sprache_an, /sprache-toene)
    {"schluessel": "stimme", "symbol": "🗣", "titel": "Stimme",
     "text": "Der Wandbildschirm spricht: Begrüßung, Erinnerungen, Test-Alarm, Countdown-Kacheln, Lob nach Spielen, "
             "Petzen. Aus: Er bleibt ganz still – keine Ansagen und keine Sprech-Figur. Gleicher Schalter wie "
             "„Sprache am Wandbildschirm an“ in „Sprache & Stimme“.",
     "schalter": "einstellung", "einst": "sprache_an", "seiten": [], "alt_modul": None, "alt_seiten": [],
     "einstellungen": ["/sprache-toene", "/system/stimmen"]},
    {"schluessel": "fotos", "symbol": "🖼", "titel": "Fotos & Bildschirmschoner",
     "text": "Fotos im Bildschirmschoner.",
     "schalter": "modul", "seiten": [], "alt_modul": "fotos", "alt_seiten": [], "einstellungen": []},
    # G1c (29.11.2026, Papa „Schoner schaltbar“): „Fotos & Bildschirmschoner“ deckt die bewegten Szenen nicht ab
    {"schluessel": "schoner_szenen", "symbol": "🎨", "titel": "Bewegte Szenen im Schoner",
     "text": "Animierte Hintergründe (Weltall, Aquarium, Spiele …) im Bildschirmschoner – allein oder zwischen den "
             "Fotos. Aus: Der Schoner zeigt nur Fotos/Bilder und die Uhr (ohne Fotos: Uhr auf Schwarz). Monitor aus "
             "und Nachtmodus laufen wie immer.",
     "schalter": "bereich", "seiten": [], "alt_modul": None, "alt_seiten": [], "einstellungen": []},
    {"schluessel": "spiele", "symbol": "🎮", "titel": "Spiele",
     "text": "Die Spiele im Bildschirmschoner (LeuchtBikes, Retro-Spiele …): laufen als Vorführung, mit dem "
             "versteckten 🎮 5 Minuten selbst spielbar, mit Bestenliste. Aus: kein 🎮-Knopf, keine Spiel-Szenen im "
             "Schoner und in der Hintergrund-Auswahl, Punkte-Eintrag und Bestenliste gesperrt. Die anderen Szenen bleiben.",
     "schalter": "bereich", "seiten": ["/spiele"], "alt_modul": None, "alt_seiten": [], "einstellungen": []},
    # 17.11.2026 (Wunsch): reine Anzeige-Schalter ohne eigene Seiten
    {"schluessel": "familie_spalte", "symbol": "👨‍👩‍👧‍👦", "titel": "Spalte „Familie“",
     "text": "Eigene Spalte im Kalender für gemeinsame Termine, Ferien, Feiertage und "
             "Mitnehmen. Aus: Das steht dann direkt bei jeder Person, die Personen-Spalten werden breiter.",
     "schalter": "bereich", "seiten": [], "alt_modul": None, "alt_seiten": [], "einstellungen": []},
    {"schluessel": "erledigt_karte", "symbol": "✅", "titel": "Karte „Erledigt“",
     "text": "Liste der erledigten Aufgaben unten neben den Countdowns. Aus: Erledigte Aufgaben "
             "bleiben grau im Kalender stehen (mit Konfetti oder Feuerwerk beim Abhaken).",
     "schalter": "bereich", "seiten": [], "alt_modul": None, "alt_seiten": [], "einstellungen": []},
    # 26.11.2026: Bereich „Heizung“ auf Wunsch entfernt (Papa nutzt dafür Home Assistant über den Kreis unten rechts)
    # 29.11.2026: die folgenden drei wurden bis G1a per append ergänzt in bereich_aenderungen/-stimmung/-schoner_termin
    {"schluessel": "aenderungs_hinweis", "symbol": "🔔", "titel": "Änderungs-Hinweis",
     "text": "Kleiner Hinweis oben im Kalender, wenn jemand einen "
             "Termin eingetragen, verschoben oder gelöscht hat, und die Seite „Verlauf“. Aus: kein Hinweis, Seite gesperrt.",
     "schalter": "bereich", "seiten": ["/verlauf"], "alt_modul": None, "alt_seiten": [], "einstellungen": ["/verlauf"]},
    {"schluessel": "stimmung", "symbol": "😊", "titel": "Stimmung des Tages",
     "text": "Jeder tippt einmal am Tag, wie es ihm geht – kleines Bläschen am "
             "Gesicht oben im Kalender. Aus: kein Bläschen, Seite gesperrt.",
     "schalter": "bereich", "seiten": ["/stimmung"], "alt_modul": None, "alt_seiten": [], "einstellungen": ["/stimmung"]},
    {"schluessel": "schoner_termin", "symbol": "🕐", "titel": "Nächster Termin im Bildschirmschoner",
     "text": "Über der Uhr der Diashow stehen die nächsten "
             "zwei Termine mit Restzeit („in 25 Min.“). Aus: nur die Uhr.",
     "schalter": "bereich", "seiten": [], "alt_modul": None, "alt_seiten": [], "einstellungen": []},
]


def modul(schluessel):
    """Steckbrief eines Moduls (dict) oder None."""
    return next((m for m in MODULE if m["schluessel"] == schluessel), None)


def bereiche():
    """Bereichs-Schalter im alten Format (schluessel, symbol, titel, text, seiten) – für neu_funktionen.BEREICHE."""
    return [(m["schluessel"], m["symbol"], m["titel"], m["text"], list(m["seiten"])) for m in MODULE if m["schalter"] == "bereich"]


def modul_eigene():
    """Module nur der Tabelle `module` (ohne Bereichs-Schalter): {schluessel: (symbol, titel, text)}."""
    return {m["schluessel"]: (m["symbol"], m["titel"], m["text"]) for m in MODULE if m["schalter"] == "modul"}


def alt_modul_pfade():
    """Tabelle `module`: {alt_modul: alt_seiten} – früher MODUL_PFADE."""
    return {m["alt_modul"]: list(m["alt_seiten"]) for m in MODULE if m["alt_modul"]}


def einst_schalter():
    """G1c: Module, die einen vorhandenen Haupt-Schalter benutzen: {schluessel: einstellungs-schluessel}."""
    return {m["schluessel"]: m["einst"] for m in MODULE if m["schalter"] == "einstellung"}


def braucht():
    """Abhängige Bereiche: {schluessel: schluessel des Bereichs, ohne den es nicht geht} (z. B. beloni → punkte)."""
    return {m["schluessel"]: m["braucht"] for m in MODULE if m.get("braucht")}


def einstellungs_pfade(aus):
    """Menüpfade („Einstellungen dazu“) der Module, deren Schlüssel in aus stehen."""
    return [p for m in MODULE if m["schluessel"] in aus for p in m["einstellungen"]]

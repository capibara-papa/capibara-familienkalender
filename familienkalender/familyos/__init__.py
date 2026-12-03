"""FamilyOS-Erweiterung für den bestehenden Familienkalender.

ZWECK:          Bindet die FamilyOS-Bausteine in die bestehende Flask-App ein.
VERANTWORTUNG:  Datenbank-Erweiterung beim Start anwenden (einmalig, versioniert) und die
                Datenschnittstelle /api/v1 registrieren.
ZUSAMMENSPIEL:  Aufgerufen aus app.py mit einer Zeile: ``familyos.einbinden(app, db.verbindung)``.
                Nutzt migration.py und api.py.
GRUNDREGELN:    Grundlage für alle Regeln 1–8 (Trigger aus migration.py, Prüfung in regeln.py).
"""

from . import migration

__all__ = ["einbinden", "migration", "alexa_einhaengen"]


def einbinden(app, verbindung):
    """Wendet die Datenbank-Erweiterung an und registriert die Schnittstelle.

    Warum hier: Die App startet mit mehreren Arbeitsprozessen; die Migration
    schützt sich selbst per Schreibsperre und läuft nur einmal.
    """
    con = verbindung()
    try:
        migration.ausfuehren(con)
    finally:
        con.close()
    app.config["FAMILYOS_SCHEMA"] = migration.ZIEL_VERSION
    app.config["FAMILYOS_VERBINDUNG"] = verbindung
    from .api import bp
    from . import verwaltung  # noqa: F401  (hängt seine Routen an bp)
    from . import quellen  # noqa: F401  (Kalender-Quellen, MüllALARM)
    from . import essen  # noqa: F401  (Essen, Rezepte, Einkauf)
    from . import schule  # noqa: F401  (Stundenplan, Hausaufgaben, Packliste)
    from . import extras  # noqa: F401  (Countdowns, Kommentare, Ferien-Prüfung)
    from . import alexa  # noqa: F401  (Alexa-Benachrichtigungen über Notify Me)
    from . import voicemonkey  # noqa: F401  (Alexa-Durchsagen über Voice Monkey)
    from . import hintergrund  # noqa: F401  (Hintergrund-Galerie, Hilfe-Kästen)
    from . import ueberwachung  # noqa: F401  (Pi-Überwachung, Wächter-Meldungen)
    from . import ansage  # noqa: F401  (Sprachansagen auf Google Nest / HomePod, S7d)
    from . import medien  # noqa: F401  (Musik: MP3, Cover-Automatik, S7)
    from . import bild_des_tages  # noqa: F401  (Bild des Tages im Schoner, H19)
    from . import ideen  # noqa: F401  (Ideen & Wünsche für FamilyOS, K10)
    from . import sudo  # noqa: F401  (Sudo-Bereich nur für Papa, K11)
    from . import display  # noqa: F401  (Display-Schlaf H16, /blocked B6.4)
    from . import einrichtung  # noqa: F401  (Einrichtungsassistent K3)
    from . import scan  # noqa: F401  (Elternbrief-Scan C28)
    from . import mitglieder  # noqa: F401  (Mitglieder verwalten)
    from .web import bp as web_bp   # nur noch für /blocked (display.py) – die Flutter-App /app ist entfernt
    if "familyos_api" not in app.blueprints:
        app.register_blueprint(bp)
    if "familyos_web" not in app.blueprints:
        app.register_blueprint(web_bp)


def alexa_einhaengen(modul_globals):
    """Eine Zeile am Ende von app.py (nur diese eine Änderung an der alten App):
    - Handy-Nachrichten zusätzlich an Alexa (nur wenn eingeschaltet)
    - Meldungen des Wächters zuschaltbar je Elternteil und je Prüfung (S7b)
    - Sprachansagen auf Google Nest / HomePod (S7d, nur wenn eingeschaltet)."""
    from .alexa import einhaengen
    from .ansage import einhaengen as ansage_einhaengen
    from .ueberwachung import einhaengen as waechter_einhaengen
    from .voicemonkey import einhaengen as vm_einhaengen
    einhaengen(modul_globals)
    waechter_einhaengen(modul_globals)
    ansage_einhaengen(modul_globals)
    vm_einhaengen(modul_globals)   # Alexa-Durchsagen über Voice Monkey (nur wenn eingeschaltet)

"""Die Grundregeln von FamilyOS an einer zentralen Stelle.

ZWECK:          Entscheidet für jede schreibende Aktion, ob sie erlaubt ist – unabhängig davon,
                ob sie von der Flutter-App, der alten Oberfläche oder dem MCP-Server kommt.
VERANTWORTUNG:  Rechteprüfung (Kompetenz-Matrix), Kinder-Termin-Gesetz, Lösch-Sperre,
                Schutz vergangener Tage, Kalender-Modul, Abhak-Nachricht.
ZUSAMMENSPIEL:  Nutzt die Tabellen aus migration.py. Wird von api.py (Stufe 2) und mcp.py
                (Stufe 8) aufgerufen. Die Datenbank-Trigger sind die zweite Sicherung.
GRUNDREGELN:    1, 2, 3, 4, 7.
"""

from datetime import date, datetime


class RegelVerstoss(Exception):
    """Eine Aktion verstößt gegen eine Grundregel oder ein fehlendes Recht.

    ``code`` entspricht dem HTTP-Status (403 verboten, 400 ungültig), damit API und
    MCP-Server dieselbe Antwort geben.
    """

    def __init__(self, code, text):
        super().__init__(text)
        self.code = code
        self.text = text


def _rolle(person):
    return person["rolle"]


def darf(con, person, recht):
    """Prüft ein Recht: zuerst die persönliche Ausnahme, dann die Rolle.

    Feste Rechte (Regel 3) gelten nur für Eltern – egal was eingestellt ist.
    """
    if _rolle(person) not in ("eltern", "kind"):
        return False  # nicht angemeldet: keinerlei Rechte
    zeile = con.execute("SELECT fest FROM rechte WHERE schluessel = ?", (recht,)).fetchone()
    if zeile is None:
        return False
    if zeile[0] == 1:
        return _rolle(person) == "eltern"
    eigen = con.execute("SELECT erlaubt FROM person_rechte WHERE person_id = ? AND recht = ?",
                        (person["id"], recht)).fetchone()
    if eigen is not None:
        return eigen[0] == 1
    rolle = con.execute("SELECT erlaubt FROM rollen_rechte WHERE rolle = ? AND recht = ?",
                        (_rolle(person), recht)).fetchone()
    return rolle is not None and rolle[0] == 1


def _datum(wert):
    """Liest '2026-11-13', '2026-11-13T16:00' oder '2026-11-13 16:00:00' als Datum."""
    if isinstance(wert, datetime):
        return wert.date()
    if isinstance(wert, date):
        return wert
    return date.fromisoformat(str(wert)[:10])


def ist_vergangen(wert, heute=None):
    """True, wenn der Tag vor heute liegt (Grundregel 4)."""
    return _datum(wert) < (heute or date.today())


def termin_anlegen_entscheiden(con, person, personen_ids, start, heute=None):
    """Kinder-Termin-Gesetz (Grundregel 2) und Schutz der Vergangenheit (Grundregel 4).

    ``personen_ids``: Liste der Personen, für die der Termin gilt; ``None`` = alle (Familie).
    Rückgabe: ``"direkt"`` (sofort eintragen) oder ``"vorschlag"`` (event_proposals, Eltern
    entscheiden). Wirft RegelVerstoss, wenn gar nichts erlaubt ist.
    """
    if ist_vergangen(start, heute):
        raise RegelVerstoss(400, "Der Termin liegt in der Vergangenheit.")
    if darf(con, person, "termine_anlegen"):
        return "direkt"
    nur_fuer_sich = personen_ids is not None and set(personen_ids) == {person["id"]}
    if nur_fuer_sich and darf(con, person, "termine_eigene_anlegen"):
        return "direkt"
    if darf(con, person, "termine_vorschlagen"):
        return "vorschlag"
    raise RegelVerstoss(403, "Du darfst hier keine Termine eintragen.")


def termin_aenderbar(termin, heute=None):
    """Ein Termin ist änderbar, solange er nicht vergangen ist (gleiche Regel wie der Trigger)."""
    heute = heute or date.today()
    if not ist_vergangen(termin["ende"], heute):
        return True
    serie = (termin["wiederholung"] or "") != ""
    bis = termin["wiederholung_bis"] if "wiederholung_bis" in termin.keys() else None
    return serie and not (bis and ist_vergangen(bis, heute))


def termin_aendern_pruefen(con, person, termin, heute=None):
    """Bearbeiten: Recht nötig und Termin darf nicht vergangen sein."""
    if not termin_aenderbar(termin, heute):
        raise RegelVerstoss(403, "Vergangene Termine sind schreibgeschützt.")
    if not darf(con, person, "termine_bearbeiten"):
        raise RegelVerstoss(403, "Du darfst Termine nicht bearbeiten.")


def loeschen_pruefen(con, person, art, eintrag=None, heute=None):
    """Strikte Lösch-Sperre (Grundregel 3): nur Eltern; Vergangenes bleibt (Grundregel 4)."""
    recht = {"termin": "termine_loeschen", "aufgabe": "aufgaben_loeschen"}[art]
    if not darf(con, person, recht):
        raise RegelVerstoss(403, "Nur Eltern dürfen löschen.")
    if eintrag is not None and art == "termin" and not termin_aenderbar(eintrag, heute):
        raise RegelVerstoss(403, "Vergangene Termine sind schreibgeschützt.")
    if eintrag is not None and art == "aufgabe" and eintrag["erledigt"] and eintrag["erledigt_am"] \
            and ist_vergangen(eintrag["erledigt_am"], heute):
        raise RegelVerstoss(403, "An vergangenen Tagen erledigte Aufgaben sind schreibgeschützt.")


def abhaken_pruefen(con, person, aufgabe):
    """Wer darf welche Aufgabe abhaken? Eigene mit 'aufgaben_eigene_abhaken', fremde nur mit
    'aufgaben_alle_abhaken'. Freie Aufgaben (ohne Person) zählen als eigene, sobald übernommen."""
    eigene = aufgabe["person_id"] == person["id"]
    if eigene and darf(con, person, "aufgaben_eigene_abhaken"):
        return
    if darf(con, person, "aufgaben_alle_abhaken"):
        return
    raise RegelVerstoss(403, "Diese Aufgabe darfst du nicht abhaken.")


def abhak_nachricht(kind_name, aufgabe_titel, zeitpunkt=None):
    """Text der Eltern-Push-Nachricht (Grundregel 3): Name, Aufgabe, exakter Zeitstempel."""
    zeitpunkt = zeitpunkt or datetime.now()
    titel = f"✅ {kind_name} hat etwas erledigt"
    text = f"„{aufgabe_titel}“ – {zeitpunkt:%d.%m.%Y, %H:%M:%S} Uhr"
    return titel, text


def modul_schalten_pruefen(con, schluessel, aktiv):
    """Grundregel 1: Der Kalender lässt sich nicht abschalten."""
    z = con.execute("SELECT fest FROM module WHERE schluessel = ?", (schluessel,)).fetchone()
    if z is None:
        raise RegelVerstoss(400, "Unbekanntes Modul.")
    if z[0] == 1 and not aktiv:
        raise RegelVerstoss(403, "Der Kalender ist immer an – er lässt sich nicht abschalten.")

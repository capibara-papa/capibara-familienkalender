"""Einstellungen lesen – an genau einer Stelle (Phase D1, 29.11.2026).

ZWECK
    Alle Werte aus der Tabelle "einstellungen" werden über dieses Modul gelesen,
    statt dass jede Datei ihr eigenes SELECT schreibt.

SCHNITTSTELLE
    lesen(schluessel, standard=None, con=None)
        Gibt es die Zeile, kommt ihr Wert zurück (auch wenn er NULL/leer ist),
        sonst `standard`.
    lesen_viele(praefix, con=None) -> dict
        Alle Einstellungen, deren Schlüssel mit `praefix` beginnt: {schluessel: wert}.
    ferienland(con=None) -> str
        Das Ferien-Bundesland der Familie; ohne Eintrag "DE-NW".

REGELN
    - Importiert NUR `db` (damit `import app` auch ohne die Bereiche geht).
    - Immer db.verbindung() bzw. das übergebene `con` benutzen
      (gemeinsame Verbindung je Seitenaufruf). Ein übergebenes `con` wird
      nie geschlossen; eine selbst geholte Verbindung wird mit close()
      zurückgegeben (bei der gemeinsamen Verbindung wirkungslos).
    - Kein Zwischenspeicher (Cache): jeder Aufruf liest frisch.
    - Nur lesen. Schreiben bleibt vorerst an den bisherigen Stellen.
"""
import db

FERIENLAND_STANDARD = "DE-NW"


def lesen(schluessel, standard=None, con=None):
    """Wert der Einstellung `schluessel` – oder `standard`, wenn es keine Zeile gibt."""
    eigene = con is None
    if eigene:
        con = db.verbindung()
    try:
        z = con.execute("SELECT wert FROM einstellungen WHERE schluessel = ?", (schluessel,)).fetchone()
        return z[0] if z else standard
    finally:
        if eigene:
            con.close()


def lesen_viele(praefix, con=None):
    """Alle Einstellungen, deren Schlüssel mit `praefix` beginnt, als {schluessel: wert}."""
    eigene = con is None
    if eigene:
        con = db.verbindung()
    try:
        zeilen = con.execute("SELECT schluessel, wert FROM einstellungen WHERE substr(schluessel, 1, ?) = ?",
                             (len(praefix), praefix)).fetchall()
        return {z[0]: z[1] for z in zeilen}
    finally:
        if eigene:
            con.close()


def ferienland(con=None):
    """Ferien-Bundesland der Familie (wie bisher: Zeile da -> ihr Wert, sonst "DE-NW")."""
    return lesen("ferien_land", FERIENLAND_STANDARD, con=con)

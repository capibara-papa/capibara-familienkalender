"""Unveränderliches Protokoll (Audit-Log) mit Prüfsummen-Kette.

ZWECK:          Schreibt Ereignisse ins bestehende Protokoll (Tabelle ``historie``) und versiegelt
                sie mit einer Prüfsummen-Kette, damit nachträgliche Manipulation erkennbar wird.
VERANTWORTUNG:  eintragen(), versiegeln(), pruefen().
ZUSAMMENSPIEL:  Tabellen/Trigger aus migration.py. Die bestehende App schreibt weiter selbst in
                ``historie``; versiegeln() erfasst auch diese Einträge nachträglich.
GRUNDREGELN:    5.

Grenzen (Anforderung B5.4): Die Trigger schützen gegen Änderungen über die Datenbank-
schnittstelle. Wer direkten Dateizugriff hat, kann die Datei ersetzen oder Trigger entfernen.
Die Siegel machen solche Eingriffe sichtbar, verhindern sie aber nicht. Eine Wiederherstellung
aus einer Sicherung ersetzt auch das Protokoll (dann beginnt die Kette am Sicherungsstand).
"""

import hashlib

_FELDER = ("id", "zeit", "benutzer", "aktion", "betroffen", "objekt", "alt", "neu")
_START = "0" * 64


def eintragen(con, benutzer, aktion, betroffen=None, objekt=None, alt=None, neu=None):
    """Neues Ereignis ins Protokoll schreiben (ohne zu löschen – das regelt die Aufbewahrung)."""
    cur = con.execute("INSERT INTO historie (benutzer, aktion, betroffen, objekt, alt, neu) "
                      "VALUES (?, ?, ?, ?, ?, ?)", (benutzer, aktion, betroffen, objekt, alt, neu))
    return cur.lastrowid


def _summe(vorgaenger, zeile):
    roh = vorgaenger + "\x1f" + "\x1f".join("" if zeile[f] is None else str(zeile[f]) for f in _FELDER)
    return hashlib.sha256(roh.encode("utf-8")).hexdigest()


def _zeilen(con, sql, *parameter):
    cur = con.execute(sql, parameter)
    namen = [d[0] for d in cur.description]
    return [dict(zip(namen, z)) for z in cur.fetchall()]


def versiegeln(con):
    """Versiegelt alle noch nicht versiegelten Einträge in Reihenfolge. Rückgabe: Anzahl."""
    letzte = con.execute("SELECT pruefsumme FROM historie_siegel ORDER BY historie_id DESC LIMIT 1").fetchone()
    vorgaenger = letzte[0] if letzte else _START
    neu = _zeilen(con, "SELECT * FROM historie WHERE id > coalesce((SELECT max(historie_id) "
                       "FROM historie_siegel), 0) ORDER BY id")
    for zeile in neu:
        summe = _summe(vorgaenger, zeile)
        con.execute("INSERT INTO historie_siegel (historie_id, zeit, vorgaenger, pruefsumme) VALUES (?, ?, ?, ?)",
                    (zeile["id"], zeile["zeit"], vorgaenger, summe))
        vorgaenger = summe
    # Siegel von Einträgen aufräumen, die nach Ablauf der Aufbewahrung gelöscht wurden
    # (nur am Anfang der Kette; jüngere Siegel schützt der Trigger).
    con.execute("DELETE FROM historie_siegel WHERE historie_id < coalesce((SELECT min(id) FROM historie), 0) "
                "AND historie_id NOT IN (SELECT id FROM historie)")
    return len(neu)


def pruefen(con):
    """Prüft die Kette. Rückgabe: Liste von Befunden (leer = alles in Ordnung).

    Erlaubt ist nur, dass am Anfang alte Einträge fehlen (Aufbewahrungsfrist).
    """
    befunde = []
    siegel = _zeilen(con, "SELECT * FROM historie_siegel ORDER BY historie_id")
    eintraege = {z["id"]: z for z in _zeilen(con, "SELECT * FROM historie")}
    erwartet = None
    for s in siegel:
        zeile = eintraege.get(s["historie_id"])
        if zeile is None:
            if erwartet is not None:  # Lücke mitten in der Kette
                befunde.append(f"Eintrag {s['historie_id']} fehlt (gelöscht?)")
                erwartet = s["pruefsumme"]
            continue
        if erwartet is not None and s["vorgaenger"] != erwartet:
            befunde.append(f"Kette bei Eintrag {s['historie_id']} unterbrochen")
        if _summe(s["vorgaenger"], zeile) != s["pruefsumme"]:
            befunde.append(f"Eintrag {s['historie_id']} wurde verändert")
        erwartet = s["pruefsumme"]
    return befunde

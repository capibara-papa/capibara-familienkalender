"""Abgleich eingebundener Kalender und Ferien – nur bei echten Änderungen schreiben (Phase E1, 29.11.2026).

ZWECK
    Der Abgleich (familie-sync, alle 30 Minuten) hat früher bei jedem Lauf alle
    Zeilen einer Quelle gelöscht und neu eingefügt. Jedes Löschen/Einfügen in
    `externe_termine` bzw. `ferien` zählt über die Live-Trigger den Zähler
    `test003_live.zaehler` hoch – und alle Bildschirme laden neu, obwohl sich
    nichts geändert hat. Dieses Modul vergleicht alten und neuen Stand und
    schreibt nur, wenn sie sich unterscheiden.

SCHNITTSTELLE
    externe_ersetzen(con, qid, zeilen) -> bool
        Ersetzt alle Termine der Quelle `qid` in `externe_termine` durch `zeilen`.
        Jede Zeile: (quelle_id, titel, ort, start, ende, ganztaegig[, beschreibung, url]).
        Fehlen der Tabelle die Spalten beschreibung/url, werden nur die ersten
        sechs Werte geschrieben und verglichen.
        Rückgabe: True, wenn geschrieben wurde; False, wenn alles gleich war.
    ferien_ersetzen(con, land, art, zeilen) -> bool
        Ersetzt alle Zeilen in `ferien` mit diesem Land und dieser Art durch
        `zeilen` = [(land, name, start, ende, art), ...]. Rückgabe wie oben.

REGELN
    - Importiert nichts aus app/bereich_*/neu_funktionen (der Systemdienst
      familie-sync lädt dieses Modul ohne die Weboberfläche).
    - Verglichen werden GANZE Zeilen, in Python sortiert – die Reihenfolge in
      der Datenbank oder in `zeilen` spielt keine Rolle (auch bei gleichem
      Start und Titel). Leere Textfelder (NULL bzw. "") gelten als gleich.
    - Kein commit(): das macht der Aufrufer (wie bisher, zusammen mit
      letzte_aktualisierung/anzahl der Quelle). Das übergebene `con` wird nie
      geschlossen.
"""

EXTERN_SPALTEN = ("quelle_id", "titel", "ort", "start", "ende", "ganztaegig", "beschreibung", "url")
FERIEN_SPALTEN = ("land", "name", "start", "ende", "art")


def _text(wert):
    return "" if wert is None else str(wert)


def _extern_norm(z):
    z = tuple(z)
    return (int(z[0]), _text(z[1]), _text(z[2]), _text(z[3]), _text(z[4]), int(z[5] or 0)) + tuple(_text(w) for w in z[6:])


def _ferien_norm(z):
    return tuple(_text(w) for w in z)


def externe_ersetzen(con, qid, zeilen):
    """Termine der Quelle `qid` durch `zeilen` ersetzen – nur wenn sich etwas ändert. True = geschrieben."""
    vorhanden = {z[1] for z in con.execute("PRAGMA table_info(externe_termine)")}
    spalten = EXTERN_SPALTEN if {"beschreibung", "url"} <= vorhanden else EXTERN_SPALTEN[:6]
    neu = [tuple(z)[:len(spalten)] for z in zeilen]
    alt = con.execute(f"SELECT {', '.join(spalten)} FROM externe_termine WHERE quelle_id = ?", (qid,)).fetchall()
    if sorted(map(_extern_norm, alt)) == sorted(map(_extern_norm, neu)):
        return False
    con.execute("DELETE FROM externe_termine WHERE quelle_id = ?", (qid,))
    con.executemany(f"INSERT INTO externe_termine ({', '.join(spalten)}) VALUES ({', '.join('?' * len(spalten))})", neu)
    return True


def ferien_ersetzen(con, land, art, zeilen):
    """Ferien/Feiertage eines Landes und einer Art durch `zeilen` ersetzen – nur bei Änderung. True = geschrieben."""
    neu = [tuple(z) for z in zeilen]
    alt = con.execute(f"SELECT {', '.join(FERIEN_SPALTEN)} FROM ferien WHERE land = ? AND art = ?", (land, art)).fetchall()
    if sorted(map(_ferien_norm, alt)) == sorted(map(_ferien_norm, neu)):
        return False
    con.execute("DELETE FROM ferien WHERE land = ? AND art = ?", (land, art))
    con.executemany(f"INSERT INTO ferien ({', '.join(FERIEN_SPALTEN)}) VALUES (?, ?, ?, ?, ?)", neu)
    return True

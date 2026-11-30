"""Geheimnisse (Zugangsschlüssel) lesen und schreiben – an genau einer Stelle (Phase E5, 29.11.2026).

ZWECK
    Zugangsschlüssel fremder Dienste (zurzeit nur die Flugdaten-Dienste) liegen NICHT in der
    Datenbank (die wird gesichert, kopiert, geprüft …), sondern in einer eigenen Datei
    daten/flug_zugang.json neben der Datenbank – nur für den Besitzer lesbar (Rechte 600).

SCHNITTSTELLE
    pfad() -> Path
        Wo die Datei liegt (neben db.DB_PFAD). Tests dürfen diese Funktion umbiegen.
    lesen(name, standard=None) -> str | None
        Wert des Geheimnisses `name` – oder `standard`, wenn es ihn nicht gibt.
    schreiben(name, wert)
        Setzt einen Wert (Text). Wirft OSError, wenn die Datei nicht geschrieben werden kann.
    loeschen(*namen)
        Entfernt die genannten Einträge (fehlende sind kein Fehler).
    alle() -> dict
        Alle Einträge {name: wert} (Kopie).

REGELN
    - Importiert NUR `db` (wegen des Daten-Ordners) und die Standardbibliothek.
    - Fehlende oder kaputte Datei = leer: lesen stürzt nie ab.
    - Schreiben ist atomar: Zwischendatei mit Rechten 600 anlegen, dann os.replace –
      die Datei ist nie halb geschrieben und nie für andere lesbar.
    - Werte werden NIE ausgegeben, geloggt oder an den Browser gegeben – nur Namen.
    - Kein Zwischenspeicher: jeder Aufruf liest frisch (zwei Arbeitsprozesse sehen dasselbe).
"""
import json
import os

import db

DATEINAME = "flug_zugang.json"


def pfad():
    """Die Geheimnis-Datei – im selben Ordner wie die Datenbank (~/familie/daten bzw. in der Prüfkopie)."""
    return db.DB_PFAD.parent / DATEINAME


def alle():
    """Alle Einträge als {name: wert}; fehlende/kaputte Datei -> {}."""
    try:
        d = json.loads(pfad().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(d, dict):
        return {}
    return {str(k): str(v) for k, v in d.items() if v is not None}


def lesen(name, standard=None):
    """Wert von `name` – oder `standard`, wenn es ihn nicht gibt."""
    return alle().get(name, standard)


def _speichern(daten):
    """Schreibt `daten` atomar mit Rechten 600 (Zwischendatei + os.replace)."""
    ziel = pfad()
    ziel.parent.mkdir(parents=True, exist_ok=True)
    zwischen = ziel.with_name(f".{ziel.name}.{os.getpid()}.neu")
    fd = os.open(zwischen, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        try:
            os.fchmod(fd, 0o600)   # falls die Zwischendatei schon da war
        except (AttributeError, OSError):
            pass                    # Windows kennt fchmod nicht
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(daten, f, ensure_ascii=False, indent=1, sort_keys=True)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(zwischen, ziel)
    except BaseException:
        try:
            os.unlink(zwischen)
        except OSError:
            pass
        raise


def schreiben(name, wert):
    """Setzt das Geheimnis `name` auf `wert` (Text)."""
    if not name:
        raise ValueError("Name fehlt")
    d = alle()
    d[str(name)] = str(wert)
    _speichern(d)


def loeschen(*namen):
    """Entfernt die genannten Einträge. Nichts zu tun -> die Datei bleibt unberührt."""
    d = alle()
    weg = [n for n in namen if n in d]
    if not weg:
        return
    for n in weg:
        del d[n]
    _speichern(d)

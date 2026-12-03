"""Alte Merker in der Tabelle "einstellungen" aufräumen (Phase E2, 29.11.2026).

ZWECK
    Manche Einstellungen sind nur kurzlebige Merker (Müll-Erinnerungen, Monatszähler
    der Flugdaten-Dienste) oder gehören zu entfernten Bereichen. Sie wachsen sonst
    ewig. Dieses Modul findet sie über feste, eindeutige Regeln.

SICHERHEIT (Papas Vorgabe)
    Zuerst wird nur GEZÄHLT. Beim ersten Lauf merkt sich das Modul das Datum in der
    Einstellung "aufraeumen_seit". Erst ab 14 Tagen danach wird wirklich gelöscht –
    und nur, was eine Regel trifft. Jeder Lauf schreibt eine Zeile in
    daten/aufraeumen.log. Die Tabelle "termin_vorschlaege" wird nur gezählt, nie
    gelöscht (das wäre eine Schema-Änderung, kommt später).

SCHNITTSTELLE
    AUFRAEUM_REGELN              Liste der Regeln (name, grund, mindestalter, trifft)
    treffer(con, heute=None)     -> {regelname: [schluessel, ...]}
    aufraeumen(con, nur_zaehlen=True, heute=None) -> dict (Ergebnis, siehe unten)
        nur_zaehlen=True  : nie löschen, nur zählen und loggen.
        nur_zaehlen=False : löschen, wenn die 14 Tage Zählzeit vorbei sind, sonst zählen.
    log_pfad()                   Pfad der Log-Datei (neben der Datenbank)

REGELN
    - Importiert NUR `db` und `kern_einstellungen` (läuft ohne die Bereiche).
    - Ein übergebenes `con` wird nie geschlossen.
"""
import re
from datetime import date, datetime, timedelta

import db
import kern_einstellungen as K

ZAEHL_TAGE = 14          # so lange wird nur gezählt, bevor gelöscht wird
SEIT_SCHLUESSEL = "aufraeumen_seit"

_MUELL = re.compile(r"^muell_(aufgabe|plan)_(\d{4}-\d{2}-\d{2})_")
_FLUG = re.compile(r"^flug_(al|avs|fa)_(\d{4})_(\d{2})$")


def _muell_alt(schluessel, heute):
    """muell_aufgabe_/muell_plan_<JJJJ-MM-TT>_<tonne>: Abfuhrtag älter als 30 Tage (wie bereich_muell)."""
    m = _MUELL.match(schluessel)
    if not m:
        return False
    try:
        tag = date.fromisoformat(m.group(2))
    except ValueError:
        return False
    return tag < heute - timedelta(days=30)


def _flug_alt(schluessel, heute):
    """flug_al_/flug_avs_/flug_fa_<JJJJ>_<MM>: Monatszähler älter als 3 Monate."""
    m = _FLUG.match(schluessel)
    if not m:
        return False
    jahr, monat = int(m.group(2)), int(m.group(3))
    if not 1 <= monat <= 12:
        return False
    return (heute.year * 12 + heute.month) - (jahr * 12 + monat) > 3


AUFRAEUM_REGELN = [
    {"name": "heizung_schalter", "grund": "Bereich „Heizung“ am 26.11.2026 entfernt – Schalter ohne Wirkung",
     "mindestalter": "sofort", "trifft": lambda s, heute: s == "bereich_aus_heizung"},
    {"name": "muell_merker", "grund": "Müll-Merker werden nach dem Abfuhrtag nicht mehr gebraucht",
     "mindestalter": "30 Tage nach dem Abfuhrtag", "trifft": _muell_alt},
    {"name": "flug_zaehler", "grund": "Monatszähler der Flugdaten-Dienste zählen nur den laufenden Monat",
     "mindestalter": "älter als 3 Monate", "trifft": _flug_alt},
]


def log_pfad():
    return db.DB_PFAD.parent / "aufraeumen.log"


def treffer(con, heute=None):
    """Welche Schlüssel trifft welche Regel? -> {regelname: [schluessel, ...]} (jeder Schlüssel nur bei einer Regel)."""
    heute = heute or date.today()
    erg = {r["name"]: [] for r in AUFRAEUM_REGELN}
    for (s,) in con.execute("SELECT schluessel FROM einstellungen ORDER BY schluessel"):
        for r in AUFRAEUM_REGELN:
            if r["trifft"](s, heute):
                erg[r["name"]].append(s)
                break
    return erg


def _vorschlaege_zahl(con):
    try:
        return con.execute("SELECT COUNT(*) FROM termin_vorschlaege").fetchone()[0]
    except Exception:
        return None   # Tabelle gibt es nicht (mehr)


def _log(zeile):
    try:
        with open(log_pfad(), "a", encoding="utf-8") as f:
            f.write(zeile + "\n")
    except OSError:
        pass   # Log ist nur Zusatz – Aufräumen soll daran nicht scheitern


def aufraeumen(con, nur_zaehlen=True, heute=None):
    """Zählen (und nach der Zählzeit löschen). Rückgabe:
    {"modus": "zählen"|"löschen", "seit": "JJJJ-MM-TT", "loeschen_ab": "JJJJ-MM-TT",
     "zahlen": {regel: anzahl}, "geloescht": anzahl, "termin_vorschlaege": anzahl|None}"""
    heute = heute or date.today()
    seit_text = K.lesen(SEIT_SCHLUESSEL, None, con=con)
    try:
        seit = date.fromisoformat(seit_text) if seit_text else None
    except ValueError:
        seit = None
    if seit is None:   # erster Lauf (oder kaputter Wert): Zählzeit beginnt heute
        seit = heute
        con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", (SEIT_SCHLUESSEL, seit.isoformat()))
        con.commit()
    loeschen_ab = seit + timedelta(days=ZAEHL_TAGE)
    gefunden = treffer(con, heute)
    loeschen = not nur_zaehlen and heute >= loeschen_ab
    geloescht = 0
    if loeschen:
        for schluessel in (s for liste in gefunden.values() for s in liste):
            geloescht += con.execute("DELETE FROM einstellungen WHERE schluessel = ?", (schluessel,)).rowcount
        con.commit()
    erg = {"modus": "löschen" if loeschen else "zählen", "seit": seit.isoformat(), "loeschen_ab": loeschen_ab.isoformat(),
           "zahlen": {k: len(v) for k, v in gefunden.items()}, "geloescht": geloescht,
           "termin_vorschlaege": _vorschlaege_zahl(con)}
    tv = erg["termin_vorschlaege"]
    _log(f"{datetime.now():%d.%m.%Y %H:%M} {erg['modus']} seit={seit:%d.%m.%Y} löschen_ab={loeschen_ab:%d.%m.%Y} "
         + " ".join(f"{k}={n}" for k, n in erg["zahlen"].items())
         + f" termin_vorschlaege={'fehlt' if tv is None else tv} gelöscht={geloescht}")
    return erg

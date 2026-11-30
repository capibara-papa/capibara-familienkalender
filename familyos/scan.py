"""Elternbrief-Scan (C28, Entscheidung E14): Foto oder PDF hochladen → Texterkennung auf dem Pi → Terminvorschläge.

ZWECK:          Termine aus Elternbriefen nicht abtippen müssen: der Pi liest Datum und Uhrzeit heraus und schlägt
                Termine vor; die Familie hakt an, was eingetragen werden soll (normaler Weg, alle Regeln gelten).
VERANTWORTUNG:  - Texterkennung OFFLINE mit Tesseract (Apache-2.0) + pdftoppm (Poppler, GPL) – nichts verlässt das Haus,
                  keine KI-Dienste, keine Kosten. Programme: Ordner <HOME>/ocr (entpackt, Testumgebung) oder System.
                - Nur angemeldet; Datei höchstens 15 MB (JPG/PNG/PDF, PDF höchstens 3 Seiten); Dateien werden nach
                  der Erkennung sofort gelöscht. Abschaltbar (Einstellung elternbrief_scan).
                - Erkennt: 24.11.2026 · 24.11. · 4. Dezember 2026 · Uhrzeiten 19:30 / 8.15 Uhr / um 8 Uhr
                  („20.11.“ ist ein Datum, keine Uhrzeit).
ZUSAMMENSPIEL:  App: bausteine/brief_scan.dart (Schule-Seite); Eintragen über POST /termine.
GRUNDREGELN:    2 (Kinder-Termin-Gesetz gilt beim Eintragen), 4 (vergangene Daten werden nicht vorgeschlagen).
"""

import os
import re
import shutil
import subprocess
import tempfile
from datetime import date
from pathlib import Path

from flask import jsonify, request

from .api import _con, _einstellung, angemeldet, bp
from .regeln import RegelVerstoss

MAX_DATEI = 15 * 1024 * 1024
MONATE = {"januar": 1, "jan": 1, "februar": 2, "feb": 2, "märz": 3, "maerz": 3, "mär": 3, "april": 4, "apr": 4,
          "mai": 5, "juni": 6, "jun": 6, "juli": 7, "jul": 7, "august": 8, "aug": 8, "september": 9, "sep": 9,
          "sept": 9, "oktober": 10, "okt": 10, "november": 11, "nov": 11, "dezember": 12, "dez": 12}
_DATUM_ZAHL = re.compile(r"\b(\d{1,2})\.\s?(\d{1,2})\.(?:\s?(\d{4}|\d{2}))?(?!\d)")
_DATUM_WORT = re.compile(r"\b(\d{1,2})\.\s?(" + "|".join(sorted(MONATE, key=len, reverse=True)) + r")\b\.?\s*(\d{4})?",
                         re.IGNORECASE)
# Uhrzeiten: „19:30“ (mit Doppelpunkt immer), „8.15 Uhr“ (mit Punkt NUR mit „Uhr“ – sonst wäre „20.11.“ eine
# Uhrzeit), „um 8 Uhr“. „Uh“ deckt einen häufigen Lesefehler der Texterkennung am Zeilenende ab.
_ZEIT = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\b"
                   r"|\b([01]?\d|2[0-3])\.([0-5]\d)\s*(?:Uhr|Uh)\b"
                   r"|\b(?:um|ab)\s+([01]?\d|2[0-3])\s*Uhr\b", re.IGNORECASE)


def _uhrzeit(zeile):
    m = _ZEIT.search(zeile)
    if not m:
        return None
    if m.group(1):
        return f"{int(m.group(1)):02d}:{m.group(2)}"
    if m.group(3):
        return f"{int(m.group(3)):02d}:{m.group(4)}"
    return f"{int(m.group(5)):02d}:00"


# ---------------------------------------------------------------- Erkennung


def _werkzeuge():
    """(tesseract, pdftoppm, Umgebung) – aus <HOME>/ocr (Testumgebung) oder vom System."""
    ordner = Path(os.environ.get("FAMILYOS_OCR") or Path.home() / "ocr") / "root"
    umg = dict(os.environ)
    tess, pdf = ordner / "usr/bin/tesseract", ordner / "usr/bin/pdftoppm"
    if tess.exists():
        umg["LD_LIBRARY_PATH"] = str(ordner / "usr/lib/aarch64-linux-gnu")
        daten = sorted((ordner / "usr/share/tesseract-ocr").glob("*/tessdata"))
        if daten:
            umg["TESSDATA_PREFIX"] = str(daten[-1])
        return str(tess), str(pdf) if pdf.exists() else shutil.which("pdftoppm"), umg
    return shutil.which("tesseract"), shutil.which("pdftoppm"), umg


def bereit():
    return _werkzeuge()[0] is not None


def text_erkennen(daten, dateiname):
    tess, pdf, umg = _werkzeuge()
    if not tess:
        raise RegelVerstoss(503, "Die Texterkennung ist auf diesem Pi noch nicht eingerichtet.")
    with tempfile.TemporaryDirectory(prefix="familyos_scan_") as tmp:
        quelle = Path(tmp) / ("brief.pdf" if dateiname.lower().endswith(".pdf") else "brief.img")
        quelle.write_bytes(daten)
        if quelle.suffix == ".pdf":
            if not pdf:
                raise RegelVerstoss(503, "PDFs gehen hier noch nicht – bitte ein Foto hochladen.")
            subprocess.run([pdf, "-r", "200", "-png", "-l", "3", str(quelle), str(Path(tmp) / "seite")],
                           env=umg, capture_output=True, timeout=60, check=False)
            bilder = sorted(Path(tmp).glob("seite*.png"))
        else:
            bilder = [quelle]
        if not bilder:
            raise RegelVerstoss(400, "Die Datei konnte nicht gelesen werden (Foto oder PDF).")
        teile = []
        for b in bilder:
            r = subprocess.run([tess, str(b), "-", "-l", "deu"], env=umg, capture_output=True, timeout=90)
            teile.append(r.stdout.decode("utf-8", "replace"))
        return "\n".join(teile).strip()


# ---------------------------------------------------------------- Termine herauslesen


def _jahr(j, monat, tag, heute):
    if j:
        j = int(j)
        return j + 2000 if j < 100 else j
    # ohne Jahr: das nächste Vorkommen ab heute
    kandidat = heute.year
    try:
        if date(kandidat, monat, tag) < heute:
            kandidat += 1
    except ValueError:
        pass
    return kandidat


def _titel(zeile, rest):
    """Titel aus der Zeile: Datum/Uhrzeit und Füllwörter weg; sonst die Überschrift des Briefs."""
    t = _DATUM_WORT.sub(" ", _DATUM_ZAHL.sub(" ", zeile))
    t = _ZEIT.sub(" ", t)
    t = re.sub(r"\b(am|ab|um|bis|von|Uhr|Montag|Dienstag|Mittwoch|Donnerstag|Freitag|Samstag|Sonntag|statt|"
               r"findet|ist|der|die|das|den|unser|unsere|Liebe|Eltern)\b", " ", t, flags=re.IGNORECASE)
    t = re.sub(r"[,.;:!?()]+", " ", t)
    t = re.sub(r"\s+", " ", t).strip(" -–")
    if len(t) < 3:
        t = rest
    return t[:1].upper() + t[1:80] if t else "Termin aus Elternbrief"


def termine_finden(text, heute=None):
    """→ Liste {datum, von, titel, zeile}: je gefundenem Datum (heute oder später) ein Vorschlag."""
    heute = heute or date.today()
    zeilen = [z.strip() for z in text.splitlines() if z.strip()]
    ueberschrift = next((z for z in zeilen if len(re.findall(r"[A-Za-zÄÖÜäöüß]", z)) >= 4), "Elternbrief")
    vorschlaege, gesehen = [], set()
    for zeile in zeilen:
        treffer = []
        for m in _DATUM_ZAHL.finditer(zeile):
            treffer.append((m.start(), int(m.group(1)), int(m.group(2)), m.group(3)))
        for m in _DATUM_WORT.finditer(zeile):
            treffer.append((m.start(), int(m.group(1)), MONATE[m.group(2).lower()], m.group(3)))
        for _, tag, monat, j in sorted(treffer):
            try:
                d = date(_jahr(j, monat, tag, heute), monat, tag)
            except ValueError:
                continue
            if d < heute or d in gesehen:
                continue
            gesehen.add(d)
            von = _uhrzeit(zeile)
            vorschlaege.append({"datum": d.isoformat(), "von": von, "titel": _titel(zeile, ueberschrift),
                                "zeile": zeile[:200]})
    return vorschlaege


@bp.post("/scan")
@angemeldet
def brief_scannen():
    con = _con()
    if _einstellung(con, "elternbrief_scan", "1") != "1":
        raise RegelVerstoss(403, "Der Elternbrief-Scan ist ausgeschaltet.")
    datei = request.files.get("datei")
    if datei is None:
        raise RegelVerstoss(400, "Bitte ein Foto oder PDF des Briefs auswählen.")
    daten = datei.read(MAX_DATEI + 1)
    if len(daten) > MAX_DATEI:
        raise RegelVerstoss(400, "Die Datei ist größer als 15 MB.")
    if not (daten[:4] == b"%PDF" or daten[:3] == b"\xff\xd8\xff" or daten[:8] == b"\x89PNG\r\n\x1a\n"):
        raise RegelVerstoss(400, "Bitte ein Foto (JPG/PNG) oder ein PDF.")
    text = text_erkennen(daten, datei.filename or "brief")
    return jsonify({"text": text[:20000], "vorschlaege": termine_finden(text)})


@bp.get("/scan")
@angemeldet
def scan_stand():
    return jsonify({"bereit": bereit(), "aktiv": _einstellung(_con(), "elternbrief_scan", "1") == "1"})

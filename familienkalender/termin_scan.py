"""Termin-Scanner (23.11.2026, Papas Wunsch): Terminkarte (Krankengymnastik, Arzt, Friseur …) fotografieren →
Text erkennen (Tesseract, deutsch – läuft auf dem Kalender-Rechner, nichts geht ins Internet) → Datum und Uhrzeit
herausfinden → auf dem Handy prüfen und mit einem Tipp eintragen.

finden(text, heute) ist reine Text-Auswertung (ohne Bild) und deshalb gut zu testen.
lesen(daten) macht aus Bild- oder PDF-Bytes den Text.
"""
import re
import subprocess
import tempfile
from datetime import date, timedelta
from pathlib import Path

MONATE = {"jan": 1, "januar": 1, "feb": 2, "februar": 2, "mär": 3, "märz": 3, "maerz": 3, "mrz": 3, "apr": 4, "april": 4,
          "mai": 5, "jun": 6, "juni": 6, "jul": 7, "juli": 7, "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
          "okt": 10, "oktober": 10, "nov": 11, "november": 11, "dez": 12, "dezember": 12}

# Uhrzeiten: 8:30 · 08:30 · 8.30 Uhr · 8 Uhr · 14h30
_ZEIT = re.compile(r"(?<![\d.:])([01]?\d|2[0-3])\s*(?::|h)\s*([0-5]\d)(?![\d])"
                   r"|(?<![\d.:])([01]?\d|2[0-3])\s*\.\s*([0-5]\d)\s*(?=Uhr\b|h\b)"
                   r"|(?<![\d.:])([01]?\d|2[0-3])\s*(?=Uhr\b)", re.I)
# Datum: 24.11.2026 · 24.11.26 · 24.11. · 24.11 · 24/11 · 24. November (2026)
_DATUM = re.compile(r"(?<![\d.])(\d{1,2})\s*[./]\s*(\d{1,2})(?:[./](\d{4}|\d{2})(?!\d)|\.(?!\d)|(?![\d]))", re.I)
_DATUM_WORT = re.compile(r"(?<!\d)(\d{1,2})\s*\.?\s*(" + "|".join(sorted(MONATE, key=len, reverse=True)) + r")[a-zä]*\.?(?:\s+(\d{4}))?",
                         re.I)
_BIS = re.compile(r"^\s*(?:-|–|—|bis)\s*$", re.I)


def _jahr(t, m, j, heute):
    if j:
        j = int(j)
        j = j + 2000 if j < 100 else j
    else:   # ohne Jahr: dieses Jahr – liegt es mehr als eine Woche zurück, dann nächstes Jahr
        j = heute.year
        try:
            if date(j, m, t) < heute - timedelta(days=7):
                j += 1
        except ValueError:
            return None
    try:
        return date(j, m, t)
    except ValueError:
        return None


def _zeiten(zeile):
    """[(start, ende, "HH:MM")] – Uhrzeiten einer Zeile."""
    aus = []
    for m in _ZEIT.finditer(zeile):
        h, mi = (m.group(1), m.group(2)) if m.group(1) else ((m.group(3), m.group(4)) if m.group(3) else (m.group(5), "00"))
        aus.append((m.start(), m.end(), f"{int(h):02d}:{int(mi):02d}"))
    # „10.30“ ohne „Uhr“: ist der zweite Teil kein Monat (13–59), ist es eine Uhrzeit
    for m in re.finditer(r"(?<![\d.])([01]?\d|2[0-3])\.([1-5]\d)(?![\d.])", zeile):
        if int(m.group(2)) > 12 and not any(a <= m.start() < b for a, b, _ in aus):
            aus.append((m.start(), m.end(), f"{int(m.group(1)):02d}:{m.group(2)}"))
    return sorted(aus)


def _daten(zeile, heute):
    """[(start, datum)] – Daten einer Zeile (Uhrzeiten vorher ausgeblendet)."""
    aus = []
    for m in _DATUM_WORT.finditer(zeile):
        d = _jahr(int(m.group(1)), MONATE[m.group(2).lower()[:3] if m.group(2).lower()[:3] in MONATE else m.group(2).lower()],
                  m.group(3), heute)
        if d:
            aus.append((m.start(), d))
    if aus:
        return aus
    for m in _DATUM.finditer(zeile):
        d = _jahr(int(m.group(1)), int(m.group(2)), m.group(3), heute) if 1 <= int(m.group(2)) <= 12 else None
        if d:
            aus.append((m.start(), d))
    return aus


def finden(text, heute=None):
    """Alle Termine im Text: [{"datum": "JJJJ-MM-TT", "von": "HH:MM"|"", "bis": "HH:MM"|"", "zeile": "…"}], nach Zeit sortiert."""
    heute = heute or date.today()
    zeilen = [z.strip() for z in (text or "").splitlines()]
    aus, offen = [], []          # offen: Termine einer Zeile ohne Uhrzeit (die nächste Zeile darf sie liefern)
    for z in zeilen:
        if not z:
            continue
        zt = _zeiten(z)
        maske = list(z)
        for a, b, _ in zt:
            maske[a:b] = " " * (b - a)
        dt = _daten("".join(maske), heute)
        uhr = [x[2] for x in zt]
        # „8:00 – 8:30“: zwei Uhrzeiten mit Strich/„bis“ dazwischen = von/bis
        bereich = len(zt) == 2 and _BIS.match(z[zt[0][1]:zt[1][0]] or "") is not None
        if dt:
            offen = []
            if bereich:
                for _, d in dt:
                    aus.append({"datum": d.isoformat(), "von": uhr[0], "bis": uhr[1], "zeile": z})
            elif len(uhr) == len(dt):
                for (_, d), u in zip(dt, uhr):
                    aus.append({"datum": d.isoformat(), "von": u, "bis": "", "zeile": z})
            elif len(uhr) == 1 or (uhr and len(dt) == 1):
                for _, d in dt:
                    aus.append({"datum": d.isoformat(), "von": uhr[0], "bis": "", "zeile": z})
            else:   # keine (passende) Uhrzeit in der Zeile
                for _, d in dt:
                    e = {"datum": d.isoformat(), "von": "", "bis": "", "zeile": z}
                    aus.append(e)
                    offen.append(e)
        elif uhr and offen:   # Zeile nur mit Uhrzeit(en) direkt unter einer Datumszeile
            for e, u in zip(offen, uhr if len(uhr) == len(offen) else [uhr[0]] * len(offen)):
                e["von"] = u
                e["zeile"] += " · " + z
            if bereich and len(offen) == 1:
                offen[0]["bis"] = uhr[1]
            offen = []
        else:
            offen = []
    gesehen, ergebnis = set(), []
    for e in aus:   # 29.11.2026: Titel-Vorschlag je Termin (Elternbriefe haben viele verschiedene)
        e["titel"] = titel_vorschlag(e["zeile"].split(" · ")[0])
    for e in sorted(aus, key=lambda x: (x["datum"], x["von"])):
        k = (e["datum"], e["von"])
        if k not in gesehen:
            gesehen.add(k)
            ergebnis.append(e)
    return ergebnis


def _bild_vorbereiten(roh, ziel):
    """Foto drehen (Handy-Lage), grau, kontrastreich und groß genug für die Texterkennung."""
    from PIL import Image, ImageOps
    import io
    b = Image.open(io.BytesIO(roh))
    b = ImageOps.exif_transpose(b).convert("L")
    if max(b.size) < 1800:
        f = 1800 / max(b.size)
        b = b.resize((int(b.width * f), int(b.height * f)), Image.LANCZOS)
    elif max(b.size) > 3500:
        b.thumbnail((3500, 3500))
    b = ImageOps.autocontrast(b, cutoff=1)
    b.save(ziel)


def _tesseract(pfad, psm):
    r = subprocess.run(["tesseract", str(pfad), "stdout", "-l", "deu", "--psm", str(psm)],
                       capture_output=True, text=True, timeout=90)
    return r.stdout


_MAIL_KOPF = re.compile(rb"^(Received|From|Return-Path|MIME-Version|Delivered-To|Date|Subject|To|Message-ID|X-[\w-]+):", re.I | re.M)
_WEG_WOERTER = re.compile(r"\b(am|um|ab|bis|vom|von|zum|den|dem|der|die|das|uhr|ca\.?|montag|dienstag|mittwoch|donnerstag|freitag|"
                          r"samstag|sonntag|mo|di|mi|do|fr|sa|so|findet|statt|wird|ist|sind|unser(e|er|en)?|liebe|eltern)\b", re.I)


def ist_mail(roh):
    """29.11.2026: gespeicherte E-Mail (.eml aus Outlook/Thunderbird/Handy)?"""
    return bool(_MAIL_KOPF.search(roh[:3000])) and b"\n\n" in roh.replace(b"\r\n", b"\n")[:200000]


def mail_text(roh):
    """Betreff + Text der E-Mail (HTML ohne Tags) + Text angehängter PDFs/Bilder."""
    import email
    from email import policy
    m = email.message_from_bytes(roh, policy=policy.default)
    teile = ["Betreff: " + str(m.get("subject") or "")]
    for t in m.walk():
        art = t.get_content_type()
        if t.is_multipart():
            continue
        name = (t.get_filename() or "").lower()
        try:
            if art == "text/plain" and not name:
                teile.append(t.get_content())
            elif art == "text/html" and not name and len(teile) == 1:
                teile.append(re.sub(r"<[^>]+>", " ", re.sub(r"(?i)<br\s*/?>|</p>|</div>|</tr>", "\n", t.get_content())))
            elif art == "application/pdf" or name.endswith(".pdf") or art.startswith("image/"):
                teile.append(lesen(t.get_payload(decode=True)))
        except Exception:   # ein kaputter Anhang darf den Rest nicht aufhalten
            continue
    return "\n".join(x for x in teile if x)


def titel_vorschlag(zeile):
    """29.11.2026 (Elternbriefe): aus „Am 12.12. um 15 Uhr findet der Elternsprechtag statt.“ → „Elternsprechtag“."""
    s = _ZEIT.sub(" ", zeile)
    s = _DATUM_WORT.sub(" ", s)
    s = _DATUM.sub(" ", s)
    s = _WEG_WOERTER.sub(" ", s)
    s = re.sub(r"[^\wäöüÄÖÜß&+/ -]", " ", s)
    s = " ".join(w for w in s.split() if len(w) > 1 or w.isdigit())
    return s[:60].strip(" -/")


def _pdf_text(pfad):
    """Text einer „echten“ PDF (aus Word/Schulverwaltung erstellt) – genauer und schneller als die Bild-Erkennung."""
    try:
        r = subprocess.run(["pdftotext", "-layout", "-l", "3", str(pfad), "-"], capture_output=True, text=True, timeout=60)
        return r.stdout if r.returncode == 0 else ""
    except Exception:
        return ""


def lesen(roh):
    """Bild-, PDF- oder E-Mail-Bytes → erkannter Text (bei PDF höchstens die ersten 3 Seiten)."""
    if roh[:4] != b"%PDF" and ist_mail(roh):
        return mail_text(roh)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        bilder = []
        if roh[:4] == b"%PDF":
            (tmp / "ein.pdf").write_bytes(roh)
            t = _pdf_text(tmp / "ein.pdf")
            if len(t.strip()) >= 80:   # echte Schrift in der PDF → direkt nehmen
                return t
            subprocess.run(["pdftoppm", "-r", "250", "-l", "3", "-png", str(tmp / "ein.pdf"), str(tmp / "seite")],
                           check=True, timeout=90, capture_output=True)
            bilder = sorted(tmp.glob("seite*.png"))
        else:
            _bild_vorbereiten(roh, tmp / "bild.png")
            bilder = [tmp / "bild.png"]
        texte = []
        for b in bilder:
            t = _tesseract(b, 6)                 # Block-Text (Terminkarten, Tabellen)
            if not finden(t):
                t = t + "\n" + _tesseract(b, 11)  # nichts gefunden: verstreuter Text (Handschrift, Kästchen)
            texte.append(t)
        return "\n".join(texte)

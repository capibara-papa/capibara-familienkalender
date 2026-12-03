"""Essen, Rezepte und Einkauf (G1–G13).

ZWECK:          Wochen-Essensplan mit Fotos, Gerichte verschieben, Daumen hoch/runter, Wünsche der Kinder,
                Wochenumfrage der Eltern, Rezepte (inkl. Chefkoch-Import, Kochmodus-Schritte mit Timern,
                Portionsrechner) und die gemeinsame Einkaufsliste (Mengen addieren, Supermarkt-Bereiche,
                Schnellliste, Vorratscheck, aufs Handy senden).
VERANTWORTUNG:  Nutzt die Tabellen und Funktionen der bestehenden App (rezepte, essen_plan, essen_wuensche,
                einkauf, einkauf_hinzufuegen) – alte und neue Oberfläche sehen dieselben Daten.
ZUSAMMENSPIEL:  Hängt an bp aus api.py. Neue Tabellen aus migration._version_5.
GRUNDREGELN:    1 (Modul „essen“ muss eingeschaltet sein), 4 (vergangene Tage sind geschützt),
                5 (Protokoll), 7 (Rechte essen_planen, essen_voten, einkauf_bearbeiten, einkauf_leeren_senden;
                Bereiche, Schnellliste, Portionen in der Datenbank).
"""

import html as htmlmod
import json
import re
import urllib.request
from datetime import date, timedelta

from flask import g, jsonify, request, send_from_directory

from . import regeln
from .api import _con, _daten, _einstellung, _eltern_ids, _protokoll, _push_an, angemeldet, bestand, bp
from .regeln import RegelVerstoss

_ZEIT = re.compile(r"(\d+)\s*(?:[-–]\s*(\d+)\s*)?(min\b|min\.|minuten|std\.?|stunden?)", re.I)
_ZAHL = re.compile(r"\d+")


# ---------------------------------------------------------------------------
# Hilfen
# ---------------------------------------------------------------------------

def _modul(con):
    z = con.execute("SELECT aktiv FROM module WHERE schluessel = 'essen'").fetchone()
    if z is not None and not z["aktiv"]:
        raise RegelVerstoss(403, "Das Modul „Essen & Einkauf“ ist ausgeschaltet.")


def _recht(con, recht, text="Dafür fehlt dir das Recht."):
    if not regeln.darf(con, g.ich, recht):
        raise RegelVerstoss(403, text)


def _datum(text):
    try:
        return date.fromisoformat(str(text)[:10])
    except ValueError:
        raise RegelVerstoss(400, "Ungültiges Datum.")


def _nicht_vergangen(d):
    if d < date.today():
        raise RegelVerstoss(403, "Vergangene Tage sind geschützt (Grundregel 4).")


def _bild(rid, version):
    return f"/api/v1/rezepte/{rid}/bild?v={version}" if rid and version else None


def _wert(d):
    try:
        w = int(d.get("wert", 0))
    except (TypeError, ValueError):
        w = 9
    if w not in (-1, 0, 1):
        raise RegelVerstoss(400, "wert: 1, -1 oder 0.")
    return w


ANZEIGEN = ("bild_text", "text", "bild")  # Essenskachel im Kalender: Bild + Schrift / nur Schrift / nur Bild


def _anzeige(con, datum):
    z = con.execute("SELECT anzeige FROM essen_anzeige WHERE datum = ?", (datum,)).fetchone()
    return z["anzeige"] if z and z["anzeige"] in ANZEIGEN else "bild_text"


def _anzeige_setzen(con, datum, anzeige):
    if anzeige not in ANZEIGEN:
        raise RegelVerstoss(400, "Anzeige: bild_text, text oder bild.")
    if anzeige == "bild_text":
        con.execute("DELETE FROM essen_anzeige WHERE datum = ?", (datum,))
    else:
        con.execute("INSERT OR REPLACE INTO essen_anzeige VALUES (?, ?)", (datum, anzeige))


def _rezept_oder_text(con, d):
    """{rezept_id} oder {text} → (rezept_id, text, anzeige)."""
    rid = d.get("rezept_id")
    if rid not in (None, ""):
        z = con.execute("SELECT id, titel FROM rezepte WHERE id = ?", (int(rid),)).fetchone()
        if z is None:
            raise RegelVerstoss(404, "Rezept nicht gefunden.")
        return z["id"], "", z["titel"]
    text = str(d.get("text", "")).strip()[:60]
    if not text:
        raise RegelVerstoss(400, "Bitte ein Rezept wählen oder etwas eintippen.")
    return None, text, text


def portionen_zahl(text, standard=4):
    m = _ZAHL.search(str(text or ""))
    n = int(m.group()) if m else standard
    return n if 1 <= n <= 50 else standard


def zutat_skalieren(zeile, faktor):
    """'400 g Mehl' × 1,5 → '600 g Mehl'. Zeilen ohne Menge bleiben unverändert."""
    B = bestand()
    zeile = zeile.strip(" -•\t")
    if abs(faktor - 1) < 1e-9:
        return zeile
    menge, einheit, name = B._ek_zerlegen(zeile)
    if menge is None:
        return zeile
    neu = round(menge * faktor * 4) / 4 if menge * faktor < 10 else round(menge * faktor)
    return " ".join(t for t in (B._ek_zahl(neu), einheit, name) if t)


def schritte(anleitung):
    """Anleitung in Kochmodus-Schritte zerlegen; Zeitangaben werden zu Timer-Vorschlägen (Minuten)."""
    text = (anleitung or "").strip()
    if not text:
        return []
    teile = [t.strip() for t in re.split(r"\n\s*\n", text) if t.strip()]
    if len(teile) == 1:
        teile = [t.strip() for t in text.splitlines() if t.strip()]
    ergebnis = []
    for t in teile:
        timer = []
        for m in _ZEIT.finditer(t):
            n = int(m.group(2) or m.group(1))
            minuten = n * 60 if m.group(3).lower().startswith(("std", "stunde")) else n
            if 0 < minuten <= 600 and minuten not in timer:
                timer.append(minuten)
        ergebnis.append({"text": t, "timer": timer})
    return ergebnis


def rezept_aus_html(seite):
    """Rezept aus den eingebetteten schema.org-Daten einer Webseite (Chefkoch & Co.) – wie die alte App."""
    def finden(obj):
        if isinstance(obj, list):
            for x in obj:
                f = finden(x)
                if f:
                    return f
        elif isinstance(obj, dict):
            typ = obj.get("@type")
            if typ == "Recipe" or (isinstance(typ, list) and "Recipe" in typ):
                return obj
            if "@graph" in obj:
                return finden(obj["@graph"])
        return None

    rezept = None
    for block in re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', seite, re.S | re.I):
        try:
            rezept = finden(json.loads(block.strip()))
        except ValueError:
            continue
        if rezept:
            break
    if not rezept:
        return None

    def text(x):
        return htmlmod.unescape(re.sub(r"<[^>]+>", "", str(x or ""))).strip()

    anweisung = rezept.get("recipeInstructions") or ""
    if isinstance(anweisung, list):
        teile = []
        for s in anweisung:
            if isinstance(s, dict) and s.get("itemListElement"):
                teile += [text(t.get("text") if isinstance(t, dict) else t) for t in s["itemListElement"]]
            else:
                teile.append(text(s.get("text") if isinstance(s, dict) else s))
        anleitung = "\n\n".join(t for t in teile if t)
    else:
        anleitung = text(anweisung)
    portionen = rezept.get("recipeYield")
    if isinstance(portionen, list):
        portionen = portionen[0] if portionen else ""
    bild = rezept.get("image")
    if isinstance(bild, list):
        bild = bild[0] if bild else None
    if isinstance(bild, dict):
        bild = bild.get("url")
    return {"titel": text(rezept.get("name"))[:80] or "Rezept",
            "zutaten": "\n".join(text(z) for z in (rezept.get("recipeIngredient") or []) if text(z))[:5000],
            "anleitung": anleitung[:20000], "portionen": text(portionen)[:30],
            "bild": bild if isinstance(bild, str) and bild.startswith("http") else None}


_KOPF = {"User-Agent": "Mozilla/5.0 (X11; Linux) Familienkalender", "Accept-Language": "de-DE,de;q=0.9"}


def _laden(url, grenze):
    with urllib.request.urlopen(urllib.request.Request(url, headers=_KOPF), timeout=15) as antwort:
        return antwort.read(grenze)


def _daumen(con, tabelle, spalte, schluessel):
    zeilen = con.execute(f"SELECT person_id, wert FROM {tabelle} WHERE {spalte} = ?", (schluessel,)).fetchall()
    mein = next((z["wert"] for z in zeilen if z["person_id"] == g.ich["id"]), 0)
    return {"hoch": sum(1 for z in zeilen if z["wert"] > 0), "runter": sum(1 for z in zeilen if z["wert"] < 0),
            "mein_daumen": mein}


def _daumen_setzen(con, tabelle, spalte, schluessel, wert):
    if wert == 0:
        con.execute(f"DELETE FROM {tabelle} WHERE {spalte} = ? AND person_id = ?", (schluessel, g.ich["id"]))
    else:
        con.execute(f"INSERT OR REPLACE INTO {tabelle} ({spalte}, person_id, wert) VALUES (?, ?, ?)",
                    (schluessel, g.ich["id"], wert))
    con.commit()


# ---------------------------------------------------------------------------
# Wochenplan (G1–G4)
# ---------------------------------------------------------------------------

def _plan_tag(con, d, z):
    heute = date.today()
    tag = {"datum": d.isoformat(), "vergangen": d < heute, "rezept_id": None, "titel": None, "emoji": None,
           "bild": None}
    if z is not None:
        if z["rezept_id"] and z["titel"]:
            tag.update(rezept_id=z["rezept_id"], titel=z["titel"], emoji=z["emoji"] or "🍽",
                       bild=_bild(z["rezept_id"], z["bild"]))
        elif z["text"]:
            tag.update(titel=z["text"], emoji="🍽")
    tag["anzeige"] = _anzeige(con, d.isoformat())
    if tag["titel"]:
        tag.update(_daumen(con, "essen_daumen", "datum", d.isoformat()))
    else:
        tag.update(hoch=0, runter=0, mein_daumen=0)
    return tag


@bp.get("/essen/plan")
@angemeldet
def essen_plan():
    con = _con()
    _modul(con)
    heute = date.today()
    von = _datum(request.args.get("von") or (heute - timedelta(days=1)).isoformat())
    bis = _datum(request.args.get("bis") or (heute + timedelta(days=13)).isoformat())
    if not 0 <= (bis - von).days <= 62:
        raise RegelVerstoss(400, "Zeitraum höchstens 62 Tage.")
    zeilen = {z["datum"]: z for z in con.execute(
        "SELECT e.datum, e.text, e.rezept_id, r.titel, r.emoji, r.bild FROM essen_plan e "
        "LEFT JOIN rezepte r ON r.id = e.rezept_id WHERE e.datum BETWEEN ? AND ?",
        (von.isoformat(), bis.isoformat()))}
    tage = [_plan_tag(con, von + timedelta(days=i), zeilen.get((von + timedelta(days=i)).isoformat()))
            for i in range((bis - von).days + 1)]
    return jsonify(tage)


@bp.get("/essen/kalender")
def essen_kalender():
    """Nur Titel, Emoji, Foto je Tag – ohne Anmeldung, für die Essenskachel im Wandkalender (G3).

    Ist das Modul aus, kommt eine leere Liste (der Kalender zeigt dann einfach nichts).
    """
    con = _con()
    z = con.execute("SELECT aktiv FROM module WHERE schluessel = 'essen'").fetchone()
    if z is not None and not z["aktiv"]:
        return jsonify([])
    heute = date.today()
    von = _datum(request.args.get("von") or (heute - timedelta(days=1)).isoformat())
    bis = _datum(request.args.get("bis") or (heute + timedelta(days=13)).isoformat())
    if not 0 <= (bis - von).days <= 62:
        raise RegelVerstoss(400, "Zeitraum höchstens 62 Tage.")
    liste = []
    for z in con.execute("SELECT e.datum, e.text, e.rezept_id, r.titel, r.emoji, r.bild FROM essen_plan e "
                         "LEFT JOIN rezepte r ON r.id = e.rezept_id WHERE e.datum BETWEEN ? AND ? ORDER BY e.datum",
                         (von.isoformat(), bis.isoformat())):
        titel = z["titel"] if z["rezept_id"] and z["titel"] else z["text"]
        if titel:
            liste.append({"datum": z["datum"], "titel": titel, "emoji": (z["emoji"] if z["rezept_id"] else None) or "🍽",
                          "bild": _bild(z["rezept_id"], z["bild"]) if z["rezept_id"] else None,
                          "anzeige": _anzeige(con, z["datum"])})
    return jsonify(liste)


@bp.put("/essen/plan/<datum>")
@angemeldet
def essen_planen(datum):
    con = _con()
    _modul(con)
    _recht(con, "essen_planen", "Nur Eltern planen das Essen.")
    d = _datum(datum)
    _nicht_vergangen(d)
    daten = _daten()
    rid, text, anzeige = _rezept_oder_text(con, daten)
    con.execute("INSERT OR REPLACE INTO essen_plan (datum, rezept_id, text) VALUES (?, ?, ?)", (d.isoformat(), rid, text))
    if "anzeige" in daten:
        _anzeige_setzen(con, d.isoformat(), daten["anzeige"])
    con.commit()
    _protokoll("essen_geplant", objekt=d.isoformat(), neu=anzeige)
    return jsonify({"ok": True})


@bp.put("/essen/plan/<datum>/anzeige")
@angemeldet
def essen_anzeige(datum):
    """Nur die Darstellung der Essenskachel im Kalender ändern (Bild + Schrift / nur Schrift / nur Bild)."""
    con = _con()
    _modul(con)
    _recht(con, "essen_planen", "Nur Eltern planen das Essen.")
    d = _datum(datum)
    _anzeige_setzen(con, d.isoformat(), str(_daten().get("anzeige", "")))
    con.commit()
    _protokoll("essen_anzeige", objekt=d.isoformat(), neu=_anzeige(con, d.isoformat()))
    return jsonify({"ok": True, "anzeige": _anzeige(con, d.isoformat())})


@bp.delete("/essen/plan/<datum>")
@angemeldet
def essen_tag_leeren(datum):
    con = _con()
    _modul(con)
    _recht(con, "essen_planen", "Nur Eltern planen das Essen.")
    d = _datum(datum)
    _nicht_vergangen(d)
    con.execute("DELETE FROM essen_plan WHERE datum = ?", (d.isoformat(),))
    con.execute("DELETE FROM essen_daumen WHERE datum = ?", (d.isoformat(),))
    con.execute("DELETE FROM essen_anzeige WHERE datum = ?", (d.isoformat(),))
    con.commit()
    _protokoll("essen_geleert", objekt=d.isoformat())
    return jsonify({"ok": True})


@bp.post("/essen/plan/verschieben")
@angemeldet
def essen_verschieben():
    """Gericht per Finger auf einen anderen Tag ziehen (G2); ist dort schon etwas, wird getauscht."""
    con = _con()
    _modul(con)
    _recht(con, "essen_planen", "Nur Eltern planen das Essen.")
    d = _daten()
    von, nach = _datum(d.get("von")), _datum(d.get("nach"))
    _nicht_vergangen(von)
    _nicht_vergangen(nach)
    if von == nach:
        return jsonify({"ok": True})
    a = con.execute("SELECT rezept_id, text FROM essen_plan WHERE datum = ?", (von.isoformat(),)).fetchone()
    if a is None:
        raise RegelVerstoss(404, "An diesem Tag ist kein Essen geplant.")
    b = con.execute("SELECT rezept_id, text FROM essen_plan WHERE datum = ?", (nach.isoformat(),)).fetchone()
    con.execute("DELETE FROM essen_plan WHERE datum IN (?, ?)", (von.isoformat(), nach.isoformat()))
    con.execute("INSERT INTO essen_plan VALUES (?, ?, ?)", (nach.isoformat(), a["rezept_id"], a["text"]))
    if b is not None:
        con.execute("INSERT INTO essen_plan VALUES (?, ?, ?)", (von.isoformat(), b["rezept_id"], b["text"]))
    con.execute("DELETE FROM essen_daumen WHERE datum IN (?, ?)", (von.isoformat(), nach.isoformat()))
    av, an = _anzeige(con, von.isoformat()), _anzeige(con, nach.isoformat())
    _anzeige_setzen(con, nach.isoformat(), av)
    _anzeige_setzen(con, von.isoformat(), an if b is not None else "bild_text")
    con.commit()
    _protokoll("essen_verschoben", objekt=f"{von.isoformat()} → {nach.isoformat()}",
               neu="getauscht" if b is not None else "verschoben")
    return jsonify({"ok": True, "getauscht": b is not None})


@bp.post("/essen/plan/<datum>/daumen")
@angemeldet
def essen_daumen(datum):
    con = _con()
    _modul(con)
    _recht(con, "essen_voten")
    d = _datum(datum)
    if con.execute("SELECT 1 FROM essen_plan WHERE datum = ?", (d.isoformat(),)).fetchone() is None:
        raise RegelVerstoss(404, "An diesem Tag ist kein Essen geplant.")
    _daumen_setzen(con, "essen_daumen", "datum", d.isoformat(), _wert(_daten()))
    return jsonify(_daumen(con, "essen_daumen", "datum", d.isoformat()))


# ---------------------------------------------------------------------------
# Rezepte (G6, G7, G10)
# ---------------------------------------------------------------------------

@bp.get("/rezepte")
@angemeldet
def rezepte_liste():
    con = _con()
    _modul(con)
    return jsonify([{"id": z["id"], "titel": z["titel"], "emoji": z["emoji"] or "🍽", "bild": _bild(z["id"], z["bild"]),
                     "portionen": z["portionen"] or ""}
                    for z in con.execute("SELECT * FROM rezepte ORDER BY titel COLLATE NOCASE")])


@bp.get("/rezepte/<int:rid>")
@angemeldet
def rezept_lesen(rid):
    con = _con()
    _modul(con)
    z = con.execute("SELECT * FROM rezepte WHERE id = ?", (rid,)).fetchone()
    if z is None:
        raise RegelVerstoss(404, "Rezept nicht gefunden.")
    standard = portionen_zahl(_einstellung(con, "essen_portionen", "4"))
    basis = portionen_zahl(z["portionen"], standard)
    try:
        gewuenscht = int(request.args.get("portionen") or basis)
    except ValueError:
        gewuenscht = basis
    gewuenscht = max(1, min(50, gewuenscht))
    zutaten = [zutat_skalieren(t, gewuenscht / basis) for t in (z["zutaten"] or "").splitlines() if t.strip(" -•\t")]
    return jsonify({"id": z["id"], "titel": z["titel"], "emoji": z["emoji"] or "🍽", "bild": _bild(z["id"], z["bild"]),
                    "quelle": z["quelle"] or "", "portionen_basis": basis, "portionen": gewuenscht,
                    "zutaten": zutaten, "schritte": schritte(z["anleitung"])})


@bp.get("/rezepte/<int:rid>/bild")
def rezept_bild(rid):
    """Gerichtsfoto – ohne Anmeldung wie die Diashow-Fotos, damit das Wanddisplay es laden kann."""
    return send_from_directory(bestand().REZEPT_DIR, f"rezept_{rid}.jpg", max_age=86400 * 30)


@bp.post("/rezepte/import")
@angemeldet
def rezept_importieren():
    con = _con()
    _modul(con)
    _recht(con, "essen_planen", "Nur Eltern pflegen Rezepte.")
    url = str(_daten().get("url", "")).strip()
    if not url.startswith(("http://", "https://")):
        raise RegelVerstoss(400, "Bitte einen vollständigen Link einfügen (https://…).")
    try:
        seite = _laden(url, 3_000_000).decode("utf-8", "replace")
    except Exception:
        raise RegelVerstoss(502, "Die Seite konnte nicht geladen werden. Stimmt der Link?")
    r = rezept_aus_html(seite)
    if r is None:
        raise RegelVerstoss(422, "Auf dieser Seite wurde kein Rezept gefunden.")
    rid = con.execute("INSERT INTO rezepte (titel, emoji, zutaten, anleitung, quelle, portionen) VALUES (?,?,?,?,?,?)",
                      (r["titel"], "🍽", r["zutaten"], r["anleitung"], url[:500], r["portionen"])).lastrowid
    con.commit()
    if r["bild"]:
        try:
            v = bestand()._rezeptfoto_speichern(rid, bild_daten=_laden(r["bild"], 8_000_000))
            if v:
                con.execute("UPDATE rezepte SET bild = ? WHERE id = ?", (v, rid))
                con.commit()
        except Exception:
            pass  # ohne Foto weiter – Rezept ist gespeichert
    _protokoll("rezept_importiert", objekt=r["titel"], neu=url[:200])
    return jsonify({"id": rid, "titel": r["titel"]})


# ---------------------------------------------------------------------------
# Wünsche + Daumen (G4)
# ---------------------------------------------------------------------------

@bp.get("/essen/wuensche")
@angemeldet
def wuensche_liste():
    con = _con()
    _modul(con)
    liste = []
    for z in con.execute("SELECT w.*, p.name, p.emoji AS pemoji, p.farbe, r.titel AS rtitel, r.emoji AS remoji, "
                         "r.bild FROM essen_wuensche w JOIN personen p ON p.id = w.person_id "
                         "LEFT JOIN rezepte r ON r.id = w.rezept_id ORDER BY w.id DESC"):
        d = {"id": z["id"], "person_id": z["person_id"], "name": z["name"], "person_emoji": z["pemoji"] or "🙂",
             "farbe": z["farbe"], "rezept_id": z["rezept_id"], "titel": z["rtitel"] or z["text"] or "?",
             "emoji": z["remoji"] or "💭", "bild": _bild(z["rezept_id"], z["bild"]),
             "eigen": z["person_id"] == g.ich["id"]}
        d.update(_daumen(con, "essen_wunsch_daumen", "wunsch_id", z["id"]))
        liste.append(d)
    return jsonify(liste)


@bp.post("/essen/wuensche")
@angemeldet
def wunsch_anlegen():
    con = _con()
    _modul(con)
    _recht(con, "essen_voten")
    rid, text, anzeige = _rezept_oder_text(con, _daten())
    from datetime import datetime
    wid = con.execute("INSERT INTO essen_wuensche (person_id, rezept_id, text, erstellt) VALUES (?, ?, ?, ?)",
                      (g.ich["id"], rid, text, datetime.now().isoformat(timespec="minutes"))).lastrowid
    con.commit()
    if g.ich["rolle"] != "eltern":
        _push_an(_eltern_ids(con), "💭 Essenswunsch", f"{g.ich['name']} wünscht sich: {anzeige}")
    return jsonify({"id": wid})


@bp.delete("/essen/wuensche/<int:wid>")
@angemeldet
def wunsch_loeschen(wid):
    con = _con()
    _modul(con)
    z = con.execute("SELECT * FROM essen_wuensche WHERE id = ?", (wid,)).fetchone()
    if z is None:
        raise RegelVerstoss(404, "Wunsch nicht gefunden.")
    if z["person_id"] != g.ich["id"]:
        _recht(con, "essen_planen", "Nur eigene Wünsche löschen.")
    con.execute("DELETE FROM essen_wuensche WHERE id = ?", (wid,))
    con.execute("DELETE FROM essen_wunsch_daumen WHERE wunsch_id = ?", (wid,))
    con.commit()
    return jsonify({"ok": True})


@bp.post("/essen/wuensche/<int:wid>/daumen")
@angemeldet
def wunsch_daumen(wid):
    con = _con()
    _modul(con)
    _recht(con, "essen_voten")
    if con.execute("SELECT 1 FROM essen_wuensche WHERE id = ?", (wid,)).fetchone() is None:
        raise RegelVerstoss(404, "Wunsch nicht gefunden.")
    _daumen_setzen(con, "essen_wunsch_daumen", "wunsch_id", wid, _wert(_daten()))
    return jsonify(_daumen(con, "essen_wunsch_daumen", "wunsch_id", wid))


@bp.post("/essen/wuensche/<int:wid>/einplanen")
@angemeldet
def wunsch_einplanen(wid):
    con = _con()
    _modul(con)
    _recht(con, "essen_planen", "Nur Eltern planen das Essen.")
    w = con.execute("SELECT * FROM essen_wuensche WHERE id = ?", (wid,)).fetchone()
    if w is None:
        raise RegelVerstoss(404, "Wunsch nicht gefunden.")
    d = _datum(_daten().get("datum"))
    _nicht_vergangen(d)
    con.execute("INSERT OR REPLACE INTO essen_plan (datum, rezept_id, text) VALUES (?, ?, ?)",
                (d.isoformat(), w["rezept_id"], w["text"] or ""))
    con.execute("DELETE FROM essen_wuensche WHERE id = ?", (wid,))
    con.execute("DELETE FROM essen_wunsch_daumen WHERE wunsch_id = ?", (wid,))
    con.commit()
    if w["person_id"] != g.ich["id"]:
        _push_an([w["person_id"]], "🎉 Dein Essenswunsch", f"Gibt es am {d.day}.{d.month}.!")
    _protokoll("wunsch_eingeplant", w["person_id"], d.isoformat())
    return jsonify({"ok": True})


# ---------------------------------------------------------------------------
# Wochenumfrage (G5)
# ---------------------------------------------------------------------------

def _umfrage_json(con, u):
    optionen = []
    for o in con.execute("SELECT o.*, r.titel AS rtitel, r.emoji, r.bild FROM essen_umfrage_optionen o "
                         "LEFT JOIN rezepte r ON r.id = o.rezept_id WHERE o.umfrage_id = ? ORDER BY o.id", (u["id"],)):
        stimmen = con.execute("SELECT s.person_id, p.name, p.emoji FROM essen_umfrage_stimmen s "
                              "JOIN personen p ON p.id = s.person_id WHERE s.option_id = ? ORDER BY p.id",
                              (o["id"],)).fetchall()
        optionen.append({"id": o["id"], "rezept_id": o["rezept_id"], "titel": o["rtitel"] or o["text"] or "?",
                         "emoji": o["emoji"] or "🍽", "bild": _bild(o["rezept_id"], o["bild"]),
                         "stimmen": len(stimmen), "meine": any(s["person_id"] == g.ich["id"] for s in stimmen),
                         "wer": [s["emoji"] or s["name"][:1] for s in stimmen]})
    return {"id": u["id"], "titel": u["titel"], "offen": u["geschlossen"] is None, "optionen": optionen}


@bp.get("/essen/umfrage")
@angemeldet
def umfrage_aktuell():
    con = _con()
    _modul(con)
    u = con.execute("SELECT * FROM essen_umfragen WHERE geschlossen IS NULL OR "
                    "geschlossen >= datetime('now','localtime','-3 days') ORDER BY id DESC LIMIT 1").fetchone()
    return jsonify(_umfrage_json(con, u) if u else None)


@bp.post("/essen/umfrage")
@angemeldet
def umfrage_starten():
    con = _con()
    _modul(con)
    _recht(con, "essen_planen", "Nur Eltern starten die Wochenumfrage.")
    d = _daten()
    titel = str(d.get("titel") or "Was soll es nächste Woche geben?").strip()[:80]
    optionen = d.get("optionen") or []
    if not isinstance(optionen, list) or not 2 <= len(optionen) <= 12:
        raise RegelVerstoss(400, "Bitte 2 bis 12 Gerichte zur Auswahl stellen.")
    werte = [_rezept_oder_text(con, o if isinstance(o, dict) else {"text": o})[:2] for o in optionen]
    con.execute("UPDATE essen_umfragen SET geschlossen = datetime('now','localtime') WHERE geschlossen IS NULL")
    uid = con.execute("INSERT INTO essen_umfragen (titel, erstellt_von) VALUES (?, ?)", (titel, g.ich["id"])).lastrowid
    con.executemany("INSERT INTO essen_umfrage_optionen (umfrage_id, rezept_id, text) VALUES (?, ?, ?)",
                    [(uid, rid, text) for rid, text in werte])
    con.commit()
    andere = [z["id"] for z in con.execute("SELECT id FROM personen WHERE id != ?", (g.ich["id"],))]
    _push_an(andere, "🗳️ Wochenumfrage", f"{titel} – stimm am Familien-Display ab!")
    _protokoll("umfrage_gestartet", objekt=titel, neu=str(len(werte)))
    return jsonify(_umfrage_json(con, con.execute("SELECT * FROM essen_umfragen WHERE id = ?", (uid,)).fetchone()))


@bp.post("/essen/umfrage/<int:uid>/stimme")
@angemeldet
def umfrage_stimme(uid):
    con = _con()
    _modul(con)
    _recht(con, "essen_voten")
    u = con.execute("SELECT * FROM essen_umfragen WHERE id = ?", (uid,)).fetchone()
    if u is None:
        raise RegelVerstoss(404, "Umfrage nicht gefunden.")
    if u["geschlossen"]:
        raise RegelVerstoss(403, "Die Umfrage ist schon beendet.")
    d = _daten()
    oid = d.get("option_id")
    if con.execute("SELECT 1 FROM essen_umfrage_optionen WHERE id = ? AND umfrage_id = ?",
                   (oid, uid)).fetchone() is None:
        raise RegelVerstoss(404, "Auswahl nicht gefunden.")
    if d.get("an", True):
        con.execute("INSERT OR IGNORE INTO essen_umfrage_stimmen VALUES (?, ?)", (oid, g.ich["id"]))
    else:
        con.execute("DELETE FROM essen_umfrage_stimmen WHERE option_id = ? AND person_id = ?", (oid, g.ich["id"]))
    con.commit()
    return jsonify(_umfrage_json(con, u))


@bp.post("/essen/umfrage/<int:uid>/schliessen")
@angemeldet
def umfrage_schliessen(uid):
    con = _con()
    _modul(con)
    _recht(con, "essen_planen", "Nur Eltern beenden die Umfrage.")
    con.execute("UPDATE essen_umfragen SET geschlossen = datetime('now','localtime') "
                "WHERE id = ? AND geschlossen IS NULL", (uid,))
    con.commit()
    u = con.execute("SELECT * FROM essen_umfragen WHERE id = ?", (uid,)).fetchone()
    if u is None:
        raise RegelVerstoss(404, "Umfrage nicht gefunden.")
    return jsonify(_umfrage_json(con, u))


# ---------------------------------------------------------------------------
# Einkaufsliste (G8–G13)
# ---------------------------------------------------------------------------

def _bereiche(con):
    return [dict(z) for z in con.execute("SELECT id, name, emoji, position, stichwoerter FROM einkauf_bereiche "
                                         "ORDER BY position, id")]


def bereich_fuer(bereiche, name):
    n = (name or "").lower()
    for b in bereiche:
        try:
            if re.search(b["stichwoerter"], n):
                return b
        except re.error:
            continue
    return {"name": "Sonstiges", "emoji": "🛒", "position": 99}


@bp.get("/einkauf")
@angemeldet
def einkauf_liste():
    con = _con()
    _modul(con)
    B = bestand()
    bereiche = _bereiche(con)
    eintraege = []
    for z in con.execute("SELECT * FROM einkauf ORDER BY id"):
        b = bereich_fuer(bereiche, z["name"])
        eintraege.append({"id": z["id"], "anzeige": B._ek_anzeige(z), "name": z["name"], "menge": z["menge"],
                          "einheit": z["einheit"] or "", "anzahl": z["anzahl"], "quelle": z["quelle"] or "",
                          "erledigt": bool(z["erledigt"]), "bereich": b["name"], "bereich_emoji": b["emoji"],
                          "bereich_position": b["position"]})
    offen = sorted((e for e in eintraege if not e["erledigt"]), key=lambda e: (e["bereich_position"], e["id"]))
    return jsonify({"offen": offen, "erledigt": [e for e in eintraege if e["erledigt"]],
                    "stand": max([e["id"] for e in eintraege] + [0]) * 1000 + sum(e["erledigt"] for e in eintraege)})


@bp.post("/einkauf")
@angemeldet
def einkauf_hinzufuegen():
    con = _con()
    _modul(con)
    _recht(con, "einkauf_bearbeiten")
    d = _daten()
    texte = d.get("texte")
    if isinstance(texte, str):
        texte = re.split(r"[,\n;]", texte)
    if not isinstance(texte, list):
        raise RegelVerstoss(400, "texte: Liste erwartet.")
    texte = [str(t).strip() for t in texte if str(t).strip()][:100]
    n = bestand().einkauf_hinzufuegen(texte, str(d.get("quelle", ""))[:60])
    return jsonify({"anzahl": n})


@bp.post("/einkauf/<int:eid>/haken")
@angemeldet
def einkauf_haken(eid):
    con = _con()
    _modul(con)
    _recht(con, "einkauf_bearbeiten")
    con.execute("UPDATE einkauf SET erledigt = 1 - erledigt WHERE id = ?", (eid,))
    con.commit()
    return jsonify({"ok": True})


@bp.delete("/einkauf/<int:eid>")
@angemeldet
def einkauf_entfernen(eid):
    con = _con()
    _modul(con)
    _recht(con, "einkauf_bearbeiten")
    con.execute("DELETE FROM einkauf WHERE id = ?", (eid,))
    con.commit()
    return jsonify({"ok": True})


@bp.post("/einkauf/aufraeumen")
@angemeldet
def einkauf_aufraeumen():
    con = _con()
    _modul(con)
    _recht(con, "einkauf_bearbeiten")
    n = con.execute("DELETE FROM einkauf WHERE erledigt = 1").rowcount
    con.commit()
    return jsonify({"entfernt": n})


@bp.post("/einkauf/leeren")
@angemeldet
def einkauf_leeren():
    con = _con()
    _modul(con)
    _recht(con, "einkauf_leeren_senden", "Nur Eltern leeren die ganze Liste.")
    n = con.execute("DELETE FROM einkauf").rowcount
    con.commit()
    _protokoll("einkauf_geleert", neu=str(n))
    return jsonify({"entfernt": n})


@bp.post("/einkauf/senden")
@angemeldet
def einkauf_senden():
    """Offene Liste nach Supermarkt-Bereichen sortiert aufs Handy (ntfy) – an eine Person oder an mich."""
    con = _con()
    _modul(con)
    _recht(con, "einkauf_leeren_senden", "Nur Eltern schicken die Liste aufs Handy.")
    B = bestand()
    pid = _daten().get("person_id") or g.ich["id"]
    person = con.execute("SELECT id, name FROM personen WHERE id = ?", (pid,)).fetchone()
    if person is None:
        raise RegelVerstoss(404, "Person nicht gefunden.")
    bereiche = _bereiche(con)
    offen = con.execute("SELECT * FROM einkauf WHERE erledigt = 0 ORDER BY id").fetchall()
    if not offen:
        raise RegelVerstoss(400, "Die Liste ist leer – nichts zu schicken.")
    gruppen = {}
    for z in offen:
        b = bereich_fuer(bereiche, z["name"])
        gruppen.setdefault((b["position"], b["emoji"], b["name"]), []).append("☐ " + B._ek_anzeige(z))
    text = "\n\n".join(f"{e} {n}\n" + "\n".join(zeilen) for (_, e, n), zeilen in sorted(gruppen.items()))
    if _push_an([person["id"]], "🛒 Einkaufsliste", text) == 0:
        raise RegelVerstoss(502, "Das Senden aufs Handy hat nicht geklappt (ntfy aus oder kein Kanal).")
    return jsonify({"an": person["name"], "anzahl": len(offen)})


@bp.get("/einkauf/schnell")
@angemeldet
def schnell_liste():
    con = _con()
    _modul(con)
    return jsonify([dict(z) for z in con.execute("SELECT id, name, emoji FROM einkauf_schnell ORDER BY position, id")])


@bp.post("/einkauf/schnell")
@angemeldet
def schnell_neu():
    con = _con()
    _modul(con)
    _recht(con, "einkauf_bearbeiten")
    d = _daten()
    name = str(d.get("name", "")).strip()[:40]
    if not name:
        raise RegelVerstoss(400, "Bitte einen Namen angeben.")
    pos = con.execute("SELECT coalesce(max(position), 0) + 1 FROM einkauf_schnell").fetchone()[0]
    con.execute("INSERT OR IGNORE INTO einkauf_schnell (name, emoji, position) VALUES (?, ?, ?)",
                (name, str(d.get("emoji") or "🛒")[:8], pos))
    con.commit()
    return jsonify({"ok": True})


@bp.delete("/einkauf/schnell/<int:sid>")
@angemeldet
def schnell_weg(sid):
    con = _con()
    _modul(con)
    _recht(con, "einkauf_leeren_senden", "Nur Eltern ändern die Schnellliste.")
    con.execute("DELETE FROM einkauf_schnell WHERE id = ?", (sid,))
    con.commit()
    return jsonify({"ok": True})


@bp.get("/essen/einkauf-vorschau")
@angemeldet
def einkauf_vorschau():
    """Zutaten der geplanten Gerichte (nächste N Tage) – skaliert auf die gewünschten Portionen.

    Die Oberfläche zeigt sie als Vorratscheck an: Was schon da ist, wird abgewählt; der Rest geht per
    POST /einkauf auf die Liste (gleiche Dinge werden dort zusammengezählt).
    """
    con = _con()
    _modul(con)
    _recht(con, "einkauf_bearbeiten")
    try:
        tage = max(1, min(14, int(request.args.get("tage", 7))))
        portionen = int(request.args.get("portionen") or 0)
    except ValueError:
        raise RegelVerstoss(400, "tage/portionen: Zahlen erwartet.")
    standard = portionen_zahl(_einstellung(con, "essen_portionen", "4"))
    portionen = portionen if 1 <= portionen <= 50 else standard
    heute = date.today()
    zeilen = con.execute("SELECT e.datum, r.titel, r.zutaten, r.portionen FROM essen_plan e "
                         "JOIN rezepte r ON r.id = e.rezept_id WHERE e.datum BETWEEN ? AND ? ORDER BY e.datum",
                         (heute.isoformat(), (heute + timedelta(days=tage - 1)).isoformat())).fetchall()
    liste = []
    for z in zeilen:
        faktor = portionen / portionen_zahl(z["portionen"], standard)
        for t in (z["zutaten"] or "").splitlines():
            if t.strip(" -•\t"):
                liste.append({"text": zutat_skalieren(t, faktor), "rezept": z["titel"], "datum": z["datum"]})
    return jsonify({"portionen": portionen, "zutaten": liste})

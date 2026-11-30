"""Bereich essen – aus neu_funktionen.py herausgelöst am 26.11.2026 (Neuordnung).

Wird am Ende von neu_funktionen.py geladen; Importe rechnet werkzeuge/bereich_verschieben.py aus.
"""

# --- Importe aus anderen Teilen (automatisch, werkzeuge/bereich_verschieben.py) ---
import app as A
import db
from bereich_einstellungen import (browser_schlicht)  # noqa: E501
from flask import abort
from flask import render_template
from flask import request
from flask_login import current_user
from flask_login import login_required
from neu_funktionen import (_aus_wenn)  # noqa: E501
# --- Ende der automatischen Importe ---

# ---------------------------------------------------------------------------
# 2. Essen-Extras: Anzeige im Wochenkalender (Foto+Schrift / nur Schrift / nur Bild)
# ---------------------------------------------------------------------------

_essen_karte_alt = A.essen_karte


def essen_karte_neu(von=None, bis=None):
    """Wie bisher, zusätzlich je Tag die gewählte Anzeige (aus FamilyOS: Tabelle essen_anzeige)."""
    karte = _essen_karte_alt(von, bis)
    if not karte:
        return karte
    try:
        con = db.verbindung()
        wahl = {z["datum"]: z["anzeige"] for z in con.execute("SELECT datum, anzeige FROM essen_anzeige")}
        con.close()
    except Exception:
        wahl = {}
    try:
        schnell = browser_schlicht()   # 20.11.2026: im schnellen Browser stehende statt bewegte Emoji-Bilder (99 KB → klein)
    except Exception:
        schnell = False
    for datum, e in karte.items():
        e["anzeige"] = wahl.get(datum, "bild_text")
        b = e.get("bild") or ""
        if schnell and b.startswith("/emoji/") and not b.startswith("/emoji/still/"):
            e["bild"] = "/emoji/still/" + b[len("/emoji/"):]
    return karte


A.essen_karte = essen_karte_neu
# Bereich „Essen“ ausgeschaltet → leere Karte (Hülle hier, damit die Reihenfolge stimmt – früher in neu_funktionen)
A.app.jinja_env.globals.update(essen_karte=_aus_wenn("essen", {}, essen_karte_neu))


@A.app.route("/rezept/holen")
@login_required
def neu_rezept_holen():
    """Ziel des Chefkoch-Lesezeichens: zeigt die Adresse und übernimmt das Rezept mit einem Klick."""
    if not current_user.ist_eltern:
        abort(403)
    return render_template("neu_rezept_holen.html", url=request.args.get("url", ""))



# ---------------------------------------------------------------------------
# 16. Rezept-Browser: Chefkoch im Kalender durchsuchen, Rezept ansehen, mit einem Tipp übernehmen
#     (Chefkoch lässt sich nicht in ein fremdes Fenster einbetten – deshalb holt der Pi die Seiten und zeigt sie
#      aufgeräumt an. Nur Chefkoch-Adressen sind erlaubt; gesendet wird nur der Suchbegriff.)
# ---------------------------------------------------------------------------

_CK_KOPF = {"User-Agent": "Mozilla/5.0 (X11; Linux) Familienkalender", "Accept-Language": "de-DE,de;q=0.9",
            "Accept-Encoding": "gzip"}  # gepackt laden: Chefkoch antwortet dem Pi langsam, so sind es viel weniger Daten
_ck_zwischenspeicher = {}


def _ck_holen(url):
    import time
    import urllib.request
    jetzt = time.time()
    if url in _ck_zwischenspeicher and jetzt - _ck_zwischenspeicher[url][0] < 600:
        return _ck_zwischenspeicher[url][1]
    import gzip
    with urllib.request.urlopen(urllib.request.Request(url, headers=_CK_KOPF), timeout=40) as antwort:
        roh = antwort.read(3_000_000)
        if antwort.headers.get("Content-Encoding", "").lower() == "gzip":
            roh = gzip.decompress(roh)
        seite = roh.decode("utf-8", "replace")
    if len(_ck_zwischenspeicher) > 50:
        _ck_zwischenspeicher.clear()
    _ck_zwischenspeicher[url] = (jetzt, seite)
    return seite


def _ck_jsonld(seite):
    import json
    import re
    for block in re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', seite, re.S | re.I):
        try:
            yield json.loads(block.strip())
        except ValueError:
            continue


def _ck_erlaubt(url):
    import re
    return re.fullmatch(r"https://www\.chefkoch\.de/rezepte/\d+/[A-Za-z0-9\-_%.]+\.html", url or "") is not None


@A.app.route("/rezept/browser")
@login_required
def neu_rezept_browser():
    if not current_user.ist_eltern:
        abort(403)
    return render_template("neu_rezept_browser.html")


@A.app.route("/rezept/browser/suche")
@login_required
def neu_rezept_suche():
    import re
    import urllib.parse
    from flask import jsonify
    if not current_user.ist_eltern:
        abort(403)
    q = request.args.get("q", "").strip()[:60]
    try:
        seite_nr = max(0, min(20, int(request.args.get("seite", 0))))
    except ValueError:
        seite_nr = 0
    if not q:
        return jsonify({"rezepte": []})
    url = f"https://www.chefkoch.de/rs/s{seite_nr}/{urllib.parse.quote(q.lower())}/Rezepte.html"  # klein: spart eine Umleitung
    try:
        seite = _ck_holen(url)
    except Exception:
        return jsonify({"fehler": "Chefkoch ist gerade nicht erreichbar."}), 502
    bilder = {}
    for m in re.finditer(r"https://img\.chefkoch-cdn\.de/rezepte/(\d+)/bilder/(\d+)/crop-(\d+)x\d+/([^\"\s]+?\.jpg)", seite):
        # jede Bildgröße nehmen, am liebsten eine mittlere (320 oder 480 breit)
        if m.group(1) not in bilder or m.group(3) in ("320", "480"):
            bilder[m.group(1)] = m.group(0)
    rezepte = []
    for d in _ck_jsonld(seite):
        if isinstance(d, dict) and d.get("@type") == "ItemList":
            for e in d.get("itemListElement") or []:
                u = e.get("url", "")
                if not _ck_erlaubt(u):
                    continue
                rid = u.split("/rezepte/")[1].split("/")[0]
                rezepte.append({"url": u, "name": e.get("name", ""), "beschreibung": (e.get("description") or "")[:160],
                                "bild": bilder.get(rid)})
    return jsonify({"rezepte": rezepte, "seite": seite_nr})


def _nuxt_daten(seite):
    """Chefkoch (Stand Nov. 2026): Rezeptdaten stehen im Nuxt-Datenblock – eine flache Liste mit Verweisen."""
    import json
    import re
    m = re.search(r'<script[^>]*id="__NUXT_DATA__"[^>]*>(.*?)</script>', seite, re.S)
    if not m:
        return None
    try:
        arr = json.loads(m.group(1))
    except ValueError:
        return None
    memo = {}

    def aufloesen(i, tiefe=0):
        if tiefe > 60 or not isinstance(i, int) or not 0 <= i < len(arr):
            return None
        if i in memo:
            return memo[i]
        v = arr[i]
        if isinstance(v, list):
            if v and isinstance(v[0], str) and v[0] in ("Reactive", "ShallowReactive", "Ref", "ShallowRef"):
                out = aufloesen(v[1], tiefe + 1) if len(v) > 1 else None
            elif v and isinstance(v[0], str) and v[0] in ("Date", "null", "undefined", "NaN", "EmptyRef", "EmptyShallowRef"):
                out = v[1] if len(v) > 1 else None
            else:
                out = [aufloesen(x, tiefe + 1) if isinstance(x, int) else x for x in v]
        elif isinstance(v, dict):
            out = {}
            memo[i] = out
            for k, x in v.items():
                out[k] = aufloesen(x, tiefe + 1) if isinstance(x, int) else x
        else:
            out = v
        memo[i] = out
        return out

    def suchen(o, tiefe=0):
        if tiefe > 40:
            return None
        if isinstance(o, dict):
            if "ingredientGroups" in o and "title" in o:
                return o
            for x in o.values():
                f = suchen(x, tiefe + 1)
                if f:
                    return f
        elif isinstance(o, list):
            for x in o:
                f = suchen(x, tiefe + 1)
                if f:
                    return f
        return None

    return suchen(aufloesen(0))


def _zahl_text(x):
    if x in (None, "", 0):
        return ""
    if isinstance(x, float) and x.is_integer():
        x = int(x)
    return str(x).replace(".", ",")


def _ck_bild_ersatz(seite):
    """Bild, wenn die Rezeptdaten keins nennen: aus Chefkochs Datenblock, sonst das Vorschaubild der Seite."""
    import re
    n = _nuxt_daten(seite)
    vorlage = n.get("previewImageUrlTemplate") if n else None
    if isinstance(vorlage, str) and vorlage.startswith("http"):
        return vorlage.replace("<format>", "crop-640x800")
    m = re.search(r'<meta[^>]*property="og:image"[^>]*content="(https://[^"]+)"', seite)
    return m.group(1) if m else None


def _ck_rezept(seite):
    """→ {titel, bild, zutaten[], schritte[], portionen, zeit, sterne, stimmen} oder None."""
    import html as htmlmod
    import re

    def text(x):
        return htmlmod.unescape(re.sub(r"<[^>]+>", "", str(x or ""))).strip()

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

    r = next((f for f in (finden(d) for d in _ck_jsonld(seite)) if f), None)
    if r:  # klassisch: schema.org/Recipe
        schritte = r.get("recipeInstructions") or ""
        if isinstance(schritte, list):
            teile = []
            for st in schritte:
                if isinstance(st, dict) and st.get("itemListElement"):
                    teile += [text(t.get("text") if isinstance(t, dict) else t) for t in st["itemListElement"]]
                else:
                    teile.append(text(st.get("text") if isinstance(st, dict) else st))
            schritte = [t for t in teile if t]
        else:
            schritte = [t for t in re.split(r"\n\s*\n", text(schritte)) if t.strip()]
        bild = r.get("image")
        if isinstance(bild, list):
            bild = bild[0] if bild else None
        if isinstance(bild, dict):
            bild = bild.get("url")
        portionen = r.get("recipeYield")
        if isinstance(portionen, list):
            portionen = portionen[0] if portionen else ""
        bew = r.get("aggregateRating") or {}
        if not isinstance(bild, str) or not bild.startswith("http"):
            bild = _ck_bild_ersatz(seite)
        return {"titel": text(r.get("name")), "bild": bild if isinstance(bild, str) else None,
                "zutaten": [text(z) for z in (r.get("recipeIngredient") or []) if text(z)], "schritte": schritte,
                "portionen": text(portionen), "zeit": text(r.get("totalTime")).replace("PT", "").lower(),
                "sterne": bew.get("ratingValue"), "stimmen": bew.get("ratingCount")}
    n = _nuxt_daten(seite)
    if not n:
        return None
    zutaten = []
    for gruppe in n.get("ingredientGroups") or []:
        kopf = text((gruppe or {}).get("header"))
        if kopf:
            zutaten.append(f"— {kopf} —")
        for z in (gruppe or {}).get("ingredients") or []:
            teile = [_zahl_text(z.get("amount")), text(z.get("unit")), text(z.get("name"))]
            zeile = " ".join(t for t in teile if t)
            if text(z.get("usageInfo")):
                zeile += " " + text(z.get("usageInfo"))
            if zeile:
                zutaten.append(zeile)
    schritte = [re.sub(r"^\d+\.\s*", "", t.strip()) for t in re.split(r"\n\s*\n", text(n.get("instructions"))) if t.strip()]
    bild = n.get("previewImageUrlTemplate")
    bild = bild.replace("<format>", "crop-640x800") if isinstance(bild, str) else _ck_bild_ersatz(seite)
    bew = n.get("rating") if isinstance(n.get("rating"), dict) else {}
    zeit = n.get("totalTime") or n.get("preparationTime")
    return {"titel": text(n.get("title")), "bild": bild, "zutaten": zutaten, "schritte": schritte,
            "portionen": f"{n.get('servings')} Portionen" if n.get("servings") else "",
            "zeit": f"{zeit} min" if isinstance(zeit, (int, float)) and zeit else "",
            "sterne": bew.get("rating"), "stimmen": bew.get("numVotes")}


@A.app.route("/rezept/browser/vorschau")
@login_required
def neu_rezept_vorschau():
    from flask import jsonify
    if not current_user.ist_eltern:
        abort(403)
    url = request.args.get("url", "")
    if not _ck_erlaubt(url):
        return jsonify({"fehler": "Nur Rezepte von chefkoch.de."}), 400
    try:
        seite = _ck_holen(url)
    except Exception:
        return jsonify({"fehler": "Das Rezept konnte nicht geladen werden."}), 502
    r = _ck_rezept(seite)
    if not r or not r["titel"]:
        return jsonify({"fehler": "Auf dieser Seite wurde kein Rezept gefunden."}), 404
    con = db.verbindung()
    schon = con.execute("SELECT id FROM rezepte WHERE quelle = ?", (url,)).fetchone()
    con.close()
    return jsonify(dict(r, url=url, schon_da=schon["id"] if schon else None))


# „Rezept holen“ (alter Import): Chefkoch-Seiten mit dem neuen Leser einpflegen, alles andere wie bisher
_rezept_import_alt = A.app.view_functions["rezept_import"]


def _rezept_import_neu():
    import urllib.request
    from flask import flash, redirect
    url = request.form.get("url", "").strip()
    if not current_user.is_authenticated or not current_user.ist_eltern or not _ck_erlaubt(url.split("?")[0].split("#")[0]):
        return _rezept_import_alt()
    url = url.split("?")[0].split("#")[0]
    try:
        r = _ck_rezept(_ck_holen(url))
    except Exception:
        r = None
    if not r or not r["titel"]:
        return _rezept_import_alt()
    con = db.verbindung()
    rid = con.execute("INSERT INTO rezepte (titel, emoji, zutaten, anleitung, quelle, portionen) VALUES (?,?,?,?,?,?)",
                      (r["titel"][:80], "🍽", "\n".join(r["zutaten"])[:5000], "\n\n".join(r["schritte"])[:20000],
                       url[:500], (r["portionen"] or "")[:30])).lastrowid
    if r["bild"]:
        try:
            with urllib.request.urlopen(urllib.request.Request(r["bild"], headers=_CK_KOPF), timeout=15) as b:
                v = A._rezeptfoto_speichern(rid, bild_daten=b.read(8_000_000))
            if v:
                con.execute("UPDATE rezepte SET bild = ? WHERE id = ?", (v, rid))
        except Exception:
            pass
    tag = request.form.get("einplanen", "")
    eingeplant = ""
    if tag:
        from datetime import date, timedelta
        try:
            d = date.fromisoformat(tag)
        except ValueError:
            d = None
        if d and date.today() <= d <= date.today() + timedelta(days=31):
            con.execute("INSERT OR REPLACE INTO essen_plan (datum, rezept_id, text) VALUES (?, ?, '')", (d.isoformat(), rid))
            eingeplant = f" und für {['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So'][d.weekday()]} {d:%d.%m.} eingeplant"
    con.commit()
    con.close()
    flash(f"„{r['titel'][:80]}“ übernommen{eingeplant}. Prüf kurz die Angaben und wähle ein passendes Emoji. 👩‍🍳")
    return redirect(f"/rezept/{rid}")


A.app.view_functions["rezept_import"] = _rezept_import_neu


@A.app.route("/rezept/<int:rid>/foto-holen", methods=["POST"])
@login_required
def neu_rezept_foto_holen(rid):
    """Fehlendes Foto eines Chefkoch-Rezepts nachholen (für ältere, ohne Foto übernommene Rezepte)."""
    import urllib.request
    from flask import jsonify
    if not current_user.ist_eltern:
        abort(403)
    con = db.verbindung()
    try:
        z = con.execute("SELECT * FROM rezepte WHERE id = ?", (rid,)).fetchone()
        url = (z["quelle"] or "").split("?")[0].split("#")[0] if z else ""
        if not z or z["bild"] or not _ck_erlaubt(url):
            return jsonify({"bild_url": A.rezept_bild_url(z) if z else ""})
        r = _ck_rezept(_ck_holen(url))
        if not r or not r.get("bild"):
            return jsonify({"bild_url": ""})
        with urllib.request.urlopen(urllib.request.Request(r["bild"], headers=_CK_KOPF), timeout=20) as b:
            v = A._rezeptfoto_speichern(rid, bild_daten=b.read(8_000_000))
        if v:
            con.execute("UPDATE rezepte SET bild = ? WHERE id = ?", (v, rid))
            con.commit()
        z = con.execute("SELECT * FROM rezepte WHERE id = ?", (rid,)).fetchone()
        return jsonify({"bild_url": A.rezept_bild_url(z)})
    except Exception:
        return jsonify({"bild_url": ""})
    finally:
        con.close()


def essen_rezepte():
    """24.11.2026: Rezepte für das gemeinsame Fenster „Essen planen“ (templates/essen_fenster.html)."""
    try:
        con = db.verbindung()
        z = [dict(r) for r in con.execute("SELECT id, titel, emoji FROM rezepte ORDER BY titel COLLATE NOCASE").fetchall()]
        con.close()
        return z
    except Exception:
        return []


A.app.jinja_env.globals.update(essen_rezepte=essen_rezepte)

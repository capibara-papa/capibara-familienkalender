"""Bereich kopf – aus neu_funktionen.py herausgelöst am 26.11.2026 (Neuordnung).

Wird am Ende von neu_funktionen.py geladen; Importe rechnet werkzeuge/bereich_verschieben.py aus.
"""

# --- Importe aus anderen Teilen (automatisch, werkzeuge/bereich_verschieben.py) ---
import app as A
import db
import json as _json
from datetime import date as _date
from flask import flash as _flash
from flask import redirect as _redirect
from flask import request
from flask_login import current_user
from flask_login import login_required
from neu_funktionen import (_nur_eltern)  # noqa: E501
# --- Ende der automatischen Importe ---

# ---------------------------------------------------------------------------
# 20.11.2026 (Wunsch): Podest als Kachel unten im Kalender (mit Gesichtern). Gleiche Rechnung wie die Seite /podest
# (app.podest): Punkte aus den Buchungen des aktuellen Monats, gleiche Punkte = gleicher Platz.
# Rückgabe: {"monat": "November", "slots": [Platz2, Platz1, Platz3]} (fehlende Plätze = None) oder None (niemand da).
# ---------------------------------------------------------------------------
def podest_stand():
    try:
        heute = _date.today()
        monat = f"{heute.year:04d}-{heute.month:02d}"
        con = db.verbindung()
        leute = con.execute("SELECT id, name, emoji, farbe, bild FROM personen WHERE coalesce(archiviert, 0) = 0 "
                            "AND (rolle = 'kind' OR (? AND rolle = 'eltern'))", (1 if A.podest_mit_eltern() else 0,)).fetchall()
        liste = []
        for k in leute:
            b = con.execute("SELECT COALESCE(SUM(punkte),0) FROM punkte_buchungen WHERE person_id = ? "
                            "AND art IN ('aufgabe','aufgabe_zurueck','bonus','abzug') AND substr(zeit,1,7) = ?",
                            (k["id"], monat)).fetchone()
            liste.append({"id": k["id"], "name": k["name"], "emoji": k["emoji"], "farbe": k["farbe"], "bild": k["bild"], "punkte": b[0]})
        if not liste:
            return None
        liste.sort(key=lambda x: (-x["punkte"], x["name"]))
        letzter = None
        for i, e in enumerate(liste):
            e["platz"] = letzter["platz"] if letzter and e["punkte"] == letzter["punkte"] else i + 1
            letzter = e
        top = liste[:3]
        slots = [None, None, None]
        for e in top:   # Platz 1 in die Mitte, 2 links, 3 rechts (bei Gleichstand: nächster freier Platz)
            wunsch = {1: 1, 2: 0, 3: 2}.get(e["platz"], 2)
            if slots[wunsch] is not None:
                wunsch = [i for i in (1, 0, 2) if slots[i] is None][0]
            slots[wunsch] = e
        return {"monat": A.MONATE[heute.month - 1], "slots": slots}
    except Exception:
        return None


A.app.jinja_env.globals.update(podest_stand=podest_stand)


# ----------------------------------------------------------------------------------------------------------------------
# 20.11.2026 (Wunsch): Gesichter-Kacheln oben in der Wochenansicht – je Person eine Kachel (Spaltenbreite) mit rundem
# Foto, großem Namen und bis zu DREI persönlichen Countdowns (jeder wählt selbst unter „Meine Countdowns oben“).
#   Auswahl je Person in einstellungen: kopf_cd_p<ID> = JSON-Liste aus "geb" (mein Geburtstag), "18" (mein 18.
#   Geburtstag – nur unter 18) und "c<ID>" (Countdown der Familie). Keine Auswahl → voller Name;
#   mit Auswahl → nur der erste Vorname (Platz für die ausgeschriebenen Countdowns).
# ----------------------------------------------------------------------------------------------------------------------
KOPF_CD_MAX = 3


def _kopf_cd_wahl(pid):
    try:
        w = _json.loads(A._einst_wert(f"kopf_cd_p{int(pid)}") or "[]")
        return [str(x) for x in w if isinstance(x, str)][:KOPF_CD_MAX]
    except (ValueError, TypeError):
        return []


def _naechster_tag(d, heute):
    """Nächstes Datum mit Monat/Tag von d ab heute (29.2. → 28.2. in Nicht-Schaltjahren)."""
    for jahr in (heute.year, heute.year + 1):
        try:
            x = d.replace(year=jahr)
        except ValueError:
            x = d.replace(year=jahr, day=28)
        if x >= heute:
            return x
    return d


def kopf_countdown_angebot(pid):
    """Alles, was Person pid oben anzeigen kann: [{"schluessel", "emoji", "titel", "datum"}] (datum = nächster Termin)."""
    heute = _date.today()
    con = db.verbindung()
    try:
        p = con.execute("SELECT geburtstag FROM personen WHERE id = ?", (int(pid),)).fetchone()
        cds = con.execute("SELECT id, titel, emoji, datum, jaehrlich FROM countdowns WHERE anzeigen = 1 ORDER BY datum").fetchall()
    finally:
        con.close()
    raus = []
    geb = None
    try:
        geb = _date.fromisoformat((p["geburtstag"] or "")[:10]) if p else None
    except ValueError:
        geb = None
    if geb:
        raus.append({"schluessel": "geb", "emoji": "🎂", "titel": "Geburtstag", "datum": _naechster_tag(geb, heute)})
        try:
            d18 = geb.replace(year=geb.year + 18)
        except ValueError:
            d18 = geb.replace(year=geb.year + 18, day=28)
        if d18 >= heute:
            raus.append({"schluessel": "18", "emoji": "🔑", "titel": "18. Geburtstag", "datum": d18})
    for c in cds:
        try:
            d = _date.fromisoformat(c["datum"][:10])
        except ValueError:
            continue
        if c["jaehrlich"]:
            d = _naechster_tag(d, heute)
        if d >= heute:
            raus.append({"schluessel": f"c{c['id']}", "emoji": c["emoji"] or "⏳", "titel": c["titel"], "datum": d})
    return raus


def kopf_countdowns(pid):
    """Die gewählten Countdowns (in der gewählten Reihenfolge) mit fertigem Tage-Text."""
    heute = _date.today()
    angebot = {a["schluessel"]: a for a in kopf_countdown_angebot(pid)}
    raus = []
    for s in _kopf_cd_wahl(pid):
        a = angebot.get(s)
        if not a:
            continue   # Countdown gelöscht/vorbei → einfach weglassen
        n = (a["datum"] - heute).days
        raus.append({**a, "tage": n, "text": "heute" if n == 0 else ("1 Tag" if n == 1 else f"{n} Tage")})
    return raus


def kopf_name(name, mit_countdowns):
    """Doppelnamen: mit Countdowns nur der erste Vorname, sonst der volle Name."""
    return (name or "").split()[0] if mit_countdowns and (name or "").split() else name


A.app.jinja_env.globals.update(kopf_countdowns=kopf_countdowns, kopf_countdown_angebot=kopf_countdown_angebot,
                               kopf_cd_wahl=_kopf_cd_wahl, kopf_name=kopf_name, KOPF_CD_MAX=KOPF_CD_MAX)


@A.app.route("/ich/kopf-countdowns", methods=["POST"])
@login_required
def kopf_countdowns_setzen():
    """Jeder stellt nur SEINE Countdowns ein (max. 3, nur gültige Schlüssel)."""
    from flask import redirect
    gueltig = {a["schluessel"] for a in kopf_countdown_angebot(current_user.id)}
    wahl = [s for s in request.form.getlist("cd") if s in gueltig]
    wahl = list(dict.fromkeys(wahl))[:KOPF_CD_MAX]
    con = db.verbindung()
    if wahl:
        con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)",
                    (f"kopf_cd_p{current_user.id}", _json.dumps(wahl)))
    else:
        con.execute("DELETE FROM einstellungen WHERE schluessel = ?", (f"kopf_cd_p{current_user.id}",))
    con.commit()
    con.close()
    return redirect("/meine-ansicht#kopfCountdowns")


# ----------------------------------------------------------------------------------------------------------------------
# 21.11.2026 (Wunsch von Max): zwei kleine „Zappelmänner“ (die Figuren vom Siegerpodest) rechts unten in der HEUTIGEN
# Tages-Kachel der eigenen Spalte – ca. 7 mm hoch, lassen jeden Tipp durch. Je Person an/aus: zappel_p<ID> = "1".
# ----------------------------------------------------------------------------------------------------------------------
# 21.11.2026 (Wunsch für Lena): zweite Figuren-Art „kampf“ = zwei Strichmänner, die sich (comic-haft) verkloppen –
# rechts unten in der Ecke. Gleicher Schlüssel: "1" = Zappelmänner, "kampf" = Strichmänner, "gif" = eigenes GIF, leer = aus.
# Eigenes GIF (21.11., Wunsch): jeder lädt sein GIF hoch; es wird beim Hochladen auf 48 px Höhe (doppelt so groß wie
# angezeigt, bleibt scharf) verkleinert und als kleines bewegtes WebP gespeichert (fotos/figur_<ID>.webp) – so muss der
# Kiosk nicht ständig ein großes GIF auspacken und klein rechnen. Durchsichtiger Hintergrund bleibt erhalten.
FIGUREN_ARTEN = ("1", "kampf", "wabbel", "gif")   # 24.11.2026: + Knet-Wesen (Wunsch von Max)
FIGUR_HOEHE = 48            # gespeicherte Höhe in Pixeln (angezeigt: 24 px ≈ 7 mm)
FIGUR_MAX_BILDER = 150      # mehr Einzelbilder werden abgeschnitten


def _figur_datei(pid):
    return A.FOTO_DIR / f"figur_{int(pid)}.webp"


def figur_gif_stand(pid):
    """Zeitstempel der eigenen Figur (für ?v=…) oder None, wenn keine hochgeladen ist."""
    try:
        d = _figur_datei(pid)
        return int(d.stat().st_mtime) if d.exists() else None
    except (OSError, TypeError, ValueError):
        return None


def figuren_art(pid):
    try:
        w = A._einst_wert(f"zappel_p{int(pid)}")
    except (TypeError, ValueError):
        return None
    if w == "gif" and not figur_gif_stand(pid):
        return None             # GIF gewählt, aber (noch) keine Datei → nichts zeigen
    return w if w in FIGUREN_ARTEN else None


def zappel_an(pid):
    return figuren_art(pid) == "1"


A.app.jinja_env.globals.update(zappel_an=zappel_an, figuren_art=figuren_art, figur_gif_stand=figur_gif_stand)


@A.app.route("/ich/zappel", methods=["POST"])
@login_required
def zappel_setzen():
    """Jeder wählt nur SEINE Figuren: an=1 (Zappelmänner), an=kampf (Strichmänner), an=gif (eigenes GIF), sonst aus."""
    from flask import redirect
    an = request.form.get("an")
    if an == "gif" and not figur_gif_stand(current_user.id):
        an = None
    _figur_speichern(current_user.id, an)
    return redirect("/meine-ansicht#zappel")


def _figur_speichern(pid, an):
    con = db.verbindung()
    if an in FIGUREN_ARTEN:
        con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)",
                    (f"zappel_p{int(pid)}", an))
    else:
        con.execute("DELETE FROM einstellungen WHERE schluessel = ?", (f"zappel_p{int(pid)}",))
    try:   # Kiosk sofort auffrischen lassen (Einstellungen zählen sonst nicht für den Live-Kanal)
        con.execute("UPDATE test003_live SET zaehler = zaehler + 1 WHERE id = 1")
    except Exception:
        pass
    con.commit()
    con.close()


def _figur_umwandeln(roh):
    """GIF (oder anderes Bild) → kleines bewegtes WebP mit Durchsichtigkeit. Gibt Bytes zurück oder wirft ValueError."""
    import io
    from PIL import Image, ImageSequence
    try:
        bild = Image.open(io.BytesIO(roh))
        bild.load()
    except Exception as e:
        raise ValueError("Das ist kein Bild, das ich lesen kann.") from e
    if bild.width * bild.height > 4000 * 4000:
        raise ValueError("Das Bild ist zu groß.")
    bilder, dauer = [], []
    for i, b in enumerate(ImageSequence.Iterator(bild)):
        if i >= FIGUR_MAX_BILDER:
            break
        b = b.convert("RGBA")
        breite = max(1, round(b.width * FIGUR_HOEHE / b.height))
        breite = min(breite, FIGUR_HOEHE * 3)
        bilder.append(b.resize((breite, FIGUR_HOEHE), Image.LANCZOS))
        dauer.append(max(20, int(b.info.get("duration") or bild.info.get("duration") or 100)))
    if not bilder:
        raise ValueError("Im Bild war nichts drin.")
    aus = io.BytesIO()
    bilder[0].save(aus, format="WEBP", save_all=True, append_images=bilder[1:], duration=dauer, loop=0,
                   quality=85, method=4)
    return aus.getvalue()


@A.app.route("/ich/figur-gif", methods=["POST"])
@login_required
def figur_gif_hochladen():
    """Eigenes GIF hochladen (nur für sich selbst) – wird verkleinert und gleich als Figur eingeschaltet."""
    from flask import flash, redirect
    datei = request.files.get("gif")
    roh = datei.read(8 * 1024 * 1024 + 1) if datei else b""
    if not roh:
        flash("Bitte zuerst ein GIF auswählen.")
    elif len(roh) > 8 * 1024 * 1024:
        flash("Das GIF ist zu groß (höchstens 8 MB).")
    else:
        try:
            klein = _figur_umwandeln(roh)
            A.FOTO_DIR.mkdir(parents=True, exist_ok=True)
            ziel = _figur_datei(current_user.id)
            tmp = ziel.with_suffix(".tmp")
            tmp.write_bytes(klein)
            tmp.replace(ziel)
            _figur_speichern(current_user.id, "gif")
            flash("✅ Deine Figur ist da – sie läuft jetzt in deiner heutigen Kachel.")
        except ValueError as e:
            flash(str(e))
    return redirect("/meine-ansicht#zappel")


@A.app.route("/figur/<int:pid>.webp")
def figur_gif_bild(pid):
    """Die eigene Figur (öffentlich wie die Profilbilder – der Kiosk zeigt sie ohne Anmeldung)."""
    from flask import abort, send_file
    d = _figur_datei(pid)
    if not d.exists():
        abort(404)
    return send_file(d, mimetype="image/webp", max_age=86400 * 30)


# ----------------------------------------------------------------------------------------------------------------------
# 21.11.2026 (Wunsch): Countdowns, die schon oben in einem Personen-Kopf stehen (z. B. „Urlaub im Wohnmobil“), unten nicht doppelt.
# Schalter cd_nur_oben (ohne Eintrag = an). Betrifft nur die Countdown-Kacheln der Wochenansicht, nicht den Schoner.
# ----------------------------------------------------------------------------------------------------------------------
def cd_nur_oben():
    return A._einst_wert("cd_nur_oben") != "0"


def cd_oben_ids():
    """IDs der Countdowns, die irgendeine Person oben im Kopf zeigt – leer, wenn der Schalter aus ist."""
    if not cd_nur_oben():
        return set()
    ids = set()
    try:
        con = db.verbindung()
        pids = [z[0] for z in con.execute("SELECT id FROM personen WHERE coalesce(archiviert, 0) = 0")]
        con.close()
        for pid in pids:
            ids |= {int(s[1:]) for s in _kopf_cd_wahl(pid) if s.startswith("c") and s[1:].isdigit()}
    except Exception:
        return set()
    return ids


A.app.jinja_env.globals.update(cd_nur_oben=cd_nur_oben, cd_oben_ids=cd_oben_ids)


@A.app.route("/countdowns/nur-oben", methods=["POST"])
@login_required
def neu_cd_nur_oben():
    _nur_eltern()
    an = request.form.get("an") == "1"
    con = db.verbindung()
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('cd_nur_oben', ?)", ("1" if an else "0",))
    try:
        con.execute("UPDATE test003_live SET zaehler = zaehler + 1 WHERE id = 1")
    except Exception:
        pass
    con.commit()
    con.close()
    _flash("Countdowns aus den Köpfen stehen jetzt nur noch oben." if an else "Countdowns stehen wieder oben und unten.")
    return _redirect("/countdowns/einstellungen")

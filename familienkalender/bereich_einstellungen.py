"""Bereich einstellungen – aus neu_funktionen.py herausgelöst am 26.11.2026 (Neuordnung).

Wird am Ende von neu_funktionen.py geladen; Importe rechnet werkzeuge/bereich_verschieben.py aus.
"""

# --- Importe aus anderen Teilen (automatisch, werkzeuge/bereich_verschieben.py) ---
import app as A
import db
import re as _re
from flask import abort
from flask import flash as _flash
from flask import redirect as _redirect
from flask import render_template
from flask import request
from flask_login import current_user
from flask_login import login_required
from neu_funktionen import (BEREICHE, MODUL_EIGENE, STICHWORTE, _BEREICH_PFADE, _nur_eltern, _personen, ist_kiosk)  # noqa: E501
from neu_funktionen import modul_an_liste
# --- Ende der automatischen Importe ---
import module_liste as ML  # G1a: eine Quelle für alle Module

@A.app.route("/einstellungen/gaeste")
@login_required
def neu_gaeste_verwalten():
    if not current_user.ist_eltern:
        abort(403)
    return render_template("neu_gaeste.html", personen=_personen())


@A.app.route("/einstellungen/rechte")
@login_required
def neu_rechte():
    if not current_user.ist_eltern:
        abort(403)
    return render_template("neu_rechte.html")



# ---------------------------------------------------------------------------
# 15. Animierte Hintergründe (gleiche Pakete und Einstellungen wie die FamilyOS-App)
# ---------------------------------------------------------------------------

@A.app.route("/hintergruende")
@login_required
def neu_hintergruende():
    return render_template("neu_hintergruende.html", eltern=current_user.ist_eltern, familie=False)


@A.app.route("/hintergruende-familie")
@login_required
def neu_hintergruende_familie():
    """22.11.2026 (Wunsch „Familie getrennt von Für mich“): Hintergrund für alle – eigene Seite unter „Allgemein“."""
    if not current_user.ist_eltern:
        abort(403)
    return render_template("neu_hintergruende.html", eltern=True, familie=True)


@A.app.route("/gestaltung-familie", methods=["GET", "POST"])
@login_required
def gestaltung_familie():
    """22.11.2026: der Familien-Teil der Gestaltung (Leiste, Hintergrund, Kalender-Bild, Geburtstags-Kachel, Darstellung)
    als eigene Seite unter „Allgemein“. Speichern läuft über dieselbe Funktion wie /meine-ansicht."""
    if not current_user.ist_eltern:
        abort(403)
    return A.app.view_functions["meine_ansicht"]()


@A.app.after_request
def _familie_bleibt_familie(antwort):
    """Nach dem Speichern auf /gestaltung-familie dorthin zurück (die gemeinsame Funktion leitet auf /meine-ansicht)."""
    try:
        if request.path == "/gestaltung-familie" and antwort.status_code in (301, 302, 303):
            ort = antwort.headers.get("Location", "")
            pfad = ort.split("://", 1)[-1].split("/", 1)[-1] if "://" in ort else ort.lstrip("/")
            if pfad.split("#")[0].split("?")[0] == "meine-ansicht":
                antwort.headers["Location"] = "/gestaltung-familie" + ("#" + pfad.split("#", 1)[1] if "#" in pfad else "")
    except Exception:
        pass
    return antwort


# ---------------------------------------------------------------------------
# 17. Suche in den Einstellungen (Seiten, Beschreibungen, Stichwörter – Unterpunkte liest die Seite selbst ein)
# ---------------------------------------------------------------------------



def einst_suchindex():
    """Für das Suchfeld im Einstellungs-Fenster: alle sichtbaren Einstellungsseiten mit Text und Stichwörtern."""
    liste = []
    for g in A.einst_bereiche():
        for s in g["seiten"]:
            liste.append({"pfad": s["pfad"], "symbol": s["symbol"], "name": s["name"].replace("­", ""), "bereich": g["name"],   # 01.12.: Trennstellen raus
                          "text": A.EINST_TEXTE.get(s["pfad"], ""), "worte": STICHWORTE.get(s["pfad"], "")})
    return liste


A.app.jinja_env.globals.update(einst_suchindex=einst_suchindex)



# ---------------------------------------------------------------------------
# 22. Hintergrund-Einstellung direkt in der Seite (kein Nachladen -> kein Aufblitzen beim Seitenwechsel)
# ---------------------------------------------------------------------------

def hg_daten():
    """Wie GET /api/v1/hintergrund, aber schon beim Bauen der Seite (Display-Einstellung + eigener Hintergrund)."""
    import json
    import re
    standard = {"an": False, "paket": "weltraum_galaxy", "geschwindigkeit": 1.0, "helligkeit": 1.0, "intensitaet": 1.0,
                "stufe": "mittel", "schleier": 0.0, "pakete_aus": []}
    try:
        gesp = json.loads(A._einst_wert("hintergrund") or "{}")
    except ValueError:
        gesp = {}
    display = {**standard, **{k: v for k, v in gesp.items() if k in standard}}
    pers = None
    if current_user.is_authenticated:
        p = A._einst_wert(f"hintergrund_p{current_user.id}")
        pers = p if p and re.match(r"^[a-z0-9_]{2,40}$", p) else None
    from neu_funktionen import bereich_an
    # G1c (29.11.2026): Modul „Spiele“ aus → keine Spiel-Szenen (welche das sind, weiß hintergrund.js: HG.spielbar)
    return {"display": display, "persoenlich": pers, "spiele_aus": not bereich_an("spiele")}


A.app.jinja_env.globals.update(hg_daten=hg_daten)


def hg_farben():
    """18.11.2026: Farben eines starren Farb-Hintergrunds (farbe_RRGGBB[_RRGGBB]) als (oben, unten) – oder None.
    Damit trägt die Seite die Farben schon beim ersten Bild (kein Umfärben der iPhone-Leisten beim Laden)."""
    import re
    d = hg_daten()
    e = d["display"]
    paket = d["persoenlich"] or (e["paket"] if e["an"] else None)
    if not paket or paket in (e.get("pakete_aus") or []):
        return None
    m = re.match(r"^farbe_([0-9a-f]{6})(?:_([0-9a-f]{6}))?$", paket)
    if not m:
        return None
    return ("#" + m.group(1), "#" + (m.group(2) or m.group(1)))


A.app.jinja_env.globals.update(hg_farben=hg_farben)



# ---------------------------------------------------------------------------
# 24. Alexa & Lautsprecher-Ansagen (Nr. 14 der Liste) – Einstellungen im alten Aussehen.
#     Die Arbeit machen die FamilyOS-Schnittstellen /api/v1/alexa und /api/v1/ansage (nur Verwaltungsrecht).
#     In test003 ist beides zuerst AUS – gesendet wird erst, wenn Papa einschaltet oder „Test“ drückt.
# ---------------------------------------------------------------------------

@A.app.route("/einstellungen/sprache")
@login_required
def neu_sprache():
    if not current_user.ist_eltern:
        abort(403)
    return render_template("neu_sprache.html", personen=_personen())


@A.app.route("/einstellungen/bereiche", methods=["GET", "POST"])
@login_required
def neu_bereiche():
    _nur_eltern()
    if request.method == "POST":
        name = request.form.get("bereich")
        if name in _BEREICH_PFADE:
            an = request.form.get("an") == "1"
            con = db.verbindung()
            con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)",
                        ("bereich_aus_" + name, "0" if an else "1"))
            gleiches = ML.modul(name)["alt_modul"]   # G1a: Kopplung steht in module_liste.py
            if gleiches:   # das gleichnamige alte Modul (FamilyOS) mitschalten
                try:
                    con.execute("UPDATE module SET aktiv = ? WHERE schluessel = ?", (1 if an else 0, gleiches))
                except Exception:
                    pass
            con.commit()
            con.close()
            titel = next(x[2] for x in BEREICHE if x[0] == name)
            A.protokoll("hat einen Bereich " + ("eingeschaltet" if an else "ausgeschaltet"), None, titel)
            _flash(f"{titel}: " + ("eingeschaltet ✅" if an else "ausgeschaltet – für alle unsichtbar."))
        modul = request.form.get("modul")
        if modul in MODUL_EIGENE:   # Module ohne eigenen Bereich (Aufgaben, Fotos, Musik)
            an = request.form.get("an") == "1"
            con = db.verbindung()
            try:
                con.execute("UPDATE module SET aktiv = ? WHERE schluessel = ? AND fest = 0", (1 if an else 0, modul))
                con.commit()
            finally:
                con.close()
            titel = MODUL_EIGENE[modul][1]
            A.protokoll("hat ein Modul " + ("eingeschaltet" if an else "ausgeschaltet"), None, titel)
            _flash(f"{titel}: " + ("eingeschaltet ✅" if an else "ausgeschaltet – für alle unsichtbar."))
        einst = request.form.get("einstellung")
        if einst in ML.einst_schalter():   # G1c: Modul = vorhandener Haupt-Schalter (04.12.2026: Stimme ausgebaut, derzeit keins)
            an = request.form.get("an") == "1"
            con = db.verbindung()
            try:
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)",
                            (ML.einst_schalter()[einst], "1" if an else "0"))
                con.commit()
            finally:
                con.close()
            titel = ML.modul(einst)["titel"]
            A.protokoll("hat ein Modul " + ("eingeschaltet" if an else "ausgeschaltet"), None, titel)
            _flash(f"{titel}: " + ("eingeschaltet ✅" if an else "ausgeschaltet."))
        # 01.12.2026 (Idee #15): die Seite „🎮 Spiele“ nutzt denselben Schalter und kommt dorthin zurück
        return _redirect("/einstellungen/spiele" if request.form.get("zurueck") == "/einstellungen/spiele" else "/einstellungen/bereiche")
    return render_template("neu_bereiche.html", bereiche=modul_karten())


def modul_karten():
    """G1b (29.11.2026): Karten der Modul-Seite in der Reihenfolge von module_liste.MODULE. Ist ein Modul an, hängen
    seine Einstellungsseiten als Links dran – Nummer, Symbol und Name genau wie im ⚙️-Menü (menue.einst_bereiche)."""
    import menue
    from neu_funktionen import bereich_an_roh
    an = modul_an_liste()
    im_menue = {s["pfad"]: s for g in menue.einst_bereiche() for s in g["seiten"]}
    karten = []
    for m in ML.MODULE:
        k = {"art": m["schalter"], "name": m["schluessel"], "symbol": m["symbol"], "titel": m["titel"], "text": m["text"],
             "an": an[m["schluessel"]], "hinweis": "",
             "links": [im_menue[p] for p in m["einstellungen"] if p in im_menue] if an[m["schluessel"]] else []}
        noetig = m.get("braucht")
        if noetig and not an.get(noetig, True):
            # 29.11.2026: z. B. Punkte aus ⇒ Belohnungen rechnerisch aus. Der Schalter zeigt den eigenen (gespeicherten) Stand.
            k["an"] = bereich_an_roh(m["schluessel"])
            k["hinweis"] = f"(aus, weil {ML.modul(noetig)['titel']} aus)"
        karten.append(k)
    return karten


def kind_termine_eigene():
    try:
        if not current_user.is_authenticated or current_user.ist_eltern:
            return False
        from familyos import regeln
        con = db.verbindung()
        try:
            p = con.execute("SELECT * FROM personen WHERE id = ?", (current_user.id,)).fetchone()
            return bool(p) and regeln.darf(con, p, "termine_eigene_anlegen")
        finally:
            con.close()
    except Exception:
        return False


def podest_mit_eltern():
    return A._einst_wert("podest_eltern") == "1"


A.kind_termine_eigene = kind_termine_eigene
A.podest_mit_eltern = podest_mit_eltern
A.app.jinja_env.globals.update(kind_termine_eigene=kind_termine_eigene, podest_mit_eltern=podest_mit_eltern)


@A.app.route("/einstellungen/podest-eltern", methods=["POST"])
@login_required
def neu_podest_eltern():
    _nur_eltern()
    an = request.form.get("an") == "1"
    con = db.verbindung()
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('podest_eltern', ?)", ("1" if an else "0",))
    con.commit()
    con.close()
    _flash("Eltern stehen jetzt mit auf dem Podest. 🏆" if an else "Das Podest zeigt wieder nur die Kinder.")
    return _redirect("/einstellungen/bereiche")




# ---------------------------------------------------------------------------
# 18.11.2026 (Wunsch): deutlich machen, für wen eine Wochenansicht-Einstellung gilt. Eigene Werte (… _p<ID>)
# gehen vor dem Familien-Standard – sonst wirkt eine Änderung unter „Kalender & Termine → Wochenansicht“ bei einem
# selbst scheinbar nicht.
# ---------------------------------------------------------------------------
EIGENE_WOCHE = [("tag_hoehe", "Höhe der Tageskacheln"), ("tag_inhalt", "Inhalt der Tage"), ("zl_an", "Zeitleiste an/aus"),
                ("zl_von", "Zeitleiste von"), ("zl_bis", "Zeitleiste bis"), ("zl_px", "Zeitleiste Platz pro Stunde"),
                ("heute_farbe", "Farbe für „heute“"), ("tag_farbe", "Farbe der übrigen Tage")]
_HOEHE_TEXT = {"0": "Angepasst", "160": "Klein", "220": "Mittel", "280": "Groß", "340": "Sehr groß", "420": "Riesig"}


def eigene_wochenwerte():
    """Eigene Werte der angemeldeten Person für die Wochenansicht: [(Name, Wert-Text)]."""
    if not current_user.is_authenticated:
        return []
    con = db.verbindung()
    try:
        aus = []
        for k, name in EIGENE_WOCHE:
            z = con.execute("SELECT wert FROM einstellungen WHERE schluessel = ?", (f"{k}_p{current_user.id}",)).fetchone()
            if z is None or z["wert"] in (None, ""):
                continue
            w = z["wert"]
            if k == "tag_hoehe":
                w = _HOEHE_TEXT.get(w, w)
            elif k == "zl_an":
                w = "an" if w == "1" else "aus"
            elif k == "tag_inhalt":
                w = "aufgeklappt" if w == "auf" else "zugeklappt"
            elif k in ("zl_von", "zl_bis"):
                w = f"{int(w):02d}:00" if w.isdigit() else w
            aus.append((name, w))
        return aus
    finally:
        con.close()


A.app.jinja_env.globals.update(eigene_wochenwerte=eigene_wochenwerte)


@A.app.route("/meine-ansicht/familien-standard", methods=["POST"])
@login_required
def eigene_wochenwerte_loeschen():
    """Eigene Wochenansicht-Werte löschen – danach gilt auch für mich der Familien-Standard."""
    from flask import redirect
    con = db.verbindung()
    for k, _ in EIGENE_WOCHE:
        con.execute("DELETE FROM einstellungen WHERE schluessel = ?", (f"{k}_p{current_user.id}",))
    con.commit(); con.close()
    ziel = request.form.get("zurueck", "")
    return redirect("/einstellungen/woche" if ziel == "woche" else "/meine-ansicht")



def einst_reiter_name():
    """18.11.2026: Überschrift des persönlichen Reiters, z. B. „Papas Einstellungen“ / „Max’ Einstellungen“."""
    try:
        n = (current_user.name or "").strip()
    except Exception:
        n = ""
    if not n:
        return "Meine Einstellungen"
    return f"{n}’ Einstellungen" if n[-1].lower() in "sxzß" else f"{n}s Einstellungen"


A.app.jinja_env.globals.update(einst_reiter_name=einst_reiter_name)



# 18.11.2026 (Wunsch): Schalter „Hintergrund im Browser bewegt“ – je Person. Im Browser (PC/iPhone) ist sonst alles ruhig
# und der Hintergrund ein stehendes Bild; mit dem Schalter läuft nur der Hintergrund (z. B. Zeichenregen) wieder.
def hg_bewegt():
    try:
        return current_user.is_authenticated and A._einst_wert(f"hg_bewegt_p{current_user.id}") == "1"
    except Exception:
        return False


A.app.jinja_env.globals.update(hg_bewegt=hg_bewegt)


@A.app.route("/ich/hg-bewegt", methods=["POST"])
@login_required
def hg_bewegt_setzen():
    from flask import redirect
    an = request.form.get("an") == "1"
    con = db.verbindung()
    if an:
        con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, '1')", (f"hg_bewegt_p{current_user.id}",))
    else:
        con.execute("DELETE FROM einstellungen WHERE schluessel = ?", (f"hg_bewegt_p{current_user.id}",))
    con.commit(); con.close()
    return redirect("/hintergruende")
EIGENE_WOCHE[:] = [e for e in EIGENE_WOCHE if e[0] not in ("tag_hoehe", "zl_an", "zl_von", "zl_bis", "zl_px")]



# ---------------------------------------------------------------------------
# 20.11.2026 (Wunsch „minimalistische Ausgabe für den Browser“): im Browser (nicht Kiosk, nicht Handy-Ansicht) standardmäßig
# „schlicht“ – nur der Kalender, ohne bewegten Hintergrund und Karten unten. Je Person umstellbar (Gestaltung).
# ---------------------------------------------------------------------------
def browser_ansicht():
    try:
        if current_user.is_authenticated and A._einst_wert(f"browser_ansicht_p{current_user.id}") == "voll":
            return "voll"
    except Exception:
        pass
    return "schlicht"


def browser_schlicht():
    """20.11.2026 (Wunsch „im Browser muss alles sehr schnell sein“): außerhalb des Kiosks IMMER schnell – keine
    Animationen, kein Hintergrund-Programm, schwarzer Hintergrund (die frühere Wahl „wie am Kiosk“ entfällt).
    Die Handy-Ansicht (/handy) hat ihr eigenes, ohnehin schnelles Design."""
    try:
        return not ist_kiosk() and not request.path.startswith("/handy")
    except Exception:
        return False


A.app.jinja_env.globals.update(browser_ansicht=browser_ansicht, browser_schlicht=browser_schlicht)


@A.app.route("/ich/browser-ansicht", methods=["POST"])
@login_required
def browser_ansicht_setzen():
    from flask import redirect
    w = request.form.get("wert")
    con = db.verbindung()
    if w == "voll":
        con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, 'voll')", (f"browser_ansicht_p{current_user.id}",))
    else:
        con.execute("DELETE FROM einstellungen WHERE schluessel = ?", (f"browser_ansicht_p{current_user.id}",))
    con.commit()
    return redirect("/meine-ansicht")


# ----------------------------------------------------------------------------------------------------------------------
# 20.11.2026 (Wunsch): Am KIOSK (mit animiertem Hintergrund) können die Eltern die Tageskästen durchsichtig schalten –
# alle Spalten gemeinsam, an oder aus. Durchsichtig = 20 % Deckkraft + leicht graue Umrandung (Tage bleiben erkennbar).
# Im Browser nie (dort schwarz + volle Farbe, siehe browser_schlicht).
# ----------------------------------------------------------------------------------------------------------------------
def kiosk_durchsichtig_an():
    try:
        return A._einst_wert("kiosk_durchsichtig") == "1"
    except Exception:
        return False


def kiosk_durchsichtig():
    """Für woche.html: True nur am Kiosk und wenn die Eltern es eingeschaltet haben."""
    return ist_kiosk() and kiosk_durchsichtig_an()


A.app.jinja_env.globals.update(kiosk_durchsichtig=kiosk_durchsichtig, kiosk_durchsichtig_an=kiosk_durchsichtig_an)


@A.app.route("/einstellungen/kiosk-durchsichtig", methods=["POST"])
@login_required
def kiosk_durchsichtig_setzen():
    from flask import redirect
    _nur_eltern()
    con = db.verbindung()
    if request.form.get("wert") == "an":
        con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('kiosk_durchsichtig', '1')")
    else:
        con.execute("DELETE FROM einstellungen WHERE schluessel = 'kiosk_durchsichtig'")
    con.commit()
    con.close()
    return redirect("/einstellungen/woche#kioskDurchsichtig")


# ----------------------------------------------------------------------------------------------------------------------
# 20.11.2026 (Wunsch „Einstellungen aufräumen“): neue Seite „Bedienung“ unter „Für mich“; Nachtmodus jetzt bei
# „Bildschirm & Fotos“, Wetter-Ort bei „Kalender & Termine“. Die Formulare speichern weiter über /meine-ansicht und
# geben mit „zurueck“ an, wohin es danach geht (nur eigene Pfade).
# ----------------------------------------------------------------------------------------------------------------------
@A.app.route("/ich/bedienung")
@login_required
def ich_bedienung():
    return render_template("ich_bedienung.html")


@A.app.after_request
def _zurueck_nach_speichern(antwort):
    try:
        if request.method == "POST" and request.path == "/meine-ansicht" and antwort.status_code in (302, 303):
            z = request.form.get("zurueck", "")
            if z.startswith("/") and not z.startswith("//") and "\\" not in z:
                antwort.headers["Location"] = z
    except Exception:
        pass
    return antwort


# 23.11.2026: „Welcher Hintergrund im Schoner?“ in der Gestaltung (gleiches Formular wie die Schoner-Quellen)
def schoner_hg_paket():
    return A._einst_wert("schoner_hg_paket") or ""


A.app.jinja_env.globals.update(schoner_hg_paket=schoner_hg_paket)


@A.app.before_request
def _schoner_hg_paket_speichern():
    try:
        if (request.method == "POST" and request.path in ("/meine-ansicht", "/gestaltung-familie")
                and request.form.get("schoner_quellen_formular") and current_user.is_authenticated and current_user.ist_eltern
                and "schoner_hg_paket" in request.form):
            p = request.form.get("schoner_hg_paket", "")
            if p and not _re.fullmatch(r"[a-z0-9_]{2,40}", p):
                return None
            con = db.verbindung()
            con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('schoner_hg_paket', ?)", (p,))
            con.commit()
            con.close()
            if p and "hg" not in request.form.getlist("schoner_quelle"):   # bestimmter Hintergrund → „hg“ mit anhaken
                from flask import g
                g.schoner_hg_dazu = True
    except Exception:
        pass
    return None


@A.app.after_request
def _schoner_hg_dazu(antwort):
    """Nach dem Speichern der Schoner-Quellen „hg“ ergänzen, wenn ein bestimmter Hintergrund gewählt wurde."""
    try:
        from flask import g
        if getattr(g, "schoner_hg_dazu", False):
            q = [x for x in (A._einst_wert("schoner_quellen") or "").split(",") if x]
            if "hg" not in q:
                con = db.verbindung()
                con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('schoner_quellen', ?)", (",".join(q + ["hg"]),))
                con.commit()
                con.close()
    except Exception:
        pass
    return antwort

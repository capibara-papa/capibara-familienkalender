"""Bereich Spiele (26.11.2026, Wunsch „bei den Spielen wäre ein Score cool – Papa, Lena, Max, Mama“).

Die Spiele laufen im Bildschirmschoner (static/hintergrund.js, versteckter 🎮-Knopf in woche.html). Vor dem Spielen tippt man
auf sein Gesicht; am Ende (Zeit um, ✖, Game Over) schickt der Wandbildschirm die Punkte hierher und zeigt die Bestenliste.
Nur der Wandbildschirm selbst (localhost) oder angemeldete Personen dürfen Punkte eintragen.
"""

# --- Importe aus anderen Teilen (automatisch, werkzeuge/bereich_verschieben.py) ---
import app as A
import db
from flask import request
from flask_login import current_user
from neu_funktionen import (ist_kiosk)  # noqa: E501
# --- Ende der automatischen Importe ---

from flask import jsonify


def _spiele_tabelle(con):
    con.execute("CREATE TABLE IF NOT EXISTS spiel_punkte (id INTEGER PRIMARY KEY AUTOINCREMENT, spiel TEXT NOT NULL, "
                "person_id INTEGER NOT NULL, punkte INTEGER NOT NULL, zeit TEXT NOT NULL DEFAULT (datetime('now','localtime')))")
    con.execute("CREATE INDEX IF NOT EXISTS spiel_punkte_spiel ON spiel_punkte (spiel, punkte DESC)")
    # 01.12.2026 (Papa: „dass die unter erkaufter Zeit eine andere Liste geführt werden“): extra=1 = mit gekaufter Spielzeit
    if "extra" not in [r[1] for r in con.execute("PRAGMA table_info(spiel_punkte)")]:
        con.execute("ALTER TABLE spiel_punkte ADD COLUMN extra INTEGER NOT NULL DEFAULT 0")


def _spiele_erlaubt():
    return ist_kiosk() or current_user.is_authenticated


def bestenliste(con, spiel, anzahl=5, extra=False):
    """Beste Ergebnisse eines Spiels – je Person nur ihr bestes, damit nicht einer die ganze Liste füllt.
    extra=True: die eigene Liste für Spiele mit gekaufter Extra-Zeit (01.12.2026)."""
    _spiele_tabelle(con)
    bilder = {r["id"]: (f"/bild/{r['id']}?v={r['bild']}" if r["bild"] else "") for r in con.execute("SELECT id, bild FROM personen")}
    z = con.execute("SELECT p.id, p.name, MAX(s.punkte) AS punkte, MIN(s.zeit) AS zeit FROM spiel_punkte s JOIN personen p ON p.id = s.person_id "
                    "WHERE s.spiel = ? AND s.extra = ? GROUP BY p.id ORDER BY punkte DESC, zeit LIMIT ?", (spiel, 1 if extra else 0, anzahl)).fetchall()
    return [{"id": r["id"], "name": r["name"], "punkte": r["punkte"], "bild": bilder.get(r["id"], "")} for r in z]


@A.app.route("/spiele/personen.json")
def spiele_personen():
    if not _spiele_erlaubt():
        return jsonify({"ok": False}), 403
    con = db.verbindung()
    try:
        z = con.execute("SELECT id, name, bild, emoji FROM personen WHERE coalesce(archiviert, 0) = 0 ORDER BY CASE rolle WHEN 'eltern' THEN 0 ELSE 1 END, id").fetchall()
        return jsonify({"ok": True, "personen": [{"id": r["id"], "name": r["name"], "emoji": r["emoji"] or "🙂",
                                                  "bild": f"/bild/{r['id']}?v={r['bild']}" if r["bild"] else ""} for r in z]})
    finally:
        con.close()


@A.app.route("/spiele/punkte", methods=["POST"])
def spiele_punkte():
    """{spiel, person_id, punkte} → speichern (ab 1 Punkt) und die Bestenliste zurückgeben; „rekord“ = neuer Bestwert des Spiels."""
    if not _spiele_erlaubt():
        return jsonify({"ok": False}), 403
    d = request.get_json(silent=True) or {}
    spiel = str(d.get("spiel") or "")[:40]
    try:
        pid, punkte = int(d.get("person_id") or 0), max(0, min(10_000_000, int(d.get("punkte") or 0)))
    except (TypeError, ValueError):
        return jsonify({"ok": False}), 400
    if not spiel.startswith(("spiel_", "retro_")):
        return jsonify({"ok": False}), 400
    extra = bool(d.get("extra"))
    con = db.verbindung()
    try:
        _spiele_tabelle(con)
        if not con.execute("SELECT 1 FROM personen WHERE id = ?", (pid,)).fetchone():
            return jsonify({"ok": False}), 400
        alt = con.execute("SELECT MAX(punkte) FROM spiel_punkte WHERE spiel = ? AND extra = ?", (spiel, 1 if extra else 0)).fetchone()[0] or 0
        if punkte > 0:
            con.execute("INSERT INTO spiel_punkte (spiel, person_id, punkte, extra) VALUES (?, ?, ?, ?)", (spiel, pid, punkte, 1 if extra else 0))
            con.commit()
        return jsonify({"ok": True, "punkte": punkte, "extra": extra, "rekord": punkte > 0 and punkte > alt,
                        "liste": bestenliste(con, spiel, extra=extra)})
    finally:
        con.close()


# ----------------------------------------------------------------------------------------------------------------------
# 01.12.2026 (Papa: „Punkte einsetzbar, um länger spielen zu können – mit den eigenen Punkten, die z. B. Lena sich erarbeitet
# hat; Familienpunkte gehen nicht dafür drauf“). Gate 1: Minus-Buchung art='spielzeit' – Team-Ziel, Stufen/Erfolge und
# Podest zählen nur Plus-Buchungen bzw. andere Arten, bleiben also unberührt; nur das eigene Konto sinkt.
# Schutz: Tageslimit je Person, Sperre (BEGIN IMMEDIATE) VOR dem Lesen des Stands, reservierte Beloni-Punkte (punkte_frei)
# zählen nicht mit, zwei Käufe derselben Person innerhalb von 10 s werden abgelehnt (Doppeltipp/zwei Server-Teile).
# ----------------------------------------------------------------------------------------------------------------------
ZEIT_MINUTEN = 5
ZEIT_KOSTEN_WAHL = (1, 2, 5, 10, 20, 30)   # 01.12.2026 Papa: „1 Punkt für 5 Min“ (Standard 1)
ZEIT_KOSTEN_STANDARD = 1
ZEIT_LIMIT_TAG = 3


def zeitkauf_einst():
    """{an, kosten, minuten, limit} – an nur, wenn Schalter an UND Punkte-Modul an UND Spiele-Modul an."""
    import neu_funktionen as N
    try:
        kosten = int(A._einst_wert("spielzeit_kosten") or ZEIT_KOSTEN_STANDARD)
    except ValueError:
        kosten = ZEIT_KOSTEN_STANDARD
    schalter = (A._einst_wert("spielzeit_kaufen_an") or "1") == "1"
    an = schalter and A.punkte_an() and N.bereich_an("spiele")
    return {"an": bool(an), "schalter": schalter, "kosten": kosten if kosten in ZEIT_KOSTEN_WAHL else ZEIT_KOSTEN_STANDARD, "minuten": ZEIT_MINUTEN, "limit": ZEIT_LIMIT_TAG}


def _darf_fuer(pid):
    """Gate 2: Am Wandbildschirm darf jedes Gesicht spielen; am Handy darf ein Kind nur SEINE eigenen ⭐ ausgeben."""
    if ist_kiosk() or not current_user.is_authenticated:
        return True
    return current_user.ist_eltern or int(current_user.id) == int(pid)


def _person_aktiv(con, pid):
    return bool(pid) and bool(con.execute("SELECT 1 FROM personen WHERE id = ? AND coalesce(archiviert, 0) = 0", (pid,)).fetchone())


def _heute_gekauft(con, pid):
    return con.execute("SELECT count(*) FROM punkte_buchungen WHERE person_id = ? AND art = 'spielzeit' AND punkte < 0 "
                       "AND substr(zeit, 1, 10) = date('now', 'localtime')", (pid,)).fetchone()[0]


# 01.12.2026 (Papa: „links für alle Spiele einen senkrechten Streifen – ablaufende Zeit, Leben, Punkte, der spielende Spieler
# mit Bild, auch seine eingelösten Punkte und Rang“): Daten für die Leiste – Bestwerte aller (für den Rang, live im Browser
# gerechnet), eigenes Konto (frei verfügbare ⭐) und heute für Spielzeit eingelöste ⭐.
@A.app.route("/spiele/leiste.json")
def spiele_leiste():
    if not _spiele_erlaubt():
        return jsonify({"ok": False}), 403
    spiel = str(request.args.get("spiel") or "")[:40]
    if not spiel.startswith(("spiel_", "retro_")):
        return jsonify({"ok": False}), 400
    try:
        pid = int(request.args.get("person_id") or 0)
    except ValueError:
        pid = 0
    con = db.verbindung()
    try:
        kurz = lambda liste: [{"id": z["id"], "name": z["name"].split(" ")[0], "punkte": z["punkte"]} for z in liste]   # noqa: E731
        aus = {"ok": True, "liste": kurz(bestenliste(con, spiel, 50)), "liste_extra": kurz(bestenliste(con, spiel, 50, extra=True)),
               "konto": None, "eingeloest": 0, "eingeloest_min": 0}
        if pid and _person_aktiv(con, pid) and _darf_fuer(pid) and A.punkte_an():
            n = _heute_gekauft(con, pid)
            weg = con.execute("SELECT COALESCE(-SUM(punkte), 0) FROM punkte_buchungen WHERE person_id = ? AND art = 'spielzeit' AND punkte < 0 "
                              "AND substr(zeit, 1, 10) = date('now', 'localtime')", (pid,)).fetchone()[0]
            aus.update(konto=A.punkte_frei(con, pid), eingeloest=int(weg or 0), eingeloest_min=n * ZEIT_MINUTEN)
        return jsonify(aus)
    finally:
        con.close()


@A.app.route("/spiele/konto.json")
def spiele_konto():
    """Für den Knopf „⭐ → ⏱ +5 Min“: Einstellung + frei verfügbare Punkte und heutige Käufe der Person."""
    if not _spiele_erlaubt():
        return jsonify({"ok": False}), 403
    e = zeitkauf_einst()
    try:
        pid = int(request.args.get("person_id") or 0)
    except ValueError:
        pid = 0
    con = db.verbindung()
    try:
        if not _person_aktiv(con, pid) or not _darf_fuer(pid):
            return jsonify(dict(e, ok=True, an=False))
        return jsonify(dict(e, ok=True, punkte=A.punkte_frei(con, pid), heute=_heute_gekauft(con, pid)))
    finally:
        con.close()


@A.app.route("/spiele/verlaengern", methods=["POST"])
def spiele_verlaengern():
    """{person_id, spiel} → bucht −kosten (art 'spielzeit') und gibt {ok, minuten, punkte} zurück – oder {ok: false, grund}."""
    if not _spiele_erlaubt():
        return jsonify({"ok": False}), 403
    e = zeitkauf_einst()
    if not e["an"]:
        return jsonify({"ok": False, "grund": "Spielzeit kaufen ist ausgeschaltet."})
    d = request.get_json(silent=True) or {}
    try:
        pid = int(d.get("person_id") or 0)
    except (TypeError, ValueError):
        return jsonify({"ok": False}), 400
    spiel = str(d.get("spiel") or "")[:40]
    if not spiel.startswith(("spiel_", "retro_")):
        spiel = ""
    if pid and not _darf_fuer(pid):
        return jsonify({"ok": False}), 403
    con = db.verbindung()
    try:
        if not _person_aktiv(con, pid):
            return jsonify({"ok": False}), 400
        A.sperre(con)   # Gate 1 (A2): erst sperren, dann lesen – sonst lesen zwei Server-Teile denselben alten Stand
        if con.execute("SELECT 1 FROM punkte_buchungen WHERE person_id = ? AND art = 'spielzeit' "
                       "AND zeit >= datetime('now', 'localtime', '-10 seconds')", (pid,)).fetchone():
            con.rollback()
            return jsonify({"ok": False, "grund": "Schon gekauft – einen Moment."})
        if _heute_gekauft(con, pid) >= e["limit"]:
            con.rollback()
            return jsonify({"ok": False, "grund": f"Heute schon {e['limit']}× verlängert – morgen wieder!"})
        frei = A.punkte_frei(con, pid)
        if frei < e["kosten"]:
            con.rollback()
            return jsonify({"ok": False, "grund": f"Dafür fehlen noch {e['kosten'] - frei} ⭐.", "punkte": frei})
        echt = A.punkte_bewegen(con, pid, -e["kosten"], f"🎮 Spielzeit +{e['minuten']} Min" + (f" ({spiel})" if spiel else ""),
                                "spielzeit")
        if echt != -e["kosten"]:   # Gate 1 (A2): nur ganz oder gar nicht
            con.rollback()
            return jsonify({"ok": False, "grund": "Buchung ging nicht."})
        con.commit()
        return jsonify({"ok": True, "minuten": e["minuten"], "punkte": A.punkte_frei(con, pid), "heute": _heute_gekauft(con, pid)})
    finally:
        con.close()


@A.app.route("/spiele/zeitkauf", methods=["POST"])
def spiele_zeitkauf_einstellen():
    """Eltern: an/aus und Preis (Karte auf der Seite „Punkte & Belohnungen“)."""
    from flask import abort, flash, redirect
    if not current_user.is_authenticated or not current_user.ist_eltern:
        abort(403)
    try:
        k = int(request.form.get("kosten") or ZEIT_KOSTEN_STANDARD)
    except ValueError:
        k = ZEIT_KOSTEN_STANDARD
    con = db.verbindung()
    try:
        for s, w in (("spielzeit_kaufen_an", "1" if request.form.get("an") else "0"), ("spielzeit_kosten", str(k if k in ZEIT_KOSTEN_WAHL else ZEIT_KOSTEN_STANDARD))):
            con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", (s, w))
        con.commit()
    finally:
        con.close()
    flash("🎮 Spielzeit-Einstellung gespeichert.")
    return redirect("/punkte")


A.app.jinja_env.globals.update(zeitkauf_einst=zeitkauf_einst, ZEIT_KOSTEN_WAHL=ZEIT_KOSTEN_WAHL)


# ----------------------------------------------------------------------------------------------------------------------
# 01.12.2026 (Idee #15, Papa: „in den Einstellungen Spiele allgemein und einzeln abschaltbar machen“). Gate 1:
#  - Hauptschalter = vorhandener Modul-Schalter (/einstellungen/bereiche, bereich=spiele, mit Rücksprung hierher)
#  - einzelne Spiele = vorhandenes „pakete_aus“ im Hintergrund-JSON, gespeichert über PUT /api/v1/hintergrund
#    (Rechteprüfung + Protokoll); die Liste baut der Browser aus HG.PAKETE/HG.spielbar (dieselbe Quelle wie der Schoner)
#  - Pfad bewusst NICHT unter /spiele (das Modul „Spiele aus“ blendet /spiele… aus – man käme nicht mehr zurück)
# ----------------------------------------------------------------------------------------------------------------------
@A.app.route("/einstellungen/spiele")
def neu_spiele_einstellungen():
    from flask import abort, redirect, render_template
    import neu_funktionen as N
    if not current_user.is_authenticated:
        return redirect("/login")
    if not current_user.ist_eltern:
        abort(403)
    return render_template("neu_spiele_einst.html", spiele_an=N.bereich_an_roh("spiele"), sz=N.spielfenster())


@A.app.route("/spielfenster.json")
def neu_spielfenster_json():
    """03.12.2026: für den Wächter am Wandbildschirm (69_spielfenster.js) – nur „erlaubt ja/nein“, nichts Persönliches.
    Pfad bewusst nicht unter /spiele (der wäre bei „Spiele aus“ gesperrt)."""
    import neu_funktionen as N
    return jsonify({"erlaubt": N.bereich_an("spiele")})


@A.app.route("/einstellungen/spielfenster", methods=["POST"])
def neu_spielfenster_setzen():
    """03.12.2026 (Papa: „ab 18:30 keine Spiele mehr … variabel einstellbar … die Spiele für heute“): nur Eltern."""
    from datetime import datetime
    from zoneinfo import ZoneInfo
    from flask import abort, flash, redirect
    import neu_funktionen as N
    if not current_user.is_authenticated:
        return redirect("/login")
    if not current_user.ist_eltern:
        abort(403)
    def _heute():
        return datetime.now(ZoneInfo("Europe/Berlin")).date().isoformat()
    aktion = request.form.get("aktion", "speichern")
    con = db.verbindung()
    try:
        if aktion == "heute_aus":
            con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('spiele_fenster_heute_aus', ?)",
                        (_heute(),))
            flash("⛔ Für heute keine Spiele mehr – ab morgen wieder wie eingestellt.")
        elif aktion == "heute_wieder":
            con.execute("DELETE FROM einstellungen WHERE schluessel = 'spiele_fenster_heute_aus'")
            flash("▶️ Spiele heute wieder erlaubt (im Spielfenster).")
        else:
            roh_bis, roh_von = (request.form.get("bis") or "").strip(), (request.form.get("von") or "").strip()
            bis, von = N._hhmm(roh_bis), N._hhmm(roh_von)
            if (roh_bis and not bis) or (roh_von and not von):
                flash("⚠️ Bitte die Uhrzeit als HH:MM eingeben, z. B. 18:30.")
                return redirect("/einstellungen/spiele")
            for k, v in (("spiele_fenster_bis", bis), ("spiele_fenster_von", von)):
                if v:
                    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", (k, v))
                else:
                    con.execute("DELETE FROM einstellungen WHERE schluessel = ?", (k,))
            flash(f"🕡 Spielfenster: Spiele bis {bis} Uhr, wieder ab {von or '06:00'} Uhr." if bis else "🕡 Keine Abend-Sperre für Spiele.")
        con.execute("UPDATE test003_live SET zaehler = zaehler + 1 WHERE id = 1")   # Wandbildschirm gleich auffrischen
        con.commit()
    finally:
        con.close()
    return redirect("/einstellungen/spiele")


A.EINST_TEXTE["/einstellungen/spiele"] = "🎮 Spiele im Bildschirmschoner: alle an/aus und jedes Spiel einzeln ab- oder anwählen."
N_STICH = "spielfenster uhrzeit abends 18:30 sperre heute spiele spiel games abschalten ausschalten einzeln bildschirmschoner schoner bowling snake tetris klötzchen keks igel leuchtbikes controller"
try:
    from neu_funktionen import STICHWORTE as _ST
    _ST["/einstellungen/spiele"] = N_STICH
except Exception:
    pass

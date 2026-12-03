"""
bereich_stimmen_test.py – 🎙 Stimmen-Testlabor unter System & Wartung (27.11.2026, Papa: „Stellschrauben … eine Seite zum
Testen unter System → Stimmen“). Nur Mama und Papa.

ZWEI TEILE:
  ⚡ Sofort-Stimme   – Piper rechnet direkt auf dem Kalender-Rechner (jeder beliebige Satz in ~1 s). Regler: Grundstimme/Sprecher,
                       Tempo, Lebendigkeit, Sprechrhythmus, Satzpause, Tonhöhe, Tiefen, Höhen, Hall. Zeigt die Rechenzeit.
                       „Speichern als Ersatz“ → spricht für diese Stimme NUR, solange die Grafikkarte einen Satz noch nicht hat.
  🎮 Grafikkarten-Stimme – fertige Sätze aus der Bibliothek nachträglich verstellen: Tempo und Tonhöhe getrennt (rubberband),
                       Tiefen, Höhen, Raum-Stärke. „Speichern“ → die Stimme klingt überall so.
Die Klang-Bausteine stehen in bereich_sprache.py (SOFORT_REGLER, GROSS_REGLER, sofort_daten, _hq_ausgabe).
"""
import json as _json
import os as _os
import re as _re
import tempfile as _tempfile
import time as _time

import app as A
import bereich_sprache as SP
from flask import abort, jsonify, render_template, request, send_file
from flask_login import current_user, login_required
from neu_funktionen import STICHWORTE

PFAD = "/system/stimmen"
VORLESE_TEXT = ("Hallo, hier spricht der Familienkalender. Heute ist ein schöner Tag. Um vier Uhr ist Handball, und danach "
                "gibt es Abendessen. Vergiss deine Hausaufgaben nicht! Mathe, Deutsch und Englisch. Ich wünsche euch allen "
                "einen guten Abend und eine gute Nacht.")


def _nur_eltern():
    if not current_user.ist_eltern:
        abort(403)


def _stimme(d):
    k = str((d or {}).get("stimme") or "")
    if k not in SP.STIMMEN:
        abort(404)
    return k


@A.app.route(PFAD)
@login_required
def stimmen_test_seite():
    _nur_eltern()
    stimmen = {k: {"name": s["name"], "emoji": s.get("emoji", ""), "probe": SP.text_probe(k), "raum": SP.raum_an(k),
                   "sofort": SP.sofort_einstellung(k), "gross": SP.gross_einstellung(k),
                   "eigen": bool(SP._einst("sprache_eigen_" + k, ""))} for k, s in SP.STIMMEN.items()}
    return render_template("neu_stimmen_test.html", stimmen=stimmen, modelle=SP.labor_modelle(),
                           sofort_regler=SP.SOFORT_REGLER, gross_regler=SP.GROSS_REGLER, pocket_regler=SP.POCKET_REGLER,
                           pocket_stimmen=SP.POCKET_STIMMEN, animationen=SP.ANIMATIONEN, charaktere=SP.CHARAKTERE,
                           eigene=SP.eigene_liste(), pocket_an=SP.pocket_bereit(), vorlese_text=VORLESE_TEXT)


@A.app.route(PFAD + "/saetze/<k>")
@login_required
def stimmen_test_saetze(k):
    _nur_eltern()
    if k not in SP.STIMMEN:
        abort(404)
    return jsonify({"saetze": SP.bibliothek_saetze(k)})


def _antwort(stimme, name, sekunden, text):
    return jsonify({"stimme": stimme, "anim": SP.STIMMEN[stimme].get("anim", stimme), "sekunden": round(sekunden, 2),
                    "teile": [{"url": "/sprache/datei/" + name, "text": text}], "laut": int(SP._einst("sprache_laut", "85") or 85)})


@A.app.route(PFAD + "/sofort", methods=["POST"])
@login_required
def stimmen_test_sofort():
    """Piper-Satz mit den Reglern erzeugen und die Rechenzeit messen."""
    _nur_eltern()
    d = request.get_json(silent=True) or {}
    k = _stimme(d)
    text = " ".join(str(d.get("text") or "").split())[:300] or "Hallo, so klinge ich."
    t0 = _time.monotonic()
    name = SP.erzeugen(text, "labor", SP.sofort_daten(d.get("p") or {}))
    if not name:
        return jsonify({"fehler": "Das hat nicht geklappt – bitte eine andere Einstellung probieren."}), 500
    return _antwort(k, name, _time.monotonic() - t0, text)


@A.app.route(PFAD + "/gross", methods=["POST"])
@login_required
def stimmen_test_gross():
    """Fertigen Grafikkarten-Satz mit den Reglern verstellen (oder unverändert zum Vergleich)."""
    _nur_eltern()
    d = request.get_json(silent=True) or {}
    k = _stimme(d)
    hq = SP.STIMMEN[k].get("hq")
    text = str(d.get("text") or "")
    quelle = SP.hq_datei(hq, text) if hq else None
    if not quelle or not quelle.exists():
        return jsonify({"fehler": "Diesen Satz gibt es für diese Stimme noch nicht fertig – "
                                  "bitte einen Satz aus der Liste nehmen."}), 404
    p = SP.regler_werte(SP.GROSS_REGLER, d.get("p") or {}) if d.get("p") is not None else {}
    raum = bool(d.get("raum", SP.raum_an(k)))
    t0 = _time.monotonic()
    name = SP._hq_ausgabe(quelle, k, p, raum)
    if not name:
        return jsonify({"fehler": "Das hat nicht geklappt – bitte eine andere Einstellung probieren."}), 500
    return _antwort(k, name, _time.monotonic() - t0, text)


@A.app.route(PFAD + "/speichern", methods=["POST"])
@login_required
def stimmen_test_speichern():
    _nur_eltern()
    d = request.get_json(silent=True) or {}
    k = _stimme(d)
    name = SP.STIMMEN[k]["name"]
    if d.get("art") == "sofort":
        schluessel = "sprache_ersatz_" + k
        if d.get("zuruecksetzen"):
            SP._einst_setzen({schluessel: ""})
            return jsonify({"ok": True, "text": f"{name}: Ersatz-Stimme wieder wie am Anfang."})
        roh = d.get("p") or {}
        p = SP.regler_werte(SP.SOFORT_REGLER, roh)
        p["modell"] = str(roh.get("modell", ""))[:60]
        p["sprecher"] = str(roh.get("sprecher", ""))[:5]
        SP._einst_setzen({schluessel: _json.dumps(p)})
        return jsonify({"ok": True, "text": f"Gespeichert: So spricht {name}, solange ein Satz noch nicht fertig vorliegt."})
    if d.get("art") == "gross":
        schluessel = "sprache_hqfx_" + k
        if d.get("zuruecksetzen"):
            SP._einst_setzen({schluessel: ""})
            return jsonify({"ok": True, "text": f"{name} klingt wieder wie am Anfang."})
        SP._einst_setzen({schluessel: _json.dumps(SP.regler_werte(SP.GROSS_REGLER, d.get("p") or {}))})
        return jsonify({"ok": True, "text": f"Gespeichert: {name} klingt jetzt überall so."})
    abort(400)



# ---------------------------------------------------------------------------------------------- ⚡ Pocket (sofort, NUC)
@A.app.route(PFAD + "/pocket", methods=["POST"])
@login_required
def stimmen_test_pocket():
    _nur_eltern()
    d = request.get_json(silent=True) or {}
    k = _stimme(d)
    text = " ".join(str(d.get("text") or "").split())[:300] or "Hallo, so klinge ich."
    v = SP.vorlage_finden(str(d.get("vorlage") or "")) if d.get("vorlage") else None
    t0 = _time.monotonic()
    name = SP.erzeugen(text, "labor", SP.pocket_daten(d.get("p") or {}, v["pfad"] if v else None, d.get("pstimme")))
    if not name:
        return jsonify({"fehler": "Das hat nicht geklappt – läuft der Pocket-Dienst? (Anzeige oben auf dieser Seite)"}), 500
    return _antwort(k, name, _time.monotonic() - t0, text)


# ---------------------------------------------------------------------------------------------- 🎤 Vorlagen / Aufnahme
@A.app.route(PFAD + "/vorlagen")
@login_required
def stimmen_test_vorlagen():
    _nur_eltern()
    return jsonify({"vorlagen": [{k: v.get(k) for k in ("id", "name", "art", "text", "von", "datum", "dauer", "einverstanden")}
                                 for v in SP.vorlagen()]})


@A.app.route(PFAD + "/vorlage/<vid>.wav")
@login_required
def stimmen_test_vorlage_datei(vid):
    _nur_eltern()
    v = SP.vorlage_finden(vid)
    if not v:
        abort(404)
    return send_file(v["pfad"], mimetype="audio/wav")


@A.app.route(PFAD + "/aufnahme", methods=["POST"])
@login_required
def stimmen_test_aufnahme():
    """Aufnahme vom Handy/PC hochladen → Vorlage. Nur mit Einverständnis der Person, deren Stimme es ist."""
    _nur_eltern()
    f = request.files.get("datei")
    if not f or not f.filename:
        return jsonify({"fehler": "Keine Aufnahme gewählt."}), 400
    if request.form.get("einverstanden") != "1":
        return jsonify({"fehler": "Bitte bestätigen, dass die Person mit der Aufnahme ihrer Stimme einverstanden ist."}), 400
    endung = (_re.findall(r"\.([A-Za-z0-9]{1,5})$", f.filename) or ["dat"])[0].lower()
    tmp = _tempfile.NamedTemporaryFile(suffix="." + endung, delete=False)
    tmp.close()
    try:
        f.save(tmp.name)
        vid = SP.vorlage_neu(tmp.name, request.form.get("name") or "Aufnahme", "aufnahme", request.form.get("text") or "",
                             von=current_user.name, einverstanden=True)
    except ValueError as e:
        return jsonify({"fehler": str(e)}), 400
    except Exception:   # noqa: BLE001
        return jsonify({"fehler": "Die Datei konnte nicht gelesen werden – bitte eine normale Ton-Aufnahme (m4a, mp3, wav …) nehmen."}), 400
    finally:
        try:
            _os.unlink(tmp.name)
        except OSError:
            pass
    return jsonify({"ok": True, "id": vid, "text": "🎤 Aufnahme gespeichert – sie steht jetzt bei den Vorlagen."})


@A.app.route(PFAD + "/vorlage/<vid>/loeschen", methods=["POST"])
@login_required
def stimmen_test_vorlage_loeschen(vid):
    _nur_eltern()
    benutzt = [e["name"] for e in SP.eigene_liste() if e.get("vorlage") == vid]
    if benutzt:
        return jsonify({"fehler": "Diese Vorlage benutzt noch: " + ", ".join(benutzt) + " – erst die Stimme löschen."}), 400
    return jsonify({"ok": SP.vorlage_loeschen(vid), "text": "🗑 Vorlage gelöscht."})


# ---------------------------------------------------------------------------------------------- Zustand
# (28.11.2026: „🧪 Grafikkarte am PC“ auf Papas Wunsch wieder entfernt – alles läuft nur auf dem Kalender-Rechner)
@A.app.route(PFAD + "/status")
@login_required
def stimmen_test_status():
    _nur_eltern()
    return jsonify({"pocket": SP.pocket_bereit()})


# ---------------------------------------------------------------------------------------------- 👪 eigene Stimmen
@A.app.route(PFAD + "/eigene", methods=["POST"])
@login_required
def stimmen_test_eigene():
    _nur_eltern()
    d = request.get_json(silent=True) or {}
    name = " ".join(str(d.get("name") or "").split())[:40]
    if len(name) < 2:
        return jsonify({"fehler": "Bitte einen Namen für die Stimme eintragen."}), 400
    quelle = "piper" if d.get("quelle") == "piper" else "pocket"
    e = {"id": d.get("id") if str(d.get("id") or "").startswith("eigen_") else None, "name": name,
         "emoji": str(d.get("emoji") or "🎙")[:4], "anim": d.get("anim"), "charakter": d.get("charakter"), "quelle": quelle,
         "beschreibung": str(d.get("beschreibung") or "")[:120], "von": current_user.name}
    roh = d.get("p") or {}
    if quelle == "piper":
        e["p"] = {**SP.regler_werte(SP.SOFORT_REGLER, roh), "modell": str(roh.get("modell", ""))[:60],
                  "sprecher": str(roh.get("sprecher", ""))[:5]}
    else:
        e["p"] = SP.regler_werte(SP.POCKET_REGLER, roh)
        e["vorlage"] = str(d.get("vorlage") or "")[:40] or None
        e["pstimme"] = d.get("pstimme") if d.get("pstimme") in SP.POCKET_STIMMEN else "juergen"
        if e["vorlage"] and not SP.vorlage_finden(e["vorlage"]):
            return jsonify({"fehler": "Die Vorlage gibt es nicht mehr."}), 400
        basis = str(d.get("basis") or "")
        if basis in SP.STIMMEN and SP.STIMMEN[basis].get("hq") and not basis.startswith("eigen_"):
            e["basis"] = basis   # fertige Grafikkarten-Sätze dieser Stimme mitbenutzen (mit dem eigenen Klang)
            e["gross"] = {kk: e["p"].get(kk) for kk in ("tempo", "tonhoehe", "bass", "hoehen")}
    k = SP.eigene_speichern(e)
    return jsonify({"ok": True, "id": k, "text": f"👪 „{name}“ ist gespeichert und steht jetzt überall in der Stimmen-Auswahl."})


@A.app.route(PFAD + "/eigene/<k>/loeschen", methods=["POST"])
@login_required
def stimmen_test_eigene_loeschen(k):
    _nur_eltern()
    if not k.startswith("eigen_"):
        abort(404)
    return jsonify({"ok": SP.eigene_loeschen(k), "text": "🗑 Stimme gelöscht."})


A.EINST_TEXTE[PFAD] = "Stimmen ausprobieren und einstellen: Piper, Pocket, eigene Aufnahmen und eigene Stimmen – alles auf dem Kalender-Rechner."
STICHWORTE[PFAD] = ("stimme stimmen sprache sprechen testen test labor regler stellschrauben piper grafikkarte tempo tonhöhe "
                    "tiefe hall lebendigkeit rhythmus riese schwarm butler ersatz")

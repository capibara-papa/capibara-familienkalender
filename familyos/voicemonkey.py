"""Alexa-Durchsagen über „Voice Monkey“ (Wunsch vom 15.11.2026: „ganz automatisch, ohne dass ich etwas sagen muss“).

ZWECK:          Nachrichten, die FamilyOS bzw. die bestehende App ans Handy schickt, spricht das Echo zusätzlich als
                Durchsage aus – von selbst, mit deutscher Stimme. Ersatz für „Notify Me“ (verschickte bei deutschen
                Konten keinen Zugangscode; dort musste man außerdem nachfragen).
VERANTWORTUNG:  - Einstellungen (nur Verwaltungsrecht): an/aus, API-Schlüssel (Token), welche Echos („Speaker“),
                  Stimme, was angesagt wird (gleiche Arten wie bei den Lautsprecher-Ansagen), für wen, Ruhezeit.
                - Der Token steht NUR in der Datenbank (alexa_vm_token), wird nie zurückgegeben, nicht exportiert
                  (verwaltung.GEHEIM) und nicht protokolliert.
                - Kostenlose Stufe: 200 Anfragen im Monat, jedes Echo zählt einzeln. Ein Zähler je Monat stoppt das
                  Senden VOR der Grenze (Einstellung alexa_vm_grenze, Standard 190) – es entstehen nie Kosten.
                - Gleiche Durchsage höchstens einmal pro Stunde. Senden im Hintergrund – das Handy wird nie aufgehalten.
ZUSAMMENSPIEL:  einhaengen(globals()) über familyos.alexa_einhaengen – legt sich um ntfy_senden.
                Schnittstelle: https://api-v3.voicemonkey.io/announce und /devices (Token als Bearer).
GRUNDREGELN:    5 (Protokoll bei Änderung), 7 (alles abschaltbar; Standard: aus).
"""

import json
import re
import threading
import urllib.request
from datetime import datetime

from flask import jsonify

from .alexa import vorlesbar
from .api import _con, _daten, _einstellung, _protokoll, angemeldet, bp
from .regeln import RegelVerstoss
from .verwaltung import verwalter

BASIS = "https://api-v3.voicemonkey.io"
STANDARD_GRENZE = 190          # kostenlos sind 200 je Monat – etwas Luft für Tests
STIMMEN = ("", "Hans", "Marlene", "Vicki", "Daniel")   # "" = Standardstimme des Echos
_ID = re.compile(r"^[A-Za-z0-9._-]{1,80}$")


# ---------------------------------------------------------------- Einstellungen

def _json(con, schluessel, standard):
    try:
        return json.loads(_einstellung(con, schluessel, "") or "null") or standard
    except ValueError:
        return standard


def einstellungen(con):
    from .ansage import STANDARD_ARTEN
    grenze = _einstellung(con, "alexa_vm_grenze", "") or ""
    return {
        "aktiv": _einstellung(con, "alexa_vm_aktiv", "0") == "1",
        "token": _einstellung(con, "alexa_vm_token", "") or "",
        "geraete": _json(con, "alexa_vm_geraete", []),          # [{"id": …, "name": …}]
        "stimme": _einstellung(con, "alexa_vm_stimme", "") or "",
        "arten": _json(con, "alexa_vm_arten", STANDARD_ARTEN),
        "personen": _json(con, "alexa_vm_personen", []),
        "ruhe": _einstellung(con, "alexa_vm_ruhe", "21:00-07:00") or "",
        "grenze": int(grenze) if grenze.isdigit() else STANDARD_GRENZE,
    }


def zaehler(con):
    """Wie viele Anfragen diesen Monat schon verbraucht sind."""
    z = _json(con, "alexa_vm_zaehler", {})
    return int(z.get("anzahl", 0)) if z.get("monat") == f"{datetime.now():%Y-%m}" else 0


def _zaehlen(con, n):
    con.execute("INSERT OR REPLACE INTO einstellungen VALUES ('alexa_vm_zaehler', ?)",
                (json.dumps({"monat": f"{datetime.now():%Y-%m}", "anzahl": zaehler(con) + n}),))
    con.commit()


# ---------------------------------------------------------------- Senden

def _anfrage(pfad, token, daten=None, timeout=10):
    """Gibt (status, json) zurück; bei Netzfehler (0, {"error": …})."""
    kopf = {"Authorization": "Bearer " + token, "Content-Type": "application/json"}
    anfrage = urllib.request.Request(BASIS + pfad, data=json.dumps(daten).encode("utf-8") if daten is not None else None,
                                     method="POST" if daten is not None else "GET", headers=kopf)
    try:
        with urllib.request.urlopen(anfrage, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8") or "{}")
        except ValueError:
            return e.code, {"error": f"Antwort {e.code}"}
    except Exception as e:  # Netz weg …
        return 0, {"error": str(e)[:200]}


FEHLER = {"UNAUTHORIZED": "kein Schlüssel", "INVALID_TOKEN": "Schlüssel (Token) ungültig",
          "MONTHLY_QUOTA_EXCEEDED": "die kostenlosen Durchsagen für diesen Monat sind aufgebraucht",
          "THROTTLED": "zu viele Durchsagen kurz hintereinander – bitte kurz warten"}


def durchsagen(zugang, text):
    """Eine Durchsage auf den gewählten Echos. zugang = {"token", "geraete": [ids], "stimme"}. → (ok, meldung)"""
    daten = {"device": zugang["geraete"], "speech": text[:400], "language": "de-DE"}
    if zugang.get("stimme"):
        daten["voice"] = zugang["stimme"]
    status, antwort = _anfrage("/announce", zugang["token"], daten)
    if 200 <= status < 300 and antwort.get("success", True) is not False:
        return True, "ok"
    fehler = str(antwort.get("error") or antwort.get("message") or f"Antwort {status}")
    return False, FEHLER.get(fehler, fehler)


def weiterleiten(con, titel, text, kanal, senden_fn=None, jetzt=None):
    """Prüft alles; gibt True zurück, wenn angesagt wird (und startet die Durchsage im Hintergrund)."""
    from .ansage import art_von, in_ruhezeit
    e = einstellungen(con)
    ids = [g["id"] for g in e["geraete"] if g.get("id")]
    if not e["aktiv"] or not e["token"] or not ids or in_ruhezeit(e["ruhe"], jetzt):
        return False
    if art_von(titel) not in e["arten"]:
        return False
    if kanal and e["personen"]:
        z = con.execute("SELECT schluessel FROM einstellungen WHERE schluessel LIKE 'ntfy_kanal_%' AND wert = ?",
                        (kanal,)).fetchone()
        pid = int(z["schluessel"].rsplit("_", 1)[1]) if z else None
        if pid not in e["personen"]:
            return False
    if zaehler(con) + len(ids) > e["grenze"]:
        return False                      # Monatsgrenze – lieber schweigen als Kosten
    satz = vorlesbar(titel, text.splitlines()[0] if text else "")
    schluessel = f"alexa_vm|{(jetzt or datetime.now()):%Y-%m-%d %H}|{satz[:150]}"
    con.execute("CREATE TABLE IF NOT EXISTS ntfy_gesendet (schluessel TEXT PRIMARY KEY, "
                "zeit TEXT NOT NULL DEFAULT (datetime('now','localtime')))")
    if con.execute("SELECT 1 FROM ntfy_gesendet WHERE schluessel = ?", (schluessel,)).fetchone():
        return False
    con.execute("INSERT INTO ntfy_gesendet (schluessel) VALUES (?)", (schluessel,))
    con.commit()
    _zaehlen(con, len(ids))
    zugang = {"token": e["token"], "geraete": ids, "stimme": e["stimme"]}
    threading.Thread(target=senden_fn or durchsagen, args=(zugang, satz), daemon=True).start()
    return True


def einhaengen(modul_globals):
    """Legt sich um ntfy_senden der bestehenden App (einmal). Fehler hier stören das Handy-Senden nie."""
    original = modul_globals.get("ntfy_senden")
    db = modul_globals.get("db")
    if original is None or db is None or getattr(original, "_mit_vm", False):
        return

    def ntfy_senden(titel, text, wichtig=False, kanal=None):
        ok = original(titel, text, wichtig, kanal)
        try:
            con = db.verbindung()
            try:
                weiterleiten(con, titel, text, kanal)
            finally:
                con.close()
        except Exception:
            pass
        return ok

    for merkmal in [m for m in dir(original) if m.startswith("_mit_")]:   # andere Umhüllungen bleiben erkennbar
        setattr(ntfy_senden, merkmal, True)
    ntfy_senden._mit_vm = True
    ntfy_senden.__doc__ = original.__doc__
    modul_globals["ntfy_senden"] = ntfy_senden


# ---------------------------------------------------------------- Schnittstelle (nur Verwaltungsrecht)

@bp.get("/alexa/vm")
@angemeldet
@verwalter
def vm_lesen():
    from .ansage import ARTEN
    con = _con()
    e = einstellungen(con)
    return jsonify({"aktiv": e["aktiv"], "token_gesetzt": bool(e["token"]), "geraete": e["geraete"],
                    "stimme": e["stimme"], "stimmen": list(STIMMEN), "arten": e["arten"], "arten_namen": ARTEN,
                    "personen": e["personen"], "ruhe": e["ruhe"], "grenze": e["grenze"], "verbraucht": zaehler(con)})


@bp.put("/alexa/vm")
@angemeldet
@verwalter
def vm_setzen():
    from .ansage import ARTEN
    con = _con()
    d = _daten()
    werte = {}
    if "token" in d:
        token = str(d.get("token") or "").strip()
        if token and not re.fullmatch(r"[A-Za-z0-9._-]{10,200}", token):
            raise RegelVerstoss(400, "Der Schlüssel (Token) sieht nicht richtig aus – auf app.voicemonkey.io/tokens kopieren.")
        werte["alexa_vm_token"] = token
    if "aktiv" in d:
        werte["alexa_vm_aktiv"] = "1" if d["aktiv"] else "0"
    if "geraete" in d:
        geraete = []
        for g in (d.get("geraete") or [])[:10]:
            if not isinstance(g, dict) or not _ID.match(str(g.get("id", ""))):
                raise RegelVerstoss(400, "Echo-Auswahl ungültig.")
            geraete.append({"id": str(g["id"]), "name": str(g.get("name") or g["id"])[:60]})
        werte["alexa_vm_geraete"] = json.dumps(geraete, ensure_ascii=False)
    if "stimme" in d:
        if d["stimme"] not in STIMMEN:
            raise RegelVerstoss(400, "Unbekannte Stimme.")
        werte["alexa_vm_stimme"] = d["stimme"]
    if "arten" in d:
        werte["alexa_vm_arten"] = json.dumps([a for a in (d.get("arten") or []) if a in ARTEN])
    if "personen" in d:
        werte["alexa_vm_personen"] = json.dumps([int(p) for p in (d.get("personen") or [])])
    if "ruhe" in d:
        ruhe = str(d.get("ruhe") or "").strip()
        if ruhe and not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d-([01]\d|2[0-3]):[0-5]\d", ruhe):
            raise RegelVerstoss(400, "Ruhezeit bitte so: 21:00-07:00 (oder leer = keine).")
        werte["alexa_vm_ruhe"] = ruhe
    if "grenze" in d:
        g = d.get("grenze")
        if not isinstance(g, int) or not 0 <= g <= 100000:
            raise RegelVerstoss(400, "Monatsgrenze: Zahl von 0 bis 100000.")
        werte["alexa_vm_grenze"] = str(g)
    for k, v in werte.items():
        con.execute("INSERT OR REPLACE INTO einstellungen VALUES (?, ?)", (k, v))
    con.commit()
    _protokoll("alexa_vm_einstellungen", neu=json.dumps({k: v for k, v in d.items() if k != "token"} |
                                                          ({"token": "geändert"} if "token" in d else {}),
                                                          ensure_ascii=False)[:500])
    return vm_lesen()


@bp.get("/alexa/vm/geraete")
@angemeldet
@verwalter
def vm_geraete():
    """Die bei Voice Monkey angelegten „Speaker“ (= Echos, die Durchsagen machen können)."""
    e = einstellungen(_con())
    if not e["token"]:
        raise RegelVerstoss(400, "Erst den Schlüssel (Token) speichern.")
    status, antwort = _anfrage("/devices", e["token"])
    if not 200 <= status < 300:
        fehler = str(antwort.get("error") or f"Antwort {status}")
        raise RegelVerstoss(502, "Voice Monkey: " + FEHLER.get(fehler, fehler))
    liste = [{"id": str(g.get("id")), "name": str(g.get("name") or g.get("id"))}
             for g in (antwort.get("data") or []) if g.get("capability", "speakers") == "speakers" and g.get("id")]
    return jsonify({"geraete": liste})


@bp.post("/alexa/vm/test")
@angemeldet
@verwalter
def vm_test():
    con = _con()
    e = einstellungen(con)
    ids = [g["id"] for g in e["geraete"] if g.get("id")]
    if not e["token"]:
        raise RegelVerstoss(400, "Erst den Schlüssel (Token) speichern.")
    if not ids:
        raise RegelVerstoss(400, "Erst ein Echo auswählen („Echos laden“).")
    ok, meldung = durchsagen({"token": e["token"], "geraete": ids, "stimme": e["stimme"]},
                             "Hallo! Hier ist euer Familienkalender. Die Alexa-Durchsagen funktionieren.")
    _zaehlen(con, len(ids))
    if not ok:
        raise RegelVerstoss(502, "Voice Monkey: " + meldung)
    return jsonify({"ok": True, "verbraucht": zaehler(con)})

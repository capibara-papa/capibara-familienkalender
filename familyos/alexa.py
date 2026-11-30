"""Alexa-Benachrichtigungen über den kostenlosen Skill „Notify Me“ (Weg 2, Entscheidung vom 13.11.2026).

ZWECK:          Alles, was FamilyOS bzw. die bestehende App ans Handy schickt (Termin-Erinnerungen, Mahnungen,
                Wünsche, Kommentare …), kann zusätzlich als Alexa-Benachrichtigung ankommen: das Echo-Gerät leuchtet
                gelb, „Alexa, was gibt's Neues?“ liest es vor.
VERANTWORTUNG:  Weiterleitung nur, wenn eingeschaltet und ein Zugangscode hinterlegt ist. Der Code steht nur in der
                Datenbank (Einstellung 'alexa_code'), wird nie an die Oberfläche zurückgegeben und nicht exportiert.
                Gleiche Nachrichten gehen höchstens einmal pro Stunde raus (Familien-Erinnerungen laufen sonst über
                jeden Handy-Kanal einzeln). Senden im Hintergrund – das Handy-Senden wird nie aufgehalten.
ZUSAMMENSPIEL:  einhaengen(globals()) am Ende von app.py legt sich um die bestehende Funktion ntfy_senden
                (bestehender Code bleibt unverändert). Einstellungen über /api/v1/alexa (Recht einstellungen_verwalten).
GRUNDREGELN:    5 (Protokoll bei Änderung), 7 (alles über Einstellungen abschaltbar).
"""

import json
import re
import threading
import urllib.request
from datetime import datetime

from flask import jsonify

from .api import _con, _daten, _einstellung, _protokoll, angemeldet, bp
from .regeln import RegelVerstoss
from .verwaltung import verwalter

URL = "https://api.notifymyecho.com/v1/NotifyMe"
_EMOJI = re.compile("[\U00010000-\U0010FFFF☀-➿️‍]")


def senden(code, text, timeout=8):
    """Eine Benachrichtigung an Notify Me. Gibt (ok, meldung) zurück."""
    daten = json.dumps({"notification": text[:600], "accessCode": code}).encode("utf-8")
    anfrage = urllib.request.Request(URL, data=daten, method="POST", headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(anfrage, timeout=timeout) as r:
            return 200 <= r.status < 300, f"Antwort {r.status}"
    except Exception as e:  # Netz weg, Code falsch …
        return False, str(e)[:200]


def vorlesbar(titel, text):
    """Emojis entfernen (Alexa liest sie sonst als Wörter), Titel und Text zu einem Satz."""
    titel, text = (_EMOJI.sub("", t or "").strip(" ·") for t in (titel, text))
    satz = f"{titel}. {text}" if text else titel
    satz = re.sub(r"\s+", " ", satz)
    return re.sub(r"\s+([.,!?])", r"\1", satz).strip(" ·.") + "."


def _einstellungen(con):
    personen = {int(p) for p in (_einstellung(con, "alexa_personen", "") or "").split(",") if p.strip().isdigit()}
    return {"aktiv": _einstellung(con, "alexa_aktiv", "0") == "1", "code": _einstellung(con, "alexa_code", "") or "",
            "personen": personen}


def weiterleiten(con, titel, text, kanal, senden_fn=None):
    """Prüft Einstellungen und Doppelte; gibt True zurück, wenn gesendet werden soll (und startet das Senden)."""
    e = _einstellungen(con)
    if not e["aktiv"] or not e["code"]:
        return False
    if kanal and e["personen"]:
        z = con.execute("SELECT schluessel FROM einstellungen WHERE schluessel LIKE 'ntfy_kanal_%' AND wert = ?",
                        (kanal,)).fetchone()
        pid = int(z["schluessel"].rsplit("_", 1)[1]) if z else None
        if pid not in e["personen"]:
            return False
    satz = vorlesbar(titel, text)
    schluessel = f"alexa|{datetime.now():%Y-%m-%d %H}|{satz[:150]}"
    con.execute("CREATE TABLE IF NOT EXISTS ntfy_gesendet (schluessel TEXT PRIMARY KEY, "
                "zeit TEXT NOT NULL DEFAULT (datetime('now','localtime')))")
    if con.execute("SELECT 1 FROM ntfy_gesendet WHERE schluessel = ?", (schluessel,)).fetchone():
        return False
    con.execute("INSERT INTO ntfy_gesendet (schluessel) VALUES (?)", (schluessel,))
    con.commit()
    threading.Thread(target=senden_fn or senden, args=(e["code"], satz), daemon=True).start()
    return True


def einhaengen(modul_globals):
    """Legt sich um ntfy_senden der bestehenden App (einmal). Fehler bei Alexa stören das Handy-Senden nie."""
    original = modul_globals.get("ntfy_senden")
    db = modul_globals.get("db")
    if original is None or db is None or getattr(original, "_mit_alexa", False):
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

    ntfy_senden._mit_alexa = True
    ntfy_senden.__doc__ = original.__doc__
    modul_globals["ntfy_senden"] = ntfy_senden


# ---------------------------------------------------------------------------
# Einstellungen (nur mit Verwaltungsrecht)
# ---------------------------------------------------------------------------

@bp.get("/alexa")
@angemeldet
@verwalter
def alexa_lesen():
    e = _einstellungen(_con())
    return jsonify({"aktiv": e["aktiv"], "code_gesetzt": bool(e["code"]), "personen": sorted(e["personen"])})


@bp.put("/alexa")
@angemeldet
@verwalter
def alexa_setzen():
    con = _con()
    d = _daten()
    if "code" in d:
        code = str(d.get("code") or "").strip()
        if code and not re.fullmatch(r"[A-Za-z0-9._-]{8,200}", code):
            raise RegelVerstoss(400, "Der Zugangscode sieht nicht richtig aus (aus der E-Mail von Notify Me kopieren).")
        con.execute("INSERT OR REPLACE INTO einstellungen VALUES ('alexa_code', ?)", (code,))
    if "aktiv" in d:
        con.execute("INSERT OR REPLACE INTO einstellungen VALUES ('alexa_aktiv', ?)", ("1" if d["aktiv"] else "0",))
    if "personen" in d:
        ids = [str(int(p)) for p in (d.get("personen") or [])]
        con.execute("INSERT OR REPLACE INTO einstellungen VALUES ('alexa_personen', ?)", (",".join(ids),))
    con.commit()
    _protokoll("alexa_einstellungen", neu=json.dumps({k: v for k, v in d.items() if k != "code"} |
                                                       ({"code": "geändert"} if "code" in d else {})))
    return alexa_lesen()


@bp.post("/alexa/test")
@angemeldet
@verwalter
def alexa_test():
    e = _einstellungen(_con())
    if not e["code"]:
        raise RegelVerstoss(400, "Noch kein Zugangscode hinterlegt.")
    ok, meldung = senden(e["code"], "Hallo von FamilyOS! Die Alexa-Benachrichtigungen funktionieren.")
    if not ok:
        raise RegelVerstoss(502, f"Alexa hat nicht geantwortet: {meldung}")
    return jsonify({"ok": True})

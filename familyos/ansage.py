"""Sprachansagen auf Google-Nest- und Apple-Lautsprechern (Stufe S7d, Wunsch vom 14.11.2026).

ZWECK:          Nachrichten, die FamilyOS bzw. die bestehende App ans Handy schickt, können zusätzlich laut im Haus
                angesagt werden: auf Google Nest/Home (Cast) und Apple HomePod (AirPlay). Sprache wird offline auf dem
                Pi erzeugt – nichts verlässt das Heimnetz, kein Konto nötig.
VERANTWORTUNG:  - Einstellungen (nur Verwaltungsrecht): an/aus, Lautsprecher (gesucht oder von Hand), welche Arten
                  (Erinnerungen, Müll, Wächter, Sonstiges), für wen, Ruhezeit, Lautstärke.
                - Weiterleitung nur, wenn eingeschaltet, nicht in der Ruhezeit, passende Art/Person; gleiche Ansage
                  höchstens einmal pro Stunde (Familien-Erinnerungen laufen sonst über jeden Handy-Kanal einzeln).
                - Die eigentliche Arbeit macht ansage_helfer.py in einer GETRENNTEN Python-Umgebung (<ordner>/venv);
                  hier wird es nur mit Zeitlimit im Hintergrund aufgerufen, nacheinander (nie zwei Ansagen zugleich).
                  Das Handy-Senden wird nie aufgehalten.
ZUSAMMENSPIEL:  einhaengen(globals()) – über familyos.alexa_einhaengen am Ende von app.py – legt sich um ntfy_senden.
                Ordner: Umgebungsvariable FAMILYOS_ANSAGE, sonst ~/ansage (darin venv/, stimmen/, dateien/).
GRUNDREGELN:    5 (Protokoll bei Änderung), 7 (alles abschaltbar; Standard: aus).
"""

import json
import os
import re
import subprocess
import threading
from datetime import datetime
from pathlib import Path

from flask import jsonify

from .alexa import vorlesbar
from .api import _con, _daten, _einstellung, _protokoll, angemeldet, bp
from .regeln import RegelVerstoss
from .verwaltung import verwalter

ARTEN = {
    "erinnerungen": "Termin-Erinnerungen und Mahnungen",
    "muell": "Müll-Abfuhr (Vorabend)",
    "waechter": "Warnungen des Pi-Wächters",
    "sonstiges": "Sonstiges (Wünsche, Einkaufsliste …)",
}
STANDARD_ARTEN = ["erinnerungen", "muell", "waechter"]
HELFER = Path(__file__).with_name("ansage_helfer.py")
_reihe = threading.Lock()  # Ansagen nacheinander


def ordner():
    return Path(os.environ.get("FAMILYOS_ANSAGE") or Path.home() / "ansage")


def _python():
    return ordner() / "venv" / "bin" / "python"


def bereit():
    """Ist die Ansage-Umgebung eingerichtet (Programm + Stimme)?"""
    o = ordner()
    return _python().exists() and (o / "stimmen" / "de_DE-thorsten-medium.onnx").exists()


def helfer(befehl, auftrag=None, timeout=60):
    """Ruft ansage_helfer.py auf → dict (immer mit 'ok')."""
    if not bereit():
        return {"ok": False, "fehler": "Ansage-Programm ist auf dem Pi noch nicht eingerichtet."}
    try:
        r = subprocess.run([str(_python()), str(HELFER), befehl], input=json.dumps(auftrag or {}).encode("utf-8"),
                           capture_output=True, timeout=timeout, env={**os.environ, "FAMILYOS_ANSAGE": str(ordner())})
        zeilen = [z for z in r.stdout.decode("utf-8", "replace").splitlines() if z.startswith("{")]
        return json.loads(zeilen[-1]) if zeilen else {"ok": False, "fehler": r.stderr.decode()[-300:] or "keine Antwort"}
    except subprocess.TimeoutExpired:
        return {"ok": False, "fehler": "Zeitüberschreitung"}
    except Exception as e:
        return {"ok": False, "fehler": str(e)[:200]}


# ---------------------------------------------------------------- Einstellungen


def _json(con, schluessel, standard):
    try:
        return json.loads(_einstellung(con, schluessel, "") or "null") or standard
    except ValueError:
        return standard


def einstellungen(con):
    lautstaerke = _einstellung(con, "ansage_lautstaerke", "") or ""
    return {
        "aktiv": _einstellung(con, "ansage_aktiv", "0") == "1",
        "ziele": _json(con, "ansage_ziele", []),
        "arten": _json(con, "ansage_arten", STANDARD_ARTEN),
        "personen": _json(con, "ansage_personen", []),
        "ruhe": _einstellung(con, "ansage_ruhe", "21:00-07:00") or "",
        "lautstaerke": int(lautstaerke) if lautstaerke.isdigit() else None,
    }


def art_von(titel):
    """Ordnet eine Handy-Nachricht einer Art zu (an den Titeln der bestehenden App und von FamilyOS)."""
    t = titel or ""
    if "Familienkalender" in t and any(z in t for z in ("⚠", "✅", "🔧")):
        return "waechter"
    if "Abfuhr" in t or "Müll" in t or "🗑" in t:
        return "muell"
    if re.match(r"^(In \d+ (Min|Std)\.|.+ um \d{1,2}:\d{2} Uhr:|.+ ganztägig:)", t) or "⏰" in t or "Mahnung" in t \
            or "überfällig" in t or "fällig" in t:
        return "erinnerungen"
    return "sonstiges"


def in_ruhezeit(ruhe, jetzt=None):
    """'21:00-07:00' → True zwischen 21 und 7 Uhr. Leer = keine Ruhezeit."""
    m = re.fullmatch(r"(\d{2}):(\d{2})-(\d{2}):(\d{2})", ruhe or "")
    if not m:
        return False
    jetzt = jetzt or datetime.now()
    von, bis = int(m[1]) * 60 + int(m[2]), int(m[3]) * 60 + int(m[4])
    minute = jetzt.hour * 60 + jetzt.minute
    return von <= minute < bis if von <= bis else (minute >= von or minute < bis)


def _ansagen(auftrag, sagen_fn=None):
    with _reihe:
        return (sagen_fn or (lambda a: helfer("sagen", a, timeout=180)))(auftrag)


def weiterleiten(con, titel, text, kanal, sagen_fn=None, jetzt=None, im_hintergrund=True):
    """Prüft alles; gibt True zurück, wenn angesagt wird (und startet die Ansage im Hintergrund)."""
    e = einstellungen(con)
    ziele = [z for z in e["ziele"] if z.get("an", True)]
    if not e["aktiv"] or not ziele or in_ruhezeit(e["ruhe"], jetzt):
        return False
    if art_von(titel) not in e["arten"]:
        return False
    if kanal and e["personen"]:
        z = con.execute("SELECT schluessel FROM einstellungen WHERE schluessel LIKE 'ntfy_kanal_%' AND wert = ?",
                        (kanal,)).fetchone()
        pid = int(z["schluessel"].rsplit("_", 1)[1]) if z else None
        if pid not in e["personen"]:
            return False
    satz = vorlesbar(titel, text.splitlines()[0] if text else "")
    schluessel = f"ansage|{(jetzt or datetime.now()):%Y-%m-%d %H}|{satz[:150]}"
    con.execute("CREATE TABLE IF NOT EXISTS ntfy_gesendet (schluessel TEXT PRIMARY KEY, "
                "zeit TEXT NOT NULL DEFAULT (datetime('now','localtime')))")
    if con.execute("SELECT 1 FROM ntfy_gesendet WHERE schluessel = ?", (schluessel,)).fetchone():
        return False
    con.execute("INSERT INTO ntfy_gesendet (schluessel) VALUES (?)", (schluessel,))
    con.commit()
    auftrag = {"text": satz, "ziele": ziele, "lautstaerke": e["lautstaerke"]}
    if im_hintergrund:
        threading.Thread(target=_ansagen, args=(auftrag, sagen_fn), daemon=True).start()
    else:
        _ansagen(auftrag, sagen_fn)
    return True


def einhaengen(modul_globals):
    """Legt sich um ntfy_senden der bestehenden App (einmal). Fehler bei der Ansage stören das Handy-Senden nie."""
    original = modul_globals.get("ntfy_senden")
    db = modul_globals.get("db")
    if original is None or db is None or getattr(original, "_mit_ansage", False):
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

    for merkmal in ("_mit_alexa",):
        if getattr(original, merkmal, False):
            setattr(ntfy_senden, merkmal, True)
    ntfy_senden._mit_ansage = True
    ntfy_senden.__doc__ = original.__doc__
    modul_globals["ntfy_senden"] = ntfy_senden


# ---------------------------------------------------------------- Schnittstelle (nur Verwaltungsrecht)


@bp.get("/ansage")
@angemeldet
@verwalter
def ansage_lesen():
    return jsonify(einstellungen(_con()) | {"bereit": bereit(), "arten_namen": ARTEN})


def _ziel_pruefen(z):
    if not isinstance(z, dict) or z.get("art") not in ("google", "apple"):
        raise RegelVerstoss(400, "Lautsprecher: Art google oder apple.")
    name = str(z.get("name", "")).strip()[:60]
    ip = str(z.get("ip", "")).strip()
    if ip and not re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", ip):
        raise RegelVerstoss(400, f"Die Adresse „{ip}“ ist keine IP-Adresse (z. B. 192.168.1.50).")
    if not name and not ip:
        raise RegelVerstoss(400, "Lautsprecher braucht einen Namen oder eine IP-Adresse.")
    return {"art": z["art"], "name": name or ip, "ip": ip, "modell": str(z.get("modell", ""))[:60],
            "an": bool(z.get("an", True))}


@bp.put("/ansage")
@angemeldet
@verwalter
def ansage_setzen():
    con = _con()
    d = _daten()
    werte = {}
    if "aktiv" in d:
        werte["ansage_aktiv"] = "1" if d["aktiv"] else "0"
    if "ziele" in d:
        ziele = [_ziel_pruefen(z) for z in (d.get("ziele") or [])][:10]
        werte["ansage_ziele"] = json.dumps(ziele, ensure_ascii=False)
    if "arten" in d:
        arten = [a for a in (d.get("arten") or []) if a in ARTEN]
        werte["ansage_arten"] = json.dumps(arten)
    if "personen" in d:
        werte["ansage_personen"] = json.dumps([int(p) for p in (d.get("personen") or [])])
    if "ruhe" in d:
        ruhe = str(d.get("ruhe") or "").strip()
        if ruhe and not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d-([01]\d|2[0-3]):[0-5]\d", ruhe):
            raise RegelVerstoss(400, "Ruhezeit bitte so: 21:00-07:00 (oder leer = keine).")
        werte["ansage_ruhe"] = ruhe
    if "lautstaerke" in d:
        v = d.get("lautstaerke")
        if v not in (None, "") and not (isinstance(v, int) and 0 <= v <= 100):
            raise RegelVerstoss(400, "Lautstärke 0–100 (oder leer = wie am Lautsprecher eingestellt).")
        werte["ansage_lautstaerke"] = "" if v in (None, "") else str(v)
    for k, v in werte.items():
        con.execute("INSERT OR REPLACE INTO einstellungen VALUES (?, ?)", (k, v))
    con.commit()
    _protokoll("ansage_einstellungen", neu=json.dumps(d, ensure_ascii=False)[:500])
    return ansage_lesen()


# Suchen und Testen dauern 10–20 Sekunden. Der Kalender-Server bearbeitet nur eine Anfrage gleichzeitig – damit das
# Wanddisplay in der Zeit nicht wartet (Regel: Bedienung bleibt flüssig), laufen beide im Hintergrund; die App fragt
# mit GET nach, bis „laeuft“ false ist.
# Der Stand steht in der DATENBANK (Einstellung ansage_auftrag_<art>), nicht im Arbeitsspeicher: der echte Server
# läuft mit mehreren Arbeitsprozessen, und die Nachfrage der App kann bei einem anderen landen (Fund vor der Umstellung).
_auftraege_schloss = threading.Lock()


def _stand(con, art):
    try:
        return json.loads(_einstellung(con, f"ansage_auftrag_{art}", "") or "null") or {"laeuft": False}
    except ValueError:
        return {"laeuft": False}


def _stand_setzen(con, art, stand):
    con.execute("INSERT OR REPLACE INTO einstellungen VALUES (?, ?)",
                (f"ansage_auftrag_{art}", json.dumps(stand, ensure_ascii=False)))
    con.commit()


def _im_hintergrund(art, arbeit):
    import time
    from flask import current_app
    verbindung = current_app.config["FAMILYOS_VERBINDUNG"]
    with _auftraege_schloss:
        con = _con()
        alt = _stand(con, art)
        # läuft schon (und ist nicht hängengeblieben – nach 3 Minuten gilt ein Auftrag als abgebrochen)
        if alt.get("laeuft") and time.time() - float(alt.get("seit", 0)) < 180:
            return False
        _stand_setzen(con, art, {"laeuft": True, "seit": time.time()})

    def lauf():
        try:
            ergebnis = arbeit()
        except Exception as e:
            ergebnis = {"ok": False, "fehler": str(e)[:200]}
        c = verbindung()
        try:
            _stand_setzen(c, art, {"laeuft": False, **ergebnis})
        finally:
            c.close()

    threading.Thread(target=lauf, daemon=True).start()
    return True


@bp.post("/ansage/suchen")
@angemeldet
@verwalter
def ansage_suchen():
    """Lautsprecher im Heimnetz suchen (dauert gut 15 Sekunden, läuft im Hintergrund)."""
    _im_hintergrund("suchen", lambda: helfer("suchen", timeout=40))
    return jsonify({"laeuft": True})


@bp.get("/ansage/suchen")
@angemeldet
@verwalter
def ansage_suchen_stand():
    a = _stand(_con(), "suchen")
    if a.get("laeuft"):
        return jsonify({"laeuft": True})
    return jsonify({"laeuft": False, "ok": bool(a.get("ok")), "geraete": a.get("geraete", []),
                    "fehler": a.get("fehler")})


@bp.post("/ansage/test")
@angemeldet
@verwalter
def ansage_test():
    """Probeansage auf einem (Index) oder allen eingeschalteten Lautsprechern – auch in der Ruhezeit.
    Läuft im Hintergrund; Ergebnis über GET /ansage/test."""
    con = _con()
    e = einstellungen(con)
    d = _daten()
    ziele = e["ziele"]
    if d.get("index") is not None:
        i = int(d["index"])
        if not 0 <= i < len(ziele):
            raise RegelVerstoss(404, "Lautsprecher nicht gefunden.")
        ziele = [ziele[i]]
    else:
        ziele = [z for z in ziele if z.get("an", True)]
    if not ziele:
        raise RegelVerstoss(400, "Noch kein Lautsprecher eingetragen – erst „Lautsprecher suchen“.")
    text = str(d.get("text") or "Hallo! Hier ist FamilyOS. Die Ansagen funktionieren.")[:300]
    auftrag = {"text": text, "ziele": ziele, "lautstaerke": e["lautstaerke"]}
    if not _im_hintergrund("test", lambda: _ansagen(auftrag)):
        raise RegelVerstoss(409, "Es läuft schon ein Test – bitte kurz warten.")
    return jsonify({"laeuft": True})


@bp.get("/ansage/test")
@angemeldet
@verwalter
def ansage_test_stand():
    a = _stand(_con(), "test")
    if a.get("laeuft"):
        return jsonify({"laeuft": True})
    fehler = None
    if not a.get("ok"):
        fehler = "; ".join(f"{x['name']}: {x['meldung']}" for x in a.get("ergebnisse", []) if not x.get("ok"))             or a.get("fehler") or "unbekannt"
    return jsonify({"laeuft": False, "ok": bool(a.get("ok")), "fehler": fehler})

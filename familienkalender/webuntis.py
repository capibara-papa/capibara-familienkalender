"""WebUntis-Stundenplan als Kalender – Wunsch 21.11.2026.

ZWECK:          Holt den Stundenplan von Lena und Max aus WebUntis (Beispielschule) und trägt jede
                Schulstunde als Termin in den Kalender ein: Uhrzeit, Fach, Raum, Lehrer. Ausfall (❌), Vertretung
                oder Raumwechsel (🔄), Klassenarbeit (📝) und fällige Hausaufgaben (🏠) stehen vorn im Titel,
                die Einzelheiten in der Beschreibung (📝 im Kalender antippen).
VERANTWORTUNG:  - Anmeldung wie die Untis-App: Benutzer + geheimer Schlüssel aus dem QR-Code (Profil → Freigaben).
                  Daraus wird bei jedem Abruf ein Einmal-Code berechnet (wie bei einer Anmelde-App), das Passwort
                  wird nie gebraucht.
                - Zugangsdaten liegen NUR in ~/familie/daten/webuntis.json (nur für den Besitzer lesbar),
                  nie im Programmcode. Die Seite /webuntis zeigt den Schlüssel nie an.
                - Jedes Kind ist eine eigene Kalender-Quelle (Adresse „webuntis://<schule>/<schüler-nr>“), einzeln
                  abschaltbar (Einstellung webuntis_aus_q<ID>). Ausgeschaltet = keine Termine, kein Abruf.
                - Nur lesend: bei WebUntis wird nie etwas verändert.
ZUSAMMENSPIEL:  kalender_sync.sync_quelle() gibt Quellen mit „webuntis://“ hierher ab – damit gelten der
                30-Minuten-Abgleich (familie-sync), „Jetzt aktualisieren“ und das Entfernen wie bei jedem Kalender.
                Die Seite /webuntis steht in neu_funktionen.py. Ohne Flask, damit es auch im Abgleich läuft.
"""
import base64
import hashlib
import hmac
import json
import os
import re
import struct
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import kern_abgleich  # E1: nur bei echten Änderungen schreiben

PRAEFIX = "webuntis://"
TAGE_ZURUECK = 7     # so weit zurück bleiben Stunden sichtbar
TAGE_VOR = 28        # so weit im Voraus wird geholt (4 Wochen, Klassenarbeiten sieht man so rechtzeitig)
STANDARD = {"server": "beispielschule.webuntis.com", "schule": "beispielschule"}

# Kurze Fachnamen für den Kalender (WebUntis liefert z. B. „Ergänzungsstunde Sport“) – Rest: langer Name
KURZ = {"KU": "Kunst", "ER": "Religion", "KR": "Religion", "PK": "Politik", "ERGSP": "Sport-Ergänzung",
        "STUDIO": "Studio", "VERF": "Verfügung", "SPS": "Schwimmen", "RF": "Rechtschreibung", "IF": "Informatik"}


class UntisFehler(Exception):
    """Fehler mit einem Text, den man der Familie zeigen kann."""


# ----------------------------------------------------------------------------------------------- Zugangsdaten
def _zugang_datei():
    return Path.home() / "familie" / "daten" / "webuntis.json"


def zugang_lesen():
    """{'server','schule','benutzer','schluessel'} oder None, wenn (noch) nicht eingerichtet."""
    try:
        z = json.loads(_zugang_datei().read_text(encoding="utf-8"))
        return z if z.get("benutzer") and z.get("schluessel") else None
    except (OSError, ValueError):
        return None


def schluessel_pruefen(schluessel):
    """Schlüssel aus dem QR-Code: nur Buchstaben A–Z und Ziffern 2–7 (Leerzeichen werden entfernt)."""
    s = re.sub(r"\s+", "", schluessel or "").upper()
    if not re.fullmatch(r"[A-Z2-7]{16,64}", s):
        raise UntisFehler("Der Schlüssel sieht nicht richtig aus – er steht unter dem QR-Code (16 Zeichen, A–Z und 2–7).")
    return s


def zugang_speichern(benutzer, schluessel, server=None, schule=None):
    """Schreibt die Zugangsdaten so, dass nur der Kalender-Benutzer sie lesen kann (Rechte 600)."""
    daten = {"server": (server or STANDARD["server"]).strip().removeprefix("https://").split("/")[0],
             "schule": (schule or STANDARD["schule"]).strip(),
             "benutzer": benutzer.strip(), "schluessel": schluessel_pruefen(schluessel)}
    pfad = _zugang_datei()
    pfad.parent.mkdir(parents=True, exist_ok=True)
    neu = pfad.with_suffix(".neu")
    fd = os.open(neu, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(daten, f)
    os.chmod(neu, 0o600)
    os.replace(neu, pfad)
    return daten


def benutzer_verdeckt(benutzer):
    """„mustermann.m…@web.de“ → „sch…@web.de“ – damit man sieht, welcher Zugang drin ist."""
    if not benutzer:
        return ""
    name, at, rest = benutzer.partition("@")
    return f"{name[:3]}…{at}{rest}" if at else f"{name[:3]}…"


# ----------------------------------------------------------------------------------------------- Anmeldung
def einmal_code(schluessel, zeit=None):
    """Einmal-Code (TOTP, 6 Ziffern, 30 Sekunden) aus dem Schlüssel – genau wie es die Untis-App macht."""
    k = base64.b32decode(schluessel.upper() + "=" * (-len(schluessel) % 8))
    h = hmac.new(k, struct.pack(">Q", int((time.time() if zeit is None else zeit) // 30)), hashlib.sha1).digest()
    o = h[-1] & 15
    return str((struct.unpack(">I", h[o:o + 4])[0] & 0x7FFFFFFF) % 1_000_000).zfill(6)


class Sitzung:
    """Eine Verbindung zu WebUntis. Jede Anfrage bringt einen frischen Einmal-Code mit."""

    def __init__(self, zugang=None):
        import requests
        self.z = zugang or zugang_lesen()
        if not self.z:
            raise UntisFehler("WebUntis ist noch nicht eingerichtet (Einstellungen → WebUntis).")
        self.http = requests.Session()
        self.http.headers["User-Agent"] = "Familienkalender"

    def rpc(self, methode, params):
        jetzt = time.time()
        p = dict(params, auth={"clientTime": int(jetzt * 1000), "user": self.z["benutzer"],
                               "otp": einmal_code(self.z["schluessel"], jetzt)})
        url = f"https://{self.z['server']}/WebUntis/jsonrpc_intern.do"
        try:
            r = self.http.post(url, params={"m": methode, "school": self.z["schule"], "v": "i2.2"},
                               json={"id": "familie", "method": methode, "params": [p], "jsonrpc": "2.0"}, timeout=30)
            r.raise_for_status()
            antwort = r.json()
        except UntisFehler:
            raise
        except Exception as e:
            raise UntisFehler(f"WebUntis ist gerade nicht erreichbar ({str(e)[:80]}).") from e
        if "error" in antwort:
            text = str(antwort["error"].get("message", ""))
            if "authenticat" in text.lower() or antwort["error"].get("code") in (-8504, -8520, -8998):
                raise UntisFehler("Anmeldung bei WebUntis klappt nicht – bitte Benutzer und Schlüssel neu eintragen.")
            raise UntisFehler(f"WebUntis meldet: {text[:120]}")
        return antwort.get("result") or {}

    def kinder(self):
        """Kinder dieses Eltern-Zugangs: [{'id', 'vorname', 'nachname'}]; Schüler-Zugang: nur man selbst."""
        u = self.rpc("getUserData2017", {}).get("userData", {})
        kinder = [{"id": int(k["id"]), "vorname": k.get("firstName") or "", "nachname": k.get("lastName") or ""}
                  for k in u.get("children") or []]
        if not kinder and u.get("elemType") == "STUDENT":
            kinder = [{"id": int(u["elemId"]), "vorname": u.get("displayName") or "", "nachname": ""}]
        return kinder

    def hausaufgaben(self, kind_id, von, bis):
        """Hausaufgaben (homeWorks + lessonsById mit subjectId) – fällig zwischen von und bis."""
        return self.rpc("getHomeWork2017", {"id": int(kind_id), "type": "STUDENT", "startDate": von.isoformat(),
                                            "endDate": bis.isoformat()})

    def stundenplan(self, kind_id, von, bis):
        return self.rpc("getTimetable2017", {"id": int(kind_id), "type": "STUDENT", "startDate": von.isoformat(),
                                             "endDate": bis.isoformat(), "masterDataTimestamp": 0,
                                             "timetableTimestamp": 0, "timetableTimestamps": []})


# ----------------------------------------------------------------------------------------------- Termine bauen
def _fach_kurz(s):
    if not s:
        return "Unterricht"
    if s.get("name") in KURZ:
        return KURZ[s["name"]]
    lang = (s.get("longName") or "").strip()
    lang = re.sub(r"\s*\(.*?\)|\s+ab Klasse.*|\s+Klasse \d+.*", "", lang).strip()
    return lang or s.get("name") or "Unterricht"


def _lehrer_kurz(t):
    """„Berger, Anna“ → „Berger“, „Keller Tom“ → „Keller“, „von der Linde, Paul“ → „von der Linde“."""
    if not t:
        return ""
    nach = (t.get("lastName") or "").strip()
    if "," in nach:
        return nach.split(",")[0].strip()
    return nach.split(" ")[0] if nach else (t.get("name") or "")


def _lehrer_lang(t):
    if not t:
        return ""
    nach = (t.get("lastName") or "").strip()
    if "," in nach:
        n, v = [x.strip() for x in nach.split(",", 1)]
        return f"{v} {n}".strip()
    return nach or t.get("name") or ""


def _zeit(text):
    """WebUntis schreibt „2026-11-24T08:00Z“ – das ist trotz „Z“ die Uhrzeit an der Schule."""
    return datetime.strptime(text[:16], "%Y-%m-%dT%H:%M")


def termine_bauen(qid, ergebnis, link="", haus_im_titel=True):
    """Aus der Antwort von getTimetable2017 die Kalenderzeilen machen:
    (quelle_id, titel, ort, start, ende, ganztaegig, beschreibung, url). Reine Rechnung, ohne Netz."""
    md = ergebnis.get("masterData") or {}
    fach = {x["id"]: x for x in md.get("subjects", [])}
    lehrer = {x["id"]: x for x in md.get("teachers", [])}
    raum = {x["id"]: x for x in md.get("rooms", [])}
    zeilen = []
    for p in (ergebnis.get("timetable") or {}).get("periods", []):
        try:
            start, ende = _zeit(p["startDateTime"]), _zeit(p["endDateTime"])
        except (KeyError, ValueError):
            continue
        tag = start.date().isoformat()
        fae, leh, rae, alt_leh, alt_rae = None, [], [], [], []
        for e in p.get("elements", []):
            typ, eid, org = e.get("type"), e.get("id"), e.get("orgId")
            if typ == "SUBJECT":
                fae = fach.get(eid) or fae
            elif typ == "TEACHER":
                if eid in lehrer:
                    leh.append(lehrer[eid])
                if org not in (None, eid) and org in lehrer:
                    alt_leh.append(lehrer[org])
            elif typ == "ROOM":
                if eid in raum:
                    rae.append(raum[eid])
                if org not in (None, eid) and org in raum:
                    alt_rae.append(raum[org])
        status = set(p.get("is") or [])
        text = p.get("text") or {}
        pruefung = p.get("exam") or None
        hausaufgaben = [h for h in p.get("homeWorks") or [] if (h.get("endDate") or "")[:10] == tag and h.get("text")]

        f_kurz = _fach_kurz(fae)
        raeume = ", ".join(r.get("name", "") for r in rae if r.get("name"))
        lehrer_k = ", ".join(x for x in (_lehrer_kurz(t) for t in leh) if x and x != "---")
        zeichen = []
        if "CANCELLED" in status:
            zeichen.append("❌ Entfällt:")
        elif alt_leh or alt_rae or "SUBSTITUTION" in status or "IRREGULAR" in status or "ADDITIONAL" in status:
            zeichen.append("🔄")
        if pruefung or "EXAM" in status:
            zeichen.append("📝")
        if hausaufgaben and haus_im_titel:
            zeichen.append("🏠")
        titel = " ".join(zeichen + [" · ".join(x for x in (f_kurz, raeume, lehrer_k) if x)])

        # Beschreibung nur, wenn es etwas Besonderes gibt – dann zeigt der Kalender 📝 am Termin
        besonders = []
        if "CANCELLED" in status:
            besonders.append("❌ Die Stunde fällt aus.")
        if alt_leh:
            neu = ", ".join(_lehrer_lang(t) for t in leh if t.get("name") != "---") or "ohne Lehrkraft"
            besonders.append(f"🔄 Vertretung: {neu} (statt {', '.join(_lehrer_lang(t) for t in alt_leh)})")
        if alt_rae:
            besonders.append(f"🔄 Raumwechsel: {raeume or '?'} (statt {', '.join(r.get('name', '') for r in alt_rae)})")
        if pruefung:
            teile = ((pruefung.get("examtype") or "").strip(), (pruefung.get("name") or "").strip(),
                     (pruefung.get("text") or "").strip())
            besonders.append("📝 " + " – ".join(dict.fromkeys(x for x in teile if x)))   # ohne Doppeltes
        for h in hausaufgaben:
            besonders.append(f"🏠 Hausaufgabe (bis heute): {h['text'].strip()}")
        for schl, name in (("substitution", "Vertretungstext"), ("info", "Info"), ("lesson", "Zur Stunde")):
            if (text.get(schl) or "").strip():
                besonders.append(f"ℹ️ {name}: {text[schl].strip()}")
        beschreibung = ""
        if besonders:
            grund = [f"Fach: {(fae or {}).get('longName') or f_kurz}" + (f" ({fae['name']})" if fae and fae.get("name") else ""),
                     f"Zeit: {start:%H:%M}–{ende:%H:%M} Uhr"]
            if raeume:
                grund.append(f"Raum: {raeume}")
            if leh:
                grund.append("Lehrer: " + ", ".join(_lehrer_lang(t) for t in leh if t.get("name") != "---"))
            beschreibung = "\n".join(besonders + [""] + grund)[:4000]
        zeilen.append((qid, titel[:200], "", start.strftime("%Y-%m-%dT%H:%M"), ende.strftime("%Y-%m-%dT%H:%M"), 0,
                       beschreibung, link))
    zeilen.sort(key=lambda z: (z[3], z[1]))
    return zeilen


# ----------------------------------------------------------------------------------------------- Hausaufgaben
def hausaufgaben_liste(ha_ergebnis, master=None):
    """Aus getHomeWork2017: [{'id','faellig','fach','text','seit'}] – erledigte und leere weg, nach Datum sortiert."""
    fach = {x["id"]: x for x in (master or {}).get("subjects", [])}
    stunden = (ha_ergebnis or {}).get("lessonsById") or {}
    raus = []
    for h in (ha_ergebnis or {}).get("homeWorks") or []:
        text = (h.get("text") or "").strip()
        faellig = (h.get("endDate") or "")[:10]
        if not text or not faellig or h.get("completed"):
            continue
        st = stunden.get(str(h.get("lessonId"))) or stunden.get(h.get("lessonId")) or {}
        raus.append({"id": int(h.get("id") or 0), "faellig": faellig, "fach": _fach_kurz(fach.get(st.get("subjectId"))),
                     "text": text, "seit": (h.get("startDate") or "")[:10]})
    raus.sort(key=lambda x: (x["faellig"], x["fach"], x["id"]))
    return raus


def ha_termine(qid, liste, link=""):
    """Je Hausaufgabe ein ganztägiger Eintrag – seit 25.11.2026 (Wunsch Papa) EINEN TAG VOR dem Fälligkeitstag, damit sie
    am Abend vorher auffällt: „⚠️ Für morgen: Mathematik: Mini-Test …“ (ganzer Text beim Antippen)."""
    from datetime import date, timedelta
    zeilen = []
    for h in liste:
        try:
            vortag = (date.fromisoformat(h["faellig"]) - timedelta(days=1)).isoformat()
        except ValueError:
            continue
        erste = h["text"].splitlines()[0].strip()
        kurz = erste if len(erste) <= 60 else erste[:57].rstrip() + "…"
        seit = f"\n\nAufgegeben am {h['seit'][8:10]}.{h['seit'][5:7]}." if h.get("seit") else ""
        beschr = f"🏠 Hausaufgabe {h['fach']} – fällig {h['faellig'][8:10]}.{h['faellig'][5:7]}.\n\n{h['text']}{seit}"
        zeilen.append((qid, f"⚠️ Für morgen: {h['fach']}: {kurz}"[:200], "", f"{vortag}T00:00", f"{vortag}T23:59", 1,
                       beschr[:4000], link))
    return zeilen


def _ha_tabelle(con):
    con.execute("CREATE TABLE IF NOT EXISTS webuntis_hausaufgaben (quelle_id INTEGER, ha_id INTEGER, faellig TEXT, "
                "fach TEXT, text TEXT, PRIMARY KEY (quelle_id, ha_id))")


def _ha_merken(con, qid, liste):
    """Für die Erinnerung (läuft jede Minute ohne WebUntis-Abruf): aktueller Stand der Hausaufgaben dieses Kindes."""
    _ha_tabelle(con)
    con.execute("DELETE FROM webuntis_hausaufgaben WHERE quelle_id = ?", (qid,))
    con.executemany("INSERT OR REPLACE INTO webuntis_hausaufgaben (quelle_id, ha_id, faellig, fach, text) VALUES (?, ?, ?, ?, ?)",
                    [(qid, h["id"], h["faellig"], h["fach"], h["text"]) for h in liste])


ERINNERN_AB = 17   # Uhr – nur noch Rückfall, wenn keine Uhrzeit eingestellt ist (siehe erinnern_um)

# 22.11.2026 (Wunsch): Erinnerung einstellbar
#   - Uhrzeit für alle: Einstellung webuntis_erinnern_um („HH:MM“, Standard 17:00; Papa: 16:30)
#   - Vorlauf je Kind 1–5 Tage: webuntis_vorlauf_q<ID> (Standard 1). Erinnert wird an JEDEM Tag ab dem Vorlauf bis
#     zum Vortag (bei 2 also „Übermorgen fällig“ und „Morgen fällig“).
#   - Tests/Arbeiten: täglich ab 5 Tage vorher (bzw. ab dem Tag, an dem sie bekannt werden) – mit Themen, wenn die
#     Lehrkraft welche eingetragen hat. Erkannt: Klassenarbeiten im Stundenplan (📝) und Hausaufgaben mit „Test“,
#     „Arbeit“, „Klausur“ … im Text.
VORLAUF_MAX = 5
TEST_TAGE = 5
TEST_WORTE = re.compile(r"(?i)(test|klassenarbeit|\barbeit\b|klausur|lernkontrolle|\blzk\b|vokabel(?:test|abfrage)|leistungs(?:kontrolle|überprüfung))")


def erinnern_um(con):
    """Uhrzeit (Stunde, Minute) der täglichen Erinnerung."""
    w = _einst(con, "webuntis_erinnern_um") or ""
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", w.strip())
    if m and int(m.group(1)) < 24 and int(m.group(2)) < 60:
        return int(m.group(1)), int(m.group(2))
    return ERINNERN_AB, 0


def vorlauf(con, qid):
    try:
        return max(1, min(VORLAUF_MAX, int(_einst(con, f"webuntis_vorlauf_q{int(qid)}") or 1)))
    except (TypeError, ValueError):
        return 1


def _wann(tage):
    return "Morgen fällig" if tage == 1 else "Übermorgen fällig" if tage == 2 else f"In {tage} Tagen fällig"


def ist_test(text):
    return bool(TEST_WORTE.search(text or ""))


def _pruefungen(con, qid, ab, bis):
    """Klassenarbeiten aus dem Stundenplan (📝 im Titel): [{'schl','tag','fach','themen'}]."""
    raus = []
    for z in con.execute("SELECT start, titel, beschreibung FROM externe_termine WHERE quelle_id = ? AND ganztaegig = 0 "
                         "AND titel LIKE '%📝%' AND substr(start, 1, 10) BETWEEN ? AND ?", (qid, ab, bis)).fetchall():
        titel = re.sub(r"^(?:❌ Entfällt:|🔄|📝|🏠|\s)+", "", z[1] or "").strip()
        fach = titel.split(" · ")[0] or "Klassenarbeit"
        themen = next((l[2:].strip() for l in (z[2] or "").splitlines() if l.startswith("📝 ")), "")
        raus.append({"schl": f"st|{z[0]}", "tag": z[0][:10], "fach": fach, "themen": themen})
    return raus


def ha_erinnern(senden, kanaele, jetzt=None):
    """Täglich ab der eingestellten Uhrzeit: Hausaufgaben ab Vorlauf (1–5 Tage) und Tests/Arbeiten ab 5 Tage vorher –
    je Sache, Empfänger und Tag genau eine ntfy-Nachricht.
    senden(titel, text, wichtig, kanal) -> bool; kanaele = [{'id','kanal',...}]. Rückgabe: Zahl gesendeter Nachrichten."""
    import db
    jetzt = jetzt or datetime.now()
    kanal = {k["id"]: k["kanal"] for k in kanaele}
    con = db.verbindung()
    n = 0
    try:
        if (jetzt.hour, jetzt.minute) < erinnern_um(con):
            return 0
        heute = jetzt.date()
        _ha_tabelle(con)
        con.execute("CREATE TABLE IF NOT EXISTS ntfy_gesendet (schluessel TEXT PRIMARY KEY, "
                    "zeit TEXT DEFAULT (datetime('now','localtime')))")

        def schicken(schl, titel, text, empf):
            nonlocal n
            for pid in empf:
                k = f"{schl}|{pid}|{heute.isoformat()}"   # je Tag eine Nachricht
                if pid not in kanal or con.execute("SELECT 1 FROM ntfy_gesendet WHERE schluessel = ?", (k,)).fetchone():
                    continue
                if senden(titel, text[:900], False, kanal[pid]):
                    con.execute("INSERT OR IGNORE INTO ntfy_gesendet (schluessel) VALUES (?)", (k,))
                    n += 1

        for q in con.execute("SELECT * FROM kalender_quellen WHERE url LIKE ?", (PRAEFIX + "%",)).fetchall():
            empf = ntfy_empfaenger(con, q["id"])
            if not empf:
                continue
            wer = con.execute("SELECT name FROM personen WHERE id = ?", (q["person_id"],)).fetchone() if q["person_id"] else None
            name = wer[0].split()[0] if wer else q["name"].replace("WebUntis ", "")
            vl = vorlauf(con, q["id"])
            bis = (heute + timedelta(days=max(vl, TEST_TAGE))).isoformat()
            for h in con.execute("SELECT * FROM webuntis_hausaufgaben WHERE quelle_id = ? AND faellig > ? AND faellig <= ? "
                                 "ORDER BY faellig, fach", (q["id"], heute.isoformat(), bis)).fetchall():
                tage = (date.fromisoformat(h["faellig"]) - heute).days
                if ist_test(h["text"]):
                    if tage <= TEST_TAGE:
                        schicken(f"wu_ha|{h['ha_id']}|{h['faellig']}", f"📝 {_wann(tage)} – Test/Arbeit ({name}): {h['fach']}",
                                 h["text"], empf)
                elif tage <= vl:
                    schicken(f"wu_ha|{h['ha_id']}|{h['faellig']}", f"🏠 {_wann(tage)} ({name}): {h['fach']}", h["text"], empf)
            for t in _pruefungen(con, q["id"], (heute + timedelta(days=1)).isoformat(), (heute + timedelta(days=TEST_TAGE)).isoformat()):
                tage = (date.fromisoformat(t["tag"]) - heute).days
                text = ("Themen: " + t["themen"]) if t["themen"] else "Themen: noch nicht eingetragen."
                schicken(f"wu_ex|{q['id']}|{t['schl']}", f"📝 {_wann(tage)} – Klassenarbeit ({name}): {t['fach']}", text, empf)
        con.commit()
    finally:
        con.close()
    return n


# ----------------------------------------------------------------------------------------------- Quellen
def quelle_url(schule, kind_id):
    return f"{PRAEFIX}{schule}/{int(kind_id)}"


def kind_aus_url(url):
    """„webuntis://schule/1001“ → 1001, sonst None."""
    m = re.fullmatch(re.escape(PRAEFIX) + r"[^/]+/(\d+)", (url or "").strip())
    return int(m.group(1)) if m else None


def _einst(con, schl):
    z = con.execute("SELECT wert FROM einstellungen WHERE schluessel = ?", (schl,)).fetchone()
    return z[0] if z else None


def ist_aus(con, qid):
    """Stundenplan dieses Kindes aus?"""
    return _einst(con, f"webuntis_aus_q{int(qid)}") == "1"


def ha_an(con, qid):
    """Hausaufgaben als eigene Einträge? (ohne Eintrag: an)"""
    return _einst(con, f"webuntis_ha_q{int(qid)}") != "0"


def ntfy_empfaenger(con, qid):
    """Personen-IDs, die am Vortag eine Hausaufgaben-Erinnerung bekommen (leer = Erinnerung aus)."""
    try:
        return [int(x) for x in json.loads(_einst(con, f"webuntis_ntfy_q{int(qid)}") or "[]")]
    except (ValueError, TypeError):
        return []


def einstellen(con, qid, ha=None, empfaenger=None, vorlauf_tage=None):
    if vorlauf_tage is not None:   # 22.11.2026: 1–5 Tage vorher erinnern
        con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)",
                    (f"webuntis_vorlauf_q{int(qid)}", str(max(1, min(VORLAUF_MAX, int(vorlauf_tage))))))
    if ha is not None:
        con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)",
                    (f"webuntis_ha_q{int(qid)}", "1" if ha else "0"))
    if empfaenger is not None:
        con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)",
                    (f"webuntis_ntfy_q{int(qid)}", json.dumps(sorted({int(x) for x in empfaenger}))))
    con.commit()


def schalten(con, qid, an):
    """Stundenplan eines Kindes an/aus. Aus = die Stunden verschwinden sofort (Hausaufgaben bleiben, wenn an)."""
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)",
                (f"webuntis_aus_q{int(qid)}", "0" if an else "1"))
    if not an:
        con.execute("DELETE FROM externe_termine WHERE quelle_id = ? AND ganztaegig = 0", (int(qid),))
        con.execute("UPDATE kalender_quellen SET anzahl = (SELECT count(*) FROM externe_termine WHERE quelle_id = ?), "
                    "fehler = NULL WHERE id = ?", (int(qid), int(qid)))
    con.commit()


def _zeilen_speichern(con, qid, zeilen):
    """Nur schreiben, wenn sich etwas geändert hat – sonst frischt der Kiosk alle 30 Minuten grundlos auf."""
    # 29.11.2026 (E1): ganze Zeilen sortiert vergleichen (bei gleichem Start+Titel war die Reihenfolge zufällig)
    kern_abgleich.externe_ersetzen(con, qid, zeilen)
    con.execute("UPDATE kalender_quellen SET letzte_aktualisierung = datetime('now','localtime'), fehler = NULL, "
                "anzahl = ? WHERE id = ?", (len(zeilen), qid))
    con.commit()


def sync_quelle(con, q, sitzung=None, heute=None):
    """Eine WebUntis-Quelle (ein Kind) neu holen: Stunden (wenn an), Hausaufgaben als Einträge (wenn an) und den
    Hausaufgaben-Stand für die Erinnerung. Bei Fehlern bleiben die bisherigen Einträge stehen."""
    stunden, ha, erinnern = not ist_aus(con, q["id"]), ha_an(con, q["id"]), bool(ntfy_empfaenger(con, q["id"]))
    if not (stunden or ha or erinnern):
        _zeilen_speichern(con, q["id"], [])
        return f"{q['name']}: ausgeschaltet – nichts im Kalender."
    kind = kind_aus_url(q["url"])
    try:
        if kind is None:
            raise UntisFehler("Unbekannte WebUntis-Adresse.")
        s = sitzung or Sitzung()
        heute = heute or date.today()
        von, bis = heute - timedelta(days=TAGE_ZURUECK), heute + timedelta(days=TAGE_VOR)
        erg = s.stundenplan(kind, von, bis)
        link = f"https://{s.z['server']}/WebUntis/?school={s.z['schule']}#/basic/timetable"
        zeilen = termine_bauen(q["id"], erg, link, haus_im_titel=not ha) if stunden else []
        teile = [f"{len(zeilen)} Schulstunden"] if stunden else []
        if ha or erinnern:
            liste = hausaufgaben_liste(s.hausaufgaben(kind, von, bis), erg.get("masterData"))
            _ha_merken(con, q["id"], liste)
            if ha:
                zeilen += ha_termine(q["id"], liste, link)
                teile.append(f"{len(liste)} Hausaufgaben")
        zeilen.sort(key=lambda z: (z[3], z[1]))
        _zeilen_speichern(con, q["id"], zeilen)
        return f"{q['name']}: " + (" und ".join(teile) or "Hausaufgaben für die Erinnerung") + " geladen."
    except UntisFehler as e:
        con.execute("UPDATE kalender_quellen SET fehler = ? WHERE id = ?", (str(e)[:200], q["id"]))
        con.commit()
        return f"{q['name']}: {e}"


def einrichten(con, sitzung=None):
    """Nach dem Speichern des Zugangs: für jedes Kind eine Quelle anlegen (falls noch nicht da) und der Person
    mit dem gleichen ersten Vornamen zuordnen (WebUntis „Lena“ → Person „Lena“, „Max“ → „Max“).
    Rückgabe: Liste der Quellen-IDs (neu und schon vorhanden)."""
    s = sitzung or Sitzung()
    leute = con.execute("SELECT id, name FROM personen WHERE coalesce(archiviert, 0) = 0").fetchall()
    ids = []
    for k in s.kinder():
        url = quelle_url(s.z["schule"], k["id"])
        z = con.execute("SELECT id FROM kalender_quellen WHERE url = ?", (url,)).fetchone()
        if z:
            ids.append(z[0])
            continue
        vor = (k["vorname"].split() or [""])[0].lower()
        pid = next((p[0] for p in leute if vor and (p[1].split() or [""])[0].lower() == vor), None)
        name = f"WebUntis {k['vorname'].split()[0] if k['vorname'] else k['id']}"
        ids.append(con.execute("INSERT INTO kalender_quellen (name, url, person_id) VALUES (?, ?, ?)",
                               (name, url, pid)).lastrowid)
    con.commit()
    return ids


def quellen(con):
    """Alle WebUntis-Quellen mit Person und An/Aus – für die Seite /webuntis."""
    zeilen = con.execute(
        "SELECT q.*, p.name AS pname, p.emoji AS pemoji FROM kalender_quellen q LEFT JOIN personen p "
        "ON p.id = q.person_id WHERE q.url LIKE ? ORDER BY q.name", (PRAEFIX + "%",)).fetchall()
    return [dict(z, aus=ist_aus(con, z["id"]), ha=ha_an(con, z["id"]), ntfy=ntfy_empfaenger(con, z["id"]), vorlauf=vorlauf(con, z["id"]),
                 kind=kind_aus_url(z["url"])) for z in zeilen]


if __name__ == "__main__":   # Probe von Hand:  python webuntis.py
    import db
    c = db.verbindung()
    for q in quellen(c):
        print(sync_quelle(c, q))
    c.close()

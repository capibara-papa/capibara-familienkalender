"""Termine eines Zeitraums – Serienregel an genau einer Stelle (Phase D2, 29.11.2026).

ZWECK
    Hier steht, an welchen Tagen ein Termin stattfindet (Wiederholungen,
    Ferienpause, einzeln gelöschte Serientage), und eine gemeinsame Abfrage
    "alle Termine von ... bis ...". Bisher rechnete jede Seite selbst.

SCHNITTSTELLE
    termin_tage(rt, von, bis, con, std_land, vorrat=None) -> [date]
        Alle Tage zwischen `von` und `bis` (je einschließlich), an denen der
        Termin `rt` (Zeile aus "termine" mit pland) stattfindet.
        `vorrat` (aus ferien_und_ausnahmen) spart Abfragen, Ergebnis gleich.
    termin_entfaellt(con, termin_id, iso_d) -> bool
        Ist dieser eine Tag der Serie einzeln gelöscht?
    ferien_und_ausnahmen(con) -> dict
        Ferien und gelöschte Serientage einmal vorladen (für viele termin_tage-Aufrufe).
    termine_zeitraum(von, bis, *, con=None, person=None, familie_mit=True,
                     nur_mit_uhrzeit=False, mit_extern=True, ohne_muell=False,
                     ohne_ha_hinweis=False, nur_mit_erinnerung=False, mit_original=False) -> [dict]
        Alle Termine zwischen `von` und `bis` (date), nach start sortiert.
        Jeder Eintrag: alle Spalten der Zeile + pname/pfarbe/pemoji/pland,
          start/ende   bei Serien auf den Tag gesetzt (wie die Wochenansicht),
          datum        "JJJJ-MM-TT" (Tag des Eintrags),
          art          "t" = eigener Termin, "e" = eingebundener Kalender,
          personen     [person_id ...] (termin_personen, sonst person_id, sonst []),
          bei "e" zusätzlich quelle_id, qname, qart (Art des Kalenders).
        Filter:
          person            nur Einträge dieser Person ...
          familie_mit       ... plus Einträge ohne Person (Familie)
          nur_mit_uhrzeit   ganztägige weglassen
          mit_extern        eingebundene Kalender mitnehmen
          ohne_muell        Einträge aus Müll-Kalendern (qart 'muell') weglassen
          ohne_ha_hinweis   "⚠️ Für morgen:"-Einträge (HA_ANFANG) weglassen
          nur_mit_erinnerung nur eigene Termine mit Erinnerung
          mit_original      eigene Termine bekommen zusätzlich start_original/ende_original
                            (Zeiten der Zeile vor dem Setzen auf den Serientag, z. B. für die Dauer)
    HA_ANFANG
        Anfang der WebUntis-Hausaufgaben-Einträge ("⚠️ Für morgen:").

REGELN
    - Importiert NUR `db` und `kern_einstellungen` (kein app, kein bereich_*,
      kein neu_funktionen) – damit `import kern_termine` allein geht.
    - Die Regeln sind genau die der Wochenansicht (app.woche). Seit 30.11.2026
      nutzt die Wochenansicht termin_tage (mit vorrat) selbst – keine eigene Kopie
      mehr; Änderungen an der Serienregel nur noch HIER.
    - Keine Aufbereitung für die Anzeige (Müll-Tonnen, Wegzeiten, Dienstfolgen):
      das machen die Seiten selbst (_ext_aufbereiten/_termine_aufbereiten).
    - Ein übergebenes `con` wird nie geschlossen; eine selbst geholte
      Verbindung wird mit close() zurückgegeben.
    - Nur lesen.
    - Ein Termin, dessen Serie sich nicht ausrechnen lässt (z. B. kaputte Wochentage), wird übersprungen
      und mit print("kern_termine: Termin übersprungen: …") gemeldet – der Rest kommt weiter (D3).
    TODO (Papa-Entscheidung offen): alle_n_tage (intervall_tage) und
    verschobene Serientage (termin_ausnahmen art='verschoben') sind NICHT
    eingebaut – die Wochenansicht kennt sie bisher auch nicht.
"""
from datetime import date, timedelta

import db
import kern_einstellungen

HA_ANFANG = "⚠️ Für morgen:"


def termin_entfaellt(con, termin_id, iso_d):
    """test003: einzelner Tag einer Serie gelöscht?"""
    return con.execute("SELECT 1 FROM termin_ausnahmen WHERE termin_id = ? AND datum = ? AND art = 'entfaellt'",
                       (termin_id, iso_d)).fetchone() is not None


def ferien_und_ausnahmen(con):
    """Ferien (je Land) und einzeln gelöschte Serientage einmal laden – gleiche Bedingungen wie die Einzelabfragen."""
    ferien = {}
    for z in con.execute("SELECT land, start, ende FROM ferien WHERE art = 'ferien' "
                         "AND land IS NOT NULL AND start IS NOT NULL AND ende IS NOT NULL"):
        ferien.setdefault(z[0], []).append((z[1], z[2]))
    weg = {(z[0], z[1]) for z in con.execute("SELECT termin_id, datum FROM termin_ausnahmen WHERE art = 'entfaellt'")}
    return {"ferien": ferien, "entfaellt": weg}


def _in_ferien(con, land, iso_d, vorrat):
    if vorrat is None:
        return con.execute("SELECT 1 FROM ferien WHERE land = ? AND art = 'ferien' "
                           "AND start <= ? AND ende >= ?", (land, iso_d, iso_d)).fetchone() is not None
    return any(s <= iso_d and e >= iso_d for s, e in vorrat["ferien"].get(land, ()))


def _entfaellt(con, termin_id, iso_d, vorrat):
    if vorrat is None:
        return termin_entfaellt(con, termin_id, iso_d)
    return (termin_id, iso_d) in vorrat["entfaellt"]


def termin_tage(rt, von, bis, con, std_land, vorrat=None):
    """Alle Tage zwischen von und bis, an denen der Termin stattfindet."""
    s0 = date.fromisoformat(rt["start"][:10])
    if not rt["wiederholung"]:
        return [s0] if von <= s0 <= bis else []
    wt = [int(x) for x in (rt["wochentage"] or "").split(",") if x != ""] or [s0.weekday()]
    tage = []
    d = von
    while d <= bis:
        iso_d = d.isoformat()
        if d >= s0 and not (rt["wiederholung_bis"] and iso_d > rt["wiederholung_bis"]):
            w = rt["wiederholung"]
            if w == "taeglich":
                ok = True
            elif w == "woechentlich":
                ok = d.weekday() in wt
            elif w == "zweiwoechentlich":
                diff = (d - timedelta(days=d.weekday())) - (s0 - timedelta(days=s0.weekday()))
                ok = d.weekday() in wt and (diff.days // 7) % 2 == 0
            elif w == "monatlich":
                ok = d.day == s0.day
            elif w == "jaehrlich":
                ok = d.month == s0.month and d.day == s0.day
            else:
                ok = False
            if ok and rt["ferien_pausieren"]:
                land = rt["pland"] or std_land
                if _in_ferien(con, land, iso_d, vorrat):
                    ok = False
            if ok and "id" in rt.keys() and _entfaellt(con, rt["id"], iso_d, vorrat):   # test003: einzeln gelöscht
                ok = False
            if ok:
                tage.append(d)
        d += timedelta(days=1)
    return tage


def _termin_personen(con):
    """{termin_id: [person_id ...]} – gleiche Reihenfolge wie die Wochenansicht (rolle, name)."""
    tp = {}
    try:
        for z in con.execute("SELECT tp.termin_id, tp.person_id FROM termin_personen tp JOIN personen p "
                             "ON p.id = tp.person_id ORDER BY p.rolle, p.name"):
            tp.setdefault(z[0], []).append(z[1])
    except Exception:
        tp = {}
    return tp


def _eigene_termine(con, von, bis, std_land, mit_original=False):
    """Eigene Termine (Tabelle termine) mit allen Serientagen – wie die Wochenansicht."""
    a, b = von.isoformat(), bis.isoformat()
    sel = ("SELECT t.*, p.name AS pname, p.farbe AS pfarbe, p.emoji AS pemoji, p.ferien_land AS pland "
           "FROM termine t LEFT JOIN personen p ON p.id = t.person_id ")
    aus = [dict(z) for z in con.execute(sel + "WHERE substr(t.start,1,10) BETWEEN ? AND ?", (a, b)).fetchall()
           if not z["wiederholung"]]
    serien = con.execute(sel + "WHERE length(t.wiederholung) > 0 AND substr(t.start,1,10) <= ? "
                         "AND (t.wiederholung_bis IS NULL OR length(t.wiederholung_bis) = 0 OR t.wiederholung_bis >= ?)",
                         (b, a)).fetchall()
    vorrat = ferien_und_ausnahmen(con)
    for rt in serien:
        rt = dict(rt)
        try:   # D3: ein kaputter Termin (z. B. Wochentage nicht lesbar) darf nicht den ganzen Aufruf abstürzen lassen
            tage = termin_tage(rt, von, bis, con, std_land, vorrat)
        except Exception as fehler:   # noqa: BLE001
            print("kern_termine: Termin übersprungen:", rt.get("id"), fehler)
            continue
        for d in tage:
            iso_d = d.isoformat()
            ende = rt["ende"]
            aus.append({**rt, "start": iso_d + rt["start"][10:],
                        "ende": iso_d + ende[10:] if ende is not None else None,
                        "start_original": rt["start"], "ende_original": ende})
    tp = _termin_personen(con)
    for z in aus:
        z.setdefault("start_original", z["start"])
        z.setdefault("ende_original", z["ende"])
        if not mit_original:
            del z["start_original"], z["ende_original"]
        z["art"] = "t"
        z["datum"] = z["start"][:10]
        z["personen"] = list(tp[z["id"]]) if z["id"] in tp else ([z["person_id"]] if z["person_id"] else [])
    return aus


def _externe_termine(con, von, bis):
    """Einträge aus eingebundenen Kalendern (externe_termine), unverändert – ohne Müll-/Wegzeit-Aufbereitung."""
    zeilen = con.execute(
        "SELECT e.*, p.name AS pname, p.farbe AS pfarbe, p.emoji AS pemoji, p.ferien_land AS pland, "
        "q.name AS qname, q.art AS qart, q.person_id AS kt_q_person "
        "FROM externe_termine e JOIN kalender_quellen q ON q.id = e.quelle_id "
        "LEFT JOIN personen p ON p.id = q.person_id "
        "WHERE substr(e.start,1,10) BETWEEN ? AND ?", (von.isoformat(), bis.isoformat())).fetchall()
    aus = []
    for x in zeilen:
        z = {**dict(x), "wichtigkeit": 4, "erinnerung1_min": None, "erinnerung2_min": None}   # wie die Wochenansicht
        qp = z.pop("kt_q_person", None)
        z["art"] = "e"
        z["datum"] = (z["start"] or "")[:10]
        z["personen"] = [qp] if qp else []
        aus.append(z)
    return aus


def termine_zeitraum(von, bis, *, con=None, person=None, familie_mit=True, nur_mit_uhrzeit=False,
                     mit_extern=True, ohne_muell=False, ohne_ha_hinweis=False, nur_mit_erinnerung=False,
                     mit_original=False):
    """Alle Termine von `von` bis `bis` (je einschließlich) – Regeln wie die Wochenansicht, siehe Kopf der Datei."""
    eigene = con is None
    if eigene:
        con = db.verbindung()
    try:
        std_land = kern_einstellungen.ferienland(con=con)
        liste = _eigene_termine(con, von, bis, std_land, mit_original)
        if mit_extern and not nur_mit_erinnerung:
            liste += _externe_termine(con, von, bis)
    finally:
        if eigene:
            con.close()
    aus = []
    for z in liste:
        if person is not None and not (person in z["personen"] or (familie_mit and not z["personen"])):
            continue
        if nur_mit_uhrzeit and (z.get("ganztaegig") or len(z["start"] or "") < 16):
            continue
        if ohne_muell and z["art"] == "e" and z.get("qart") == "muell":
            continue
        if ohne_ha_hinweis and (z.get("titel") or "").startswith(HA_ANFANG):
            continue
        if nur_mit_erinnerung and (z["art"] != "t" or (z.get("erinnerung1_min") is None
                                                        and z.get("erinnerung2_min") is None)):
            continue
        aus.append(z)
    return sorted(aus, key=lambda z: z["start"] or "")

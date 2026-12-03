"""30.11.2026: Wochenansicht schneller – Ergebnis muss GENAU gleich bleiben.

WAS:    app.woche() lädt Ferien/Feiertage jetzt einmal für den ganzen Zeitraum (frei_tage statt 184 × frei_an) und rechnet
        die Serientermine über kern_termine.termin_tage mit vorgeladenem Vorrat (statt eigener Kopie mit 2 Abfragen je Tag).
WIE:    Die ALTE woche() steht hier unten als Kopie (_alt_woche). Auf denselben Daten (echte Prüfkopie + Prüf-Termine mit
        Serien, Ferienpause, Ausnahme, Nachtserie, Ganztag, mehreren Personen, Feiertag) müssen alt und neu exakt dieselben
        Daten an die Vorlage geben (Reihenfolge und alle Felder). Dazu wird render_template abgefangen – die Vorlage selbst
        wird nicht gezeichnet (die ändert gerade jemand anderes).
ZÄHLT:  Die SQL-Abfragen beider Fassungen (set_trace_callback auf jeder Verbindung aus db) – Ausgabe „ABFRAGEN …“ (pytest -s).
"""
import sqlite3
import time
from datetime import date, timedelta

from conftest import A, KOPIE  # noqa: F401


def _alt_woche():
    """Kopie von app.woche() Stand 29.11.2026 (vor dem Umbau) – gibt statt render_template die Vorlagen-Daten zurück."""
    from flask import redirect, request, url_for
    import db
    if not request.environ.get("handy_daten") and A.handy_umleiten():  # Schritt 201
        return redirect(url_for("handy"))
    try:
        versatz = int(request.args.get("w", 0))
    except ValueError:
        versatz = 0
    heute = date.today()
    montag = heute - timedelta(days=heute.weekday()) + timedelta(weeks=versatz)
    sonntag = montag + timedelta(days=6)
    montag_anzeige, sonntag_anzeige = montag, sonntag
    montag = heute
    sonntag = heute + timedelta(days=183)
    con = db.verbindung()
    zeilen = con.execute(
        "SELECT t.*, p.name AS pname, p.farbe AS pfarbe, p.emoji AS pemoji "
        "FROM termine t LEFT JOIN personen p ON p.id = t.person_id "
        "WHERE substr(t.start,1,10) BETWEEN ? AND ? ORDER BY t.start",
        (montag.isoformat(), sonntag.isoformat())).fetchall()
    wiederk = con.execute(
        "SELECT t.*, p.name AS pname, p.farbe AS pfarbe, p.emoji AS pemoji, "
        "p.ferien_land AS pland FROM termine t LEFT JOIN personen p ON p.id = t.person_id "
        "WHERE length(t.wiederholung) > 0 AND substr(t.start,1,10) <= ? "
        "AND (t.wiederholung_bis IS NULL OR length(t.wiederholung_bis) = 0 OR t.wiederholung_bis >= ?)",
        (sonntag.isoformat(), montag.isoformat())).fetchall()
    std_land = A.K.ferienland(con=con)
    zeilen = [dict(z) for z in zeilen if not z["wiederholung"]]
    for rt in wiederk:
        rt = dict(rt)
        s0 = date.fromisoformat(rt["start"][:10])
        wt = [int(x) for x in (rt["wochentage"] or "").split(",") if x != ""] or [s0.weekday()]
        for i in range((sonntag - montag).days + 1):
            d = montag + timedelta(days=i)
            iso_d = d.isoformat()
            if d < s0 or (rt["wiederholung_bis"] and iso_d > rt["wiederholung_bis"]):
                continue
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
                if con.execute("SELECT 1 FROM ferien WHERE land = ? AND art = 'ferien' "
                               "AND start <= ? AND ende >= ?", (land, iso_d, iso_d)).fetchone():
                    ok = False
            if ok and A.termin_entfaellt(con, rt["id"], iso_d):
                ok = False
            if ok:
                zeilen.append({**rt, "start": iso_d + rt["start"][10:],
                               "ende": iso_d + rt["ende"][10:]})
    ext = con.execute(
        "SELECT e.*, p.name AS pname, p.farbe AS pfarbe, p.emoji AS pemoji, q.name AS qname "
        "FROM externe_termine e JOIN kalender_quellen q ON q.id = e.quelle_id "
        "LEFT JOIN personen p ON p.id = q.person_id "
        "WHERE substr(e.start,1,10) BETWEEN ? AND ?",
        (montag.isoformat(), sonntag.isoformat())).fetchall()
    ext = A._ext_aufbereiten(con, ext)
    zeilen = sorted(
        list(zeilen) + [{**dict(x), "wichtigkeit": 4, "erinnerung1_min": None,
                         "erinnerung2_min": None} for x in ext],
        key=lambda z: z["start"])
    tp = {}
    try:
        for z in con.execute("SELECT tp.termin_id, p.name, p.emoji FROM termin_personen tp JOIN personen p "
                             "ON p.id = tp.person_id ORDER BY p.rolle, p.name"):
            tp.setdefault(z["termin_id"], []).append(z)
    except Exception:
        tp = {}
    zeilen = [dict(z) for z in zeilen]
    zeilen = A._termine_aufbereiten(zeilen)
    for z in zeilen:
        if "erstellt_von" in z and z.get("id") in tp:
            z["pnamen"] = [x["name"] for x in tp[z["id"]]]
            z["pbeschr"] = ", ".join(f"{x['emoji'] or ''} {x['name']}".strip() for x in tp[z["id"]])
    pers = con.execute(
        "SELECT name, emoji, farbe, geburtstag FROM personen "
        "WHERE coalesce(archiviert, 0) = 0 AND geburtstag IS NOT NULL AND geburtstag != ''").fetchall()
    alle = con.execute("SELECT name, emoji, farbe FROM personen WHERE coalesce(archiviert, 0) = 0 ORDER BY rolle, name").fetchall()
    con.close()
    _c = db.verbindung()
    eigene_geb = [x for x in A.alle_geburtstage(_c) if x["quelle"] == "e"]
    _c.close()
    namen = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
    tage = []
    for i in range((sonntag - montag).days + 1):
        d = montag + timedelta(days=i)
        iso = d.isoformat()
        geb = []
        for p in pers:
            if p["geburtstag"][5:10] == iso[5:10]:
                geb.append({"name": p["name"], "emoji": p["emoji"], "farbe": p["farbe"],
                            "alter": d.year - int(p["geburtstag"][0:4])})
        for x in eigene_geb:
            if x["monat"] == d.month and x["tag"] == d.day:
                geb.append({"name": x["name"], "emoji": x["emoji"], "farbe": "#e91e63", "bild": x["bild"],
                            "alter": d.year - x["jahr"] if x["jahr"] else None})
        tage.append({"datum": d, "name": namen[d.weekday()], "heute": d == heute,
                     "termine": [z for z in zeilen if z["start"][:10] == iso],
                     "geburtstage": geb, "frei": A.frei_an(iso)})
    grenze = heute.isoformat()
    con = db.verbindung()
    sql_a = ("SELECT a.*, p.name AS pname, p.emoji AS pemoji, p.farbe AS pfarbe "
             "FROM aufgaben a JOIN personen p ON p.id = a.person_id "
             "WHERE a.faellig <= ? AND (a.faellig >= ? OR (a.erledigt = 0 AND a.faellig < ?))")
    par_a = [sonntag.isoformat(), montag.isoformat(), grenze]
    if A.current_user.is_authenticated and not A.current_user.ist_eltern:
        sql_a += " AND (a.person_id = ? OR a.titel LIKE '🗑%rausstellen')"
        par_a.append(A.current_user.id)
    sql_a += " ORDER BY p.name, a.uhrzeit, a.id"
    auf = [dict(x) for x in con.execute(sql_a, par_a).fetchall()]
    sql_w = ("SELECT a.*, p.name AS pname, p.emoji AS pemoji, p.farbe AS pfarbe "
             "FROM aufgaben a JOIN personen p ON p.id = a.person_id "
             "WHERE a.erledigt = 0 AND length(a.wiederholung) > 0")
    par_w = []
    if A.current_user.is_authenticated and not A.current_user.ist_eltern:
        sql_w += " AND (a.person_id = ? OR a.titel LIKE '🗑%rausstellen')"
        par_w.append(A.current_user.id)
    for x in con.execute(sql_w, par_w).fetchall():
        for dd in A.vorschau_tage(x["faellig"], x["wiederholung"], montag, sonntag):
            v = dict(x)
            v["faellig"] = dd.isoformat()
            v["virtuell"] = True
            auf.append(v)
    con.close()
    daten = {}
    for tg in tage:
        iso = tg["datum"].isoformat()
        gruppen = {}
        for a in auf:
            if a["faellig"] == iso or (iso == grenze and a["erledigt"] == 0 and a["faellig"] < grenze):
                g = gruppen.get(a["person_id"])
                if g is None:
                    g = {"key": iso + "|" + str(a["person_id"]), "pid": a["person_id"], "name": a["pname"],
                         "emoji": a["pemoji"], "farbe": a["pfarbe"],
                         "datum": tg["datum"].strftime("%d.%m.%Y"),
                         "anzahl": 0, "offen": 0, "aufgaben": []}
                    gruppen[a["person_id"]] = g
                g["anzahl"] += 1
                if not a["erledigt"]:
                    g["offen"] += 1
                g["aufgaben"].append({
                    "id": a["id"], "titel": a["titel"],
                    "beschreibung": a["beschreibung"] or "",
                    "uhrzeit": a["uhrzeit"] or "", "punkte": a["punkte"],
                    "virtuell": bool(a.get("virtuell")),
                    "erledigt": bool(a["erledigt"]),
                    "uebersprungen": bool(a.get("uebersprungen")),
                    "muell": (a["titel"] or "").startswith("🗑") and (a["titel"] or "").endswith(" rausstellen")
                             and not a.get("virtuell"),
                    "erledigt_am": (a["erledigt_am"] or "")[11:16],
                    "ueberfaellig": a["faellig"] < iso or a["faellig"] < grenze,
                    "faellig": a["faellig"][8:10] + "." + a["faellig"][5:7] + "."})
        tg["aufgaben"] = list(gruppen.values())
        for g in tg["aufgaben"]:
            daten[g["key"]] = g
    if request.environ.get("handy_daten"):
        return {"tage": tage}
    return dict(tage=tage, daten=daten, versatz=versatz, alle=alle,
                kw=montag_anzeige.isocalendar()[1], montag=montag_anzeige, sonntag=sonntag_anzeige)


def _glatt(x):
    """sqlite3.Row → dict (rekursiv), damit alt und neu vergleichbar sind; Reihenfolge der Listen bleibt."""
    if isinstance(x, sqlite3.Row):
        return {k: _glatt(x[k]) for k in x.keys()}
    if isinstance(x, dict):
        return {k: _glatt(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_glatt(v) for v in x]
    return x


class _Zaehler:
    n = 0


def _mit_zaehlung(monkeypatch):
    import db
    orig = db._neue_verbindung

    def neue():
        c = orig()
        c.set_trace_callback(lambda _sql: setattr(_Zaehler, "n", _Zaehler.n + 1))
        return c
    monkeypatch.setattr(db, "_neue_verbindung", neue)


def _aufruf(fassung, pfad, handy=False):
    """Eine Fassung in einem frischen Seitenaufruf ausführen → (Vorlagen-Daten, Abfragen, Sekunden)."""
    umgebung = {"handy_daten": True} if handy else {}
    with A.app.test_request_context(pfad, environ_base=umgebung):
        _Zaehler.n = 0
        t0 = time.perf_counter()
        r = fassung()
        dauer = time.perf_counter() - t0
        n = _Zaehler.n
    return _glatt(r), n, dauer


def _neu_woche():
    return A.app.view_functions["woche"]()


def _verteilen_wie_vorher(zeilen, erster, letzter):
    """01.12.2026: Termine über Mitternacht werden jetzt je Tag zerlegt (test_ueber_nacht_01_12.py). Dieser Vergleich prüft
    weiter Serien/Ferien/Ausnahmen – dafür wird die Verteilung je Tag wie vorher gemacht (nur nach Start-Tag)."""
    j = {}
    for z in zeilen:
        j.setdefault(z["start"][:10], []).append(z)
    return j


def test_woche_gleich_wie_vorher(leute, monkeypatch):
    """30.11.2026: neue woche() gibt GENAU dieselben Daten an Vorlage und Handy wie die alte – mit viel weniger Abfragen."""
    monkeypatch.setattr(A, "termine_nach_tagen", _verteilen_wie_vorher)
    import kern_einstellungen
    monkeypatch.setattr(A, "render_template", lambda _vorlage, **daten: daten)   # Vorlage nicht zeichnen, nur Daten
    _mit_zaehlung(monkeypatch)
    heute = date.today()
    t = lambda n: (heute + timedelta(days=n)).isoformat()   # noqa: E731
    p = [x["id"] for x in leute["eltern"] + leute["kind"]][:3]
    p1, p3 = p[0], p[-1]
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db", timeout=20)
    std_land = kern_einstellungen.ferienland()
    land3 = con.execute("SELECT ferien_land FROM personen WHERE id = ?", (p3,)).fetchone()[0] or std_land
    tag31 = next(heute + timedelta(days=i) for i in range(62) if (heute + timedelta(days=i)).day == 31)
    neu = {}

    def termin(titel, start, ende, person=None, ganz=0, wdh=None, wt=None, wbis=None, pause=0):
        neu[titel] = con.execute(
            "INSERT INTO termine (titel, person_id, start, ende, ganztaegig, wiederholung, wochentage, wiederholung_bis, "
            "ferien_pausieren, erstellt_von) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (titel, person, start, ende, ganz, wdh, wt, wbis, pause, p1)).lastrowid
    try:
        # vorher (unveränderte Prüfkopie): gleich?
        for pfad in ("/woche", "/woche?w=1"):
            assert _aufruf(_neu_woche, pfad)[0] == _aufruf(_alt_woche, pfad)[0], pfad
        termin("Prüf-W-MoMiFr", t(-20) + "T07:30", t(-20) + "T08:00", p1, wdh="woechentlich", wt="0,2,4")
        termin("Prüf-W-Zweiwoechig", t(0) + "T16:00", t(0) + "T17:00", p3, wdh="zweiwoechentlich", wt="1,3")
        termin("Prüf-W-Am31", tag31.isoformat() + "T09:00", tag31.isoformat() + "T09:30", p1, wdh="monatlich")
        termin("Prüf-W-Jaehrlich", t(5) + "T00:00", t(5) + "T23:59", None, ganz=1, wdh="jaehrlich")
        termin("Prüf-W-Taeglich", t(0) + "T20:00", t(0) + "T20:15", p3, wdh="taeglich", wbis=t(20))
        termin("Prüf-W-Ausnahme", t(0) + "T12:00", t(0) + "T13:00", p1, wdh="woechentlich")
        con.execute("INSERT INTO termin_ausnahmen (termin_id, datum, art) VALUES (?, ?, 'entfaellt')",
                    (neu["Prüf-W-Ausnahme"], t(7)))
        termin("Prüf-W-Ferienpause", t(0) + "T08:00", t(0) + "T08:30", p3, wdh="taeglich", wbis=t(30), pause=1)
        termin("Prüf-W-FerienpauseFamilie", t(0) + "T08:10", t(0) + "T08:20", None, wdh="taeglich", wbis=t(30), pause=1)
        con.execute("INSERT INTO ferien (land, name, art, start, ende) VALUES (?, 'Prüf-W-Ferien', 'ferien', ?, ?)",
                    (land3, t(3), t(6)))
        # Ferien + Feiertag + zweite Ferien am selben Tag im Familien-Land (Reihenfolge der Kästchen je Tag)
        con.execute("INSERT INTO ferien (land, name, art, start, ende) VALUES (?, 'Prüf-W-Ferien2', 'ferien', ?, ?)",
                    (std_land, t(10), t(14)))
        con.execute("INSERT INTO ferien (land, name, art, start, ende) VALUES (?, 'Prüf-W-Ferien3', 'ferien', ?, ?)",
                    (std_land, t(12), t(16)))
        con.execute("INSERT INTO ferien (land, name, art, start, ende) VALUES (?, 'Prüf-W-Feiertag', 'feiertag', ?, ?)",
                    (std_land, t(12), t(12)))
        termin("Prüf-W-Nachtserie", t(-7) + "T22:00", t(-6) + "T01:30", p1, wdh="woechentlich")
        # schon ausgelaufene Serien lassen sich nicht wieder löschen (Grundregel 4) – daher: Serie endet heute
        termin("Prüf-W-BisHeute", t(-30) + "T10:00", t(-30) + "T11:00", p1, wdh="taeglich", wbis=t(0))
        termin("Prüf-W-Ganztag", t(2) + "T00:00", t(2) + "T23:59", p1, ganz=1)
        termin("Prüf-W-Einzel", t(4) + "T10:00", t(4) + "T11:00", p3)
        termin("Prüf-W-GleicheZeit", t(4) + "T10:00", t(4) + "T10:30", p1)   # gleiche Startzeit: Reihenfolge prüfen
        termin("Prüf-W-Mehrere", t(3) + "T15:00", t(3) + "T16:00", p1)
        for x in p:
            con.execute("INSERT INTO termin_personen (termin_id, person_id) VALUES (?, ?)", (neu["Prüf-W-Mehrere"], x))
        termin("Prüf-W-Familie", t(1) + "T18:00", t(1) + "T19:00", None)
        termin("Prüf-W-Spaeter", t(200) + "T10:00", t(200) + "T11:00", p1)   # außerhalb des halben Jahres
        con.commit()

        ergebnis = {}
        for pfad, handy in (("/woche", False), ("/woche?w=2", False), ("/woche?w=abc", False), ("/woche", True)):
            alt, n_alt, s_alt = _aufruf(_alt_woche, pfad, handy)
            neu_, n_neu, s_neu = _aufruf(_neu_woche, pfad, handy)
            assert neu_ == alt, pfad
            ergebnis[(pfad, handy)] = (n_alt, n_neu, s_alt, s_neu, neu_)
        n_alt, n_neu, s_alt, s_neu, daten = ergebnis[("/woche", False)]
        print(f"\nABFRAGEN /woche: alt={n_alt} neu={n_neu} | Zeit alt={s_alt * 1000:.0f} ms neu={s_neu * 1000:.0f} ms")
        assert n_neu < n_alt and n_neu <= n_alt // 4, (n_alt, n_neu)

        # Stichproben, damit der Vergleich nicht „leer gleich leer“ ist
        assert len(daten["tage"]) == 184
        tage = {}
        for tg in daten["tage"]:
            for z in tg["termine"]:
                if (z.get("titel") or "").startswith("Prüf-W-"):
                    tage.setdefault(z["titel"], []).append(tg["datum"].isoformat())
        assert t(7) not in tage["Prüf-W-Ausnahme"] and t(14) in tage["Prüf-W-Ausnahme"]
        assert not {t(3), t(4), t(5), t(6)} & set(tage["Prüf-W-Ferienpause"]) and t(2) in tage["Prüf-W-Ferienpause"]
        assert len(tage["Prüf-W-Taeglich"]) == 21 and tage["Prüf-W-Jaehrlich"] == [t(5)]
        assert all(x[8:10] == "31" for x in tage["Prüf-W-Am31"]) and len(tage["Prüf-W-Am31"]) >= 2
        assert all(date.fromisoformat(x).weekday() in (0, 2, 4) for x in tage["Prüf-W-MoMiFr"])
        assert all(date.fromisoformat(x).weekday() in (1, 3) for x in tage["Prüf-W-Zweiwoechig"])
        assert len(tage["Prüf-W-Nachtserie"]) >= 26 and tage["Prüf-W-BisHeute"] == [t(0)] and "Prüf-W-Spaeter" not in tage
        assert tage["Prüf-W-Familie"] == [t(1)] and tage["Prüf-W-Ganztag"] == [t(2)]
        z = next(z for tg in daten["tage"] for z in tg["termine"] if z.get("titel") == "Prüf-W-Mehrere")
        assert len(z["pnamen"]) == len(set(p))
        frei12 = next(tg["frei"] for tg in daten["tage"] if tg["datum"].isoformat() == t(12))
        assert {"Prüf-W-Ferien2", "Prüf-W-Ferien3", "Prüf-W-Feiertag"} <= {f["name"] for f in frei12}
        assert [f["art"] for f in frei12] == sorted((f["art"] for f in frei12), reverse=True)

        # frei_tage = frei_an für jeden Tag (auch leere Tage)
        with A.app.app_context():
            ft = A.frei_tage(heute, heute + timedelta(days=183))
            assert len(ft) == 184
            for i in range(184):
                iso = t(i)
                assert ft[iso] == A.frei_an(iso), iso
            assert A.frei_tage(heute, heute - timedelta(days=1)) == {}
    finally:
        for i in neu.values():
            con.execute("DELETE FROM termin_personen WHERE termin_id = ?", (i,))
            con.execute("DELETE FROM termin_ausnahmen WHERE termin_id = ?", (i,))
            con.execute("DELETE FROM termine WHERE id = ?", (i,))
        con.execute("DELETE FROM ferien WHERE name LIKE 'Prüf-W-%'")
        con.commit()
        con.close()

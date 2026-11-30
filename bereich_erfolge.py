"""
bereich_erfolge.py – 🏅 Stufen, Abzeichen und Monatsrückblick (29.11.2026; Recherche „andere Kalender“, Platz 9, Vorbild Habitica –
bewusst ohne Kleinkind-Optik: schlichte Karten, Zahlen, ein Fortschrittsring).

STUFE:     aus allen jemals verdienten Plus-Punkten. Stufe n braucht 15·n·(n−1) Punkte (2: 30, 3: 90, 4: 180, 5: 300, 6: 450 …).
ABZEICHEN: werden aus den Daten errechnet (Aufgaben, Lern-Häppchen, Routinen, Serie, Punkte im Monat, Einlösungen) und einmal
           verdient in der Tabelle abzeichen festgehalten – sie gehen nie wieder verloren.
RÜCKBLICK: je Monat und Person: Punkte, Aufgaben, Lern-Häppchen, Routinen, bester Tag, Vergleich zum Vormonat.
SEITE:     /erfolge (alle). Menü: „🙂 Für mich“.
"""
from datetime import date as _date

import app as A
import db
from flask import render_template, request
from flask_login import login_required

MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]

# (Schlüssel, Symbol, Name, Beschreibung, Art der Zählung, Ziel)
ABZEICHEN = [
    ("aufgaben10", "✅", "Anpacker", "10 Aufgaben erledigt", "aufgaben", 10),
    ("aufgaben50", "🛠", "Macher", "50 Aufgaben erledigt", "aufgaben", 50),
    ("aufgaben200", "🏗", "Profi", "200 Aufgaben erledigt", "aufgaben", 200),
    ("lernen10", "📚", "Lernprofi", "10 Lern-Häppchen geschafft", "lernen", 10),
    ("lernen50", "🎓", "Lern-Ass", "50 Lern-Häppchen geschafft", "lernen", 50),
    ("routine20", "🌅", "Routine-Held", "20 Routinen komplett", "routine", 20),
    ("serie7", "🔥", "Dranbleiber", "7 Tage am Stück alles erledigt", "serie", 7),
    ("serie30", "☄️", "Unaufhaltsam", "30 Tage am Stück alles erledigt", "serie", 30),
    ("monat100", "💯", "Hunderter", "100 Punkte in einem Monat", "monat", 100),
    ("einloesen1", "🎁", "Belohnt", "Die erste Belohnung eingelöst", "einloesen", 1),
    ("stufe5", "⭐", "Stufe 5", "Stufe 5 erreicht", "stufe", 5),
    ("stufe10", "🌟", "Stufe 10", "Stufe 10 erreicht", "stufe", 10),
]


def stufe(punkte):
    """{'stufe', 'punkte', 'von', 'bis', 'prozent'} – Stufe n ab 15·n·(n−1) Punkten."""
    n = 1
    while 15 * (n + 1) * n <= punkte:
        n += 1
    von, bis = 15 * n * (n - 1), 15 * (n + 1) * n
    return {"stufe": n, "punkte": punkte, "von": von, "bis": bis, "prozent": round((punkte - von) * 100 / (bis - von))}


def _tabelle(con):
    con.execute("CREATE TABLE IF NOT EXISTS abzeichen (person_id INTEGER NOT NULL, schluessel TEXT NOT NULL, "
                "seit TEXT NOT NULL DEFAULT (date('now','localtime')), PRIMARY KEY (person_id, schluessel))")


def _zaehlen(con, pid):
    """Stand je Zählart für eine Person."""
    def art(a):
        return con.execute("SELECT count(*) FROM punkte_buchungen WHERE person_id = ? AND art = ? AND punkte > 0", (pid, a)).fetchone()[0]

    def art_zurueck(a):
        return con.execute("SELECT count(*) FROM punkte_buchungen WHERE person_id = ? AND art = ? AND punkte < 0", (pid, a)).fetchone()[0]
    # 29.11.2026: „zurueckgesetzt_rueck“ (Rückgängig nach Punkte zurücksetzen) ist kein neu verdienter Punkt
    plus = con.execute("SELECT COALESCE(SUM(punkte),0) FROM punkte_buchungen WHERE person_id = ? AND punkte > 0 "
                       "AND art NOT IN ('einloesung', 'zurueckgesetzt_rueck')",
                       (pid,)).fetchone()[0]
    monat = con.execute("SELECT COALESCE(MAX(s),0) FROM (SELECT SUM(punkte) s FROM punkte_buchungen WHERE person_id = ? AND punkte > 0 "
                        "AND art NOT IN ('einloesung', 'zurueckgesetzt_rueck') GROUP BY substr(zeit,1,7))", (pid,)).fetchone()[0]
    try:
        import bereich_serien
        serie = bereich_serien.serie_anzeige(pid).get("tage", 0)
    except Exception:
        serie = 0
    return {"aufgaben": max(0, art("aufgabe") - art("aufgabe_zurueck")), "lernen": max(0, art("lernplan") - art_zurueck("lernplan")),
            "routine": max(0, art("routine") - art_zurueck("routine")), "serie": serie, "monat": monat,
            "einloesen": con.execute("SELECT count(*) FROM punkte_buchungen WHERE person_id = ? AND art = 'einloesung'", (pid,)).fetchone()[0],
            "stufe": stufe(plus)["stufe"], "_plus": plus}


def erfolge(pid):
    """{'stufe': {...}, 'abzeichen': [{schluessel, symbol, name, text, verdient, seit, stand, ziel}], 'neu': [namen]}"""
    con = db.verbindung()
    try:
        _tabelle(con)
        z = _zaehlen(con, pid)
        hat = {r["schluessel"]: r["seit"] for r in con.execute("SELECT schluessel, seit FROM abzeichen WHERE person_id = ?", (pid,))}
        neu = []
        liste = []
        for k, sym, name, text, art, ziel in ABZEICHEN:
            if k not in hat and z[art] >= ziel:
                con.execute("INSERT OR IGNORE INTO abzeichen (person_id, schluessel) VALUES (?, ?)", (pid, k))
                hat[k] = _date.today().isoformat()
                neu.append(name)
            liste.append({"schluessel": k, "symbol": sym, "name": name, "text": text, "verdient": k in hat, "seit": hat.get(k),
                          "stand": min(z[art], ziel), "ziel": ziel})
        con.commit()
    finally:
        con.close()
    return {"stufe": stufe(z["_plus"]), "abzeichen": liste, "neu": neu}


def monatsrueckblick(monat):
    """monat 'JJJJ-MM' → [{person, punkte, aufgaben, lernen, routine, bester_tag, bester_wert, vormonat}] + Familien-Summe."""
    j, m = int(monat[:4]), int(monat[5:7])
    vor = f"{j - 1}-12" if m == 1 else f"{j}-{m - 1:02d}"
    con = db.verbindung()
    try:
        _tabelle(con)
        leute = con.execute("SELECT id, name, emoji, farbe FROM personen WHERE coalesce(archiviert,0) = 0 ORDER BY rolle DESC, name").fetchall()
        raus = []
        for p in leute:
            def summe(mo, pid=p["id"]):
                return con.execute("SELECT COALESCE(SUM(punkte),0) FROM punkte_buchungen WHERE person_id = ? AND punkte > 0 "
                                   "AND art NOT IN ('einloesung', 'zurueckgesetzt_rueck') AND substr(zeit,1,7) = ?", (pid, mo)).fetchone()[0]

            def anzahl(a, mo=monat, pid=p["id"]):
                return con.execute("SELECT count(*) FROM punkte_buchungen WHERE person_id = ? AND art = ? AND punkte > 0 AND substr(zeit,1,7) = ?",
                                   (pid, a, mo)).fetchone()[0]
            bt = con.execute("SELECT substr(zeit,1,10) t, SUM(punkte) s FROM punkte_buchungen WHERE person_id = ? AND punkte > 0 "
                             "AND art NOT IN ('einloesung', 'zurueckgesetzt_rueck') AND substr(zeit,1,7) = ? GROUP BY t ORDER BY s DESC LIMIT 1", (p["id"], monat)).fetchone()
            neu_abz = [a for a in con.execute("SELECT schluessel FROM abzeichen WHERE person_id = ? AND substr(seit,1,7) = ?", (p["id"], monat))]
            namen = {k: (s, n) for k, s, n, *_ in ABZEICHEN}
            raus.append({"person": dict(p), "punkte": summe(monat), "vormonat": summe(vor), "aufgaben": anzahl("aufgabe"),
                         "lernen": anzahl("lernplan"), "routine": anzahl("routine"),
                         "bester_tag": f"{bt['t'][8:10]}.{bt['t'][5:7]}." if bt else "", "bester_wert": bt["s"] if bt else 0,
                         "abzeichen": [namen[a[0]] for a in neu_abz if a[0] in namen]})
    finally:
        con.close()
    return raus


@A.app.route("/erfolge")
@login_required
def erfolge_seite():
    heute = _date.today()
    monat = request.args.get("monat") or heute.strftime("%Y-%m")
    try:
        j, m = int(monat[:4]), int(monat[5:7])
        assert 2000 < j < 2100 and 1 <= m <= 12
    except (ValueError, AssertionError):
        j, m = heute.year, heute.month
    monat = f"{j}-{m:02d}"
    vor = f"{j - 1}-12" if m == 1 else f"{j}-{m - 1:02d}"
    nach = f"{j + 1}-01" if m == 12 else f"{j}-{m + 1:02d}"
    con = db.verbindung()
    leute = [dict(z) for z in con.execute("SELECT id, name, emoji, farbe, bild FROM personen WHERE coalesce(archiviert,0) = 0 "
                                           "ORDER BY rolle DESC, name")]
    con.close()
    karten = [{**p, **erfolge(p["id"])} for p in leute]
    rb = monatsrueckblick(monat)
    return render_template("neu_erfolge.html", karten=karten, rueckblick=rb, monat_name=f"{MONATE[m - 1]} {j}", vor=vor,
                           nach=nach if nach <= heute.strftime("%Y-%m") else "", familie=sum(r["punkte"] for r in rb))


try:   # Kurztext + Suchwörter; Ort/Name im Menü: menue.py (C2)
    from neu_funktionen import STICHWORTE as _ST
    A.EINST_TEXTE["/erfolge"] = "Stufe, verdiente Abzeichen und der Monatsrückblick der ganzen Familie."
    _ST["/erfolge"] = "erfolge stufe level abzeichen auszeichnung badge rückblick monat statistik punkte"
except Exception as _x:   # noqa: BLE001
    print("Erfolge: Kurztext fehlgeschlagen:", _x)

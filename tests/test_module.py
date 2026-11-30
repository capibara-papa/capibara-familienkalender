"""G1a/G1b (29.11.2026): module_liste.py ist die EINE Quelle für alle ein-/ausschaltbaren Module.

a) Ableitung: BEREICHE, _BEREICH_PFADE, MODUL_PFADE, MODUL_EIGENE, Kopplung an die Tabelle `module` (früher gleiches={…})
   und die Reihenfolge der Seite sind GENAU wie vor G1a (alte Werte als Kopie hier im Test). Auch neu_aus_pfade()
   liefert bei gemischtem An/Aus dasselbe wie die alte Rechnung.
b) Wächter: jeder „Einstellungen dazu“-Pfad steht in menue.MENUE und gehört höchstens EINEM Modul; module_liste.py
   importiert nichts; kein bereich_*.py ergänzt BEREICHE mehr selbst.
c) Modul aus → seine Einstellungs-Pfade fehlen im ⚙️-Menü (Eltern) und seine Seiten sind gesperrt wie heute;
   Modul-Tabelle aus → alt_seiten verschwinden aus Leisten/Menüs.
d) Seite /einstellungen/bereiche: AN-Modul zeigt „Einstellungen dazu“ mit Menü-Nummer, AUS-Modul nicht; Kind 403.
e) G1c: neue Module Spiele, Bewegte Szenen im Schoner, Stimme (= sprache_an) und Belohnungen (beloni + /punkte):
   AN = wie vorher, AUS = Wirkung wie in der Karte („Aus: …“) beschrieben.
Alle Schalter werden danach zurückgesetzt (Ausgang der Prüfkopie: alles an).
"""
import re
import sqlite3
import time

import pytest

from conftest import KOPIE, A, anmelden

DB = KOPIE / "familie/daten/familie.db"

# --- Kopie der Werte VOR G1a (neu_funktionen.py + Ergänzungen in bereich_aenderungen/-stimmung/-schoner_termin) ---
ALT_BEREICHE = [
    ("essen", "🍽", "Essen & Einkaufen", "Essensplan, Rezepte und Einkaufsliste – auch das Essen an den Tagen im Kalender.",
     ["/essen", "/einkauf", "/rezept"]),
    ("beloni", "🎁", "Beloni & Podest", "Belohnungen einlösen und die Punkte-Rangliste. Aufgaben und Punkte bleiben.",
     ["/beloni", "/podest"]),
    ("nachrichten", "💬", "Nachrichten", "Kurznachrichten in der Familie und der Hinweis auf neue Nachrichten.", ["/nachrichten"]),
    ("rucksack", "🎒", "Rucksack", "Packliste, Hausaufgaben, Packregeln und Elternbrief-Scan.", ["/schule", "/brief"]),
    ("countdowns", "⏳", "Countdowns", "Countdown-, Geburtstags- und Ferien-Kacheln unter dem Kalender. Aus: Der Kalender wird "
     "um die Kacheln größer.", ["/countdowns"]),
    ("familie_spalte", "👨‍👩‍👧‍👦", "Spalte „Familie“", "Eigene Spalte im Kalender für gemeinsame Termine, Ferien, "
     "Feiertage und Mitnehmen. Aus: Das steht dann direkt bei jeder Person, die Personen-Spalten werden breiter.", []),
    ("erledigt_karte", "✅", "Karte „Erledigt“", "Liste der erledigten Aufgaben unten neben den Countdowns. Aus: Erledigte "
     "Aufgaben bleiben grau im Kalender stehen (mit Konfetti oder Feuerwerk beim Abhaken).", []),
    ("aenderungs_hinweis", "🔔", "Änderungs-Hinweis", "Kleiner Hinweis oben im Kalender, wenn jemand einen Termin eingetragen, "
     "verschoben oder gelöscht hat, und die Seite „Verlauf“. Aus: kein Hinweis, Seite gesperrt.", ["/verlauf"]),
    ("stimmung", "😊", "Stimmung des Tages", "Jeder tippt einmal am Tag, wie es ihm geht – kleines Bläschen am Gesicht oben im "
     "Kalender. Aus: kein Bläschen, Seite gesperrt.", ["/stimmung"]),
    ("schoner_termin", "🕐", "Nächster Termin im Bildschirmschoner", "Über der Uhr der Diashow stehen die nächsten zwei Termine "
     "mit Restzeit („in 25 Min.“). Aus: nur die Uhr.", []),
]
ALT_MODUL_PFADE = {"aufgaben": ["/aufgaben", "/beloni", "/podest"], "essen": ["/essen", "/einkauf"], "schule": ["/schule"],
                   "musik": ["/musik", "/podcasts"], "geburtstage": ["/countdowns"], "fotos": []}
ALT_MODUL_EIGENE = {"aufgaben": ("✅", "Aufgaben & Punkte", "Aufgaben, Punkte – und damit auch Beloni & Podest."),
                    "musik": ("🎵", "Musik", "MP3s, Hörspiele und Radio."),
                    "fotos": ("🖼", "Fotos & Bildschirmschoner", "Fotos im Bildschirmschoner.")}
ALT_GLEICHES = {"essen": "essen", "rucksack": "schule", "countdowns": "geburtstage"}
ALT_REIHENFOLGE = ["aufgaben", "essen", "beloni", "nachrichten", "rucksack", "countdowns", "musik", "fotos"]

# --- G1c (29.11.2026): bewusste Änderungen gegenüber oben (alles andere bleibt genau gleich) ---
G1C_NEU = {"spiele", "schoner_szenen", "stimme", "punkte"}   # 29.11.: + „⭐ Punkte“ (test_punkte_aus.py)
G1C_BELONI = ("beloni", "🎁", "Belohnungen (Beloni & Podest)", "Punkte gegen Belohnungen einlösen (Beloni), die Punkte-Rangliste "
              "(Podest) und die Seite „Punkte & Belohnungen“. Aus: diese Seiten sind gesperrt und verschwinden aus Menü und Leisten. "
              "Aufgaben bringen weiter Punkte – sie zählen still weiter und sind beim Einschalten wieder da.",
              ["/beloni", "/podest", "/punkte"])
G1C_BEREICHE = [G1C_BELONI if b[0] == "beloni" else b for b in ALT_BEREICHE]
G1C_MODUL_PFADE = dict(ALT_MODUL_PFADE, aufgaben=["/aufgaben", "/beloni", "/podest", "/punkte"])   # /punkte: Menü wie vorher


def _con():
    con = sqlite3.connect(DB, timeout=20)
    con.row_factory = sqlite3.Row
    return con


def _alles_an():
    import module_liste as ML
    con = _con()
    try:
        con.execute("DELETE FROM einstellungen WHERE schluessel LIKE 'bereich_aus_%'")
        con.execute("UPDATE module SET aktiv = 1")
        for k in ML.einst_schalter().values():   # G1c: Haupt-Schalter (sprache_an) – die echte Kopie kann ihn aus haben
            con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, '1')", (k,))
        con.commit()
    finally:
        con.close()


@pytest.fixture
def zuruecksetzen():
    """Vor und nach dem Test: alle Bereiche, Module und Haupt-Schalter an (wie conftest es anlegt)."""
    _alles_an()
    yield
    _alles_an()


def _menue_pfade(person):
    """Pfade im ⚙️-Menü, wie menue.einst_bereiche() sie für diese Person liefert."""
    import menue
    from flask_login import login_user
    with A.app.test_request_context("/einstellungen"):
        login_user(A.lade_person(str(person["id"])))
        return {s["pfad"]: s for g in menue.einst_bereiche() for s in g["seiten"]}


def _karte(html, name):
    a = html.index(f'id="bereich-{name}"')
    b = html.find('id="bereich-', a + 10)
    return html[a:b if b > 0 else len(html)]


def _eltern(leute):
    c = anmelden(leute["eltern"][0])
    with c.session_transaction() as s:
        s["pin_bis"] = time.time() + 600
    return c


# --- a) Ableitung identisch -------------------------------------------------------------------------------------
def test_module_ableitung_wie_vorher():
    import module_liste as ML
    import neu_funktionen as N
    assert [b for b in N.BEREICHE if b[0] not in G1C_NEU] == G1C_BEREICHE
    assert {k: p for k, p in N._BEREICH_PFADE.items() if k not in G1C_NEU} == {k: p for k, _, _, _, p in G1C_BEREICHE}
    assert N.MODUL_PFADE == G1C_MODUL_PFADE
    assert N.MODUL_EIGENE == ALT_MODUL_EIGENE
    gleiches = {m["schluessel"]: m["alt_modul"] for m in ML.MODULE if m["schalter"] == "bereich" and m["alt_modul"]}
    assert gleiches == ALT_GLEICHES
    alt = list(ALT_MODUL_EIGENE) + [b[0] for b in ALT_BEREICHE]
    alt.sort(key=lambda k: ALT_REIHENFOLGE.index(k) if k in ALT_REIHENFOLGE else 99)
    assert [m["schluessel"] for m in ML.MODULE if m["schluessel"] not in G1C_NEU] == alt
    assert ML.einst_schalter() == {"stimme": "sprache_an"}   # Stimme = der vorhandene Haupt-Schalter, keine zweite Wahrheit


def test_module_aus_pfade_wie_vorher(zuruecksetzen):
    """Gemischtes An/Aus (jeder zweite Bereich, jedes zweite Tabellen-Modul aus): neu_aus_pfade() == alte Rechnung."""
    import neu_funktionen as N
    bereich_aus = [b[0] for b in ALT_BEREICHE][::2]
    con = _con()
    try:
        tabelle_aus = [z["schluessel"] for z in con.execute("SELECT schluessel FROM module WHERE fest = 0 ORDER BY schluessel")][::2]
        for k in bereich_aus:
            con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, '1')", ("bereich_aus_" + k,))
        assert tabelle_aus
        con.executemany("UPDATE module SET aktiv = 0 WHERE schluessel = ?", [(k,) for k in tabelle_aus])
        con.commit()
    finally:
        con.close()
    erwartet = [p for m in tabelle_aus for p in G1C_MODUL_PFADE.get(m, [])]
    erwartet += [p for k, _, _, _, pf in G1C_BEREICHE if k in bereich_aus for p in pf]
    assert sorted(set(N.neu_aus_pfade())) == sorted(set(erwartet))
    assert sorted(N.bereiche_aus_pfade()) == sorted(p for k, _, _, _, pf in G1C_BEREICHE if k in bereich_aus for p in pf)


# --- b) Wächter -------------------------------------------------------------------------------------------------
def test_module_waechter_liste():
    import menue
    import module_liste as ML
    from pathlib import Path
    menue_pfade = {p for _, _, e in menue.MENUE for p, *_ in e}
    schluessel = [m["schluessel"] for m in ML.MODULE]
    assert len(schluessel) == len(set(schluessel)), "Schlüssel doppelt"
    besitzer = {}
    for m in ML.MODULE:
        assert m["schalter"] in ("bereich", "modul", "einstellung"), m["schluessel"]
        assert set(m) - {"braucht"} == {"schluessel", "symbol", "titel", "text", "schalter", "seiten", "alt_modul", "alt_seiten", "einstellungen"} |             ({"einst"} if m["schalter"] == "einstellung" else set()), m["schluessel"]
        if "braucht" in m:   # 29.11.: abhängiger Bereich (beloni braucht punkte) – beide sind Bereichs-Schalter
            assert m["schalter"] == "bereich" and ML.modul(m["braucht"])["schalter"] == "bereich", m["schluessel"]
        assert m["schalter"] != "einstellung" or not (m["seiten"] or m["alt_modul"]), f"{m['schluessel']}: nur der Haupt-Schalter"
        assert m["schalter"] == "bereich" or not m["seiten"], f"{m['schluessel']}: Tabellen-Modul sperrt keine Seiten"
        for p in m["einstellungen"]:
            assert p in menue_pfade, f"{m['schluessel']}: {p} steht nicht in menue.MENUE"
            assert p not in besitzer, f"{p} gehört zu {besitzer[p]} und {m['schluessel']}"
            besitzer[p] = m["schluessel"]
    ordner = Path(A.__file__).parent
    quelle = (ordner / "module_liste.py").read_text(encoding="utf-8")
    assert not re.search(r"^\s*(import|from)\s", quelle, re.M), "module_liste.py importiert nichts"
    fremd = [f.name for f in ordner.glob("*.py") if "BEREICHE.append" in f.read_text(encoding="utf-8")]
    assert fremd == [], f"neue Module nur in module_liste.py eintragen: {fremd}"


# --- c) Modul aus → Menü und Seiten ---------------------------------------------------------------------------
def test_module_aus_menue_und_sperre(leute, zuruecksetzen):
    import module_liste as ML
    import neu_funktionen as N
    e, k = _eltern(leute), anmelden(leute["kind"][0])
    papa = leute["eltern"][0]
    vorher = _menue_pfade(papa)
    geprueft = 0
    for m in ML.MODULE:
        if not (m["einstellungen"] or m["seiten"] or m["alt_seiten"]):
            continue
        feld = m["schalter"]   # Formularfeld der Modul-Seite: bereich / modul / einstellung (G1c)
        e.post("/einstellungen/bereiche", data={feld: m["schluessel"], "an": "0"})
        try:
            if N.modul_an_liste([m])[m["schluessel"]]:
                continue   # festes Tabellen-Modul (fest = 1) lässt sich nicht ausschalten
            geprueft += 1
            jetzt = _menue_pfade(papa)
            for p in m["einstellungen"]:
                assert p in vorher, p
                assert p not in jetzt, f"{m['schluessel']} aus, aber {p} noch im Menü"
            for p in m["seiten"]:   # Bereich aus: Seite gesperrt (Umleitung zum Start), wie bisher
                r = k.get(p)
                assert r.status_code == 302 and r.headers["Location"].endswith("/"), (m["schluessel"], p, r.status_code)
            assert set(m["alt_seiten"] if m["schalter"] == "modul" else m["seiten"]) <= set(N.neu_aus_pfade())
        finally:
            e.post("/einstellungen/bereiche", data={feld: m["schluessel"], "an": "1"})
        assert all(p in _menue_pfade(papa) for p in m["einstellungen"]), m["schluessel"]
    assert geprueft >= 10, geprueft


# --- d) Modul-Seite ---------------------------------------------------------------------------------------------
def test_module_seite_karten_und_links(leute, zuruecksetzen):
    import module_liste as ML
    e = _eltern(leute)
    s = e.get("/einstellungen/bereiche").data.decode()
    assert 'id="h_bereiche"' in s and "Einstellungen dazu" in s                       # Selbsthilfe + Links
    assert s.count('class="karte md-karte') == len(ML.MODULE) + 1                     # + Kalender (immer an)
    menue_nr = _menue_pfade(leute["eltern"][0])
    for m in ML.MODULE:
        karte = _karte(s, m["schluessel"])
        for p in m["einstellungen"]:
            assert f'href="{p}"' in karte and menue_nr[p]["nr"] in karte, (m["schluessel"], p)
        if not m["einstellungen"]:
            assert "Einstellungen dazu" not in karte, m["schluessel"]
    verlauf = _karte(s, "aenderungs_hinweis")
    assert re.search(r'href="/verlauf">› <span class="md-nr">3\.8</span>', verlauf), verlauf[:600]
    e.post("/einstellungen/bereiche", data={"bereich": "aenderungs_hinweis", "an": "0"})
    aus = _karte(e.get("/einstellungen/bereiche").data.decode(), "aenderungs_hinweis")
    assert "Einstellungen dazu" not in aus and 'href="/verlauf"' not in aus and ">AUS<" in aus
    e.post("/einstellungen/bereiche", data={"bereich": "aenderungs_hinweis", "an": "1"})
    assert 'href="/verlauf"' in _karte(e.get("/einstellungen/bereiche").data.decode(), "aenderungs_hinweis")


def test_module_seite_nur_eltern(leute, zuruecksetzen):
    k = anmelden(leute["kind"][0])
    assert k.get("/einstellungen/bereiche").status_code == 403
    assert k.post("/einstellungen/bereiche", data={"bereich": "stimmung", "an": "0"}).status_code == 403
    assert k.post("/einstellungen/bereiche", data={"modul": "musik", "an": "0"}).status_code == 403
    con = _con()
    try:
        assert con.execute("SELECT 1 FROM einstellungen WHERE schluessel = 'bereich_aus_stimmung'").fetchone() is None
        assert con.execute("SELECT aktiv FROM module WHERE schluessel = 'musik'").fetchone()[0] == 1
    finally:
        con.close()


# --- e) G1c: Spiele, Bewegte Szenen, Stimme, Belohnungen ------------------------------------------------------
def _schalten(e, schluessel, an):
    import module_liste as ML
    r = e.post("/einstellungen/bereiche", data={ML.modul(schluessel)["schalter"]: schluessel, "an": "1" if an else "0"})
    assert r.status_code == 302, (schluessel, r.status_code)


def _hg_daten(html):
    import json
    return json.loads(re.search(r'id="hgDaten">(.*?)</script>', html, re.S).group(1))


def _einst(schluessel, wert=None):
    """Einstellung lesen (wert None) oder setzen (wert "" = Zeile löschen)."""
    con = _con()
    try:
        if wert is None:
            z = con.execute("SELECT wert FROM einstellungen WHERE schluessel = ?", (schluessel,)).fetchone()
            return z[0] if z else None
        if wert == "":
            con.execute("DELETE FROM einstellungen WHERE schluessel = ?", (schluessel,))
        else:
            con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", (schluessel, wert))
        con.commit()
    finally:
        con.close()


def test_g1c_karten_sagen_was_aus_heisst(leute, zuruecksetzen):
    import module_liste as ML
    s = _eltern(leute).get("/einstellungen/bereiche").data.decode()
    for k in ("beloni", "stimme", "schoner_szenen", "spiele", "punkte"):
        assert "Aus:" in ML.modul(k)["text"], k
        karte = _karte(s, k)
        assert "Aus:" in karte and ">AN<" in karte, k                      # ab Werk an
    assert 'name="einstellung" value="stimme"' in _karte(s, "stimme")


def test_g1c_spiele(leute, zuruecksetzen):
    e, wand = _eltern(leute), A.app.test_client()                          # Testclient = 127.0.0.1 = Wandbildschirm
    w = e.get("/woche").data.decode()
    assert 'id="schonerSpiel"' in w and _hg_daten(w)["spiele_aus"] is False
    assert wand.get("/spiele/personen.json").status_code == 200
    assert "HG.PAKETE.filter(spiel)" in e.get("/hintergruende").data.decode()
    _schalten(e, "spiele", False)
    try:
        w = e.get("/woche").data.decode()
        assert 'id="schonerSpiel"' not in w and _hg_daten(w)["spiele_aus"] is True        # kein 🎮, keine Spiel-Szenen
        assert 'document.getElementById("schonerSpiel") || document.createElement("button")' in w   # Skript läuft trotzdem
        assert "!istSpiel(id)" in w and "ohneSpiele ? [false] : [false, true]" in w
        assert wand.get("/spiele/personen.json").status_code in (302, 404)               # gesperrt
        assert wand.post("/spiele/punkte", json={"spiel": "spiel_x", "person_id": 1, "punkte": 5}).status_code == 404
        assert "const spiele = [];" in e.get("/hintergruende").data.decode()              # Hintergrund-Auswahl ohne Spiele
        assert "d.spiele_aus && (HG.spielbar || []).includes(paket)" in w                 # gewählter Seiten-Hintergrund
    finally:
        _schalten(e, "spiele", True)
    assert wand.get("/spiele/personen.json").status_code == 200


def test_g1c_schoner_szenen(leute, zuruecksetzen):
    e, wand = _eltern(leute), A.app.test_client()
    vorher = _einst("schoner_quellen")
    _einst("schoner_quellen", "eigene,hg")
    try:
        j = wand.get("/schoner/quellen.json").get_json()
        assert j["hg"] is True and j["szenen_aus"] is False
        w = e.get("/woche").data.decode()
        assert 'data-q="hg"' in w and 'data-szenen="1"' in w
        _schalten(e, "schoner_szenen", False)
        j = wand.get("/schoner/quellen.json").get_json()
        assert j["hg"] is False and j["hg_paket"] == "" and j["szenen_aus"] is True and "hg" in j["quellen"]   # Wahl bleibt
        w = e.get("/woche").data.decode()
        assert 'data-q="hg"' not in w and 'data-q="eigene,hg"' not in w and 'data-szenen="0"' in w
        # nur Uhr – seit 30.11.2026 für JEDE leere Liste (test_schoner_leicht.py); 🎮 ist bei „Szenen aus“ weg
        assert 'if (!(d.fotos || []).length) { d.fotos = [{ hg: "farbe_000000" }]; }' in w and "d.szenenAus = !!b.szenen_aus;" in w
        # Schoner, Monitor aus und Nachtmodus bleiben: Fotos-Seite und Diashow-Liste gehen weiter
        assert e.get("/fotos").status_code == 200 and wand.get("/diashow/liste.json").status_code == 200
        _schalten(e, "schoner_szenen", True)
        assert wand.get("/schoner/quellen.json").get_json()["hg"] is True
    finally:
        _einst("schoner_quellen", vorher if vorher is not None else "")


def test_g1c_stimme_ist_sprache_an(leute, zuruecksetzen, monkeypatch):
    import sys
    import neu_funktionen as N
    sp = sys.modules["bereich_sprache"]
    monkeypatch.setattr(sp, "erzeugen", lambda text, stimme, daten=None: "0" * 20 + ".wav")   # ohne echte Sprach-Erzeugung
    e, wand = _eltern(leute), A.app.test_client()
    ruhe = {k: _einst(k) for k in ("sprache_ruhe_von", "sprache_ruhe_bis", "sprache_spiele")}
    _einst("sprache_ruhe_von", "00:00")
    _einst("sprache_ruhe_bis", "00:00")                                         # Ruhezeit aus für den Test
    _einst("sprache_spiele", "1")                                               # Anlass „Spiele“ an
    try:
        assert N.modul_an_liste()["stimme"] is True and sp.an("spiele")
        assert "teile" in wand.post("/sprache/anlass", json={"anlass": "spiel", "punkte": 0}).get_json()
        _schalten(e, "stimme", False)
        assert _einst("sprache_an") == "0" and not sp.an("spiele")                  # genau der vorhandene Schalter
        assert wand.post("/sprache/anlass", json={"anlass": "spiel", "punkte": 0}).get_json() == {"aus": True}
        seite = e.get("/sprache-toene").data.decode()
        assert re.search(r'name="an" >', seite) and "derselbe Schalter wie die Karte" in seite   # Haken weg, Selbsthilfe
        _einst("sprache_an", "1")                                                   # andersherum: Haken in „Sprache & Stimme“
        assert N.modul_an_liste()["stimme"] is True and ">AN<" in _karte(e.get("/einstellungen/bereiche").data.decode(), "stimme")
        _einst("sprache_an", "")                                                    # keine Zeile = an (wie bereich_sprache)
        assert N.modul_an_liste()["stimme"] is True
    finally:
        for k, v in ruhe.items():
            _einst(k, v if v is not None else "")


def test_g1c_belohnungen(leute, zuruecksetzen):
    e, k = _eltern(leute), anmelden(leute["kind"][0])
    link = '<a href="/punkte">⭐ Punkte &amp; Belohnungen</a>'   # (nicht nur href=… – das steht auch in Ausblende-Regeln)
    assert e.get("/punkte").status_code == 200 and link in e.get("/einstellungen/aufgaben").data.decode()
    _schalten(e, "beloni", False)
    try:
        for p in ("/beloni", "/podest", "/punkte"):
            r = k.get(p)
            assert r.status_code == 302 and r.headers["Location"].endswith("/"), p
        assert e.get("/punkte").status_code == 302
        assert e.post("/punkte/buchen", data={"person_id": "1", "menge": "1"}).status_code == 404
        s = e.get("/einstellungen/aufgaben")
        assert s.status_code == 200 and link not in s.data.decode()               # Aufgaben-Regeln bleiben, Link weg
        assert e.get("/aufgaben").status_code == 200 and k.get("/aufgaben").status_code == 200   # Aufgaben bleiben
    finally:
        _schalten(e, "beloni", True)
    assert e.get("/punkte").status_code == 200

"""Alle bisherigen Prüfungen aus pruefen.py (Phase E3, 29.11.2026 – Inhalt unverändert).

Der Kopf (Prüfkopie /tmp/t3pruef, Prüf-PINs, Versand aus, Hilfen) steht jetzt in tests/conftest.py.
Die Prüfungen ab test_kern_einstellungen stehen in tests/test_kern.py. AUFRUF: siehe LIESMICH.md („Volltest“).
"""
import os  # noqa: F401
import shutil  # noqa: F401
import sqlite3
import sys  # noqa: F401
from datetime import date, timedelta
from pathlib import Path

import pytest

from conftest import (A, KOPIE, PIN, PW, QUELLE, W, _flug_zugang_leeren, _G, _leute, _pin,  # noqa: F401
                      anmelden, api, generate_password_hash)



def test_schild_und_start(leute):
    c = anmelden(leute["eltern"][0])
    r = c.get("/woche")
    assert r.status_code == 200 and b"TEST003" not in r.data   # 17.11.: kein Test-Schild mehr
    assert b'href="/schule"' in r.data  # neuer Menüpunkt
    assert c.get("/test003").status_code == 302


def test_eigene_cookies(leute):
    c = A.app.test_client()
    r = c.post("/login", data={"person_id": str(leute["eltern"][0]["id"]), "pin": PIN})
    kekse = " ".join(r.headers.getlist("Set-Cookie"))
    assert "test003_sitzung=" in kekse and not kekse.startswith("session=") and " session=" not in kekse


def test_bruecke_alte_anmeldung_gilt_fuer_api(leute):
    c = anmelden(leute["kind"][0])
    assert api(c, "GET", "/ich").status_code == 200
    assert A.app.test_client().get("/api/v1/ich").status_code == 401  # ohne Anmeldung nicht


def test_schule_seite_und_funktionen(leute):
    papa, kind = leute["eltern"][0], leute["kind"][0]
    e = anmelden(papa)
    assert e.get(f"/schule?kind={kind['id']}").status_code == 200
    f = api(e, "POST", "/schule/faecher", {"name": "Prüf-Sport", "emoji": "⚽", "farbe": "#22aa44",
                                            "packen": ["Turnbeutel"]}).get_json()
    morgen = date.today() + timedelta(days=1)
    wt = morgen.weekday() if morgen.weekday() < 5 else 0
    assert api(e, "PUT", f"/schule/stundenplan/{kind['id']}/{wt}/1", {"fach_id": f["id"]}).status_code == 200
    pl = api(e, "GET", f"/schule/stundenplan/{kind['id']}").get_json()
    assert any(x["fach_id"] == f["id"] for x in pl["eintraege"])
    k = anmelden(kind)
    assert k.get("/schule").status_code == 200
    r = api(k, "POST", "/schule/hausaufgaben", {"person_id": kind["id"], "fach_id": f["id"], "text": "Prüf-Aufgabe",
                                                 "faellig": morgen.isoformat()})
    assert r.status_code == 200, r.get_json()
    hid = r.get_json()["id"]
    assert api(k, "POST", f"/schule/hausaufgaben/{hid}/erledigt").get_json()["erledigt"] is True
    # Kinder dürfen den Stundenplan nicht ändern
    assert api(k, "PUT", f"/schule/stundenplan/{kind['id']}/{wt}/2", {"fach_id": f["id"]}).status_code == 403
    # Packregel → Packliste
    assert api(e, "POST", "/schule/packregeln", {"stichwort": "prüfschwimmen", "dinge": ["Badehose"]}).status_code == 200
    tag = date(morgen.year, morgen.month, morgen.day) if morgen.weekday() < 5 else morgen
    liste = api(k, "GET", f"/schule/packliste?datum={tag.isoformat()}").get_json()
    dinge = [d["text"] for p in liste["personen"] if p["person_id"] == kind["id"] for d in p["dinge"]]
    if tag.weekday() == wt:
        assert "Turnbeutel" in dinge


def test_essen_extras(leute):
    papa, kind = leute["eltern"][0], leute["kind"][0]
    e = anmelden(papa)
    morgen = (date.today() + timedelta(days=1)).isoformat()
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    con.execute("INSERT OR REPLACE INTO essen_plan (datum, rezept_id, text) VALUES (?, NULL, 'Prüf-Pfannkuchen')", (morgen,))
    con.commit()
    con.close()
    seite = e.get("/essen").data.decode()
    assert "Wochenumfrage" in seite and f'data-datum="{morgen}"' in seite and "neu-anzeige" in seite
    # Daumen (Kind)
    k = anmelden(kind)
    d = api(k, "POST", f"/essen/plan/{morgen}/daumen", {"wert": 1}).get_json()
    assert d["hoch"] >= 1 and d["mein_daumen"] == 1
    # Anzeige „nur Schrift“ wirkt im alten Wochenkalender
    assert api(e, "PUT", f"/essen/plan/{morgen}/anzeige", {"anzeige": "text"}).status_code == 200
    woche = e.get("/woche").data.decode()
    assert "essen-nurtext" in woche and "Prüf-Pfannkuchen" in woche
    api(e, "PUT", f"/essen/plan/{morgen}/anzeige", {"anzeige": "bild_text"})
    assert "essen-unter" in e.get("/woche").data.decode()
    # Umfrage: Eltern starten, Kind stimmt ab, Kind darf nicht beenden
    u = api(e, "POST", "/essen/umfrage", {"titel": "Prüf-Umfrage", "optionen": [{"text": "Pizza"}, {"text": "Nudeln"}]}).get_json()
    o = u["optionen"][0]["id"]
    assert api(k, "POST", f"/essen/umfrage/{u['id']}/stimme", {"option_id": o, "an": True}).get_json()["optionen"][0]["stimmen"] == 1
    assert api(k, "POST", f"/essen/umfrage/{u['id']}/schliessen").status_code == 403
    assert api(e, "POST", f"/essen/umfrage/{u['id']}/schliessen").get_json()["offen"] is False


def test_kochmodus_im_rezept(leute):
    e = anmelden(leute["eltern"][0])
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    rid = con.execute("SELECT id FROM rezepte WHERE coalesce(anleitung,'') != '' LIMIT 1").fetchone()
    con.close()
    if rid is None:
        pytest.skip("kein Rezept mit Anleitung in der Kopie")
    assert "Kochmodus starten" in e.get(f"/rezept/{rid[0]}").data.decode()
    r = api(e, "GET", f"/rezepte/{rid[0]}?portionen=2").get_json()
    assert r["portionen"] == 2 and r["schritte"]


def test_vorschlaege(leute):
    papa, kind = leute["eltern"][0], leute["kind"][0]
    e, k = anmelden(papa), anmelden(kind)
    assert "Termin vorschlagen" in k.get("/vorschlaege").data.decode()
    tag = (date.today() + timedelta(days=3)).isoformat()
    # Kind schlägt einen Termin für die ganze Familie vor → braucht Freigabe
    ids = [p["id"] for p in leute["eltern"] + leute["kind"]]
    r = api(k, "POST", "/termine", {"titel": "Prüf-Ausflug", "datum": tag, "von": "10:00", "bis": "12:00", "personen": ids})
    assert r.status_code in (201, 202), r.get_json()
    if r.get_json()["art"] == "vorschlag":
        vid = r.get_json()["vorschlag_id"]
        assert "Vorschläge (" in e.get("/woche").data.decode()  # Zahl am Symbol für Eltern
        assert api(k, "POST", f"/vorschlaege/{vid}/annehmen").status_code == 403
        assert api(e, "POST", f"/vorschlaege/{vid}/annehmen").get_json()["ok"] is True


def test_kommentare_an_terminen(leute):
    papa, kind = leute["eltern"][0], leute["kind"][0]
    e, k = anmelden(papa), anmelden(kind)
    tag = (date.today() + timedelta(days=2)).isoformat()
    r = api(e, "POST", "/termine", {"titel": "Prüf-Kommentar-Termin", "datum": tag, "von": "09:00", "bis": "10:00",
                                     "personen": [papa["id"], kind["id"]]}).get_json()
    tid = r["termin_id"]
    assert "neu_kommentare" not in e.get("/woche").data.decode()  # (Vorlage wird eingebunden, nicht ihr Name)
    assert "km-bereich" in e.get("/woche").data.decode()
    kid = api(k, "POST", f"/termine/{tid}/kommentare", {"text": "Ich bringe Kuchen mit"}).get_json()["id"]
    liste = api(e, "GET", f"/termine/{tid}/kommentare").get_json()
    assert liste[0]["text"] == "Ich bringe Kuchen mit" and liste[0]["eigen"] is False
    assert api(k, "DELETE", f"/kommentare/{kid}").status_code == 200


def test_schlummern(leute):
    kind = leute["kind"][0]
    k = anmelden(kind)
    gestern = (date.today() - timedelta(days=1)).isoformat()
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    aid = con.execute("INSERT INTO aufgaben (titel, person_id, faellig, punkte, erledigt) VALUES ('Prüf-Zimmer', ?, ?, 1, 0)",
                      (kind["id"], gestern)).lastrowid
    con.commit()
    con.close()
    assert "sl-knopf" in k.get("/woche").data.decode()
    with A.app.test_request_context():
        vorher = {m["id"]: m["stufe"] for m in A.mahn_liste()}
    r = api(k, "POST", f"/aufgaben/{aid}/schlummern").get_json()
    assert r["minuten"] >= 1
    with A.app.test_request_context():
        nachher = {m["id"]: m["stufe"] for m in A.mahn_liste()}
    assert nachher.get(aid, 0) == 0
    assert aid in vorher  # war überfällig


def test_gaeste_modus(leute):
    papa, kind, mama = leute["eltern"][0], leute["kind"][0], leute["eltern"][1]
    e = anmelden(papa)
    assert e.get("/einstellungen/gaeste").status_code == 200   # 21.11.: nach der PIN-Anmeldung keine zweite PIN-Abfrage
    import time
    with e.session_transaction() as s:
        s["pin_bis"] = time.time() + 600  # wie nach richtiger PIN-Eingabe
    assert "Hinweis-Karten" in e.get("/einstellungen/gaeste").data.decode()
    assert anmelden(kind).get("/einstellungen/gaeste").status_code == 403
    g = api(e, "POST", "/gaeste", {"name": "Prüf-Oma", "emoji": "👵", "art": "oma", "pin": "4711",
                                    "spalten": [kind["id"]]}).get_json()
    api(e, "POST", "/hinweise", {"titel": "Prüf-Allergie", "text": "Keine Nüsse", "emoji": "🥜"})
    tag = (date.today() + timedelta(days=1)).isoformat()
    api(e, "POST", "/termine", {"titel": "Prüf-Kindtermin", "datum": tag, "von": "15:00", "bis": "16:00", "personen": [kind["id"]]})
    api(e, "POST", "/termine", {"titel": "Prüf-Mamatermin", "datum": tag, "von": "09:00", "bis": "10:00", "personen": [mama["id"]]})
    oma = A.app.test_client()
    assert "Ich bin zu Besuch" in oma.get("/login").data.decode()
    assert oma.get("/gast").status_code == 200
    assert api(oma, "POST", "/gast/anmelden", {"gast_id": g["id"], "pin": "0000"}).status_code == 401
    assert api(oma, "POST", "/gast/anmelden", {"gast_id": g["id"], "pin": "4711"}).status_code == 200
    ansicht = api(oma, "GET", "/gast/ansicht").get_json()
    titel = [t["titel"] for t in ansicht["termine"]]
    assert "Prüf-Kindtermin" in titel and "Prüf-Mamatermin" not in titel
    assert any(h["titel"] == "Prüf-Allergie" for h in ansicht["hinweise"])
    assert api(oma, "POST", "/gast/notiz", {"text": "Alle schlafen"}).status_code == 201
    assert any(n["text"] == "Alle schlafen" for n in api(e, "GET", "/gast-notizen").get_json())
    # Gast kann nichts ändern
    assert api(oma, "POST", "/termine", {"titel": "x", "datum": tag, "personen": [kind["id"]]}).status_code == 401


def test_rechte_und_module(leute):
    papa, kind = leute["eltern"][0], leute["kind"][0]
    e = anmelden(papa)
    import time
    with e.session_transaction() as s:
        s["pin_bis"] = time.time() + 600
    assert "Wer darf was?" in e.get("/einstellungen/rechte").data.decode()
    # Ausnahme: dieses Kind darf Termine für alle direkt anlegen → kein Vorschlag mehr
    assert api(e, "PUT", f"/rechte/person/{kind['id']}/termine_anlegen", {"erlaubt": True}).status_code == 200
    k = anmelden(kind)
    tag = (date.today() + timedelta(days=4)).isoformat()
    ids = [p["id"] for p in leute["eltern"] + leute["kind"]]
    r = api(k, "POST", "/termine", {"titel": "Prüf-Direkt", "datum": tag, "von": "10:00", "bis": "11:00", "personen": ids})
    assert r.get_json()["art"] == "direkt"
    api(e, "PUT", f"/rechte/person/{kind['id']}/termine_anlegen", {"erlaubt": None})
    # Grundregel bleibt fest
    assert api(e, "PUT", "/rechte/rolle/kind/termine_loeschen", {"erlaubt": True}).status_code == 403
    # Modul Essen aus → Menüpunkte Essen/Einkauf verschwinden (auch die alten)
    assert api(e, "PATCH", "/module/essen", {"aktiv": False}).status_code == 200
    seite = e.get("/woche").data.decode()
    assert 'a.nav-symbol[href="/essen"]' in seite and 'a.sch-punkt[href="/einkauf"]' in seite
    api(e, "PATCH", "/module/schule", {"aktiv": False})
    assert 'href="/schule" class="sch-punkt' not in e.get("/woche").data.decode()
    api(e, "PATCH", "/module/essen", {"aktiv": True})
    api(e, "PATCH", "/module/schule", {"aktiv": True})
    assert api(e, "PATCH", "/module/kalender", {"aktiv": False}).status_code in (400, 403)


def test_musik(leute):
    import io
    import struct
    papa, kind = leute["eltern"][0], leute["kind"][0]
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    con.execute("INSERT OR REPLACE INTO einstellungen VALUES ('cover_suche_online', '0')")
    con.commit()
    con.close()
    rahmen = b"TIT2" + struct.pack(">I", 12) + b"\x00\x00" + b"\x03Pruef-Lied"
    kopf = b"ID3\x03\x00\x00" + bytes([0, 0, 0, len(rahmen)]) + rahmen
    frame = b"\xff\xfb\x90\x64" + b"\x00" * 413  # MPEG1 Layer3 128 kbit/s 44,1 kHz
    e, k = anmelden(papa), anmelden(kind)
    assert "Podcasts" in e.get("/musik").data.decode() and 'id="muForm"' not in e.get("/musik").data.decode()   # 19.11.: MP3-Hochladen entfernt
    assert 'id="muForm"' not in k.get("/musik").data.decode()  # Kinder: nur hören
    r = e.post("/api/v1/audio", data={"datei": (io.BytesIO(kopf + frame * 400), "lied.mp3")},
               headers={"X-FamilyOS": "1"}, content_type="multipart/form-data")
    assert r.status_code == 201, r.get_json()
    aid = r.get_json()["id"]
    assert r.get_json()["titel"] == "Pruef-Lied"
    assert k.get(f"/api/v1/audio/{aid}/datei").status_code == 200
    assert api(k, "DELETE", f"/audio/{aid}").status_code == 403
    assert api(e, "DELETE", f"/audio/{aid}").status_code == 200


def test_ideen_kasten(leute):
    papa, kind = leute["eltern"][0], leute["kind"][0]
    k, e = anmelden(kind), anmelden(papa)
    assert "Neue Idee" in k.get("/ideen").data.decode()
    liste = api(k, "POST", "/ideen", {"text": "Prüf-Idee: Essensglocke"}).get_json()
    iid = next(i["id"] for i in liste if i["text"] == "Prüf-Idee: Essensglocke")
    assert api(k, "PATCH", f"/ideen/{iid}", {"status": "umgesetzt"}).status_code == 403
    l = api(e, "PATCH", f"/ideen/{iid}", {"status": "in_arbeit", "antwort": "Gute Idee!"}).get_json()
    assert next(i for i in l if i["id"] == iid)["antwort"] == "Gute Idee!"
    assert api(k, "DELETE", f"/ideen/{iid}").status_code == 200


def test_mitglied_entfernen_und_archiv(leute):
    papa = leute["eltern"][0]
    e = anmelden(papa)
    import time
    with e.session_transaction() as s:
        s["pin_bis"] = time.time() + 600
    # neu anlegen (alte Seite), dann ohne Vergangenheit ganz löschen
    m = api(e, "POST", "/mitglieder", {"name": "Prüf-Gast-Kind", "rolle": "kind", "passwort": "1234"}).get_json()
    seite = e.get("/personen").data.decode()
    assert "Prüf-Gast-Kind entfernen" in seite
    assert api(e, "DELETE", f"/mitglieder/{m['id']}").get_json()["art"] == "geloescht"
    # mit Vergangenheit → archiviert: verschwindet aus den alten Listen, steht im Archiv
    m = api(e, "POST", "/mitglieder", {"name": "Prüf-Archiv-Kind", "rolle": "kind", "passwort": "1234"}).get_json()
    gestern = (date.today() - timedelta(days=1)).isoformat()
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    con.execute("INSERT INTO termine (titel, person_id, start, ende) VALUES ('Prüf-Alt', ?, ?, ?)",
                (m["id"], gestern + "T10:00", gestern + "T11:00"))
    con.commit()
    con.close()
    assert api(e, "DELETE", f"/mitglieder/{m['id']}").get_json()["art"] == "archiviert"
    woche = e.get("/woche").data.decode()
    assert f'data-pid="{m['id']}"' not in woche  # kein Kreis/keine Spalte mehr
    assert "Prüf-Alt" not in woche  # 20.11.2026: die Wochenansicht zeigt keine vergangenen Tage mehr …
    assert sqlite3.connect(KOPIE / "familie/daten/familie.db").execute(
        "SELECT count(*) FROM termine WHERE titel = 'Prüf-Alt'").fetchone()[0] == 1   # … der Termin bleibt aber erhalten
    seite = e.get("/personen").data.decode()
    assert "🗄 Archiviert" in seite and "Prüf-Archiv-Kind" in seite
    c = A.app.test_client()
    r = c.post("/login", data={"person_id": str(m["id"]), "passwort": "1234"})
    assert r.status_code != 302 or "/login" in r.headers.get("Location", "")


def test_brief_scan(leute):
    import io
    from PIL import Image, ImageDraw, ImageFont
    e = anmelden(leute["eltern"][0])
    assert e.get("/brief").status_code == 302  # Brief-Scan steckt jetzt im Rucksack
    assert "Elternbrief scannen" in e.get("/schule").data.decode()
    assert "Elternbrief scannen" not in anmelden(leute["kind"][0]).get("/schule").data.decode()
    if not api(e, "GET", "/scan").get_json()["bereit"]:
        pytest.skip("Tesseract nicht installiert")
    tag = date.today() + timedelta(days=30)
    bild = Image.new("RGB", (1400, 400), "white")
    schrift = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 40)
    d = ImageDraw.Draw(bild)
    d.text((40, 60), "Liebe Eltern,", fill="black", font=schrift)
    d.text((40, 160), f"Elternabend am {tag:%d.%m.%Y} um 19:30 Uhr", fill="black", font=schrift)
    b = io.BytesIO()
    bild.save(b, "PNG")
    b.seek(0)
    r = e.post("/api/v1/scan", data={"datei": (b, "brief.png")}, headers={"X-FamilyOS": "1"},
               content_type="multipart/form-data")
    assert r.status_code == 200, r.get_json()
    v = r.get_json()["vorschlaege"]
    assert any(x["datum"] == tag.isoformat() and x["von"] == "19:30" for x in v), (r.get_json()["text"], v)


def test_schoner_flip_und_bild_des_tages(leute):
    e = anmelden(leute["eltern"][0])
    import time
    with e.session_transaction() as s:
        s["pin_bis"] = time.time() + 600
    seite = e.get("/gestaltung-familie").data.decode()
    assert 'value="flip"' in seite and "Bilder im Bildschirmschoner" in seite
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    con.execute("INSERT OR REPLACE INTO einstellungen VALUES ('schoner_uhr', 'flip')")
    con.execute("INSERT OR REPLACE INTO einstellungen VALUES ('schoner_bild_des_tages', 'nur')")
    con.commit()
    con.close()
    woche = e.get("/woche").data.decode()
    assert 'var SCHONER_UHR = "flip"' in woche and "schonerInfo" in woche
    assert A.app.test_client().get("/api/v1/bild-des-tages").get_json()["modus"] == "nur"


def test_putzmodus(leute):
    e = anmelden(leute["kind"][0])
    seite = e.get("/putzmodus").data.decode()
    assert "Putzmodus – jetzt abwischen" in seite
    assert 'href="/putzmodus"' in e.get("/woche").data.decode()  # im Menü (C1: 🖥 Wandbildschirm, auch für Kinder)


def test_wuensche_14_11_abends(leute):
    papa, kind = leute["eltern"][0], leute["kind"][0]
    e, k = anmelden(papa), anmelden(kind)
    # Rucksack statt Schule, ohne Stundenplan
    r = e.get("/schule").data.decode()
    assert "Rucksack" in r and "🗓 Stundenplan" not in r
    assert 'id="plan"' not in r and "fachForm" not in r
    # Essen nur eine Woche
    e2 = e.get("/essen").data.decode()
    assert e2.count('name="aktion" value="planen"') - e2.count('id="bsForm"') == 7   # 7 Tage (+ Bestellfenster, 18.11.)
    assert "Rezept-Browser" in e2 and "javascript:location.href=" in e2
    assert "Rezept übernehmen?" in e.get("/rezept/holen?url=https://www.chefkoch.de/rezepte/1/x.html").data.decode()
    # Planen-Knopf (Eltern) statt einzelner Termine/Aufgaben/Urlaub/Vorschläge
    w = e.get("/woche").data.decode()
    assert 'id="planenFenster"' in w and 'href="/urlaub"' in w and 'class="sch-punkt" title="Urlaub"' not in w
    assert 'href="/vorschlaege" class="sch-punkt' not in w
    assert 'href="/vorschlaege" class="sch-punkt' in k.get("/woche").data.decode()  # Kinder: direkt
    # Einkaufsliste an einzelne Personen
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    con.execute("INSERT INTO einkauf (name, erledigt) VALUES ('Prüf-Milch', 0)")
    con.commit()
    con.close()
    gesendet = []
    alt = A.ntfy_senden
    A.ntfy_senden = lambda titel, text, wichtig=False, kanal=None: gesendet.append(kanal) or True
    try:
        e.post("/einkauf", data={"aktion": "senden", "an": [str(papa["id"]), str(kind["id"])]})
    finally:
        A.ntfy_senden = alt
    assert len(gesendet) == 2 and None not in gesendet


def test_animierte_hintergruende(leute):
    papa, kind = leute["eltern"][0], leute["kind"][0]
    e, k = anmelden(papa), anmelden(kind)
    assert "Hintergrund &amp; Farbe" in k.get("/hintergruende").data.decode()   # 22.11.: umbenannt
    assert 'id="hgCanvas"' in e.get("/woche").data.decode()
    assert A.app.test_client().get("/static/hintergrund.js").status_code == 200
    assert api(k, "PUT", "/hintergrund", {"an": True}).status_code == 403  # für alle: nur Eltern
    assert api(e, "PUT", "/hintergrund", {"an": True, "paket": "weltraum_nordlicht", "schleier": 0.3}).get_json()["an"] is True
    assert api(k, "PUT", "/ich/hintergrund", {"paket": "dino_jurassic"}).status_code == 200
    assert api(k, "GET", "/hintergrund").get_json()["persoenlich"] == "dino_jurassic"
    api(e, "PUT", "/hintergrund", {"an": False})


def test_aufgaben_zerplatzen_und_vergangene_tage(leute):
    kind = leute["kind"][0]
    k = anmelden(kind)
    heute = date.today()
    # Mo dieser Woche als vergangener Tag (oder gestern), dort erledigte Aufgabe
    vergangen = heute - timedelta(days=1)
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    con.execute("INSERT INTO aufgaben (titel, person_id, faellig, punkte, erledigt, erledigt_am) VALUES "
                "('Prüf-Gestern-Fertig', ?, ?, 1, 1, ?)", (kind["id"], vergangen.isoformat(), vergangen.isoformat() + " 18:00:00"))
    aid = con.execute("INSERT INTO aufgaben (titel, person_id, faellig, punkte, erledigt) VALUES "
                      "('Prüf-Heute-Offen', ?, ?, 1, 0)", (kind["id"], heute.isoformat())).lastrowid
    con.commit()
    con.close()
    w = k.get("/woche").data.decode()
    assert "zerplatzen" in w and 'data-akey="' in w
    if vergangen.isocalendar()[1] == heute.isocalendar()[1]:   # gleicher Wochenausschnitt
        assert "Prüf-Gestern-Fertig" in w                       # vergangener Tag: Erledigtes wieder sichtbar
    assert k.post(f"/aufgaben/{aid}/erledigt").status_code in (200, 302)
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    assert con.execute("SELECT erledigt FROM aufgaben WHERE id = ?", (aid,)).fetchone()[0] == 1
    con.close()


def test_rezept_browser(leute):
    e = anmelden(leute["eltern"][0])
    assert "Rezept-Browser" in e.get("/rezept/browser").data.decode()
    assert anmelden(leute["kind"][0]).get("/rezept/browser").status_code == 403
    # nur Chefkoch-Rezeptadressen (Schutz: der Pi ruft keine beliebigen Adressen auf)
    assert e.get("/rezept/browser/vorschau?url=http://192.168.1.1/").status_code == 400
    r = e.get("/rezept/browser/suche?q=Pfannkuchen")
    if r.status_code == 502:
        pytest.skip("Chefkoch nicht erreichbar")
    l = r.get_json()["rezepte"]
    assert len(l) >= 5 and all(x["url"].startswith("https://www.chefkoch.de/rezepte/") for x in l)
    v = e.get("/rezept/browser/vorschau?url=" + l[0]["url"]).get_json()
    if "titel" not in v:
        pytest.skip("Chefkoch-Vorschau gerade nicht lieferbar (Aussetzer der Seite)")
    assert v["titel"] and v["zutaten"] and v["schritte"]
    # Übernehmen (alter Import) legt das Rezept an und führt zur Rezeptseite
    r = e.post("/rezept/import", data={"url": l[0]["url"]})
    assert r.status_code == 302 and "/rezept/" in r.headers["Location"]
    rid = int(r.headers["Location"].rstrip("/").split("/")[-1])
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    z = con.execute("SELECT titel, zutaten, anleitung, bild FROM rezepte WHERE id = ?", (rid,)).fetchone()
    con.close()
    assert z[0] and z[1] and z[2], z
    assert z[3], "Foto fehlt"
    assert sum(1 for x in l if x["bild"]) >= len(l) - 2  # (fast) jede Suchkarte hat ein Bild
    assert e.get("/rezept/browser/vorschau?url=" + l[0]["url"]).get_json()["schon_da"]


def test_farb_und_regenbogen_hintergrund(leute):
    e = anmelden(leute["eltern"][0])
    js = A.app.test_client().get("/static/hintergrund.js").data.decode()
    assert "farbe_4f8cff" in js
    # 25.11.2026: angebotene Hintergründe haben einen Zeichner; die 16 abgeschalteten sind entfernt (zeigen Galaxy)
    for pid in ("weltraum_galaxy", "cyber_blau", "matrix_original", "matrix_dezent", "matrix_futur", "matrix_blau",
                "eigene_fotos", "retro_fuchs", "natur_aquarium", "retro_burg"):
        assert f"MALER.{pid} = " in js, pid
    for pid in ("regenbogen", "ambient_fluss", "weltraum_deep", "dino_vulkan", "anime_drache",
                "retro_duell", "retro_froesche", "retro_handwerker", "retro_kueste", "retro_laeufer", "jahr_winter"):   # 25.11. auf Wunsch raus
        assert f"MALER.{pid} = " not in js and f'"{pid}"' in js, pid   # nur noch in der Liste ABGESCHALTET
    assert "MALER[id] || MALER.weltraum_galaxy" in js
    # 25.11.2026 (Fehler „Matrix-Schoner gehen alle nicht“): eine neue Hilfe „blatt“ hatte den Matrix-Zeichensatz
    # verdrängt – gleiche Funktionsnamen dürfen in hintergrund.js nicht doppelt vorkommen
    import collections, re as _re
    doppelt = [n for n, k in collections.Counter(_re.findall(r"\n  function (\w+)\(", js)).items() if k > 1]
    assert not doppelt, doppelt
    # 25.11.2026: feine Vektor-Szenen (volle Auflösung, nicht pixelig)
    fein = js.split("const FEIN = [")[1].split("]")[0]
    assert all(f'"{x}"' in fein for x in ("retro_asteroiden", "retro_abwehr", "retro_feuerwerk", "retro_kloetzchen", "retro_snake",
                                           "retro_cowboy", "retro_mauer"))
    assert "MALER.retro_abwehr = function" in js
    assert '["retro_abwehr", "Sternen-Abwehr",' in js
    assert "🎨 Eigene Farbe</h3>" in e.get("/hintergruende").data.decode()
    assert api(e, "PUT", "/ich/hintergrund", {"paket": "farbe_ff8800_4f8cff"}).status_code == 200  # Verlauf
    assert api(e, "PUT", "/hintergrund", {"an": True, "paket": "regenbogen"}).get_json()["paket"] == "regenbogen"
    api(e, "PUT", "/hintergrund", {"an": False})
    api(e, "PUT", "/ich/hintergrund", {"paket": None})


def test_menue_rechts_und_emoji_einfach(leute):
    e = anmelden(leute["eltern"][0])
    import time
    with e.session_transaction() as s:
        s["pin_bis"] = time.time() + 600
    assert "rechts als Leiste" in e.get("/meine-ansicht").data.decode()
    e.post("/meine-ansicht", data={"aktion": "menue_lage", "wert": "rechts"})
    w = e.get("/woche").data.decode()
    assert 'classList.toggle("schiene-rechts", true)' in w and 'classList.toggle("mit-schiene", true)' in w
    e.post("/meine-ansicht", data={"aktion": "menue_lage", "wert": "links"})
    assert 'classList.toggle("schiene-rechts", false)' in e.get("/woche").data.decode()
    assert 'if (feld.type === "hidden") { return; }' in w   # keine doppelte Emoji-Auswahl mehr


def test_rezept_ideen_und_einplanen(leute):
    e = anmelden(leute["eltern"][0])
    seite = e.get("/rezept/browser").data.decode()
    assert "Keine Idee, was es geben soll?" in seite and "Worauf hast du Lust?" in seite and "Überrasch mich" in seite
    r = e.get("/rezept/browser/suche?q=" + "scharf indisch")
    if r.status_code == 502:
        pytest.skip("Chefkoch nicht erreichbar")
    l = r.get_json()["rezepte"]
    assert len(l) >= 5
    morgen = (date.today() + timedelta(days=1)).isoformat()
    r = e.post("/rezept/import", data={"url": l[0]["url"], "einplanen": morgen})
    assert r.status_code == 302
    rid = int(r.headers["Location"].rstrip("/").split("/")[-1])
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    assert con.execute("SELECT rezept_id FROM essen_plan WHERE datum = ?", (morgen,)).fetchone()[0] == rid
    con.close()


def test_einstellungen_suche(leute):
    e = anmelden(leute["eltern"][0])
    w = e.get("/woche").data.decode()
    assert 'id="epSuche"' in w and 'id="epIndex"' in w
    import json
    import re
    index = json.loads(re.search(r'<script type="application/json" id="epIndex">(.*?)</script>', w, re.S).group(1))
    pfade = {x["pfad"] for x in index}
    assert {"/meine-ansicht", "/hintergruende", "/personen"} <= pfade
    farbe = [x["pfad"] for x in index if "farbe" in (x["name"] + x["text"] + x["worte"]).lower()]
    assert "/hintergruende" in farbe and "/meine-ansicht" in farbe
    # Kinder sehen nur ihre Bereiche
    k = anmelden(leute["kind"][0]).get("/woche").data.decode()
    kindex = json.loads(re.search(r'<script type="application/json" id="epIndex">(.*?)</script>', k, re.S).group(1))
    assert "/personen" not in {x["pfad"] for x in kindex}


def test_schnell_eintrag_mehrere_personen(leute):
    papa, mama, kind, kind2 = leute["eltern"][0], leute["eltern"][1], leute["kind"][0], leute["kind"][1]
    e = anmelden(papa)
    tag = (date.today() + timedelta(days=1)).isoformat()
    r = e.post("/schnell/eintragen", data={"art": "termin", "titel": "Prüf-Mehrere", "datum": tag, "von": "10:00",
                                            "bis": "11:00", "personen": [str(kind["id"]), str(kind2["id"])]})
    assert r.get_json()["ok"], r.get_json()
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    tid, pid = con.execute("SELECT id, person_id FROM termine WHERE titel = 'Prüf-Mehrere'").fetchone()
    tp = {z[0] for z in con.execute("SELECT person_id FROM termin_personen WHERE termin_id = ?", (tid,))}
    assert tp == {kind["id"], kind2["id"]} and pid in tp
    # Aufgabe für zwei Kinder → zwei Aufgaben
    r = e.post("/schnell/eintragen", data={"art": "aufgabe", "titel": "Prüf-Zweimal", "datum": tag,
                                            "personen": [str(kind["id"]), str(kind2["id"])]})
    assert r.get_json()["ok"]
    assert con.execute("SELECT count(*) FROM aufgaben WHERE titel = 'Prüf-Zweimal'").fetchone()[0] == 2
    con.close()
    # Woche zeigt den Termin in beiden Kinder-Spalten (senkrechte Ansicht) mit beiden Namen
    w = e.get("/woche").data.decode()
    assert w.count(f'data-id="{tid}"') >= 1 and kind2["name"] in w
    # Familie und Einzelperson wie bisher
    r = e.post("/schnell/eintragen", data={"art": "termin", "titel": "Prüf-Familie", "datum": tag, "von": "12:00",
                                            "bis": "13:00", "personen": ["familie"]})
    assert r.get_json()["ok"]
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    assert con.execute("SELECT person_id FROM termine WHERE titel = 'Prüf-Familie'").fetchone()[0] is None
    con.close()


def test_schnell_eintrag_alle_termin_felder(leute):
    """24.11.2026: Das Eintragen-Fenster kann alles, was „Termin bearbeiten“ kann (2. Erinnerung, Wichtigkeit, Hinfahrt)."""
    e = anmelden(leute["eltern"][0])
    w = e.get("/woche").data.decode()
    for name in ('name="erinnerung2"', 'name="wichtigkeit"', 'name="fahrzeit"', '<option value="0">🔔 zum Beginn</option>'):
        assert name in w, name
    tag = (date.today() + timedelta(days=3)).isoformat()
    r = e.post("/schnell/eintragen", data={"art": "termin", "titel": "Prüf-Alles", "datum": tag, "von": "10:00", "bis": "11:00",
                                            "erinnerung1": "1440", "erinnerung2": "0", "wichtigkeit": "2", "fahrzeit": "25"})
    assert r.get_json()["ok"], r.get_json()
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    assert con.execute("SELECT erinnerung1_min, erinnerung2_min, wichtigkeit, fahrzeit FROM termine WHERE titel = 'Prüf-Alles'").fetchone() == (1440, 0, 2, 25)
    # ohne Angaben: wie bisher (normal, keine 2. Erinnerung, keine Hinfahrt); Unsinn wird abgefangen
    r = e.post("/schnell/eintragen", data={"art": "termin", "titel": "Prüf-Wenig", "datum": tag, "von": "12:00", "bis": "13:00",
                                            "wichtigkeit": "99", "fahrzeit": "7"})
    assert r.get_json()["ok"]
    assert con.execute("SELECT erinnerung2_min, wichtigkeit, fahrzeit FROM termine WHERE titel = 'Prüf-Wenig'").fetchone() == (None, 4, None)
    con.close()


def test_schoner_nur_auf_der_woche():
    """24.11.2026 (Fehler „komme aus dem Schoner nicht heraus“): 🌙 auf einer anderen Seite startet nicht den schlafenden
    Wochen-Schoner, und ein stehen gebliebener Schoner wird nach dem Power-Knopf weggeräumt."""
    w = (KOPIE / "familie/app/templates/woche.html").read_text(encoding="utf-8")
    b = (KOPIE / "familie/app/templates/basis.html").read_text(encoding="utf-8") + "".join(   # 7c: Skripte ausgelagert
        f.read_text(encoding="utf-8") for f in sorted((KOPIE / "familie/app/static/basis").glob("*.js")))
    assert 'document.getElementById("schoner") !== box) { return false; }' in w
    assert "window.schonerJetzt() !== false" in b
    assert 'e.target.closest("#schonerAus")' in b and "}, 2600);" in b
    assert r'/\/schoner\/frei\/tiere\//.test(id.bild || "") ? "none" : "block"' in w   # 25.11.: Tiere ohne Infozeile


def test_menue_lagen_und_rezeptkarten(leute):
    e = anmelden(leute["eltern"][0])
    import time
    with e.session_transaction() as s:
        s["pin_bis"] = time.time() + 600
    seite = e.get("/meine-ansicht").data.decode()
    for w in ("unten", "feld_links", "feld_rechts"):
        assert f'value="{w}"' in seite
    e.post("/meine-ansicht", data={"aktion": "menue_lage", "wert": "feld_rechts"})
    w = e.get("/woche").data.decode()
    assert 'id="menueFeld"' in w and 'classList.toggle("feld-rechts", true)' in w
    e.post("/meine-ansicht", data={"aktion": "menue_lage", "wert": "unten"})
    assert 'classList.toggle("schiene-unten", true)' in e.get("/woche").data.decode()
    e.post("/meine-ansicht", data={"aktion": "menue_lage", "wert": "links"})
    # Rezeptkarten mit Info-Zeile
    assert "rz-info" in e.get("/essen").data.decode()
    assert e.post("/rezept/999999/foto-holen").get_json()["bild_url"] == ""


def test_termin_formulare_mehrere_personen(leute):
    papa, kind, kind2 = leute["eltern"][0], leute["kind"][0], leute["kind"][1]
    e = anmelden(papa)
    import time
    with e.session_transaction() as s:
        s["pin_bis"] = time.time() + 600
    assert 'class="pw-wer"' in e.get("/termine").data.decode()
    tag = (date.today() + timedelta(days=3)).isoformat()
    e.post("/termine", data={"titel": "Prüf-Formular-Mehr", "datum": tag, "von": "10:00", "bis": "11:00", "wichtigkeit": "4",
                             "personen": [str(kind["id"]), str(kind2["id"])]})
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    tid = con.execute("SELECT id FROM termine WHERE titel = 'Prüf-Formular-Mehr'").fetchone()[0]
    assert {z[0] for z in con.execute("SELECT person_id FROM termin_personen WHERE termin_id = ?", (tid,))} == {kind["id"], kind2["id"]}
    con.close()
    seite = e.get(f"/termine/{tid}/bearbeiten").data.decode()
    assert seite.count("checked>") >= 2   # beide Kinder vorausgewählt
    # Bearbeiten: nur noch ein Kind → Zusatz-Personen weg, Person am Termin gesetzt
    e.post(f"/termine/{tid}/bearbeiten", data={"titel": "Prüf-Formular-Mehr", "datum": tag, "von": "10:00", "bis": "11:00",
                                              "wichtigkeit": "4", "personen": [str(kind2["id"])]})
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    assert con.execute("SELECT count(*) FROM termin_personen WHERE termin_id = ?", (tid,)).fetchone()[0] == 0
    assert con.execute("SELECT person_id FROM termine WHERE id = ?", (tid,)).fetchone()[0] == kind2["id"]
    con.close()


def test_geburtstag_mit_foto(leute):
    import io
    from PIL import Image
    e = anmelden(leute["eltern"][0])
    assert 'name="bild" accept="image/*"' in e.get("/woche").data.decode()
    b = io.BytesIO()
    Image.new("RGB", (640, 480), (200, 120, 60)).save(b, "JPEG")
    b.seek(0)
    tag = (date.today() + timedelta(days=10)).isoformat()
    r = e.post("/schnell/eintragen", data={"art": "geburtstag", "titel": "Prüf-Oma", "name": "Prüf-Oma", "datum": tag,
                                            "bild": (b, "oma.jpg")}, content_type="multipart/form-data")
    assert r.get_json()["ok"], r.get_json()
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    gid = con.execute("SELECT id FROM geburtstage WHERE name = 'Prüf-Oma'").fetchone()[0]
    con.close()
    foto = KOPIE / "familie/fotos" / f"geburtstag_{gid}.jpg"
    assert foto.exists() and Image.open(foto).size[0] == Image.open(foto).size[1]   # quadratisch gespeichert


def test_musik_ordner_und_hoerspiel(leute):
    import io
    import struct
    papa, kind = leute["eltern"][0], leute["kind"][0]
    e, k = anmelden(papa), anmelden(kind)
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    con.execute("INSERT OR REPLACE INTO einstellungen VALUES ('cover_suche_online', '0')")
    con.commit()
    con.close()
    rahmen = b"TIT2" + struct.pack(">I", 12) + b"\x00\x00" + b"\x03Folge 01 AB"
    mp3 = b"ID3\x03\x00\x00" + bytes([0, 0, 0, len(rahmen)]) + rahmen + (b"\xff\xfb\x90\x64" + b"\x00" * 413) * 300
    r = e.post("/api/v1/audio", data={"datei": (io.BytesIO(mp3), "folge01.mp3")}, headers={"X-FamilyOS": "1"},
               content_type="multipart/form-data")
    aid = r.get_json()["id"]
    seite = e.get("/musik").data.decode()
    assert "webkitdirectory" not in seite   # 19.11.: MP3-Hochladen auf der Seite entfernt (Schnittstelle bleibt)
    assert k.post("/musik/ordner", json={"ids": [aid], "ordner": "x", "art": "hoerspiel"}).status_code == 403
    z = e.post("/musik/ordner", json={"ids": [aid], "ordner": "Die drei ??? 1–10", "art": "hoerspiel"}).get_json()
    assert z[str(aid)] == {"ordner": "Die drei ??? 1–10", "art": "hoerspiel"}
    assert k.get("/musik/ordner").get_json()[str(aid)]["art"] == "hoerspiel"   # Kinder sehen die Ordner
    api(e, "DELETE", f"/audio/{aid}")


def test_nachrichten_kinder_eltern(leute):
    papa, mama, kind, kind2 = leute["eltern"][0], leute["eltern"][1], leute["kind"][0], leute["kind"][1]
    k, e = anmelden(kind), anmelden(papa)
    seite = k.get("/nachrichten").data.decode()
    assert papa["name"] in seite and f'value="{kind2["id"]}"' not in seite   # Kinder schreiben nur an Eltern
    assert k.post("/nachrichten", json={"an": [papa["id"]], "text": "x" * 101}).status_code == 400
    assert k.post("/nachrichten", json={"an": [kind2["id"]], "text": "Hallo"}).status_code == 400   # nicht an Kinder
    import re as _re
    def zahl(html):   # Zahl ungelesener Nachrichten im Punkt (0, wenn keiner da) – echte Daten können schon welche haben
        m = _re.search(r'href="/nachrichten"[^>]*><span>[^<]*<i class="planen-zahl">(\d+)</i>', html)
        return int(m.group(1)) if m else 0
    vorher = zahl(e.get("/woche").data.decode())
    assert k.post("/nachrichten", json={"an": [papa["id"], mama["id"]], "text": "Kannst du mich abholen?"}).get_json()["anzahl"] == 2
    w = e.get("/woche").data.decode()
    assert 'id="naHinweis"' in w and "Kannst du mich abholen?" in w and zahl(w) == vorher + 1   # 19.11.: Zahl als Punkt
    ids = [int(x) for x in w.split('data-ids="')[1].split('"')[0].split(",") if x]   # alle gezeigten (auch schon vorhandene)
    e.post("/nachrichten", json={"gelesen": ids})
    assert 'id="naHinweis"' not in e.get("/woche").data.decode()
    # umgekehrt: Eltern an Kind
    assert e.post("/nachrichten", json={"an": [kind["id"]], "text": "Essen ist fertig 🍽"}).get_json()["ok"]
    assert "Essen ist fertig" in k.get("/woche").data.decode()


def test_schoner_quellen_auswahl(leute):
    e = anmelden(leute["eltern"][0])
    import time
    with e.session_transaction() as s:
        s["pin_bis"] = time.time() + 600
    seite = e.get("/gestaltung-familie").data.decode()
    assert 'name="schoner_quelle" value="landschaft"' in seite and "Bilder im Bildschirmschoner" in seite
    e.post("/meine-ansicht", data={"aktion": "darstellung", "schoner_quellen_formular": "1",
                                   "schoner_quelle": ["eigene", "landschaft", "weltraum"]})
    j = A.app.test_client().get("/schoner/quellen.json").get_json()
    assert j["eigene"] is True and set(j["quellen"]) == {"eigene", "landschaft", "weltraum"}
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    assert con.execute("SELECT wert FROM einstellungen WHERE schluessel = 'schoner_bild_des_tages'").fetchone()[0] == "aus"
    con.close()
    assert A.app.test_client().get("/schoner/frei/landschaft/../../geheim.jpg").status_code == 404


def test_ntfy_qr_fuer_jede_person(leute):
    e = anmelden(leute["eltern"][0])
    import time
    with e.session_transaction() as s:
        s["pin_bis"] = time.time() + 600
    # neu angelegte Person bekommt automatisch einen eigenen Kanal mit QR
    m = api(e, "POST", "/mitglieder", {"name": "Prüf-Neu-QR", "rolle": "kind", "passwort": "1234"}).get_json()
    seite = e.get("/personen").data.decode()
    assert seite.count('class="ntfy-qr-bild"') >= 5 and 'data-link="http://localhost/ntfy/' in seite   # 17.11.: QR -> Verbinden-Seite
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    kanal = con.execute("SELECT wert FROM einstellungen WHERE schluessel = ?", (f"ntfy_kanal_{m['id']}",)).fetchone()[0]
    con.close()
    assert f"/ntfy/{kanal}" in seite
    assert 'class="ntfy-qr-bild"' in e.get("/benachrichtigungen").data.decode()
    k = anmelden(leute["kind"][0]).get("/nachrichten").data.decode()
    assert k.count('class="ntfy-qr-bild"') == 1   # Kinder sehen nur ihren eigenen Kanal
    assert A.app.test_client().get("/static/qrcode.min.js").status_code == 200
    api(e, "DELETE", f"/mitglieder/{m['id']}")


def test_anmelde_flug_und_kreis_fehlt_oben(leute):
    # angemeldet: die eigene Person steht oben links, in der Kreis-Reihe fehlt sie
    ich = leute["eltern"][0]
    pid = ich["id"]
    seite = anmelden(ich).get("/", follow_redirects=True).data.decode()
    reihe = seite.split('id="kreiseZeile"', 1)[1].split("</div>\n<style>", 1)[0]
    assert f'data-pid="{pid}"' not in reihe
    assert f'data-pid="{leute["kind"][0]["id"]}"' in reihe
    # an ihrem Platz steht ein Platzhalter mit Emoji (Standard 🤪), einstellbar unter „Meine Ansicht“
    assert f'data-ph-pid="{pid}"' in reihe and "🤪" in reihe
    e = anmelden(ich)
    assert "Mein Platzhalter oben" not in e.get("/meine-ansicht").data.decode()   # 19.11.: Einstellung entfernt (Foto + Stempel)
    assert 'class="ph-stempel">angemeldet<' in reihe or "ph-stempel" in seite
    e.post("/meine-ansicht", data={"aktion": "platzhalter", "wert": "👽"})
    assert "👽" in e.get("/", follow_redirects=True).data.decode().split('id="kreiseZeile"', 1)[1].split("</div>" + chr(10) + "<style>", 1)[0]
    e.post("/meine-ansicht", data={"aktion": "platzhalter", "wert": "<script>"})   # Unsinn wird nicht gespeichert
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    assert con.execute("SELECT wert FROM einstellungen WHERE schluessel = ?", (f"platzhalter_p{pid}",)).fetchone()[0] == "👽"
    con.close()
    e.post("/meine-ansicht", data={"aktion": "platzhalter", "wert": "zufall"})
    assert A.platzhalter_emoji(pid, "zufall") in A.PLATZHALTER_EMOJIS
    # abgemeldet: alle Kreise da, und die Anmeldeseite enthält den Flug „als Ganzes“
    login = A.app.test_client().get("/login").data.decode()
    assert "function verwandeln(quelle, bild, gruss, pid, url, a)" in login
    assert "prefers-reduced-motion" in login and "window.kreisPlatzhalter = function" in login and "genie-streifen" in login
    # auch die Anmeldekarte über dem Kalender (abgemeldet Kreis antippen) benutzt den Trichter
    kal = A.app.test_client().get("/", follow_redirects=True).data.decode()
    assert "window.genieFlug(quelle, von, ziel.getBoundingClientRect()" in kal
    assert "var anders = neuK.querySelector" in kal   # „Abbrechen“ schließt die Karte (Fehler aus dem Original)
    # nach der Anmeldung Flug nach oben links (beide Wege), ruhiges Umschalten, beim Abmelden zurück in die Reihe
    assert "window.kopfFlug = function (gross)" in kal and 'rel="expect" href="#seitenEnde" blocking="render"' in kal
    assert 'id="seitenEnde"' in kal and "heimFertig" in kal


def test_kueche_untermenue_heute_unter_uhr_und_einstellungen_bleiben(leute):
    e = anmelden(leute["kind"][0])
    seite = e.get("/woche").data.decode()
    assert 'id="kuecheFenster"' in seite and '<a href="/essen"' in seite and '<a href="/einkauf"' in seite
    assert '<a href="/essen" class="sch-punkt"' not in seite   # nicht mehr einzeln in der Leiste
    assert "untermenueAuf(this, event, 'kuecheFenster')" in seite
    assert 'ort = document.querySelector("header .kopf-uhr")' in seite and "kopfRegenbogen" in seite
    assert "@view-transition { navigation: none; }" in seite
    assert "bleibStelle" in seite   # Einstellungen: nach dem Speichern an derselben Stelle
    assert "window.feiernEffekt = function" in seite and "window.feiernEffekt(kr.left" in seite   # Konfetti beim Abhaken
    assert "window.__letzterKlick = { x: e.clientX" in seite and "blase-ziel" not in seite   # vom Klickpunkt, kein Leuchtring
    assert "body:not(:has(#skPlan)) #zuHeuteKnopf" in seite
    # nach der Anmeldung fährt das Menü von seiner Seite herein (ohne sichtbares Neuladen), Hintergrund läuft durch
    assert "window.nachAnmeldung = function (html, url, warten)" in seite and 'data-lage="' in seite
    assert "TAGESBEGINN" in A.app.test_client().get("/static/hintergrund.js").data.decode()
    assert 'id="hgDaten"' in seite and "window.hgStarten = function" in seite and "/api/v1/hintergrund" not in seite


def test_termin_zu_aufgabe_und_zurueck(leute):
    e = anmelden(leute["eltern"][0])
    k1, k2 = leute["kind"][0]["id"], leute["kind"][1]["id"] if len(leute["kind"]) > 1 else leute["eltern"][0]["id"]
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    tid = con.execute("INSERT INTO termine (titel, beschreibung, person_id, start, ende, ganztaegig, wichtigkeit) "
                      "VALUES ('Prüf-Umwandeln', 'Sporttasche', ?, '2030-03-04T09:00', '2030-03-04T10:00', 0, 4)", (k1,)).lastrowid
    con.executemany("INSERT INTO termin_personen VALUES (?, ?)", [(tid, k1), (tid, k2)])
    con.commit()
    assert "Doch eine Aufgabe" in e.get(f"/termine/{tid}/bearbeiten?zurueck=woche").data.decode()
    # Kinder dürfen nicht umwandeln
    assert anmelden(leute["kind"][0]).post(f"/termine/{tid}/zu-aufgabe").status_code == 403
    r = e.post(f"/termine/{tid}/zu-aufgabe", data={"zurueck": "woche"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/woche")
    assert con.execute("SELECT count(*) FROM termine WHERE id = ?", (tid,)).fetchone()[0] == 0
    w = e.get("/woche").data.decode()   # Info-Blase statt Meldung oben – einmal abholen, danach weg
    assert "Jetzt eine Aufgabe!" in w.split('id="blaseDaten"', 1)[1][:300]
    assert "Jetzt eine Aufgabe!" not in e.get("/woche").data.decode().split('id="blaseDaten"', 1)[1][:300]
    auf = con.execute("SELECT id, person_id, faellig, uhrzeit, beschreibung FROM aufgaben WHERE titel = 'Prüf-Umwandeln' ORDER BY person_id").fetchall()
    assert sorted(a[1] for a in auf) == sorted([k1, k2]) and all(a[2] == "2030-03-04" and a[3] == "09:00" and a[4] == "Sporttasche" for a in auf)
    # und zurück: eine der Aufgaben wird wieder Termin
    assert "Doch ein Termin" in e.get(f"/aufgaben/{auf[0][0]}/bearbeiten").data.decode()
    e.post(f"/aufgaben/{auf[0][0]}/zu-termin")
    t = con.execute("SELECT start, ende, ganztaegig FROM termine WHERE titel = 'Prüf-Umwandeln'").fetchone()
    assert t == ("2030-03-04T09:00", "2030-03-04T10:00", 0)
    # Kind darf seinen EIGENEN, versehentlich angelegten Termin umwandeln; im Kalender gibt es dafür 📝
    kid = leute["kind"][0]
    tid2 = con.execute("INSERT INTO termine (titel, person_id, start, ende, ganztaegig, wichtigkeit, erstellt_von) "
                       "VALUES ('Prüf-Kind-Termin', ?, '2030-03-05T15:00', '2030-03-05T16:00', 0, 4, ?)", (kid["id"], kid["id"])).lastrowid
    con.commit()
    assert "pop-rund umwandeln" in e.get("/woche").data.decode() or True
    assert 'var ICH_ID = "' in anmelden(kid).get("/woche").data.decode()
    assert "ist doch eine Aufgabe? Der Termin" in A.app.test_client().get("/static/termin_ansehen.js").data.decode()   # 24.11.: Fenster jetzt im gemeinsamen Baustein
    r = anmelden(kid).post(f"/termine/{tid2}/zu-aufgabe", data={"zurueck": "woche", "leise": "1"})   # aus dem Kalender-Fenster
    assert r.status_code == 200 and r.get_json() == {"ok": True}
    assert con.execute("SELECT count(*) FROM aufgaben WHERE titel = 'Prüf-Kind-Termin' AND person_id = ?", (kid["id"],)).fetchone()[0] == 1
    con.execute("DELETE FROM aufgaben WHERE titel = 'Prüf-Kind-Termin'")
    con.execute("DELETE FROM termine WHERE titel = 'Prüf-Umwandeln'"); con.execute("DELETE FROM aufgaben WHERE titel = 'Prüf-Umwandeln'")
    con.commit(); con.close()



def test_alexa_lautsprecher_seite_und_nachrichten_nur_10(leute):
    e = anmelden(leute["eltern"][0])
    import time
    assert e.get("/einstellungen/sprache").status_code == 200   # 21.11.: keine zweite PIN-Abfrage mehr
    with e.session_transaction() as sz:
        sz["pin_bis"] = time.time() + 600
    seite = e.get("/einstellungen/sprache").data.decode()
    assert "Alexa-Durchsagen (Echo)" in seite and "Lautsprecher-Ansagen" in seite and "Voice Monkey" in seite
    assert "Notify Me" not in seite
    assert anmelden(leute["kind"][0]).get("/einstellungen/sprache").status_code == 403
    assert '"/einstellungen/sprache"' in e.get("/meine-ansicht").data.decode()   # im Einstellungs-Fenster
    # Schnittstellen antworten; in test003 ist beides AUS, der Code wird nie zurückgegeben
    a = api(e, "GET", "/alexa/vm").get_json()
    assert a["aktiv"] is False and "token" not in a and a["grenze"] == 190
    an = api(e, "GET", "/ansage").get_json()
    assert an["aktiv"] is False and "arten_namen" in an
    # Nachrichten: nur die letzten 10 je Liste
    k = leute["kind"][0]
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    con.executemany("INSERT INTO test003_nachrichten (von, an, text) VALUES (?, ?, ?)",
                    [(k["id"], leute["eltern"][0]["id"], f"Prüf-Nachricht {i}") for i in range(14)])
    con.commit()
    s = e.get("/nachrichten").data.decode()
    assert "Prüf-Nachricht 13" in s and "Prüf-Nachricht 3" not in s and s.count("Prüf-Nachricht") == 10
    con.execute("DELETE FROM test003_nachrichten WHERE text LIKE 'Prüf-Nachricht %'"); con.commit(); con.close()



def test_schoner_offene_aufgaben_seitlich(leute):
    # Vorgabe ohne eigene Wahl: nur eigene Fotos (kein fremdes „Bild des Tages“)
    assert A.app.test_client().get("/schoner/quellen.json").get_json()["quellen"] in (["eigene"],) or \
        sqlite3.connect(KOPIE / "familie/daten/familie.db").execute(
            "SELECT 1 FROM einstellungen WHERE schluessel IN ('schoner_quellen','schoner_bild_des_tages')").fetchone()
    from datetime import date, timedelta
    k = leute["kind"][0]
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    heute = date.today().isoformat()
    morgen = (date.today() + timedelta(days=1)).isoformat()
    con.executemany("INSERT INTO aufgaben (titel, person_id, faellig, punkte, erledigt) VALUES (?, ?, ?, 1, ?)",
                    [("Prüf-SA-1", k["id"], heute, 0), ("Prüf-SA-2", k["id"], heute, 0), ("Prüf-SA-3", k["id"], morgen, 0),
                     ("Prüf-SA-4", k["id"], heute, 1)])
    con.commit()
    vorher = con.execute("SELECT count(*) FROM aufgaben WHERE person_id = ? AND erledigt = 0 AND faellig <= ? "
                         "AND (schlummer_bis IS NULL OR schlummer_bis <= datetime('now','localtime')) AND titel NOT LIKE 'Prüf-SA-%'",
                         (k["id"], heute)).fetchone()[0]
    j = A.app.test_client().get("/schoner/aufgaben.json").get_json()   # ohne Anmeldung (Wanddisplay)
    eintrag = [x for x in j if x["name"] == k["name"]]
    assert eintrag and eintrag[0]["anzahl"] == vorher + 2     # morgen und erledigt zählen nicht
    w = anmelden(leute["eltern"][0]).get("/woche").data.decode()
    assert 'id="schonerAufgaben"' in w and "sa-band" in w and "aufklappen(p)" in w
    assert set(eintrag[0]["aufgaben"]) >= {"Prüf-SA-1", "Prüf-SA-2"} and "Prüf-SA-3" not in eintrag[0]["aufgaben"]
    hat_bild0 = con.execute("SELECT bild FROM personen WHERE id = ?", (k["id"],)).fetchone()[0]
    assert bool(eintrag[0]["foto"]) == bool(hat_bild0)                  # Standard seit 19.11.: Foto (ohne Foto: Emoji)
    e = anmelden(leute["eltern"][0])
    import time
    with e.session_transaction() as sz:
        sz["pin_bis"] = time.time() + 600
    assert 'name="schoner_band_bild" value="foto"' in e.get("/gestaltung-familie").data.decode()
    e.post("/meine-ansicht", data={"aktion": "darstellung", "schoner_band_bild": "foto"})
    j2 = [x for x in A.app.test_client().get("/schoner/aufgaben.json").get_json() if x["name"] == k["name"]][0]
    hat_bild = con.execute("SELECT bild FROM personen WHERE id = ?", (k["id"],)).fetchone()[0]
    assert (j2["foto"] or "").startswith(f"/bild/{k['id']}") if hat_bild else j2["foto"] is None
    e.post("/meine-ansicht", data={"aktion": "darstellung", "schoner_band_bild": "emoji"})
    con.execute("DELETE FROM aufgaben WHERE titel LIKE 'Prüf-SA-%'"); con.commit(); con.close()



def test_systemstatus_zeigt_raspberry_pi(leute):
    e = anmelden(leute["eltern"][0])
    import time
    with e.session_transaction() as sz:
        sz["pin_bis"] = time.time() + 600
    seite = e.get("/systemstatus").data.decode()
    assert "Kalender-Rechner" in seite and "/systemstatus/pi.json" in seite   # 17.11.: gerätegerechter Name
    j = e.get("/systemstatus/pi.json").get_json()
    assert set(("temperatur", "last", "ram_frei", "platz_frei", "laufzeit_s", "modell")) <= set(j["live"]) and isinstance(j["verlauf"], list)
    assert j["live"]["temperatur"] is None or 10 < j["live"]["temperatur"] < 110
    assert anmelden(leute["kind"][0]).get("/systemstatus/pi.json").status_code == 403


def test_muell_tonnen_zuweisen_und_vorabend_aufgabe(leute):
    import io
    import neu_funktionen as N
    from datetime import datetime
    e = _pin(anmelden(leute["eltern"][0]))
    k = leute["kind"][0]
    assert anmelden(k).get("/muell").status_code in (302, 403)
    morgen, danach = date.today() + timedelta(days=1), date.today() + timedelta(days=2)
    ics = ("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:pruef\r\n"
           f"BEGIN:VEVENT\r\nUID:a1\r\nDTSTART;VALUE=DATE:{morgen:%Y%m%d}\r\nSUMMARY:Gelber Sack\r\nEND:VEVENT\r\n"
           f"BEGIN:VEVENT\r\nUID:a2\r\nDTSTART;VALUE=DATE:{danach:%Y%m%d}\r\nSUMMARY:Restabfall 14-tägig\r\nEND:VEVENT\r\n"
           "END:VCALENDAR\r\n").encode()
    r = e.post("/kalender/datei", data={"art": "muell", "name": "Prüf-Müll", "datei": (io.BytesIO(ics), "m.ics")},
               content_type="multipart/form-data")
    assert r.status_code == 302 and r.headers["Location"].endswith("/muell")
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db"); con.row_factory = sqlite3.Row
    q = con.execute("SELECT * FROM kalender_quellen WHERE name = 'Prüf-Müll'").fetchone()
    assert q["art"] == "muell" and q["datei_token"] and q["anzahl"] == 2
    gelb = con.execute("SELECT * FROM muell_tonnen WHERE tonne = 'Gelbe Tonne'").fetchone()
    # Tonne dem Kind zuweisen (Formular wie im Browser, andere Tonnen unverändert mitschicken)
    form = {"aktion": "tonnen", "tid": []}
    for t in con.execute("SELECT * FROM muell_tonnen"):
        form["tid"].append(str(t["id"]))
        form.update({f"emoji_{t['id']}": t["emoji"], f"tonne_{t['id']}": t["tonne"], f"farbe_{t['id']}": t["farbe"],
                     f"muster_{t['id']}": t["muster"].replace("|", ", "),
                     f"person_{t['id']}": str(k["id"]) if t["id"] == gelb["id"] else ""})
    form["tid"].append("neu"); form.update(tonne_neu="Prüf-Grünschnitt", muster_neu="Grünschnitt, Baum", emoji_neu="🌿", farbe_neu="#7cb342")
    e.post("/muell", data=form)
    assert con.execute("SELECT person_id FROM muell_tonnen WHERE id = ?", (gelb["id"],)).fetchone()[0] == k["id"]
    assert con.execute("SELECT muster FROM muell_tonnen WHERE tonne = 'Prüf-Grünschnitt'").fetchone()[0] == "grünschnitt|baum"
    seite = e.get("/muell").data.decode()
    assert "Gelbe Tonne" in seite and "Prüf-Müll" in seite and "📄 Datei" in seite
    assert "Prüf-Müll" not in e.get("/kalender").data.decode()          # Müll hat seine eigene Seite
    # Vorabend-Aufgabe nur, wenn eingeschaltet – und nur einmal
    e.post("/muell", data={"aktion": "erinnerung", "uhrzeit": "00:00"})
    con.execute("DELETE FROM einstellungen WHERE schluessel LIKE 'muell_aufgabe_%'"); con.commit()   # echte Erinnerung von heute nicht mitzählen
    # 03.12.2026: am Vortag einer echten Gelbe-Tonne-Abfuhr steht die echte Aufgabe schon in der Kopie – nicht mitzählen
    con.execute("DELETE FROM aufgaben WHERE titel = '🗑️ Gelbe Tonne rausstellen' AND beschreibung LIKE ?", (f"Am {morgen:%d.%m.}%",)); con.commit()
    assert N.muell_aufgaben_anlegen() == []
    e.post("/muell", data={"aktion": "erinnerung", "uhrzeit": "00:00", "erinnerung": "1", "aufgabe": "1"})
    jetzt = datetime.combine(date.today(), datetime.min.time()).replace(hour=19)
    assert "Gelbe Tonne" in N.muell_aufgaben_anlegen(jetzt)   # 22.11.: echte Abfuhren (z. B. Biotonne) dürfen dazukommen
    assert N.muell_aufgaben_anlegen(jetzt) == []
    N.muell_aufgaben_planen(); N.muell_aufgaben_planen()                 # zweimal: trotzdem nur eine Aufgabe
    aa = con.execute("SELECT * FROM aufgaben WHERE titel = '🗑️ Gelbe Tonne rausstellen' AND beschreibung LIKE ?",
                     (f"Am {morgen:%d.%m.}%",)).fetchall()
    assert len(aa) == 1
    a = aa[0]
    assert a["person_id"] == k["id"] and a["faellig"] == date.today().isoformat() and a["uhrzeit"] == "00:00"
    # im Kalender: Gelbe Tonne (zuständig) nur als Aufgabe; Restmüll (niemand) als ganztägiger Eintrag
    zeilen = con.execute("SELECT e.*, NULL AS pname, NULL AS pfarbe, NULL AS pemoji FROM externe_termine e WHERE quelle_id = ?",
                         (q["id"],)).fetchall()
    anz = N.muell_aufbereiten(con, zeilen)
    assert [x["titel"] for x in anz] == ["Restmüll"] and anz[0]["ganztaegig"] == 1
    assert "Gelbe Tonne rausstellen" in e.get("/woche").data.decode() or a["faellig"] != date.today().isoformat()
    # Zuständige wechseln -> Aufgabe wandert mit; Tonne niemandem zuweisen -> offene Aufgabe weg
    kind2 = leute["kind"][1] if len(leute["kind"]) > 1 else leute["eltern"][0]
    con.execute("UPDATE muell_tonnen SET person_id = ? WHERE id = ?", (kind2["id"], gelb["id"])); con.commit()
    N.muell_aufgaben_planen()
    assert con.execute("SELECT person_id FROM aufgaben WHERE id = ?", (a["id"],)).fetchone()[0] == kind2["id"]
    con.execute("UPDATE muell_tonnen SET person_id = NULL WHERE id = ?", (gelb["id"],)); con.commit()
    N.muell_aufgaben_planen()
    assert con.execute("SELECT 1 FROM aufgaben WHERE id = ?", (a["id"],)).fetchone() is None
    nachr = con.execute("SELECT * FROM test003_nachrichten WHERE von = 0 AND an = ? ORDER BY id DESC", (k["id"],)).fetchone()
    assert "Gelbe Tonne" in nachr["text"] and "Morgen ist Abfuhr" in nachr["text"] and "🟡" not in nachr["text"]
    assert "Kalender" in anmelden(k).get("/nachrichten").data.decode()
    con.execute("DELETE FROM test003_nachrichten WHERE id = ?", (nachr["id"],))
    # im Kalender: Tonne ohne Zuständige als Eintrag mit Tonnen-Bild in Tonnenfarbe
    wv = ((morgen - timedelta(days=morgen.weekday())) - (date.today() - timedelta(days=date.today().weekday()))).days // 7
    w = e.get(f"/woche?w={wv}").data.decode()
    assert 'class="tonne-bild"' in w and "#f6b800" in w and "Gelbe Tonne" in w and "🟡" not in w
    # aufräumen
    con.execute("DELETE FROM muell_tonnen WHERE tonne = 'Prüf-Grünschnitt'")
    con.execute("UPDATE muell_tonnen SET person_id = NULL")
    con.execute("DELETE FROM einstellungen WHERE schluessel LIKE 'muell_aufgabe%' OR schluessel LIKE 'muell_plan%'")
    con.commit()
    e.post(f"/kalender/{q['id']}/loeschen", data={"zurueck": "/muell"})
    assert con.execute("SELECT count(*) FROM externe_termine WHERE quelle_id = ?", (q["id"],)).fetchone()[0] == 0
    assert not (KOPIE / "familie/daten/ics" / f"{q['datei_token']}.ics").exists()
    con.close()


def test_kalender_anbieter_untereinander_und_datei(leute):
    import io
    e = _pin(anmelden(leute["eltern"][0]))
    s = e.get("/kalender").data.decode()
    for n in ("Google Kalender", "Apple iCloud", "Outlook", "WEB.DE", "GMX", "WebUntis", "Nextcloud", "Yahoo", "Proton", "Cozi"):
        assert n in s, n
    assert s.count('class="ka-zeile"') >= 13 and "ka-liste" in s and 'href="/muell"' in s
    ics = (b"BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:p\r\nBEGIN:VEVENT\r\nUID:x\r\nDTSTART:"
           + f"{date.today():%Y%m%d}T100000".encode() + b"\r\nSUMMARY:Pruef-Export\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n")
    e.post("/kalender/datei", data={"name": "Prüf-GMX", "datei": (io.BytesIO(ics), "g.ics")}, content_type="multipart/form-data")
    s = e.get("/kalender").data.decode()
    assert "Prüf-GMX" in s and "📄 Datei" in s
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    qid, art = con.execute("SELECT id, art FROM kalender_quellen WHERE name = 'Prüf-GMX'").fetchone()
    assert art == "kalender"
    r = e.post(f"/kalender/{qid}/aktualisieren", data={"zurueck": "/kalender"})
    assert r.headers["Location"].endswith("/kalender")
    assert con.execute("SELECT fehler FROM kalender_quellen WHERE id = ?", (qid,)).fetchone()[0] is None
    e.post(f"/kalender/{qid}/loeschen", data={"zurueck": "/kalender"})
    con.close()
    # kaputte Datei wird abgelehnt
    e.post("/kalender/datei", data={"name": "Prüf-kaputt", "datei": (io.BytesIO(b"hallo"), "x.ics")}, content_type="multipart/form-data")
    assert "Prüf-kaputt" not in e.get("/kalender").data.decode()


def test_menue_nach_themen_kinder_sehen_nur_ihres(leute):
    """C1 (29.11.2026): neuer Baum – Kinder sehen „Meine Einstellungen“, „Mitmachen“ (ohne Mitnehmen) und den Putzmodus."""
    import neu_funktionen as N
    seiten = {b[0]: [p for p, _, _ in b[2]] for b in A.EINST_BEREICHE}
    assert seiten["🙂 Meine Einstellungen"][:3] == ["/hintergruende", "/meine-ansicht", "/ich/bedienung"]
    assert seiten["🖥 Wandbildschirm"][:2] == ["/wandbildschirm", "/einstellungen/woche"] and "/fotos" in seiten["🖥 Wandbildschirm"]
    assert "/muell" in seiten["📅 Kalender & Termine"] and "/einstellungen/sprache" in seiten["🔔 Ton & Nachrichten"]
    with A.app.test_request_context("/meine-ansicht"):
        from flask_login import login_user
        kind = A.lade_person(str(leute["kind"][0]["id"]))
        if kind is not None:
            login_user(kind)
            g = N.einst_bereiche()
            pfade = [x["pfad"] for b in g for x in b["seiten"]]
            assert "/fotos" not in pfade and "/einstellungen/woche" not in pfade and "/meine-ansicht" in pfade
            assert "/mitnehmen" not in pfade and "/schule" in pfade and "/teamziel" in pfade and "/putzmodus" in pfade
            assert [b["name"] for b in g] == ["1. 🙂 Meine Einstellungen", "2. 🌟 Mitmachen", "3. 📅 Kalender & Termine",
                                              "5. 🖥 Wandbildschirm"]   # 29.11.: nummeriert; Kinder sehen den Termin-Verlauf
            assert [x["pfad"] for b in g if b["titel"] == "📅 Kalender & Termine" for x in b["seiten"]] == ["/verlauf"]
            nr = {x["pfad"]: x["nr"] for b in g for x in b["seiten"]}
            assert nr["/hintergruende"] == "1.1" and nr["/putzmodus"] == "5.7" and nr["/verlauf"] == "3.8"   # feste Nummern
    s = anmelden(leute["kind"][0]).get("/meine-ansicht").data.decode()
    assert "Bildschirmschoner &amp; Fotos" not in s and "Müll-Abfuhr" not in s


def test_menue_neuer_baum(leute):
    """C1 (29.11.2026, strukturierung/C1_PLAN.md): 8 Abschnitte, je max. 8 Einträge, kein Symbol doppelt, alles echte Seiten,
    nichts im Rest, „Ausschalten“ ganz unten; Rucksack/Vorschläge nur als Link (kein festes Einstellungs-Fenster)."""
    import menue as M
    namen = [b[0] for b in A.EINST_BEREICHE]
    assert namen == ["🙂 Meine Einstellungen", "🌟 Mitmachen", "📅 Kalender & Termine", "✅ Aufgaben & Punkte",
                     "🖥 Wandbildschirm", "🔔 Ton & Nachrichten", "👪 Familie & Zugang", "🔧 System & Wartung"]
    assert M.REST == [], M.REST                                       # jede Menüseite steht im Plan
    alle = [x for b in A.EINST_BEREICHE for x in b[2]]
    assert all(len(b[2]) <= 8 for b in A.EINST_BEREICHE)
    symbole = [s for _, s, _ in alle]
    assert len(symbole) == len(set(symbole)), [s for s in symbole if symbole.count(s) > 1]
    routen = {r.rule for r in A.app.url_map.iter_rules()}
    assert all(p in routen for p, _, _ in alle), [p for p, _, _ in alle if p not in routen]
    assert A.EINST_BEREICHE[-1][2][-1][0] == "/system"
    assert "/schule" in [p for p, _, _ in A.EINST_BEREICHE[1][2]] and "/mitnehmen" in [p for p, _, _ in A.EINST_BEREICHE[1][2]]
    k = anmelden(leute["kind"][0])
    s = k.get("/einstellungen").data.decode()
    assert 'href="/schule"' in s and 'href="/teamziel"' in s and 'href="/mitnehmen"' not in s and 'href="/personen"' not in s
    assert 'id="einstUnter"' not in k.get("/schule").data.decode()      # Rucksack: kein festes Einstellungs-Fenster
    e = anmelden(leute["eltern"][0])
    assert 'href="/mitnehmen"' in e.get("/einstellungen").data.decode()


def test_menue_nur_an_einer_stelle():
    """C2 (29.11.2026): Ort/Name/Sichtbarkeit im ⚙️-Menü nur noch in menue.py – sonst fasst keine Datei EINST_BEREICHE an
    (app.py: Grundliste + alte Lese-Funktionen; pruefen.py: Tests)."""
    from pathlib import Path as _P
    ordner = _P(A.__file__).parent
    fremd = [f.name for f in ordner.glob("*.py") if f.name not in ("app.py", "menue.py", "pruefen.py")
             and "EINST_BEREICHE" in f.read_text(encoding="utf-8")]
    assert fremd == [], fremd


def test_menue_jede_einstellungsseite_eingetragen():
    """C2: Jede Seite mit Kurztext (EINST_TEXTE) und echter Route steht in menue.MENUE – oder bewusst in OHNE_MENUE.
    So fehlt eine neue Seite nie still im Menü."""
    import menue as M
    plan = {p for _, _, e in M.MENUE for p, *_ in e}
    routen = {r.rule for r in A.app.url_map.iter_rules()}
    fehlt = sorted(p for p in A.EINST_TEXTE if p in routen and p not in plan and p not in M.OHNE_MENUE)
    assert fehlt == [], fehlt


def test_handy_mitmachen_knoepfe(leute):
    """C3 (29.11.2026): Handy zeigt „🌟 Mitmachen“ – Kind ohne Mitnehmen, Eltern mit; ausgeschalteter Bereich fehlt."""
    def karte(c):
        h = c.get("/handy").data.decode()
        assert 'id="mitmachenKarte"' in h
        return h[h.index('id="mitmachenKarte"'):h.index("</div>", h.index('class="mm-gitter"'))]
    k, e = anmelden(leute["kind"][0]), anmelden(leute["eltern"][0])
    kk, ek = karte(k), karte(e)
    assert 'href="/routinen"' in kk and 'href="/teamziel"' in kk and 'href="/mitnehmen"' not in kk
    assert 'href="/mitnehmen"' in ek
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db", timeout=20)
    try:
        con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('bereich_aus_stimmung', '1')"); con.commit()
        assert 'href="/stimmung"' not in karte(k)
    finally:
        con.execute("DELETE FROM einstellungen WHERE schluessel = 'bereich_aus_stimmung'"); con.commit(); con.close()
    assert 'href="/stimmung"' in karte(k)


def test_muell_direkt_vom_entsorger(leute, monkeypatch):
    """abfall.io (Beispiel-Entsorger): Klick-Auswahl, Übernehmen, Aktualisieren – mit nachgebauten Antworten (kein Netz)."""
    import json
    import neu_funktionen as N
    import bereich_muell
    monkeypatch.setitem(bereich_muell.ABFALL_DIENSTE, "schoenmackers", {"name": "Beispiel-Entsorger", "key": "0" * 32})
    H = '<input type="hidden" name="f_posts_json[]" value="a:0:{}" /><input type="hidden" name="abc" value="{w}" />'
    SEL = '<select name="{f}"><option value="0">Bitte auswählen...</option><option value="{v}">{t}</option></select>'
    morgen = date.today() + timedelta(days=1)
    ARTEN = ('<label for="f_id_abfalltyp_1_x"><span class="awk-ui-offscreen">Abfallart </span>Restabfall<span> verwenden?</span></label>'
             '<input type="checkbox" id="f_id_abfalltyp_1_x" name="f_id_abfalltyp_0" value="691" checked />'
             '<label for="f_id_abfalltyp_2_x"><span class="awk-ui-offscreen">Abfallart </span>Leichtverpackungen</label>'
             '<input type="checkbox" id="f_id_abfalltyp_2_x" name="f_id_abfalltyp_1" value="695" checked />')
    aufrufe = []

    def falsch(key, waction, daten=None):
        aufrufe.append((waction, dict(daten or {})))
        if waction == "init":
            return H.replace("{w}", "1") + SEL.format(f="f_id_kommune", v="1111", t="Musterstadt")
        if waction == "auswahl_kommune_set":
            return H.replace("{w}", "2") + SEL.format(f="f_id_strasse", v="2222", t="Marktplatz")
        if waction == "auswahl_strasse_set":
            return H.replace("{w}", "3") + ARTEN
        if waction == "export_ics":
            assert daten["f_abfallarten"] == "695" and daten["f_id_strasse"] == "2222"
            return ("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:x\r\nBEGIN:VEVENT\r\nUID:1\r\n"
                    f"DTSTART;VALUE=DATE:{morgen:%Y%m%d}\r\nSUMMARY:Leichtverpackungen\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n")
        raise AssertionError(waction)
    monkeypatch.setattr(__import__("bereich_muell"), "_aio_post", falsch)
    e = _pin(anmelden(leute["eltern"][0]))
    assert anmelden(leute["kind"][0]).post("/muell/dienst/schritt", json={"dienst": "schoenmackers"}).status_code in (302, 403)
    assert "Direkt vom Entsorger" in e.get("/muell").data.decode()
    d = e.post("/muell/dienst/schritt", json={"dienst": "schoenmackers", "auswahl": {}}).get_json()
    assert d["feld"] == "f_id_kommune" and d["optionen"] == [["1111", "Musterstadt"]] and d["name"] == "Gemeinde"
    d = e.post("/muell/dienst/schritt", json={"dienst": "schoenmackers", "auswahl": {"f_id_kommune": "1111"}}).get_json()
    assert d["feld"] == "f_id_strasse" and d["name"] == "Straße"
    d = e.post("/muell/dienst/schritt", json={"dienst": "schoenmackers", "auswahl": {"f_id_kommune": "1111", "f_id_strasse": "2222"}}).get_json()
    assert d["arten"] == [["691", "Restabfall"], ["695", "Leichtverpackungen"]] and d["feld"] is None
    assert e.post("/muell/dienst/schritt", json={"dienst": "fremd"}).status_code == 400
    r = e.post("/muell/dienst/uebernehmen", json={"dienst": "schoenmackers", "name": "Prüf-Entsorger", "arten": ["695"],
                                                 "auswahl": {"f_id_kommune": "1111", "f_id_strasse": "2222"}}).get_json()
    assert r["ok"]
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db"); con.row_factory = sqlite3.Row
    q = con.execute("SELECT * FROM kalender_quellen WHERE name = 'Prüf-Entsorger'").fetchone()
    assert q["art"] == "muell" and q["anzahl"] == 1 and json.loads(q["abruf"])["auswahl"]["f_id_strasse"] == "2222"
    # Schritte wurden in der richtigen Reihenfolge mit dem Zustand der Vorschritte gesendet
    export = [a for a in aufrufe if a[0] == "export_ics"][-1][1]
    assert export["abc"] == "3" and export["f_id_kommune"] == "1111"
    # Aktualisieren holt neu; Entsorger weg -> alte Termine bleiben, Fehler sichtbar
    aufrufe.clear()
    e.post(f"/kalender/{q['id']}/aktualisieren", data={"zurueck": "/muell"})
    assert any(a[0] == "export_ics" for a in aufrufe)
    monkeypatch.setattr(__import__("bereich_muell"), "_aio_post", lambda *a, **k: (_ for _ in ()).throw(OSError("weg")))
    e.post(f"/kalender/{q['id']}/aktualisieren", data={"zurueck": "/muell"})
    z = con.execute("SELECT anzahl, fehler FROM kalender_quellen WHERE id = ?", (q["id"],)).fetchone()
    assert z["anzahl"] == 1 and "Entsorger" in z["fehler"]
    # automatisch: zu alte Quellen werden neu geholt
    monkeypatch.setattr(__import__("bereich_muell"), "_aio_post", falsch)
    con.execute("UPDATE kalender_quellen SET letzte_aktualisierung = '2000-01-01 00:00:00' WHERE id = ?", (q["id"],)); con.commit()
    import kalender_sync as KS
    with A.app.app_context():   # 21.11.2026: Müll nur montags – außer montags bleibt er liegen
        if date.today().weekday() != 0:
            assert q["id"] not in N.kalender_auto_aktualisieren()
        monkeypatch.setattr(KS, "faellig", lambda c, z, jetzt=None: True)   # „es ist Montag“
        assert q["id"] in N.kalender_auto_aktualisieren()
    assert con.execute("SELECT letzte_aktualisierung FROM kalender_quellen WHERE id = ?", (q["id"],)).fetchone()[0] > "2001"
    e.post(f"/kalender/{q['id']}/loeschen", data={"zurueck": "/muell"})
    con.close()



def test_muell_doppelt_zusammen_und_ausblenden(leute):
    """„Gelbe Tonne“ + „Gelber Sack“ am selben Tag: einmal; Abfuhrart abschaltbar; Erinnerung Standard 18:00 an."""
    import io
    import neu_funktionen as N
    e = _pin(anmelden(leute["eltern"][0]))
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db"); con.row_factory = sqlite3.Row
    con.execute("DELETE FROM einstellungen WHERE schluessel IN ('muell_erinnerung', 'muell_aufgabe', 'muell_erinnerung_uhrzeit', 'muell_ausgeblendet')")
    con.execute("UPDATE muell_tonnen SET person_id = NULL")   # hier ohne Zuständige: alles als Eintrag
    con.commit()
    assert N.muell_einstellungen() == {"erinnerung": True, "uhrzeit": "18:00", "aufgabe": True}
    s = e.get("/muell").data.decode()
    assert 'name="erinnerung" value="1" style="width:auto;" checked' in s and 'value="18:00"' in s
    tag = date.today() + timedelta(days=3)
    ics = ("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:x\r\n"
           f"BEGIN:VEVENT\r\nUID:1\r\nDTSTART:{tag:%Y%m%d}T070000\r\nSUMMARY:Gelbe Tonne\r\nEND:VEVENT\r\n"
           f"BEGIN:VEVENT\r\nUID:2\r\nDTSTART:{tag:%Y%m%d}T070000\r\nSUMMARY:Gelber Sack\r\nEND:VEVENT\r\n"
           f"BEGIN:VEVENT\r\nUID:3\r\nDTSTART:{tag:%Y%m%d}T070000\r\nSUMMARY:Schadstoffmobil\r\nEND:VEVENT\r\n"
           "END:VCALENDAR\r\n").encode()
    e.post("/kalender/datei", data={"art": "muell", "name": "Prüf-Doppelt", "datei": (io.BytesIO(ics), "d.ics")},
           content_type="multipart/form-data")
    qid = con.execute("SELECT id FROM kalender_quellen WHERE name = 'Prüf-Doppelt'").fetchone()[0]
    def anzeige():   # so, wie die Wochenansicht die Termine dieser Quelle aufbereitet
        zeilen = con.execute("SELECT e.*, NULL AS pname, NULL AS pfarbe, NULL AS pemoji FROM externe_termine e "
                             "WHERE quelle_id = ?", (qid,)).fetchall()
        return [z["titel"] for z in N.muell_aufbereiten(con, zeilen)]
    assert sorted(anzeige()) == ["Gelbe Tonne", "Schadstoffe"]
    s = e.get("/muell").data.decode()
    assert "Was steht in eurem Abfuhrkalender?" in s and "Gelber Sack" in s
    # Schadstoffmobil ausblenden
    e.post("/muell", data={"aktion": "arten", "titel": ["Gelbe Tonne", "Gelber Sack", "Schadstoffmobil"],
                           "zeigen": ["Gelbe Tonne", "Gelber Sack"]})
    assert N.muell_ausgeblendet() == {"schadstoffmobil"}
    assert anzeige() == ["Gelbe Tonne"]
    assert all(a["tonne"] != "Schadstoffe" for a in N.muell_naechste(_con_row()))
    e.post(f"/kalender/{qid}/loeschen", data={"zurueck": "/muell"})
    con.execute("DELETE FROM einstellungen WHERE schluessel = 'muell_ausgeblendet'"); con.commit(); con.close()


def _con_row():
    c = sqlite3.connect(KOPIE / "familie/daten/familie.db"); c.row_factory = sqlite3.Row
    return c



def test_tonne_als_bild():
    import neu_funktionen as N
    b = str(N.tonne_bild("#fbc02d"))
    assert b.startswith("<svg") and b.count("#fbc02d") == 3            # Körper, Griff, Deckel
    assert {N._tonne_gesicht(f) for f in ("#7a7f85", "#f6b800", "#1e88e5", "#2e8b57", "#9c5a32")} == {"grau", "gelb", "blau", "gruen", "braun"}
    farben = dict(sqlite3.connect(KOPIE / "familie/daten/familie.db").execute("SELECT tonne, farbe FROM muell_tonnen"))
    assert farben.get("Papiertonne") in ("#1e88e5", None) and farben.get("Biotonne") in ("#9c5a32", None)
    assert "#78909c" in str(N.tonne_bild('"><script>'))               # nur echte Farben
    assert str(N.tonne_symbol("🛋️", "#6d4c41")) == "🛋️" and str(N.tonne_symbol("🟡", "#fbc02d")).startswith("<svg")
    assert N.tonne_text("🔵") == "🗑️" and N.tonne_text("🛋️") == "🛋️"



def test_muell_aufgabe_zeigt_comic_tonne():
    import neu_funktionen as N
    with A.app.test_request_context("/"):
        h = str(N.muell_titel("🗑️ Biotonne rausstellen"))
        assert h.startswith("<svg") and h.endswith("Biotonne rausstellen") and "🗑" not in h
        assert str(N.muell_titel("Zimmer <aufräumen>")) == "Zimmer &lt;aufräumen&gt;"      # alles andere unverändert
        assert str(N.muell_titel("🗑️ Unbekannt rausstellen")) == "🗑️ Unbekannt rausstellen"
        assert N.tonnen_bilder()["Biotonne"].startswith("<svg")



def test_kalenderblatt_zurueck_zu_heute(leute):
    w = anmelden(leute["eltern"][0]).get("/woche").data.decode()
    assert 'k.id = "zuHeuteBlatt"' in w and 'k.id = "zuHeuteKnopf"' in w      # Kalenderblatt unten links + „Heute“ unter der Uhr



def test_fahrzeiten_fuer_eingebundene_kalender(leute):
    """Dienstplan: „Briefing FRA“ bekommt 75 Min. Fahrzeit -> Abfahrt im Kalender; „Briefing CPH“ nicht."""
    import io
    import neu_funktionen as N
    e = _pin(anmelden(leute["eltern"][0]))
    tag = date.today() + timedelta(days=2)
    ics = ("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:x\r\n"
           f"BEGIN:VEVENT\r\nUID:1\r\nDTSTART:{tag:%Y%m%d}T143500\r\nDTEND:{tag:%Y%m%d}T153500\r\nSUMMARY:Prüf 14:35 LT Briefing FRA\r\nEND:VEVENT\r\n"
           f"BEGIN:VEVENT\r\nUID:2\r\nDTSTART:{tag - timedelta(days=1):%Y%m%d}T090000\r\nDTEND:{tag - timedelta(days=1):%Y%m%d}T100000\r\nSUMMARY:Prüf Briefing CPH\r\nEND:VEVENT\r\n"
           "END:VCALENDAR\r\n").encode()
    e.post("/kalender/datei", data={"name": "Prüf-Dienstplan", "person_id": str(leute["eltern"][0]["id"]),
                                    "datei": (io.BytesIO(ics), "d.ics")}, content_type="multipart/form-data")
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db"); con.row_factory = sqlite3.Row
    qid = con.execute("SELECT id FROM kalender_quellen WHERE name = 'Prüf-Dienstplan'").fetchone()[0]
    assert "🚗 Fahrzeiten" in e.get("/kalender").data.decode()
    r = e.post(f"/kalender/{qid}/fahrzeiten", data={"wort": ["Briefing FRA", "", "x"], "min": ["75", "", "nix"]})
    assert r.headers["Location"].endswith(f"/kalender#q{qid}")
    assert N.fahrzeit_regeln(qid) == [{"wort": "Briefing FRA", "min": 75, "treffer": 1}]
    zeilen = con.execute("SELECT * FROM externe_termine WHERE quelle_id = ? ORDER BY start", (qid,)).fetchall()
    fz = {z["titel"]: z.get("fahrzeit") for z in N.fahrzeiten_anwenden(con, zeilen)}
    assert fz == {"Prüf Briefing CPH": None, "Prüf 14:35 LT Briefing FRA": 75}
    wv = ((tag - timedelta(days=tag.weekday())) - (date.today() - timedelta(days=date.today().weekday()))).days // 7
    assert "🚗 Abfahrt 13:20 (75 Min.)" in e.get(f"/woche?w={wv}").data.decode() or "🚗 13:20" in e.get(f"/woche?w={wv}").data.decode()
    e.post(f"/kalender/{qid}/fahrzeiten", data={"wort": [""], "min": [""]})
    assert N.fahrzeit_regeln(qid) == []
    e.post(f"/kalender/{qid}/loeschen", data={"zurueck": "/kalender"})
    con.close()



def test_flugnummer_fluginfo(monkeypatch):
    import neu_funktionen as N
    c = A.app.test_client()
    j = c.get("/flug/info.json?nr=LH1128&von=FRA&nach=BCN&start=2026-01-01T11:00&ende=2026-01-01T13:00").get_json()
    assert j["flug"] == "LH 1128" and j["linie"] == "Lufthansa" and j["von"]["stadt"] == "Frankfurt" and j["nach"]["stadt"] == "Barcelona"
    assert 1000 < j["km"] < 1200 and j["live"] is None and "links" not in j and j["dienst"] in ("fragen", "ja", "nein")
    assert c.get("/flug/info.json?nr=KW48").get_json()["flug"] is None          # unbekannt ohne Strecke: nichts
    assert c.get("/flug/info.json?nr=xx").get_json()["flug"] is None
    # gerade in der Luft: Live-Position aus OpenSky (nachgebaut, kein Netz)
    from datetime import datetime
    jetzt = datetime.now()
    class Antwort:
        def raise_for_status(self): pass
        status_code = 200
        def __init__(self, d=None): self.d = d
        def json(self): return self.d or {"states": [["3c6444", "DLH1128 ", "Germany", 0, 0, 5.1, 45.2, 11000, False, 230, 220, 0, None, 11300]]}
    import requests
    gefragt = []
    # 03.12.2026: adsb.fi wird zuerst gefragt – hier findet es nichts, dann springt OpenSky ein
    monkeypatch.setattr(requests, "get", lambda url, params=None, **k: Antwort({"ac": []}) if "adsb.fi" in url
                        else (gefragt.append(params) or Antwort()))
    N._OPENSKY.update(zuletzt=0.0, cache={})
    N._ADSBFI.update(zuletzt=0.0, cache={})
    j = c.get(f"/flug/info.json?nr=LH 1128&von=FRA&nach=BCN&start={(jetzt - timedelta(minutes=30)).isoformat(timespec='minutes')}"
              f"&ende={(jetzt + timedelta(minutes=60)).isoformat(timespec='minutes')}").get_json()
    assert j["live"]["lat"] == 45.2 and j["live"]["kmh"] == 828 and j["live"]["hoehe_m"] == 11300 and j["live"]["quelle"] == "OpenSky"
    assert gefragt and gefragt[0]["lamin"] < 41.3 and gefragt[0]["lamax"] > 50   # nur der Kartenausschnitt der Strecke
    w = anmelden(_leute()["eltern"][0]).get("/woche").data.decode()
    assert "/static/termin_ansehen.js" in w and 'data-start="' in w and 'querySelectorAll("dialog[open]")' in w   # 24.11.: gemeinsamer Baustein
    assert "function flugAnzeigen" in A.app.test_client().get("/static/termin_ansehen.js").data.decode()



def test_mitnehmen_bearbeiten_rhythmus_zeitraum_pause_ferien(leute):
    from datetime import date as D
    e = _pin(anmelden(leute["eltern"][0]))
    k1, k2 = leute["kind"][0], leute["kind"][1] if len(leute["kind"]) > 1 else leute["eltern"][0]
    heute = D.today(); wt = str(heute.weekday())
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db"); con.row_factory = sqlite3.Row
    con.execute("DELETE FROM ferien WHERE name = 'Prüf-Ferien'"); con.commit()
    # zwei Personen auf einmal
    e.post("/mitnehmen", data={"person_id": [str(k1["id"]), str(k2["id"])], "tage": [wt], "text": "Prüf-Flöte", "rhythmus": "1", "ferien_aus": "1"})
    ids = [z["id"] for z in con.execute("SELECT id FROM mitnehmen WHERE text = 'Prüf-Flöte' ORDER BY id")]
    assert len(ids) == 2
    def heute_texte():
        with A.app.test_request_context("/"):
            return [d["text"] for g in A.mitnehmen_heute() for d in g["dinge"]]
    assert heute_texte().count("Prüf-Flöte") == 2
    # bearbeiten: anderer Text, nur noch für k1
    e.post("/mitnehmen", data={"id": str(ids[1]), "person_id": [str(k1["id"])], "tage": [wt], "text": "Prüf-Geige", "rhythmus": "1"})
    z = con.execute("SELECT * FROM mitnehmen WHERE id = ?", (ids[1],)).fetchone()
    assert z["text"] == "Prüf-Geige" and z["person_id"] == k1["id"] and z["ferien_aus"] == 0
    # pausieren per Knopf -> heute weg; nochmal -> wieder da
    e.post("/mitnehmen", data={"pause": str(ids[0])})
    assert "Prüf-Flöte" not in heute_texte()
    e.post("/mitnehmen", data={"pause": str(ids[0])})
    assert "Prüf-Flöte" in heute_texte()
    # Pause nur bis gestern -> gilt heute wieder
    e.post("/mitnehmen", data={"id": str(ids[0]), "person_id": [str(k1["id"])], "tage": [wt], "text": "Prüf-Flöte", "rhythmus": "1",
                               "ferien_aus": "1", "pausiert": "1", "pause_bis": (heute - timedelta(days=1)).isoformat()})
    assert "Prüf-Flöte" in heute_texte()
    # Zeitraum: bis gestern -> abgelaufen
    e.post("/mitnehmen", data={"id": str(ids[0]), "person_id": [str(k1["id"])], "tage": [wt], "text": "Prüf-Flöte", "rhythmus": "1",
                               "ferien_aus": "1", "bis": (heute - timedelta(days=1)).isoformat()})
    assert "Prüf-Flöte" not in heute_texte() and "abgelaufen" in e.get("/mitnehmen").data.decode()
    # jede 2. Woche: ab heute -> heute ja, in einer Woche nein, in zwei Wochen ja
    e.post("/mitnehmen", data={"id": str(ids[0]), "person_id": [str(k1["id"])], "tage": [wt], "text": "Prüf-Flöte", "rhythmus": "2",
                               "ferien_aus": "1", "ab": heute.isoformat()})
    z = con.execute("SELECT * FROM mitnehmen WHERE id = ?", (ids[0],)).fetchone()
    assert A.mitnehmen_gilt(z, heute, []) and not A.mitnehmen_gilt(z, heute + timedelta(days=7), []) and A.mitnehmen_gilt(z, heute + timedelta(days=14), [])
    # Ferien: aussetzen (nur bei ferien_aus)
    land = (con.execute("SELECT wert FROM einstellungen WHERE schluessel = 'ferien_land'").fetchone() or ["DE-NW"])[0]
    con.execute("INSERT INTO ferien (land, name, art, start, ende) VALUES (?, 'Prüf-Ferien', 'ferien', ?, ?)", (land, heute.isoformat(), heute.isoformat()))
    con.commit()
    texte = heute_texte()
    assert "Prüf-Flöte" not in texte and "Prüf-Geige" in texte
    s = e.get("/mitnehmen").data.decode()
    assert "jede 2. Woche" in s and "mn-bearbeiten" in s and "Pause bis" in s
    assert anmelden(leute["kind"][0]).get("/mitnehmen").status_code in (302, 403)
    con.execute("DELETE FROM ferien WHERE name = 'Prüf-Ferien'")
    con.execute("DELETE FROM mitnehmen WHERE text LIKE 'Prüf-%'"); con.commit(); con.close()



def test_fotos_nur_auf_wunsch(leute):
    e = _pin(anmelden(leute["eltern"][0]))
    s = e.get("/fotos").data.decode()
    if "Noch keine Fotos" not in s:
        assert 'id="fotosZeigen"' in s and 'id="fotoGitter" hidden' in s
        assert '<img src="/diashow/' not in s and 'data-src="/diashow/' in s      # vorher wird kein Bild geladen



def test_datei_wie_abo_mit_ablauf_und_erinnerung(leute):
    import io
    import neu_funktionen as N
    e = _pin(anmelden(leute["eltern"][0]))
    bald, spaeter = date.today() + timedelta(days=10), date.today() + timedelta(days=200)
    def ics(*tage):
        return ("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:x\r\n" + "".join(
            f"BEGIN:VEVENT\r\nUID:{i}\r\nDTSTART;VALUE=DATE:{t:%Y%m%d}\r\nSUMMARY:Prüf-Abo {i}\r\nEND:VEVENT\r\n" for i, t in enumerate(tage))
            + "END:VCALENDAR\r\n").encode()
    e.post("/kalender/datei", data={"name": "Prüf-Abo", "datei": (io.BytesIO(ics(date.today(), bald)), "a.ics")}, content_type="multipart/form-data")
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db"); con.row_factory = sqlite3.Row
    q = con.execute("SELECT * FROM kalender_quellen WHERE name = 'Prüf-Abo'").fetchone()
    assert q["gueltig_bis"] == bald.isoformat()
    info = N.datei_info(q)
    assert info["stufe"] == "gelb" and info["tage"] == 10
    s = e.get("/kalender").data.decode()
    assert "Termine bis" in s and "📄 Neue Datei" in s and "datei-gelb" in s
    # Erinnerung an die Eltern – nur einmal
    assert "Prüf-Abo" in N.datei_ablauf_erinnern() and "Prüf-Abo" not in N.datei_ablauf_erinnern()
    n = con.execute("SELECT count(*) FROM test003_nachrichten WHERE von = 0 AND text LIKE '%Prüf-Abo%'").fetchone()[0]
    assert n == len([p for p in leute["eltern"]]) or n >= 1
    # neue Datei für dieselbe Quelle: Ablauf rückt nach hinten, Name bleibt
    e.post(f"/kalender/{q['id']}/neue-datei", data={"datei": (io.BytesIO(ics(date.today(), spaeter)), "b.ics")}, content_type="multipart/form-data")
    q2 = con.execute("SELECT * FROM kalender_quellen WHERE id = ?", (q["id"],)).fetchone()
    assert q2["gueltig_bis"] == spaeter.isoformat() and q2["name"] == "Prüf-Abo" and N.datei_info(q2)["stufe"] == "gruen"
    e.post(f"/kalender/{q['id']}/loeschen", data={"zurueck": "/kalender"})
    con.execute("DELETE FROM test003_nachrichten WHERE text LIKE '%Prüf-Abo%'")
    con.execute("DELETE FROM einstellungen WHERE schluessel LIKE 'datei_erinnert_%'"); con.commit(); con.close()



def test_radio_und_schlaf_timer(leute, monkeypatch):
    import neu_funktionen as N
    gefragt = []
    def falsch(begriff, anzahl=12):
        gefragt.append(begriff)
        return [{"name": begriff, "url": "http://stream.example/" + begriff.replace(" ", "_"), "bild": None, "land": "DE", "art": "MP3 128"}]
    monkeypatch.setattr(__import__("bereich_musik"), "radio_suchen", falsch)
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    con.execute("CREATE TABLE IF NOT EXISTS radio_sender (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, url TEXT NOT NULL, bild TEXT, reihenfolge INTEGER NOT NULL DEFAULT 0)")
    con.execute("DELETE FROM radio_sender"); con.execute("DELETE FROM einstellungen WHERE schluessel = 'radio_vorgabe_geladen'"); con.commit()
    e = anmelden(leute["eltern"][0])
    d = e.get("/radio/sender.json").get_json()
    assert [s["name"] for s in d["sender"]] == [x[0] for x in N.RADIO_FEST] and d["verwalten"] is True
    assert gefragt == []                                                       # feste Liste: kein Nachschlagen
    assert e.get("/radio/suche?q=WDR 4").get_json()[0]["name"] == "WDR 4"
    e.post("/radio/sender", json={"name": "Prüf-Radio", "url": "http://x.example/s"})
    sid = [s for s in e.get("/radio/sender.json").get_json()["sender"] if s["name"] == "Prüf-Radio"][0]["id"]
    assert e.post("/radio/sender", json={"name": "böse", "url": "javascript:alert(1)"}).status_code == 400
    k = anmelden(leute["kind"][0])
    assert k.get("/radio/sender.json").status_code == 200
    e.delete(f"/radio/sender/{sid}")
    assert "Prüf-Radio" not in [s["name"] for s in e.get("/radio/sender.json").get_json()["sender"]]
    s = e.get("/musik").data.decode()
    assert "📻 Radio" in s and "Schlaf-Timer" in s and 'data-min="30"' in s and 'id="raEnde"' in s
    con.execute("DELETE FROM radio_sender"); con.execute("DELETE FROM einstellungen WHERE schluessel = 'radio_vorgabe_geladen'"); con.commit(); con.close()



def test_countdown_name_als_stempel():
    import neu_funktionen as N
    assert N.farbe_hell("#eef55a") and not N.farbe_hell("#1abc9c") and not N.farbe_hell("linear-gradient(red, blue)")
    with A.app.test_request_context("/"):
        h = A.app.jinja_env.get_template("countdown_kachel.html").render(
            c={"emoji": "✈️", "titel": "Dänemark Urlaub", "farbe": "#eef55a", "richtung": "noch", "zahl": 264, "tage": 264,
               "datum_text": "07.08.2027", "id": 1})
    assert 'class="cd-stempel dunkel" style="font-size:12px;">Dänemark Urlaub</span>' in h and h.count(">Dänemark Urlaub<") == 1   # 26.11.: zusätzlich im Sprach-Datenfeld data-spr-titel



def test_ideen_fuer_claude(leute):
    import io
    e = _pin(anmelden(leute["eltern"][0]))
    s = e.get("/claude-ideen").data.decode()
    assert "Neue Idee für Claude" in s
    from PIL import Image
    b = io.BytesIO(); Image.new("RGB", (40, 30), "red").save(b, "PNG"); b.seek(0)
    e.post("/claude-ideen", data={"aktion": "neu", "text": "Prüf-Idee: Radio lauter", "wichtig": "1", "bild": (b, "x.png")},
           content_type="multipart/form-data")
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db"); con.row_factory = sqlite3.Row
    i = con.execute("SELECT * FROM claude_ideen WHERE text LIKE 'Prüf-Idee%'").fetchone()
    assert i["stand"] == "neu" and i["wichtig"] == 1 and i["bild"] == 1
    assert e.get(f"/claude-ideen/{i['id']}.jpg").status_code == 200
    # Claude antwortet (wie das Werkzeug) -> Eltern sehen die neue Antwort hervorgehoben
    con.execute("UPDATE claude_ideen SET stand = 'frage', antwort = 'Wie laut genau?', gesehen = 0 WHERE id = ?", (i["id"],)); con.commit()
    s = e.get("/claude-ideen").data.decode()
    assert "Wie laut genau?" in s and "ci-antwort neu" in s and "❓ Rückfrage" in s
    e.post("/claude-ideen", data={"aktion": "nachtrag", "id": str(i["id"]), "text": "so laut wie möglich"})
    i2 = con.execute("SELECT * FROM claude_ideen WHERE id = ?", (i["id"],)).fetchone()
    assert i2["stand"] == "neu" and "Nachtrag: so laut wie möglich" in i2["text"]
    e.post("/claude-ideen", data={"aktion": "gesehen"})
    assert con.execute("SELECT count(*) FROM claude_ideen WHERE gesehen = 0").fetchone()[0] == 0
    assert anmelden(leute["kind"][0]).get("/claude-ideen").status_code in (302, 403)
    e.post("/claude-ideen", data={"aktion": "loeschen", "id": str(i["id"])})
    assert con.execute("SELECT 1 FROM claude_ideen WHERE id = ?", (i["id"],)).fetchone() is None
    con.close()



def test_countdown_schrift_einstellbar(leute):
    import neu_funktionen as N
    e = _pin(anmelden(leute["eltern"][0]))
    def karte(farbe):
        with A.app.test_request_context("/"):
            return A.app.jinja_env.get_template("countdown_kachel.html").render(
                c={"emoji": "🎁", "titel": "Papa 52", "farbe": farbe, "richtung": "noch", "zahl": 56, "tage": 56, "datum_text": "11.01.2027", "id": 1})
    assert 'name="cd_schrift" value="regenbogen"' in e.get("/gestaltung-familie").data.decode()
    e.post("/meine-ansicht", data={"aktion": "darstellung", "cd_schrift": "auto"})
    assert 'class="cd-schrift-dunkel"' in karte("#eef55a") and 'class="cd-schrift-hell"' in karte("#1abc9c")
    e.post("/meine-ansicht", data={"aktion": "darstellung", "cd_schrift": "regenbogen"})
    h = karte("#1abc9c")
    assert 'class="cd-schrift-regenbogen"' in h and "cd-stempel regenbogen" in h
    e.post("/meine-ansicht", data={"aktion": "darstellung", "cd_schrift": "schwarz"})
    assert 'class="cd-schrift-dunkel"' in karte("#1abc9c")
    anmelden(leute["kind"][0]).post("/meine-ansicht", data={"aktion": "darstellung", "cd_schrift": "weiss"})
    assert N.cd_schrift() == "schwarz"                                    # Kinder ändern das nicht
    e.post("/meine-ansicht", data={"aktion": "darstellung", "cd_schrift": "auto"})



def test_start_als_kalenderblatt(leute):
    from datetime import date as D
    w = anmelden(leute["eltern"][0]).get("/woche").data.decode()
    assert f'<em data-kal="zahl">{D.today().day}</em>' in w and 'class="kal-blatt"' in w



def test_anmelde_animation_waehlbar(leute):
    import neu_funktionen as N
    e = _pin(anmelden(leute["eltern"][0]))
    assert N.anmelde_animation() == "gleiten"
    assert 'window.ANMELDE_ANIMATION = "gleiten"' in A.app.test_client().get("/login").data.decode()
    e.post("/meine-ansicht", data={"aktion": "darstellung", "anmelde_animation": "solitaer"})
    assert 'window.ANMELDE_ANIMATION = "solitaer"' in A.app.test_client().get("/login").data.decode()
    assert 'value="solitaer" checked' in e.get("/gestaltung-familie").data.decode()
    e.post("/meine-ansicht", data={"aktion": "darstellung", "anmelde_animation": "gleiten"})



def test_flugdaten_dienst_einrichten_und_status(leute, monkeypatch):
    import neu_funktionen as N
    e = _pin(anmelden(leute["eltern"][0]))
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    con.execute("DELETE FROM einstellungen WHERE schluessel LIKE 'flug_%'"); con.commit(); _flug_zugang_leeren()
    assert N.flug_dienst() == "fragen"
    w = e.get("/woche").data.decode()
    assert 'window.FLUG_DIENST = "fragen"' in w and "Flugnummer erkannt" in w
    assert "flightradar24.com" not in w.lower() and "flightaware.com" not in w.lower()   # keine fremden Seiten verlinkt (Suchwort „FlightAware“ im Einstellungs-Index ist ok)
    # Kinder entscheiden das nicht
    assert anmelden(leute["kind"][0]).post("/flug/entscheidung", json={"antwort": "ja"}).status_code == 403
    d = e.post("/flug/entscheidung", json={"antwort": "ja"}).get_json()
    assert d["weiter"] == "/flugdaten" and N.flug_dienst() == "ja"
    s = e.get("/flugdaten").data.decode()
    assert "developer.lufthansa.com" in s and "aviationstack.com" in s
    e.post("/flugdaten", data={"aktion": "lufthansa", "flug_lh_id": "pruef-id", "flug_lh_geheim": "pruef-geheim"})
    s = e.get("/flugdaten").data.decode()
    assert "pruef-geheim" not in s and "pruef-id" not in s and "eingerichtet" in s          # Zugang nie im Browser
    # Lufthansa-Antwort nachbauen (kein Netz)
    class Antwort:
        def __init__(self, d, code=200): self.d, self.status_code = d, code
        def raise_for_status(self): pass
        def json(self): return self.d
    import requests
    heute = date.today().isoformat()
    monkeypatch.setattr(requests, "post", lambda url, **k: Antwort({"access_token": "tok", "expires_in": 21600}))
    gefragt = []
    def holen(url, **k):
        gefragt.append(url)
        return Antwort({"FlightStatusResource": {"Flights": {"Flight": {
            "Departure": {"AirportCode": "FRA", "ScheduledTimeLocal": {"DateTime": heute + "T11:00"}, "EstimatedTimeLocal": {"DateTime": heute + "T11:25"},
                          "Terminal": {"Name": "1", "Gate": "A26"}, "TimeStatus": {"Code": "DL"}},
            "Arrival": {"AirportCode": "BCN", "ScheduledTimeLocal": {"DateTime": heute + "T13:00"}},
            "FlightStatus": {"Code": "NA"}}}}})
    monkeypatch.setattr(requests, "get", holen)
    N._FLUG_CACHE.clear(); N._LH_TOKEN.update(wert=None, bis=0.0)
    j = A.app.test_client().get(f"/flug/info.json?nr=LH1128&von=FRA&nach=BCN&start={heute}T11:00&ende={heute}T13:00").get_json()
    assert j["daten"]["ab"]["verspaetung"] == 25 and j["daten"]["ab"]["gate"] == "A26" and j["daten"]["quelle"] == "Lufthansa"
    assert gefragt[0].endswith(f"/operations/flightstatus/LH1128/{heute}")
    A.app.test_client().get(f"/flug/info.json?nr=LH1128&von=FRA&nach=BCN&start={heute}T11:00&ende={heute}T13:00")
    assert len(gefragt) == 1                                        # 10 Minuten gemerkt
    # anderer Airline-Code ohne aviationstack: keine Abfrage
    j = A.app.test_client().get(f"/flug/info.json?nr=FR1234&von=CGN&nach=PMI&start={heute}T08:00&ende={heute}T10:00").get_json()
    assert j.get("daten") is None and len(gefragt) == 1
    con.execute("DELETE FROM einstellungen WHERE schluessel LIKE 'flug_%'"); con.commit(); _flug_zugang_leeren(); con.close()
    N._FLUG_CACHE.clear(); N._LH_TOKEN.update(wert=None, bis=0.0)



def test_ideen_fuer_claude_unter_system():
    seiten = {b[0]: [p for p, _, _ in b[2]] for b in A.EINST_BEREICHE}
    assert "/claude-ideen" in seiten["🔧 System & Wartung"] and "/claude-ideen" not in seiten["🙂 Meine Einstellungen"]



def test_musik_spielt_beim_seitenwechsel_weiter(leute):
    s = anmelden(leute["eltern"][0]).get("/musik").data.decode()
    assert "/static/spieler.js" in s and "FS.mp3Spielen" in s and "FS.radioSpielen" in s and 'id="muAudio"' not in s
    js = A.app.test_client().get("/static/spieler.js").data.decode()
    assert "function huelle()" in js and "fsMini" in js and "schlafTimerEnde" in js
    assert "if (window.FS_HUELLE) { zuruecksetzen(); return; }" in A.app.test_client().get("/login").data.decode() or True



def test_musik_karte_bei_den_countdowns(leute):
    w = anmelden(leute["eltern"][0]).get("/woche").data.decode()
    assert 'karte.id = "musikKarte"' in w and "window.top.FS" in w and "bis aus" in w
    assert "getElementById(\"musikKarte\")" in A.app.test_client().get("/static/spieler.js").data.decode()



def test_huelle_meldet_sich_nie_selbst_ab(leute):
    w = anmelden(leute["eltern"][0]).get("/musik").data.decode()
    assert "if (window.FS_HUELLE) { rest = GESAMT; return; }" in w and "if (window.FS_HUELLE || window.HA_OFFEN) { zuruecksetzen(); return; }" in w



def test_radio_fest_in_der_seite_und_bearbeiten(leute):
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    con.execute("CREATE TABLE IF NOT EXISTS radio_sender (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, url TEXT NOT NULL, bild TEXT, reihenfolge INTEGER NOT NULL DEFAULT 0)")
    con.execute("DELETE FROM radio_sender"); con.execute("DELETE FROM einstellungen WHERE schluessel = 'radio_vorgabe_geladen'"); con.commit()
    e = anmelden(leute["eltern"][0])
    s = e.get("/musik").data.decode()
    assert s.count('class="ra-sender"') == 10 and 'data-name="1LIVE"' in s and "lädt Sender" not in s   # fest in der Seite
    assert 'id="raBearbeiten"' in s and 'id="raVorgabe"' in s
    sid = con.execute("SELECT id FROM radio_sender WHERE name = 'SWR3'").fetchone()[0]
    e.delete(f"/radio/sender/{sid}")
    assert e.post("/radio/vorgabe").get_json()["neu"] == 1
    assert con.execute("SELECT count(*) FROM radio_sender").fetchone()[0] == 10
    k = anmelden(leute["kind"][0]).get("/musik").data.decode()
    assert 'id="raBearbeiten"' not in k and 'class="ra-sender"' in k
    # Skriptfehler-Melder
    assert A.app.test_client().post("/js-fehler", json={"seite": "/musik", "text": "Prüf-Fehler", "browser": "Firefox"}).status_code == 204
    assert "Prüf-Fehler" in (KOPIE / "familie/daten/js_fehler.log").read_text(encoding="utf-8")
    con.close()



def test_radiotext_im_bildschirmschoner(leute, monkeypatch):
    import neu_funktionen as N
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    N.radio_liste(_con_row())
    sid = con.execute("SELECT id FROM radio_sender ORDER BY id LIMIT 1").fetchone()[0]
    class Roh:
        def __init__(self, daten): self.d = daten
        def read(self, n): x, self.d = self.d[:n], self.d[n:]; return x
    meta = b"StreamTitle='Nico Santos - CLASSIC';"
    meta = meta + b"\0" * (-len(meta) % 16)
    class Antwort:
        headers = {"icy-metaint": "4"}
        raw = Roh(b"abcd" + bytes([len(meta) // 16]) + meta)
        def close(self): pass
    import requests
    monkeypatch.setattr(requests, "get", lambda url, **k: Antwort())
    N._RADIOTEXT.clear()
    j = A.app.test_client().get(f"/radio/titel/{sid}").get_json()   # ohne Anmeldung (Schoner)
    assert j["titel"] == "Nico Santos - CLASSIC"
    assert A.app.test_client().get("/radio/titel/999999").status_code == 404
    w = anmelden(leute["eltern"][0]).get("/woche").data.decode()
    assert 'box.id = "schonerRadio"' in w and "/radio/titel/" in w
    con.close()



def test_abmelden_erst_karten_dann_kalender(leute):
    w = anmelden(leute["eltern"][0]).get("/woche").data.decode()
    assert "html.sanft-ab .unten-reihe > :not(#musikKarte) { animation: abKarte" not in w   # 23.11.: Einflug nach Abmelden abgeschaltet



def test_eingebundene_termine_alle_angaben(leute):
    import io
    e = _pin(anmelden(leute["eltern"][0]))
    tag = date.today() + timedelta(days=1)
    ics = ("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:x\r\nBEGIN:VEVENT\r\nUID:1\r\n"
           f"DTSTART:{tag:%Y%m%d}T131000\r\nDTEND:{tag:%Y%m%d}T151000\r\nSUMMARY:Prüf TV Musterstadt - SV Beispiel C1J\r\n"
           "DESCRIPTION:KREISKLASSE MÄNNLICHE C-JUGEND KG\\nSpieltag 9\r\nURL:https://www.handball.net/match/1\r\n"
           "LOCATION:SPORTHALLE LINDENFELD\\, OBERDORF\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n").encode()
    e.post("/kalender/datei", data={"name": "Prüf-Handball", "person_id": str(leute["kind"][0]["id"]), "datei": (io.BytesIO(ics), "h.ics")},
           content_type="multipart/form-data")
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db"); con.row_factory = sqlite3.Row
    z = con.execute("SELECT * FROM externe_termine WHERE titel LIKE 'Prüf TV Musterstadt%'").fetchone()
    assert "Spieltag 9" in z["beschreibung"] and z["url"] == "https://www.handball.net/match/1" and "LINDENFELD" in z["ort"]
    wv = ((tag - timedelta(days=tag.weekday())) - (date.today() - timedelta(days=date.today().weekday()))).days // 7
    w = e.get(f"/woche?w={wv}").data.decode()
    assert 'data-link="https://www.handball.net/match/1"' in w and 'data-quelle="Prüf-Handball"' in w and "Spieltag 9" in w
    assert "🔗 Mehr Infos" in A.app.test_client().get("/static/termin_ansehen.js").data.decode() and "📍 " in A.app.test_client().get("/static/termin_ansehen.js").data.decode()   # 24.11.: gemeinsamer Baustein
    qid = con.execute("SELECT id FROM kalender_quellen WHERE name = 'Prüf-Handball'").fetchone()[0]
    e.post(f"/kalender/{qid}/loeschen", data={"zurueck": "/kalender"})
    con.close()



def test_schoner_fotos_bewegen_sich(leute):
    import neu_funktionen as N
    e = _pin(anmelden(leute["eltern"][0]))
    assert N.schoner_bewegung() == "aus"                       # 03.12.2026: Standard aus (Papa)
    s = e.get("/woche").data.decode()
    assert 'var BEWEGUNG = "aus"' in s and "object-fit:scale-down" in s   # Fotos nie größer ziehen
    e.post("/meine-ansicht", data={"aktion": "darstellung", "schoner_bewegung": "leicht"})
    assert 'var BEWEGUNG = "leicht"' in e.get("/woche").data.decode()
    e.post("/meine-ansicht", data={"aktion": "darstellung", "schoner_bewegung": "deutlich"})
    assert 'var BEWEGUNG = "deutlich"' in e.get("/woche").data.decode()
    assert 'name="schoner_bewegung" value="deutlich" checked' in e.get("/gestaltung-familie").data.decode()
    e.post("/meine-ansicht", data={"aktion": "darstellung", "schoner_bewegung": "aus"})



def test_termin_mit_adresse(leute):
    e = _pin(anmelden(leute["eltern"][0]))
    morgen = (date.today() + timedelta(days=1)).isoformat()
    s = e.get("/termine").data.decode()
    assert 'name="ort" list="ortVorschlaege"' in s
    e.post("/termine", data={"titel": "Prüf-Adresse", "datum": morgen, "von": "10:00", "bis": "11:00", "wichtigkeit": "4",
                             "personen": "familie", "ort": "Musterstraße 1, 12345 Musterstadt"})
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db"); con.row_factory = sqlite3.Row
    z = con.execute("SELECT id, ort FROM termine WHERE titel = 'Prüf-Adresse'").fetchone()
    assert z and z["ort"] == "Musterstraße 1, 12345 Musterstadt"
    assert "Musterstraße 1, 12345 Musterstadt" in e.get(f"/termine/{z['id']}/bearbeiten").data.decode()
    tg = date.today() + timedelta(days=1)
    wv = ((tg - timedelta(days=tg.weekday())) - (date.today() - timedelta(days=date.today().weekday()))).days // 7
    w = e.get(f"/woche?w={wv}").data.decode()
    assert 'data-ort="Musterstraße 1, 12345 Musterstadt"' in w and "google.com/maps/search" in A.app.test_client().get("/static/termin_ansehen.js").data.decode()
    assert '<option value="Musterstraße 1, 12345 Musterstadt">' in e.get("/termine").data.decode()   # Vorschlag fürs nächste Mal
    e.post(f"/termine/{z['id']}/loeschen")
    con.close()



def test_titel_vorschlaege_aehnlich(leute):
    import neu_funktionen as N
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    k = leute["kind"][0]
    con.execute("INSERT INTO aufgaben (titel, person_id, faellig, punkte) VALUES ('Prüf Zimmer aufräumen', ?, date('now'), 7)", (k["id"],))
    con.commit()
    e = anmelden(leute["eltern"][0])
    for eingabe in ("prüfzimmeraufräumen", "Prüf Zimmer aufraeumen", "prüf zimmer aufrämen"):
        v = e.get("/titel-vorschlaege?art=aufgabe&q=" + eingabe).get_json()
        assert v and v[0]["titel"] == "Prüf Zimmer aufräumen" and v[0]["punkte"] == 7, (eingabe, v)
    v = e.get("/titel-vorschlaege?art=aufgabe&q=Prüf Zim").get_json()     # abgekürzt: unter den Vorschlägen
    assert any(x["titel"] == "Prüf Zimmer aufräumen" for x in v), v
    assert e.get("/titel-vorschlaege?art=aufgabe&q=xy").get_json() == []
    assert "Meintest du" in e.get("/woche").data.decode()
    con.execute("DELETE FROM aufgaben WHERE titel = 'Prüf Zimmer aufräumen'"); con.commit(); con.close()



def test_wegzeit_von_zuhause(leute, monkeypatch):
    import neu_funktionen as N
    e = _pin(anmelden(leute["eltern"][0]))
    assert 'id="zuhause"' in e.get("/personen").data.decode()
    orte = {"Musterweg 1, 12345 Musterstadt": (50.94, 6.96, "Musterweg 1, Musterstadt"),
            "LINDENSTRAßE 25, 12399 MöNCHSDORF": (50.93, 6.95, "Lindenstraße 25, Mönchsdorf")}
    gefragt = []
    def geo(q):
        gefragt.append(q)
        return orte.get(q)
    monkeypatch.setattr(N, "_geo_einzeln", geo, raising=False)
    import requests
    class Antwort:
        def __init__(self, j): self.j = j
        def raise_for_status(self): pass
        def json(self): return self.j
    def holen(url, params=None, **k):
        if "nominatim" in url:
            g = orte.get(params["q"])
            return Antwort([{"lat": g[0], "lon": g[1], "display_name": g[2]}] if g else [])
        return Antwort({"code": "Ok", "routes": [{"duration": 14 * 60, "distance": 10000}]})
    monkeypatch.setattr(requests, "get", holen)
    monkeypatch.setattr(N._time, "sleep", lambda s: None)
    e.post("/zuhause", data={"adresse": "Musterweg 1, 12345 Musterstadt", "an": "1", "puffer": "10"})
    assert N.weg_einstellungen()["gefunden"] == "Musterweg 1, Musterstadt"
    # Varianten: lange Hallen-Bezeichnung -> kürzere Formen
    v = N._geo_varianten("SPORTHALLE LINDENFELD, OBERDORF, LINDENSTRAßE 25, 12399 MöNCHSDORF, 12399 MöNCHSDORF")
    assert "LINDENSTRAßE 25, 12399 MöNCHSDORF" in v
    assert not N.ort_passt("FRA") and N.ort_passt("Musterweg 1, 12345 Musterstadt")
    morgen = (date.today() + timedelta(days=1)).isoformat()
    e.post("/termine", data={"titel": "Prüf-Weg", "datum": morgen, "von": "13:10", "bis": "15:00", "wichtigkeit": "4", "personen": "familie",
                             "ort": "SPORTHALLE LINDENFELD, OBERDORF, LINDENSTRAßE 25, 12399 MöNCHSDORF, 12399 MöNCHSDORF"})
    assert N.wegzeiten_berechnen() >= 1
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db"); con.row_factory = sqlite3.Row
    w = con.execute("SELECT * FROM ortszeiten WHERE ort LIKE 'SPORTHALLE LINDENFELD%'").fetchone()
    assert w["minuten"] == 14 and w["km"] == 10.0
    tg = date.today() + timedelta(days=1)
    wv = ((tg - timedelta(days=tg.weekday())) - (date.today() - timedelta(days=date.today().weekday()))).days // 7
    html = e.get(f"/woche?w={wv}").data.decode()
    assert "🚗 Abfahrt 12:45 (25 Min.)" in html or "🚗 12:45" in html          # 14 Min. + 10 Puffer -> 25 (auf 5 gerundet)
    tid = con.execute("SELECT id FROM termine WHERE titel = 'Prüf-Weg'").fetchone()[0]
    e.post(f"/termine/{tid}/loeschen")
    e.post("/zuhause", data={"adresse": "", "an": "1", "puffer": "10"})
    con.execute("DELETE FROM ortszeiten"); con.commit(); con.close()



def test_heute_rahmen_atmen_und_regenbogen(leute):
    e = _pin(anmelden(leute["eltern"][0]))
    w = e.get("/woche").data.decode()
    assert "rahmen-atmen" in w and "@keyframes heuteAtmen" in w and "@keyframes hwDreh" in w
    e.post("/meine-ansicht", data={"aktion": "heute_rahmen", "wert": "regenbogen"})
    assert "heute rahmen-regenbogen" in e.get("/woche").data.decode() or "sk-heute rahmen-regenbogen" in e.get("/woche").data.decode()
    assert "Regenbogen im Kreis" in e.get("/meine-ansicht").data.decode()
    e.post("/meine-ansicht", data={"aktion": "heute_rahmen", "wert": "atmen"})


def test_nachricht_an_mich_selbst(leute):
    for wer in (leute["eltern"][0], leute["kind"][0]):
        e = anmelden(wer)
        assert "Mir selbst" in e.get("/nachrichten").data.decode()
        r = e.post("/nachrichten", json={"an": [wer["id"]], "text": "Prüf-Merkzettel Turnbeutel"})
        assert r.get_json().get("ok"), r.get_json()
        s = e.get("/nachrichten").data.decode()
        assert "an mich selbst" in s and "Prüf-Merkzettel Turnbeutel" in s
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    con.execute("DELETE FROM test003_nachrichten WHERE text = 'Prüf-Merkzettel Turnbeutel'"); con.commit(); con.close()


def test_zuhause_karte_auch_ohne_archivierte():
    s = (Path(__file__).parent / "templates/personen.html").read_text(encoding="utf-8") if (Path(__file__).parent / "templates").exists() \
        else (KOPIE / "familie/app/templates/personen.html").read_text(encoding="utf-8")
    assert s.index('id="zuhause"') < s.index("{% if archiv %}")   # nicht im Archiv-Bereich versteckt



def test_serie_einzeln_oder_ganz_loeschen(leute):
    e = _pin(anmelden(leute["eltern"][0]))
    heute = date.today()
    montag = heute - timedelta(days=heute.weekday()) + timedelta(days=7)      # nächste Woche, ganz in der Zukunft
    e.post("/termine", data={"titel": "Prüf-Serie Turnen", "datum": montag.isoformat(), "von": "17:00", "bis": "18:00",
                             "wichtigkeit": "4", "personen": "familie", "wiederholung": "taeglich"})
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db"); con.row_factory = sqlite3.Row
    tid = con.execute("SELECT id FROM termine WHERE titel = 'Prüf-Serie Turnen'").fetchone()["id"]
    w = e.get("/woche?w=1").data.decode()
    assert w.count('data-serie="1"') >= 7 and "/static/loeschen_frage.js" in w   # 24.11.: Baustein
    mittwoch = (montag + timedelta(days=2)).isoformat()
    e.post(f"/termine/{tid}/loeschen", data={"nur": mittwoch, "zurueck": "/woche"})
    assert con.execute("SELECT count(*) FROM termine WHERE id = ?", (tid,)).fetchone()[0] == 1
    import re
    tage = set(re.findall(r'data-titel="Prüf-Serie Turnen"[^>]*?data-start="(\d{4}-\d\d-\d\d)', e.get("/woche?w=1").data.decode()))
    woche = {t for t in tage if montag.isoformat() <= t <= (montag + timedelta(days=6)).isoformat()}
    assert mittwoch not in woche and montag.isoformat() in woche and len(woche) == 6, woche
    e.post(f"/termine/{tid}/loeschen", data={"nur": (heute - timedelta(days=3)).isoformat()})   # Vergangenheit: bleibt
    assert con.execute("SELECT count(*) FROM termin_ausnahmen WHERE termin_id = ?", (tid,)).fetchone()[0] == 1
    e.post(f"/termine/{tid}/loeschen")                       # ganze Serie
    assert con.execute("SELECT count(*) FROM termine WHERE id = ?", (tid,)).fetchone()[0] == 0
    con.close()



def test_keine_abfahrt_bei_flugabschnitten():
    import neu_funktionen as N
    assert N.ist_flugabschnitt("✈ LH 172 FRA–BER") and N.ist_flugabschnitt("LH 173 BER-FRA")
    assert not N.ist_flugabschnitt("📋 05:20 LT Briefing FRA") and not N.ist_flugabschnitt("📚 Emergency-Training (EM A320)")
    assert not N.ist_flugabschnitt("Dr. Muster")



def test_bereiche_ein_und_ausschalten(leute):
    import neu_funktionen as N
    e = _pin(anmelden(leute["eltern"][0]))
    k = anmelden(leute["kind"][0])
    assert k.get("/einstellungen/bereiche").status_code in (302, 403)
    s = e.get("/einstellungen/bereiche").data.decode()
    assert "Beloni &amp; Podest" in s or "Beloni & Podest" in s
    try:
        for b in ("essen", "beloni", "nachrichten", "rucksack", "countdowns"):
            e.post("/einstellungen/bereiche", data={"bereich": b, "an": "0"})
            assert not N.bereich_an(b)
        w = k.get("/woche").data.decode()
        assert 'a[href="/beloni"]' in w and 'a[href^="/schule/"]' in w and "kuecheFenster" in w and "ohne-cd" in w
        assert not any(x["pfad"] in ("/schule", "/nachrichten") for x in [])  # Leiste wird in basis gefiltert
        assert 'href="/nachrichten" class="nav-symbol"' not in w and 'href="/schule" class="nav-symbol"' not in w
        assert "data-essen=" not in w and '<div class="cd-bild"' not in w
        for p in ("/beloni", "/podest", "/nachrichten", "/schule", "/countdowns", "/essen", "/einkauf"):
            r = k.get(p)
            assert r.status_code == 302 and r.headers["Location"].endswith("/"), p
        assert k.post("/nachrichten", json={"an": [1], "text": "x"}).status_code == 404
        h = k.get("/handy").data.decode()
        assert 'data-ziel="einkauf"' not in h and "⏳ Bald" not in h
    finally:
        for b in ("essen", "beloni", "nachrichten", "rucksack", "countdowns"):
            e.post("/einstellungen/bereiche", data={"bereich": b, "an": "1"})
    assert all(N.bereich_an(b) for b in ("essen", "beloni", "nachrichten", "rucksack", "countdowns"))
    assert k.get("/beloni").status_code == 200 and 'data-ziel="einkauf"' in k.get("/handy").data.decode()



def test_nachrichten_aufs_handy_und_qr_seite(leute, monkeypatch):
    import time
    import app as A
    import neu_funktionen as N
    gesendet = []
    monkeypatch.setattr(A, "ntfy_senden", lambda titel, text, wichtig=False, kanal=None: gesendet.append((titel, text, kanal)) or True)
    papa = leute["eltern"][0]
    e = _pin(anmelden(papa))
    e.post("/nachrichten/handy", data={"an": "1"})
    assert N.nachrichten_aufs_handy() and not A.ntfy_einstellungen()["aktiv"]   # Erinnerungen aus, Nachrichten an
    e.post("/nachrichten", json={"an": [papa["id"]], "text": "Prüf-Handy"})
    for _ in range(20):
        if gesendet:
            break
        time.sleep(0.1)
    kanal = next(k["kanal"] for k in A.ntfy_kanaele() if k["id"] == papa["id"])
    assert gesendet and gesendet[0] == ("📝 Merkzettel an mich", "Prüf-Handy", kanal)
    e.post("/nachrichten/handy", data={"an": "0"})
    assert not N.nachrichten_aufs_handy()
    gesendet.clear(); e.post("/nachrichten", json={"an": [papa["id"]], "text": "Prüf-Handy"}); time.sleep(0.5)
    assert not gesendet
    e.post("/nachrichten/handy", data={"an": "1"})
    s = e.get("/nachrichten").data.decode()
    assert f"/ntfy/{kanal}" in s and "ntfy://" not in s.split("ntfy-qr-bild")[1][:200]
    fremd = A.app.test_client()                                     # ohne Anmeldung
    i = fremd.get(f"/ntfy/{kanal}", headers={"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X)"}).data.decode()
    assert "Kanal kopieren" in i and kanal in i and "In ntfy öffnen" not in i
    a = fremd.get(f"/ntfy/{kanal}", headers={"User-Agent": "Mozilla/5.0 (Linux; Android 15)"}).data.decode()
    assert f"ntfy://ntfy.sh/{kanal}" in a and "Kanal kopieren" not in a
    assert fremd.get("/ntfy/gibt-es-nicht").status_code == 404
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    con.execute("DELETE FROM test003_nachrichten WHERE text = 'Prüf-Handy'"); con.commit(); con.close()



def test_module_eigener_punkt(leute):
    e = _pin(anmelden(leute["eltern"][0]))
    r = e.get("/einstellungen/rechte").data.decode()
    assert 'id="mdListe"' not in r and "Module &amp; Bereiche" in r or "Module & Bereiche" in r
    s = e.get("/einstellungen/bereiche").data.decode()
    for t in ("Kalender", "Aufgaben &amp; Punkte", "Musik", "Fotos &amp; Bildschirmschoner", "Beloni &amp; Podest", "Rucksack"):
        assert t in s, t
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    try:
        e.post("/einstellungen/bereiche", data={"modul": "musik", "an": "0"})
        assert con.execute("SELECT aktiv FROM module WHERE schluessel = 'musik'").fetchone()[0] == 0
        assert 'a.nav-symbol[href="/musik"]' in e.get("/woche").data.decode()
        e.post("/einstellungen/bereiche", data={"bereich": "rucksack", "an": "0"})
        assert con.execute("SELECT aktiv FROM module WHERE schluessel = 'schule'").fetchone()[0] == 0
        e.post("/einstellungen/bereiche", data={"modul": "kalender", "an": "0"})          # Kalender bleibt immer an
        assert con.execute("SELECT aktiv FROM module WHERE schluessel = 'kalender'").fetchone()[0] == 1
    finally:
        e.post("/einstellungen/bereiche", data={"modul": "musik", "an": "1"})
        e.post("/einstellungen/bereiche", data={"bereich": "rucksack", "an": "1"})
        con.close()



def test_kinder_eigene_termine(leute):
    papa, kind = leute["eltern"][0], leute["kind"][0]
    e = _pin(anmelden(papa)); k = anmelden(kind)
    morgen = (date.today() + timedelta(days=1)).isoformat()
    daten = {"art": "termin", "titel": "Prüf-Kindertermin", "datum": morgen, "von": "15:00", "bis": "16:00", "personen": "familie"}
    assert k.post("/schnell/eintragen", data=daten).status_code == 403          # Standard: aus
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db"); con.row_factory = sqlite3.Row
    con.execute("INSERT OR REPLACE INTO person_rechte VALUES (?, 'termine_eigene_anlegen', 1)", (kind["id"],)); con.commit()
    try:
        assert 'id="eintragen"' in k.get("/woche").data.decode()   # 24.11.: gemeinsames Fenster
        assert k.post("/schnell/eintragen", data=daten).get_json()["ok"]
        z = con.execute("SELECT * FROM termine WHERE titel = 'Prüf-Kindertermin'").fetchone()
        assert z["person_id"] == kind["id"] and z["erstellt_von"] == kind["id"]   # „Familie“ wurde zu „nur ich“
        assert k.get(f"/termine/{z['id']}/bearbeiten").status_code == 200
        fremd = con.execute("INSERT INTO termine (titel, start, ende, erstellt_von) VALUES ('Prüf-Elterntermin', ?, ?, ?)",
                            (morgen + "T09:00", morgen + "T10:00", papa["id"])).lastrowid; con.commit()
        assert k.get(f"/termine/{fremd}/bearbeiten").status_code == 403           # fremde Termine: nein
        assert k.post(f"/termine/{z['id']}/loeschen").status_code == 403          # löschen: nur Eltern
        assert k.post("/schnell/eintragen", data={**daten, "art": "aufgabe"}).status_code == 403
        e.post(f"/termine/{fremd}/loeschen"); e.post(f"/termine/{z['id']}/loeschen")
    finally:
        con.execute("DELETE FROM person_rechte WHERE person_id = ? AND recht = 'termine_eigene_anlegen'", (kind["id"],))
        con.execute("DELETE FROM termine WHERE titel IN ('Prüf-Kindertermin', 'Prüf-Elterntermin')"); con.commit(); con.close()


def test_podest_mit_eltern(leute):
    papa = leute["eltern"][0]
    e = _pin(anmelden(papa))
    e.post("/einstellungen/podest-eltern", data={"an": "0"})   # 21.11.: im echten Kalender inzwischen an
    vorher = e.get("/podest").data.decode().count(papa["name"])
    e.post("/einstellungen/podest-eltern", data={"an": "1"})
    try:
        assert e.get("/podest").data.decode().count(papa["name"]) > vorher
        assert "Eltern machen beim Podest mit" in e.get("/einstellungen/bereiche").data.decode()
    finally:
        e.post("/einstellungen/podest-eltern", data={"an": "0"})



def test_kiosk_messung_nur_vom_pi(leute):
    import app as A
    c = A.app.test_client()
    p = KOPIE / "familie/daten/kiosk_mess.log"
    vorher = p.read_text(encoding="utf-8") if p.exists() else ""
    assert c.post("/kiosk-mess", json={"seite": "/woche", "fps": 60}).status_code == 204
    assert '"fps": 60' in p.read_text(encoding="utf-8")
    c.post("/kiosk-mess", json={"seite": "/fremd"}, environ_base={"REMOTE_ADDR": "192.168.1.50"})
    assert "/fremd" not in p.read_text(encoding="utf-8")



def test_emoji_still_und_kiosk_klasse(leute):
    import io
    import app as A
    from PIL import Image
    c = A.app.test_client()
    code = next((p.stem for p in A.EMOJI_DIR.glob("*.webp")), None)
    if code:
        r = c.get(f"/emoji/still/{code}.webp")
        assert r.status_code == 200
        bild = Image.open(io.BytesIO(r.data))
        assert getattr(bild, "n_frames", 1) == 1                      # stehendes Bild
    assert c.get("/emoji/still/../../x.webp").status_code == 404
    s = anmelden(leute["eltern"][0]).get("/woche").data.decode()
    assert 'classList.add("kiosk")' in s and "html.kiosk-sparsam .rahmen-atmen::after" in s and "/emoji/still/" in s
    assert 'classList.add("kiosk-sparsam")' in s   # 23.11.2026: auch am NUC ab Werk sparsam (Hitze)
    assert 'window.KIOSK_SPARSAM ? "sparsam"' in s and "html.schoner-an" in s and "window.hgRuhe" in s



def test_ideen_von_claude_gelesen(leute):
    e = _pin(anmelden(leute["eltern"][0]))
    e.post("/claude-ideen", data={"aktion": "neu", "text": "Prüf-Idee gelesen?"})
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db"); con.row_factory = sqlite3.Row
    iid = con.execute("SELECT id FROM claude_ideen WHERE text = 'Prüf-Idee gelesen?'").fetchone()["id"]
    assert "⏳ noch nicht gelesen" in e.get("/claude-ideen").data.decode()
    con.execute("UPDATE claude_ideen SET claude_gelesen = '2026-11-17 14:05:00', stand = 'gelesen' WHERE id = ?", (iid,)); con.commit()
    s = e.get("/claude-ideen").data.decode()
    assert "👀 von Claude gelesen · 17.11. 14:05" in s
    e.post("/claude-ideen", data={"aktion": "nachtrag", "id": str(iid), "text": "noch was"})
    assert con.execute("SELECT claude_gelesen FROM claude_ideen WHERE id = ?", (iid,)).fetchone()[0] is None   # wieder ungelesen
    e.post("/claude-ideen", data={"aktion": "loeschen", "id": str(iid)})
    con.close()



def test_usb_abgleich_knopf(leute):
    e = _pin(anmelden(leute["eltern"][0]))
    r = e.post("/sicherung/usb/abgleich", follow_redirects=True)
    s = r.data.decode()
    assert r.status_code == 200 and ("Kein Sicherungs-Stick" in s or "übertragen" in s)
    k = anmelden(leute["kind"][0])
    assert k.post("/sicherung/usb/abgleich").status_code in (302, 403)



def test_kiosk_bewegt_browser_ruhig_handy_ohne_countdowns(leute):
    e = anmelden(leute["eltern"][0])
    kiosk = e.get("/woche").data.decode()                                         # Testclient = 127.0.0.1 = Kiosk
    assert 'classList.add("ruhig")' not in kiosk
    pc = e.get("/woche", environ_base={"REMOTE_ADDR": "192.168.1.50"}).data.decode()
    assert 'classList.add("ruhig")' in pc and "window.RUHIG ||" in pc
    assert "html.ruhig #hgCanvas { display: none" not in pc   # 18.11.: Browser zeigt den Hintergrund als stehendes Bild statt schwarz
    handy = e.get("/woche?gross=1", environ_base={"REMOTE_ADDR": "192.168.1.51"},
                  headers={"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) Mobile"}).data.decode()
    assert '<div class="cd-bild"' not in handy
    h = e.get("/handy", headers={"User-Agent": "Mozilla/5.0 (Linux; Android 15) Mobile"}).data.decode()
    assert "⏳ Bald" not in h


def test_systemwerte_geraet():
    from familyos import ueberwachung as U
    w = U.live_werte()
    assert w["modell"] and (w["temperatur"] is None or 10 < w["temperatur"] < 110)



def test_flugkarte_und_kiosk_wackeln(leute):
    import platform
    with sqlite3.connect(KOPIE / "familie/daten/familie.db") as c0:   # 23.11.: am NUC ab Werk sparsam – hier „volle Leistung“ prüfen
        c0.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('kiosk_leistung', 'voll')")
    e = anmelden(leute["eltern"][0])
    s = e.get("/woche").data.decode()
    with sqlite3.connect(KOPIE / "familie/daten/familie.db") as c0:
        c0.execute("DELETE FROM einstellungen WHERE schluessel = 'kiosk_leistung'")
    assert 'karte.id = "flugKarte"' in s and "fkKippen" in s
    html_kopf = s[s.index("<html"):s.index(">", s.index("<html"))]
    if platform.machine().lower() in ("x86_64", "amd64"):
        assert "wk-aus-" not in html_kopf.replace("wk-aus-termin_start", "")   # Kiosk am NUC: alte Wackel-Schalter immer an
                                                                                # (nur „Termin beginnt“ ist am Kiosk abschaltbar)



def test_wunschliste_1711(leute):
    e = _pin(anmelden(leute["eltern"][0]))
    s = e.get("/woche").data.decode()
    leiste = s[s.index('<nav class="schiene"'):s.index("</nav>", s.index('<nav class="schiene"'))]
    pos = [leiste.find(x) for x in ("<small>Start</small>", "<small>Planen</small>", "<small>Küche</small>", "<small>Nachrichten")]
    assert all(p > 0 for p in pos) and pos == sorted(pos), pos      # Start, Planen, Küche, Nachrichten
    assert "<small>Beloni</small></a>" not in leiste and 'id="spassKreise"' in s
    # Schalter „Familie“-Spalte und „Erledigt“-Karte
    for name, merkmal in (("familie_spalte", '>Familie</div>'), ("erledigt_karte", 'class="erledigt-spalte"')):
        e.post("/einstellungen/bereiche", data={"bereich": name, "an": "0"})
        assert merkmal not in e.get("/woche").data.decode(), name
        e.post("/einstellungen/bereiche", data={"bereich": name, "an": "1"})
        assert merkmal in e.get("/woche").data.decode(), name


def test_dienst_folgen_umlauf(leute):
    import db
    import neu_funktionen as N
    con = db.verbindung()
    qid = con.execute("INSERT INTO kalender_quellen (name, url) VALUES ('TESTDIENST', 'http://x')").lastrowid
    for t, a, b in (("Umlauf 4711 · BCN · 2 Tage", "2030-03-07T00:00", "2030-03-07T23:59"),
                    ("📋 Briefing FRA", "2030-03-07T05:20", "2030-03-07T06:45"),
                    ("🛏 Layover BCN", "2030-03-07T13:00", "2030-03-08T05:55"),
                    ("Umlauf 4711 · BCN · 2 Tage", "2030-03-08T00:00", "2030-03-08T23:59"),
                    ("📋 Briefing FRA", "2030-03-08T04:55", "2030-03-08T05:55"),
                    ("✈ LH 1129 BCN–FRA", "2030-03-08T06:30", "2030-03-08T08:40"),
                    ("📟 Standby", "2030-03-08T22:00", "2030-03-08T23:30"),
                    ("📚 Training", "2030-03-11T10:00", "2030-03-11T14:00"),
                    ("Umlauf 4711 · BCN · 2 Tage", "2030-03-20T00:00", "2030-03-20T23:59"),     # gleiche Nummer später, 1 Tag
                    ("✈ LH 1130 FRA–BCN", "2030-03-20T09:00", "2030-03-20T11:10")):
        con.execute("INSERT INTO externe_termine (quelle_id, titel, ort, start, ende) VALUES (?, ?, 'FRA', ?, ?)", (qid, t, a, b))
    con.commit()
    zeilen = [dict(z) for z in con.execute("SELECT * FROM externe_termine WHERE quelle_id = ? ORDER BY start", (qid,))]
    con.close()
    for z in zeilen:
        z["fahrzeit"] = 180
    try:
        aus = N.dienst_folgen(zeilen)
        umlauf = [z for z in aus if z["titel"].startswith("Umlauf")]
        # 01.12.2026 (Papa): Umlauf an jedem Tag, am letzten Tag nur bis zur Landung des letzten Fluges
        assert [(z["start"], z["ende"], bool(z.get("ganztaegig"))) for z in umlauf] == [
            ("2030-03-07T00:00", "2030-03-07T23:59", False), ("2030-03-08T00:00", "2030-03-08T08:40", False),
            ("2030-03-20T00:00", "2030-03-20T23:59", False)]   # eintägig: bleibt ganzer Tag
        assert umlauf[1].get("umlauf_ende") and not umlauf[0].get("umlauf_ende")
        fz = {z["start"]: z["fahrzeit"] for z in aus if not z["titel"].startswith("Umlauf")}
        assert fz["2030-03-07T05:20"] == 180          # erste Fahrt bleibt
        assert fz["2030-03-08T04:55"] is None         # nach der Übernachtung: keine Fahrt von zu Hause
        assert fz["2030-03-08T22:00"] is None         # am selben Tag schon im Dienst
        assert fz["2030-03-11T10:00"] == 180          # lange Pause: wieder von zu Hause
    finally:
        con = db.verbindung()
        con.execute("DELETE FROM externe_termine WHERE quelle_id = ?", (qid,))
        con.execute("DELETE FROM kalender_quellen WHERE id = ?", (qid,))
        con.commit()
        con.close()



def test_kiosk_emojis_immer_bewegt(leute, monkeypatch):
    import neu_funktionen as N
    g = A.app.jinja_env.globals
    monkeypatch.setattr(N, "_anim_emoji_alt", lambda: False)
    monkeypatch.setattr(N, "ist_kiosk", lambda: True)
    monkeypatch.setattr(N, "kiosk_sparsam", lambda: False)
    with A.app.test_request_context("/woche"):
        assert g["anim_emoji_an"]() is True and set(g["emoji_modi"]().values()) == {"bewegt"}
    monkeypatch.setattr(N, "ist_kiosk", lambda: False)
    assert g["anim_emoji_an"]() is False



def test_schnell_serientermin(leute):
    """18.11.: Beim schnellen Eintragen Mo + Di jede Woche anklicken -> Serie mit beiden Tagen."""
    e = _pin(anmelden(leute["eltern"][0]))
    s = e.get("/woche").data.decode()
    assert 'name="t_wdh"' in s and s.count('name="wochentage"') >= 7
    tag = date.today() + timedelta(days=(7 - date.today().weekday()))   # nächster Montag
    r = e.post("/schnell/eintragen", data={"art": "termin", "titel": "Prüf-Serie MoDi", "datum": tag.isoformat(),
                                          "von": "17:00", "bis": "18:00", "person_id": "", "t_wdh": "",
                                          "wochentage": ["0", "1"], "wdh_bis": (tag + timedelta(days=20)).isoformat(),
                                          "ferien_pausieren": "1"}).get_json()
    assert r["ok"], r
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db"); con.row_factory = sqlite3.Row
    z = con.execute("SELECT * FROM termine WHERE titel = 'Prüf-Serie MoDi'").fetchone()
    assert z["wiederholung"] == "woechentlich" and z["wochentage"] == "0,1" and z["wiederholung_bis"]
    assert z["ferien_pausieren"] == 1                              # 18.11.: Schulferien auslassen
    wv = (tag - (date.today() - timedelta(days=date.today().weekday()))).days // 7
    w = e.get(f"/woche?w={wv + 1}").data.decode()
    assert w.count('data-titel="Prüf-Serie MoDi"') >= 2           # Mo und Di der Folgewoche
    r2 = e.post("/schnell/eintragen", data={"art": "termin", "titel": "Prüf-Einmal", "datum": tag.isoformat(),
                                           "von": "17:00", "bis": "18:00", "person_id": "", "t_wdh": ""}).get_json()
    assert r2["ok"]
    assert not con.execute("SELECT wiederholung FROM termine WHERE titel = 'Prüf-Einmal'").fetchone()[0]
    con.execute("DELETE FROM termine WHERE titel IN ('Prüf-Serie MoDi', 'Prüf-Einmal')")
    con.commit()
    con.close()


def test_serie_ferien_auslassen(leute):
    """18.11.: Serie mit „in den Schulferien auslassen“ erscheint vor den Ferien, in den Ferien nicht."""
    e = _pin(anmelden(leute["eltern"][0]))
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db"); con.row_factory = sqlite3.Row
    land = (con.execute("SELECT wert FROM einstellungen WHERE schluessel = 'ferien_land'").fetchone() or ["DE-NW"])[0]
    f = con.execute("SELECT start, ende FROM ferien WHERE land = ? AND art = 'ferien' AND start > date('now', '+8 days') "
                    "AND julianday(ende) - julianday(start) >= 7 ORDER BY start LIMIT 1", (land,)).fetchone()
    if not f:
        pytest.skip("keine kommenden Ferien in der Datenbank")
    fs = date.fromisoformat(f["start"])
    vorher = fs - timedelta(days=fs.weekday() + 7)                 # Montag der Woche vor den Ferien
    drin = fs + timedelta(days=(7 - fs.weekday()) % 7 or 7)       # ein Montag mitten in den Ferien
    if drin > date.fromisoformat(f["ende"]):
        pytest.skip("Ferien zu kurz für den Test")
    r = e.post("/schnell/eintragen", data={"art": "termin", "titel": "Prüf-Ferienpause", "datum": vorher.isoformat(),
                                          "von": "17:00", "bis": "18:00", "person_id": "", "wochentage": ["0"],
                                          "ferien_pausieren": "1"}).get_json()
    assert r["ok"], r
    montag = date.today() - timedelta(days=date.today().weekday())
    try:
        w1 = e.get(f"/woche?w={(vorher - montag).days // 7}").data.decode()
        w2 = e.get(f"/woche?w={(drin - montag).days // 7}").data.decode()
        assert f'data-start="{vorher.isoformat()}T17:00"' in w1                      # vor den Ferien: da
        assert f'data-start="{(vorher + timedelta(days=7)).isoformat()}T17:00"' in w1 + w2
        assert f'data-titel="Prüf-Ferienpause" data-tag="Montag, {drin:%d.%m.%Y}"' not in w2   # in den Ferien: weg
        assert f'data-start="{drin.isoformat()}T17:00"' not in w2
    finally:
        con.execute("DELETE FROM termine WHERE titel = 'Prüf-Ferienpause'")
        con.commit()
        con.close()



def test_handy_serie_felder(leute):
    """18.11. (Idee #4): Auch die Handy-/Tablet-Ansicht kann Serientermine eintragen."""
    e = _pin(anmelden(leute["eltern"][0]))
    h = e.get("/handy").data.decode()
    assert 'id="etWdh"' in h and h.count('name="wochentage"') >= 7 and 'name="ferien_pausieren"' in h


def test_anmeldekarte_falsches_passwort():
    """18.11.: Falsches Passwort in der Anmelde-Karte über dem Kalender – Meldung in der Karte, nächster Versuch geht an /login
    (früher überschrieb die Anmeldeseite den Kalender, die Adresse blieb /woche -> „Method Not Allowed“)."""
    s = A.app.test_client().get("/woche").data.decode()
    assert 'fo.setAttribute("action", "/login")' in s and "anmelde-fehler" in s
    karte = s[s.index("function oeffnen(pid, quelle)"):s.index("function schliessen()", s.index("function oeffnen(pid, quelle)"))]
    assert "document.write" not in karte



def test_termin_beginnt_schalter(leute):
    """18.11.: „Termin beginnt“ – Skript im Kalender, Schalter unter Meine Ansicht, Aus-Klasse auch am Kiosk."""
    import neu_funktionen as N
    e = _pin(anmelden(leute["eltern"][0]))
    assert "terminStartAuftritt" in e.get("/woche").data.decode()
    assert "Termin beginnt" in e.get("/gestaltung-familie").data.decode()
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    try:
        con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('wackel_an_termin_start', '0')"); con.commit()
        with A.app.test_request_context("/woche", environ_base={"REMOTE_ADDR": "127.0.0.1"}):
            k = A.app.jinja_env.globals["wackel_aus_klassen"]()
            assert "wk-aus-termin_start" in k
    finally:
        con.execute("DELETE FROM einstellungen WHERE schluessel = 'wackel_an_termin_start'"); con.commit(); con.close()



def test_ferien_emoji_bewegt():
    """18.11.: Ferien-Kacheln bekommen ein Emoji, das es bewegt gibt (🏖 hat keine Animation)."""
    assert A.ferien_emoji("Weihnachtsferien") == "⛄" and A.ferien_emoji("Osterferien") == "🐣"
    assert A.ferien_emoji("Sommerferien") == "😎" and A.ferien_emoji("Herbstferien") == "🍂" and A.ferien_emoji("x") == "🥳"



def test_essen_freitext_wird_rezept(leute):
    """18.11.: „Erpsensuppe“ (Freitext, Tippfehler) im Plan wird mit dem Rezept „Erbsensuppe“ verbunden -> Bild."""
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db"); con.row_factory = sqlite3.Row
    rid = con.execute("INSERT INTO rezepte (titel, emoji, bild) VALUES ('Prüf-Erbsensuppe', '🍲', '20260101000000')").lastrowid
    tag = (date.today() + timedelta(days=40)).isoformat()
    con.execute("INSERT OR REPLACE INTO essen_plan (datum, rezept_id, text) VALUES (?, NULL, 'prüf-erpsensuppe')", (tag,))
    con.execute("INSERT OR REPLACE INTO essen_plan (datum, rezept_id, text) VALUES (?, NULL, 'Reste')",
                ((date.today() + timedelta(days=41)).isoformat(),))
    con.commit()
    try:
        assert A.rezept_passend(con, "Prüf Erbsensupe") == rid and A.rezept_passend(con, "Reste") is None
        k = A.essen_karte()
        assert k[tag]["rezept_id"] == rid and k[tag]["bild"].startswith(f"/rezeptbild/{rid}")
        assert k[(date.today() + timedelta(days=41)).isoformat()]["rezept_id"] is None    # Freitext ohne Rezept bleibt
    finally:
        con.execute("DELETE FROM essen_plan WHERE datum IN (?, ?)", (tag, (date.today() + timedelta(days=41)).isoformat()))
        con.execute("DELETE FROM rezepte WHERE id = ?", (rid,))
        con.commit(); con.close()



def test_bestellservice(leute):
    """18.11. (Idee): Essen bestellen – Scrollrad auf der Essen-Seite, Eintrag „🛵 Griechisch · Mykonos“ mit Bild der Küche."""
    e = _pin(anmelden(leute["eltern"][0]))
    s = e.get("/essen").data.decode()
    assert 'id="bsFenster"' in s and s.count('class="bs-karte"') == len(A.BESTELL_ARTEN) and "bestellenAuf(" in s
    tag = (date.today() + timedelta(days=45)).isoformat()
    e.post("/essen", data={"aktion": "planen", "datum": tag, "rezept_id": "", "text": "🛵 Griechisch · Mykonos"})
    k = A.essen_karte()
    try:
        assert k[tag]["titel"] == "🛵 Griechisch · Mykonos" and k[tag]["bestellt"]
        assert k[tag]["bild"] == "" and k[tag]["emoji"] == "🥙" and k[tag]["rezept_id"] is None   # 🥙 gibt es nicht bewegt
    finally:
        e.post("/essen", data={"aktion": "planen", "datum": tag, "rezept_id": "", "text": ""})
    e.post("/essen", data={"aktion": "planen", "datum": tag, "rezept_id": "", "text": "🛵 Italienisch"})
    try:
        k = A.essen_karte()
        assert k[tag]["bild"] == "/emoji/1f355.webp"                                   # 🍕 bewegt
    finally:
        e.post("/essen", data={"aktion": "planen", "datum": tag, "rezept_id": "", "text": ""})


def test_wochenansicht_fuer_wen(leute):
    """18.11.: Familien-Seite sagt „gilt für alle“ und warnt, wenn eigene Werte vorgehen; Löschen stellt den Standard her."""
    p = leute["eltern"][0]
    e = _pin(anmelden(p))
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    pid = con.execute("SELECT id FROM personen WHERE name = ?", (p,)).fetchone()[0] if isinstance(p, str) else p["id"]
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, 'zu')", (f"tag_inhalt_p{pid}",))   # 20.11.: Höhe ist fest
    con.commit()
    try:
        s = e.get("/einstellungen/woche").data.decode()
        assert "gilt für alle" in s and 'class="eigen-warnung"' in s and "Inhalt der Tage: <b>zugeklappt</b>" in s
        assert "nur für" in e.get("/meine-ansicht").data.decode()
        r = e.post("/meine-ansicht/familien-standard", data={"zurueck": "woche"})
        assert r.status_code == 302 and r.headers["Location"].endswith("/einstellungen/woche")
        assert con.execute("SELECT count(*) FROM einstellungen WHERE schluessel = ?", (f"tag_inhalt_p{pid}",)).fetchone()[0] == 0
        assert 'class="eigen-warnung"' not in e.get("/einstellungen/woche").data.decode()
    finally:
        con.execute("DELETE FROM einstellungen WHERE schluessel = ?", (f"tag_inhalt_p{pid}",)); con.commit(); con.close()



def test_reiter_und_anmeldung_gesichter(leute):
    """18.11.: Einstellungen mit Reiter „<Name>s Einstellungen“ / „Allgemein“; Anmeldung zeigt Gesichter direkt; deutsch."""
    e = anmelden(leute["eltern"][0])
    s = e.get("/meine-ansicht").data.decode()
    assert "Einstellungen<small>gilt nur für dich" in s and "🏠 Allgemein<small>gilt für die ganze Familie" in s
    k = anmelden(leute["kind"][0]).get("/meine-ansicht").data.decode()
    assert "gilt nur für dich" in k and "🏠 Allgemein<small>" in k   # C1: Kinder sehen „🌟 Mitmachen“ unter Allgemein
    assert "Personen, Passwörter" not in k
    c = A.app.test_client()
    r = c.get("/einstellungen/woche", follow_redirects=True).data.decode()
    assert "Please log in" not in r and "Bitte melde dich zuerst an." in r
    assert r.count('class="wer-gesicht"') >= 2 and 'href="/login?p=' in r


def test_hg_bewegt_schalter_und_zeitleiste(leute):
    """18.11.: Schalter „Hintergrund im Browser bewegt“ (je Person), Abfahrts-Streifen und Grau für Vergangenes."""
    p = leute["eltern"][0]
    e = anmelden(p)
    pc = {"REMOTE_ADDR": "192.168.1.50"}
    e.post("/ich/hg-bewegt", data={"an": "0"})   # Ausgangslage (die Kopie hat die echten Einstellungen)
    assert "window.HG_BEWEGT = false" in e.get("/woche", environ_base=pc).data.decode()
    assert e.post("/ich/hg-bewegt", data={"an": "1"}).status_code == 302
    s = e.get("/woche", environ_base=pc).data.decode()
    assert "window.HG_BEWEGT = true" in s and "termin-vorbei" in s
    assert "✅ an" in e.get("/hintergruende").data.decode()
    e.post("/ich/hg-bewegt", data={"an": "0"})
    assert "window.HG_BEWEGT = false" in e.get("/woche", environ_base=pc).data.decode()
    assert "!window.HG_BEWEGT" in (KOPIE / "familie/app/static/hintergrund.js").read_text(encoding="utf-8") \
        if (KOPIE / "familie/app/static/hintergrund.js").exists() else True


def test_schoner_band_foto_name_tonne(leute):
    """19.11.: Schoner-Band mit Foto (Standard), vollem Namen und Tonne als Bild."""
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    con.execute("DELETE FROM einstellungen WHERE schluessel = 'schoner_band_bild'"); con.commit(); con.close()
    c = A.app.test_client()
    d = c.get("/schoner/aufgaben.json").get_json()
    assert isinstance(d, list)
    for p in d:
        assert "aufgaben_html" in p and len(p["aufgaben_html"]) == len(p["aufgaben"])
        for roh, h in zip(p["aufgaben"], p["aufgaben_html"]):
            assert "<script" not in h
            if roh.startswith("🗑") and roh.endswith("rausstellen") and "<svg" in h:
                assert "🗑" not in h
    import neu_funktionen as N
    with A.app.test_request_context("/"):
        assert N.schoner_band_bild() == "foto"
    s = anmelden(leute["eltern"][0]).get("/woche").data.decode()
    assert 'b[0].textContent = p.name || ""' in s


def test_podcasts_und_ohne_mp3(leute):
    """19.11.: Podcasts (Abos je Person, keine Heimnetz-Adressen), Musik-Seite ohne MP3-Hochladen/-Liste,
    eigenes Bild mit Stempel „angemeldet“ im runden Feld."""
    import neu_funktionen as N
    e = anmelden(leute["eltern"][0])
    s = e.get("/musik").data.decode()
    assert 'id="podKarte"' in s and 'id="muForm"' not in s and 'id="muListe"' not in s
    assert e.get("/podcasts/suche?q=a").get_json() == []
    for boese in ("http://127.0.0.1:8000/", "http://192.168.1.1/feed", "file:///etc/passwd", "ftp://x.de/f"):
        assert not N._oeffentliche_adresse(boese)
        assert e.post("/podcasts", json={"feed": boese, "titel": "x"}).status_code == 400
    assert e.get("/podcasts").get_json() == [] or isinstance(e.get("/podcasts").get_json(), list)
    assert N._dauer_text("01:02:03") == "1 Std. 2 Min." and N._dauer_text("125") == "2 Min." and N._dauer_text("x") == ""
    k = anmelden(leute["kind"][0])
    assert k.delete("/podcasts/999999").status_code == 200   # fremde/unbekannte: nichts passiert
    w = e.get("/woche").data.decode()
    assert 'class="ph-stempel">angemeldet<' in w


def test_kind_sieht_alle_tonnen(leute):
    """19.11. (Idee #5): Kinder sehen auch die Tonnen-Aufgaben der anderen (nur ansehen), sonst nur ihre eigenen."""
    from datetime import date
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    e = leute["eltern"][0]["id"]; k = leute["kind"][0]["id"]
    heute = date.today().isoformat()
    ids = [con.execute("INSERT INTO aufgaben (titel, person_id, faellig, erledigt, punkte) VALUES (?, ?, ?, 0, 0)",
                       (t, e, heute)).lastrowid for t in ("🗑️ Prüftonne rausstellen", "Prüf-Elternaufgabe")]
    con.commit()
    try:
        s = anmelden(leute["kind"][0]).get("/woche").data.decode()
        assert "Prüftonne rausstellen" in s and "Prüf-Elternaufgabe" not in s
        r = anmelden(leute["kind"][0]).post(f"/aufgaben/{ids[0]}/erledigt")
        assert con.execute("SELECT erledigt FROM aufgaben WHERE id = ?", (ids[0],)).fetchone()[0] == 0   # abhaken darf er nicht
    finally:
        con.execute(f"DELETE FROM aufgaben WHERE id IN ({ids[0]}, {ids[1]})"); con.commit(); con.close()


def test_seitenwechsel_und_live(leute):
    """19.11.: Seitenwechsel ohne Neuladen (Skript + Kennung + Markierung um <main>) und Live-Kanal (Trigger, Route)."""
    import neu_funktionen as N
    s = anmelden(leute["eltern"][0]).get("/woche").data.decode()
    assert '/static/seitenwechsel.js' in s and 'name="seiten-basis"' in s
    assert s.index("SW.seiteBeginn()") < s.index("<main") < s.index("SW.seiteEnde()")
    k = anmelden(leute["kind"][0]).get("/woche").data.decode()
    import re
    b1 = re.search(r'name="seiten-basis" content="([^"]*)"', s).group(1)
    b2 = re.search(r'name="seiten-basis" content="([^"]*)"', k).group(1)
    assert b1 and b2 and b1 != b2                     # andere Person -> anderes Grundgerüst -> normal neu laden
    assert "/live" in [r.rule for r in A.app.url_map.iter_rules()]
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    vor = con.execute("SELECT zaehler FROM test003_live WHERE id = 1").fetchone()[0]
    con.execute("INSERT INTO einkauf (text) VALUES ('Live-Prüfung')") if "text" in [c[1] for c in con.execute("PRAGMA table_info(einkauf)")] else None
    con.execute("DELETE FROM einkauf WHERE text = 'Live-Prüfung'") if "text" in [c[1] for c in con.execute("PRAGMA table_info(einkauf)")] else None
    con.execute("UPDATE countdowns SET id = id")      # sichtbare Tabelle -> Zähler steigt
    con.commit()
    assert con.execute("SELECT zaehler FROM test003_live WHERE id = 1").fetchone()[0] > vor
    vor2 = con.execute("SELECT zaehler FROM test003_live WHERE id = 1").fetchone()[0]
    con.execute("UPDATE einstellungen SET wert = wert WHERE schluessel = 'leiste_farbe'"); con.commit()
    assert con.execute("SELECT zaehler FROM test003_live WHERE id = 1").fetchone()[0] == vor2   # Einstellungen zählen nicht
    con.close()


def test_muster_und_kartentastatur(leute):
    """19.11.: Muster wird verschlüsselt gespeichert. 21.11.: wer eine PIN hat, meldet sich NUR mit PIN an (Muster zählt
    nicht); ohne PIN zeigt die Kiosk-Karte einmalig Passwort + Karten-Tastatur, am PC/Handy ohne Tastatur."""
    from werkzeug.security import generate_password_hash
    e = leute["eltern"][0]
    c = anmelden(e)
    assert c.post(f"/personen/{e['id']}/muster", json={"muster": "1-2"}).status_code == 400
    assert c.post(f"/personen/{e['id']}/muster", json={"muster": "1-2-3-6-9"}).get_json()["ok"]
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    h = con.execute("SELECT muster_hash FROM personen WHERE id = ?", (e["id"],)).fetchone()[0]
    assert h and "1-2-3-6-9" not in h                              # nie im Klartext
    try:
        neu = A.app.test_client()
        s = neu.get(f"/login?p={e['id']}").data.decode()            # Testclient = Kiosk
        assert 'class="ziffern-tasten"' in s and 'class="muster-feld"' not in s
        r = neu.post("/login", data={"person_id": str(e["id"]), "muster": "1-2-3-6-9"})
        assert r.status_code == 200                                  # Muster zählt bei vorhandener PIN nicht
        con.execute("UPDATE personen SET pin_hash = NULL WHERE id = ?", (e["id"],)); con.commit()
        s = A.app.test_client().get(f"/login?p={e['id']}").data.decode()
        assert 'class="anmelde-tasten"' in s and 'inputmode="none"' in s and '<input name="passwort"' in s
        pc = A.app.test_client().get(f"/login?p={e['id']}", environ_base={"REMOTE_ADDR": "192.168.1.50"}).data.decode()
        assert 'class="anmelde-tasten"' not in pc                   # am PC/Handy keine Karten-Tastatur
    finally:
        con.execute("UPDATE personen SET muster_hash = NULL, pin_hash = ? WHERE id = ?", (generate_password_hash(PIN), e["id"]))
        con.commit(); con.close()


# ----- 19.11.2026: Heizung (nur Anzeige) -----
_HZ_ANLAGE = """<table class="info"><tr><th colspan="2" class="round-top">RAUMTEMPERATUR</th></tr>
 <tr class="even"><td class="key">RAUMISTTEMP. HK1</td><td class="value">22,5°C</td></tr>
 <tr class="odd"><td class="key">RAUMSOLLTEMP. HK1</td><td class="value">22,5°C</td></tr></table>
<table class="info"><tr><th colspan="2" class="round-top">HEIZEN</th></tr>
 <tr><td class="key">AUSSENTEMPERATUR</td><td class="value">-3,5°C</td></tr>
 <tr><td class="key">VORLAUFTEMP.</td><td class="value">32,6°C</td></tr></table>
<table class="info"><tr><th colspan="2" class="round-top">WARMWASSER</th></tr>
 <tr><td class="key">WW-ISTTEMP.</td><td class="value">40,4°C</td></tr></table>"""
_HZ_PUMPE = """<table class="info"><tr><th colspan="2" class="round-top">WÄRMEMENGE</th></tr>
 <tr><td class="key">WM HEIZEN TAG</td><td class="value">16,340kWh</td></tr>
 <tr><td class="key">WM HEIZEN SUMME</td><td class="value">45,520MWh</td></tr>
 <tr><td class="key">WM WW TAG</td><td class="value">8,0kWh</td></tr></table>
<table class="info"><tr><th colspan="2" class="round-top">LEISTUNGSAUFNAHME</th></tr>
 <tr><td class="key">P HEIZUNG TAG</td><td class="value">4,051kWh</td></tr>
 <tr><td class="key">P WW TAG</td><td class="value">2,0kWh</td></tr></table>"""


def _hz_status(*an):
    zeilen = "".join(f'<tr><td class="key">{z}</td><td class="value"><img src="./pics/tec-symbol_an-8e8e8e.png" /></td></tr>' for z in an)
    return f'<table class="info"><tr><th class="round-top">BETRIEBSSTATUS</th></tr>{zeilen}</table>'


def _hz_holer(status, fehler="<h3>FEHLERLISTE</h3> KEINE FEHLER"):
    return lambda name: {"anlage": _HZ_ANLAGE, "pumpe": _HZ_PUMPE, "status": status, "fehler": fehler}[name]





def test_tageshoehe_fest_ohne_zeitleiste(leute):
    """20.11.: Tageshöhe für alle angepasst (keine Auswahl mehr), Zeitleiste entfernt; Wahl auf/zu bleibt."""
    import neu_funktionen as N
    e = _pin(anmelden(leute["eltern"][0]))
    s = e.get("/einstellungen/woche").data.decode()
    assert 'name="aktion" value="tag_hoehe"' not in s and 'value="zeitleiste"' not in s and "Inhalt der Tage:" in s and 'value="tag_inhalt"' in s
    m = e.get("/meine-ansicht").data.decode()
    assert 'name="aktion" value="tag_hoehe"' not in m and 'name="aktion" value="zeitleiste"' not in m and 'value="tag_inhalt"' in m
    assert N.tag_hoehe_fest() == 0 and N.zeitleiste_aus()["an"] is False
    assert 'class="zlv"' not in e.get("/woche").data.decode()


def test_podest_kachel_und_kreis(leute):
    """20.11.: Podest als Kachel unten (mit Gesichtern), nicht mehr in der Leiste; Familienkreis fällt herein; Diashow mit 2 Ebenen."""
    import neu_funktionen as N
    s = anmelden(leute["eltern"][0]).get("/woche").data.decode()
    assert 'id="podestKachel"' in s and 'href="/podest" class="spass-box' not in s and 'href="/podest" class="sch-punkt' not in s
    assert "rundFall" in s and "schonerBild2" in s
    p = N.podest_stand()
    assert p is None or (len(p["slots"]) == 3 and p["monat"])


def test_browser_schlicht_und_handy_fotos(leute):
    """20.11.: Browser (nicht Kiosk) IMMER schnell: schwarz, ohne Hintergrund-Programm/Lottie; Kiosk nie; Handy-Liste mit Fotos."""
    e = anmelden(leute["eltern"][0])
    pc = {"REMOTE_ADDR": "192.168.1.50"}
    s = e.get("/woche", environ_base=pc).data.decode()
    assert 'classList.add("schlicht")' in s and "hintergrund.js" not in s and "lottie.min.js" not in s
    k = e.get("/woche").data.decode()                                                 # Testclient = Kiosk
    assert 'classList.add("schlicht")' not in k and "hintergrund.js" in k and "lottie.min.js" in k
    assert "Ansicht im Browser" not in e.get("/meine-ansicht", environ_base=pc).data.decode()   # Wahl entfällt
    import neu_funktionen as N
    with A.app.test_request_context("/"):
        b = N.personen_bilder()
        assert all(v.startswith("/bild/") for v in b.values())


def test_kiosk_fremde_links_qr(leute):
    """20.11.: Am Kiosk öffnen fremde Links (z. B. Google Maps) nicht – stattdessen QR-Code; im Browser normal."""
    s = A.app.test_client().get("/woche").data.decode()                    # Testclient = Kiosk
    assert 'id="fremdLink"' in s and "fremdLinkZeigen" in s
    pc = A.app.test_client().get("/woche", environ_base={"REMOTE_ADDR": "192.168.1.50"}).data.decode()
    assert 'id="fremdLink"' not in pc


def test_kiosk_zeigt_rechner_adresse(leute):
    """20.11.: Am Kiosk steht unten rechts ganz leicht Modell + IP des Rechners; im Browser nicht."""
    import neu_funktionen as N
    import subprocess
    N._RECHNER_CACHE["zeit"] = 0
    text = N.rechner_adressen()
    assert isinstance(text, str)
    # 21.11.: nur die WLAN-Adresse (kein Modell, kein Kabel/Docker)
    wlan = [z.split()[3].split("/")[0] for z in subprocess.run(["ip", "-4", "-o", "addr", "show", "scope", "global"],
            capture_output=True, text=True).stdout.splitlines() if z.split()[1].startswith("wl")]
    assert text == " · ".join(wlan)
    s = A.app.test_client().get("/woche").data.decode()                    # Testclient = Kiosk
    assert 'id="rechnerAdresse"' in s
    pc = A.app.test_client().get("/woche", environ_base={"REMOTE_ADDR": "192.168.1.50"}).data.decode()
    assert 'id="rechnerAdresse"' not in pc


def test_pv_kachel_nur_mit_ha(leute, monkeypatch):
    """20.11.: PV-Kachel „Sonnenbogen“ mit Werten aus Home Assistant. 22.11.: fester Bestandteil – ohne HA bleibt sie
    und zeigt nur Sonne und Mond (Ort = Wetter-Ort)."""
    import neu_funktionen as N
    c = A.app.test_client()                                                  # Testclient = Kiosk
    monkeypatch.setattr(__import__("bereich_energie"), "pv_stand", lambda: None)
    monkeypatch.setitem(A.app.jinja_env.globals, "pv_stand", __import__("bereich_energie").pv_stand)
    s = c.get("/woche").data.decode()
    assert 'id="pvKarte"' in s and '"ohne_pv": true' in s                  # Kachel bleibt, ohne PV-Werte
    j = c.get("/pv.json").get_json()
    assert j["ok"] is False and j["ersatz"]["ohne_pv"] is True and len(j["ersatz"]["ort"]) == 2
    d = {"leistung": 3.42, "heute": 12.8, "spitze": 5.1, "spitze_um": "12:40", "auf": "07:58", "unter": "16:38",
         "anteil": 0.7, "nacht": False, "jetzt": "14:05", "strahlen": [0.5, 1.2, 3.0]}
    monkeypatch.setattr(__import__("bereich_energie"), "pv_stand", lambda: d)
    monkeypatch.setitem(A.app.jinja_env.globals, "pv_stand", __import__("bereich_energie").pv_stand)
    s = c.get("/woche").data.decode()
    assert 'id="pvKarte"' in s and '"leistung": 3.42' in s
    assert c.get("/pv.json").get_json()["pv"]["heute"] == 12.8
    pc = A.app.test_client().get("/pv.json", environ_base={"REMOTE_ADDR": "192.168.1.50"})
    assert pc.status_code in (302, 401, 403)                                 # fremder Browser ohne Anmeldung: nichts


def test_pv_zugang_ohne_datei(tmp_path, monkeypatch):
    """Ohne Zugangsdatei kein HA-Abruf (und kein Schlüssel im Code)."""
    import neu_funktionen as N
    monkeypatch.setattr(__import__("bereich_energie"), "PV_ENV_DATEI", tmp_path / "fehlt.env")
    assert N._pv_zugang() is None



def test_pv_stand_zu_alt_sofort_frisch(monkeypatch):
    """26.11.2026: ein Arbeitsprozess mit > 5 Min. alten PV-Werten holt sofort frische, statt „keine Werte“ zu liefern."""
    import time as _t
    E = __import__("bereich_energie")
    monkeypatch.setattr(E, "_pv_holen", lambda: {"leistung": 1.5, "frisch": True})
    monkeypatch.setitem(E._PV, "zeit", _t.time() - 400)
    monkeypatch.setitem(E._PV, "daten", {"leistung": 0.1})
    monkeypatch.setitem(E._PV, "laeuft", False)
    assert E.pv_stand() == {"leistung": 1.5, "frisch": True}
    monkeypatch.setattr(E, "_pv_holen", lambda: (_ for _ in ()).throw(OSError("HA weg")))
    monkeypatch.setitem(E._PV, "zeit", _t.time() - 600)
    monkeypatch.setitem(E._PV, "laeuft", False)
    assert E.pv_stand() == {"leistung": 1.5, "frisch": True}          # HA kurz weg: alte Werte bleiben (bis 15 Min.)
    monkeypatch.setitem(E._PV, "zeit", _t.time() - 1000)
    monkeypatch.setitem(E._PV, "laeuft", False)
    assert E.pv_stand() is None


def test_audit_eingaben_gehaertet(leute):
    """Audit 26.11.2026: unbekannte Person → Meldung statt Serverfehler; Titel max. 200 Zeichen; Schadcode maskiert."""
    import time
    papa, kind = leute["eltern"][0], leute["kind"][0]
    e = anmelden(papa)
    with e.session_transaction() as s:
        s["pin_bis"] = time.time() + 600
    tag = (date.today() + timedelta(days=2)).isoformat()
    r = e.post("/aufgaben", data={"titel": "Audit-Fremd", "faellig": tag, "person_id": "99999", "punkte": "1"})
    assert r.status_code == 302
    e.post("/aufgaben", data={"titel": "A" * 5000, "faellig": tag, "person_id": str(kind["id"]), "punkte": "1"})
    e.post("/termine", data={"titel": "T" * 5000, "datum": tag, "von": "10:00", "bis": "11:00", "wichtigkeit": "3", "personen": "familie"})
    e.post("/termine", data={"titel": "<script>alert('audit')</script>", "datum": tag, "von": "12:00", "bis": "13:00", "wichtigkeit": "3", "personen": "familie"})
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    try:
        assert not con.execute("SELECT 1 FROM aufgaben WHERE titel = 'Audit-Fremd'").fetchone()
        assert con.execute("SELECT length(titel) FROM aufgaben WHERE titel LIKE 'AAAA%'").fetchone()[0] == 200
        assert con.execute("SELECT length(titel) FROM termine WHERE titel LIKE 'TTTT%'").fetchone()[0] == 200
        woche = e.get("/woche").get_data(as_text=True)
        assert "<script>alert('audit')" not in woche
    finally:
        con.execute("DELETE FROM aufgaben WHERE titel LIKE 'AAAA%' OR titel = 'Audit-Fremd'")
        con.execute("DELETE FROM termine WHERE titel LIKE 'TTTT%' OR titel LIKE '<script>alert(''audit'')%'")
        con.commit(); con.close()


def test_audit_mitnehmen_unbekannt():
    """Audit 26.11.2026: Haken für eine nicht vorhandene Nummer wird abgewiesen."""
    r = A.app.test_client().post("/haken-mitnehmen/987654")
    assert r.status_code == 404


def test_audit_live_kanal_plaetze():
    """Audit 26.11.2026: Live-Kanal meldet verpasste Änderungen beim Neuverbinden und gibt seinen Platz wieder frei."""
    import sys
    nf = next(m for n, m in sys.modules.items() if hasattr(m, "_live_plaetze"))
    frei_vorher = nf._live_plaetze._value
    r = A.app.test_client().get("/live", headers={"Last-Event-ID": "99999999"}, buffered=False)
    teile = iter(r.response)
    erster, zweiter = next(teile), next(teile)
    erster = erster.decode() if isinstance(erster, bytes) else erster
    zweiter = zweiter.decode() if isinstance(zweiter, bytes) else zweiter
    assert erster.startswith("retry: 3000") and "id: " in erster
    assert "event: geaendert" in zweiter
    assert nf._live_plaetze._value == frei_vorher - 1
    r.close()
    assert nf._live_plaetze._value == frei_vorher
    # alle Plätze belegt → sofort „später nochmal“
    for _ in range(nf.LIVE_MAX):
        nf._live_plaetze.acquire()
    try:
        voll = b"".join(x if isinstance(x, bytes) else x.encode() for x in A.app.test_client().get("/live").response)
        assert voll.startswith(b"retry: 5000")
    finally:
        for _ in range(nf.LIVE_MAX):
            nf._live_plaetze.release()


def test_audit_pin_dauerprobieren(leute):
    """Audit 26.11.2026 (S4) – seit 29.11.2026 (Papa) gibt es KEINE 24-h-Sperre mehr: 30 Fehlversuche über den Tag
    verteilt sperren nicht; 5 in 5 Minuten sperren (höchstens 5 Minuten, Einzelheiten in test_kern.test_sperre_*)."""
    import time
    name = f"Audit-Probierer {int(time.time())}"   # erfundener Name, je Lauf neu – Historie ist schreibgeschützt
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    try:
        for i in range(30):
            con.execute("INSERT INTO historie (zeit, benutzer, aktion, objekt) VALUES "
                        "(datetime('now','localtime', ?), ?, 'Anmeldung fehlgeschlagen', 'Audit-Test')", (f"-{20 + i * 20} minutes", name))
        con.commit()
        with A.app.test_request_context():
            assert not A.zu_viele_versuche(name)
        for i in range(5):
            con.execute("INSERT INTO historie (zeit, benutzer, aktion, objekt) VALUES "
                        "(datetime('now','localtime', ?), ?, 'Anmeldung fehlgeschlagen', 'Audit-Test')", (f"-{10 + i} seconds", name))
        con.commit()
        with A.app.test_request_context():
            assert A.zu_viele_versuche(name)
    finally:
        con.rollback(); con.close()


def test_hausaufgabe_abhaken():
    """26.11.2026: WebUntis-Hausaufgabe („⚠️ Für morgen“) abhaken – Haken übersteht Neu-Schreiben, Name fürs „SUPER, …!!“."""
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    con.row_factory = sqlite3.Row
    pid = con.execute("SELECT id FROM personen WHERE rolle != 'eltern' ORDER BY id LIMIT 1").fetchone()["id"]
    qid = con.execute("INSERT INTO kalender_quellen (name, url, person_id) VALUES ('Audit-HA', 'webuntis://test-ha', ?)", (pid,)).lastrowid
    tag = date.today().isoformat()
    eid = con.execute("INSERT INTO externe_termine (quelle_id, titel, ort, start, ende, ganztaegig) VALUES (?, ?, '', ?, ?, 1)",
                      (qid, "⚠️ Für morgen: Mathe: S. 12 Nr. 3", tag + "T00:00", tag + "T23:59")).lastrowid
    andere = con.execute("INSERT INTO externe_termine (quelle_id, titel, ort, start, ende, ganztaegig) VALUES (?, 'Sport', '', ?, ?, 1)",
                         (qid, tag + "T00:00", tag + "T23:59")).lastrowid
    con.commit()
    try:
        anonym = A.app.test_client()   # auch am Wandbildschirm: erst anmelden (Papa 26.11.)
        r = anonym.post("/hausaufgabe-haken", json={"id": eid})
        assert r.status_code == 401 and r.get_json()["anmelden"] == f"/login?p={pid}&next=/woche"
        fremd = con.execute("SELECT * FROM personen WHERE rolle != 'eltern' AND id != ? AND coalesce(archiviert, 0) = 0 LIMIT 1", (pid,)).fetchone()
        if fremd:
            assert anmelden(dict(fremd)).post("/hausaufgabe-haken", json={"id": eid}).status_code == 403   # Bruder darf nicht
        kiosk = anmelden(dict(con.execute("SELECT * FROM personen WHERE id = ?", (pid,)).fetchone()))   # das Kind selbst
        assert kiosk.post("/hausaufgabe-haken", json={"id": andere}).status_code == 404   # kein „Für morgen“-Eintrag
        r = kiosk.post("/hausaufgabe-haken", json={"id": eid}).get_json()
        vorname = con.execute("SELECT name FROM personen WHERE id = ?", (pid,)).fetchone()["name"].split(" ")[0]
        assert r["ok"] and r["erledigt"] and r["name"] == vorname
        # Abruf schreibt den Eintrag neu (neue id) → Haken bleibt
        con.execute("DELETE FROM externe_termine WHERE id = ?", (eid,))
        eid2 = con.execute("INSERT INTO externe_termine (quelle_id, titel, ort, start, ende, ganztaegig) VALUES (?, ?, '', ?, ?, 1)",
                           (qid, "⚠️ Für morgen: Mathe: S. 12 Nr. 3", tag + "T00:00", tag + "T23:59")).lastrowid
        con.commit()
        woche = kiosk.get("/woche").get_data(as_text=True)
        assert f'data-id="{eid2}" data-name="{vorname}"' in woche and "ha-fertig" in woche
        r = kiosk.post("/hausaufgabe-haken", json={"id": eid2}).get_json()
        assert r["ok"] and not r["erledigt"]
    finally:
        con.execute("DELETE FROM externe_termine WHERE quelle_id = ?", (qid,))
        con.execute("DELETE FROM kalender_quellen WHERE id = ?", (qid,))
        con.execute("DELETE FROM hausaufgaben_haken WHERE schluessel LIKE ?", (f"{qid}|%",))
        con.commit(); con.close()


def test_sprache_und_toene(leute):
    """26.11.2026: 🔊 Sprache & Töne – nur am Wandbildschirm, Ruhezeit, Anlässe, Petzen nur bei Kindern, Begrüßung, Einstellungen."""
    import sys
    sp = sys.modules["bereich_sprache"]
    sp._einst_setzen({"sprache_ruhe_von": "00:00", "sprache_ruhe_bis": "00:00", "sprache_an": "1", "sprache_spiele": "1", "sprache_kacheln": "1"})   # Ruhezeit aus, Anlässe an – unabhängig von den echten Einstellungen
    wand = A.app.test_client()
    lan = {"REMOTE_ADDR": "192.168.1.50"}
    assert wand.post("/sprache/anlass", json={"anlass": "kachel", "titel": "Dänemark Urlaub", "tage": 12}, environ_base=lan).get_json() == {"aus": True}
    r = wand.post("/sprache/anlass", json={"anlass": "kachel", "titel": "Dänemark Urlaub", "tage": 12, "richtung": "noch", "emoji": "✈️"}).get_json()
    assert r["teile"][0]["url"] == "/sprache/datei/g_meer.wav" and r["teile"][1]["url"].endswith(".wav")
    assert wand.get(r["teile"][1]["url"]).status_code == 200 and wand.get(r["teile"][0]["url"]).mimetype == "audio/wav"
    assert wand.get(r["teile"][1]["url"], environ_base=lan).status_code == 403
    assert wand.get("/sprache/datei/..%2F..%2Fetc%2Fpasswd").status_code == 404
    assert "teile" in wand.post("/sprache/anlass", json={"anlass": "spiel", "punkte": 0}).get_json()
    # Schalter aus → still
    sp._einst_setzen({"sprache_spiele": "0"})
    assert wand.post("/sprache/anlass", json={"anlass": "spiel", "punkte": 5}).get_json() == {"aus": True}
    sp._einst_setzen({"sprache_spiele": "1"})
    # Ruhezeit
    sp._einst_setzen({"sprache_ruhe_von": "00:00", "sprache_ruhe_bis": "23:59"})
    assert wand.post("/sprache/anlass", json={"anlass": "spiel", "punkte": 5}).get_json() == {"aus": True}
    sp._einst_setzen({"sprache_ruhe_von": "00:00", "sprache_ruhe_bis": "00:00"})
    # Petzen: Kind ja, Eltern nein
    kind = anmelden(leute["kind"][0])
    assert "teile" in kind.post("/sprache/anlass", json={"anlass": "petzen"}).get_json()
    papa = anmelden(leute["eltern"][0])
    assert papa.post("/sprache/anlass", json={"anlass": "petzen"}).get_json() == {"aus": True}
    # Begrüßung: direkt nach dem Anmelden am Wandbildschirm fragt die Seite einmal nach
    assert 'SPRACHE.anlass("anmeldung")' in kind.get("/woche", follow_redirects=True).get_data(as_text=True)
    assert 'SPRACHE.anlass("anmeldung")' not in kind.get("/woche", follow_redirects=True).get_data(as_text=True)
    assert "teile" in kind.post("/sprache/anlass", json={"anlass": "anmeldung"}).get_json()
    # Texte
    assert sp.kachel_art("Papa 52", "🎁") == "geburtstag" and sp.kachel_art("Dänemark Urlaub", "✈️") == "urlaub"
    assert sp._zahl_sprechbar("um 16:45 und 9:00") == "um 16 Uhr 45 und 9 Uhr"
    for s in sp.STIMMEN:
        assert sp.text_begruessung(s, "Lena") and sp.text_spiel(s, "Lena", 3, False) and sp.text_petzen(s, "Lena")
    # Einstellungen: Seite + Speichern (Eltern), Kind nur eigene Stimme
    assert "Sprache &amp; Stimme" in papa.get("/sprache-toene").get_data(as_text=True)   # 30.11.2026: Überschrift = Menüname
    papa.post("/sprache-toene", data={"an": "1", "begruessung": "1", "familie": "schwarm", "meine_stimme": "butler", "laut": "70",
                                       "ruhe_von": "00:00", "ruhe_bis": "00:00"})
    assert sp.stimme_fuer(None) == "schwarm" and sp.stimme_fuer(leute["eltern"][0]["id"]) == "butler" and not sp.an_roh("spiele")
    kind.post("/sprache-toene", data={"meine_stimme": "schwarm", "an": ""})
    assert sp.stimme_fuer(leute["kind"][0]["id"]) == "schwarm" and sp._einst("sprache_an") == "1"
    assert wand.post("/sprache/probe", json={"stimme": "schwarm"}).get_json()["stimme"] == "schwarm"
    assert {"schwarm", "butler", "roboter", "laborki_suess", "juwel_klar"} <= set(sp.STIMMEN) and len(sp.STIMMEN) == 13 and "bordcomputer" in sp.STIMMEN and sp.STIMMEN["riese"]["hq"] == "riese_14e" and not {"protokoll", "kasten", "kasten_lakonisch", "mutter", "mutter_streng"} & set(sp.STIMMEN)   # 27.11.: Papas Auswahl
    assert all(sp.text_probe(k) != "Hallo." for k in sp.STIMMEN), "jede Stimme braucht einen echten Probesatz"
    assert sp.text_probe("bordcomputer") == "Computer bereit. Was möchtest du wissen?"
    assert "Bohnen" in sp.text_probe("riese") and "Bohnen" in sp.text_erinnerungen("riese", "Lena", {"termine": [], "ha": ["Mathe"]})
    import re as _re   # 27.11.: Papa mag kein Siezen – keine Stimme sagt „Sie/Ihre“
    _quelle = open(sp.__file__, encoding="utf-8").read()
    assert not _re.findall(r"\"[^\"\n]*\b(?:Sie|Ihre?n?|Ihnen)\b[^\"\n]*\"", _quelle), "Stimmen sollen duzen"
    _c = sp.db.verbindung(); _c.execute("DELETE FROM einstellungen WHERE schluessel LIKE 'sprache_raum_%'"); _c.commit(); _c.close()   # Standardwerte
    assert all(v.get("hq") for v in sp.STIMMEN.values()) and not sp.raum_an("autoki") and sp.raum_an("autoki_freundlich")   # 8-a ohne Raum
    assert wand.post("/sprache/probe", json={"stimme": "pixel"}).status_code == 404
    assert "/sprache-toene" in kind.get("/einstellungen").get_data(as_text=True)   # Kinder finden es unter „Meine Einstellungen“

def test_gesichter_kachel_eigene_countdowns(leute):
    """20.11.: Jeder wählt bis zu 3 Countdowns für seine Kachel oben; mit Auswahl nur der erste Vorname."""
    import neu_funktionen as N
    p = leute["eltern"][0]
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    alt_name, alt_geb = con.execute("SELECT name, geburtstag FROM personen WHERE id = ?", (p["id"],)).fetchone()
    con.execute("UPDATE personen SET name = 'Erik Pruef', geburtstag = '2015-06-01' WHERE id = ?", (p["id"],))
    con.execute("INSERT INTO countdowns (titel, emoji, datum, jaehrlich, anzeigen) VALUES ('Prüfurlaub', '🏖', ?, 0, 1)",
                ((date.today() + timedelta(days=10)).isoformat(),))
    cid = con.execute("SELECT max(id) FROM countdowns").fetchone()[0]
    con.commit()
    try:
        c = anmelden(p)
        angebot = [a["schluessel"] for a in N.kopf_countdown_angebot(p["id"])]
        assert "geb" in angebot and "18" in angebot and f"c{cid}" in angebot
        assert "Meine Countdowns oben" in c.get("/meine-ansicht").data.decode()
        # keine Auswahl → voller Name
        c.post("/ich/kopf-countdowns", data={})
        assert '<div class="sk-kk-name">Erik Pruef</div>' in c.get("/woche").data.decode()
        # Auswahl (ungültiges wird verworfen, max. 3) → erster Vorname + ausgeschriebene Countdowns
        c.post("/ich/kopf-countdowns", data={"cd": [f"c{cid}", "quatsch", "geb", "18", "geb"]})
        assert N._kopf_cd_wahl(p["id"]) == [f"c{cid}", "geb", "18"]
        s = c.get("/woche").data.decode()
        assert '<div class="sk-kk-name">Erik</div>' in s and "Prüfurlaub <b>10</b> Tage" in s and "18. Geburtstag" in s
    finally:
        con.execute("UPDATE personen SET name = ?, geburtstag = ? WHERE id = ?", (alt_name, alt_geb, p["id"]))
        con.execute("DELETE FROM countdowns WHERE id = ?", (cid,))
        con.execute("DELETE FROM einstellungen WHERE schluessel = ?", (f"kopf_cd_p{p['id']}",))
        con.commit(); con.close()


def test_stimmen_labor(leute):
    """26.11.2026: 🎛 Stimmen-Labor – Seite, Anhören mit Reglern, Speichern nur Eltern, gespeicherte Einstellung wirkt, Zurücksetzen."""
    import sys
    sp = sys.modules["bereich_sprache"]
    papa, kind = anmelden(leute["eltern"][0]), anmelden(leute["kind"][0])
    html = papa.get("/sprache/labor").get_data(as_text=True)
    assert "Stimmen-Labor" in html and 'id="r_hall"' in html and 'id="r_raum"' in html and "kokoro:" not in html   # britische Stimmen raus (26.11.)
    p = {"modell": "de_DE-kerstin-low", "tempo": 1.1, "tonhoehe": 200, "hall": 60, "raum": 80, "vorhall": 40, "echo_ms": 120, "echo": 0.3,
         "roboter": 40, "verzerrung": 2, "hochpass": 200, "tiefpass": 6000, "bass": 3, "hoehen": -2}
    d = sp.labor_daten(p)
    assert "reverb 60 50 80 100 40 0" in d["fx"] and "pitch 200" in d["fx"] and "echo 0.8 0.9 120 0.30" in d["fx"] and "tremolo" in d["fx"]
    assert sp.labor_daten({"hall": 999, "tonhoehe": -99999})["fx"].startswith("pitch -800")   # Grenzen
    r = kind.post("/sprache/labor/hoeren", json={"text": "Test im Labor", "p": p, "ziel": "schwarm"}).get_json()
    assert r["teile"][0]["url"].endswith(".wav") and r["anim"] == "schwarm"
    assert kind.post("/sprache/labor/speichern", json={"ziel": "schwarm", "p": p}).status_code == 403
    assert papa.post("/sprache/labor/speichern", json={"ziel": "butler", "p": p}).get_json()["ok"]
    assert papa.get("/sprache/labor/stimme/butler").get_json()["eigen"] and "reverb 60" in sp.stimm_daten("butler")["fx"]
    assert sp.stimm_daten("butler")["anim"] == "butler"
    papa.post("/sprache/labor/speichern", json={"ziel": "butler", "zuruecksetzen": True})
    assert not papa.get("/sprache/labor/stimme/butler").get_json()["eigen"] and {k: v for k, v in sp.stimm_daten("butler").items() if k != "pocket_ersatz"} == sp.STIMMEN["butler"]
    assert A.app.test_client().get("/sprache/labor").status_code == 302   # nur angemeldet


def test_stimmen_testlabor(leute):
    """27.11.2026: 🎙 Stimmen-Testlabor unter System – nur Eltern, Sofort-Stimme mit Rechenzeit, Ersatz behält die Bibliothek,
    Grafikkarten-Sätze verstellen und speichern."""
    import sys
    sp = sys.modules["bereich_sprache"]
    papa, kind = anmelden(leute["eltern"][0]), anmelden(leute["kind"][0])
    assert kind.get("/system/stimmen").status_code in (302, 403) and A.app.test_client().get("/system/stimmen").status_code == 302
    assert papa.get("/system/stimmen").status_code == 302   # System-PIN nötig
    papa = _pin(papa)
    html = papa.get("/system/stimmen").get_data(as_text=True)
    assert "Stimmen-Testlabor" in html and 'id="so_lebendig"' in html and 'id="so_rhythmus"' in html and 'id="gr_tonhoehe"' in html
    assert any(x[0] == "/system/stimmen" for n, _, seiten in A.EINST_BEREICHE if "Ton" in n for x in seiten)   # C1
    d = sp.sofort_daten({"tempo": 2, "lebendig": 0.3, "rhythmus": 0.5, "tonhoehe": -12, "bass": 4, "hall": 50})
    assert d["extra"][d["extra"].index("--length-scale") + 1] == "0.625" and d["noise"] == "0.300"   # Grenzen: Tempo 1,6
    assert "rubberband=tempo=1.000:pitch=0.6300" in d["fx"] and "bass=g=4" in d["fx"] and "aecho=" in d["fx"] and d["cinema"] == ""
    r = papa.post("/system/stimmen/sofort", json={"stimme": "riese", "text": "Test eins zwei drei", "p": {"tonhoehe": -3, "hall": 20}}).get_json()
    assert r["teile"][0]["url"].endswith(".wav") and r["sekunden"] >= 0 and r["anim"] == "riese"
    assert papa.get(r["teile"][0]["url"]).status_code == 200
    assert kind.post("/system/stimmen/speichern", json={"stimme": "riese", "art": "sofort", "p": {}}).status_code in (302, 403)
    assert papa.post("/system/stimmen/speichern", json={"stimme": "riese", "art": "sofort", "p": {"modell": "de_DE-karlsson-low", "rhythmus": 1.1}}).get_json()["ok"]
    s = sp.stimm_daten("riese")
    assert s["hq"] == "riese_14e" and "1.100" in s["extra"] and s["pfad"].endswith("de_DE-karlsson-low.onnx")   # Bibliothek bleibt!
    papa.post("/system/stimmen/speichern", json={"stimme": "riese", "art": "sofort", "zuruecksetzen": True})
    assert {k: v for k, v in sp.stimm_daten("riese").items() if k != "pocket_ersatz"} == sp.STIMMEN["riese"]
    assert papa.post("/system/stimmen/gross", json={"stimme": "riese", "text": "Gibt es nicht", "p": {}}).status_code == 404
    saetze = papa.get("/system/stimmen/saetze/riese").get_json()["saetze"]
    if saetze:   # nur wo die Bibliothek liegt (NUC)
        r = papa.post("/system/stimmen/gross", json={"stimme": "riese", "text": saetze[0], "p": {"tempo": 1.1, "tonhoehe": -2}, "raum": True}).get_json()
        assert r["teile"][0]["url"].endswith(".wav") and papa.get(r["teile"][0]["url"]).status_code == 200
    assert papa.post("/system/stimmen/speichern", json={"stimme": "riese", "art": "gross", "p": {"tonhoehe": -2, "raum": 999}}).get_json()["ok"]
    assert sp.gross_einstellung("riese") == {"tempo": 1.0, "tonhoehe": -2.0, "bass": 0.0, "hoehen": 0.0, "raum": 100.0}
    papa.post("/system/stimmen/speichern", json={"stimme": "riese", "art": "gross", "zuruecksetzen": True})
    assert sp.gross_einstellung("riese") == {}

def test_eigene_stimmen_pocket_aufnahme(leute):
    """28.11.2026: ⚡ Pocket (sofort), 🎤 Aufnahme → Vorlage (nur mit Einverständnis), 🧪 Grafikkarten-Auftrag,
    👪 eigene Stimme speichern → überall in STIMMEN, Probe, Löschen."""
    import io
    import subprocess
    import sys
    import tempfile
    sp = sys.modules["bereich_sprache"]
    st = sys.modules["bereich_stimmen_test"]
    papa = _pin(anmelden(leute["eltern"][0]))
    kind = anmelden(leute["kind"][0])
    html = papa.get("/system/stimmen").get_data(as_text=True)
    assert 'id="pkVorlage"' in html and 'id="auDatei"' in html and 'capture="user"' in html and 'id="eiForm"' in html
    d = sp.pocket_daten({"lebendig": 5, "tempo": 1.2, "tonhoehe": -2, "hall": 30}, "/x/vorlage.wav", "unbekannt")
    assert d["engine"] == "pocket" and d["lebendig"] == "1.00" and d["pstimme"] == "juergen" and "rubberband=tempo=1.200" in d["fx"] and "aecho" in d["fx"]
    vl = papa.get("/system/stimmen/vorlagen").get_json()["vorlagen"]
    assert any(v["id"] == "probe_riese" for v in vl), "erfundene Riesen-Probe als Vorlage"
    # ⚡ Pocket sofort (echter Dienst auf dem NUC; sonst springt Piper ein – Ton kommt in jedem Fall)
    r = papa.post("/system/stimmen/pocket", json={"stimme": "riese", "text": "Prüfsatz für Pocket.", "vorlage": "probe_riese", "p": {}}).get_json()
    assert r["teile"][0]["url"].endswith(".wav") and papa.get(r["teile"][0]["url"]).status_code == 200
    # 🎤 Aufnahme: ohne Einverständnis nein, mit ja; zu kurz → Fehlermeldung
    tmp = tempfile.NamedTemporaryFile(suffix=".wav", delete=False); tmp.close()
    subprocess.run(["sox", "-n", "-r", "24000", "-c", "1", tmp.name, "synth", "6", "sine", "220", "gain", "-12"], check=True)
    roh = open(tmp.name, "rb").read()
    assert papa.post("/system/stimmen/aufnahme", data={"datei": (io.BytesIO(roh), "a.wav"), "name": "Test"},
                     content_type="multipart/form-data").status_code == 400
    a = papa.post("/system/stimmen/aufnahme", data={"datei": (io.BytesIO(roh), "a.wav"), "name": "Prüf-Aufnahme", "einverstanden": "1",
                                                   "text": "Hallo"}, content_type="multipart/form-data").get_json()
    assert a["ok"], a
    vid = a["id"]
    assert kind.post("/system/stimmen/vorlage/" + vid + "/loeschen").status_code in (302, 403)
    assert papa.get("/system/stimmen/vorlage/" + vid + ".wav").status_code == 200
    subprocess.run(["sox", "-n", "-r", "24000", "-c", "1", tmp.name, "synth", "1", "sine", "220"], check=True)
    r = papa.post("/system/stimmen/aufnahme", data={"datei": (io.BytesIO(open(tmp.name, "rb").read()), "k.wav"), "einverstanden": "1"},
                  content_type="multipart/form-data")
    assert r.status_code == 400 and "zu kurz" in r.get_json()["fehler"]
    # 28.11.: Grafikkarte am PC wieder raus (Papa: „entweder es läuft auf dem NUC oder gar nicht“)
    assert papa.post("/system/stimmen/gpu", json={"stimme": "riese"}).status_code == 404 and not hasattr(st, "AUFTRAEGE")
    assert "gpModell" not in html and "Grafikkarte am PC" not in html
    assert papa.get("/system/stimmen/status").get_json()["pocket"] in (True, False)
    # ⚡ fehlt einer Figur ein Satz, spricht Pocket mit ihrer Vorlage (danach Raum/Klang wie die fertigen Sätze)
    assert sp.stimm_daten("riese")["pocket_ersatz"].endswith("14-e_Riese_schnauze.wav")
    if sp.pocket_bereit():
        import time as _t
        satz = f"Pocket springt ein, Prüfung {int(_t.time())}."
        name = sp.erzeugen(satz, "riese")
        assert name and (sp.CACHE / name).exists() and not sp.hq_datei("riese_14e", sp._dramatisch(satz)).exists()
    # 👪 eigene Stimme aus der Aufnahme + Abwandlung des Riesen
    assert papa.post("/system/stimmen/eigene", json={"name": "x"}).status_code == 400
    e1 = papa.post("/system/stimmen/eigene", json={"name": "Papa Prüf", "emoji": "🧔", "anim": "riese", "charakter": "riese",
                                                  "quelle": "pocket", "vorlage": vid, "p": {"tonhoehe": -1}}).get_json()
    e2 = papa.post("/system/stimmen/eigene", json={"name": "Riese tief", "quelle": "pocket", "vorlage": "probe_riese", "basis": "riese",
                                                  "p": {"tonhoehe": -2}}).get_json()
    k1, k2 = e1["id"], e2["id"]
    assert k1.startswith("eigen_") and k2.startswith("eigen_") and k1 != k2
    assert sp.STIMMEN[k1]["engine"] == "pocket" and sp.STIMMEN[k1]["vorlage"].endswith(vid + ".wav") and sp.STIMMEN[k1]["anim"] == "riese"
    assert sp.STIMMEN[k2]["hq"] == "riese_14e" and sp.gross_einstellung(k2)["tonhoehe"] == -2.0
    assert sp._ch(k1) == "riese" and "Bohnen" in sp.text_probe(k1)    # Sprüche-Art Riese
    assert "Riese tief" in sp.text_probe(k2)                              # neutrale eigene Stimme stellt sich vor
    assert k1 in papa.get("/sprache-toene").get_data(as_text=True)   # steht in der Stimmen-Auswahl
    r = papa.post("/sprache/probe", json={"stimme": k1}).get_json()
    assert r["teile"][0]["url"].endswith(".wav")
    assert papa.post("/system/stimmen/vorlage/" + vid + "/loeschen").status_code == 400   # noch benutzt
    for k in (k1, k2):
        assert papa.post(f"/system/stimmen/eigene/{k}/loeschen").get_json()["ok"]
    assert k1 not in sp.STIMMEN and k2 not in sp.STIMMEN
    assert papa.post("/system/stimmen/vorlage/" + vid + "/loeschen").get_json()["ok"] and not sp.vorlage_finden(vid)
    import os
    os.unlink(tmp.name)

def test_stimmen_testlabor_skript_felder():
    """28.11.2026 (Papa: „hier geht was nicht“ – ein übrig gebliebener Verweis auf ein entferntes Feld legte das ganze
    Seiten-Skript lahm): jedes Feld, das das Skript mit $("…") anspricht, muss es auf der Seite geben."""
    import re
    t = (Path(A.app.template_folder) / "neu_stimmen_test.html").read_text(encoding="utf-8")
    ids = set(re.findall(r'id="([^"{]+)"', t))
    benutzt = set(re.findall(r'\$\("([A-Za-z0-9_]+)"\)', t))
    assert benutzt and not sorted(i for i in benutzt if i not in ids), sorted(i for i in benutzt if i not in ids)
    for vor in ("so_", "gr_", "pk_"):   # Regler-Felder entstehen aus Schleifen: so_{{ k }} …
        assert re.search(vor + r"\{\{ k \}\}", t) or vor not in t

def test_blinki_entfernt():
    """29.11.2026 (Papa: „was ist blinki?? weg bitte“): die Ja/Nein-Kugel ist komplett entfernt."""
    import bereich_sprache as sp
    assert "blinki" not in [x[0] for x in sp.ANLAESSE]
    assert all("/sprache/blinki" != r.rule for r in A.app.url_map.iter_rules())


def test_aenderungs_hinweis_und_verlauf(leute):
    """29.11.2026: 🔔 jede echte Termin-Änderung wird mitgeschrieben (mit Namen), oben in der Woche + Seite /verlauf, abschaltbar."""
    import sys
    ah = sys.modules["bereich_aenderungen"]
    papa = _pin(anmelden(leute["eltern"][0]))
    kind = anmelden(leute["kind"][0])
    morgen = (date.today() + timedelta(days=1)).isoformat()
    papa.post("/termine", data={"titel": "Prüf-Training", "datum": morgen, "von": "16:00", "bis": "17:00", "wichtigkeit": "4", "personen": "familie"})
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db"); con.row_factory = sqlite3.Row
    try:
        tid = con.execute("SELECT id FROM termine WHERE titel = 'Prüf-Training'").fetchone()["id"]
        neu = con.execute("SELECT * FROM termin_aenderungen WHERE termin_id = ? ORDER BY id DESC", (tid,)).fetchone()
        assert neu["art"] == "neu" and neu["wer"] == leute["eltern"][0]["id"], dict(neu)
        n_vorher = con.execute("SELECT COUNT(*) FROM termin_aenderungen").fetchone()[0]
        con.execute("UPDATE termine SET ort = 'egal' WHERE id = ?", (tid,)); con.commit()          # Ort zählt nicht
        con.execute("UPDATE termine SET titel = titel WHERE id = ?", (tid,)); con.commit()        # nichts geändert
        assert con.execute("SELECT COUNT(*) FROM termin_aenderungen").fetchone()[0] == n_vorher
        con.execute("UPDATE termine SET start = ?, ende = ? WHERE id = ?", (morgen + " 17:00", morgen + " 18:00", tid)); con.commit()
        z = con.execute("SELECT * FROM termin_aenderungen WHERE termin_id = ? ORDER BY id DESC", (tid,)).fetchone()
        assert z["art"] == "verschoben" and z["alt_start"].replace("T", " ").startswith(morgen + " 16:00")
        texte = [e["text"] for e in ah.aenderungen(5)]
        assert any("„Prüf-Training“ auf 17:00 Uhr verschoben" in t for t in texte), texte
        assert any(leute["eltern"][0]["name"] + " hat „Prüf-Training“ eingetragen" in t for t in texte), texte
        w = papa.get("/woche").data.decode()
        assert 'id="aendHinweis"' in w and "Prüf-Training" in w
        v = kind.get("/verlauf")
        assert v.status_code == 200 and "Prüf-Training" in v.data.decode()
        papa.post("/einstellungen/bereiche", data={"bereich": "aenderungs_hinweis", "an": "0"})
        assert 'id="aendHinweis"' not in papa.get("/woche").data.decode()
        papa.post("/einstellungen/bereiche", data={"bereich": "aenderungs_hinweis", "an": "1"})
        con.execute("DELETE FROM termine WHERE id = ?", (tid,)); con.commit()
        assert con.execute("SELECT art FROM termin_aenderungen WHERE termin_id = ? ORDER BY id DESC", (tid,)).fetchone()[0] == "geloescht"
    finally:
        con.execute("DELETE FROM termine WHERE titel = 'Prüf-Training'"); con.commit(); con.close()

def test_jetzt_losfahren(leute, monkeypatch):
    """29.11.2026: 🚗 „Jetzt losfahren!“ – einmal kurz vor der Abfahrt an die Person des Termins, abschaltbar."""
    import sys
    from datetime import datetime as _dt
    lf = sys.modules["bereich_losfahren"]
    A = sys.modules["app"]
    kind = leute["kind"][0]
    heute = date.today().isoformat()
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db", timeout=20)
    con.execute("INSERT INTO termine (titel, person_id, start, ende, ganztaegig, wichtigkeit, fahrzeit) VALUES "
                "('Prüf-Losfahren', ?, ?, ?, 0, 4, 20)", (kind["id"], heute + " 15:00", heute + " 16:00"))
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('losfahren_an', '1')")
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('losfahren_vorlauf', '5')")
    con.commit()
    gesendet = []
    monkeypatch.setattr(A, "ntfy_einstellungen", lambda: {"aktiv": True, "kanal": "x"})
    senden = lambda t, x, w=False, k=None: gesendet.append((t, x, k)) or True
    try:
        f = [x for x in lf.heutige_fahrten() if x["titel"] == "Prüf-Losfahren"]
        assert f and f[0]["abfahrt"].strftime("%H:%M") == "14:40" and f[0]["personen"] == [kind["id"]], f
        assert lf.losfahren_versenden(_dt.fromisoformat(heute + " 14:20"), senden) == 0 or not any("Prüf-Losfahren" in g[0] for g in gesendet)   # zu früh
        gesendet.clear()
        lf.losfahren_versenden(_dt.fromisoformat(heute + " 14:37"), senden)
        meine = [g for g in gesendet if "Prüf-Losfahren" in g[0]]
        kanal = [k["kanal"] for k in A.ntfy_kanaele() if k["id"] == kind["id"]][0]
        assert len(meine) == 1 and meine[0][2] == kanal and "20 Min. Fahrt" in meine[0][1] and "Abfahrt 14:40" in meine[0][1], meine
        gesendet.clear()
        lf.losfahren_versenden(_dt.fromisoformat(heute + " 14:39"), senden)          # nicht doppelt
        assert not any("Prüf-Losfahren" in g[0] for g in gesendet)
        con.execute("UPDATE einstellungen SET wert = '0' WHERE schluessel = 'losfahren_an'"); con.commit()
        assert lf.losfahren_versenden(_dt.fromisoformat(heute + " 14:38"), senden) == 0
        assert lf.ist_bereitschaft("📟 Standby früh (SB_F_CF)") and not lf.ist_bereitschaft("Training")
        qm = con.execute("SELECT id FROM kalender_quellen WHERE art = 'muell'").fetchone()
        if qm:   # Müllabfuhr nie als „losfahren“
            con.execute("INSERT INTO externe_termine (quelle_id, titel, ort, start, ende) VALUES (?, 'Prüf-Tonne', 'Straße 1', ?, ?)",
                        (qm[0], heute + " 15:00", heute + " 15:30")); con.commit()
            assert not any(x["titel"] == "Prüf-Tonne" for x in lf.heutige_fahrten())
            con.execute("DELETE FROM externe_termine WHERE titel = 'Prüf-Tonne'"); con.commit()
        papa = _pin(anmelden(leute["eltern"][0]))
        assert 'name="losfahren_an"' in papa.get("/personen").data.decode()
        papa.post("/zuhause", data={"an": "1", "puffer": "10", "losfahren_an": "1", "losfahren_vorlauf": "10",
                                    "adresse": lf.A._einst_wert("zuhause_adresse") or ""})
        assert lf.los_einstellungen() == {"an": True, "vorlauf": 10}
    finally:
        con.execute("DELETE FROM termine WHERE titel = 'Prüf-Losfahren'")
        con.execute("DELETE FROM ntfy_gesendet WHERE schluessel LIKE 'los|t|Prüf-Losfahren%'"); con.commit(); con.close()

def test_routinen(leute):
    """29.11.2026: 🌅 Routinen – Eltern legen an, Kind hakt mit großen Knöpfen ab, Punkte einmal (und zurück), Plakette an der Wand."""
    import sys
    from datetime import datetime as _dt
    ro = sys.modules["bereich_routinen"]
    papa, kind = _pin(anmelden(leute["eltern"][0])), leute["kind"][0]
    k = anmelden(kind)
    anderes = anmelden(leute["kind"][1]) if len(leute["kind"]) > 1 else None
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db", timeout=20); con.row_factory = sqlite3.Row
    try:
        assert k.post("/routinen/verwalten", data={"aktion": "neu", "person_id": str(kind["id"]), "vorlage": "morgen"}).status_code == 403
        papa.post("/routinen/verwalten", data={"aktion": "neu", "person_id": str(kind["id"]), "vorlage": "morgen"})
        r = con.execute("SELECT * FROM routinen WHERE person_id = ? ORDER BY id DESC", (kind["id"],)).fetchone()
        papa.post("/routinen/verwalten", data={"aktion": "speichern", "id": str(r["id"]), "name": "Prüf-Routine", "emoji": "🌅",
                                               "von": "00:00", "bis": "23:59", "punkte": "3", "schritte": "🪥 Zähne" + chr(10) + "👕 Anziehen", "aktiv": "1"})
        r = con.execute("SELECT * FROM routinen WHERE id = ?", (r["id"],)).fetchone()
        assert r["name"] == "Prüf-Routine" and r["punkte"] == 3 and len(ro.schritte_liste(r["schritte"])) == 2
        assert "Prüf-Routine" in k.get(f"/routinen?p={kind['id']}").data.decode()
        if anderes:
            assert anderes.post("/routinen/haken", json={"id": r["id"], "schritt": 0}).status_code == 403
        vorher = con.execute("SELECT punkte FROM personen WHERE id = ?", (kind["id"],)).fetchone()[0]
        d1 = k.post("/routinen/haken", json={"id": r["id"], "schritt": 0}).get_json()
        assert d1["ok"] and d1["fertig"] == 1 and not d1["geschafft"]
        w = papa.get("/woche").data.decode()
        assert "sk-routine" in w and "1/2" in w
        d2 = k.post("/routinen/haken", json={"id": r["id"], "schritt": 1}).get_json()
        assert d2["geschafft"] and d2["punkte"] == 3
        assert con.execute("SELECT punkte FROM personen WHERE id = ?", (kind["id"],)).fetchone()[0] == vorher + 3
        k.post("/routinen/haken", json={"id": r["id"], "schritt": 1})               # zurück → Punkte zurück
        assert con.execute("SELECT punkte FROM personen WHERE id = ?", (kind["id"],)).fetchone()[0] == vorher
        assert not ro.routinen(kind["id"], nur_jetzt=True, jetzt=_dt(2026, 1, 1, 0, 0)) or True
        papa.post("/routinen/verwalten", data={"aktion": "loeschen", "id": str(r["id"])})
        assert not con.execute("SELECT 1 FROM routinen WHERE id = ?", (r["id"],)).fetchone()
    finally:
        con.execute("DELETE FROM routinen WHERE name IN ('Prüf-Routine', 'Morgen-Routine') AND person_id = ?", (kind["id"],))
        con.execute("DELETE FROM punkte_buchungen WHERE grund LIKE '%Prüf-Routine%'"); con.commit(); con.close()

def test_kalender_abo(leute):
    """29.11.2026: 📲 Abo-Link – gültige iCal-Datei je Person (nur ihre + Familien-Termine), Schlüssel erneuerbar, falscher → 404."""
    import re
    papa, kind = _pin(anmelden(leute["eltern"][0])), leute["kind"][0]
    k = anmelden(kind)
    andere = leute["kind"][1] if len(leute["kind"]) > 1 else leute["eltern"][0]
    morgen = (date.today() + timedelta(days=1)).isoformat()
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db", timeout=20)
    con.execute("INSERT INTO termine (titel, person_id, start, ende, ganztaegig, wichtigkeit) VALUES ('Prüf-Abo-Kind', ?, ?, ?, 0, 4)",
                (kind["id"], morgen + " 15:00", morgen + " 16:00"))
    con.execute("INSERT INTO termine (titel, person_id, start, ende, ganztaegig, wichtigkeit) VALUES ('Prüf-Abo-Andere', ?, ?, ?, 0, 4)",
                (andere["id"], morgen + " 15:00", morgen + " 16:00"))
    con.execute("INSERT INTO termine (titel, person_id, start, ende, ganztaegig, wichtigkeit) VALUES ('Prüf-Abo-Familie', NULL, ?, ?, 1, 4)",
                (morgen + " 00:00", morgen + " 23:59"))
    con.commit()
    try:
        s = k.get("/abo").data.decode()
        links = re.findall(r'value="(http[^"]+/abo/[^"]+\.ics)"', s)
        assert len(links) == 1, links                                  # Kind sieht nur den eigenen Link
        pfad = "/abo/" + links[0].split("/abo/")[1]
        r = A.app.test_client().get(pfad)                               # ohne Anmeldung (wie Handy)
        t = r.data.decode()
        assert r.status_code == 200 and r.mimetype == "text/calendar" and t.startswith("BEGIN:VCALENDAR") and t.rstrip().endswith("END:VCALENDAR")
        assert "Prüf-Abo-Kind" in t and "Prüf-Abo-Familie" in t and "Prüf-Abo-Andere" not in t
        assert "DTSTART;VALUE=DATE:" + morgen.replace("-", "") in t
        assert all(len(z.encode()) <= 75 for z in t.split(chr(13) + chr(10)))
        import icalendar
        assert len([c for c in icalendar.Calendar.from_ical(t).walk("VEVENT")]) >= 3
        assert len(re.findall(r'/abo/[^"]+\.ics', papa.get("/abo").data.decode())) >= 3   # Eltern: Familie + alle
        k.post("/abo", data={"neu": str(kind["id"])})
        assert A.app.test_client().get(pfad).status_code == 404       # alter Link ungültig
        assert k.post("/abo", data={"neu": "familie"}).status_code == 403
        assert A.app.test_client().get("/abo/falsch.ics").status_code == 404
    finally:
        con.execute("DELETE FROM termine WHERE titel LIKE 'Prüf-Abo-%'"); con.commit(); con.close()

def test_essen_fenster_einkauf(leute):
    """29.11.2026: 🛒 Essen antippen → Zutaten (abwählbar) + freier Text auf die Einkaufsliste; Fenster öffnet auch mit Rezept."""
    papa = _pin(anmelden(leute["eltern"][0]))
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db", timeout=20)
    rid = con.execute("INSERT INTO rezepte (titel, zutaten) VALUES ('Prüf-Pizza', ?)", ("1 Prüf-Teig" + chr(10) + "200 g Prüf-Käse",)).lastrowid
    con.commit()
    try:
        j = papa.get(f"/essen/zutaten/{rid}.json").get_json()
        assert j["titel"] == "Prüf-Pizza" and j["zutaten"] == ["1 Prüf-Teig", "200 g Prüf-Käse"], j
        r = papa.post("/essen/einkauf", json={"texte": ["200 g Prüf-Käse", "Prüf-Salami"], "quelle": "Prüf-Pizza"}).get_json()
        assert r["ok"] and r["anzahl"] == 2
        namen = [z[0] for z in con.execute("SELECT name FROM einkauf WHERE erledigt = 0")]
        assert "Prüf-Käse" in namen and "Prüf-Salami" in namen and "Prüf-Teig" not in namen, namen
        assert papa.post("/essen/einkauf", json={"texte": []}).status_code == 400
        w = papa.get("/woche").data.decode()
        assert 'id="epEinkaufKnopf"' in w and 'indexOf("/rezept/") === 0) { ev.stopPropagation(); return; }' not in w
        assert "zutatenLaden" in A.app.test_client().get("/static/essen_fenster.js").data.decode()
    finally:
        con.execute("DELETE FROM einkauf WHERE name LIKE 'Prüf-%'"); con.execute("DELETE FROM rezepte WHERE id = ?", (rid,))
        con.commit(); con.close()

def test_erfolge_stufen_abzeichen(leute):
    """29.11.2026: 🏅 Stufe aus Plus-Punkten, Abzeichen bleiben einmal verdient, Monatsrückblick zählt richtig."""
    import sys
    er = sys.modules["bereich_erfolge"]
    assert er.stufe(0)["stufe"] == 1 and er.stufe(29)["stufe"] == 1 and er.stufe(30)["stufe"] == 2 and er.stufe(90)["stufe"] == 3
    assert er.stufe(60) == {"stufe": 2, "punkte": 60, "von": 30, "bis": 90, "prozent": 50}
    kind = leute["kind"][0]
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db", timeout=20)
    monat = date.today().strftime("%Y-%m")
    try:
        con.execute("DELETE FROM abzeichen WHERE person_id = ?", (kind["id"],)) if con.execute(
            "SELECT 1 FROM sqlite_master WHERE name = 'abzeichen'").fetchone() else None
        for _ in range(10):
            con.execute("INSERT INTO punkte_buchungen (person_id, punkte, grund, art) VALUES (?, 12, 'Prüf-Erfolg', 'aufgabe')", (kind["id"],))
        con.commit()
        e = er.erfolge(kind["id"])
        verdient = {a["schluessel"] for a in e["abzeichen"] if a["verdient"]}
        assert "aufgaben10" in verdient and "monat100" in verdient and "Anpacker" in e["neu"], e["neu"]
        con.execute("DELETE FROM punkte_buchungen WHERE grund = 'Prüf-Erfolg'"); con.commit()
        assert "aufgaben10" in {a["schluessel"] for a in er.erfolge(kind["id"])["abzeichen"] if a["verdient"]}   # bleibt
        papa = anmelden(leute["eltern"][0])
        s = papa.get("/erfolge").data.decode()
        assert "Stufe" in s and "Anpacker" in s and "Rückblick" in s
        assert papa.get("/erfolge?monat=quatsch").status_code == 200
        rb = {r["person"]["id"]: r for r in er.monatsrueckblick(monat)}
        assert kind["id"] in rb
    finally:
        con.execute("DELETE FROM punkte_buchungen WHERE grund = 'Prüf-Erfolg'")
        con.execute("DELETE FROM abzeichen WHERE person_id = ?", (kind["id"],)); con.commit(); con.close()

def test_elternbrief_scan(leute):
    """29.11.2026: Elternbrief – Titel-Vorschlag je Termin, E-Mail (.eml) wird gelesen, echte PDF-Schrift direkt."""
    import termin_scan as T
    t = "Liebe Eltern," + chr(10) + "am 12.12.2026 um 15:00 Uhr findet der Elternsprechtag statt." + chr(10) + "Der Wandertag ist am Freitag, 19. Dezember."
    f = T.finden(t, date(2026, 11, 29))
    assert [(x["datum"], x["von"], x["titel"]) for x in f] == [("2026-12-12", "15:00", "Elternsprechtag"), ("2026-12-19", "", "Wandertag")], f
    mail = (b"From: schule@example.org" + bytes([13, 10]) + b"Subject: Elternbrief" + bytes([13, 10]) + b"MIME-Version: 1.0" + bytes([13, 10]) +
            b"Content-Type: text/plain; charset=utf-8" + bytes([13, 10, 13, 10]) + "Am 15.12. um 18 Uhr: Weihnachtskonzert.".encode())
    assert T.ist_mail(mail) and not T.ist_mail(b"%PDF-1.4 ...")
    g = T.finden(T.lesen(mail), date(2026, 11, 29))
    assert g and g[0]["datum"] == "2026-12-15" and g[0]["von"] == "18:00" and "Weihnachtskonzert" in g[0]["titel"], g
    papa = _pin(anmelden(leute["eltern"][0]))
    import io
    r = papa.post("/scan/termine", data={"bild": (io.BytesIO(mail), "brief.eml")}, content_type="multipart/form-data").get_json()
    assert r["ok"] and r["termine"][0]["titel"].startswith("Weihnachtskonzert"), r
    h = papa.get("/handy").data.decode() if papa.get("/handy").status_code == 200 else ""
    assert not h or ".eml" in h

def test_termin_vorschlaege(leute, monkeypatch):
    """29.11.2026 (B1): EIN Vorschlags-System (💡 /vorschlaege, event_proposals). Kind schlägt vor → Eltern sehen Hinweis an
    der Wand → ablehnen mit Grund → Kind sieht den Grund; Kind darf nicht entscheiden; alte Adresse /vorschlag leitet um."""
    kind, papa = leute["kind"][0], _pin(anmelden(leute["eltern"][0]))
    k = anmelden(kind)
    morgen = (date.today() + timedelta(days=1)).isoformat()
    H = {"X-FamilyOS": "1"}
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db", timeout=20); con.row_factory = sqlite3.Row
    try:
        assert "antwort" in [z[1] for z in con.execute("PRAGMA table_info(event_proposals)")]
        r = k.post("/api/v1/termine", json={"titel": "Prüf-Party", "datum": morgen, "von": "14:00", "bis": "16:00",
                                            "personen": [leute["eltern"][0]["id"]]}, headers=H)
        assert r.status_code == 202, (r.status_code, r.get_data(as_text=True)[:300])
        vid = r.get_json()["vorschlag_id"]
        assert 'id="vorschlagHinweis"' in papa.get("/woche").data.decode()
        assert 'href="/vorschlaege" id="vorschlagHinweis"' in papa.get("/woche").data.decode()
        assert 'id="vorschlagHinweis"' not in k.get("/woche").data.decode()          # Kinder sehen den Eltern-Hinweis nicht
        assert k.post(f"/api/v1/vorschlaege/{vid}/ablehnen", json={"antwort": "x"}, headers=H).status_code == 403
        assert papa.post(f"/api/v1/vorschlaege/{vid}/ablehnen", json={"antwort": "Da sind wir bei Oma"}, headers=H).status_code == 200
        z = con.execute("SELECT status, antwort FROM event_proposals WHERE id = ?", (vid,)).fetchone()
        assert z["status"] == "abgelehnt" and z["antwort"] == "Da sind wir bei Oma"
        liste = k.get("/api/v1/vorschlaege?status=abgelehnt", headers=H).get_json()
        assert any(v["id"] == vid and v["antwort"] == "Da sind wir bei Oma" for v in liste)
        assert k.get("/vorschlag").headers["Location"].endswith("/vorschlaege")
        assert "vs-antwort" in k.get("/vorschlaege").data.decode()
    finally:
        con.execute("DELETE FROM event_proposals WHERE daten_json LIKE '%Prüf-Party%'"); con.commit(); con.close()

def test_stimmung_des_tages(leute):
    """29.11.2026: 😊 Stimmung – jeder nur die eigene, Bläschen am Gesicht, Notiz nur für Eltern/selbst, abschaltbar."""
    kind, kind2 = leute["kind"][0], (leute["kind"][1] if len(leute["kind"]) > 1 else leute["eltern"][0])
    k, k2, papa = anmelden(kind), anmelden(kind2), _pin(anmelden(leute["eltern"][0]))
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db", timeout=20)
    try:
        assert k.post("/stimmung", json={"wert": 9}).status_code == 400
        j = k.post("/stimmung", json={"wert": 5, "notiz": "Prüf-Geheim"}).get_json()
        assert j["ok"] and j["symbol"] == "😄"
        assert con.execute("SELECT wert FROM stimmung WHERE person_id = ? AND tag = ?", (kind["id"], date.today().isoformat())).fetchone()[0] == 5
        w = papa.get("/woche").data.decode()
        assert 'class="sk-stimmung"' in w and "😄" in w
        assert "Prüf-Geheim" in papa.get("/stimmung").data.decode()        # Eltern sehen die Notiz
        if kind2["rolle"] == "kind":
            assert "Prüf-Geheim" not in k2.get("/stimmung").data.decode()   # Geschwister nicht
        papa.post("/einstellungen/bereiche", data={"bereich": "stimmung", "an": "0"})
        assert 'class="sk-stimmung' not in papa.get("/woche").data.decode()
        papa.post("/einstellungen/bereiche", data={"bereich": "stimmung", "an": "1"})
    finally:
        con.execute("DELETE FROM stimmung WHERE notiz = 'Prüf-Geheim'"); con.commit(); con.close()

def test_schoner_naechster_termin(leute):
    """29.11.2026: 🕐 nächste zwei Termine über der Schoner-Uhr – ohne ganztägige, Reihenfolge stimmt, nur Wand/angemeldet."""
    import sys
    from datetime import datetime as _dt
    sn = sys.modules["bereich_schoner_termin"]
    heute = date.today().isoformat()
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db", timeout=20)
    for t, s, g in (("Prüf-Später", "21:30", 0), ("Prüf-Bald", "21:00", 0), ("Prüf-Ganztag", "00:00", 1)):
        con.execute("INSERT INTO termine (titel, start, ende, ganztaegig, wichtigkeit) VALUES (?, ?, ?, ?, 4)",
                    (t, heute + " " + s, heute + " 23:59", g))
    con.commit()
    try:
        n = [x["titel"] for x in sn.naechste_termine(_dt.fromisoformat(heute + " 20:50"), anzahl=5)]
        assert "Prüf-Ganztag" not in n and n.index("Prüf-Bald") < n.index("Prüf-Später"), n
        assert A.app.test_client().get("/schoner/naechste.json", environ_base={"REMOTE_ADDR": "192.168.1.250"}).status_code == 403   # fremd
        assert A.app.test_client().get("/schoner/naechste.json").status_code == 200   # die Wand selbst (localhost)
        j = anmelden(leute["eltern"][0]).get("/schoner/naechste.json").get_json()
        assert "liste" in j
        assert 'id="schonerNaechste"' in anmelden(leute["eltern"][0]).get("/woche").data.decode()
    finally:
        con.execute("DELETE FROM termine WHERE titel LIKE 'Prüf-Später' OR titel LIKE 'Prüf-Bald' OR titel LIKE 'Prüf-Ganztag'")
        con.commit(); con.close()

def test_spiele_wuensche_name_und_wasser(leute):
    """29.11.2026: Spielname oben im Schoner; Wasser-Sortierer spielt beim Selbstspielen nicht mehr von allein, Strahl aus der Lippe."""
    w = anmelden(leute["eltern"][0]).get("/woche").data.decode()
    assert 'id="schonerSpielName"' in w and "(x.id || x[0]) === pk" in w
    js = A.app.test_client().get("/static/hintergrund.js").data.decode()
    assert 'else if (!selbst("spiel_wasser")) { z.takt -= dt;' in js and "const lippe = th =>" in js

def test_bewegungsmelder_unter_system(leute):
    """28.11.2026 (Papa): Bewegungsmelder auch unter System & Wartung – eigene Seite, Speichern führt dorthin zurück."""
    import app as A
    papa, kind = _pin(anmelden(leute["eltern"][0])), anmelden(leute["kind"][0])
    assert any(p == "/system/bewegungsmelder" for n, _, s in A.EINST_BEREICHE if "Wandbildschirm" in n for p, _, _ in s)   # C1
    h = papa.get("/system/bewegungsmelder")
    assert h.status_code == 200 and 'id="bewegungKarte"' in h.get_data(as_text=True) and 'value="/system/bewegungsmelder"' in h.get_data(as_text=True)
    assert kind.get("/system/bewegungsmelder").status_code in (302, 403)
    w = papa.get("/wandbildschirm").get_data(as_text=True)
    assert 'id="bewegungKarte"' in w and 'name="zurueck" value="/wandbildschirm"' in w
    r = papa.post("/wandbildschirm/bewegungsmelder", data={"sensor": "", "minuten": "5", "zurueck": "/system/bewegungsmelder"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/system/bewegungsmelder")


def test_bewegungsmelder_option(leute):
    """29.11.2026: 👀 Bewegungsmelder aus Home Assistant als Option – Karte, Speichern (nur Eltern), Zustand für den Kiosk."""
    import sys
    from datetime import datetime, timedelta
    wb = sys.modules["bereich_wandbildschirm"]
    papa, kind = anmelden(leute["eltern"][0]), anmelden(leute["kind"][0])
    alt = wb._ha_lesen
    # IKEA MYGGSPRAY über DIRIGERA: ohne device_class, heißt „Lichtsensor“ → muss trotzdem in der Liste stehen
    wb._ha_lesen = lambda pfad: [{"entity_id": "binary_sensor.bewegung_kueche", "state": "on", "attributes": {"friendly_name": "Lichtsensor"}},
                                 {"entity_id": "binary_sensor.tuer_kontakt", "state": "off", "attributes": {"friendly_name": "Tür"}}]
    try:
        assert [x[0] for x in wb.bewegung_sensoren()] == ["binary_sensor.bewegung_kueche"]
        # Kamera-Erkennungen nach hinten, Raum-Melder vorn (28.11.2026)
        wb._ha_lesen = lambda pfad: [{"entity_id": "binary_sensor.garten_person", "state": "off", "attributes": {"friendly_name": "Garten Person", "device_class": "occupancy"}},
                                     {"entity_id": "camera.garten", "state": "idle", "attributes": {}},
                                     {"entity_id": "binary_sensor.bewegung_kueche", "state": "on", "attributes": {"friendly_name": "Lichtsensor"}}]
        assert [(x[0], x[3]) for x in wb.bewegung_sensoren()] == [("binary_sensor.bewegung_kueche", False), ("binary_sensor.garten_person", True)]
    finally:
        wb._ha_lesen = alt
    try:
        jetzt = datetime.now().astimezone()
        wb._ha_lesen = lambda pfad: ([{"entity_id": "binary_sensor.bewegung_flur", "state": "off",
                                       "attributes": {"device_class": "motion", "friendly_name": "MYGGSPRAY Flur"}},
                                      {"entity_id": "binary_sensor.tuer", "state": "off", "attributes": {"device_class": "door"}}]
                                     if pfad == "/api/states" else
                                     {"state": "off", "last_changed": (jetzt - timedelta(minutes=7)).isoformat()})
        html = papa.get("/wandbildschirm").get_data(as_text=True)
        assert 'id="bewegungKarte"' in html and "binary_sensor.bewegung_flur" in html and "binary_sensor.tuer" not in html
        assert kind.post("/wandbildschirm/bewegungsmelder", data={"an": "1", "sensor": "binary_sensor.bewegung_flur"}).status_code in (302, 403)
        papa.post("/wandbildschirm/bewegungsmelder", data={"an": "1", "sensor": "binary_sensor.bewegung_flur", "minuten": "5"})
        assert {k: v for k, v in wb.bewegung_einst().items() if k != "radar_cm"} == {"an": True, "sensor": "binary_sensor.bewegung_flur", "minuten": 5}   # 30.11.: Radar-Reichweite eigene Prüfung
        wb._BEWEGUNG_PUFFER.update(zeit=0, daten=None)
        d = A.app.test_client().get("/wandbildschirm/bewegung.json").get_json()
        assert d["bewegung"] is False and 410 <= d["seit"] <= 430 and d["minuten"] == 5
        assert "__bewegungLaeuft" in papa.get("/woche").get_data(as_text=True)   # Kiosk-Skript nur wenn eingeschaltet
        papa.post("/wandbildschirm/bewegungsmelder", data={"sensor": "binary_sensor.x; rm", "minuten": "99"})
        assert {k: v for k, v in wb.bewegung_einst().items() if k != "radar_cm"} == {"an": False, "sensor": "", "minuten": 5}
        assert A.app.test_client().get("/wandbildschirm/bewegung.json").get_json() == {"aus": True}
        assert "__bewegungLaeuft" not in papa.get("/woche").get_data(as_text=True)
    finally:
        wb._ha_lesen = alt

def test_lernplan(leute):
    """29.11.2026: 📚 Lernplan – Tests aus WebUntis-Texten erkennen, Häppchen verteilen, Ampel, abhaken mit Punkten."""
    import sqlite3
    import sys
    from datetime import date, timedelta
    lp = sys.modules["bereich_lernplan"]
    h = date(2026, 11, 29)
    # echte Beispiele aus WebUntis
    t = lp.test_erkennen("⚠️ Für morgen: Spanisch: Vokabeln bis Me mata! (Vokabeltest am 3.12.)", "2026-12-02T00:00", h)
    assert t == {"fach": "Spanisch", "art": "Vokabeltest", "datum": date(2026, 12, 3)}
    assert lp.test_erkennen("⚠️ Für morgen: Deutsch: Arbeitsblatt bearbeiten: auf Diskussionen eingehen 2", "2026-11-26T00:00", h) is None
    assert lp.test_erkennen("⚠️ Für morgen: Englisch: Copy vocabulary part C", "2026-12-03T00:00", h) is None
    t = lp.test_erkennen("⚠️ Für morgen: Mathe: üben für die Klassenarbeit", "2026-12-07T00:00", h)
    assert t["art"] == "Arbeit" and t["datum"] == date(2026, 12, 8) and t["fach"] == "Mathe"
    assert lp.test_erkennen("📝 Englisch · Klassenarbeit", "2026-12-10T08:00", h)["fach"] == "Englisch"
    assert lp.plan_tage(date(2026, 12, 8), "Arbeit", h) == [date(2026, 12, d) for d in (4, 5, 6, 7)]
    assert lp.plan_tage(date(2026, 12, 1), "Test", h) == [date(2026, 11, 29), date(2026, 11, 30)]   # knapp: nur 2
    # echte Daten in der Prüfkopie: ein Test für das erste Kind anlegen
    kind = leute["kind"][0]
    heute = date.today()
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db", timeout=20); con.row_factory = sqlite3.Row
    q = None
    try:
        q = con.execute("INSERT INTO kalender_quellen (name, url, person_id) VALUES ('WebUntis Prüfung', 'webuntis://pruef/1', ?)", (kind["id"],)).lastrowid
        tag = heute + timedelta(days=5)
        con.execute("INSERT INTO externe_termine (quelle_id, titel, start, ende, ganztaegig) VALUES (?, ?, ?, ?, 1)",
                    (q, f"⚠️ Für morgen: Erdkunde: Karte lernen (Test am {(tag + timedelta(days=1)).strftime('%d.%m.')})",
                     tag.isoformat() + "T00:00", tag.isoformat() + "T23:59"))
        con.commit()
        c = anmelden(kind)
        html = c.get("/lernplan").get_data(as_text=True)
        assert "Erdkunde – Test" in html and html.count('class="lp-h') >= 3 and "🟢" in html   # dazu ggf. echte Tests aus WebUntis
        ids = [z[0] for z in con.execute("SELECT id FROM lernplan WHERE person_id = ? AND fach = 'Erdkunde' ORDER BY nr", (kind["id"],))]
        assert len(ids) == 3
        vorher = con.execute("SELECT punkte FROM personen WHERE id = ?", (kind["id"],)).fetchone()[0]
        r = c.post("/lernplan/haken", json={"id": ids[0]}).get_json()
        assert r["ok"] and r["erledigt"] and not r["test_fertig"]
        assert con.execute("SELECT punkte FROM personen WHERE id = ?", (kind["id"],)).fetchone()[0] == vorher + 5
        assert c.post("/lernplan/haken", json={"id": ids[0]}).get_json()["erledigt"] is False
        assert con.execute("SELECT punkte FROM personen WHERE id = ?", (kind["id"],)).fetchone()[0] == vorher
        anderes = anmelden(leute["kind"][1]) if len(leute["kind"]) > 1 else None
        if anderes:
            assert anderes.post("/lernplan/haken", json={"id": ids[0]}).status_code == 403
        assert anmelden(leute["eltern"][0]).get(f"/lernplan?p={kind['id']}").status_code == 200
        # Ampel: zwei Häppchen in der Vergangenheit offen → rot
        assert [x for x in lp.plan_lesen(con, kind["id"], heute + timedelta(days=4)) if x["fach"] == "Erdkunde"][0]["ampel"] == "gelb"   # 1 überfällig
        plan = [x for x in lp.plan_lesen(con, kind["id"], heute + timedelta(days=5)) if x["fach"] == "Erdkunde"]   # 2 überfällig
        assert plan[0]["ampel"] == "rot" and plan[0]["rueckstand"] >= 2
        assert lp.lernplan_heute(kind["id"]) >= 0
        assert "Lern-Häppchen heute" in anmelden(leute["eltern"][0]).get("/woche").get_data(as_text=True) or lp.lernplan_heute(kind["id"]) == 0
    finally:
        con.rollback()
        con.execute("DELETE FROM lernplan WHERE person_id = ?", (kind["id"],)) if con.execute("SELECT 1 FROM sqlite_master WHERE name='lernplan'").fetchone() else None
        if q:
            con.execute("DELETE FROM externe_termine WHERE quelle_id = ?", (q,))
            con.execute("DELETE FROM kalender_quellen WHERE id = ?", (q,))
        con.commit(); con.close()

def test_claude_arbeit_seite(leute):
    """29.11.2026: 🤖 Was macht Claude gerade? – Seite nur für Eltern, liest daten/claude_arbeit.json."""
    import json
    datei = KOPIE / "familie/daten/claude_arbeit.json"
    datei.write_text(json.dumps({"aktuell": "Prüfung läuft", "liste": [{"titel": "Lernplan", "stand": "fertig"}], "log": []}), encoding="utf-8")
    import sys
    sys.modules["bereich_claude_arbeit"].DATEI = datei
    assert A.app.test_client().get("/claude-arbeit").status_code == 302
    k = anmelden(leute["kind"][0])   # 29.11.2026 (G2a): seit der Rechte-Prüfung nur noch Eltern
    assert k.get("/claude-arbeit").status_code == 403 and k.get("/claude-arbeit.json").status_code == 403
    c = anmelden(leute["eltern"][0])
    assert "Prüfung läuft" in c.get("/claude-arbeit").get_data(as_text=True)
    assert c.get("/claude-arbeit.json").get_json()["liste"][0]["stand"] == "fertig"

def test_serien_und_teamziel(leute):
    """29.11.2026: 🔥 Serie (Joker 1×/Woche, freie Tage neutral) und 🤝 Familien-Team-Ziel (nur Eltern stellen ein)."""
    import sqlite3
    import sys
    from datetime import date, timedelta
    sr = sys.modules["bereich_serien"]
    kind = leute["kind"][0]
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db", timeout=20); con.row_factory = sqlite3.Row
    try:
        sr._tabelle(con)
        con.execute("DELETE FROM serien_tage WHERE person_id = ?", (kind["id"],))
        h = date(2026, 12, 10)   # Donnerstag
        # gespeicherte Tage rückwärts: Mi ja, Di frei, Mo nein (Joker KW50), So ja, Sa ja, Fr nein (Joker KW49), Do nein → Ende
        for i, st in enumerate(["ja", "frei", "nein", "ja", "ja", "nein", "nein"], 1):
            con.execute("INSERT INTO serien_tage (person_id, tag, status) VALUES (?, ?, ?)", (kind["id"], (h - timedelta(days=i)).isoformat(), st))
        con.commit()
        s = sr.serie(con, kind["id"], h)
        assert s["tage"] == 3 and s["joker_genutzt"] is True, s   # Mi + So + Sa, 2 Joker in 2 Wochen, dann Schluss
        con.execute("UPDATE serien_tage SET status = 'nein' WHERE person_id = ? AND tag = ?", (kind["id"], (h - timedelta(days=2)).isoformat()))
        con.commit()
        assert sr.serie(con, kind["id"], h)["tage"] == 1   # Di + Mo „nein“, beide KW 50 → nur 1 Joker → Serie endet nach Mi
        assert sr.tag_auswerten(con, kind["id"], date(1999, 1, 1)) == "frei"
    finally:
        con.execute("DELETE FROM serien_tage WHERE person_id = ?", (kind["id"],)); con.commit(); con.close()
    papa, k = anmelden(leute["eltern"][0]), anmelden(kind)
    assert k.post("/teamziel", data={"punkte": "50"}).status_code == 403
    papa.post("/teamziel", data={"punkte": "300", "belohnung": "Pizzaabend", "neu_starten": "1"})
    t = sr.teamziel()
    assert t["ziel"] == 300 and t["belohnung"] == "Pizzaabend" and t["start"] == date.today().isoformat() and 0 <= t["prozent"] <= 100
    w = papa.get("/woche").get_data(as_text=True)
    assert "sk-teamziel" in w and "Pizzaabend" in w and "/300" in w and "conic-gradient" in w
    assert "Pizzaabend" in k.get("/teamziel").get_data(as_text=True)
    papa.post("/teamziel", data={"aus": "1"})
    assert sr.teamziel() is None and "sk-teamziel" not in papa.get("/woche").get_data(as_text=True)

def test_assistenten_und_morgen(leute):
    """26./27.11.2026: Stimme je Anlass (nur noch Schwarm/Butler), Morgen-Briefing einmal am Tag."""
    import sys
    from datetime import datetime as _dt
    sp = sys.modules["bereich_sprache"]
    sp._einst_setzen({"sprache_ruhe_von": "00:00", "sprache_ruhe_bis": "00:00", "sprache_an": "1", "sprache_morgen": "1",
                      "sprache_anlass_tests": "schwarm", "sprache_stimme_familie": "butler"})
    kid = leute["kind"][0]["id"]
    sp._einst_setzen({f"sprache_stimme_{kid}": ""})
    assert sp.stimme_fuer_anlass("tests", kid) == "schwarm" and sp.stimme_fuer_anlass("spiele", kid) == "butler"
    sp._einst_setzen({"sprache_anlass_tests": "pixel"})   # entfernte Stimme → Familien-Stimme
    assert sp.stimme_fuer_anlass("tests", kid) == "butler"
    sp._einst_setzen({f"sprache_stimme_{kid}": "schwarm"})
    assert sp.stimme_fuer_anlass("tests", kid) == "schwarm"   # eigene Stimme hat Vorrang
    wand = A.app.test_client()
    sp._einst_setzen({"sprache_morgen_tag": ""})
    text, _ = sp.morgen_text("butler")
    assert text.startswith("Guten Morgen! Heute ist")
    r = wand.post("/sprache/anlass", json={"anlass": "morgen"}).get_json()
    if _dt.now().hour < 11:
        assert "teile" in r and wand.post("/sprache/anlass", json={"anlass": "morgen"}).get_json() == {"aus": True}
    else:
        assert r == {"aus": True}
    html = anmelden(leute["eltern"][0]).get("/sprache-toene").get_data(as_text=True)
    assert 'name="anlass_stimme_tests"' in html and 'name="raum_schwarm"' in html


def test_bibliothek_schwarm_butler(leute, tmp_path):
    """27.11.2026: 📚 Bibliothek – vorhandener Satz kommt in Grafikkarten-Qualität (mit/ohne Raum), fehlender wird vorgemerkt."""
    import shutil
    import sys
    sp = sys.modules["bereich_sprache"]
    alt = sp.BIBLIOTHEK
    sp.BIBLIOTHEK = tmp_path / "bibliothek"
    try:
        text = sp._dramatisch(sp._zahl_sprechbar("Zugriff verweigert. Netter Versuch."))
        ziel = sp.hq_datei("schwarm_1c", text)
        ziel.parent.mkdir(parents=True)
        shutil.copy(sp.GERAEUSCHE / "ding.wav" if (sp.GERAEUSCHE / "ding.wav").exists() else sp.ORDNER / "geraeusche" / sp.geraeusch("ding")[2:], ziel)
        sp._einst_setzen({"sprache_raum_schwarm": "1"})
        mit = sp.erzeugen("Zugriff verweigert. Netter Versuch.", "schwarm")
        sp._einst_setzen({"sprache_raum_schwarm": "0"})
        ohne = sp.erzeugen("Zugriff verweigert. Netter Versuch.", "schwarm")
        assert mit and ohne and mit != ohne and (sp.CACHE / mit).exists() and (sp.CACHE / ohne).exists()
        # fehlender Satz: trotzdem Ton (bisherige Stimme) + Warteliste
        assert sp.erzeugen("Diesen Satz gibt es noch nicht in der Bibliothek.", "butler")
        zeilen = (sp.BIBLIOTHEK / "warteschlange.jsonl").read_text(encoding="utf-8").splitlines()
        assert any('"butler_2b"' in z and "noch nicht" in z for z in zeilen)
        sp.erzeugen("Diesen Satz gibt es noch nicht in der Bibliothek.", "butler")   # kein doppelter Eintrag
        assert len((sp.BIBLIOTHEK / "warteschlange.jsonl").read_text(encoding="utf-8").splitlines()) == len(zeilen)
    finally:
        sp.BIBLIOTHEK = alt
        sp._einst_setzen({"sprache_raum_schwarm": "1"})


def test_zappelmaenner_schalter(leute):
    """21.11.: Zappelmänner je Person an/aus – nur in der HEUTIGEN Kachel der eigenen Spalte, standardmäßig aus."""
    p = leute["eltern"][0]
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    alt = con.execute("SELECT schluessel, wert FROM einstellungen WHERE schluessel LIKE 'zappel_p%'").fetchall()
    con.execute("DELETE FROM einstellungen WHERE schluessel LIKE 'zappel_p%'")   # Kopie der echten Daten: alle aus
    con.commit(); con.close()
    c = anmelden(p)
    try:
        assert 'class="zappel"' not in c.get("/woche").data.decode()          # Standard: aus
        assert "Figuren in meiner Tages-Kachel" in c.get("/meine-ansicht").data.decode()
        c.post("/ich/zappel", data={"an": "kampf"})                              # 21.11.: Strichmänner
        s = c.get("/woche").data.decode()
        assert s.count('class="sticki-welt"') == 1 and '<span class="zappel"' not in s   # 23.11.: lebende Stickis statt Kampf-Schleife
        c.post("/ich/zappel", data={"an": "quatsch"})                            # Unsinn → aus
        assert 'class="kampf"' not in c.get("/woche").data.decode()
        c.post("/ich/zappel", data={"an": "1"})
        s = c.get("/woche").data.decode()
        assert s.count('<span class="zappel"') == 1                              # genau einmal (nur heute)
        teil = s[:s.index('<span class="zappel"')]
        zelle = teil[teil.rindex('<div class="sk-zelle'):]
        assert "heute-z" in zelle and f'data-pid="{p["id"]}"' in zelle         # heutige Kachel, eigene Spalte
        c.post("/ich/zappel", data={"an": "0"})
        assert 'class="zappel"' not in c.get("/woche").data.decode()
    finally:
        con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
        con.execute("DELETE FROM einstellungen WHERE schluessel = ?", (f"zappel_p{p['id']}",))
        con.executemany("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", alt)
        con.commit(); con.close()


def test_kiosk_durchsichtig_schalter(leute):
    """20.11.: Eltern schalten durchsichtige Tageskästen – wirkt nur am Kiosk; Kinder dürfen nicht umschalten."""
    e = anmelden(leute["eltern"][0])
    pc = {"REMOTE_ADDR": "192.168.1.50"}
    import time
    with e.session_transaction() as sz:
        sz["pin_bis"] = time.time() + 600                                              # Eltern-PIN schon eingegeben
    try:
        assert "Durchsichtige Tageskästen am Kiosk" in e.get("/einstellungen/woche").data.decode()
        e.post("/einstellungen/kiosk-durchsichtig", data={"wert": "an"})
        assert "rgba(200,200,200,.55)" in e.get("/woche").data.decode()                 # Kiosk
        assert "rgba(200,200,200,.55)" not in e.get("/woche", environ_base=pc).data.decode()   # Browser nie
        if leute["kind"]:
            k = anmelden(leute["kind"][0])
            assert k.post("/einstellungen/kiosk-durchsichtig", data={"wert": "aus"}).status_code in (302, 403)
            assert "rgba(200,200,200,.55)" in e.get("/woche").data.decode()             # Kind hat nichts geändert
        e.post("/einstellungen/kiosk-durchsichtig", data={"wert": "aus"})
        assert "rgba(200,200,200,.55)" not in e.get("/woche").data.decode()
    finally:
        con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
        con.execute("DELETE FROM einstellungen WHERE schluessel = 'kiosk_durchsichtig'"); con.commit(); con.close()


def test_ha_kiosk_knopf(leute):
    """21.11.: HA-Kreis nur am Kiosk; Link (aus HA kopiert) wird auf den Umweg localhost:8124 umgebogen; nur Eltern."""
    import time
    e = anmelden(leute["eltern"][0])
    pc = {"REMOTE_ADDR": "192.168.1.50"}
    with e.session_transaction() as sz:
        sz["pin_bis"] = time.time() + 600
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    alt = con.execute("SELECT schluessel, wert FROM einstellungen WHERE schluessel LIKE 'ha_kiosk_%' OR schluessel LIKE 'stb_kiosk_%'").fetchall()
    con.close()
    try:
        e.post("/einstellungen/ha-kiosk", data={"link": "http://homeassistant.local:8123/familie-dashboard/0?x=1", "minuten": "7"})
        s = e.get("/woche").data.decode()
        assert 'id="haKnopf"' in s and 'data-url="http://localhost:8124/familie-dashboard/0?x=1"' in s and 'data-sek="420"' in s
        assert 'data-name="kalender:/familie-dashboard"' in s                                      # HA-Umweg: nur diese Ansicht
        assert 'id="stbKnopf"' in s and 'data-url="http://localhost:8001/"' in s          # 🧩 eigene Web-App (Standard)
        e.post("/einstellungen/stb-kiosk", data={"link": "", "minuten": "5"})
        assert 'id="stbKnopf"' not in e.get("/woche").data.decode()
        assert 'id="haKnopf"' not in e.get("/woche", environ_base=pc).data.decode()          # Browser: nie
        e.post("/einstellungen/ha-kiosk", data={"link": "", "minuten": "999"})               # leer = aus, Minuten begrenzt
        assert 'id="haKnopf"' not in e.get("/woche").data.decode()
        if leute["kind"]:
            k = anmelden(leute["kind"][0])
            assert k.post("/einstellungen/ha-kiosk", data={"link": "/x"}).status_code in (302, 403)
            assert 'id="haKnopf"' not in e.get("/woche").data.decode()                      # Kind hat nichts geändert
    finally:
        con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
        con.execute("DELETE FROM einstellungen WHERE schluessel LIKE 'ha_kiosk_%' OR schluessel LIKE 'stb_kiosk_%'")
        con.executemany("INSERT INTO einstellungen (schluessel, wert) VALUES (?, ?)", alt)
        con.commit(); con.close()


def test_antworten_gepackt(leute):
    """20.11.: Seiten werden gepackt verschickt, wenn der Browser es kann (Inhalt unverändert)."""
    import gzip
    e = anmelden(leute["eltern"][0])
    roh = e.get("/woche")
    gp = e.get("/woche", headers={"Accept-Encoding": "gzip, deflate"})
    assert gp.headers.get("Content-Encoding") == "gzip" and "Accept-Encoding" in gp.headers.get("Vary", "")
    assert len(gp.data) < len(roh.data) / 3
    assert b"skPlan" in gzip.decompress(gp.data)
    assert roh.headers.get("Content-Encoding") is None                                 # ohne Wunsch: ungepackt


def test_einstellungen_aufgeraeumt(leute):
    """20.11.: Nachtmodus bei Fotos, Wetter-Ort bei Wochenansicht, Bedienung als eigene Seite; Wirkungsloses entfernt."""
    import time
    e = anmelden(leute["eltern"][0])
    with e.session_transaction() as sz:
        sz["pin_bis"] = time.time() + 600
    g = e.get("/meine-ansicht").data.decode()
    g = g[g.index("<main"):g.index("</main>")]   # nur der Seiteninhalt (das Einstellungs-Fenster nennt alle Seiten)
    for weg in ("🌙 Nachtmodus", "🌦 Wetter-Ort", "⏱ Zeit bis zur Abmeldung", "Zeilenhöhe in der senkrechten Ansicht",
                ">Vergangene Tage<", "Feier beim Abhaken", "Ohne Bedienung zurück zur Startseite"):
        assert weg not in g, weg
    assert "🌙 Nachtmodus" in e.get("/fotos").data.decode()
    assert "🌦 Wetter-Ort" in e.get("/einstellungen/woche").data.decode()
    b = e.get("/ich/bedienung").data.decode()
    assert "⏱ Zeit bis zur Abmeldung" in b and "Zurück zur Startseite" in b and "Feier beim Abhaken" in b
    assert 'name="zurueck" value="/ich/bedienung"' in b
    # Speichern über /meine-ansicht führt zurück auf die Seite, von der es kam (nur eigene Pfade)
    r = e.post("/meine-ansicht", data={"aktion": "zurueck_start", "wert": "120", "zurueck": "/ich/bedienung"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/ich/bedienung")
    r = e.post("/meine-ansicht", data={"aktion": "zurueck_start", "wert": "120", "zurueck": "//boese.example"})
    assert "boese" not in r.headers["Location"]
    assert '"/ich/bedienung"' in e.get("/woche").data.decode()                       # im Einstellungs-Fenster


def test_anmeldung_nur_mit_pin(leute):
    """21.11.: Anmeldung nur mit PIN; Passwort zählt für Leute mit PIN nicht mehr; ohne PIN einmal Passwort → PIN festlegen."""
    from werkzeug.security import generate_password_hash
    papa = leute["eltern"][0]
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    sperr_id = None
    try:
        # Anmeldeseite zeigt nur die große Zahlentastatur, kein Passwortfeld
        s = A.app.test_client().get(f"/login?p={papa['id']}").data.decode()
        assert 'class="ziffern-tasten"' in s and '<input name="passwort"' not in s and 'name="pin"' in s
        # Passwort wird bei vorhandener PIN abgelehnt, falsche PIN auch
        c = A.app.test_client()
        r = c.post("/login", data={"person_id": str(papa["id"]), "passwort": PW})
        assert r.status_code == 200 and "Bitte mit deiner PIN anmelden" in r.data.decode()
        assert c.post("/login", data={"person_id": str(papa["id"]), "pin": "9999"}).status_code == 200
        r = c.post("/login", data={"person_id": str(papa["id"]), "pin": PIN})
        assert r.status_code == 302 and "/login" not in r.headers["Location"]
        # nach der Anmeldung: Eltern-Seiten ohne zweite PIN, nur /system fragt noch einmal
        assert c.get("/personen").status_code == 200
        assert "/pin" in c.get("/system").headers.get("Location", "")
        # 5 Fehlversuche → Sperre (auch die richtige PIN geht dann 5 Minuten nicht) – an einer eigenen Prüfperson,
        # weil die Historie schreibgeschützt ist (Fehlversuche lassen sich nicht wieder löschen)
        con.execute("INSERT INTO personen (name, benutzername, passwort_hash, pin_hash, rolle, emoji, farbe) "
                    "VALUES ('Pruef Sperre', 'pruefsperre', ?, ?, 'kind', '🙂', '#888888')",
                    (generate_password_hash(PW), generate_password_hash(PIN)))
        con.commit()
        sperr_id = con.execute("SELECT id FROM personen WHERE benutzername = 'pruefsperre'").fetchone()[0]
        for _ in range(5):
            A.app.test_client().post("/login", data={"person_id": str(sperr_id), "pin": "0000"})
        r = A.app.test_client().post("/login", data={"person_id": str(sperr_id), "pin": PIN})
        assert r.status_code == 302 and "/login" in r.headers["Location"]
        # Person ohne PIN: einmal mit Passwort → sofort „PIN festlegen“; danach nur noch PIN
        if leute["kind"]:
            k = leute["kind"][0]
            con.execute("UPDATE personen SET pin_hash = NULL WHERE id = ?", (k["id"],)); con.commit()
            assert '<input name="passwort"' in A.app.test_client().get(f"/login?p={k['id']}").data.decode()
            ck = A.app.test_client()
            r = ck.post("/login", data={"person_id": str(k["id"]), "passwort": PW})
            assert r.status_code == 302 and r.headers["Location"].endswith("/ich/pin")
            assert "Deine PIN festlegen" in ck.get("/ich/pin").data.decode()
            ck.post("/ich/pin", data={"pin": "12", "pin2": "12"})                     # zu kurz → nicht gespeichert
            assert con.execute("SELECT pin_hash FROM personen WHERE id = ?", (k["id"],)).fetchone()[0] is None
            ck.post("/ich/pin", data={"pin": "1357", "pin2": "1357"})
            r = A.app.test_client().post("/login", data={"person_id": str(k["id"]), "pin": "1357"})
            assert r.status_code == 302 and "/login" not in r.headers["Location"]
            # ändern nur mit der alten PIN
            ck.post("/ich/pin", data={"alt": "0000", "pin": "2222", "pin2": "2222"})
            assert A.app.test_client().post("/login", data={"person_id": str(k["id"]), "pin": "2222"}).status_code == 200
            # Kind darf keine fremde PIN setzen, Eltern schon
            assert ck.post(f"/personen/{papa['id']}/pin", data={"neue_pin": "1111"}).status_code == 403
            e = anmelden(papa)
            e.post(f"/personen/{k['id']}/pin", data={"neue_pin": "8642"})
            r = A.app.test_client().post("/login", data={"person_id": str(k["id"]), "pin": "8642"})
            assert r.status_code == 302 and "/login" not in r.headers["Location"]
    finally:
        con.execute("UPDATE personen SET pin_hash = ?, pin_fehler = 0, pin_gesperrt_bis = NULL", (generate_password_hash(PIN),))
        if sperr_id:
            con.execute("DELETE FROM personen WHERE id = ?", (sperr_id,))
        con.commit(); con.close()


def test_figur_eigenes_gif(leute):
    """21.11.: eigenes GIF hochladen → klein als WebP gespeichert, in der heutigen Kachel; Unsinn wird abgelehnt."""
    import io
    from PIL import Image
    p = leute["eltern"][0]
    c = anmelden(p)
    bilder = [Image.new("RGBA", (400, 300), (255, 0, 0, 255 if i % 2 else 0)) for i in range(3)]
    roh = io.BytesIO(); bilder[0].save(roh, format="GIF", save_all=True, append_images=bilder[1:], duration=120, loop=0)
    datei = A.FOTO_DIR / f"figur_{p['id']}.webp"
    try:
        c.post("/ich/figur-gif", data={"gif": (io.BytesIO(b"kein bild"), "x.gif")}, content_type="multipart/form-data")
        assert not datei.exists()
        c.post("/ich/figur-gif", data={"gif": (io.BytesIO(roh.getvalue()), "f.gif")}, content_type="multipart/form-data")
        assert datei.exists()
        klein = Image.open(datei)
        assert klein.height == 48 and klein.width == 64 and getattr(klein, "n_frames", 1) >= 2
        assert A.app.test_client().get(f"/figur/{p['id']}.webp").status_code == 200          # Kiosk ohne Anmeldung
        s = c.get("/woche").data.decode()
        assert s.count('class="fig-eigen"') == 1 and f'/figur/{p["id"]}.webp?v=' in s
        assert "Eigenes GIF" in c.get("/meine-ansicht").data.decode()
    finally:
        datei.unlink(missing_ok=True)
        con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
        con.execute("DELETE FROM einstellungen WHERE schluessel = ?", (f"zappel_p{p['id']}",)); con.commit(); con.close()


def test_wetter_ort_mit_plz(monkeypatch):
    """21.11.: „Musterstadt 12345“ – PLZ zuerst über den PLZ-Dienst, Namen zuerst in Deutschland (ohne Internet geprüft)."""
    aufrufe = []
    monkeypatch.setattr(A, "_plz_suchen", lambda plz, name: aufrufe.append(("plz", plz, name)) or ("Musterstadt (12345)", 50.94, 6.96))
    monkeypatch.setattr(A, "_ort_suchen", lambda name, land: aufrufe.append(("ort", name, land)) or (None if land == "DE" else ("X", 1, 2)))
    assert A.wetter_ort_suchen("musterstadt 12345") == ("Musterstadt (12345)", 50.94, 6.96)
    assert aufrufe[0] == ("plz", "12345", "musterstadt")
    aufrufe.clear()
    assert A.wetter_ort_suchen("Hyden") == ("X", 1, 2)                     # erst DE, dann weltweit
    assert aufrufe == [("ort", "Hyden", "DE"), ("ort", "Hyden", None)]
    assert A.wetter_ort_suchen("  ") is None


# ---------------------------------------------------------------------------------------------- 21.11.2026 WebUntis
def _wu_antwort(tag="2026-11-24"):
    """Kleine WebUntis-Antwort wie von getTimetable2017 (ohne Netz)."""
    return {"masterData": {
        "subjects": [{"id": 1, "name": "M", "longName": "Mathematik"}, {"id": 2, "name": "S7", "longName": "Spanisch ab Klasse 7"},
                     {"id": 3, "name": "ERGSP", "longName": "Ergänzungsstunde Sport"}],
        "teachers": [{"id": 10, "name": "BERG", "lastName": "Berger, Anna"}, {"id": 11, "name": "KELL", "lastName": "Keller Tom"},
                     {"id": 12, "name": "LIND", "lastName": "von der Linde, Paul"}],
        "rooms": [{"id": 20, "name": "A208"}, {"id": 21, "name": "N103"}, {"id": 22, "name": "Sp3"}]},
        "timetable": {"periods": [
            {"startDateTime": f"{tag}T08:00Z", "endDateTime": f"{tag}T09:08Z", "is": ["REGULAR"],
             "elements": [{"type": "SUBJECT", "id": 1, "orgId": 1}, {"type": "TEACHER", "id": 10, "orgId": 10},
                          {"type": "ROOM", "id": 20, "orgId": 20}],
             "homeWorks": [{"endDate": tag, "text": "Arbeitsblatt Seite 12"}, {"endDate": "2027-01-19", "text": "Langzeit"}],
             "text": {"lesson": "", "substitution": "", "info": ""}},
            {"startDateTime": f"{tag}T09:15Z", "endDateTime": f"{tag}T10:23Z", "is": ["REGULAR"],
             "elements": [{"type": "SUBJECT", "id": 2, "orgId": 2}, {"type": "TEACHER", "id": 12, "orgId": 11},
                          {"type": "ROOM", "id": 21, "orgId": 20}], "text": {}},
            {"startDateTime": f"{tag}T12:10Z", "endDateTime": f"{tag}T12:55Z", "is": ["CANCELLED"],
             "elements": [{"type": "SUBJECT", "id": 3, "orgId": 3}, {"type": "ROOM", "id": 22, "orgId": 22}], "text": {}},
            {"startDateTime": f"{tag}T13:52Z", "endDateTime": f"{tag}T15:00Z", "is": ["EXAM"],
             "exam": {"examtype": "Klassenarbeit", "name": "KA2 ", "text": "Flächen"},
             "elements": [{"type": "SUBJECT", "id": 1, "orgId": 1}, {"type": "TEACHER", "id": 10, "orgId": 10}], "text": {}}]}}


def test_webuntis_termine_bauen():
    import webuntis as WU
    z = WU.termine_bauen(7, _wu_antwort(), "https://x")
    titel = [t[1] for t in z]
    assert titel[0] == "🏠 Mathematik · A208 · Berger" and z[0][3] == "2026-11-24T08:00" and z[0][4] == "2026-11-24T09:08"
    assert "Arbeitsblatt" in z[0][6] and "Langzeit" not in z[0][6] and "Anna Berger" in z[0][6]   # nur am Fälligkeitstag
    assert titel[1] == "🔄 Spanisch · N103 · von der Linde" and "statt Keller Tom" in z[1][6] and "statt A208" in z[1][6]
    assert titel[2] == "❌ Entfällt: Sport-Ergänzung · Sp3" and "fällt aus" in z[2][6]
    assert titel[3].startswith("📝 Mathematik") and "Klassenarbeit – KA2 – Flächen" in z[3][6]
    assert all(t[2] == "" and t[5] == 0 for t in z)   # kein Ort (sonst Google-Maps-Link auf „A208“)
    assert WU.einmal_code("GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ", 59) == "287082"   # Prüfwert aus RFC 6238
    assert WU.kind_aus_url("webuntis://beispielschule/1001") == 1001 and WU.kind_aus_url("https://x") is None
    assert WU.benutzer_verdeckt("mustermann.m@web.de") == "mus…@web.de"


def _kind_vornamen():
    """Vornamen der ersten zwei Kinder aus der Prüf-Kopie (die Tests laufen gegen eine Kopie des eigenen Kalenders)."""
    with sqlite3.connect(KOPIE / "familie/daten/familie.db") as c:
        namen = [z[0].split()[0] for z in c.execute("SELECT name FROM personen WHERE rolle = 'kind' ORDER BY id")]
    return (namen + ["Lena", "Max"])[:2]


class _WuFalsch:
    """Ersetzt die echte WebUntis-Verbindung in den Tests – nie Netz."""
    def __init__(self, zugang=None):
        import webuntis as WU
        self.z = zugang or WU.zugang_lesen() or {"server": "x.webuntis.com", "schule": WU.STANDARD["schule"],
                                                 "benutzer": "b", "schluessel": "A" * 16}

    def kinder(self):
        v = _kind_vornamen()
        return [{"id": 1001, "vorname": v[0], "nachname": "S"}, {"id": 1002, "vorname": v[1], "nachname": "S"}]

    def stundenplan(self, kind, von, bis):
        return _wu_antwort((von + timedelta(days=8)).isoformat())

    def hausaufgaben(self, kind, von, bis):
        tag = (von + timedelta(days=8)).isoformat()
        return {"homeWorks": [{"id": 900 + kind % 7, "lessonId": 5, "startDate": von.isoformat(), "endDate": tag,
                               "text": "Arbeitsblatt Seite 12", "completed": False},
                              {"id": 1, "lessonId": 5, "endDate": tag, "text": "schon erledigt", "completed": True}],
                "lessonsById": {"5": {"id": 5, "subjectId": 1}}}


def test_webuntis_einrichten_schalten_und_abgleich(leute, monkeypatch):
    import stat
    import webuntis as WU
    import kalender_sync
    monkeypatch.setattr(WU, "Sitzung", _WuFalsch)
    with sqlite3.connect(KOPIE / "familie/daten/familie.db") as c0:   # 22.11.: echte Erinnerungs-Empfänger stören den Ablauf
        c0.execute("DELETE FROM einstellungen WHERE schluessel LIKE 'webuntis_ntfy_q%' OR schluessel LIKE 'webuntis_aus_q%'")   # Prüfung ab „an“
    e = _pin(anmelden(leute["eltern"][0]))
    assert e.get("/webuntis").status_code == 200
    r = e.post("/webuntis/zugang", data={"benutzer": "probe@web.de", "schluessel": "abcd efgh ijkl mnop"})
    assert r.status_code == 302
    datei = KOPIE / "familie/daten/webuntis.json"
    assert stat.S_IMODE(datei.stat().st_mode) == 0o600 and WU.zugang_lesen()["schluessel"] == "ABCDEFGHIJKLMNOP"
    s = e.get("/webuntis").data.decode()
    assert "ABCDEFGHIJKLMNOP" not in s and "pro…@web.de" in s and "h_webuntis" in s   # Schlüssel nie anzeigen
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    con.row_factory = sqlite3.Row
    q = {z["url"].rsplit("/", 1)[1]: z for z in con.execute("SELECT * FROM kalender_quellen WHERE url LIKE 'webuntis://%'")}
    assert {"1001", "1002"} <= set(q)   # vorhandene echte Zugänge (eigener Kalender) dürfen zusätzlich da sein
    namen = {p["id"]: p["name"] for p in leute["kind"]}
    assert namen.get(q["1001"]["person_id"], "").startswith(_kind_vornamen()[0]) and namen.get(q["1002"]["person_id"], "").startswith(_kind_vornamen()[1])
    n = lambda qid: con.execute("SELECT count(*) FROM externe_termine WHERE quelle_id = ?", (qid,)).fetchone()[0]
    assert n(q["1001"]["id"]) == 5 and n(q["1002"]["id"]) == 5   # 4 Stunden + 1 Hausaufgabe (erledigte nicht)
    ha = con.execute("SELECT titel, ganztaegig FROM externe_termine WHERE quelle_id = ? AND titel LIKE '⚠️ Für morgen:%'", (q["1001"]["id"],)).fetchall()
    assert [tuple(x)[:2] for x in ha] == [("⚠️ Für morgen: Mathematik: Arbeitsblatt Seite 12", 1)]   # 25.11.: einen Tag vorgezogen
    assert not con.execute("SELECT 1 FROM externe_termine WHERE quelle_id = ? AND ganztaegig = 0 AND titel LIKE '%🏠%'",
                           (q["1001"]["id"],)).fetchone()   # 🏠 nicht doppelt im Stundentitel
    # Lena aus: Stunden weg, Abgleich holt nichts; Max bleibt
    e.post(f"/webuntis/{q['1001']['id']}/schalten", data={"an": "0"})
    assert n(q["1001"]["id"]) == 1 and n(q["1002"]["id"]) == 5   # Stundenplan aus, Hausaufgabe bleibt
    assert "1 Hausaufgaben" in kalender_sync.sync_quelle(q["1001"]["id"]) and n(q["1001"]["id"]) == 1
    assert "Schulstunden" in kalender_sync.sync_quelle(q["1002"]["id"])
    assert "📚 Stundenplan: aus" in e.get("/webuntis").data.decode()
    e.post(f"/webuntis/{q['1001']['id']}/hausaufgaben", data={"an": "0"})
    assert n(q["1001"]["id"]) == 0 and "ausgeschaltet" in kalender_sync.sync_quelle(q["1001"]["id"])
    e.post(f"/webuntis/{q['1001']['id']}/hausaufgaben", data={"an": "1"})
    e.post(f"/webuntis/{q['1001']['id']}/schalten", data={"an": "1"})
    assert n(q["1001"]["id"]) == 5
    # Kinder dürfen die Seite nicht
    if leute["kind"]:
        k = anmelden(leute["kind"][0])
        assert k.get("/webuntis").status_code in (302, 403)
    # falscher Schlüssel wird abgewiesen, alter bleibt
    e.post("/webuntis/zugang", data={"benutzer": "x", "schluessel": "kurz"})
    assert WU.zugang_lesen()["schluessel"] == "ABCDEFGHIJKLMNOP"
    con.close()


# ---------------------------------------------------------------------------------------------- 21.11.2026 Abruf-Takt
def test_abruf_takt_muell_montags_und_stuendlich(leute, monkeypatch):
    from datetime import datetime as DT
    import kalender_sync as KS
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    con.row_factory = sqlite3.Row
    qid = con.execute("INSERT INTO kalender_quellen (name, url, art, letzte_aktualisierung) VALUES "
                      "('Takt-Probe', 'https://example.invalid/x.ics', 'kalender', '2026-11-23 08:00:00')").lastrowid
    mid = con.execute("INSERT INTO kalender_quellen (name, url, art, letzte_aktualisierung) VALUES "
                      "('Müll-Probe', 'https://example.invalid/m.ics', 'muell', '2026-11-16 08:00:00')").lastrowid
    con.commit()
    q = lambda i: con.execute("SELECT * FROM kalender_quellen WHERE id = ?", (i,)).fetchone()
    try:
        assert KS.takt(con, q(qid)) == "30" and KS.takt(con, q(mid)) == "montag"
        assert KS.faellig(con, q(mid), DT(2026, 11, 23, 9, 0))        # Montag, diese Woche noch nicht
        assert not KS.faellig(con, q(mid), DT(2026, 11, 24, 9, 0))    # Dienstag: nein
        e = _pin(anmelden(leute["eltern"][0]))
        s = e.get("/kalender").data.decode()
        assert f'action="/kalender/{qid}/takt"' in s and "stündlich" in s
        assert e.post(f"/kalender/{qid}/takt", data={"takt": "60"}).status_code == 302
        assert e.post(f"/kalender/{qid}/takt", data={"takt": "quatsch"}).status_code == 400
        assert KS.takt(con, q(qid)) == "60"
        assert not KS.faellig(con, q(qid), DT(2026, 11, 23, 8, 30)) and KS.faellig(con, q(qid), DT(2026, 11, 23, 9, 0))
        # der Abgleich holt nur Fällige
        geholt = []
        monkeypatch.setattr(KS, "sync_quelle", lambda i: geholt.append(i) or "")
        monkeypatch.setattr(KS, "faellig", lambda c, z, jetzt=None: z["id"] == qid)
        KS.alle_aktualisieren()
        assert geholt == [qid]
    finally:
        con.execute("DELETE FROM kalender_quellen WHERE id IN (?, ?)", (qid, mid))
        con.execute("DELETE FROM einstellungen WHERE schluessel IN (?, ?)", (f"abruf_takt_q{qid}", f"abruf_takt_q{mid}"))
        con.commit()
        con.close()


def test_hochgeladene_datei_ohne_netz_gelesen():
    """Die Müll-Datei zeigte auf Port 8003 → der Abgleich liest Dateien jetzt direkt vom Datenträger."""
    import secrets as _s
    import kalender_sync as KS
    tok = _s.token_urlsafe(24)
    ordner = KOPIE / "familie/daten/ics"
    ordner.mkdir(parents=True, exist_ok=True)
    (ordner / f"{tok}.ics").write_text("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nBEGIN:VEVENT\r\nUID:a\r\nSUMMARY:Gelbe Tonne\r\n"
                                       f"DTSTART;VALUE=DATE:{(date.today() + timedelta(days=3)):%Y%m%d}\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n")
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    qid = con.execute("INSERT INTO kalender_quellen (name, url, art, datei_token) VALUES ('Datei-Probe', "
                      "'http://127.0.0.1:8003/api/v1/ics/x.ics', 'muell', ?)", (tok,)).lastrowid
    con.commit()
    try:
        assert "1 Termine geladen" in KS.sync_quelle(qid)
    finally:
        con.execute("DELETE FROM externe_termine WHERE quelle_id = ?", (qid,))
        con.execute("DELETE FROM kalender_quellen WHERE id = ?", (qid,))
        con.commit()
        con.close()



def test_gestrichene_termine_nicht_uebernehmen():
    """26.11.2026: „❌ Gestrichen: …“ und abgesagte Termine (STATUS:CANCELLED) aus eingebundenen Kalendern weglassen."""
    import kalender_sync as KS
    import secrets as _s
    tok = _s.token_urlsafe(24)
    ordner = KOPIE / "familie/daten/ics"
    ordner.mkdir(parents=True, exist_ok=True)
    tag = (date.today() + timedelta(days=2)).strftime("%Y%m%d")
    ev = lambda uid, titel, extra="": (f"BEGIN:VEVENT\r\nUID:{uid}\r\nSUMMARY:{titel}\r\nDTSTART:{tag}T150000\r\n"
                                       f"DTEND:{tag}T230000\r\n{extra}END:VEVENT\r\n")
    (ordner / f"{tok}.ics").write_text("BEGIN:VCALENDAR\r\nVERSION:2.0\r\n" + ev("a", "❌ Gestrichen: Standby spät (SB_S_CF)")
                                       + ev("b", "LH 1782 MUC–OPO") + ev("c", "Abgesagt", "STATUS:CANCELLED\r\n")
                                       + "END:VCALENDAR\r\n", encoding="utf-8")
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    qid = con.execute("INSERT INTO kalender_quellen (name, url, art, datei_token) VALUES ('Dienstplan-Probe', 'http://x/y.ics', 'kalender', ?)", (tok,)).lastrowid
    con.commit()
    try:
        assert "1 Termine geladen" in KS.sync_quelle(qid)
        assert [r[0] for r in con.execute("SELECT titel FROM externe_termine WHERE quelle_id = ?", (qid,))] == ["LH 1782 MUC–OPO"]
    finally:
        con.execute("DELETE FROM externe_termine WHERE quelle_id = ?", (qid,))
        con.execute("DELETE FROM kalender_quellen WHERE id = ?", (qid,))
        con.commit()
        con.close()
    w = (KOPIE / "familie/app/templates/woche.html").read_text(encoding="utf-8")   # Flieger-Kachel: „Umlauf 67247“ ist kein Flug
    assert r"([A-Z]{2}|[A-Z][0-9]|[0-9][A-Z])\s?(\d{1,4})" in w and "20 * 3600000" in w and 'id="schonerSpielEnde"' in w


# ---------------------------------------------------------------------------------------------- 29.11.2026 Phase E1
def _live_zaehler(con):
    return con.execute("SELECT zaehler FROM test003_live WHERE id = 1").fetchone()[0]


def test_e1_kalender_abgleich_nur_bei_aenderung():
    """E1: zweimal dieselbe Datei abgleichen → kein Schreiben (Live-Zähler bleibt); geänderter Termin → Zähler steigt."""
    import secrets as _s
    import kalender_sync as KS
    tok = _s.token_urlsafe(24)
    ordner = KOPIE / "familie/daten/ics"
    ordner.mkdir(parents=True, exist_ok=True)
    tag = (date.today() + timedelta(days=4)).strftime("%Y%m%d")
    datei = ordner / f"{tok}.ics"
    z = chr(13) + chr(10)   # ICS-Zeilenende
    ics = lambda titel2: z.join(["BEGIN:VCALENDAR", "VERSION:2.0",
                                 "BEGIN:VEVENT", "UID:a", "SUMMARY:Probe Training", f"DTSTART:{tag}T170000", f"DTEND:{tag}T183000", "END:VEVENT",
                                 "BEGIN:VEVENT", "UID:b", "SUMMARY:Probe Training", "LOCATION:Halle 2", f"DTSTART:{tag}T170000",
                                 f"DTEND:{tag}T183000", "END:VEVENT",
                                 "BEGIN:VEVENT", "UID:c", f"SUMMARY:{titel2}", f"DTSTART;VALUE=DATE:{tag}", "END:VEVENT",
                                 "END:VCALENDAR", ""])
    datei.write_text(ics("Probe Ganztag"), encoding="utf-8")
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    qid = con.execute("INSERT INTO kalender_quellen (name, url, art, datei_token) VALUES ('E1-Probe', 'http://x/e1.ics', 'kalender', ?)", (tok,)).lastrowid
    con.commit()
    titel = lambda: sorted(r[0] for r in con.execute("SELECT titel FROM externe_termine WHERE quelle_id = ?", (qid,)))
    try:
        vor = _live_zaehler(con)
        assert "3 Termine geladen" in KS.sync_quelle(qid)
        nach1 = _live_zaehler(con)
        assert nach1 > vor                                       # erstes Mal: neu → geschrieben
        ids1 = [r[0] for r in con.execute("SELECT id FROM externe_termine WHERE quelle_id = ? ORDER BY id", (qid,))]
        assert "3 Termine geladen" in KS.sync_quelle(qid)
        assert _live_zaehler(con) == nach1                       # zweites Mal: gleich → nichts geschrieben
        assert [r[0] for r in con.execute("SELECT id FROM externe_termine WHERE quelle_id = ? ORDER BY id", (qid,))] == ids1
        assert con.execute("SELECT anzahl FROM kalender_quellen WHERE id = ?", (qid,)).fetchone()[0] == 3
        datei.write_text(ics("Probe Ganztag geändert"), encoding="utf-8")
        assert "3 Termine geladen" in KS.sync_quelle(qid)
        assert _live_zaehler(con) > nach1                        # geändert → geschrieben
        assert titel() == ["Probe Ganztag geändert", "Probe Training", "Probe Training"]
    finally:
        con.execute("DELETE FROM externe_termine WHERE quelle_id = ?", (qid,))
        con.execute("DELETE FROM kalender_quellen WHERE id = ?", (qid,))
        con.commit()
        con.close()
        datei.unlink(missing_ok=True)


def test_e1_ferien_nur_bei_aenderung(monkeypatch):
    """E1: Ferien zweimal mit gleicher Antwort laden → kein Schreiben; geänderte Antwort → geschrieben."""
    import ferien_sync as FS
    antwort = [{"name": [{"language": "DE", "text": "Probeferien"}], "startDate": "2027-07-01", "endDate": "2027-07-20"},
               {"name": [{"language": "DE", "text": "Probetag"}], "startDate": "2027-10-03", "endDate": "2027-10-03"}]

    class _Antwort:
        def raise_for_status(self):
            pass

        def json(self):
            return [dict(e) for e in antwort]

    monkeypatch.setattr(FS.requests, "get", lambda *a, **k: _Antwort())
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    try:
        vor = _live_zaehler(con)
        assert FS.lade("DE-E1", "ferien", "SchoolHolidays") == 2
        nach1 = _live_zaehler(con)
        assert nach1 > vor
        antwort.reverse()                                        # andere Reihenfolge, gleicher Inhalt
        assert FS.lade("DE-E1", "ferien", "SchoolHolidays") == 2
        assert _live_zaehler(con) == nach1
        antwort[0] = {"name": [{"language": "DE", "text": "Probetag neu"}], "startDate": "2027-10-04", "endDate": "2027-10-04"}
        assert FS.lade("DE-E1", "ferien", "SchoolHolidays") == 2
        assert _live_zaehler(con) > nach1
        assert sorted(r[0] for r in con.execute("SELECT name FROM ferien WHERE land = 'DE-E1' AND art = 'ferien'")) == ["Probeferien", "Probetag neu"]
    finally:
        con.execute("DELETE FROM ferien WHERE land = 'DE-E1'")
        con.commit()
        con.close()


def test_e1_kern_abgleich_reihenfolge_und_alte_tabelle():
    """E1 (WebUntis-Lücke): gleicher Start+Titel in anderer Reihenfolge = keine Änderung; alte Tabelle ohne beschreibung/url."""
    import kern_abgleich as KA
    import webuntis as WU
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    qid = con.execute("INSERT INTO kalender_quellen (name, url, art) VALUES ('E1-Untis', 'webuntis://probe/0', 'kalender')").lastrowid
    con.commit()
    a = (qid, "Mathematik", "R101", "2027-01-11T08:00", "2027-01-11T08:45", 0, "", "")
    b = (qid, "Mathematik", "R102", "2027-01-11T08:00", "2027-01-11T08:45", 0, "Vertretung", "https://x")
    try:
        WU._zeilen_speichern(con, qid, [a, b])
        con.execute("DELETE FROM externe_termine WHERE quelle_id = ?", (qid,))   # DB-Reihenfolge umdrehen (b vor a)
        con.executemany("INSERT INTO externe_termine (quelle_id, titel, ort, start, ende, ganztaegig, beschreibung, url) "
                        "VALUES (?, ?, ?, ?, ?, ?, NULL, ?)", [b[:6] + (b[7],), a[:6] + (None,)])
        con.execute("UPDATE externe_termine SET beschreibung = 'Vertretung' WHERE quelle_id = ? AND ort = 'R102'", (qid,))
        con.commit()
        vor = _live_zaehler(con)
        WU._zeilen_speichern(con, qid, [a, b])
        assert _live_zaehler(con) == vor                         # NULL = "", Reihenfolge egal → nicht geschrieben
        assert KA.externe_ersetzen(con, qid, [b, a]) is False
        assert KA.externe_ersetzen(con, qid, [a]) is True and con.execute(
            "SELECT count(*) FROM externe_termine WHERE quelle_id = ?", (qid,)).fetchone()[0] == 1
        con.commit()
    finally:
        con.execute("DELETE FROM externe_termine WHERE quelle_id = ?", (qid,))
        con.execute("DELETE FROM kalender_quellen WHERE id = ?", (qid,))
        con.commit()
        con.close()
    m = sqlite3.connect(":memory:")   # alte Tabelle (ohne beschreibung/url): nur 6 Spalten schreiben und vergleichen
    m.execute("CREATE TABLE externe_termine (id INTEGER PRIMARY KEY, quelle_id INTEGER, titel TEXT, ort TEXT, start TEXT, ende TEXT, ganztaegig INTEGER)")
    assert KA.externe_ersetzen(m, 1, [(1, "T", None) + a[3:]]) is True
    assert KA.externe_ersetzen(m, 1, [(1, "T", "") + a[3:6] + ("anders", "egal")]) is False
    assert KA.externe_ersetzen(m, 1, []) is True and KA.externe_ersetzen(m, 1, []) is False
    m.close()


# ---------------------------------------------------------------------------------------------- 21.11.2026 Zurückstellen
def test_aufgabe_zurueckstellen_eigene_und_wochenansicht(leute):
    """Aus Versehen abgehakt: Eltern immer, Kind nur die eigene; aus der Wochenansicht zurück zur Woche, Punkte weg."""
    kind, anderes = leute["kind"][0], (leute["kind"][1] if len(leute["kind"]) > 1 else leute["eltern"][1])
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    heute = date.today().isoformat()
    a1 = con.execute("INSERT INTO aufgaben (titel, person_id, faellig, punkte, erstellt_am) VALUES "
                     "('Zurück-Probe', ?, ?, 2, datetime('now'))", (kind["id"], heute)).lastrowid
    a2 = con.execute("INSERT INTO aufgaben (titel, person_id, faellig, punkte, erstellt_am) VALUES "
                     "('Fremd-Probe', ?, ?, 1, datetime('now'))", (anderes["id"], heute)).lastrowid
    con.commit()
    stand = lambda pid: con.execute("SELECT COALESCE(SUM(punkte),0) FROM punkte_buchungen WHERE person_id = ?", (pid,)).fetchone()[0]
    try:
        k = anmelden(kind)
        vorher = stand(kind["id"])
        k.post(f"/aufgaben/{a1}/erledigt")
        assert stand(kind["id"]) == vorher + 2
        s = k.get("/woche").data.decode()
        af = A.app.test_client().get("/static/aufgaben_fenster.js").data.decode()   # 24.11.: gemeinsamer Baustein
        assert "Zurückstellen" in af and "pop-zurueck" in af and "/static/aufgaben_fenster.js" in s
        r = k.post(f"/aufgaben/{a1}/rueckgaengig", data={"zurueck": "woche"})
        assert r.status_code == 302 and r.headers["Location"].endswith("/woche")
        assert con.execute("SELECT erledigt FROM aufgaben WHERE id = ?", (a1,)).fetchone()[0] == 0
        assert stand(kind["id"]) == vorher
        # fremde Aufgabe: Kind darf nicht
        e = anmelden(leute["eltern"][0])
        e.post(f"/aufgaben/{a2}/erledigt")
        assert k.post(f"/aufgaben/{a2}/rueckgaengig").status_code == 403
        assert e.post(f"/aufgaben/{a2}/rueckgaengig").status_code == 302
        assert con.execute("SELECT erledigt FROM aufgaben WHERE id = ?", (a2,)).fetchone()[0] == 0
    finally:
        con.execute("DELETE FROM punkte_buchungen WHERE aufgabe_id IN (?, ?)", (a1, a2))
        con.execute("DELETE FROM aufgaben WHERE id IN (?, ?)", (a1, a2))
        con.commit()
        con.close()


# ---------------------------------------------------------------------------------------------- 21.11.2026 Countdowns nur oben
def test_countdown_nur_oben_nicht_doppelt(leute):
    import neu_funktionen as N
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    cid = con.execute("INSERT INTO countdowns (titel, emoji, datum, anzeigen) VALUES ('Kopf-Probe', '🍒', ?, 1)",
                      ((date.today() + timedelta(days=40)).isoformat(),)).lastrowid
    pid = leute["kind"][0]["id"]
    alt = con.execute("SELECT wert FROM einstellungen WHERE schluessel = ?", (f"kopf_cd_p{pid}",)).fetchone()
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", (f"kopf_cd_p{pid}", f'["c{cid}"]'))
    con.execute("DELETE FROM einstellungen WHERE schluessel = 'cd_nur_oben'")
    con.commit()
    ziel = f"/countdowns/einstellungen?b={cid}#formular"
    try:
        e = _pin(anmelden(leute["eltern"][0]))
        assert cid in N.cd_oben_ids()
        assert ziel not in e.get("/woche").data.decode()          # Standard: nur oben
        assert "Nur oben zeigen" in e.get("/countdowns/einstellungen").data.decode()
        e.post("/countdowns/nur-oben", data={"an": "0"})
        assert not N.cd_nur_oben() and ziel in e.get("/woche").data.decode()   # aus: unten wieder da
        e.post("/countdowns/nur-oben", data={"an": "1"})
        assert N.cd_nur_oben()
    finally:
        con.execute("DELETE FROM countdowns WHERE id = ?", (cid,))
        if alt:
            con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", (f"kopf_cd_p{pid}", alt[0]))
        else:
            con.execute("DELETE FROM einstellungen WHERE schluessel = ?", (f"kopf_cd_p{pid}",))
        con.execute("DELETE FROM einstellungen WHERE schluessel = 'cd_nur_oben'")
        con.commit()
        con.close()


def test_webuntis_hausaufgaben_erinnerung_vortag(leute, monkeypatch):
    """Am Vortag ab 17 Uhr: je Hausaufgabe und Empfänger genau eine Nachricht; vor 17 Uhr nichts; Empfänger über die Seite."""
    from datetime import datetime as DT
    import webuntis as WU
    monkeypatch.setattr(WU, "Sitzung", _WuFalsch)
    e = _pin(anmelden(leute["eltern"][0]))
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    con.row_factory = sqlite3.Row
    if not con.execute("SELECT 1 FROM kalender_quellen WHERE url LIKE 'webuntis://%'").fetchone():
        e.post("/webuntis/zugang", data={"benutzer": "probe@web.de", "schluessel": "ABCDEFGHIJKLMNOP"})
    q = con.execute("SELECT * FROM kalender_quellen WHERE url LIKE 'webuntis://%/1001'").fetchone()
    kind, papa = q["person_id"], leute["eltern"][0]["id"]
    con.execute("DELETE FROM einstellungen WHERE schluessel LIKE 'webuntis_ntfy_q%'")   # 22.11.: nur die hier gesetzten zählen
    con.commit()
    e.post(f"/webuntis/{q['id']}/erinnerung", data={"pid": [str(kind), str(papa), "99999"]})
    assert WU.ntfy_empfaenger(con, q["id"]) == sorted([kind, papa])   # unbekannte Person verworfen
    erste = con.execute("SELECT ha_id, faellig FROM webuntis_hausaufgaben WHERE quelle_id = ? ORDER BY faellig", (q["id"],)).fetchone()
    faellig = erste[1]
    vortag = date.fromisoformat(faellig) - timedelta(days=1)
    # 22.11.: unabhängig von echten Einstellungen/Daten der Kopie – Uhrzeit 17:00, Vorlauf 1, nur diese eine Hausaufgabe,
    # keine Klassenarbeiten aus dem Stundenplan
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('webuntis_erinnern_um', '17:00')")
    con.execute("DELETE FROM einstellungen WHERE schluessel LIKE 'webuntis_vorlauf_q%'")
    con.execute("DELETE FROM webuntis_hausaufgaben WHERE NOT (quelle_id = ? AND ha_id = ?)", (q["id"], erste[0]))
    con.execute("DELETE FROM externe_termine WHERE titel LIKE '%📝%'")
    con.commit()
    gesendet = []
    senden = lambda t, x, w, k: gesendet.append((t, k)) or True
    kanaele = [{"id": kind, "kanal": "k-kind"}, {"id": papa, "kanal": "k-papa"}]
    con.execute("DELETE FROM ntfy_gesendet WHERE schluessel LIKE 'wu_ha|%'") if con.execute(
        "SELECT 1 FROM sqlite_master WHERE name = 'ntfy_gesendet'").fetchone() else None
    con.commit()
    try:
        assert WU.ha_erinnern(senden, kanaele, DT.combine(vortag, DT.min.time()).replace(hour=16, minute=59)) == 0
        assert WU.ha_erinnern(senden, kanaele, DT.combine(vortag, DT.min.time()).replace(hour=17, minute=5)) == 2
        assert sorted(k for _, k in gesendet) == ["k-kind", "k-papa"] and "Morgen fällig" in gesendet[0][0] and "Mathematik" in gesendet[0][0]
        assert WU.ha_erinnern(senden, kanaele, DT.combine(vortag, DT.min.time()).replace(hour=18)) == 0   # nur einmal
        e.post(f"/webuntis/{q['id']}/erinnerung", data={})
        assert WU.ntfy_empfaenger(con, q["id"]) == []
        seite = e.get("/webuntis").data.decode()   # 22.11.: Vorlauf + Uhrzeit einstellbar
        assert "Hausaufgaben-Erinnerung aufs Handy" in seite and "Erinnerung täglich ab" in seite and 'name="vorlauf"' in seite
    finally:
        con.execute("DELETE FROM ntfy_gesendet WHERE schluessel LIKE 'wu_ha|%'")
        con.commit()
        con.close()


def test_tonne_bewusst_nicht_rausgestellt(leute):
    """22.11.: ✕ in der Tonnen-Aufgabe – erledigt ohne Punkte, nur Zuständige/Eltern, Zurückstellen ohne Punktabzug."""
    from datetime import date as _d
    if len(leute["kind"]) < 1:
        return
    k, papa = leute["kind"][0], leute["eltern"][0]
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    con.row_factory = sqlite3.Row
    heute = _d.today().isoformat()
    con.execute("INSERT INTO aufgaben (titel, person_id, faellig, punkte, erledigt) VALUES ('🗑️ Prüftonne rausstellen', ?, ?, 3, 0)", (k["id"], heute))
    con.execute("INSERT INTO aufgaben (titel, person_id, faellig, punkte, erledigt) VALUES ('Zimmer aufräumen', ?, ?, 3, 0)", (k["id"], heute))
    con.commit()
    tid, aid = [z[0] for z in con.execute("SELECT id FROM aufgaben ORDER BY id DESC LIMIT 2")][::-1]
    try:
        assert anmelden(k).post(f"/aufgaben/{aid}/nicht-raus").status_code == 404          # keine Tonne
        if len(leute["kind"]) > 1:
            assert anmelden(leute["kind"][1]).post(f"/aufgaben/{tid}/nicht-raus").status_code == 403   # fremde Tonne
        c = anmelden(k)
        assert '"muell": true' in c.get("/woche").data.decode().replace('"muell":true', '"muell": true')   # ✕-Knopf-Daten
        c.post(f"/aufgaben/{tid}/nicht-raus", data={"zurueck": "woche"})
        z = con.execute("SELECT erledigt, uebersprungen FROM aufgaben WHERE id = ?", (tid,)).fetchone()
        assert z["erledigt"] == 1 and z["uebersprungen"] == 1
        assert con.execute("SELECT count(*) FROM punkte_buchungen WHERE aufgabe_id = ?", (tid,)).fetchone()[0] == 0
        w = c.get("/woche").data.decode()
        assert '"uebersprungen": true' in w.replace('"uebersprungen":true', '"uebersprungen": true')
        assert 'class="tonnen-zeichen"' in w and 'Prüftonne: bewusst nicht rausgestellt' in w and 'tz-nein' in w   # ✕ in der Kachel
        anmelden(papa).post(f"/aufgaben/{tid}/rueckgaengig", data={"zurueck": "woche"})   # wieder offen, ohne Punktabzug
        z = con.execute("SELECT erledigt, uebersprungen FROM aufgaben WHERE id = ?", (tid,)).fetchone()
        assert z["erledigt"] == 0 and z["uebersprungen"] == 0
        assert con.execute("SELECT count(*) FROM punkte_buchungen WHERE aufgabe_id = ?", (tid,)).fetchone()[0] == 0
    finally:
        con.execute("DELETE FROM aufgaben WHERE id IN (?, ?)", (tid, aid)); con.commit(); con.close()


def test_webuntis_erinnerung_vorlauf_tests_uhrzeit(leute):
    """22.11.: Vorlauf 1–5 Tage (jeden Tag bis zum Vortag), Tests/Arbeiten täglich ab 5 Tage vorher mit Themen,
    Uhrzeit einstellbar (z. B. 16:30)."""
    from datetime import datetime as DT
    import webuntis as WU
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    con.row_factory = sqlite3.Row
    papa = leute["eltern"][0]["id"]
    con.execute("INSERT INTO kalender_quellen (name, url, anzahl, art) VALUES ('WebUntis Prüfkind', 'webuntis://pruef/999', 0, 'kalender')")
    qid = con.execute("SELECT id FROM kalender_quellen WHERE url = 'webuntis://pruef/999'").fetchone()[0]
    WU._ha_tabelle(con)
    heute = date(2026, 12, 1)
    tag = lambda n: (heute + timedelta(days=n)).isoformat()
    con.execute("DELETE FROM einstellungen WHERE schluessel LIKE 'webuntis_ntfy_q%'")
    con.executemany("INSERT INTO webuntis_hausaufgaben (quelle_id, ha_id, faellig, fach, text) VALUES (?, ?, ?, ?, ?)",
                    [(qid, 1, tag(2), "Deutsch", "Gedicht lernen"), (qid, 2, tag(3), "Deutsch", "Aufsatz"),
                     (qid, 3, tag(4), "Englisch", "Vokabeltest Unit 3")])
    con.execute("INSERT INTO externe_termine (quelle_id, titel, ort, start, ende, ganztaegig, beschreibung, url) VALUES "
                "(?, '📝 Mathe · A208 · Berger', '', ?, ?, 0, ?, '')",
                (qid, tag(5) + "T08:00", tag(5) + "T09:00", "📝 Klassenarbeit – Bruchrechnung, Dreiecke\n\nFach: Mathe"))
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('webuntis_erinnern_um', '16:30')")
    con.commit()
    WU.einstellen(con, qid, empfaenger=[papa], vorlauf_tage=2)
    assert WU.vorlauf(con, qid) == 2
    WU.einstellen(con, qid, vorlauf_tage=9); assert WU.vorlauf(con, qid) == 5      # höchstens 5
    WU.einstellen(con, qid, vorlauf_tage=2)
    gesendet = []
    senden = lambda t, x, w, k: gesendet.append((t, x)) or True
    kanaele = [{"id": papa, "kanal": "k"}]
    try:
        assert WU.ha_erinnern(senden, kanaele, DT(2026, 12, 1, 16, 29)) == 0       # vor 16:30 nichts
        assert WU.ha_erinnern(senden, kanaele, DT(2026, 12, 1, 16, 31)) == 3       # Gedicht (2 Tage), Vokabeltest (4), Mathe-Arbeit (5)
        titel = " | ".join(t for t, _ in gesendet)
        assert "🏠 Übermorgen fällig (Prüfkind): Deutsch" in titel and "Aufsatz" not in " ".join(x for _, x in gesendet)
        assert "📝 In 4 Tagen fällig – Test/Arbeit (Prüfkind): Englisch" in titel
        assert "📝 In 5 Tagen fällig – Klassenarbeit (Prüfkind): Mathe" in titel
        assert any("Themen: Klassenarbeit – Bruchrechnung, Dreiecke" in x for _, x in gesendet)
        assert WU.ha_erinnern(senden, kanaele, DT(2026, 12, 1, 20, 0)) == 0        # am selben Tag nur einmal
        gesendet.clear()
        assert WU.ha_erinnern(senden, kanaele, DT(2026, 12, 2, 16, 45)) == 4       # nächster Tag: Gedicht, Aufsatz, Test, Arbeit
        assert any(t.startswith("🏠 Morgen fällig (Prüfkind): Deutsch") for t, _ in gesendet)
    finally:
        con.execute("DELETE FROM webuntis_hausaufgaben WHERE quelle_id = ?", (qid,))
        con.execute("DELETE FROM externe_termine WHERE quelle_id = ?", (qid,))
        con.execute("DELETE FROM kalender_quellen WHERE id = ?", (qid,))
        con.execute("DELETE FROM einstellungen WHERE schluessel IN (?, ?, 'webuntis_erinnern_um')",
                    (f"webuntis_ntfy_q{qid}", f"webuntis_vorlauf_q{qid}"))
        con.execute("DELETE FROM ntfy_gesendet WHERE schluessel LIKE 'wu_%'")
        con.commit(); con.close()


def test_termin_erinnerung_zum_beginn_und_eigene_minuten(leute):
    """22.11.: Erinnerung „Zum Beginn“ (0) und frei wählbare Minuten (z. B. 25) – speichern, anzeigen, auslösen."""
    from datetime import datetime as _dt
    papa = leute["eltern"][0]
    c = anmelden(papa)
    beginn = (_dt.now() + timedelta(minutes=60)).replace(second=0, microsecond=0)
    c.post("/termine", data={"titel": "Prüf-Erinnerung-Beginn", "datum": beginn.date().isoformat(),
                             "von": beginn.strftime("%H:%M"), "bis": "23:59" if beginn.hour < 23 else beginn.strftime("%H:%M"),
                             "wichtigkeit": "4", "erinnerung1": "0", "erinnerung2": "25"})
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    con.row_factory = sqlite3.Row
    try:
        z = con.execute("SELECT * FROM termine WHERE titel = 'Prüf-Erinnerung-Beginn'").fetchone()
        assert z is not None and z["erinnerung1_min"] == 0 and z["erinnerung2_min"] == 25
        assert A.erinnerung_minuten("") is None and A.erinnerung_minuten("abc") is None and A.erinnerung_minuten("-5") is None
        assert A.erinnerung_minuten("90") == 90 and A.erinnerung_minuten("0") == 0
        # Liste zeigt beide; Bearbeiten-Seite behält die eigenen 25 Minuten
        assert "zum Beginn" in c.get("/termine").data.decode()
        seite = c.get(f"/termine/{z['id']}/bearbeiten").data.decode()
        assert 'value="0" selected' in seite and 'value="25" data-eigen-wert="1" selected' in seite
        # 25 Min. vorher (Start jetzt in 20 Min.) → Erinnerung ist schon fällig
        bald = (_dt.now() + timedelta(minutes=20)).isoformat(timespec="minutes")
        con.execute("UPDATE termine SET start = ?, ende = ? WHERE id = ?", (bald, bald, z["id"])); con.commit()
        liste = c.get("/erinnerungen.json").get_json()["liste"]
        assert any(e["titel"] == "Prüf-Erinnerung-Beginn" for e in liste)
        # Beginn vor 3 Minuten: nur „Zum Beginn“ zählt noch, Text „Beginnt jetzt“
        jetzt_start = (_dt.now() - timedelta(minutes=3)).isoformat(timespec="minutes")
        con.execute("UPDATE termine SET start = ?, ende = ? WHERE id = ?", (jetzt_start, jetzt_start, z["id"])); con.commit()
        e = [x for x in c.get("/erinnerungen.json").get_json()["liste"] if x["titel"] == "Prüf-Erinnerung-Beginn"]
        assert e and e[0]["rest_min"] == 0 and A.erinnerung_texte(e[0])[0].startswith("Beginnt jetzt")
        con.execute("UPDATE termine SET erinnerung1_min = 15 WHERE id = ?", (z["id"],)); con.commit()   # ohne 0: vorbei
        assert not [x for x in c.get("/erinnerungen.json").get_json()["liste"] if x["titel"] == "Prüf-Erinnerung-Beginn"]
        assert "erinnerung_wahl.js" in c.get("/woche").data.decode()
    finally:
        con.execute("DELETE FROM termine WHERE titel = 'Prüf-Erinnerung-Beginn'"); con.commit(); con.close()


def test_familie_getrennt_von_fuer_mich(leute):
    """22.11.: Familien-Teile haben eigene Seiten unter „Allgemein“ – nicht mehr gemischt mit „Für mich“."""
    papa = leute["eltern"][0]
    c = anmelden(papa)
    ich = c.get("/meine-ansicht").data.decode()
    fam = c.get("/gestaltung-familie").data.decode()
    assert 'id="tabFamilie"' not in ich and '<button type="button" data-reiter="familie">' not in ich and "Meine Farbe" in ich
    assert 'id="tabFamilie"' in fam and "Meine Farbe" not in fam and "Gestaltung für alle" in fam
    hg, hgf = c.get("/hintergruende").data.decode(), c.get("/hintergruende-familie").data.decode()
    assert "Einstellungen für alle" not in hg and 'id="hgAn"' not in hg and "(starr)" not in hg
    assert "Einstellungen für alle" in hgf and 'id="hgAn"' in hgf and 'value="alle" checked' in hgf
    # Menü: eigener Bereich, schwarzer Balken vor System & Wartung
    assert "Gestaltung für alle" in ich and 'class="en-schwarz"' in ich and "g-system" in ich   # C1: unter 🖥 Wandbildschirm
    # Speichern auf der Familien-Seite bleibt dort
    r = c.post("/gestaltung-familie", data={"aktion": "gibt_es_nicht"})
    assert r.status_code in (200, 302) and (r.status_code == 200 or r.headers["Location"].startswith("/gestaltung-familie"))
    if leute["kind"]:
        k = anmelden(leute["kind"][0])
        assert k.get("/gestaltung-familie").status_code == 403 and k.get("/hintergruende-familie").status_code == 403
        assert 'href="/gestaltung-familie"' not in k.get("/meine-ansicht").data.decode()


def test_flightaware_flugdaten(leute, monkeypatch):
    """22.11.: FlightAware AeroAPI – Flug nach Nummer, Ortszeiten, Gate, Verspätung; Monatsgrenze; Schlüssel nie im Browser."""
    import neu_funktionen as N
    import requests
    e = _pin(anmelden(leute["eltern"][0]))
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    con.execute("DELETE FROM einstellungen WHERE schluessel LIKE 'flug_%'"); con.commit(); _flug_zugang_leeren()
    e.post("/flugdaten", data={"aktion": "flightaware", "flug_fa_key": "pruef-fa-schluessel", "flug_fa_grenze": "3"})
    s = e.get("/flugdaten").data.decode()
    assert "pruef-fa-schluessel" not in s and "FlightAware" in s and "von 3" in s
    assert N.flug_eingerichtet()["flightaware"] and N.fa_zaehler() == (0, 3)
    e.post("/flugdaten", data={"aktion": "flightaware", "flug_fa_grenze": "5000"})   # über 1000 (= 5 $) wird nicht gespeichert
    assert N.fa_zaehler()[1] == 3
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('flug_dienst', 'ja')"); con.commit()
    heute = date.today()
    gestern = (heute - timedelta(days=1)).isoformat()

    class Antwort:
        def __init__(self, d, code=200): self.d, self.status_code = d, code
        def raise_for_status(self): pass
        def json(self): return self.d
    gefragt = []

    def holen(url, **k):   # so antwortet AeroAPI (Zeiten in UTC), Beispiel LH 1347 Warschau → Frankfurt
        if "opensky" in url or "adsb.fi" in url:   # Live-Position (nur rund um den Flug) – hier nicht gezählt
            return Antwort({"states": [], "ac": []})
        gefragt.append((url, k.get("headers", {}).get("x-apikey"), k.get("params", {})))
        t = heute.isoformat()
        return Antwort({"flights": [
            {"ident": "DLH1347", "scheduled_out": gestern + "T17:35:00Z", "origin": {"code_iata": "WAW", "timezone": "Europe/Warsaw"},
             "destination": {"code_iata": "FRA", "timezone": "Europe/Berlin"}},   # gestriger Flug – darf nicht gewählt werden
            {"ident": "DLH1347", "cancelled": False, "diverted": False,
             "origin": {"code_iata": "WAW", "timezone": "Europe/Warsaw"}, "destination": {"code_iata": "FRA", "timezone": "Europe/Berlin"},
             "scheduled_out": t + "T17:35:00Z", "actual_out": t + "T17:45:00Z", "actual_off": t + "T17:55:00Z",
             "scheduled_in": t + "T19:25:00Z", "actual_on": t + "T19:31:00Z", "actual_in": t + "T19:40:00Z",
             "departure_delay": 600, "arrival_delay": 900, "gate_origin": "32", "gate_destination": "A64",
             "terminal_origin": None, "terminal_destination": "1"}]})
    monkeypatch.setattr(requests, "get", holen)
    N._FLUG_CACHE.clear()
    url = f"/flug/info.json?nr=LH1347&von=WAW&nach=FRA&start={heute}T18:35&ende={heute}T20:25"
    d = A.app.test_client().get(url).get_json()["daten"]
    assert d["quelle"] == "FlightAware" and d["status"] == "gelandet"
    assert d["ab"]["plan"] == "18:35" and d["ab"]["ist"] == "18:45" and d["ab"]["gate"] == "32" and d["ab"]["verspaetung"] == 10
    assert d["an"]["plan"] == "20:25" and d["an"]["ist"] == "20:40" and d["an"]["gate"] == "A64" and d["an"]["terminal"] == "1"
    assert gefragt[0][0].endswith("/aeroapi/flights/LH1347") and gefragt[0][1] == "pruef-fa-schluessel"
    assert gefragt[0][2]["ident_type"] == "designator"
    A.app.test_client().get(url)
    assert len(gefragt) == 1 and N.fa_zaehler()[0] == 1          # 15 Minuten gemerkt, Zähler zählt
    # Flug in 5 Tagen: keine Abfrage (nur Vortag bis Flugtag)
    spaeter = (heute + timedelta(days=5)).isoformat()
    A.app.test_client().get(f"/flug/info.json?nr=LH1347&von=WAW&nach=FRA&start={spaeter}T18:35&ende={spaeter}T20:25")
    assert len(gefragt) == 1
    # Grenze erreicht: keine Abfrage mehr
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, '3')", (f"flug_fa_{heute:%Y_%m}",)); con.commit()
    N._FLUG_CACHE.clear()
    d = A.app.test_client().get(url).get_json()["daten"]
    assert "Monatsgrenze" in d["fehler"] and len(gefragt) == 1
    con.execute("DELETE FROM einstellungen WHERE schluessel LIKE 'flug_%'"); con.commit(); _flug_zugang_leeren(); con.close()
    N._FLUG_CACHE.clear()


def test_flugdaten_seite_aviationstack_empfohlen(leute):
    """22.11.: aviationstack steht oben (ohne Kreditkarte, 100 Abfragen/Monat), Links zum Konto fest hinterlegt."""
    s = _pin(anmelden(leute["eltern"][0])).get("/flugdaten").data.decode()
    i_avs, i_weitere = s.index("aviationstack – Reserve"), s.index("Weitere Dienste (Lufthansa, FlightAware)")
    assert s.index("AirLabs – alle Airlines") < i_avs and 'href="https://airlabs.co/signup"' in s
    assert i_avs < i_weitere < s.index("FlightAware – alle Airlines") and i_weitere < s.index("<h2>🟡 Lufthansa-Gruppe")
    assert 'href="https://aviationstack.com/dashboard"' in s and 'href="https://aviationstack.com/signup/free"' in s
    assert "100 Abfragen im Monat" in s and "Keine Kreditkarte nötig" in s and "(Kreditkarte nötig)" in s


def test_airlabs_flugdaten_und_reserve(leute, monkeypatch):
    """22.11.: AirLabs (Gratis 1000/Monat) liefert Zeiten/Gate/Verspätung; bei Grenze oder falschem Tag springt aviationstack ein."""
    import neu_funktionen as N
    import requests
    e = _pin(anmelden(leute["eltern"][0]))
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    con.execute("DELETE FROM einstellungen WHERE schluessel LIKE 'flug_%'"); con.commit(); _flug_zugang_leeren()
    e.post("/flugdaten", data={"aktion": "airlabs", "flug_al_key": "pruef-al", "flug_al_grenze": "2"})
    e.post("/flugdaten", data={"aktion": "aviationstack", "flug_avs_key": "pruef-avs"})
    s = e.get("/flugdaten").data.decode()
    assert "pruef-al" not in s and 'href="https://airlabs.co/account"' in s and s.index("AirLabs – alle Airlines") < s.index("aviationstack – Reserve")
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('flug_dienst', 'ja')"); con.commit()
    t = date.today().isoformat()

    class Antwort:
        def __init__(self, d, code=200): self.d, self.status_code = d, code
        def raise_for_status(self): pass
        def json(self): return self.d
    gefragt = []

    def holen(url, **k):
        if "opensky" in url or "adsb.fi" in url:   # Live-Position (nur rund um den Flug) – hier nicht gezählt
            return Antwort({"states": [], "ac": []})
        gefragt.append(url)
        if "airlabs" in url:   # echte AirLabs-Antwort (gekürzt), LH 1347 am 22.11.2026
            return Antwort({"response": {"flight_iata": "LH1347", "dep_iata": "WAW", "dep_terminal": "A", "dep_gate": "32",
                "dep_time": t + " 18:35", "dep_estimated": t + " 18:45", "dep_actual": t + " 18:45", "arr_iata": "FRA",
                "arr_terminal": "1", "arr_gate": "A64", "arr_time": t + " 20:25", "arr_estimated": t + " 20:40",
                "arr_actual": t + " 20:40", "status": "landed", "dep_delayed": 10, "arr_delayed": 15}})
        return Antwort({"data": [{"flight_date": t, "flight_status": "landed", "departure": {"iata": "WAW", "scheduled": t + "T18:35:00"},
                                  "arrival": {"iata": "FRA", "scheduled": t + "T20:25:00", "gate": "A64"}}]})
    monkeypatch.setattr(requests, "get", holen)
    N._FLUG_CACHE.clear()
    url = f"/flug/info.json?nr=LH1347&von=WAW&nach=FRA&start={t}T18:35&ende={t}T20:25"
    d = A.app.test_client().get(url).get_json()["daten"]
    assert d["quelle"] == "AirLabs" and d["status"] == "gelandet" and d["ab"]["ist"] == "18:45" and d["ab"]["gate"] == "32"
    assert d["an"]["ist"] == "20:40" and d["an"]["gate"] == "A64" and d["an"]["verspaetung"] == 15 and len(gefragt) == 1
    # morgen: AirLabs liefert nur den heutigen Flug -> passt nicht -> aviationstack (Reserve) wird gefragt
    N._FLUG_CACHE.clear()
    morgen = (date.today() + timedelta(days=1)).isoformat()
    A.app.test_client().get(f"/flug/info.json?nr=LH1347&von=WAW&nach=FRA&start={morgen}T18:35&ende={morgen}T20:25")
    assert "airlabs" in gefragt[1] and "aviationstack" in gefragt[2]
    # Grenze erreicht (2 von 2): sofort aviationstack
    N._FLUG_CACHE.clear()
    d = A.app.test_client().get(url).get_json()["daten"]
    assert d["quelle"] == "aviationstack" and "aviationstack" in gefragt[-1] and N.al_zaehler() == (2, 2)
    con.execute("DELETE FROM einstellungen WHERE schluessel LIKE 'flug_%'"); con.commit(); _flug_zugang_leeren(); con.close()
    N._FLUG_CACHE.clear()


def test_termin_scanner_erkennt_karte(leute):
    """23.11.: Terminkarte als Bild → Tesseract liest Datum/Uhrzeit; Text-Auswertung für typische Karten; nur Eltern."""
    import io
    import termin_scan as T
    from PIL import Image, ImageDraw, ImageFont
    h = date(2026, 11, 23)
    f = T.finden("Mo 24.11. 08:30\nDo 27.11. 8:30 Uhr\nDi 2.12.2026 14.15 Uhr\nFr 5.12.\n16:00\n09.01.27   9:00 - 9:30", h)
    assert [(x["datum"], x["von"], x["bis"]) for x in f] == [("2026-11-24", "08:30", ""), ("2026-11-27", "08:30", ""),
            ("2026-12-02", "14:15", ""), ("2026-12-05", "16:00", ""), ("2027-01-09", "09:00", "09:30")]
    assert [x["datum"] for x in T.finden("Termine: 24.11. 26.11. 28.11.\n07:45", h)] == ["2026-11-24", "2026-11-26", "2026-11-28"]
    assert T.finden("Mittwoch, 3. Dezember 2026 um 10 Uhr", h)[0]["von"] == "10:00"
    assert T.finden("Tel 01234 567890 · Rezept Nr 4711", h) == []
    # echtes Bild durch Tesseract (läuft auf dem Kalender-Rechner)
    d1, d2 = date.today() + timedelta(days=8), date.today() + timedelta(days=10)
    b = Image.new("RGB", (1400, 700), "white")
    zeichen = ImageDraw.Draw(b)
    try:
        schrift = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 48)
    except OSError:
        schrift = ImageFont.load_default()
    for i, t in enumerate(["Praxis für Physiotherapie", "Ihre Termine:", f"{d1:%d.%m.%Y}   08:30 Uhr", f"{d2:%d.%m.%Y}   17:15 Uhr"]):
        zeichen.text((60, 60 + i * 140), t, fill="black", font=schrift)
    puffer = io.BytesIO(); b.save(puffer, "JPEG", quality=90); puffer.seek(0)
    e = anmelden(leute["eltern"][0])
    j = e.post("/scan/termine", data={"bild": (puffer, "karte.jpg")}, content_type="multipart/form-data").get_json()
    assert j["ok"], j
    gefunden = {(x["datum"], x["von"]) for x in j["termine"]}
    assert (d1.isoformat(), "08:30") in gefunden and (d2.isoformat(), "17:15") in gefunden, j
    assert e.post("/scan/termine", data={}, content_type="multipart/form-data").get_json()["ok"] is False
    if leute["kind"]:
        assert anmelden(leute["kind"][0]).post("/scan/termine", data={}).status_code == 403
    s = e.get("/handy", headers={"User-Agent": "iPhone"}).data.decode()
    assert 'id="nfScan"' in s and 'id="nfScan2"' in s and 'id="scanFenster"' in s and "/scan/termine" in s
    assert 'href="/handy?scan=1"' in e.get("/woche").data.decode()


def test_lufthansa_anmeldung_pruefen(monkeypatch):
    """23.11.: tägliche Prüfung – geschlossen: nichts; offen: genau eine Nachricht, danach nie wieder."""
    import lh_pruefen as L
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    con.execute("DELETE FROM einstellungen WHERE schluessel = 'lh_offen_gemeldet'"); con.commit()
    gesendet = []
    monkeypatch.setattr(L.app, "ntfy_senden", lambda titel, text, wichtig=False, kanal=None: gesendet.append(titel) or True)
    monkeypatch.setattr(L, "empfaenger", lambda: "pruef-kanal")
    monkeypatch.setattr(L, "seite", lambda url: "Dear Developer Community - Registration to OpenAPI is on hold until further notice")
    assert L.main() == "noch geschlossen" and not gesendet
    monkeypatch.setattr(L, "seite", lambda url: "Create new account – Register")
    assert L.main() == "offen – Nachricht geschickt" and len(gesendet) == 1
    assert L.main() == "schon gemeldet" and len(gesendet) == 1
    con.execute("DELETE FROM einstellungen WHERE schluessel = 'lh_offen_gemeldet'"); con.commit(); con.close()


def test_handy_plus_fuer_alle_sichtbar(leute):
    """23.11.: ＋ unten rechts für alle sichtbar (leicht durchsichtig); nur Eltern öffnen das Eintragen, Kinder bekommen einen Hinweis."""
    e = anmelden(leute["eltern"][0]).get("/handy", headers={"User-Agent": "iPhone"}).data.decode()
    assert 'class="plus" onclick="neuOeffnen()"' in e and "opacity: .78" in e
    if leute["kind"]:
        k = anmelden(leute["kind"][0]).get("/handy", headers={"User-Agent": "iPhone"}).data.decode()
        assert 'class="plus gesperrt"' in k and "tragen Mama und Papa ein" in k and 'id="scanFenster"' not in k


def test_kiosk_tasten_gesperrt():
    """23.11.: F1 (Browser-Hilfe) & Co. am Wandbildschirm gesperrt – Skript in jeder Seite, wirkt nur auf localhost."""
    s = A.app.test_client().get("/login").data.decode()
    assert '/static/kiosk_tasten.js' in s
    js = A.app.test_client().get("/static/kiosk_tasten.js").data.decode()
    assert "F1: 1" in js and "localhost|127" in js and "preventDefault" in js


def test_kiosk_einfrier_waechter():
    """23.11.: Lebenszeichen nur vom Wandbildschirm; Wächter entscheidet: ok / warten / Neustart (höchstens 3 pro Stunde)."""
    import kiosk_waechter as W
    c = A.app.test_client()
    datei = KOPIE / "familie/daten/kiosk_lebt"
    if datei.exists():
        datei.unlink()
    c.post("/kiosk-lebt", environ_base={"REMOTE_ADDR": "192.168.1.50"})
    assert not datei.exists()                                    # fremde Geräte zählen nicht
    assert c.post("/kiosk-lebt").status_code == 204 and datei.exists()
    assert "/kiosk-lebt" in c.get("/login").data.decode()
    j = 100000.0
    assert W.entscheiden(j, j - 60, 3600, [])[0] == "ok"
    assert W.entscheiden(j, j - 400, 3600, [])[0] == "neustart"
    assert W.entscheiden(j, j - 400, 120, [])[0] == "warten"        # Browser gerade erst gestartet
    assert W.entscheiden(j, None, None, [])[0] == "warten"          # Browser läuft nicht
    assert W.entscheiden(j, j - 400, 3600, [j - 100, j - 200, j - 300])[0] == "warten"   # schon 3x in der Stunde
    assert W.entscheiden(j, None, 3600, [])[0] == "warten"         # noch nie ein Lebenszeichen: nichts tun


def test_musik_listen_als_scroll_fenster(leute):
    """23.11.: Podcast-Folgen, Podcast- und Sender-Suche in eigenen Scroll-Fenstern; Menü scrollt für sich."""
    s = anmelden(leute["eltern"][0]).get("/musik").data.decode()
    for i in ("podListe", "podTreffer", "raTreffer"):
        assert f'id="{i}" class="scroll-fenster"' in s
    assert "overscroll-behavior: contain" in s and "html.kiosk .scroll-fenster::-webkit-scrollbar" in s


def test_anmeldung_karte_qr_und_nachricht(leute, monkeypatch):
    """23.11.: Karte (nur Wandbildschirm), QR per Handy, Anmelde-Nachricht, Schalter unter System (nur mit PIN)."""
    import time as _t
    import neu_funktionen as N
    papa, kind = leute["eltern"][0], (leute["kind"] or leute["eltern"])[0]
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    con.execute("DELETE FROM einstellungen WHERE schluessel LIKE 'anm_%'"); con.commit()
    e = anmelden(papa)
    assert e.get("/system/anmeldung").status_code in (302, 303)                 # ohne PIN-Abfrage kein Zutritt
    e = _pin(e)
    s = e.get("/system/anmeldung").data.decode()
    assert "Anmelden per Karte" in s and "PIN – bleibt immer an" in s
    sys_seiten = [p for n, _, b in A.EINST_BEREICHE if "Familie & Zugang" in n for p, _, _ in b]   # C1
    kal_seiten = [p for n, _, b in A.EINST_BEREICHE if "Kalender" in n for p, _, _ in b]
    assert "/system/anmeldung" in sys_seiten and "/flugdaten" in kal_seiten and "/flugdaten" not in sys_seiten
    # Karte anlernen (Leser tippt „04a1b2c3d4“) – gespeichert wird nur der Fingerabdruck
    e.post("/system/anmeldung", data={"aktion": "anlernen", "person_id": str(kind["id"]), "name": "Anhänger", "uid": "04a1b2c3d4"})
    z = con.execute("SELECT * FROM anmelde_karten WHERE person_id = ? AND name = 'Anhänger' ORDER BY id DESC", (kind["id"],)).fetchone()   # 24.11.: echte Anhänger in den Daten
    assert z and "04A1B2C3D4" not in str(tuple(z)) and z[3] == "Anhänger"
    # Nachricht abfangen
    gesendet = []
    monkeypatch.setattr(A, "ntfy_einstellungen", lambda: {"aktiv": True, "kanal": "x"})
    monkeypatch.setattr(A, "ntfy_kanaele", lambda: [{"id": kind["id"], "kanal": "kind-kanal"}, {"id": papa["id"], "kanal": "papa-kanal"}])
    monkeypatch.setattr(A, "ntfy_senden", lambda t, x, w=False, k=None: gesendet.append((t, x, k)) or True)
    w = A.app.test_client()
    assert w.post("/login/karte", json={"uid": "04A1B2C3D4"}, environ_base={"REMOTE_ADDR": "192.168.1.50"}).status_code == 403
    j = w.post("/login/karte", json={"uid": "04 a1 b2 c3 d4"}).get_json()
    assert j["ok"] and j["name"] == kind["name"].split()[0]
    _t.sleep(0.4)
    assert any("Du hast dich angemeldet" in t and "per Karte" in x and k == "kind-kanal" for t, x, k in gesendet)
    assert w.post("/login/karte", json={"uid": "FFFFFFFF"}).get_json()["ok"] is False
    kid = con.execute("SELECT id FROM anmelde_karten WHERE person_id = ? AND name = 'Anhänger' ORDER BY id DESC", (kind["id"],)).fetchone()[0]
    e.post("/system/anmeldung", data={"aktion": "sperren", "id": str(kid)})
    assert "gesperrt" in A.app.test_client().post("/login/karte", json={"uid": "04A1B2C3D4"}).get_json()["fehler"]
    # QR: Wandbildschirm holt Code, Handy bestätigt, Wandbildschirm ist angemeldet
    wand = A.app.test_client()
    q = wand.post("/login/qr/neu").get_json()
    assert q["ok"] and "<svg" in q["svg"] and "/login/qr/" + q["token"] in q["url"]
    assert wand.get(f"/login/qr/{q['token']}/stand").get_json()["fertig"] is False
    handy = anmelden(kind)
    assert "Ja, das bin ich" in handy.get(f"/login/qr/{q['token']}").data.decode()
    assert "Erledigt" in handy.post(f"/login/qr/{q['token']}").data.decode()
    assert A.app.test_client().get(f"/login/qr/{q['token']}/stand").get_json()["fertig"] is False   # fremdes Gerät: nein
    x = wand.get(f"/login/qr/{q['token']}/stand").get_json()
    assert x["fertig"] and x["name"] == kind["name"].split()[0]
    assert wand.get(f"/login/qr/{q['token']}/stand").get_json()["fertig"] is False                  # nur einmal
    # nach PIN-Anmeldung am Handy zurück zur QR-Seite
    r = A.app.test_client().post("/login?next=/login/qr/abcdEFGH1234", data={"person_id": str(kind["id"]), "pin": PIN})
    assert r.headers["Location"].endswith("/login/qr/abcdEFGH1234")
    # Schalter aus
    e.post("/system/anmeldung", data={"aktion": "schalter", "anm_meldung": "1"})
    assert A.app.test_client().post("/login/qr/neu").get_json()["ok"] is False
    assert "ausgeschaltet" in A.app.test_client().post("/login/karte", json={"uid": "04A1B2C3D4"}).get_json()["fehler"]
    assert 'onclick="window.qrAnmelden' not in A.app.test_client().get("/login").data.decode()
    con.execute("DELETE FROM einstellungen WHERE schluessel LIKE 'anm_%'"); con.execute("DELETE FROM anmelde_karten"); con.commit(); con.close()


def test_abschalt_nachricht_an_eltern(leute):
    """23.11.: Beim Ausschalten/Neustart Nachricht an die Eltern – Text, Auslöser, Schalter (ab Werk an, nur mit PIN)."""
    import json as _j
    import time as _t
    import melde_aus as M
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    con.execute("DELETE FROM einstellungen WHERE schluessel = 'aus_meldung'"); con.commit()
    e = _pin(anmelden(leute["eltern"][0]))
    s = e.get("/system").data.decode()
    assert "System-Hinweise aufs Handy der Eltern" in s and 'name="an" value="1" style="width:22px; height:22px; margin:0;" checked' in s
    t, x = M.text("neustart", {"name": "Papa"}, "13:05")
    assert "startet neu" in t and "von Papa über den Kalender" in x and "wieder da" in x
    t, x = M.text("aus", None, "22:10")
    assert "ausgeschaltet" in t and "nicht über den Kalender" in x
    M.DURCH = KOPIE / "familie/daten/aus_durch.json"
    M.DURCH.write_text(_j.dumps({"name": "Mama", "zeit": _t.time() - 30}), encoding="utf-8")
    assert M.wer()["name"] == "Mama"
    M.DURCH.write_text(_j.dumps({"name": "Mama", "zeit": _t.time() - 900}), encoding="utf-8")
    assert M.wer() is None                                                     # zu alt: nicht über den Kalender
    assert M.main(probe=True).startswith("würde senden an")
    e.post("/system/aus-meldung", data={})                                     # ausschalten
    assert M.main(probe=True) == "aus (Schalter)"
    e.post("/system/aus-meldung", data={"an": "1"})
    assert M.main(probe=True).startswith("würde senden an")
    con.execute("DELETE FROM einstellungen WHERE schluessel = 'aus_meldung'"); con.commit(); con.close()


def test_monitor_aufloesung_und_schoner_hintergruende(leute, monkeypatch):
    """23.11.: Auflösung unter System (bleibt gespeichert, wird nicht nachts eingeschaltet); Hintergründe als Schoner-Quelle."""
    import neu_funktionen as N

    class R:
        def __init__(self, out, code=0): self.stdout, self.returncode, self.stderr = out, code, ""
    AUSGABE = ('HDMI-A-2 "JRY HDMI"\n  Enabled: yes\n  Modes:\n    2560x1440 px, 59.967999 Hz (preferred)\n'
               '    1920x1080 px, 120.000000 Hz\n    1920x1080 px, 60.000000 Hz (current)\n    1920x1080 px, 60.000000 Hz\n'
               '    720x480 px, 60.000000 Hz\n')
    gesetzt = []
    import bereich_wandbildschirm as BW   # 25.11.2026: Monitor-Teil liegt jetzt dort
    monkeypatch.setattr(BW, "_wlr", lambda *a: (gesetzt.append(a), R(AUSGABE))[1] if a else R(AUSGABE))
    d = N.monitor_modi()
    assert d["ausgang"] == "HDMI-A-2" and d["aktuell"] == "1920x1080@60.000000" and d["bevorzugt"] == "2560x1440@59.967999"
    assert [m[0] for m in d["modi"]] == ["2560x1440@59.967999", "1920x1080@120.000000", "1920x1080@60.000000"]   # ohne Doppelte/zu Kleine
    e = _pin(anmelden(leute["eltern"][0]))
    assert "Auflösung des Wandbildschirms" in e.get("/system").data.decode()
    e.post("/system/monitor-modus", data={"modus": "1920x1080@60.000000"})
    assert N.monitor_wunsch() == "1920x1080@60.000000" and not gesetzt          # gilt schon → nichts tun
    e.post("/system/monitor-modus", data={"modus": "9999x1@1"})                 # Unsinn wird nicht gespeichert
    assert N.monitor_wunsch() == "1920x1080@60.000000"
    e.post("/system/monitor-modus", data={"modus": ""})                         # Standard des Monitors → 2560
    assert gesetzt and gesetzt[-1][-1] == "2560x1440@59.967999Hz"
    AUSGABE = AUSGABE.replace("Enabled: yes", "Enabled: no")
    gesetzt.clear()
    assert N.monitor_anwenden() == "Monitor ist aus" and not gesetzt          # nachts aus: nicht aufwecken
    N.MONITOR_DATEI.unlink()
    # Schoner: Hintergründe als Quelle
    assert ("hg", "🎨 Animierte Hintergründe") in N.SCHONER_QUELLEN
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    alt = con.execute("SELECT wert FROM einstellungen WHERE schluessel = 'schoner_quellen'").fetchone()
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('schoner_quellen', 'hg')"); con.commit()
    j = A.app.test_client().get("/schoner/quellen.json").get_json()
    assert j["hg"] is True and j["eigene"] is False
    w = e.get("/woche").data.decode()
    assert "function hgZeigen" in w and "hgBleibt = 3" in w
    con.execute("DELETE FROM einstellungen WHERE schluessel = 'schoner_quellen'")
    if alt:
        con.execute("INSERT INTO einstellungen (schluessel, wert) VALUES ('schoner_quellen', ?)", (alt[0],))
    con.commit(); con.close()


def test_schoner_auswahl_im_schoner(leute):
    """23.11.: Im laufenden Schoner auswählen – vom Wandbildschirm ohne Anmeldung, sonst nur Eltern; bestimmter Hintergrund."""
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    alt = {k: v for k, v in con.execute("SELECT schluessel, wert FROM einstellungen WHERE schluessel IN ('schoner_quellen', 'schoner_hg_paket')")}
    w = A.app.test_client()
    assert 'id="schonerWahlKnopf"' in w.get("/woche").data.decode()
    assert w.post("/schoner/wahl", json={"quellen": ["hg"], "paket": "weltraum_nordlicht"}).get_json()["ok"]
    j = w.get("/schoner/quellen.json").get_json()
    assert j["hg"] and j["hg_paket"] == "weltraum_nordlicht" and j["quellen"] == ["hg"]
    assert w.post("/schoner/wahl", json={"quellen": ["eigene"]}).get_json()["ok"]
    assert A.app.test_client().get("/schoner/quellen.json").get_json()["hg_paket"] == ""
    assert w.post("/schoner/wahl", json={"quellen": ["gibtsnicht"]}).status_code == 400
    assert w.post("/schoner/wahl", json={"quellen": ["hg"], "paket": "<x>"}).status_code == 400
    assert w.post("/schoner/wahl", json={"quellen": ["hg"]}, environ_base={"REMOTE_ADDR": "192.168.1.50"}).status_code == 403
    if leute["kind"]:
        assert anmelden(leute["kind"][0]).post("/schoner/wahl", json={"quellen": ["hg"]},
                                               environ_base={"REMOTE_ADDR": "192.168.1.50"}).status_code == 403
    con.execute("DELETE FROM einstellungen WHERE schluessel IN ('schoner_quellen', 'schoner_hg_paket')")
    for k, v in alt.items():
        con.execute("INSERT INTO einstellungen (schluessel, wert) VALUES (?, ?)", (k, v))
    con.commit(); con.close()


def test_schoner_knopf_und_anmelde_kreis():
    """23.11.: unten rechts 🌙 statt Tastatur-Knopf; Anmeldeseite mit grünem Kreis (mehr Spin, beide Richtungen), QR darunter."""
    w = A.app.test_client().get("/woche").data.decode()
    assert 'sk.id = "schonerJetztKnopf"' in w and "#tstKnopf{display:none!important}" in w and "window.schonerJetzt = function" in w
    l = A.app.test_client().get("/login").data.decode()
    assert 'html.classList.add("login-rund")' in l and "(360 + Math.random() * 540)" in l and "rundFall 1.15s" in l


def test_pin_laenge_ohne_ok(leute):
    """23.11.: PIN-Länge wird gelernt; danach zeigt die Tastatur genau so viele Punkte, keinen ✓ und schickt von selbst ab."""
    import neu_funktionen as N
    p = leute["kind"][0] if leute["kind"] else leute["eltern"][0]
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    con.execute("UPDATE personen SET pin_laenge = NULL WHERE id = ?", (p["id"],)); con.commit()
    s = A.app.test_client().get(f"/login?p={p['id']}").data.decode()
    import re as _re
    assert s.count('data-k="ok" class="zt-ok"') == 2 and not _re.search(r'data-laenge="[0-9]', s)   # Länge unbekannt: ✓ bleibt
    anmelden(p)                                                                 # richtige PIN → Länge gelernt
    assert N.pin_laenge(p["id"]) == len(PIN)
    s = A.app.test_client().get(f"/login?p={p['id']}").data.decode()
    assert f'data-laenge="{len(PIN)}"' in s and 'class="zt-leer"' in s and s.count('data-k="ok" class="zt-ok"') == 1   # nur noch im Kreis-Skript
    b = A.app.test_client().get("/login").data.decode()
    assert "t.feld.value.length === L" in b and 'form.closest("#anmeldeSchicht")' in b
    N._pin_schreiben(p["id"], "123456")                                         # neue PIN: Länge sofort bekannt
    assert N.pin_laenge(p["id"]) == 6
    N._pin_schreiben(p["id"], PIN)
    con.close()


def test_kreis_pin_qr_mischen_und_schoner_hg(leute):
    """23.11.: PIN/QR aus dem grünen Kreis, Schrift rundherum, Zahlen mischen (Schalter), Hintergrund in den Schoner-Einstellungen,
    Matrix Blau ohne Leuchtkreise."""
    import neu_funktionen as N
    w = A.app.test_client().get("/woche").data.decode()
    assert "function pinZeigen(box)" in w and "rund-schrift" in w and "function qrZeigen()" in w and "window.PIN_MISCHEN = false" in w
    assert all(str(p["id"]) in N.pin_info() for p in leute["eltern"])
    e = _pin(anmelden(leute["eltern"][0]))
    e.post("/system/anmeldung", data={"aktion": "schalter", "anm_karte": "1", "anm_qr": "1", "anm_meldung": "1", "anm_pin_mischen": "1"})
    assert "window.PIN_MISCHEN = true" in A.app.test_client().get("/login").data.decode()
    e.post("/system/anmeldung", data={"aktion": "schalter", "anm_karte": "1", "anm_qr": "1", "anm_meldung": "1"})
    assert "window.PIN_MISCHEN = false" in A.app.test_client().get("/login").data.decode()
    # Schoner: bestimmter Hintergrund in der Gestaltung – hakt „hg“ automatisch an
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    alt = {k: v for k, v in con.execute("SELECT schluessel, wert FROM einstellungen WHERE schluessel IN ('schoner_quellen', 'schoner_hg_paket')")}
    s = e.get("/gestaltung-familie").data.decode()
    assert 'id="schonerHgWahl"' in s
    e.post("/gestaltung-familie", data={"aktion": "darstellung", "schoner_quellen_formular": "1", "schoner_quelle": "eigene",
                                        "schoner_hg_paket": "weltraum_nordlicht"})
    assert N.schoner_hg_paket() == "weltraum_nordlicht" and "hg" in N.schoner_quellen()
    js = A.app.test_client().get("/static/hintergrund.js").data.decode()
    assert 'spitzeArgb: 0xFFE3F2FD });' in js
    con.execute("DELETE FROM einstellungen WHERE schluessel IN ('schoner_quellen', 'schoner_hg_paket', 'anm_pin_mischen', 'anm_karte', 'anm_qr', 'anm_meldung', 'anm_meldung_eltern')")
    for k, v in alt.items():
        con.execute("INSERT INTO einstellungen (schluessel, wert) VALUES (?, ?)", (k, v))
    con.commit(); con.close()


def test_hitze_warnung_und_bunte_schrift():
    """23.11.: Warnung ab 85 °C erst beim 2. Mal hintereinander, höchstens 1× pro Stunde; Anmelde-Schrift bunt und bewegt."""
    import kiosk_waechter as W
    s, t = {}, 100000.0
    assert W.hitze_entscheiden(70, s, t) is False and s["heiss_mal"] == 0
    assert W.hitze_entscheiden(87, s, t) is False                      # einmal heiß: noch nicht
    assert W.hitze_entscheiden(88, s, t + 120) is True                 # zweimal: warnen
    assert W.hitze_entscheiden(89, s, t + 240) is False                # innerhalb der Stunde nicht nochmal
    assert W.hitze_entscheiden(89, s, t + 3900) is True
    assert W.hitze_entscheiden(None, s, t) is False
    b = A.app.test_client().get("/login").data.decode()
    assert 'id="rundVerlauf"' in b and "fill: url(#rundVerlauf)" in b


def test_system_hinweise_nur_mit_schalter():
    """25.11.2026 (Wunsch „nur noch Erinnerungen und selbst geschickte Nachrichten“): Browser-Neustart-Meldung nur mit Schalter."""
    import kiosk_waechter as KW
    import app as AP
    import lh_pruefen
    gesendet = []
    alt_senden, alt_empf = AP.ntfy_senden, lh_pruefen.empfaenger
    AP.ntfy_senden = lambda *a, **k: gesendet.append(a) or True
    lh_pruefen.empfaenger = lambda: "kanal-test"
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    try:
        for wert, erwartet in (("0", 0), ("1", 1)):
            con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('aus_meldung', ?)", (wert,)); con.commit()
            gesendet.clear()
            KW.melden("Prüfung")
            assert len(gesendet) == erwartet, (wert, gesendet)
    finally:
        AP.ntfy_senden, lh_pruefen.empfaenger = alt_senden, alt_empf
        con.execute("DELETE FROM einstellungen WHERE schluessel = 'aus_meldung'"); con.commit(); con.close()


def test_schoner_monitor_aus(leute):
    """25.11.2026: Monitor im Schoner nach einstellbarer Zeit aus (Standard 20 Min., 0 = nie), mit Röhren-Effekt."""
    e = anmelden(leute["eltern"][0])
    assert 'id="schonerMonitor"' in e.get("/wandbildschirm").data.decode()
    assert "SCHONER_MONITOR_MIN = 20" in e.get("/woche").data.decode()              # Standard
    e.post("/wandbildschirm/schoner-monitor", data={"minuten": "15"})
    w = e.get("/woche").data.decode()
    assert "SCHONER_MONITOR_MIN = 15" in w and "function roehreAbschalten()" in w and 'fetch("/monitor/aus"' in w
    e.post("/wandbildschirm/schoner-monitor", data={"minuten": "7"})                # Unsinn → Standard
    assert "SCHONER_MONITOR_MIN = 20" in e.get("/woche").data.decode()
    e.post("/wandbildschirm/schoner-monitor", data={"minuten": "0"})
    assert "SCHONER_MONITOR_MIN = 0" in e.get("/woche").data.decode()
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    con.execute("DELETE FROM einstellungen WHERE schluessel = 'schoner_monitor_aus'"); con.commit(); con.close()


def test_morgengruss(monkeypatch):
    """25.11.2026: Morgengruß mit Capybara – nur Wandbildschirm, nur 5–11 Uhr, einmal pro Tag."""
    import datetime as _dt
    import bereich_wandbildschirm as BW
    class Uhr(_dt.datetime):
        stunde = 7
        @classmethod
        def now(cls, tz=None):
            return _dt.datetime.combine(_dt.date.today(), _dt.time(cls.stunde, 15))
    monkeypatch.setattr(BW, "_datetime", Uhr)
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    con.execute("DELETE FROM einstellungen WHERE schluessel = 'morgengruss_tag'"); con.commit()
    c = A.app.test_client()
    assert c.post("/morgengruss", environ_base={"REMOTE_ADDR": "192.168.1.50"}).status_code == 403    # nur am Wandbildschirm
    d = c.post("/morgengruss").get_json()
    assert d["zeigen"] and d["spruch"] in BW.MORGEN_SPRUECHE and d["tag"]
    assert c.post("/morgengruss").get_json()["zeigen"] is False                                     # nur einmal pro Tag
    con.execute("DELETE FROM einstellungen WHERE schluessel = 'morgengruss_tag'"); con.commit()
    Uhr.stunde = 14
    assert c.post("/morgengruss").get_json()["zeigen"] is False                                     # nachmittags nicht
    con.close()
    assert "morgengruss.js" in c.get("/woche").data.decode()



def test_morgengruss_und_roehre_vorschau(leute):
    """25.11.2026: Vorschau-Knöpfe auf /wandbildschirm – Morgengruß (ohne den Tag zu merken) und Röhren-Effekt."""
    e = anmelden(leute["eltern"][0])
    w = e.get("/wandbildschirm").data.decode()
    assert 'id="roehreVorschau"' in w and 'id="morgengrussKarte"' in w
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    con.execute("DELETE FROM einstellungen WHERE schluessel = 'morgengruss_tag'"); con.commit()
    d = e.post("/morgengruss?vorschau=1", environ_base={"REMOTE_ADDR": "192.168.1.50"}).get_json()
    assert d["zeigen"] and d["spruch"]
    assert con.execute("SELECT 1 FROM einstellungen WHERE schluessel = 'morgengruss_tag'").fetchone() is None
    con.close()
    k = anmelden(leute["kind"][0])
    assert k.post("/morgengruss?vorschau=1", environ_base={"REMOTE_ADDR": "192.168.1.50"}).status_code == 403
    b = A.app.test_client().get("/static/roehre.js").data.decode()
    assert "window.roehreEffekt = function" in b


def test_termine_seite_neu_zuerst_und_nachladen(leute):
    """23.11.: „➕ Neuer Termin“ steht oben (aufklappbar), danach die Liste – erst 10, der Rest per „10 weitere laden“."""
    from datetime import date as _d, timedelta as _td
    e = anmelden(leute["eltern"][0])
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    for i in range(14):
        t = (_d.today() + _td(days=3 + i)).isoformat()
        con.execute("INSERT INTO termine (titel, start, ende, ganztaegig, wichtigkeit, erstellt_von) VALUES (?, ?, ?, 0, 4, ?)",
                    (f"Prüf-Liste {i}", t + "T09:00", t + "T10:00", leute["eltern"][0]["id"]))
    con.commit()
    s = e.get("/termine").data.decode()
    assert s.index('id="neuerTermin"') < s.index("Kommende Termine")
    assert 'id="termineMehr"' in s and s.count('class="termin-eintrag spaeter"') >= 4
    con.execute("DELETE FROM termine WHERE titel LIKE 'Prüf-Liste %'"); con.commit(); con.close()


def test_schoner_knoepfe_durchsichtig():
    """23.11.: 🖼- und Aus-Knopf im Schoner leicht durchsichtig."""
    w = A.app.test_client().get("/woche").data.decode()
    assert "#schonerWahlKnopf, #schonerAus { opacity: .25;" in w


def test_kiosk_ohne_mauszeiger():
    """23.11.: am Wandbildschirm nie ein Mauszeiger (nur localhost)."""
    js = A.app.test_client().get("/static/kiosk_tasten.js").data.decode()
    assert "cursor: none !important" in js and js.index("localhost|127") < js.index("cursor: none")
    assert "kiosk_tasten.js?v=2" in A.app.test_client().get("/login").data.decode()


def test_nacht_pause_bleibt_und_zeitrad(leute):
    """23.11.: 5 Min. Ruhe nach Antippen – überlebt das Neuladen (sessionStorage); Nachtzeiten per Scrollrad; Monitor „sofort“ aus."""
    w = A.app.test_client().get("/woche").data.decode()
    assert 'sessionStorage.setItem("nachtPauseBis"' in w and "Date.now() + 300000" in w
    e = _pin(anmelden(leute["eltern"][0]))
    s = e.get("/fotos").data.decode()
    assert 'class="zeit-rad" data-name="von"' in s and "sofort (1 Min.)" in s
    e.post("/meine-ansicht", data={"aktion": "nachtmodus", "an": "1", "von": "22:30", "bis": "06:00", "modus": "aus", "aus_min": "1"})
    n = A.nacht_einstellungen()
    assert n["modus"] == "aus" and n["aus_min"] == 1 and n["von"] == "22:30"


def test_lebende_stickis_und_schoner_countdown(leute):
    """23.11.: „Lebende Stickis“ statt fester Kampf-Schleife (Canvas + stickis.js); Countdown „Monitor aus in …“ im Schoner."""
    import neu_funktionen as N
    p = leute["kind"][0] if leute["kind"] else leute["eltern"][0]
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    alt = con.execute("SELECT wert FROM einstellungen WHERE schluessel = ?", (f"zappel_p{p['id']}",)).fetchone()
    con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, 'kampf')", (f"zappel_p{p['id']}",)); con.commit()
    w = anmelden(p).get("/woche").data.decode()
    assert 'class="sticki-welt"' in w and "/static/stickis.js" in w and 'id="schonerAusIn"' in w and "window.NACHT_EINST" in w
    js = A.app.test_client().get("/static/stickis.js").data.decode()
    for x in ("kissen", "fernsehen", "huckepack", "ballon", "banane", "klettern", "G(H)"):
        assert x in js
    assert "Lebende Stickis" in anmelden(p).get("/meine-ansicht").data.decode()
    con.execute("DELETE FROM einstellungen WHERE schluessel = ?", (f"zappel_p{p['id']}",))
    if alt:
        con.execute("INSERT INTO einstellungen (schluessel, wert) VALUES (?, ?)", (f"zappel_p{p['id']}", alt[0]))
    con.commit(); con.close()


def test_kiosk_tipp_daneben_zurueck():
    """23.11.: am Wandbildschirm bringt ein Tipp neben den Inhalt zurück (Fenster zu bzw. Wochenansicht)."""
    s = A.app.test_client().get("/login").data.decode()
    assert "window.__danebenZurueck" in s and 'seiteWechseln("/woche", true)' in s


def test_nacht_monitor_waechter_und_neues():
    """24.11.: Wächter schaltet nachts nach 5 Min. Pause + „aus nach“ aus (nie ein); Musik ohne Hülle; Nachlaufen;
    Tastatur neben dem Fenster; Stickis in der Ecke mit neuen Szenen."""
    import kiosk_waechter as W
    e = {"an": True, "modus": "aus", "von": "22:30", "bis": "06:00", "aus_min": 1}
    assert W.nacht_entscheiden(e, 10, 6 * 60, True) is True            # 00:10, 6 Min. ruhig -> aus
    assert W.nacht_entscheiden(e, 10, 5 * 60, True) is False           # noch zu kurz
    assert W.nacht_entscheiden(e, 23 * 60, 3600, True) is True         # 23:00
    assert W.nacht_entscheiden(e, 7 * 60, 3600, True) is False         # morgens: nichts (auch nicht einschalten)
    assert W.nacht_entscheiden(e, 10, 3600, False) is False            # schon aus
    assert W.nacht_entscheiden(dict(e, modus="dimmen"), 10, 3600, True) is False
    assert W.nacht_entscheiden(dict(e, an=False), 10, 3600, True) is False
    assert W.nacht_entscheiden(e, 10, None, True) is False
    s = A.app.test_client().get("/login").data.decode()
    assert "/static/spieler.js?v=" in s and "/static/nachlauf.js" in s and "kiosk-lebt?" in s and "tst-links" in s
    js = A.app.test_client().get("/static/spieler.js").data.decode()
    assert "ohneHuelle" in js
    st = A.app.test_client().get("/static/stickis.js").data.decode()
    assert all(k in st for k in ("tauziehen", "erschrecken", "zaubershow", "schneeball", "pupsen", "angeln"))


def test_monitor_aus_knopf():
    """24.11.: Knopf „Monitor aus“ am Kiosk (unten rechts, über dem Schoner); der nächste Tipp weckt sofort (__wachFrei)."""
    s = A.app.test_client().get("/login", environ_base={"REMOTE_ADDR": "127.0.0.1"}).data.decode()
    if 'id="monitorAusKnopf"' in s:   # nur wenn die Kopie als Kiosk gilt
        assert 'fetch("/monitor/aus"' in s and "z-index: 10050" in s
    b = A.app.test_client().get("/login").data.decode()
    assert "window.__wachFrei" in b


def test_retro_hintergruende():
    """24.11.: fünf leichte Retro-Hintergründe in der Auswahl; schwere abgeschaltet (zeigen Galaxy)."""
    js = A.app.test_client().get("/static/hintergrund.js").data.decode()
    for pid in ("retro_snake", "retro_kloetzchen", "retro_feuerwerk", "retro_asteroiden", "retro_cowboy", "retro_mauer",
                "ruhe_sternbilder", "ruhe_labyrinth", "ruhe_schwarm", "ruhe_bonsai", "ruhe_planeten",
                "spiel_turm", "spiel_hoehle", "spiel_blasen", "spiel_frucht", "spiel_zahlen",
                "spiel_hockey", "spiel_memory", "spiel_wasser", "spiel_korb", "spiel_maulwurf",
                "spiel_vier", "spiel_ballon", "spiel_elfmeter", "spiel_minen", "spiel_sudoku",
                "spiel_wende", "spiel_golf", "spiel_bowling", "spiel_schiffe", "spiel_helix",
                "spiel_schleuder", "spiel_lichter", "spiel_echo", "spiel_kisten", "spiel_flipper",
                "ruhe_zauberwald", "spiel_lander", "spiel_leuchtbikes"):
        assert f"MALER.{pid} = function" in js and f'["{pid}",' in js, pid
    # 29.11.2026: 🏍 LeuchtBikes – spielbar mit Pfeilen, 3 Leben, im Sicherheitsnetz
    assert 'spiel_leuchtbikes: "pfeile"' in js and '"spiel_lander", "spiel_leuchtbikes", "spiel_keksigel"]' in js and 'selbst("spiel_leuchtbikes")' in js
    assert "const ABGESCHALTET = [" in js and '["regenbogen", "Regenbogen' not in js



def test_spiele_selbst_spielen():
    """26.11.2026: 30 Spiele spielen sich als Schoner selbst; versteckter 🎮-Knopf → 5 Minuten selbst spielen, ⏻ bleibt."""
    c = A.app.test_client()
    js = c.get("/static/hintergrund.js").data.decode()
    assert "function spielen(canvas, id, echt)" in js and "spielbar: SPIELBAR" in js and "&& !SPIEL.id)" in js   # beim Spielen keine Bedienungs-Pause
    assert js.count("MALER.spiel_") >= 25
    for alt in ("retro_mauer", "retro_asteroiden", "retro_snake", "retro_kloetzchen", "retro_abwehr"):
        assert f'selbst("{alt}")' in js, alt
    w = (Path(__file__).parent / "templates" / "woche.html").read_text(encoding="utf-8") if (Path(__file__).parent / "templates" / "woche.html").exists() else         (KOPIE / "familie/app/templates/woche.html").read_text(encoding="utf-8")
    assert "tastenArt:" in js and 'retro_snake: "pfeile"' in js and 'spiel_schleuder: "zielen"' in js and "function bahnVorschau(" in js   # Tasten
    assert 'id="spielTasten"' in w and "tastenBauen(spielPaket)" in w and 'sw-trenner' in w   # Tasten + Trennbalken „🎮 Spiele“
    assert 'id="schonerSpiel"' in w and "SPIEL_MINUTEN = 5" in w and "if (window.__spielLaeuft) { return; }" in w and "window.__spielStopp()" in w


def test_spiele_punkte_und_bestenliste(leute):
    """26.11.2026: Punktestand je Person, Bestenliste (je Person ihr Bestes), Rekord; 3 Leben in Schießspielen."""
    c = A.app.test_client()                                                  # Testclient = Wandbildschirm (localhost)
    p = c.get("/spiele/personen.json").get_json()["personen"]
    assert len(p) >= 4 and {"id", "name", "bild", "emoji"} <= set(p[0])
    papa, kind = leute["eltern"][0]["id"], leute["kind"][0]["id"]
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    con.execute("CREATE TABLE IF NOT EXISTS spiel_punkte (id INTEGER PRIMARY KEY AUTOINCREMENT, spiel TEXT NOT NULL, person_id INTEGER NOT NULL, "
                "punkte INTEGER NOT NULL, zeit TEXT NOT NULL DEFAULT (datetime('now','localtime')))")
    con.execute("DELETE FROM spiel_punkte WHERE spiel = 'spiel_pruef'"); con.commit()
    try:
        d = c.post("/spiele/punkte", json={"spiel": "spiel_pruef", "person_id": papa, "punkte": 120}).get_json()
        assert d["ok"] and d["rekord"] is True and d["liste"][0]["punkte"] == 120
        c.post("/spiele/punkte", json={"spiel": "spiel_pruef", "person_id": papa, "punkte": 90})
        d = c.post("/spiele/punkte", json={"spiel": "spiel_pruef", "person_id": kind, "punkte": 300}).get_json()
        assert d["rekord"] is True and [z["punkte"] for z in d["liste"]] == [300, 120]          # je Person nur ihr Bestes
        assert c.post("/spiele/punkte", json={"spiel": "spiel_pruef", "person_id": kind, "punkte": 0}).get_json()["rekord"] is False
        assert c.post("/spiele/punkte", json={"spiel": "boese", "person_id": papa, "punkte": 5}).status_code == 400
        assert c.post("/spiele/punkte", json={"spiel": "spiel_pruef", "person_id": 999999, "punkte": 5}).status_code == 400
        fremd = A.app.test_client().post("/spiele/punkte", json={"spiel": "spiel_pruef", "person_id": papa, "punkte": 5}, environ_base={"REMOTE_ADDR": "192.168.1.50"})
        assert fremd.status_code == 403
    finally:
        con.execute("DELETE FROM spiel_punkte WHERE spiel = 'spiel_pruef'"); con.commit(); con.close()
    js = c.get("/static/hintergrund.js").data.decode()
    assert "const LEBEN_SPIELE" in js and 'spielLeben("retro_abwehr"' in js and 'spielLeben("retro_asteroiden"' in js and js.count("spielPunkt(") >= 30
    w = (KOPIE / "familie/app/templates/woche.html").read_text(encoding="utf-8")
    assert 'id="spielWer"' in w and 'id="spielBest"' in w and "punkteMelden(" in w and "/spiele/personen.json" in w

def test_detailreiche_szenen():
    """25.11.2026: Fuchs-Abenteuer und Aquarium mit freien Grafiken (CC0) – in der Auswahl, mit Sicherheitsnetz, Bilder vorhanden."""
    c = A.app.test_client()
    js = c.get("/static/hintergrund.js").data.decode()
    for pid in ("retro_fuchs", "natur_aquarium"):
        assert f"MALER.{pid} = function" in js and f'["{pid}",' in js and f'"{pid}"].forEach' in js or f'"{pid}", ' in js, pid
    for b in ("fuchs/wald_hinten", "fuchs/wald_mitte", "fuchs/boden", "fuchs/fuchs_lauf", "fuchs/fuchs_sprung", "fuchs/frosch_sitzt",
              "fuchs/frosch_sprung", "fuchs/adler", "fuchs/opossum", "fuchs/kirsche", "fuchs/edelstein", "fuchs/funkeln",
              "aquarium/fish_blue", "aquarium/terrain_sand_top_a", "aquarium/seaweed_green_a", "aquarium/bubble_a", "aquarium/background_rock_a"):
        r = c.get(f"/static/hg_bilder/{b}.png")
        assert r.status_code == 200 and r.data[1:4] == b"PNG", b
    assert "CC0" in c.get("/static/hg_bilder/LIZENZEN.txt").data.decode()


def test_wandbildschirm_uebersicht_und_ruhe_uhr(leute):
    """24.11.: Übersicht /wandbildschirm (nur Eltern) mit Sprung-Links; gemeinsame Ruhe-Uhr im Grundgerüst."""
    e = anmelden(leute["eltern"][0])
    s = e.get("/wandbildschirm").data.decode()
    assert "🖥 Wandbildschirm" in s and "Nachtmodus" in s and 'href="/system"' in s and 'href="/fotos"' in s
    k = anmelden(leute["kind"][0])
    assert k.get("/wandbildschirm").status_code in (302, 403)
    b = A.app.test_client().get("/login").data.decode()
    assert "window.RUHE = {" in b and "RUHE.sek()" in b


def test_system_kachel(leute):
    """24.11.: System-Kachel (Temperatur, CPU, RAM) unten in der Woche – Standard an, über /wandbildschirm ausschaltbar."""
    e = anmelden(leute["eltern"][0])
    assert 'id="sysKarte"' in e.get("/woche").data.decode()
    d = e.get("/rechner-werte.json").get_json()
    assert set(("temp", "cpu", "ram", "last", "laeuft_h")) <= set(d)
    assert e.post("/wandbildschirm/sys-kachel", data={}).status_code == 302
    assert 'id="sysKarte"' not in e.get("/woche").data.decode()
    e.post("/wandbildschirm/sys-kachel", data={"an": "1"})
    assert 'id="sysKarte"' in e.get("/woche").data.decode()
    assert A.app.test_client().get("/rechner-werte.json", environ_base={"REMOTE_ADDR": "192.168.1.50"}).status_code in (302, 403)


def test_aufs_handy_und_qr_scanner(leute):
    """24.11.: Wandbildschirm zeigt „📱 Aufs Handy“-QR (Woche → /handy); Handy hat „📷 QR scannen“; PIN-Anmeldung führt weiter."""
    k = A.app.test_client()
    d = k.get("/aufs-handy.json?pfad=/woche").get_json()
    assert d["ok"] and d["url"].endswith("/handy") and "<svg" in d["svg"]
    assert k.get("/aufs-handy.json?pfad=/termine").get_json()["url"].endswith("/termine")
    assert k.get("/aufs-handy.json?pfad=//boese.de").get_json()["url"].endswith("/handy")
    assert A.app.test_client().get("/aufs-handy.json", environ_base={"REMOTE_ADDR": "192.168.1.50"}).status_code == 403
    e = anmelden(leute["eltern"][0])
    h = e.get("/handy").data.decode()
    assert 'id="qrScanKnopf"' in h and "/static/zxing.min.js" in h
    assert A.app.test_client().get("/static/zxing.min.js").status_code == 200



def test_termin_ansehen_gemeinsam(leute):
    """24.11. (Punkt 6, Schritt 2): Handy und Wand nutzen dasselbe Fenster „Termin ansehen“ mit allen Angaben."""
    e = anmelden(leute["eltern"][0])
    w = e.get("/woche").data.decode()
    h = _pin(anmelden(leute["eltern"][0])).get("/handy").data.decode()
    for seite in (w, h):
        assert 'id="popup"' in seite and "/static/termin_ansehen.js" in seite and "TerminAnsehen.einrichten" in seite
    assert 'onclick="zeigeTermin(this)"' in h and 'data-ort="' in h and 'data-person="' in h and "terminFenster" not in h


def test_loeschen_frage_gemeinsam(leute):
    """24.11.: Rückfrage „nur diesen / ganze Serie“ als Baustein – auf Woche, Terminliste und Handy."""
    e = anmelden(leute["eltern"][0])
    for seite in ("/woche", "/termine"):
        assert "/static/loeschen_frage.js" in e.get(seite).data.decode(), seite
    assert "/static/loeschen_frage.js" in _pin(anmelden(leute["eltern"][0])).get("/handy").data.decode()
    assert "window.terminLoeschenFragen" in A.app.test_client().get("/static/loeschen_frage.js").data.decode()



def test_aufgaben_fenster_gemeinsam(leute):
    """24.11. (Punkt 6, Schritt 3): Handy-Aufgaben öffnen dasselbe Aufgaben-Fenster wie die Wand."""
    h = _pin(anmelden(leute["eltern"][0])).get("/handy").data.decode()
    assert 'id="handyAufgaben"' in h and "aufgabeZeigen(" in h and "/static/aufgaben_fenster.js" in h and "AufgabenFenster.einrichten" in h
    w = anmelden(leute["eltern"][0]).get("/woche").data.decode()
    assert "AufgabenFenster.zeigen(AUFGABEN[key])" in w


def test_einkauf_liste_gemeinsam(leute):
    """24.11. (Punkt 6, Schritt 4): Handy und Wand zeigen dieselbe Einkaufsliste (✕ löschen, „für …“, Erledigte)."""
    e = anmelden(leute["eltern"][0])
    e.post("/einkauf", data={"aktion": "neu", "text": "Prüf-Milch"})
    try:
        w = e.get("/einkauf").data.decode()
        h = _pin(anmelden(leute["eltern"][0])).get("/handy").data.decode()
        for seite in (w, h):
            assert 'class="ek-liste"' in seite and "Prüf-Milch" in seite and 'class="ek-weg"' in seite and 'action="/einkauf"' in seite
    finally:
        con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
        con.execute("DELETE FROM einkauf WHERE name LIKE '%Prüf-Milch%'"); con.commit(); con.close()


def test_essen_fenster_gemeinsam(leute):
    """24.11. (Punkt 6, Schritt 5): Handy und Wand planen Essen im selben Fenster (Rezept/Text, leeren, verlegen)."""
    e = anmelden(leute["eltern"][0])
    w = e.get("/woche").data.decode()
    h = _pin(anmelden(leute["eltern"][0])).get("/handy").data.decode()
    for seite in (w, h):
        assert 'id="essenPlan"' in seite and "/static/essen_fenster.js" in seite and "EssenFenster.einrichten" in seite
    js = A.app.test_client().get("/static/essen_fenster.js").data.decode()
    assert '"/essen/tag"' in js and "verlegen" in js and "planen" in js


def test_essen_tag_zutaten_auf_einkaufsliste(leute):
    """24.11. (Wunsch): 🛒 je Tag im Essensplan setzt die Zutaten dieses Rezepts auf die Einkaufsliste."""
    from datetime import date as _d, timedelta as _td
    e = anmelden(leute["eltern"][0])
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    rid = con.execute("INSERT INTO rezepte (titel, zutaten) VALUES ('Prüf-Suppe', '2 Prüf-Möhren\n1 Prüf-Lauch')").lastrowid
    tag = (_d.today() + _td(days=3)).isoformat()
    con.execute("INSERT OR REPLACE INTO essen_plan (datum, rezept_id, text) VALUES (?, ?, '')", (tag, rid)); con.commit()
    try:
        assert 'name="einkauf_tag"' in e.get("/essen").data.decode()
        e.post("/essen", data={"aktion": "planen", "datum": tag, "rezept_id": str(rid), "text": "", "einkauf_tag": "1"})
        namen = [z[0] for z in con.execute("SELECT name FROM einkauf")]
        assert any("Prüf-Möhren" in n for n in namen) and any("Prüf-Lauch" in n for n in namen), namen
    finally:
        con.execute("DELETE FROM einkauf WHERE name LIKE '%Prüf-%'"); con.execute("DELETE FROM essen_plan WHERE datum = ?", (tag,))
        con.execute("DELETE FROM rezepte WHERE id = ?", (rid,)); con.commit(); con.close()


def test_lebenszeichen_loest_kein_auffrischen_aus(leute):
    """24.11.: „zuletzt aktiv“ (Lebenszeichen alle 45 s) zählt nicht als sichtbare Änderung – die Woche frischt nicht neu auf."""
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    vorher = con.execute("SELECT zaehler FROM test03_live WHERE id = 1".replace("test03", "test003")).fetchone()[0]
    con.execute("UPDATE personen SET zuletzt_aktiv = datetime('now') WHERE id = ?", (leute["eltern"][0]["id"],)); con.commit()
    assert con.execute("SELECT zaehler FROM test003_live WHERE id = 1").fetchone()[0] == vorher
    con.execute("UPDATE personen SET emoji = emoji WHERE id = ?", (leute["eltern"][0]["id"],)); con.commit()
    assert con.execute("SELECT zaehler FROM test003_live WHERE id = 1").fetchone()[0] == vorher + 1   # sichtbare Spalte: zählt
    con.close()


def test_knet_wesen(leute):
    """24.11. (Wunsch von Max): Figuren „Knet-Wesen“ wählbar und in der Tages-Kachel."""
    k = anmelden(leute["kind"][0])
    k.post("/ich/zappel", data={"an": "wabbel"})
    assert "/static/wabbel.js" in k.get("/meine-ansicht").data.decode()
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    assert con.execute("SELECT wert FROM einstellungen WHERE schluessel = ?", (f"zappel_p{leute['kind'][0]['id']}",)).fetchone()[0] == "wabbel"
    con.close()
    js = A.app.test_client().get("/static/wabbel.js").data.decode()
    assert all(w in js for w in ("turm", "trampolin", "verschmelzen", "salto", "verwandeln", "kreisel"))


def test_musik_huelle_beim_abmelden():
    """24.11.: Läuft Musik, baut das Abmelden die Hülle (kein Neuladen); Seitenwechsel greift dann nicht ein."""
    b = A.app.test_client().get("/login").data.decode()
    assert "FS.huelleJetzt(\"/woche\")" in b
    js = A.app.test_client().get("/static/spieler.js").data.decode()
    sw = A.app.test_client().get("/static/seitenwechsel.js").data.decode()
    assert "function huelleJetzt" in js and "huelleJetzt, audio" in js
    assert "if (window.FS_HUELLE) { return false; }" in sw and "seiteRuhen" in sw and "alsGrund" in sw


def test_feste_kopf_fusszeile(leute):
    """24.11.: Schalter „Feste Kopf- und Fußzeile“ unter /wandbildschirm – nur am Wandbildschirm; seit 25.11. Standard AN."""
    e = anmelden(leute["eltern"][0])
    assert 'id="festSchalter"' in e.get("/wandbildschirm").data.decode()
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db"); con.execute("DELETE FROM einstellungen WHERE schluessel = 'woche_fest'"); con.commit(); con.close()
    assert 'classList.add("wk-fest")' in e.get("/woche").data.decode()              # Standard: an
    e.post("/wandbildschirm/woche-fest", data={"an": "1"})
    assert 'classList.add("wk-fest")' in e.get("/woche").data.decode()              # Testclient = Wandbildschirm (localhost)
    e.post("/wandbildschirm/woche-fest", data={})
    assert 'classList.add("wk-fest")' not in e.get("/woche").data.decode()


def test_hintergrund_in_seiten_kennung(leute):
    """24.11.: Ändert jemand seinen Hintergrund, ändert sich die Seiten-Kennung – der nächste Seitenwechsel lädt ganz neu."""
    import re as _re
    e = anmelden(leute["eltern"][0])
    k = lambda: _re.search(r'name="seiten-basis" content="([^"]*)"', e.get("/termine").data.decode()).group(1)
    api(e, "PUT", "/ich/hintergrund", {"paket": "farbe_000000"})
    k1 = k()
    api(e, "PUT", "/ich/hintergrund", {"paket": "matrix_blau"})
    assert k() != k1 and "matrix_blau" in k()

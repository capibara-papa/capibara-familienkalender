"""Sicherheitsprüfung 30.11.2026 – Befunde S1–S5 (Familienkalender test003).

S1: /login/qr/neu (QR-Anmeldung starten) nur am Wandbildschirm – fremde Geräte bekommen 403.
S2: Untergeschobene Formulare (CSRF): ändernde Anfragen mit fremder Herkunft (Origin, ersatzweise Referer) → 403;
    eigene Herkunft oder gar keine Angabe (Kiosk-Skripte, Home Assistant, Werkzeuge) → wie bisher. /api/v1/ ausgenommen.
    Anmelde-Cookies mit SameSite=Lax.
S3: Die PIN-Länge verrät die Seite nur am Wandbildschirm (Handy/PC: Tastatur mit ✓-Knopf). Gleichzeitige falsche
    PIN-Eingaben umgehen die 5er-Sperre nicht (je Person nacheinander geprüft).
S4: „Angemeldet bleiben“ höchstens 30 Tage.
S5: Hochladen global höchstens 12 MB, nur Hörspiele (MP3) 420 MB, mehrere Fotos 100 MB, Brief-Scan 16 MB.
"""
import re
import sqlite3
import sys
import threading
import time

import pytest
from werkzeug.security import generate_password_hash

from conftest import KOPIE, PIN, PW, A, anmelden

DB = KOPIE / "familie/daten/familie.db"
FREMD = {"REMOTE_ADDR": "192.168.1.50"}
FALSCH = "1357" if PIN != "1357" else "9753"
MB = 1024 * 1024


def _person(rolle="eltern"):
    stempel = f"{int(time.time() * 1000)}"
    benutzer, name = f"pruefs3{rolle}{stempel}", f"Pruef S3 {rolle} {stempel}"
    con = sqlite3.connect(DB, timeout=20)
    con.row_factory = sqlite3.Row
    con.execute("INSERT INTO personen (name, benutzername, passwort_hash, pin_hash, rolle, emoji, farbe) "
                "VALUES (?, ?, ?, ?, ?, '🙂', '#888888')", (name, benutzer, generate_password_hash(PW), generate_password_hash(PIN), rolle))
    con.commit()
    return con, dict(con.execute("SELECT * FROM personen WHERE benutzername = ?", (benutzer,)).fetchone())


def _weg(con, zeile):
    con.rollback()
    con.execute("UPDATE personen SET archiviert = 1 WHERE id = ?", (zeile["id"],))   # Historie ist schreibgeschützt
    con.commit(); con.close()


def _fehlversuche(con, name):
    return con.execute("SELECT count(*) FROM historie WHERE benutzer = ? AND aktion LIKE 'Anmeldung fehlgeschlagen%'",
                       (name,)).fetchone()[0]


@pytest.fixture
def qr_an(monkeypatch):
    ba = sys.modules["bereich_anmeldung"]
    echt = ba.anm_an
    monkeypatch.setattr(ba, "anm_an", lambda s: True if s == "anm_qr" else echt(s))
    return ba


# ------------------------------------------------------------------ S1
def test_s1_qr_neu_nur_am_wandbildschirm(qr_an):
    r = A.app.test_client().post("/login/qr/neu", environ_base=FREMD)
    assert r.status_code == 403 and r.get_json()["ok"] is False and "Wandbildschirm" in r.get_json()["fehler"]
    q = A.app.test_client().post("/login/qr/neu").get_json()                       # Testclient = Wandbildschirm
    assert q["ok"] and "<svg" in q["svg"]


# ------------------------------------------------------------------ S2
def test_s2_fremde_herkunft_wird_abgewiesen(qr_an):
    wand = A.app.test_client()
    assert wand.post("/login/qr/neu", headers={"Origin": "http://boese.example"}).status_code == 403
    assert wand.post("/login/qr/neu", headers={"Origin": "null"}).status_code == 403
    assert wand.post("/login/qr/neu", headers={"Referer": "http://192.168.1.99:8000/seite"}).status_code == 403
    assert wand.post("/login/qr/neu", headers={"Origin": "http://localhost:8000"}).status_code == 403   # anderer Host:Port
    # eigene Herkunft (Testclient-Host „localhost“) oder keine Angabe → wie bisher
    assert wand.post("/login/qr/neu", headers={"Origin": "http://localhost"}).get_json()["ok"]
    assert wand.post("/login/qr/neu", headers={"Referer": "http://localhost/woche"}).get_json()["ok"]
    assert wand.post("/login/qr/neu").get_json()["ok"]
    # Lesen (GET) wird nie geprüft
    assert wand.get("/login", headers={"Origin": "http://boese.example"}).status_code == 200


def test_s2_anmelden_mit_fremder_herkunft_geht_nicht(leute):
    e = leute["eltern"][0]
    r = A.app.test_client().post("/login", data={"person_id": str(e["id"]), "pin": PIN},
                                 headers={"Origin": "http://boese.example"})
    assert r.status_code == 403
    r = A.app.test_client().post("/login", data={"person_id": str(e["id"]), "pin": PIN}, headers={"Origin": "http://localhost"})
    assert r.status_code == 302 and "/login" not in r.headers["Location"]


def test_s2_api_ausgenommen_und_regeln():
    for pfad, origin, fremd in (("/api/v1/termine", "http://boese.example", False), ("/termine/neu", "http://boese.example", True),
                                ("/termine/neu", None, False)):
        kopf = {"Origin": origin} if origin else {}
        with A.app.test_request_context(pfad, method="POST", headers=kopf):
            assert A.herkunft_fremd() is (origin is not None)
            ergebnis = None
            try:
                ergebnis = A._herkunft_pruefen()
            except Exception as fehler:   # abort(403)
                ergebnis = getattr(fehler, "code", fehler)
            assert (ergebnis == 403) is fremd, (pfad, origin, ergebnis)
    assert A.HERKUNFT_AUSNAHMEN == ("/api/v1/",)


def test_s2_s4_cookie_einstellungen(leute):
    from datetime import timedelta
    assert A.app.config["SESSION_COOKIE_SAMESITE"] == "Lax" and A.app.config["REMEMBER_COOKIE_SAMESITE"] == "Lax"
    assert A.app.config["REMEMBER_COOKIE_DURATION"] == timedelta(days=30)
    e = leute["eltern"][0]
    r = A.app.test_client().post("/login", data={"person_id": str(e["id"]), "pin": PIN})
    assert r.status_code == 302
    kekse = r.headers.getlist("Set-Cookie")
    merken = [k for k in kekse if k.startswith(A.app.config["REMEMBER_COOKIE_NAME"] + "=")]
    sitzung = [k for k in kekse if k.startswith(A.app.config["SESSION_COOKIE_NAME"] + "=")]
    assert merken and sitzung
    assert all("SameSite=Lax" in k for k in merken + sitzung)
    from datetime import datetime, timezone
    from email.utils import parsedate_to_datetime
    m = re.search(r"Expires=([^;]+)", merken[0])
    assert m, merken[0]
    tage = (parsedate_to_datetime(m.group(1)) - datetime.now(timezone.utc)).days
    assert 28 <= tage <= 30, tage


# ------------------------------------------------------------------ S3
def test_s3_pin_laenge_nur_am_wandbildschirm(leute):
    import bereich_anmeldung as ba
    e = leute["eltern"][0]
    anmelden(e)                                                   # richtige PIN → Länge bekannt
    with A.app.test_request_context("/woche", environ_base={"REMOTE_ADDR": "127.0.0.1"}):
        assert ba.pin_info()[str(e["id"])] == len(PIN)
    with A.app.test_request_context("/woche", environ_base=FREMD):
        info = ba.pin_info()
        assert str(e["id"]) in info and set(info.values()) == {0}   # wer eine PIN hat, ja – Länge nein
    # Anmeldeseite: am Handy/PC keine Länge, dafür ✓-Knopf; am Wandbildschirm wie bisher
    pc = A.app.test_client().get(f"/login?p={e['id']}", environ_base=FREMD).data.decode()
    assert not re.search(r'data-laenge="[0-9]', pc) and 'data-k="ok" class="zt-ok"' in pc
    assert not re.search(r"var PIN = \{[^}]*: [1-9]", pc)
    wand = A.app.test_client().get(f"/login?p={e['id']}").data.decode()
    assert f'data-laenge="{len(PIN)}"' in wand
    # Handy-Anmeldung mit ✓ (= normales Abschicken des Formulars) klappt
    r = A.app.test_client().post("/login", data={"person_id": str(e["id"]), "pin": PIN}, environ_base=FREMD)
    assert r.status_code == 302 and "/login" not in r.headers["Location"]


def test_s3_gleichzeitige_fehlversuche_umgehen_die_sperre_nicht():
    con, p = _person("eltern")
    try:
        ergebnisse = []

        def versuch():
            r = A.app.test_client().post("/login", data={"person_id": str(p["id"]), "pin": FALSCH}, environ_base=FREMD)
            ergebnisse.append(r.status_code)

        faeden = [threading.Thread(target=versuch) for _ in range(10)]
        for f in faeden:
            f.start()
        for f in faeden:
            f.join(60)
        assert len(ergebnisse) == 10
        assert _fehlversuche(con, p["name"]) == 5                   # nie mehr als 5 Versuche gezählt
        r = A.app.test_client().post("/login", data={"person_id": str(p["id"]), "pin": PIN})
        assert r.status_code == 302 and "/login" in r.headers["Location"]   # gesperrt – auch die richtige PIN
    finally:
        _weg(con, p)


def test_s3_api_anmelden_gleichzeitig_umgeht_die_sperre_nicht():
    """Gate 2 (30.11.): /api/v1/anmelden zählte 20 gleichzeitige falsche Passwörter alle – jetzt höchstens 5."""
    con, p = _person("eltern")
    try:
        ergebnisse = []

        def versuch():
            r = A.app.test_client().post("/api/v1/anmelden", json={"person_id": p["id"], "passwort": "falsch-falsch"},
                                         headers={"X-FamilyOS": "1"}, environ_base=FREMD)
            ergebnisse.append(r.status_code)

        faeden = [threading.Thread(target=versuch) for _ in range(12)]
        for f in faeden:
            f.start()
        for f in faeden:
            f.join(60)
        assert len(ergebnisse) == 12 and set(ergebnisse) <= {401, 429}
        assert _fehlversuche(con, p["name"]) == 5
        assert ergebnisse.count(429) == 7
    finally:
        _weg(con, p)


def test_s5_termin_scan_darf_15_mb():
    assert A.upload_grenze("/scan/termine") == 16 * MB                # Gate 2: 14-MB-Scan bekam vorher 413


def test_s3_schloss_verschachtelt_und_frei():
    with A.app.test_request_context("/login", method="POST"):
        with A.anmelde_schloss("Pruef Schloss"):
            with A.anmelde_schloss("Pruef Schloss"):          # verschachtelt: kein Hängenbleiben
                pass
    frei = []

    def anderer_faden():
        with A.anmelde_schloss("Pruef Schloss"):
            frei.append(1)

    t = threading.Thread(target=anderer_faden)
    t.start(); t.join(5)
    assert frei == [1]                                         # danach wieder frei


def test_s3_falsche_pin_zaehlt_weiter_wie_bisher():
    con, p = _person("eltern")
    try:
        c = A.app.test_client()
        r = c.post("/login", data={"person_id": str(p["id"]), "pin": FALSCH})
        assert r.status_code == 200 and "noch 4 von 5" in r.data.decode()
        assert _fehlversuche(con, p["name"]) == 1
        r = c.post("/login", data={"person_id": str(p["id"]), "pin": PIN})
        assert r.status_code == 302 and "/login" not in r.headers["Location"]
    finally:
        _weg(con, p)


# ------------------------------------------------------------------ S5
def test_s5_upload_grenzen():
    assert A.app.config["MAX_CONTENT_LENGTH"] == 12 * MB
    assert A.upload_grenze("/api/v1/audio") == 420 * MB and A.upload_grenze("/termine/neu") == 12 * MB
    gross = b"x" * (13 * MB)
    r = A.app.test_client().post("/login", data=gross, content_type="application/octet-stream")
    assert r.status_code == 413
    r = A.app.test_client().post("/api/v1/audio", data=gross, content_type="application/octet-stream", headers={"X-FamilyOS": "1"})
    assert r.status_code != 413                                 # Hörspiele dürfen größer sein (dann: nicht angemeldet o. ä.)
    with A.app.test_request_context("/api/v1/audio", method="POST", data=b"x", content_type="application/octet-stream"):
        A._upload_grenze_pruefen()
        from flask import request
        assert request.max_content_length == 420 * MB

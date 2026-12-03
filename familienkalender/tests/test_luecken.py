"""Phase E4 (29.11.2026): fünf Prüfungen, die bisher fehlten.

a) Termin-Erinnerung wird wirklich verschickt – und nur einmal.
b) Jede GET-Seite ohne Platzhalter: kein Absturz (Status 500) – für Eltern (mit PIN) und Kind; Fremd-Netz abgeschaltet.
c) Kalender-Abo: falscher Schlüssel → 404, Kind-Link nur mit eigenen + Familien-Terminen, neuer Schlüssel macht alten ungültig.
d) Ferien-Abgleich: Fehlerantwort oder Zeitüberschreitung → die alten Ferien bleiben (Normalfall: test_e1_ferien_nur_bei_aenderung).
e) Haupt-Seiten werden als HTML nach /tmp/t3seiten gespeichert; das Aufspiel-Skript prüft ihre Skripte am PC mit
   node werkzeuge/skripte_pruefen.js --seiten <ordner> (auf dem NUC gibt es kein node).
"""
import re
import shutil
import socket
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from conftest import KOPIE, A, _pin, anmelden

SEITEN = Path("/tmp/t3seiten")
DB = KOPIE / "familie/daten/familie.db"

# b) Diese GET-Adressen werden bewusst NICHT aufgerufen:
AUSNAHMEN = {
    "/live": "Datenstrom, der 5 Minuten offen bleibt (eigener Test: test_audit_live_kanal_plaetze, Rauch-Test)",
    "/logout": "meldet ab – die folgenden Seiten würden nur noch zur Anmeldung umleiten",
}
# e) Haupt-Seiten, deren Skripte vor jedem Aufspielen geprüft werden (je Eltern und Kind)
HAUPTSEITEN = ["/woche", "/handy", "/einstellungen", "/kalender", "/termine", "/aufgaben", "/essen", "/einkauf",
               "/schule", "/musik", "/punkte", "/wandbildschirm"]


def _con():
    con = sqlite3.connect(DB, timeout=20)
    con.row_factory = sqlite3.Row
    return con


def _einstellung_setzen(schluessel, wert):
    con = _con()
    try:
        alt = con.execute("SELECT wert FROM einstellungen WHERE schluessel = ?", (schluessel,)).fetchone()
        con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES (?, ?)", (schluessel, wert))
        con.commit()
        return alt[0] if alt else None
    finally:
        con.close()


@pytest.fixture
def kein_fremdnetz(monkeypatch):
    """Jede Verbindung ins Netz (Internet, Home Assistant, Lautsprecher …) schlägt sofort fehl – nichts geht nach außen."""
    echt_connect, echt_connect_ex = socket.socket.connect, socket.socket.connect_ex

    def gesperrt(self, adresse, *a, **k):
        if self.family in (socket.AF_INET, socket.AF_INET6):
            raise OSError("Prüfung: Netz gesperrt")
        return echt_connect(self, adresse, *a, **k)

    def gesperrt_ex(self, adresse, *a, **k):
        if self.family in (socket.AF_INET, socket.AF_INET6):
            return 111
        return echt_connect_ex(self, adresse, *a, **k)

    monkeypatch.setattr(socket.socket, "connect", gesperrt)
    monkeypatch.setattr(socket.socket, "connect_ex", gesperrt_ex)
    monkeypatch.setattr(socket, "create_connection", lambda *a, **k: (_ for _ in ()).throw(OSError("Prüfung: Netz gesperrt")))


@pytest.fixture(scope="module")
def seiten_ordner():
    if SEITEN.exists():
        shutil.rmtree(SEITEN)
    SEITEN.mkdir(parents=True)
    return SEITEN


def _speichern(ordner, rolle, pfad, antwort):
    if antwort.status_code == 200 and antwort.mimetype == "text/html":
        name = rolle + "_" + (re.sub(r"[^A-Za-z0-9]+", "_", pfad).strip("_") or "start") + ".html"
        (ordner / name).write_text(antwort.get_data(as_text=True), encoding="utf-8")


# ------------------------------------------------------------------------------------------------------------- a)
def test_luecke_erinnerung_wird_verschickt_und_nur_einmal(leute, monkeypatch):
    p = leute["eltern"][0]["id"]
    beginn = (datetime.now() + timedelta(minutes=5)).replace(second=0, microsecond=0)
    ende = beginn + timedelta(minutes=30)
    gesendet = []

    def sammeln(titel, text, wichtig=False, kanal=None):
        gesendet.append({"titel": titel, "text": text, "kanal": kanal})
        return True

    monkeypatch.setattr(A, "ntfy_senden", sammeln)
    con = _con()
    tid = con.execute("INSERT INTO termine (titel, person_id, start, ende, ganztaegig, erinnerung1_min, wichtigkeit) "
                      "VALUES ('Prüf-E4-Erinnerung', ?, ?, ?, 0, 15, 4)",
                      (p, beginn.isoformat(timespec="minutes"), ende.isoformat(timespec="minutes"))).lastrowid
    con.commit()
    alt_aktiv = _einstellung_setzen("ntfy_aktiv", "1")
    try:
        n1 = A.erinnerungen_versenden()
        unsere = [g for g in gesendet if "Prüf-E4-Erinnerung" in g["titel"]]
        assert n1 >= 1 and len(unsere) == 1, gesendet
        assert unsere[0]["titel"].startswith(("In 5 Min.", "In 4 Min.", "In 6 Min.")), unsere[0]
        kanal = [k["kanal"] for k in A.ntfy_kanaele() if k["id"] == p]
        assert unsere[0]["kanal"] == kanal[0]                      # nur ans Handy der Person
        vorher = len(gesendet)
        assert A.erinnerungen_versenden() == 0                     # zweiter Lauf: nichts doppelt
        assert len(gesendet) == vorher
        # ausgeschaltet → gar nichts
        _einstellung_setzen("ntfy_aktiv", "0")
        assert A.erinnerungen_versenden() == 0
    finally:
        _einstellung_setzen("ntfy_aktiv", alt_aktiv if alt_aktiv is not None else "0")
        con.execute("DELETE FROM ntfy_gesendet WHERE schluessel LIKE ?", (f"{tid}|%",))
        con.execute("DELETE FROM termine WHERE id = ?", (tid,))
        con.commit()
        con.close()


# ------------------------------------------------------------------------------------------------------------- b)
def test_luecke_jede_seite_ohne_absturz(leute, kein_fremdnetz, seiten_ordner):
    routen = sorted({r.rule for r in A.app.url_map.iter_rules()
                     if "GET" in r.methods and not r.arguments and not r.rule.startswith("/static")})
    assert len(routen) > 100, len(routen)
    fehler, geprueft = [], 0
    for rolle, client in (("eltern", _pin(anmelden(leute["eltern"][0]))), ("kind", anmelden(leute["kind"][0]))):
        for pfad in routen:
            if pfad in AUSNAHMEN:
                continue
            try:
                r = client.get(pfad)
            except Exception as x:   # noqa: BLE001 – im Prüfmodus kommt ein Absturz als Ausnahme statt als 500
                fehler.append(f"{rolle} {pfad}: {type(x).__name__}: {str(x)[:200]}")
                continue
            geprueft += 1
            if r.status_code >= 500 and r.status_code not in (502, 503, 504):
                fehler.append(f"{rolle} {pfad}: Status {r.status_code}")
            _speichern(seiten_ordner, rolle, pfad, r)
            r.close()
    assert fehler == [], "\n".join(fehler)
    assert geprueft >= 2 * (len(routen) - len(AUSNAHMEN))


# ------------------------------------------------------------------------------------------------------------- c)
def test_luecke_abo_sicherheit(leute):
    """Ergänzt test_kalender_abo: Familien-Link, zwei Kinder getrennt, Raten von Schlüsseln."""
    papa = _pin(anmelden(leute["eltern"][0]))
    kind = leute["kind"][0]
    andere = leute["kind"][1] if len(leute["kind"]) > 1 else leute["eltern"][-1]
    morgen = (date.today() + timedelta(days=1)).isoformat()
    con = _con()
    for titel, pid in (("Prüf-E4-Abo-Kind", kind["id"]), ("Prüf-E4-Abo-Andere", andere["id"]), ("Prüf-E4-Abo-Familie", None)):
        con.execute("INSERT INTO termine (titel, person_id, start, ende, ganztaegig, wichtigkeit) VALUES (?, ?, ?, ?, 0, 4)",
                    (titel, pid, morgen + "T15:00", morgen + "T16:00"))
    con.commit()
    gast = A.app.test_client()   # wie ein Handy: ohne Anmeldung
    try:
        def link(wer):
            z = con.execute("SELECT wert FROM einstellungen WHERE schluessel = ?", (f"abo_schluessel_{wer}",)).fetchone()
            return f"/abo/{z[0]}.ics"
        papa.get("/abo")   # legt fehlende Schlüssel an
        kind_link, familie_link = link(kind["id"]), link("familie")
        t = gast.get(kind_link).get_data(as_text=True)
        assert "Prüf-E4-Abo-Kind" in t and "Prüf-E4-Abo-Familie" in t and "Prüf-E4-Abo-Andere" not in t
        t2 = gast.get(link(andere["id"])).get_data(as_text=True)
        assert "Prüf-E4-Abo-Andere" in t2 and "Prüf-E4-Abo-Kind" not in t2
        tf = gast.get(familie_link).get_data(as_text=True)
        assert all(x in tf for x in ("Prüf-E4-Abo-Kind", "Prüf-E4-Abo-Andere", "Prüf-E4-Abo-Familie"))
        # falsche / geratene Schlüssel
        for falsch in ("/abo/falsch.ics", kind_link[:-5] + ("y" if kind_link[-5] == "x" else "x") + ".ics", kind_link.replace(".ics", "A.ics"), "/abo/familie.ics",
                       f"/abo/{kind['id']}.ics", "/abo/%27%20OR%201=1.ics"):
            assert gast.get(falsch).status_code == 404, falsch
        # neuer Familien-Schlüssel (nur Eltern) → alter Link tot, neuer geht, Kind-Link bleibt
        assert papa.post("/abo", data={"neu": "familie"}).status_code == 302
        assert gast.get(familie_link).status_code == 404
        assert link("familie") != familie_link and gast.get(link("familie")).status_code == 200
        assert gast.get(kind_link).status_code == 200
        # Kind darf nicht den Schlüssel eines anderen erneuern
        assert anmelden(kind).post("/abo", data={"neu": str(andere["id"])}).status_code == 403
    finally:
        con.execute("DELETE FROM termine WHERE titel LIKE 'Prüf-E4-Abo-%'")
        con.commit()
        con.close()


# ------------------------------------------------------------------------------------------------------------- d)
def test_luecke_ferien_fehlerantwort_alte_bleiben(monkeypatch):
    """Der Normalfall (gleiche/geänderte Antwort) steht in test_e1_ferien_nur_bei_aenderung. Hier: Störung beim Dienst."""
    import ferien_sync as FS
    import requests

    class _Fehler:
        def raise_for_status(self):
            raise requests.HTTPError("503 Server Error")

        def json(self):
            return []

    con = _con()
    con.execute("DELETE FROM ferien WHERE land = 'DE-E4'")
    con.execute("INSERT INTO ferien (land, name, art, start, ende) VALUES ('DE-E4', 'Prüf-E4-Ferien', 'ferien', '2027-07-01', '2027-07-20')")
    con.commit()

    def stand():
        return sorted(tuple(z) for z in con.execute("SELECT name, start, ende, art FROM ferien WHERE land = 'DE-E4'"))
    vorher = stand()
    try:
        monkeypatch.setattr(FS.requests, "get", lambda *a, **k: _Fehler())
        with pytest.raises(requests.HTTPError):
            FS.lade("DE-E4", "ferien", "SchoolHolidays")
        assert stand() == vorher
        # Zeitüberschreitung im nächtlichen Gesamtlauf: kein Absturz, alte Ferien bleiben
        def zu_langsam(*a, **k):
            raise requests.Timeout("Prüfung: keine Antwort")
        monkeypatch.setattr(FS.requests, "get", zu_langsam)
        monkeypatch.setattr(FS, "laender", lambda: ["DE-E4"])
        FS.alle_aktualisieren()
        assert stand() == vorher

        # 29.11.2026: leere Liste vom Dienst (z. B. Störung ohne Fehlercode) – alte Ferien bleiben
        class _Leer:
            def raise_for_status(self):
                pass

            def json(self):
                return []
        monkeypatch.setattr(FS.requests, "get", lambda *a, **k: _Leer())
        assert FS.lade("DE-E4", "ferien", "SchoolHolidays") == 0
        assert stand() == vorher
    finally:
        con.execute("DELETE FROM ferien WHERE land = 'DE-E4'")
        con.commit()
        con.close()


# ------------------------------------------------------------------------------------------------------------- e)
@pytest.mark.rauch
def test_luecke_hauptseiten_fuer_skriptpruefung(leute, kein_fremdnetz, seiten_ordner):
    """Speichert die Haupt-Seiten (fertig gerendert, mit eingesetzten Grund-Skripten) für node werkzeuge/skripte_pruefen.js."""
    gespeichert = []
    for rolle, client in (("eltern", _pin(anmelden(leute["eltern"][0]))), ("kind", anmelden(leute["kind"][0]))):
        for pfad in HAUPTSEITEN:
            r = client.get(pfad)
            if r.status_code in (302, 403) and rolle == "kind":
                continue   # Seite ist nur für Eltern
            assert r.status_code == 200, (rolle, pfad, r.status_code)
            _speichern(seiten_ordner, rolle, pfad, r)
            gespeichert.append(f"{rolle}{pfad}")
    dateien = list(seiten_ordner.glob("*.html"))
    assert len(dateien) >= len(HAUPTSEITEN) + 4, gespeichert
    assert any("<script>" in d.read_text(encoding="utf-8") for d in dateien)

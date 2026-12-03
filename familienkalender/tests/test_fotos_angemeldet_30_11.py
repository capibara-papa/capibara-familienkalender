"""P1 (Papa „j“ 30.11.2026): Familienfotos der Diashow nur noch für den Wandbildschirm (localhost) oder Angemeldete.

Fremde Geräte im Heimnetz ohne Anmeldung: liste.json liefert die Einstellungen, aber keine Fotos; Bild, Vorschau und
Original → 403. Profilbilder, Kopf- und Hintergrundbild bleiben offen (die Anmeldeseite braucht sie).
"""
import re
from pathlib import Path

import pytest

from conftest import A, anmelden

FREMD = {"REMOTE_ADDR": "192.168.1.50"}


@pytest.fixture
def fotoordner(tmp_path, monkeypatch):
    for n in ("diashow_999.jpg", "diashow_999_t.jpg", "diashow_999_o.jpg"):
        (tmp_path / n).write_bytes(b"\xff\xd8\xff\xd9")
    monkeypatch.setattr(A, "FOTO_DIR", tmp_path)
    return tmp_path


def test_fremdes_geraet_ohne_anmeldung_bekommt_keine_fotos(fotoordner):
    c = A.app.test_client()
    d = c.get("/diashow/liste.json", environ_base=FREMD).get_json()
    assert d["fotos"] == [] and "sekunden" in d and "aktiv" in d
    for pfad in ("/diashow/999.jpg", "/diashow/999_t.jpg", "/diashow/999_o.jpg"):
        assert c.get(pfad, environ_base=FREMD).status_code == 403, pfad


def test_wandbildschirm_und_angemeldete_sehen_fotos(fotoordner, leute):
    wand = A.app.test_client()                       # test_client = 127.0.0.1 = Wandbildschirm
    for pfad in ("/diashow/999.jpg", "/diashow/999_t.jpg", "/diashow/999_o.jpg"):
        assert wand.get(pfad).status_code == 200, pfad
    c = anmelden(leute["eltern"][0])
    for pfad in ("/diashow/999.jpg", "/diashow/999_t.jpg", "/diashow/999_o.jpg"):
        assert c.get(pfad, environ_base=FREMD).status_code == 200, pfad
    assert c.get("/diashow/liste.json", environ_base=FREMD).status_code == 200


def test_anmeldeseite_bilder_bleiben_offen():
    c = A.app.test_client()
    for pfad in ("/bild/1", "/hintergrund-bild", "/kopfbild"):
        assert c.get(pfad, environ_base=FREMD).status_code in (200, 404), pfad   # 404 = Bild gibt es nicht, nie 403


def test_schoner_holt_liste_nach_dem_abmelden_neu():
    s = (Path(A.app.template_folder) / "woche.html").read_text(encoding="utf-8")
    teil = s[s.index('fetch("/logout", { credentials: "same-origin" })') - 600:]
    assert re.search(r"laden\(\)\.then\(los, los\)", teil[:900]), "nach dem Abmelden muss die Fotoliste neu geladen werden"


def test_spielname_nur_solange_die_szene_zu_sehen_ist():
    """Papa 30.11.: Igel → Fotos, der Name „Keks-Igel“ blieb oben stehen (die Szene war nur ausgeblendet)."""
    s = (Path(A.app.template_folder) / "woche.html").read_text(encoding="utf-8")
    teil = s[s.index('var schild = document.getElementById("schonerSpielName")'):][:900]
    assert 'lein._stopp && lein.style.opacity === "1"' in teil and "(zu_sehen && lein._paket)" in teil

"""Tests der zentralen Regelprüfung (familyos/regeln.py).

ZWECK:          Nachweis der Grundregeln 1, 2, 3, 4 und der Kompetenz-Matrix (7) auf Server-Ebene.
VERANTWORTUNG:  nur Testdaten.  ZUSAMMENSPIEL: conftest.py, familyos/regeln.py.
GRUNDREGELN:    1, 2, 3, 4, 7.
"""

from datetime import datetime

import pytest

from conftest import GESTERN, HEUTE, MORGEN, aufgabe, termin
from familyos import regeln
from familyos.regeln import RegelVerstoss


def _t(con, tid):
    return con.execute("SELECT * FROM termine WHERE id = ?", (tid,)).fetchone()


def _a(con, aid):
    return con.execute("SELECT * FROM aufgaben WHERE id = ?", (aid,)).fetchone()


# ---------- Regel 2: Kinder-Termin-Gesetz ----------

def test_eltern_tragen_direkt_ein(con, leute):
    assert regeln.termin_anlegen_entscheiden(con, leute["Mama"], [leute["Kind1"]["id"]], f"{MORGEN}T10:00") == "direkt"
    assert regeln.termin_anlegen_entscheiden(con, leute["Papa"], None, f"{HEUTE}T20:00") == "direkt"


def test_kind_fuer_sich_direkt(con, leute):
    k = leute["Kind1"]
    assert regeln.termin_anlegen_entscheiden(con, k, [k["id"]], f"{MORGEN}T15:00") == "direkt"


@pytest.mark.parametrize("fuer", ["Mama", "beide", "alle"])
def test_kind_fuer_andere_wird_vorschlag(con, leute, fuer):
    k = leute["Kind1"]
    ids = {"Mama": [leute["Mama"]["id"]], "beide": [k["id"], leute["Kind2"]["id"]], "alle": None}[fuer]
    assert regeln.termin_anlegen_entscheiden(con, k, ids, f"{MORGEN}T15:00") == "vorschlag"


def test_niemand_traegt_in_die_vergangenheit_ein(con, leute):
    for p in ("Papa", "Kind1"):
        with pytest.raises(RegelVerstoss) as e:
            regeln.termin_anlegen_entscheiden(con, leute[p], [leute[p]["id"]], f"{GESTERN}T10:00")
        assert e.value.code == 400


def test_kompetenz_entzogen(con, leute):
    k = leute["Kind1"]
    con.execute("INSERT INTO person_rechte VALUES (?, 'termine_eigene_anlegen', 0)", (k["id"],))
    assert regeln.termin_anlegen_entscheiden(con, k, [k["id"]], f"{MORGEN}T15:00") == "vorschlag"
    con.execute("INSERT INTO person_rechte VALUES (?, 'termine_vorschlagen', 0)", (k["id"],))
    with pytest.raises(RegelVerstoss) as e:
        regeln.termin_anlegen_entscheiden(con, k, [k["id"]], f"{MORGEN}T15:00")
    assert e.value.code == 403


# ---------- Regel 3: Lösch-Sperre ----------

@pytest.mark.parametrize("art", ["termin", "aufgabe"])
def test_kind_darf_nicht_loeschen(con, leute, art):
    with pytest.raises(RegelVerstoss) as e:
        regeln.loeschen_pruefen(con, leute["Kind1"], art)
    assert e.value.code == 403


@pytest.mark.parametrize("art", ["termin", "aufgabe"])
def test_eltern_duerfen_loeschen(con, leute, art):
    regeln.loeschen_pruefen(con, leute["Mama"], art)


def test_festes_recht_unabhaengig_von_einstellungen(con, leute):
    assert regeln.darf(con, leute["Kind1"], "termine_loeschen") is False
    assert regeln.darf(con, leute["Papa"], "aufgaben_loeschen") is True


def test_abhak_nachricht_mit_zeitstempel():
    titel, text = regeln.abhak_nachricht("Kind1", "Zimmer aufräumen", datetime(2026, 11, 13, 14, 5, 33))
    assert "Kind1" in titel
    assert text == "„Zimmer aufräumen“ – 13.11.2026, 14:05:33 Uhr"


def test_abhaken_eigene_ja_fremde_nein(con, leute):
    eigene = _a(con, aufgabe(con, leute["Kind1"]["id"], str(HEUTE)))
    fremde = _a(con, aufgabe(con, leute["Kind2"]["id"], str(HEUTE)))
    regeln.abhaken_pruefen(con, leute["Kind1"], eigene)
    with pytest.raises(RegelVerstoss):
        regeln.abhaken_pruefen(con, leute["Kind1"], fremde)
    regeln.abhaken_pruefen(con, leute["Mama"], fremde)


# ---------- Regel 4: Vergangenheit ----------

def test_eltern_loeschen_keine_vergangenen_termine(con, leute):
    alt = _t(con, termin(con, 1, f"{GESTERN}T10:00", f"{GESTERN}T11:00"))
    with pytest.raises(RegelVerstoss):
        regeln.loeschen_pruefen(con, leute["Papa"], "termin", alt)


def test_bearbeiten_vergangen_und_recht(con, leute):
    alt = _t(con, termin(con, 1, f"{GESTERN}T10:00", f"{GESTERN}T11:00"))
    neu = _t(con, termin(con, 1, f"{MORGEN}T10:00", f"{MORGEN}T11:00"))
    with pytest.raises(RegelVerstoss):
        regeln.termin_aendern_pruefen(con, leute["Papa"], alt)
    regeln.termin_aendern_pruefen(con, leute["Papa"], neu)
    with pytest.raises(RegelVerstoss):
        regeln.termin_aendern_pruefen(con, leute["Kind1"], neu)


@pytest.mark.parametrize("wert,erwartet", [
    (f"{GESTERN}", True), (f"{GESTERN}T23:59", True), (f"{GESTERN} 23:59:59", True),
    (f"{HEUTE}", False), (f"{HEUTE}T00:00", False), (f"{MORGEN}", False),
])
def test_ist_vergangen_formate(wert, erwartet):
    assert regeln.ist_vergangen(wert) is erwartet


def test_regel_und_trigger_stimmen_ueberein(con):
    """Die Server-Prüfung und der Datenbank-Trigger müssen gleich entscheiden."""
    faelle = [
        (f"{GESTERN}T10:00", f"{GESTERN}T11:00", None, None),
        (f"{HEUTE}T10:00", f"{HEUTE}T11:00", None, None),
        (f"{GESTERN}T16:00", f"{GESTERN}T17:00", "woechentlich", None),
        ("2026-01-05T16:00", "2026-01-05T17:00", "woechentlich", str(GESTERN)),
    ]
    for start, ende, wdh, bis in faelle:
        tid = termin(con, 1, start, ende, wdh, bis)
        erlaubt = regeln.termin_aenderbar(_t(con, tid))
        try:
            con.execute("UPDATE termine SET titel = 'x' WHERE id = ?", (tid,))
            trigger = True
        except Exception:
            trigger = False
        assert erlaubt == trigger, (start, wdh, bis)


# ---------- Regel 1 ----------

def test_kalender_nicht_abschaltbar(con):
    with pytest.raises(RegelVerstoss) as e:
        regeln.modul_schalten_pruefen(con, "kalender", False)
    assert e.value.code == 403
    regeln.modul_schalten_pruefen(con, "musik", False)

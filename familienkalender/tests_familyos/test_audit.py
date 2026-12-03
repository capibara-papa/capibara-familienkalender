"""Tests des Protokolls mit Prüfsummen-Kette (familyos/audit.py).

ZWECK:          Nachweis, dass Manipulationen am Protokoll erkannt werden (Grundregel 5) und
                das Löschen nach Ablauf der Aufbewahrung keinen Fehlalarm auslöst.
VERANTWORTUNG:  nur Testdaten.  ZUSAMMENSPIEL: conftest.py, familyos/audit.py.
GRUNDREGELN:    5.
"""

from familyos import audit


def _drei(con):
    for i in range(3):
        audit.eintragen(con, "Papa", f"Aktion {i}")
    audit.versiegeln(con)


def test_unveraendert_ok(con):
    _drei(con)
    assert audit.pruefen(con) == []


def test_alte_app_eintraege_werden_mitversiegelt(con):
    _drei(con)
    con.execute("INSERT INTO historie (benutzer, aktion) VALUES ('Mama', 'von app.py')")
    assert audit.versiegeln(con) == 1
    assert audit.pruefen(con) == []


def test_veraenderung_wird_erkannt(con):
    _drei(con)
    con.execute("DROP TRIGGER historie_kein_update")  # so, wie es nur mit Dateizugriff ginge
    con.execute("UPDATE historie SET aktion = 'gefälscht' WHERE aktion = 'Aktion 1'")
    assert any("verändert" in b for b in audit.pruefen(con))


def test_loeschung_in_der_mitte_wird_erkannt(con):
    _drei(con)
    con.execute("DROP TRIGGER historie_loeschen_nur_alt")
    con.execute("DELETE FROM historie WHERE aktion = 'Aktion 1'")
    assert any("fehlt" in b for b in audit.pruefen(con))


def test_ablauf_der_aufbewahrung_kein_fehlalarm(con):
    con.execute("INSERT INTO historie (zeit, benutzer, aktion) VALUES (datetime('now','localtime','-400 days'), 'Papa', 'uralt')")
    _drei(con)
    con.execute("DELETE FROM historie WHERE zeit < datetime('now','localtime','-365 days')")  # wie app.py
    audit.versiegeln(con)
    assert audit.pruefen(con) == []

"""30.11.2026 (Team-Durchsicht „Betrieb“): Hitze-Warnung kommt IMMER (nicht nur mit dem Schalter für die
Abschalt-Nachricht) – am 30.11. lief der Kalender-Rechner auf 90 °C, ohne dass jemand gewarnt wurde."""
import sqlite3

from conftest import KOPIE


def test_hitze_warnung_unabhaengig_vom_schalter(monkeypatch):
    import app as AP
    import kiosk_waechter as KW
    import lh_pruefen
    gesendet = []
    monkeypatch.setattr(AP, "ntfy_senden", lambda *a, **k: gesendet.append(a) or True)
    monkeypatch.setattr(lh_pruefen, "empfaenger", lambda: "kanal-test")
    monkeypatch.setattr(KW, "temperatur", lambda: 91)
    monkeypatch.setattr(KW, "STAND", KOPIE / "hitze_stand_test.json")
    (KOPIE / "hitze_stand_test.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(KW, "stand_lesen", lambda: {"heiss_mal": 1, "heiss_gemeldet": 0})
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db")
    try:
        con.execute("INSERT OR REPLACE INTO einstellungen (schluessel, wert) VALUES ('aus_meldung', '0')"); con.commit()
        ergebnis = KW.hitze_pruefen()
        assert "Warnung geschickt" in ergebnis and len(gesendet) == 1 and "91 °C" in gesendet[0][0]
    finally:
        con.execute("DELETE FROM einstellungen WHERE schluessel = 'aus_meldung'"); con.commit(); con.close()
        (KOPIE / "hitze_stand_test.json").unlink(missing_ok=True)


def test_hitze_sendefehler_wird_gemeldet(monkeypatch, capsys):
    import app as AP
    import kiosk_waechter as KW
    import lh_pruefen

    def kaputt(*a, **k):
        raise RuntimeError("ntfy nicht erreichbar")
    monkeypatch.setattr(AP, "ntfy_senden", kaputt)
    monkeypatch.setattr(lh_pruefen, "empfaenger", lambda: "kanal-test")
    monkeypatch.setattr(KW, "temperatur", lambda: 92)
    monkeypatch.setattr(KW, "STAND", KOPIE / "hitze_stand_test.json")
    monkeypatch.setattr(KW, "stand_lesen", lambda: {"heiss_mal": 1, "heiss_gemeldet": 0})
    try:
        KW.hitze_pruefen()
        assert "Hitze-Warnung nicht gesendet: ntfy nicht erreichbar" in capsys.readouterr().out
    finally:
        (KOPIE / "hitze_stand_test.json").unlink(missing_ok=True)

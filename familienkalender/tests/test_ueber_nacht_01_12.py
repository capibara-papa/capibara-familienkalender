"""01.12.2026: Termine über Mitternacht werden je Tag zerlegt (Papa, Foto eines Dienstplans: „wenn ein Termin in den
nächsten Tag geht, soll dieser zerlegt werden und dann nur bis zum Termin-Ende angezeigt werden“).
"""
import sqlite3
from datetime import date, timedelta

from conftest import KOPIE, A, anmelden

H = date.today()
T = lambda n: (H + timedelta(days=n)).isoformat()   # noqa: E731


def _z(titel, start, ende, ganz=0):
    return {"titel": titel, "start": start, "ende": ende, "ganztaegig": ganz, "fahrzeit": 15}


def test_zerlegen_einheit():
    zeilen = [_z("Ganztags", T(0) + "T00:00", T(0) + "T23:59", 1), _z("Nachtschicht", T(0) + "T20:10", T(1) + "T21:55"),
              _z("Flug", T(1) + "T21:55", T(2) + "T07:05"), _z("Lang", T(0) + "T18:00", T(3) + "T09:00"),
              _z("Bis Mitternacht", T(0) + "T22:00", T(1) + "T00:00"), _z("Normal", T(1) + "T10:00", T(1) + "T11:00"),
              _z("Gestern los", T(-1) + "T23:00", T(0) + "T02:00"),
              _z("Ganztags2", T(1) + "T00:00", T(1) + "T23:59", 1)]
    zeilen.sort(key=lambda z: z["start"])          # wie in woche()
    j = A.termine_nach_tagen(zeilen, H, H + timedelta(days=10))
    zeit = lambda tag: [(x["titel"], x.get("anzeige_von", x["start"][11:16]), x.get("anzeige_bis", x["ende"][11:16]))   # noqa: E731
                        for x in j.get(T(tag), [])]
    assert zeit(0) == [("Ganztags", "00:00", "23:59"), ("Gestern los", "00:00", "02:00"), ("Lang", "18:00", "24:00"),
                       ("Nachtschicht", "20:10", "24:00"), ("Bis Mitternacht", "22:00", "24:00")]
    # Folgetag: ganztägige zuerst, dann die Fortsetzungen, dann der Rest des Tages
    assert zeit(1) == [("Ganztags2", "00:00", "23:59"), ("Nachtschicht", "00:00", "21:55"), ("Lang", "00:00", "24:00"),
                       ("Normal", "10:00", "11:00"), ("Flug", "21:55", "24:00")]
    assert zeit(2) == [("Flug", "00:00", "07:05"), ("Lang", "00:00", "24:00")]
    assert zeit(3) == [("Lang", "00:00", "09:00")]
    teil = j[T(2)][0]   # Flug (endet 07:05) vor Lang (endet später)
    assert teil["folgeteil"] and teil["fahrzeit"] is None and teil["start"] == T(1) + "T21:55"   # echte Zeiten bleiben
    assert all(not x.get("folgeteil") for x in j[T(0)] if x["titel"] != "Gestern los")


def test_woche_zeigt_teile(leute):
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db", timeout=20)
    p = leute["eltern"][0]
    ids = [con.execute("INSERT INTO termine (titel, person_id, start, ende, ganztaegig, erstellt_von) VALUES (?, ?, ?, ?, 0, ?)",
                       (titel, p["id"], s, e, p["id"])).lastrowid
           for titel, s, e in (("Prüf-Nachttermin", T(0) + "T21:55", T(1) + "T07:05"),
                               ("Prüf-Gestern-los", T(-1) + "T22:30", T(0) + "T06:15"))]
    con.commit()
    try:
        s = anmelden(p).get("/woche").get_data(as_text=True)
        assert s.count("Prüf-Nachttermin") >= 2                       # heute UND morgen
        assert "21:55<span class=\"sk-extra\">–24:00" in s and "00:00<span class=\"sk-extra\">–07:05" in s
        assert "Prüf-Gestern-los" in s and "00:00<span class=\"sk-extra\">–06:15" in s   # gestern begonnen, heute sichtbar
    finally:
        con.execute(f"DELETE FROM termine WHERE id IN ({','.join('?' * len(ids))})", ids)
        con.commit()
        con.close()


def test_handy_zeigt_teile(leute):
    """Gate 2: /handy nutzt dieselben Tage – Folgeteil zeigt 00:00 bis Ende, Details mit Datum."""
    con = sqlite3.connect(KOPIE / "familie/daten/familie.db", timeout=20)
    p = leute["eltern"][0]
    tid = con.execute("INSERT INTO termine (titel, person_id, start, ende, ganztaegig, erstellt_von) VALUES (?, ?, ?, ?, 0, ?)",
                      ("Prüf-Handy-Nacht", p["id"], T(-1) + "T22:30", T(0) + "T06:15", p["id"])).lastrowid
    con.commit()
    try:
        s = anmelden(p).get("/handy").get_data(as_text=True)
        assert "Prüf-Handy-Nacht" in s and "00:00<small>bis 06:15</small>" in s
        h, g = date.today(), date.today() - timedelta(days=1)
        assert f"{g.day:02d}.{g.month:02d}. 22:30 – {h.day:02d}.{h.month:02d}. 06:15 Uhr" in s
    finally:
        con.execute("DELETE FROM termine WHERE id = ?", (tid,))
        con.commit()
        con.close()

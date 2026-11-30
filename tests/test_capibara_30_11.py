"""30.11.2026 (Papa: „Namensschilder schauen trostlos aus“): Personen ohne eigenes Foto bekommen ein Capibara.

/bild/<id> ohne Datei → Capibara (200, Bild) statt 404. Wochenansicht und Anmeldeseite zeigen bei Personen ohne Foto
/static/capibara/capi_N.jpg. Das „verrückte“ Platzhalter-Emoji für den freien Platz bleibt.
"""
from pathlib import Path

from conftest import A
from test_sicherheit_30_11 import FREMD, _person, _weg


def test_zuordnung_fest_und_dateien_da():
    assert A.capi_bild(1) == "/static/capibara/capi_1.jpg" and A.capi_bild(11) == "/static/capibara/capi_1.jpg"
    assert A.capi_bild(0) == "/static/capibara/capi_1.jpg" and A.capi_bild(10) == "/static/capibara/capi_10.jpg"
    for i in range(1, 11):
        datei = Path(A.app.static_folder) / "capibara" / f"capi_{i}.jpg"
        assert datei.exists() and datei.stat().st_size < 40_000, datei


def test_bild_ohne_datei_liefert_capibara(tmp_path, monkeypatch):
    monkeypatch.setattr(A, "FOTO_DIR", tmp_path)          # leer: kein profil_*.jpg
    r = A.app.test_client().get("/bild/3", environ_base=FREMD)
    assert r.status_code == 200 and r.mimetype == "image/jpeg"
    assert r.data == (Path(A.app.static_folder) / "capibara" / "capi_3.jpg").read_bytes()


def test_wochenansicht_und_anmeldung_zeigen_capibara_ohne_foto():
    con, p = _person("kind")
    try:
        assert not p["bild"]
        c = A.app.test_client()
        nr = A.capi_nr(p["id"])
        login = c.get(f"/login?p={p['id']}").get_data(as_text=True)
        assert f"/static/capibara/capi_{nr}.jpg" in login
        woche = c.get("/woche").get_data(as_text=True)
        assert f"/static/capibara/capi_{nr}.jpg" in woche
    finally:
        _weg(con, p)


def test_platzhalter_emoji_bleibt():
    s = (Path(A.app.template_folder) / "basis.html").read_text(encoding="utf-8")
    assert '<span class="ph-emoji">{{ k.platzhalter }}</span>' in s

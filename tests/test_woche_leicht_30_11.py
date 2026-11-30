"""30.11.2026: Wochenansicht leichter – Animationen BLEIBEN, nur unnötige Arbeit fällt weg.

WAS:    Kleine Textprüfungen an der Vorlage woche.html (aus der Prüfkopie):
        (A) Tage außerhalb des Sichtbereichs bekommen „aus-sicht“ (IntersectionObserver mit root = Plan), CSS lässt
            dort nur die Animationen ruhen (animation-play-state: paused) – nichts wird entfernt (kein animation: none).
        (B) Die „Zurück zu heute“-Knöpfe rechnen nicht mehr jede Sekunde, sondern bei Scrollen/Größenänderung
            (ResizeObserver) und höchstens alle 30 s als Sicherheitsnetz.
        (C) Das Schoner-Radio rechnet nichts, solange der Schoner aus ist.
        Dazu: kein replaceState (Regel 28.11.).
"""
import re

from conftest import A, KOPIE  # noqa: F401

VORLAGE = KOPIE / "familie/app/templates/woche.html"


def _text():
    return VORLAGE.read_text(encoding="utf-8")


def test_aus_sicht_css_pausiert_nur():
    t = _text()
    regel = re.search(r"#skPlan \.aus-sicht, #skPlan \.aus-sicht \*,[^{]*\{([^}]*)\}", t)
    assert regel, "CSS-Regel für .aus-sicht fehlt"
    inhalt = regel.group(1)
    assert "animation-play-state: paused" in inhalt
    assert "animation: none" not in inhalt and "display" not in inhalt and "visibility" not in inhalt
    assert "#skPlan .aus-sicht *::after" in t   # auch Pseudo-Elemente (z. B. Mahn-Chip ::after)


def test_beobachter_setzt_aus_sicht():
    t = _text()
    assert "new IntersectionObserver(" in t
    assert 'classList.toggle("aus-sicht", !e.isIntersecting)' in t
    assert 'root: plan, rootMargin: "300px 0px"' in t
    assert "rumpf.children" in t


def test_kein_sekundentakt_fuer_heute_knoepfe():
    t = _text()
    assert "setInterval(lage, 1000)" not in t
    assert t.count("setInterval(lage, window.ResizeObserver ? 30000 : 1000)") == 2
    assert t.count("lageBeiGroesse(lage);") == 2
    assert "function lageBeiGroesse(fn)" in t and "new ResizeObserver(" in t


def test_schoner_radio_fruehausstieg():
    t = _text()
    i = t.index('// test003: Sender + Radiotext im Bildschirmschoner')
    teil = t[i:i + 3000]
    a = teil.index('if (schoner.style.display === "none")')
    b = teil.index("getComputedStyle(schoner)")
    assert a < b


def test_kein_replacestate():
    assert "replaceState" not in _text()

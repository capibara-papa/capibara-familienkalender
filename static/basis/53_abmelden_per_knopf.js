// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  // Schritt 166: Abmelden per Knopf 🚪 merken -> danach fliegt die Leiste herein
  document.addEventListener("click", function (e) {
    if (e.target.closest && e.target.closest('a[href="/logout"]')) {
      e.preventDefault();  // Schritt 209: statt Neuaufbau sanft abmelden
      if (window.sanftAbmelden) { window.sanftAbmelden(); } else { location.href = "/logout"; }
    }
  }, true);
  // Schritt 166/234: Leiste einblenden, sobald die Seite samt Bildern fertig ist
  (function () {
    var html = document.documentElement, kopf = document.querySelector("header"), los = false;
    if (!html.classList.contains("leiste-einflug") || !kopf) { return; }
    function einfliegen() {
      if (los) { return; }
      los = true;
      if (!kopf.animate) { html.classList.remove("leiste-einflug"); return; }
      // Schritt 236: das Einblenden macht allein das Stylesheet (@keyframes leisteDa).
      // So kann keine haengende Animation die Leiste unsichtbar halten.
      html.classList.remove("leiste-einflug");
    }
    if (document.readyState === "complete") { einfliegen(); } else { window.addEventListener("load", einfliegen); }
    setTimeout(einfliegen, 1500);                           // spätestens dann, falls ein Bild hängt
  })();

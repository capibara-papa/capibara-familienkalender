// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  // Schritt 170: Deckel weggleiten lassen, sobald alles (auch Bilder) geladen ist - spätestens nach 2 s
  (function () {
    var html = document.documentElement, los = false;
    if (!html.classList.contains("schoner-deckel")) { return; }
    function weg() {
      if (los) { return; }
      los = true;
      requestAnimationFrame(function () { requestAnimationFrame(function () {
        html.classList.add("deckel-weg");
        setTimeout(function () { html.classList.remove("schoner-deckel", "deckel-weg"); }, 1300);
      }); });
    }
    if (document.readyState === "complete") { setTimeout(weg, 150); } else { window.addEventListener("load", function () { setTimeout(weg, 150); }); }
    setTimeout(weg, 2000);
  })();

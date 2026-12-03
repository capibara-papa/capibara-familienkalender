// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  (function () {
    // Schritt 213/234: beim Seitenwechsel bleibt alles stehen; den Übergang macht der Browser
    // als ruhige Überblendung (siehe @view-transition weiter oben).
    window.wegGleiten = function (danach) {
      danach();
    };
    // Klicks auf Links in der Leiste und in der Krone abfangen
    var kopf = document.querySelector("header");
    if (!kopf) { return; }
    kopf.addEventListener("click", function (e) {
      var a = e.target.closest("a");
      if (!a || a.closest(".kreise")) { return; }  // Kreise haben ihre eigene Animation
      var h = a.getAttribute("href") || "";
      if (!h || h.charAt(0) === "#" || a.target === "_blank" || e.ctrlKey || e.metaKey || e.shiftKey) { return; }
      var ziel = new URL(a.href, location.href);
      if (ziel.origin !== location.origin) { return; }
      e.preventDefault();
      window.wegGleiten(function () { location.href = ziel.href; });
    });
  })();

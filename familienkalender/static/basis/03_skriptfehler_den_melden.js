// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  // test003: Skriptfehler an den Pi melden (daten/js_fehler.log) – damit Fehler auf einzelnen Geräten gefunden werden
  (function () {
    var n = 0;
    function melden(text, quelle, zeile) {
      if (++n > 5 || !navigator.sendBeacon) { return; }
      try { navigator.sendBeacon("/js-fehler", new Blob([JSON.stringify({ seite: location.pathname, text: String(text).slice(0, 300),
            quelle: String(quelle || "").slice(-120), zeile: zeile || "", browser: navigator.userAgent })], { type: "application/json" })); } catch (e) {}
    }
    window.addEventListener("error", function (e) { melden(e.message, e.filename, e.lineno + ":" + e.colno); });
    window.addEventListener("unhandledrejection", function (e) { melden("Promise: " + (e.reason && (e.reason.message || e.reason)), "", ""); });
  })();

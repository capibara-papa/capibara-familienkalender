// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  // 23.11.2026 (Meldung „Musik angeklickt und komme nicht heraus“): am Wandbildschirm führt ein Tipp NEBEN den Inhalt immer
  // zurück – offene Fenster (dialog) schließen sich, auf anderen Seiten geht es zur Wochenansicht.
  (function () {
    if (!/^(localhost|127\.0\.0\.1)$/.test(location.hostname) || window.__danebenZurueck) { return; }
    window.__danebenZurueck = true;
    document.addEventListener("click", function (e) {
      var t = e.target;
      if (t && t.tagName === "DIALOG" && t.open) {   // Tipp auf den abgedunkelten Rand eines Fensters
        var r = t.getBoundingClientRect();
        if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) { t.close(); }
        return;
      }
      if (t !== document.body && t !== document.documentElement && !(t && t.tagName === "MAIN")) { return; }
      if (document.querySelector("dialog[open], #anmeldeSchicht, #qrSchicht, #famRund.offen, #schoner[style*='block']")) { return; }
      if (/^\/(woche)?$/.test(location.pathname) || location.pathname.indexOf("/login") === 0) { return; }
      var m = document.querySelector("main");
      if (m && t === m) {   // Klick auf den Rand des Inhaltsbereichs selbst (nicht auf eine Karte darin)
        var k = Array.prototype.some.call(m.children, function (c) { var r = c.getBoundingClientRect(); return e.clientX >= r.left && e.clientX <= r.right && e.clientY >= r.top && e.clientY <= r.bottom; });
        if (k) { return; }
      }
      if (window.seiteWechseln) { window.seiteWechseln("/woche", true); } else { location.href = "/woche"; }
    });
  })();

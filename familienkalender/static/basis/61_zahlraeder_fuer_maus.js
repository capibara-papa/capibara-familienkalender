// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  // Schritt 179: Zahlräder für Maus und Mausrad - über das ganze Dokument, damit es auch nach weichem Seitenwechsel klappt
  (function () {
    var SCHRITT = 40;                                     // Höhe einer Zahl im Rad
    function einrasten(l) { l.scrollTo({ top: Math.round(l.scrollTop / SCHRITT) * SCHRITT, behavior: "smooth" }); }

    // Mausrad: genau eine Zahl pro Raste, die Seite scrollt dabei nicht mit
    var sperre = 0;
    document.addEventListener("wheel", function (e) {
      var l = e.target.closest && e.target.closest(".zr-liste");
      if (!l) { return; }
      e.preventDefault();
      var jetzt = Date.now();
      if (jetzt - sperre < 70) { return; }                // schnelle Touchpad-Ereignisse bündeln
      sperre = jetzt;
      var ziel = (Math.round(l.scrollTop / SCHRITT) + (e.deltaY > 0 ? 1 : -1)) * SCHRITT;
      l.scrollTo({ top: Math.max(0, Math.min(l.scrollHeight - l.clientHeight, ziel)), behavior: "smooth" });
    }, { passive: false });

    // Mit der Maus ziehen wie am Handy (Finger wischt sowieso schon selbst)
    var zug = null;
    document.addEventListener("pointerdown", function (e) {
      var l = e.target.closest && e.target.closest(".zr-liste");
      if (!l || e.pointerType !== "mouse" || e.button !== 0) { return; }
      e.preventDefault();                                 // kein Text markieren
      zug = { l: l, y: e.clientY, top: l.scrollTop, bewegt: false };
      l.classList.add("zieht");
    });
    document.addEventListener("pointermove", function (e) {
      if (!zug) { return; }
      var dy = e.clientY - zug.y;
      if (Math.abs(dy) > 4) { zug.bewegt = true; }
      zug.l.scrollTop = zug.top - dy;
    });
    document.addEventListener("pointerup", function () {
      if (!zug) { return; }
      var z = zug;
      z.l.classList.remove("zieht");
      einrasten(z.l);
      zug = null;
      if (z.bewegt) {                                     // nach dem Ziehen keinen "Antippen"-Sprung auslösen
        document.addEventListener("click", function weg(ev) { ev.stopPropagation(); ev.preventDefault(); }, { capture: true, once: true });
        setTimeout(function () { zug = null; }, 0);
      }
    });
  })();

// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  // 23.11.2026: Fingertipp/Klick am Wandbildschirm weckt den Monitor, falls er aus ist (höchstens alle 15 s nachfragen)
  (function () {
    var imRahmen = false; try { imRahmen = window.top !== window && !window.top.FS_HUELLE; } catch (x) { imRahmen = true; }   // 24.11.: Hülle-Rahmen darf wecken
    if (!/^(localhost|127\.0\.0\.1)$/.test(location.hostname) || imRahmen || window.__wach) { return; }
    window.__wach = true;
    var zuletzt = 0;
    ["pointerdown", "touchstart", "keydown"].forEach(function (t) {
      document.addEventListener(t, function () {
        var j = Date.now(); if (j - zuletzt < 15000) { return; } zuletzt = j;
        try { fetch("/monitor-wach", { method: "POST", keepalive: true }).catch(function () {}); } catch (e) {}
      }, { capture: true, passive: true });
    });
    window.__wachFrei = function () { zuletzt = 0; };   // 24.11.: nach „Monitor aus“ weckt gleich der nächste Tipp
  })();

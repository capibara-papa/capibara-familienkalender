// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  // test003 (Wunsch): Auswahl in Einstellungen & Co. speichern, ohne dass die Seite sichtbar neu aufbaut und nach oben springt.
  // Vor dem Absenden wird die Stelle gemerkt; die neue Seite stellt sie wieder her, bevor sie überhaupt gezeigt wird.
  (function () {
    try {
      var st = JSON.parse(sessionStorage.getItem("bleibStelle") || "null");
      sessionStorage.removeItem("bleibStelle");
      if (st && st.pfad === location.pathname && !location.hash && Date.now() - st.zeit < 15000) {
        var h = document.documentElement, alt = h.style.scrollBehavior;
        h.style.scrollBehavior = "auto";
        window.scrollTo(0, st.y);
        h.style.scrollBehavior = alt;
        window.addEventListener("load", function () { if (Math.abs(window.scrollY - st.y) > 30) { window.scrollTo(0, st.y); } });
      }
    } catch (e) {}
    document.addEventListener("submit", function (ev) {
      var f = ev.target;
      if (ev.defaultPrevented || !f || (f.method || "").toLowerCase() !== "post" || (f.target && f.target !== "_self")) { return; }
      var ziel = new URL(f.getAttribute("action") || location.href, location.href);
      if (ziel.pathname !== location.pathname) { return; }   // nur wenn man auf derselben Seite bleibt
      try { sessionStorage.setItem("bleibStelle", JSON.stringify({ pfad: location.pathname, y: window.scrollY, zeit: Date.now() })); } catch (e) {}
      window.__sanft = true;   // kein Überblenden beim Seitenwechsel
    });
  })();

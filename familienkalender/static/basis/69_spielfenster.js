// 03.12.2026 (Papa: „ab 18:30 keine Spiele mehr zulassen! auch nicht als Bildschirmschoner … sofort abstellen“).
// Nur am Wandbildschirm. Die Seite weiß beim Laden, ob Spiele erlaubt sind (window.SPIELE_ERLAUBT). Alle 30 s fragt der
// Wächter /spielfenster.json – ändert sich das (Uhrzeit erreicht, „heute keine Spiele mehr“, Schalter), lädt er die Seite
// GANZ neu, auch mitten im Spiel (sonst wartet der Kalender absichtlich, bis ein Spiel vorbei ist). Lief der Schoner,
// kommt er nach dem Neuladen sofort wieder – dann ohne Spiele.
// Gate 1: höchstens ein Neuladen je Minute (Schutz vor Endlos-Neuladen); Fehler/Zeitüberschreitung → nichts tun.
(function () {
  if (typeof window.SPIELE_ERLAUBT !== "boolean" || !window.fetch) { return; }
  var war = window.SPIELE_ERLAUBT, laeuft = false;
  function pruefen() {
    if (laeuft) { return; }
    var ab = window.AbortController ? new AbortController() : null, uhr = ab ? setTimeout(function () { ab.abort(); }, 5000) : null;
    fetch("/spielfenster.json", { cache: "no-store", credentials: "same-origin", signal: ab ? ab.signal : undefined })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (d) {
        if (uhr) { clearTimeout(uhr); }
        if (!d || typeof d.erlaubt !== "boolean" || d.erlaubt === war) { return; }
        var zuletzt = 0;
        try { zuletzt = +sessionStorage.getItem("spielfensterNeu") || 0; } catch (e) {}
        if (Date.now() - zuletzt < 60000) { return; }               // Bremse
        laeuft = true;
        try {
          sessionStorage.setItem("spielfensterNeu", String(Date.now()));
          if (document.documentElement.classList.contains("schoner-an")) { sessionStorage.setItem("schonerDirekt", "1"); }
        } catch (e) {}
        var ziel = location.pathname === "/" ? "/woche" : location.pathname;
        if (window.SW && window.SW.voll) { window.SW.voll(ziel); } else { location.replace(ziel); }
      }).catch(function () { if (uhr) { clearTimeout(uhr); } });
  }
  setInterval(pruefen, 30000);
  window.SPIELFENSTER = { pruefen: pruefen };   // für Prüfungen
})();

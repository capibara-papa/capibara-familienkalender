// 23.11.2026 (Meldung „F1 → Hilfe des Browsers, kam nicht mehr zurück“): Am Wandbildschirm (localhost) Tasten sperren, die den
// Browser aus der Seite führen (F1 Hilfe, F3/Strg+F Suchen, F7 Textcursor, F12, Strg+H/J/O/P/S/U/D …). Am Handy/PC: keine Wirkung.
(function () {
  if (!/^(localhost|127\.0\.0\.1)$/.test(location.hostname)) { return; }
  // 23.11.2026 (Wunsch „das Maussymbol nervt“): am Wandbildschirm nie einen Mauszeiger zeigen
  var st = document.createElement("style"); st.textContent = "*, *::before, *::after { cursor: none !important; }";
  (document.head || document.documentElement).appendChild(st);
  var F = { F1: 1, F3: 1, F6: 1, F7: 1, F10: 1, F11: 1, F12: 1, BrowserBack: 1, BrowserForward: 1, BrowserHome: 1, BrowserSearch: 1, Help: 1 };
  var STRG = { f: 1, g: 1, h: 1, j: 1, o: 1, p: 1, s: 1, u: 1, d: 1, e: 1, k: 1, l: 1 };
  window.addEventListener("keydown", function (e) {
    var k = (e.key || "").toLowerCase();
    if (F[e.key] || F[e.code] || ((e.ctrlKey || e.metaKey) && !e.altKey && STRG[k]) || (e.altKey && (k === "home" || k === "arrowleft" || k === "arrowright"))) {
      e.preventDefault(); e.stopPropagation();
    }
  }, true);
  window.addEventListener("help", function (e) { e.preventDefault(); }, true);
})();

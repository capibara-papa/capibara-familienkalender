// 24.11.2026 (Wunsch „Nachlaufen bitte überall im Kalender“): Am Wandbildschirm lässt sich jede Seite und jede Liste mit
// gedrückter Maus ziehen – beim Loslassen gleitet sie mit Schwung weiter und bremst sanft ab (wie mit dem Finger am Handy).
// WO:     nur am Kiosk (localhost); am Handy/PC bleibt alles wie gewohnt (dort markiert die Maus Text).
// FINGER: Der Browser lässt mit dem Finger ohnehin schon nachlaufen – hier wird nur die Maus behandelt.
// AUSNAHMEN: Bereiche mit eigenem Ziehen (Wochenplan data-schwung, Uhrzeit-Räder, Essen verschieben, PIN-Tasten, Muster,
//          Eingabefelder, Schieberegler, Zeichenflächen) bleiben unberührt.
// Ein Tipp hält das Gleiten sofort an; nach einem Zug löst das Loslassen keinen Klick aus.
(function () {
  "use strict";
  if (window.__nachlauf || !/^(localhost|127\.0\.0\.1)$/.test(location.hostname)) { return; }
  window.__nachlauf = true;

  var AUSNAHME = "input, textarea, select, option, [contenteditable=''], [contenteditable='true'], canvas, video, audio, iframe, " +
                 "[draggable='true'], [data-schwung], [data-essen], .zr-liste, .zeit-rad, .muster-feld, .ziffern-tasten, " +
                 ".anmelde-tasten, .kein-nachlauf";
  var st = document.createElement("style");
  st.textContent = "html.nachlauf-zieht, html.nachlauf-zieht * { user-select: none !important; scroll-snap-type: none !important; " +
                   "scroll-behavior: auto !important; }";
  (document.head || document.documentElement).appendChild(st);

  function rollbar(el, achse) {
    var s = getComputedStyle(el), o = achse === "y" ? s.overflowY : s.overflowX;
    if (achse === "y") { return /(auto|scroll)/.test(o) && el.scrollHeight > el.clientHeight + 2; }
    return /(auto|scroll)/.test(o) && el.scrollWidth > el.clientWidth + 2;
  }
  // nächster rollbarer Bereich über dem Ziel (sonst die ganze Seite)
  function bereichSuchen(el) {
    var seite = document.scrollingElement || document.documentElement;
    for (var e = el; e && e !== document.body && e !== document.documentElement; e = e.parentElement) {
      var y = rollbar(e, "y"), x = rollbar(e, "x");
      if (y || x) { return { box: e, y: y, x: x }; }
    }
    // 24.11.2026: die Seite nur verschieben, wenn sie scrollen darf (feste Aufteilung: overflow hidden)
    var darf = getComputedStyle(document.documentElement).overflowY !== "hidden" && getComputedStyle(document.body).overflowY !== "hidden";
    return { box: seite, y: darf && seite.scrollHeight > seite.clientHeight + 2, x: false };
  }

  var zug = null, lauf = null, schlucken = false;
  function anhalten() { if (lauf) { cancelAnimationFrame(lauf); lauf = null; } }

  document.addEventListener("pointerdown", function (e) {
    anhalten();
    if (e.pointerType !== "mouse" || e.button !== 0 || !e.target.closest) { return; }
    if (e.target.closest(AUSNAHME) || e.target.closest("dialog .zeit-rad")) { return; }
    var b = bereichSuchen(e.target);
    if (!b.x && !b.y) { return; }
    zug = { b: b, sx: e.clientX, sy: e.clientY, l0: b.box.scrollLeft, t0: b.box.scrollTop, bewegt: false, spur: [] };
  }, true);

  window.addEventListener("pointermove", function (e) {
    if (!zug) { return; }
    var dx = e.clientX - zug.sx, dy = e.clientY - zug.sy;
    if (!zug.bewegt) {
      if (Math.abs(dx) + Math.abs(dy) < 8 || e.defaultPrevented) { return; }   // erst ab 8 px ist es ein Ziehen
      zug.bewegt = true;
      document.documentElement.classList.add("nachlauf-zieht");
      try { window.getSelection().removeAllRanges(); } catch (x) { /* egal */ }
    }
    if (zug.b.x) { zug.b.box.scrollLeft = zug.l0 - dx; }
    if (zug.b.y) { zug.b.box.scrollTop = zug.t0 - dy; }
    zug.spur.push({ t: performance.now(), x: e.clientX, y: e.clientY });
    if (zug.spur.length > 6) { zug.spur.shift(); }
    e.preventDefault();
  }, true);

  function loslassen() {
    if (!zug) { return; }
    var z = zug; zug = null;
    if (!z.bewegt) { return; }
    schlucken = true; setTimeout(function () { schlucken = false; }, 0);
    var a = z.spur[0], w = z.spur[z.spur.length - 1], vx = 0, vy = 0;
    if (a && w && w.t - a.t > 0 && performance.now() - w.t < 80) {   // vor dem Loslassen angehalten: kein Nachlaufen
      vx = -(w.x - a.x) / (w.t - a.t) * 16; vy = -(w.y - a.y) / (w.t - a.t) * 16;   // Pixel pro Bild
    }
    if (!z.b.x) { vx = 0; }
    if (!z.b.y) { vy = 0; }
    var zuletzt = performance.now();
    function schritt(jetzt) {
      var f = Math.min(3, (jetzt - zuletzt) / 16.7); zuletzt = jetzt;
      var reib = Math.pow(0.95, f);   // Reibung bremst sanft ab (auch bei langsamen Bildern gleich schnell)
      vx *= reib; vy *= reib;
      var l = z.b.box.scrollLeft, t = z.b.box.scrollTop;
      z.b.box.scrollLeft = l + vx * f; z.b.box.scrollTop = t + vy * f;
      var steht = z.b.box.scrollLeft === l && z.b.box.scrollTop === t;   // am Rand angekommen
      if (!steht && (Math.abs(vx) > 0.4 || Math.abs(vy) > 0.4)) { lauf = requestAnimationFrame(schritt); }
      else { lauf = null; document.documentElement.classList.remove("nachlauf-zieht"); }
    }
    if (Math.abs(vx) > 0.4 || Math.abs(vy) > 0.4) { lauf = requestAnimationFrame(schritt); }
    else { document.documentElement.classList.remove("nachlauf-zieht"); }
  }
  window.addEventListener("pointerup", loslassen, true);
  window.addEventListener("pointercancel", loslassen, true);
  window.addEventListener("wheel", anhalten, { passive: true, capture: true });
  // nach dem Ziehen keinen Klick auf das Element darunter auslösen
  document.addEventListener("click", function (e) {
    if (schlucken) { schlucken = false; e.preventDefault(); e.stopPropagation(); }
  }, true);
})();

// 03.12.2026 (Papa: „wir müssen den NUC kühler bekommen … hau das Sparprogramm rein als an“): ❄️ Ganz ruhig.
// Nur am Wandbildschirm (html.kiosk-ruhig). 30 s nach dem letzten Tippen hält an, was ENDLOS zeichnet:
// - Endlos-Animationen der Seite (CSS/Skript, iterations = Infinity) – NICHT die im Bildschirmschoner (#schoner).
//   Gate 2 (03.12.): Animationen mit Ende (Seitenwechsel/View-Transition, Aufräumen per onfinish, Einblenden) werden NIE
//   angehalten – auf deren Ende wartet Code, sonst bliebe die Seite mitten im Übergang hängen.
// - der animierte Seiten-Hintergrund (hgRuhe; neu_hg_einbinden lässt ihn bei „still-jetzt“ nicht von anderswo anlaufen),
//   Lottie-Figuren, Stickis/Wabbel (Klasse „still-jetzt“).
// Das Bild bleibt stehen, wie es ist. Ein Tipp/Taste → alles läuft weiter. Im Schoner bleibt die Seite darunter still.
(function () {
  var h = document.documentElement;
  if (!h.classList.contains("kiosk-ruhig") || !document.getAnimations) { return; }
  var RUHE_MS = 30000, letzte = Date.now(), still = false, angehalten = [];
  function endlos(a) {
    try { return a.effect && a.effect.getComputedTiming && a.effect.getComputedTiming().iterations === Infinity; }
    catch (e) { return false; }
  }
  function anhaltbar(a) {
    var e = a.effect, z = e && e.target;
    if (!z || z === h) { return false; }                                   // View-Transition (Ziel html) nie
    if (z.closest && z.closest("#schoner")) { return false; }
    return a.playState === "running" && endlos(a);
  }
  function anhalten() {
    document.getAnimations().forEach(function (a) {
      if (anhaltbar(a)) { try { a.pause(); angehalten.push(a); } catch (e) {} }
    });
  }
  function hgDarf() { return !h.classList.contains("schoner-an") && !h.classList.contains("nacht-an"); }
  function stillsetzen() {
    if (still) {                              // neu dazugekommene ENDLOS-Animationen auch anhalten (nur solche);
      anhalten();                             // nach einem Seitenwechsel startet der neue Hintergrund frisch → wieder ruhen
      if (window.hgRuhe) { window.hgRuhe(true); }
      return;
    }
    still = true; h.classList.add("still-jetzt");
    anhalten();
    if (window.lottie && lottie.freeze) { try { lottie.freeze(); } catch (e) {} }
    if (window.hgRuhe) { window.hgRuhe(true); }
  }
  function wecken() {
    letzte = Date.now();
    if (!still) { return; }
    still = false; h.classList.remove("still-jetzt");
    angehalten.forEach(function (a) { try { if (a.playState === "paused") { a.play(); } } catch (e) {} });
    angehalten = [];
    if (window.lottie && lottie.unfreeze) { try { lottie.unfreeze(); } catch (e) {} }
    if (window.hgRuhe && hgDarf()) { window.hgRuhe(false); }
  }
  ["pointerdown", "keydown", "wheel"].forEach(function (n) { document.addEventListener(n, wecken, true); });
  window.addEventListener("gamepadconnected", wecken);
  setInterval(function () {
    if (Date.now() - letzte >= RUHE_MS) { stillsetzen(); }
    // Schoner/Spiele sollen ihre Figuren behalten: solange der Schoner läuft, Lottie wieder freigeben (Seite bleibt still)
    if (still && h.classList.contains("schoner-an") && window.lottie && lottie.unfreeze) { try { lottie.unfreeze(); } catch (e) {} }
  }, 5000);
  window.GANZ_RUHIG = { wecken: wecken, still: function () { return still; } };   // für Prüfungen
})();

// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  (function () {
    // Animationen per Skript: sofort am Ende ankommen (Abläufe danach laufen trotzdem weiter)
    var orig = Element.prototype.animate;
    if (orig) {
      Element.prototype.animate = function (bilder, opt) {
        var o = typeof opt === "number" ? {} : Object.assign({}, opt || {});
        o.duration = 0; o.delay = 0; o.endDelay = 0; o.iterations = 1;
        return orig.call(this, bilder, o);
      };
    }
    window.TURBO = true;
  })();

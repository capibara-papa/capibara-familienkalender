// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  document.documentElement.classList.add("schlicht"); window.SCHNELL = true; window.RUHIG = true;
  (function () {
    var orig = Element.prototype.animate;
    if (!orig) { return; }
    Element.prototype.animate = function (k, o) {
      var x = typeof o === "number" ? { duration: 0 } : Object.assign({}, o || {}, { duration: 0, delay: 0, endDelay: 0 });
      if (x.iterations === Infinity) { x.iterations = 1; }
      return orig.call(this, k, x);
    };
  })();

// 25.11.2026: Röhrenfernseher-Effekt beim Ausschalten – gemeinsam für den Bildschirmschoner (woche.html, danach Monitor
// aus) und die Vorschau auf /wandbildschirm. Das Element wird heller, schnurrt senkrecht zu einem gleißend weißen Strich
// zusammen, der Strich zieht sich zum Punkt und verglimmt.
// AUFRUF: roehreEffekt(element, fertig)  – fertig() kommt, wenn der Punkt verglimmt ist; danach räumt
//         roehreEffekt.zurueck() alles wieder auf (Element sichtbar wie vorher).
(function () {
  "use strict";
  if (window.roehreEffekt) { return; }
  window.roehreEffekt = function (el, fertig) {
    var schwarz = document.createElement("div");   // hinter dem Bild schwarz
    schwarz.style.cssText = "position:fixed;inset:0;background:#000;z-index:2147483400;";
    var strahl = document.createElement("div");    // der leuchtende Strich/Punkt der Röhre
    strahl.style.cssText = "position:fixed;left:0;right:0;top:50%;height:4px;margin-top:-2px;background:#fff;z-index:2147483450;" +
      "opacity:0;pointer-events:none;box-shadow:0 0 18px 6px rgba(200,230,255,.9),0 0 60px 20px rgba(160,200,255,.45);border-radius:3px;";
    var altZ = el.style.zIndex;
    el.style.zIndex = "2147483420";
    document.body.appendChild(schwarz); document.body.appendChild(strahl);
    var bild = el.animate([
      { transform: "scale(1, 1)", filter: "brightness(1)", opacity: 1 },
      { transform: "scale(1, 0.004)", filter: "brightness(4) saturate(0.2)", opacity: 1, offset: 0.85 },
      { transform: "scale(1, 0.002)", filter: "brightness(6) saturate(0)", opacity: 0 }
    ], { duration: 520, easing: "cubic-bezier(.7,0,.9,.6)", fill: "forwards" });
    var strich = strahl.animate([
      { opacity: 0, transform: "scale(1, 1)", offset: 0 },
      { opacity: 1, transform: "scale(1, 1)", offset: 0.28 },
      { opacity: 1, transform: "scale(0.004, 1.6)", offset: 0.6 },
      { opacity: 1, transform: "scale(0.004, 1.6)", offset: 0.72 },
      { opacity: 0, transform: "scale(0.002, 0.6)", offset: 1 }
    ], { duration: 1500, easing: "cubic-bezier(.55,.05,.45,1)", fill: "forwards", delay: 380 });
    window.roehreEffekt.zurueck = function () { bild.cancel(); el.style.zIndex = altZ; schwarz.remove(); strahl.remove(); };
    strich.onfinish = function () { if (fertig) { fertig(); } };
  };
})();

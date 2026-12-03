// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  // Schritt 149: Angemeldet auf einen anderen Kreis tippen -> Anmeldekarte kommt von oben
  // und drückt den Kalender nach unten weg; danach erscheint die Anmeldeseite ohne weitere Bewegung.
  (function () {
    var haupt = document.querySelector("main");
    return;  // Schritt 213: ersetzt durch die Anmeldekarte über dem stehenden Kalender
    if (!haupt || !document.body.animate || !window.fetch) { return; }
    var laeuft = false;
    document.addEventListener("click", function (ev) {
      var a = ev.target.closest && ev.target.closest('.kreise a.kreis-box[href^="/login?p="]');
      if (window.VT || !a || laeuft || ev.ctrlKey || ev.metaKey || ev.shiftKey) { return; }  // Schritt 162
      ev.preventDefault();
      ev.stopPropagation();
      laeuft = true;
      var ziel = a.href;
      try { sessionStorage.removeItem("kreisFlug"); } catch (e) {}   // kein Kreis-Flug, die Karte kommt ja schon
      // Anmeldekarte im Hintergrund holen
      fetch(ziel, { credentials: "same-origin" }).then(function (r) { return r.text(); }).then(function (text) {
        var neu = new DOMParser().parseFromString(text, "text/html").querySelector("main");
        if (!neu) { location.href = ziel; return; }
        // Karte genau dort einsetzen, wo der Inhalt beginnt (gleiche Breite wie main)
        var r = haupt.getBoundingClientRect();
        var huelle = document.createElement("div");
        huelle.innerHTML = neu.innerHTML;
        var platz = huelle.querySelector("#grossesBild");  // Schritt 150: Bild kommt erst nach der Karte
        if (platz) { platz.style.visibility = "hidden"; }
        huelle.querySelectorAll("[id]").forEach(function (el) { el.removeAttribute("id"); });  // keine doppelten IDs
        huelle.querySelectorAll("script, style").forEach(function (el) { el.remove(); });  // Schritt 167: auch Stile der Anmeldeseite nicht in den Kalender übernehmen
        var kb = Math.min(350 + 32, document.documentElement.clientWidth);  // Schritt 167: genau wie die Anmeldeseite (Karte 350 px + 2 x 16 px Rand), mittig
        huelle.style.cssText = "position:fixed; z-index:150; left:" + (document.documentElement.clientWidth - kb) / 2 + "px; top:" + r.top + "px; width:" + kb +
                               "px; box-sizing:border-box; padding:0 16px; pointer-events:none;";
        document.body.appendChild(huelle);
        var hoehe = huelle.getBoundingClientRect().height + r.top + 20;
        document.documentElement.style.overflow = "hidden";
        var dauer = 750, kurve = "cubic-bezier(.5,0,.2,1)";
        // Karte von oben herein, Kalender gleich weit nach unten weg (wie geschoben)
        huelle.animate([{ transform: "translateY(" + (-hoehe) + "px)" }, { transform: "none" }],
                       { duration: dauer, easing: kurve, fill: "forwards" });
        haupt.animate([{ transform: "none" }, { transform: "translateY(110vh)" }],
                      { duration: dauer, easing: kurve, fill: "forwards" });
        setTimeout(function () {
          // Schritt 150: Bild fällt aus dem angetippten Kreis auf die Karte
          var kreis = window.__kreisQuelle || a.querySelector(".kreis");  // Schritt 212: z. B. Kopf über der Spalte
          if (!platz || !kreis) { location.href = ziel; return; }
          var von = kreis.getBoundingClientRect(), nach = platz.getBoundingClientRect();
          var fall = platz.cloneNode(true);
          fall.style.cssText += ";position:fixed; margin:0; z-index:160; visibility:visible; left:" + nach.left + "px; top:" +
                                nach.top + "px; transform-origin:50% 50%;";
          document.body.appendChild(fall);
          var s = von.width / nach.width;
          var dx = (von.left + von.width / 2) - (nach.left + nach.width / 2);
          var dy = (von.top + von.height / 2) - (nach.top + nach.height / 2);
          fall.animate([
            { transform: "translate(" + dx + "px," + dy + "px) scale(" + s + ")" },                                   // im Kreis
            { transform: "translate(" + dx * 0.7 + "px," + (dy * 0.7 - 40) + "px) scale(" + (s + 1) / 2 + ")", offset: 0.3 },  // kurz anheben
            { transform: "translate(0,10px) scale(1.06,.92)", offset: 0.72 },                                        // aufschlagen
            { transform: "translate(0,-6px) scale(.97,1.04)", offset: 0.86 },                                        // zurückfedern
            { transform: "none" }
          ], { duration: 900, easing: "cubic-bezier(.4,0,.6,1)", fill: "forwards" }).onfinish = function () {
            setTimeout(function () { location.href = ziel; }, 120);
          };
        }, dauer + 20);
      }).catch(function () { location.href = ziel; });
    }, true);  // vor allen anderen Klick-Behandlungen
  })();

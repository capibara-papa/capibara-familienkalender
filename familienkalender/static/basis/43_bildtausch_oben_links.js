// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  // Schritt 144/145: Bildtausch oben links beim An-, Um- und Abmelden
  (function () {
    var html = document.documentElement;
    var img = document.querySelector('header img[src^="/kopfbild"]');
    if (!img) { html.classList.remove("kopf-tausch"); return; }
    var neu = img.getAttribute("src"), alt = null;
    try { alt = localStorage.getItem("kopfbildAlt"); localStorage.setItem("kopfbildAlt", neu); } catch (e) { return; }
    if (window.VT) { html.classList.remove("kopf-tausch"); return; }  // Schritt 162
    if (!alt || alt === neu) { html.classList.remove("kopf-tausch"); return; }   // nichts geändert
    html.classList.add("kopf-tausch");
    var rund = getComputedStyle(img).borderRadius;

    // Foto-Adresse einer Person aus "...&p=<id>&b=<stand>" (gleich wie im Kreis, kommt aus dem Zwischenspeicher)
    function personFoto(src) {
      var p = /[?&]p=(\d+)/.exec(src), v = /[?&]b=(\d+)/.exec(src);
      return p ? { id: p[1], url: "/bild/" + p[1] + "?v=" + (v ? v[1] : "") } : null;
    }
    // freischwebendes Bild an einer Stelle des Bildschirms
    function schwebend(src, r, radius) {
      var e = document.createElement("img");
      e.src = src; e.alt = "";
      e.style.cssText = "position:fixed; z-index:60; pointer-events:none; object-fit:cover; box-sizing:border-box;" +
        "border:2px solid #fff; transform-origin:0 0; left:" + r.left + "px; top:" + r.top + "px; width:" + r.width +
        "px; height:" + r.height + "px; border-radius:" + radius + "; box-shadow:0 6px 14px rgba(0,0,0,.3);";
      document.body.appendChild(e);
      return e;
    }
    // Flug im Bogen von Rechteck a nach Rechteck b
    function fliegen(el, a, b, hoch, dauer) {
      var dx = b.left - a.left, dy = b.top - a.top, s = b.width / a.width, sm = (1 + s) / 2;
      return el.animate([
        { transform: "translate(0,0) scale(1) rotate(0)" },
        { transform: "translate(" + dx * 0.5 + "px," + (dy * 0.5 - hoch) + "px) scale(" + sm * 1.12 + ") rotate(-12deg)", offset: 0.5 },
        { transform: "translate(" + dx + "px," + dy + "px) scale(" + s + ") rotate(0)" }
      ], { duration: dauer, easing: "cubic-bezier(.45,0,.25,1)", fill: "forwards" });
    }
    // warten, bis die Einflug-Animationen der Seite fertig sind (höchstens 2,5 s)
    function wennRuhig(fertig) {
      var t0 = Date.now();
      (function pruefen() {
        var laufend = (document.getAnimations ? document.getAnimations() : []).filter(function (an) {
          var z = an.effect && an.effect.getComputedTiming ? an.effect.getComputedTiming() : null;
          var ziel = an.effect && an.effect.target;
          return an.playState === "running" && z && z.iterations !== Infinity &&
                 !(ziel && ziel.closest && ziel.closest("#wkStreifen"));
        });
        if (!laufend.length || Date.now() - t0 > 2500) { fertig(); } else { setTimeout(pruefen, 100); }
      })();
    }
    // einfacher Übergang (z. B. neues Familienbild): altes Bild verblasst, neues dreht sich herein
    function einfach() {
      var weg = schwebend(alt, img.getBoundingClientRect(), rund);
      weg.classList.add("kopf-weg");
      weg.addEventListener("animationend", function () { weg.remove(); });
      html.classList.remove("kopf-tausch");
      img.classList.add("kopf-neu");
    }

    var neuP = personFoto(neu), altP = personFoto(alt);
    // Schritt 245: Anmelden/Umanmelden - altes Bild blendet aus, eigenes Foto blendet ein (kein Flug)
    if (neuP && document.body.animate) {
      var altesOben = schwebend(altP ? altP.url : alt, img.getBoundingClientRect(), rund);
      altesOben.style.boxShadow = "none";
      html.classList.remove("kopf-tausch");                                // echtes (neues) Bild zeigen
      img.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 400, easing: "ease-out" });
      altesOben.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 400, easing: "ease-out", fill: "forwards" })
        .onfinish = function () { altesOben.remove(); };
      return;
    }
    wennRuhig(function () {
      if (!document.body.animate) { einfach(); return; }
      var ziel = img.getBoundingClientRect();

      if (neuP) {
        // ===== Anmelden oder Umanmelden: Foto fliegt aus dem eigenen Kreis nach oben links
        var kreis = document.querySelector('.kreise .kreis-box.aktiv .kreis');
        if (!kreis) { einfach(); return; }
        var q = kreis.getBoundingClientRect();
        var altesBild = schwebend(altP ? altP.url : alt, ziel, rund);     // das bisherige Bild sitzt noch oben
        var flieger = schwebend(neuP.url, q, "50%");
        var flug = fliegen(flieger, q, ziel, 70, 1000);
        // kurz vor der Ankunft: das alte Bild wird zur Seite hinausgekickt
        setTimeout(function () {
          var kick = altesBild.animate([
            { transform: "none", opacity: 1 },
            { transform: "translate(-14px,-6px) rotate(-18deg)", opacity: 1, offset: 0.2 },
            { transform: "translate(-320px,-70px) rotate(-260deg) scale(.5)", opacity: 0 }
          ], { duration: 700, easing: "cubic-bezier(.3,.7,.4,1)", fill: "forwards" });
          kick.onfinish = function () { altesBild.remove(); };
        }, 700);
        flug.onfinish = function () {
          html.classList.remove("kopf-tausch");                          // echtes Bild an seinem Platz zeigen
          flieger.remove();
          img.animate([{ transform: "scale(1.12)" }, { transform: "scale(.96)", offset: 0.6 }, { transform: "none" }],
                      { duration: 350, easing: "ease-out" });             // kleiner "Aufprall"
        };
      } else if (altP) {
        // ===== Abmelden: Foto fliegt zurück in den Kreis der Person, Familienbild dreht sich herein
        var heim = document.querySelector('.kreise a.kreis-box[href="/login?p=' + altP.id + '"] .kreis');
        if (!heim) { einfach(); return; }
        var k = heim.getBoundingClientRect();
        var person = schwebend(altP.url, ziel, rund);
        html.classList.remove("kopf-tausch");
        img.classList.add("kopf-neu");
        var zurueck = fliegen(person, ziel, k, 50, 1000);
        zurueck.onfinish = function () {
          person.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 300, fill: "forwards" }).onfinish = function () { person.remove(); };
        };
      } else {
        einfach();
      }
    });
  })();

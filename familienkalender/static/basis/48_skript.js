// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  // test003 (Wunsch: „Menü muss von der gewählten Seite ausgefahren kommen, ohne nerviges Neuladen“):
  // html = fertige neue Seite (kam schon mit der Anmeldung zurück). Ihr Menü fährt auf DIESER Seite von seiner Seite
  // herein; erst wenn alles so aussieht wie die neue Seite, wird unsichtbar umgeschaltet.
  window.nachAnmeldung = function (html, url, warten) {
    var weiter = function () { window.__sanft = true; window.__vollLaden = true; location.href = url; };   // 19.11.: nach Anmeldung direkt normal laden
    var nav = null, doc = null, still = (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) ||
                            document.documentElement.classList.contains("turbo");
    try { doc = new DOMParser().parseFromString(html, "text/html"); nav = doc.querySelector("nav.schiene"); } catch (e) {}
    // eigener Hintergrund der Person blendet schon jetzt über den bisherigen (läuft auf der neuen Seite nahtlos weiter)
    try {
      var hd = doc && JSON.parse(doc.getElementById("hgDaten").textContent);
      var neuP = hd && (hd.persoenlich || (hd.display && hd.display.an ? hd.display.paket : null));
      if (!still && neuP && neuP !== window.HG_PAKET && window.hgStarten && document.body.animate) {
        var lw = document.createElement("canvas");
        lw.style.cssText = "position:fixed; inset:0; width:100vw; height:100vh; z-index:-1; pointer-events:none; opacity:0;";
        document.body.appendChild(lw);
        if (window.hgStarten(lw, hd)) { lw.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 700, easing: "ease-in-out", fill: "forwards" }); }
      }
    } catch (e) {}
    setTimeout(function () {
      if (!nav || still || !document.body.animate || document.querySelector("nav.schiene")) { weiter(); return; }
      var lage = nav.getAttribute("data-lage") || "links";
      var neu = document.importNode(nav, true);
      document.body.classList.remove("schiene-platz");
      (nav.getAttribute("data-klassen") || "").split(" ").forEach(function (k) { if (k) { document.body.classList.add(k); } });
      document.body.appendChild(neu);
      if (lage === "feld") { weiter(); return; }
      var von = lage === "rechts" ? "translateX(100%)" : lage === "unten" ? "translateY(100%)" : "translateX(-100%)";
      neu.animate([{ transform: von }, { transform: "none" }], { duration: 450, easing: "cubic-bezier(.2,.8,.3,1)" })
        .onfinish = function () { setTimeout(weiter, 60); };
    }, warten || 0);
  };

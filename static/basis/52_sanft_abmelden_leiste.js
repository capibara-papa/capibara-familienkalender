// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  // Schritt 209/210: sanft abmelden - Leiste gleitet zur Seite, Kalender rückt nach, Familienbild blendet über.
  window.sanftAbmelden = function () {
    if (window.__sanftLaeuft) { return; }
    window.__sanftLaeuft = true;
    // 24.11.2026 (Meldung „Musik bricht nach dem Abmelden ab“): läuft Musik, im Hintergrund abmelden und die abgemeldete
    // Seite über der weiterspielenden Musik zeigen (Hülle) – nicht neu laden
    try {
      if (window.top === window && window.FS && FS.huelleJetzt && FS.zustand().laeuft) {
        var weiter = function () { FS.huelleJetzt("/woche"); };
        fetch("/logout", { credentials: "same-origin" }).then(weiter, weiter);
        return;
      }
    } catch (x) { /* dann wie bisher */ }
    window.__sanft = true;
    try {
      sessionStorage.setItem("sanftAb", "1");
      sessionStorage.removeItem("leisteEinflug");
      sessionStorage.removeItem("vonOben");
    } catch (e) {}
    var DAUER = 480, KURVE = "cubic-bezier(.45,0,.25,1)";
    var body = document.body, kopf = document.querySelector("header");
    // 1) Abmelde-Uhr ausblenden
    var tt = document.getElementById("timeoutAnzeige");
    if (tt && tt.animate) { tt.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 250, fill: "forwards" }); }
    // 2) linke Leiste und Einstellungsfenster gleiten nach links hinaus
    // 23.11.2026: die linke Leiste bleibt stehen (sie ist nach dem Abmelden wieder da) – nur das Einstellungsfenster geht
    [document.getElementById("einstPanel")].forEach(function (el) {
      if (el && el.animate && el.getBoundingClientRect().width > 0 && getComputedStyle(el).display !== "none") {
        // test003: das Menü fährt zu seiner Seite hinaus (links, rechts oder unten), das Fenster blendet aus
        var lage = el.getAttribute("data-lage");
        var weg = lage === "rechts" ? "translateX(100%)" : lage === "unten" ? "translateY(100%)" : lage === "links" ? "translateX(-100%)" : null;
        el.animate(weg ? [{ transform: "none" }, { transform: weg }] : [{ opacity: 1 }, { opacity: 0 }],
                   { duration: weg ? 420 : 300, easing: weg ? "cubic-bezier(.5,0,.75,.4)" : "ease-out", fill: "forwards" });
      }
    });
    // 3) Kalender rückt gleichzeitig weich an den Platz ohne Leiste (Menü oben bleibt dabei unsichtbar)
    // Schritt 211: nur verschieben (transform) - kein Neuberechnen des Layouts, darum ruckelfrei
    var weite = 0;  // Schritt 214: Kalender wird gar nicht mehr bewegt
    if (weite > 0) {
      Array.prototype.forEach.call(body.children, function (el) {
        if (el === kopf || /^(SCRIPT|STYLE|DIALOG|ASIDE|NAV|TEMPLATE)$/.test(el.tagName)) { return; }
        var pos = getComputedStyle(el).position;
        if (pos === "fixed" || el.offsetParent === null && pos !== "fixed" && el.tagName !== "MAIN" && !el.getClientRects().length) { return; }
        el.style.willChange = "transform";
        el.animate([{ transform: "none" }, { transform: "translateX(" + (-weite) + "px)" }], { duration: DAUER, easing: KURVE, fill: "forwards" });
      });
    }
    // test003: eigener Hintergrund blendet zum Hintergrund des Familien-Displays über (läuft danach nahtlos weiter)
    try {
      var hd = JSON.parse((document.getElementById("hgDaten") || {}).textContent || "null");
      var dp = hd && hd.display && hd.display.an ? hd.display.paket : null;
      if (hd && dp !== (window.HG_PAKET || null) && window.hgStarten && document.body.animate) {
        var lw = document.createElement("canvas");
        lw.style.cssText = "position:fixed; inset:0; width:100vw; height:100vh; z-index:-1; pointer-events:none; opacity:0;";
        document.body.appendChild(lw);
        if (window.hgStarten(lw, { display: hd.display, persoenlich: null })) {
          lw.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 600, easing: "ease-in-out", fill: "forwards" });
        } else {
          var alt = document.getElementById("hgCanvas");
          if (alt) { alt.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 600, fill: "forwards" }); }
        }
      }
    } catch (e) {}
    // 4) Bild oben links: Familienbild blendet über das eigene Foto
    var bild = document.querySelector('header img[src^="/kopfbild"]'), familie = null;
    if (bild) {
      familie = bild.getAttribute("src").replace(/&p=\d+/, "").replace(/&b=\d+/, "");
      try { localStorage.setItem("kopfbildAlt", familie); } catch (e) {}   // neue Seite: nichts mehr zu animieren
    }
    // test003 (Wunsch): das eigene Foto fliegt von oben links zurück an seinen festen Platz in der Reihe und wird grau
    var heimFertig = true;
    var ph = document.querySelector(".kreise .platzhalter-box[data-ph-pid]"), phK = ph && ph.querySelector(".kreis");
    var mP = bild && /[?&]p=(\d+)/.exec(bild.getAttribute("src")), mB = bild && /[?&]b=(\d+)/.exec(bild.getAttribute("src"));
    var still = (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) ||
                document.documentElement.classList.contains("turbo");
    if (phK && mP && document.body.animate && !still) {
      heimFertig = false;
      var von = bild.getBoundingClientRect(), nach = phK.getBoundingClientRect(), bs = getComputedStyle(bild), ps = getComputedStyle(phK);
      var foto = "/bild/" + mP[1] + "?v=" + (mB ? mB[1] : "");
      var fl = document.createElement("img");
      fl.src = foto; fl.alt = "";
      fl.style.cssText = "position:fixed; z-index:9999; pointer-events:none; object-fit:cover; box-sizing:border-box; margin:0;" +
        "left:" + von.left + "px; top:" + von.top + "px; width:" + von.width + "px; height:" + von.height + "px;" +
        "border:" + bs.borderTopWidth + " solid #fff; border-radius:" + bs.borderTopLeftRadius + ";";
      document.body.appendChild(fl);
      if (phK.firstElementChild) { phK.firstElementChild.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 300, fill: "forwards" }); }  // Emoji macht Platz
      var mx = (von.left + nach.left) / 2, my = Math.min(von.top, nach.top) + 30;
      fl.animate([
        { left: von.left + "px", top: von.top + "px", width: von.width + "px", height: von.height + "px",
          borderRadius: bs.borderTopLeftRadius, borderWidth: bs.borderTopWidth, borderColor: "#fff", filter: "none", opacity: 1 },
        { left: mx + "px", top: my + "px", width: (von.width + nach.width) / 2 + "px", height: (von.height + nach.height) / 2 + "px",
          borderRadius: "50%", offset: 0.5 },
        { left: nach.left + "px", top: nach.top + "px", width: nach.width + "px", height: nach.height + "px", borderRadius: "50%",
          borderWidth: ps.borderTopWidth, borderColor: ps.borderTopColor, filter: "grayscale(1)", opacity: 0.8 }
      ], { duration: 900, easing: "cubic-bezier(.45,0,.25,1)", fill: "forwards" }).onfinish = function () {
        // gelandet: der Platzhalter wird wieder der normale (graue) Kreis der Person
        phK.className = "kreis inaktiv";
        phK.innerHTML = '<img src="' + foto + '" alt="">';
        ph.classList.remove("platzhalter-box"); ph.classList.add("inaktiv");
        fl.remove();
        heimFertig = true;
      };
    }
    var bereit = !bild || familie === bild.getAttribute("src");
    if (!bereit) {
      var r = bild.getBoundingClientRect(), stil = getComputedStyle(bild);
      var neu = new Image();
      neu.onload = function () {
        neu.style.cssText = "position:fixed; z-index:200; pointer-events:none; object-fit:cover; box-sizing:border-box; margin:0; opacity:0;" +
          "left:" + r.left + "px; top:" + r.top + "px; width:" + r.width + "px; height:" + r.height + "px;" +
          "border:" + stil.borderTopWidth + " solid " + stil.borderTopColor + "; border-radius:" + stil.borderRadius + ";";
        document.body.appendChild(neu);
        var ein = neu.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 450, easing: "ease-in-out", fill: "forwards" });
        ein.onfinish = function () { bild.src = familie; bereit = true; };
      };
      neu.onerror = function () { bereit = true; };
      neu.src = familie;
    }
    // 5) erst abmelden, wenn alles steht (spätestens nach 1,5 s)
    var t0 = Date.now();
    (function warten() {
      if ((bereit && heimFertig && Date.now() - t0 >= DAUER + 40) || Date.now() - t0 > 2200) { window.location.href = "/logout"; }
      else { setTimeout(warten, 40); }
    })();
  };
  // Seitenwechsel beim sanften Abmelden ohne Überblend-Effekt (der Browser zeigt die alte Seite, bis die neue fertig ist)
  window.addEventListener("pageswap", function (e) {
    if (window.__sanft && e.viewTransition) { e.viewTransition.skipTransition(); }
  });

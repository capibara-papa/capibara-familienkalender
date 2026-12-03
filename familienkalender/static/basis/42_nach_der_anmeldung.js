// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  (function () {  // Schritt 100: nach der Anmeldung rutscht die neue Seite von oben herein
    var vonOben = false;
    var vonWert = null;  // Schritt 149: "1" = von oben, "unten" = von unten
    try { vonWert = sessionStorage.getItem("vonOben"); vonOben = vonWert === "1" || vonWert === "unten"; sessionStorage.removeItem("vonOben"); } catch (e) {}
    var bereich = document.querySelector("main");
    if (!vonOben || !bereich) { document.documentElement.classList.remove("von-unten"); return; }
    bereich.style.transform = vonWert === "unten" ? "translateY(110vh)" : "translateY(-110vh)";
    document.querySelectorAll(".kreise .kreis-box").forEach(function (k, i) {  // Schritt 102
      k.style.animationDelay = (0.25 + i * 0.12) + "s";
      // Schritt 165: kein Plumpsen mehr - die Kreise stehen fest
      k.addEventListener("animationend", function () { k.classList.remove("plumps"); k.style.animationDelay = ""; }, { once: true });
    });
    document.documentElement.classList.remove("von-oben", "von-unten");  // Schritt 101/149: ab jetzt steuert das Skript
    requestAnimationFrame(function () { requestAnimationFrame(function () {
      bereich.style.transition = "transform 1s cubic-bezier(.2,.9,.3,1.05)";
      bereich.style.transform = "";
    }); });
  })();
  (function () {
    // Schritt 147: Lage des Kopfbildes aus dem Aufbau der Leiste (Animationen werden ignoriert)
    function kopfLage(img) {
      var kopf = document.querySelector("header"), x = 0, y = 0, e = img;
      while (e && e !== kopf) { x += e.offsetLeft; y += e.offsetTop; e = e.offsetParent; }
      var h = kopf.getBoundingClientRect();   // die Leiste selbst bewegt sich nicht, nur ihr Inhalt
      if (e !== kopf) { var r = img.getBoundingClientRect(); return { left: r.left, top: r.top, width: r.width, height: r.height }; }
      return { left: h.left + x, top: h.top + y, width: img.offsetWidth, height: img.offsetHeight };
    }
    // Schritt 146/147: großes Bild fliegt aus der Karte nach oben links und legt sich auf das bisherige Bild.
    // Rückgabe: wie lange der Flug dauert (0 = kein Flug)
    // test003: als gemeinsamer Baustein für Anmeldeseite UND Anmeldekarte über dem Kalender
    window.kopfFlug = function (gross) {
      gross = gross || document.getElementById("grossesBild");
      var kopf = document.querySelector('header img[src^="/kopfbild"]');
      var neuSrc = gross && gross.getAttribute("data-kopf"), bild = gross && gross.querySelector("img");
      if (!neuSrc || !kopf || !bild || !document.body.animate) { return 0; }
      var a = gross.getBoundingClientRect(), z = kopfLage(kopf), ks = getComputedStyle(kopf), g = getComputedStyle(gross);
      var basis = "position:fixed; pointer-events:none; object-fit:cover; box-sizing:border-box; margin:0;";
      // Kopie des bisherigen Bildes genau an seinen Platz (das echte bleibt darunter unsichtbar)
      var altes = document.createElement("img");
      altes.src = kopf.src; altes.alt = "";
      altes.style.cssText = basis + "z-index:9998; left:" + z.left + "px; top:" + z.top + "px; width:" + z.width + "px; height:" + z.height +
        "px; border:" + ks.borderTopWidth + " solid #fff; border-radius:" + ks.borderTopLeftRadius + ";";
      document.body.appendChild(altes);
      kopf.style.visibility = "hidden";
      // fliegendes Bild genau über das große Bild der Karte legen
      var f = document.createElement("img");
      f.src = bild.src; f.alt = "";
      f.style.cssText = basis + "z-index:9999; left:" + a.left + "px; top:" + a.top + "px; width:" + a.width + "px; height:" + a.height +
        "px; border:" + g.borderTopWidth + " solid " + g.borderTopColor + "; border-radius:50%; box-shadow:0 8px 18px rgba(0,0,0,.3);";
      document.body.appendChild(f);
      gross.style.visibility = "hidden";
      // im Bogen nach oben links; dabei kleiner und mit weißem Rand wie das Kopfbild
      var mx = (a.left + z.left) / 2, my = Math.max(4, Math.min(a.top, z.top) - 10);
      var flug = f.animate([
        { left: a.left + "px", top: a.top + "px", width: a.width + "px", height: a.height + "px",
          borderWidth: g.borderTopWidth, borderColor: g.borderTopColor, borderRadius: "50%", transform: "rotate(0)" },
        { left: mx + "px", top: my + "px", width: (a.width + z.width) / 2 + "px", height: (a.height + z.height) / 2 + "px",
          transform: "rotate(-12deg)", offset: 0.55 },
        { left: z.left + "px", top: z.top + "px", width: z.width + "px", height: z.height + "px",
          borderWidth: ks.borderTopWidth, borderColor: "#fff", borderRadius: ks.borderTopLeftRadius, transform: "rotate(0)",
          boxShadow: "0 0 0 rgba(0,0,0,0)" }
      ], { duration: 900, easing: "cubic-bezier(.45,0,.25,1)", fill: "forwards" });
      // kurz vor der Ankunft wird das bisherige Bild zur Seite hinausgekickt
      setTimeout(function () {
        altes.animate([
          { transform: "none", opacity: 1 },
          { transform: "translate(-10px,-4px) rotate(-16deg)", opacity: 1, offset: 0.2 },
          { transform: "translate(-300px,-50px) rotate(-260deg) scale(.5)", opacity: 0 }
        ], { duration: 650, easing: "cubic-bezier(.3,.7,.4,1)", fill: "forwards" }).onfinish = function () { altes.remove(); };
      }, 620);
      // gelandet: kleiner Aufprall
      flug.onfinish = function () {
        f.animate([{ transform: "scale(1.1)" }, { transform: "scale(.96)", offset: 0.6 }, { transform: "none" }], { duration: 300 });
      };
      // für die neue Seite merken: Bild liegt schon oben links, kein weiterer Übergang
      try {
        localStorage.setItem("kopfbildAlt", neuSrc);
        sessionStorage.setItem("kopfHalten", JSON.stringify({ src: bild.src, r: ks.borderTopLeftRadius, b: ks.borderTopWidth }));
      } catch (e) {}
      return 1250;  // Flug + Aufprall
    };
    if (location.pathname.indexOf("/login") !== 0) { return; }
    var feld = document.querySelector('main form input[name="passwort"]');
    if (!feld) { return; }
    var form = feld.form;
    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      var knopf = form.querySelector("button");
      if (knopf) { knopf.disabled = true; }
      // Anmeldung im Hintergrund abschicken (gleiche Adresse wie das normale Formular)
      fetch(location.href, { method: "POST", body: new FormData(form), credentials: "same-origin" })
        .then(function (r) { return r.text().then(function (text) { return { r: r, text: text }; }); })
        .then(function (x) {
          var ziel = new URL(x.r.url);
          if (ziel.pathname.indexOf("/login") === 0) {  // falsch: Seite mit Meldung anzeigen
            document.open(); document.write(x.text); document.close();
            return;
          }
          // Schritt 147: zuerst fliegt das Bild nach oben links, danach rollt die Karte weg
          // test003 (Wunsch): erst fliegt das Bild nach oben links, dann ruhig umschalten (kein Neuaufbau-Effekt)
          var flugZeit = window.kopfFlug ? window.kopfFlug() : 0;
          var kk = document.querySelector("main .login-karte");
          if (kk && kk.animate && flugZeit) { kk.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 400, delay: 350, fill: "forwards" }); }
          if (window.nachAnmeldung) { window.nachAnmeldung(x.text, x.r.url, flugZeit); return; }
          if (window.VT) { setTimeout(function () { window.__sanft = true; window.__vollLaden = true; location.href = x.r.url; }, flugZeit); return; }
          setTimeout(function () {
            // richtig: dieser Bereich rollt wie ein Rolltor nach unten weg, dann neue Seite
            document.body.style.overflow = "hidden";
            try { sessionStorage.setItem("leisteEinflug", "1"); } catch (e) {}  // Schritt 166: Leiste fliegt als Ganzes herein
            var raus = null;  // Schritt 165: Leiste bleibt stehen, nur der Inhalt rollt weg
            if (raus && raus.animate) {  // erst kurz zurücklehnen, dann beschleunigt nach rechts hinaus
              document.documentElement.style.overflowX = "hidden";
              raus.animate([
                { transform: "none" },
                { transform: "translateX(-8px) skewX(8deg)", offset: 0.2 },
                { transform: "translateX(120vw) skewX(12deg)" }
              ], { duration: 850, easing: "cubic-bezier(.55,0,.9,.45)", fill: "forwards" });
            }
            var bereich = document.querySelector("main");
            bereich.style.transition = "transform 1.1s cubic-bezier(.6,0,.3,1)";
            bereich.style.transform = "translateY(-110vh)";  // Schritt 149: Karte geht nach oben weg
            try { sessionStorage.setItem("vonOben", "unten"); } catch (e) {}  // Schritt 100/149: Kalender kommt von unten
            setTimeout(function () { location.href = x.r.url; }, 1050);
          }, flugZeit);
        })
        .catch(function () { form.submit(); });  // Notfall: ganz normal anmelden
    });
  })();

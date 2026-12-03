// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  (function () {
    if (location.pathname.indexOf("/login") === 0 || !window.fetch || !window.DOMParser) { return; }
    var schicht = null, karte = null, offenPid = null, laeuft = false, zurueck = null;
    var KURVE = "cubic-bezier(.2,.8,.3,1)";
    // Karte einer Person von der Anmeldeseite holen (nur die Karte und ihre Stile)
    function holen(pid) {
      return fetch("/login?p=" + pid, { credentials: "same-origin" }).then(function (r) { return r.text(); }).then(function (t) {
        var d = new DOMParser().parseFromString(t, "text/html"), k = d.querySelector(".login-karte");
        if (!k) { return null; }
        var stile = Array.prototype.map.call(d.querySelectorAll("main style"), function (s) { return s.textContent; }).join("\n");
        k.querySelectorAll("script").forEach(function (s) { s.remove(); });
        k.querySelectorAll("form").forEach(function (f) { f.setAttribute("action", "/login"); });
        var neuK = document.importNode(k, true);
        // "Anderer Benutzer" -> Abbrechen (test003: Fehler aus dem Original behoben – der Klick-Empfänger muss an die
        // eingesetzte Kopie, sonst ging „Abbrechen“ auf die Anmeldeseite statt die Karte zu schließen)
        var anders = neuK.querySelector('a[href="/login"]');
        if (anders) { anders.textContent = "Abbrechen"; anders.addEventListener("click", function (e) { e.preventDefault(); schliessen(); }); }
        return { karte: neuK, stile: stile.replace(/main\s*\{[^}]*\}/g, "") };
      });
    }
    function fokus() {
      var f = karte && karte.querySelector('input[name="passwort"]');
      if (f) { try { f.focus({ preventScroll: true }); } catch (e) { f.focus(); } }
    }
    // Bild fliegt vom angetippten Kreis/Kopf auf den Bildplatz der Karte
    function flug(quelle, ziel, verzoegerung) {
      if (!quelle || !ziel || !document.body.animate) { return; }
      var von = quelle.getBoundingClientRect(), nach = ziel.getBoundingClientRect();
      var f = ziel.cloneNode(true);
      f.removeAttribute("id");
      f.style.cssText += ";position:fixed; margin:0; z-index:410; box-sizing:border-box; left:" + nach.left + "px; top:" + nach.top +
                         "px; width:" + nach.width + "px; height:" + nach.height + "px; transform-origin:50% 50%; pointer-events:none;";
      document.body.appendChild(f);
      ziel.style.visibility = "hidden";
      var s = von.width / nach.width, dx = (von.left + von.width / 2) - (nach.left + nach.width / 2), dy = (von.top + von.height / 2) - (nach.top + nach.height / 2);
      f.animate([
        { transform: "translate(" + dx + "px," + dy + "px) scale(" + s + ")" },
        { transform: "translate(" + dx * 0.45 + "px," + (dy * 0.45 - 30) + "px) scale(" + (s + 1) / 2 + ")", offset: 0.45 },
        { transform: "none" }
      ], { duration: 700, delay: verzoegerung || 0, easing: "cubic-bezier(.4,0,.2,1)", fill: "both" }).onfinish = function () {
        ziel.style.visibility = ""; f.remove();
      };
    }
    function oeffnen(pid, quelle) {
      if (laeuft) { return; }
      laeuft = true;
      holen(pid).then(function (erg) {
        if (!erg) { location.href = "/login?p=" + pid; return; }
        var stil = document.getElementById("anmeldeStile");
        if (!stil) { stil = document.createElement("style"); stil.id = "anmeldeStile"; document.head.appendChild(stil); }
        stil.textContent = erg.stile;
        if (schicht && karte) {
          // schon offen: andere Person - Karte tauscht weich den Inhalt
          var alt = karte;
          karte = erg.karte;
          alt.replaceWith(karte);
          karte.animate([{ opacity: .3 }, { opacity: 1 }], { duration: 250 });
        } else {
          schicht = document.createElement("div");
          schicht.id = "anmeldeSchicht";
          schicht.addEventListener("click", function (e) { if (e.target === schicht) { schliessen(); } });
          karte = erg.karte;
          schicht.appendChild(karte);
          document.body.appendChild(schicht);
          requestAnimationFrame(function () { schicht.classList.add("offen"); });
          // Schritt 244: Karte ist sofort da (kurzes Einblenden statt Hereingleiten)
          karte.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 120, easing: "ease-out" });
        }
        offenPid = pid;
        // test003 (Wunsch): das angetippte Bild wird per Trichtereffekt auf die Karte gesaugt, oben bleibt ein Platzhalter
        var ziel = karte.querySelector("#grossesBild");
        if (ziel && quelle && quelle.getBoundingClientRect) {
          var von = quelle.getBoundingClientRect();
          ziel.style.visibility = "hidden";
          window.genieFlug(quelle, von, ziel.getBoundingClientRect(), function () {
            ziel.style.visibility = "";
            if (ziel.animate) { ziel.animate([{ transform: "scale(1.08)" }, { transform: "scale(.97)", offset: 0.6 }, { transform: "none" }], { duration: 280 }); }
          });
        }
        if (zurueck) { zurueck(); zurueck = null; }   // anderer Kreis: der vorige kommt zurück
        var kreisA = quelle && quelle.closest && quelle.closest(".kreise a.kreis-box");
        if (kreisA) { zurueck = window.kreisPlatzhalter(kreisA); }
        // test003 (Wunsch): im Hintergrund anmelden; klappt es, fliegt das Bild nach oben links und erst dann wird
        // ohne Überblenden umgeschaltet – kein sichtbarer Neuaufbau
        var fo = karte.querySelector("form"), dieseKarte = karte;
        if (fo) { fo.setAttribute("action", "/login"); }   // 18.11.: auch ohne Skript-Weg immer an die Anmeldung (nicht an /woche)
        if (fo && window.fetch) {
          fo.addEventListener("submit", function (ev) {
            ev.preventDefault();
            var kn = fo.querySelector("button");
            if (kn) { kn.disabled = true; }
            fetch("/login", { method: "POST", body: new FormData(fo), credentials: "same-origin" })
              .then(function (r) { return r.text().then(function (t) { return { r: r, t: t }; }); })
              .then(function (x) {
                if (new URL(x.r.url).pathname.indexOf("/login") === 0) {
                  // falsches Passwort (18.11.): Meldung IN der Karte – früher wurde die Anmeldeseite über den Kalender
                  // geschrieben, die Adresse blieb /woche und der nächste Versuch landete dort („Method Not Allowed“)
                  var zuViele = /[?&]p=/.test(new URL(x.r.url).search);   // gesperrt: Weiterleitung auf /login?p=…
                  var m = fo.querySelector(".anmelde-fehler");
                  if (!m) { m = document.createElement("div"); m.className = "anmelde-fehler"; m.setAttribute("role", "alert"); fo.insertBefore(m, fo.firstChild); }
                  var mf = fo.querySelector('input[name="muster"]'), warMuster = !!(mf && mf.value);
                  var mitPin = !!fo.querySelector(".ziffern-tasten");   // 21.11.: PIN-Anmeldung
                  // 29.11.2026: die Meldung des Kalenders übernehmen („Falsche PIN – noch 4 von 5 Versuchen.“ /
                  // „Zu viele Versuche – bitte 3 Minuten warten.“); nur wenn keine dabei ist, der alte feste Text
                  var srv = "";
                  try { var mel = new DOMParser().parseFromString(x.t, "text/html").querySelector(".meldung"); srv = mel ? mel.textContent.trim() : ""; } catch (e) { srv = ""; }
                  if (/Zu viele|Kurze Pause/.test(srv)) { zuViele = true; }   // G2c: Kinder-Sperrtext „Kurze Pause …“
                  m.textContent = srv || (zuViele ? "⏳ Zu viele falsche Versuche – bitte bis zu 5 Minuten warten." :
                                  (mitPin ? "❌ Die PIN stimmt nicht – bitte noch einmal." :
                                  (warMuster ? "❌ Das Muster stimmt nicht – bitte noch einmal." : "❌ Das Passwort stimmt nicht – bitte noch einmal.")));
                  if (mitPin && window.ziffernLeeren) { window.ziffernLeeren(fo, zuViele ? "Bitte warten" : "Noch einmal"); }
                  if (warMuster) { mf.value = ""; var feldM = fo.querySelector(".muster-feld"); if (feldM && window.musterZuruecksetzen) { window.musterZuruecksetzen(feldM, "Muster ziehen zum Anmelden"); } }
                  var pw = warMuster ? null : fo.querySelector('input[name="passwort"]');
                  if (pw) { pw.value = ""; pw.focus(); }
                  if (kn) { kn.disabled = false; }
                  if (dieseKarte.animate) { dieseKarte.animate([{ transform: "translateX(0)" }, { transform: "translateX(-10px)" }, { transform: "translateX(10px)" },
                                                               { transform: "translateX(-6px)" }, { transform: "translateX(0)" }], { duration: 380 }); }
                  return;
                }
                var zeit = window.kopfFlug ? window.kopfFlug(dieseKarte.querySelector("#grossesBild")) : 0;
                if (schicht && schicht.animate && zeit) { schicht.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 400, delay: 350, fill: "forwards" }); }
                if (window.nachAnmeldung) { window.nachAnmeldung(x.t, x.r.url, zeit); }
                else { setTimeout(function () { window.__sanft = true; window.__vollLaden = true; location.href = x.r.url; }, zeit); }
              })
              .catch(function () { fo.submit(); });
          });
        }
        // Schritt 244: Begrüßung und Passwortfeld sofort bereit
        schreibmaschine(karte.querySelector("h2"), 0);   // Schritt 226
        schicht.dataset.da = "1";
        setTimeout(fokus, 30);
        laeuft = false;
      }).catch(function () { location.href = "/login?p=" + pid; });
    }
    function schliessen() {
      if (!schicht) { return; }
      var s = schicht, k = karte;
      schicht = karte = offenPid = null;
      if (zurueck) { zurueck(); zurueck = null; }   // test003: abgebrochen – das Bild steht wieder oben
      s.classList.remove("offen");
      k.animate([{ transform: "none" }, { transform: "translateY(-110vh)" }], { duration: 450, easing: "cubic-bezier(.5,0,.75,.35)", fill: "forwards" })
        .onfinish = function () { s.remove(); };
    }
    document.addEventListener("keydown", function (e) { if (e.key === "Escape" && schicht) { schliessen(); } });
    // Kreise oben (und über Schritt 212 die Köpfe über den Spalten) öffnen die Karte
    document.addEventListener("click", function (ev) {
      var a = ev.target.closest && ev.target.closest('.kreise a.kreis-box[href^="/login?p="]');
      if (!a || ev.ctrlKey || ev.metaKey || ev.shiftKey) { return; }
      ev.preventDefault();
      ev.stopImmediatePropagation();
      var pid = (a.getAttribute("href").match(/p=(\d+)/) || [])[1];
      var quelle = window.__kreisQuelle || a.querySelector(".kreis");
      window.__kreisQuelle = null;
      if (pid) { oeffnen(pid, quelle); }
    }, true);
  })();

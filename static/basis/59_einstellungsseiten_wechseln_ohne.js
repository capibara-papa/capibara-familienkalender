// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  // Schritt 175: Einstellungsseiten wechseln, ohne die Seite neu zu laden
  (function () {
    var panel = document.getElementById("einstPanel");
    if (!panel || !window.fetch || !window.DOMParser) { return; }
    var laeuft = false;

    // Unterpunkte (Sprungmarken) der offenen Seite neu bauen - wie Schritt 173
    function unterpunkteBauen() {
      panel.querySelectorAll(".en-unter").forEach(function (u) { u.remove(); });
      var aktiv = panel.querySelector("a.en-seite.aktiv"), inhalt = document.querySelector(".einst-inhalt");
      if (aktiv && window.enGruppeAuf) { window.enGruppeAuf(aktiv); }   // Schritt 244
      if (!aktiv || !inhalt) { return; }
      var ziel = document.createElement("div");
      ziel.className = "en-unter"; ziel.id = "einstUnter";
      aktiv.after(ziel);
      // 21.11.2026 (Wunsch „Menü sortieren“, Fehler „Antippen tut nichts“): Seiten mit Reitern (Gestaltung: „Für mich“ /
      // „Für die Familie“) – Unterpunkte nach Reiter getrennt; beim Antippen erst den richtigen Reiter öffnen (vorher lag
      // das Ziel unsichtbar im anderen Reiter → nichts passierte), auch zugeklappte <details> werden geöffnet.
      var reiter = inhalt.querySelector(".reiter"), gruppen = {};
      // 21.11.: viele Seiten haben ihre Abschnitte als h2 (Müll, Punkte, Sicherung …) – die fehlten im Menü ganz.
      // Gibt es mindestens zwei h2 (außer dem Seitenkopf), zählen sie als Abschnitte; h3 rückt dann eine Stufe ein.
      var h2s = Array.prototype.filter.call(inhalt.querySelectorAll("h2"), function (h) { return !h.closest(".kopf-karte"); });
      var mitH2 = h2s.length >= 2;
      inhalt.querySelectorAll(mitH2 ? "h2, h3, h4.einst-unter" : "h3, h4.einst-unter").forEach(function (h, i) {
        if (h.tagName === "H2" && h.closest(".kopf-karte")) { return; }
        if (h.closest("dialog")) { return; }   // Überschriften in Fenstern (z. B. „Ausschnitt“) sind keine Abschnitte
        if (!(h.offsetParent || h.closest("#tabFamilie") || h.closest("details"))) { return; }   // dauerhaft versteckt
        if (!h.id) { h.id = "abschnitt-" + i; }
        h.style.scrollMarginTop = "90px";
        var a = document.createElement("a");
        a.href = "#" + h.id;
        a.className = (h.tagName === "H4" || (mitH2 && h.tagName === "H3")) ? "h4" : "";
        a.textContent = window.ueberschriftText(h);   // 20.11.: ganze Überschrift (am Kiosk ist das Emoji ein Bild)
        a.addEventListener("click", function (e) {
          e.preventDefault();
          var rb = reiter && reiter.querySelector('button[data-reiter="' + (h.closest("#tabFamilie") ? "familie" : "ich") + '"]');
          if (rb && !rb.classList.contains("aktiv")) { rb.click(); }
          for (var d = h.closest("details"); d; d = d.parentElement && d.parentElement.closest("details")) { d.open = true; }
          requestAnimationFrame(function () { h.scrollIntoView({ behavior: "smooth", block: "start" }); });
        });
        var g = reiter ? (h.closest("#tabFamilie") ? "familie" : "ich") : "alle";
        (gruppen[g] = gruppen[g] || []).push(a);
      });
      [["ich", "🙂 Für mich"], ["familie", "👑 Für die Familie"], ["alle", ""]].forEach(function (gt) {
        var liste = gruppen[gt[0]];
        if (!liste) { return; }
        if (gt[1]) { var t = document.createElement("div"); t.className = "en-unter-titel"; t.textContent = gt[1]; ziel.appendChild(t); }
        liste.forEach(function (a) { ziel.appendChild(a); });
      });
    }
    window.einstUnterBauen = unterpunkteBauen;   // 21.11.: auch beim ersten Laden (siehe Schritt 173 oben)

    // Skripte im neuen Inhalt ausführen (beim Einsetzen per innerHTML laufen sie sonst nicht)
    // test003 (17.11.): der Reihe nach – eine Zusatzdatei (src) erst fertig laden, dann geht es weiter. Vorher liefen
    // die Seiten-Skripte los, bevor z. B. spieler.js geladen war („FS is not defined“ → Radio/Timer im Kiosk ohne Funktion).
    // Schon geladene Zusatzdateien werden nicht noch einmal gestartet (sonst z. B. zweiter Musik-Spieler).
    function skripteStarten(wurzel) {
      var liste = Array.prototype.slice.call(wurzel.querySelectorAll("script"));
      var geladen = {};
      Array.prototype.forEach.call(document.scripts, function (s) { if (s.src && !wurzel.contains(s)) { geladen[s.src] = 1; } });
      (function weiter(i) {
        if (i >= liste.length) { return; }
        var alt = liste[i], neu = document.createElement("script");
        Array.prototype.forEach.call(alt.attributes, function (at) { neu.setAttribute(at.name, at.value); });
        if (alt.src) {
          if (geladen[alt.src]) { alt.remove(); weiter(i + 1); return; }
          geladen[alt.src] = 1;
          neu.async = false;
          neu.onload = neu.onerror = function () { weiter(i + 1); };
          alt.replaceWith(neu);
          return;
        }
        neu.textContent = alt.textContent;
        alt.replaceWith(neu);
        weiter(i + 1);
      })(0);
    }

    // Seite holen und Inhalt austauschen; bei Problemen ganz normal laden
    function wechseln(url, merken) {
      if (laeuft) { return; }
      laeuft = true;
      var main = document.querySelector("main");
      var raus = main.animate([{ opacity: 1, transform: "none" }, { opacity: 0, transform: "translateY(8px)" }],
                              { duration: 160, easing: "ease-in", fill: "forwards" });
      var holen = fetch(url, { credentials: "same-origin" }).then(function (r) {
        if (!r.ok || new URL(r.url).pathname !== new URL(url, location.href).pathname) { throw new Error("umgeleitet"); }  // z. B. PIN-Abfrage
        return r.text();
      });
      Promise.all([holen, raus.finished]).then(function (erg) {
        var doc = new DOMParser().parseFromString(erg[0], "text/html");
        var neuMain = doc.querySelector("main");
        if (!neuMain) { throw new Error("kein Inhalt"); }
        var istEinst = !!doc.querySelector("#einstPanel.fest");   // Schritt 176: Einstellungsseite?
        main.className = neuMain.className;
        main.innerHTML = neuMain.innerHTML;
        document.title = doc.title;
        // Fenster: neuen Punkt markieren und fest offen lassen, Inhalt rückt daneben
        panel.querySelectorAll("a.en-seite").forEach(function (a) {
          a.classList.toggle("aktiv", new URL(a.href).pathname === new URL(url, location.href).pathname);
        });
        // Schritt 176: Fenster nur auf Einstellungsseiten fest offen, sonst zu
        panel.classList.toggle("fest", istEinst); panel.classList.toggle("offen", istEinst);
        document.body.classList.toggle("panel-fest", istEinst);
        var knopf = document.getElementById("schieneEinst");
        if (knopf) { knopf.classList.toggle("aktiv", istEinst); }
        var ziel = new URL(url, location.href).pathname;   // passendes Symbol in der Leiste markieren
        document.querySelectorAll(".schiene a.sch-punkt").forEach(function (a) {
          a.classList.toggle("aktiv", new URL(a.href).pathname === ziel);
        });
        if (merken) { history.pushState({ einst: true }, "", url); }
        window.scrollTo(0, 0);
        unterpunkteBauen();
        skripteStarten(main);
        raus.cancel();
        main.animate([{ opacity: 0, transform: "translateY(-8px)" }, { opacity: 1, transform: "none" }],
                     { duration: 260, easing: "cubic-bezier(.2,.8,.3,1)" });
        laeuft = false;
      }).catch(function () { location.href = url; });   // Sicherheitsnetz: normal laden
    }

    // 19.11.2026: Gibt es den neuen Seitenwechsel (static/seitenwechsel.js), übernimmt er alles – hier nur noch
    // die Unterpunkte nach jedem Wechsel neu bauen. Der alte Weg bleibt für Browser ohne diese Möglichkeit.
    if (window.SW && SW.aktiv) {
      window.seiteWechseln = function (url) { location.assign(url); };
      document.addEventListener("seitenwechsel", function () { unterpunkteBauen(); });
      return;
    }
    // Klicks im Fenster abfangen
    panel.addEventListener("click", function (e) {
      var a = e.target.closest("a.en-seite");
      if (!a || e.ctrlKey || e.metaKey || e.shiftKey || e.button !== 0) { return; }
      e.preventDefault();
      if (a.classList.contains("aktiv") && panel.classList.contains("fest")) { return; }   // schon offen
      wechseln(a.href, true);
    });
    // Zurück/Vor im Browser: Inhalt ebenfalls tauschen
    window.addEventListener("popstate", function () {
      if (location.pathname === "/" || location.pathname === "/woche") { location.reload(); return; }  // Startseite normal
      wechseln(location.href, false);
    });
    window.seiteWechseln = wechseln;   // Schritt 176: auch für die Leiste links
  })();

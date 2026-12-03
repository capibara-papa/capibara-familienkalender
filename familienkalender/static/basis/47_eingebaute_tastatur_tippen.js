// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  (function () {
    // ---- eingebaute Tastatur: Tippen schreibt ins Passwortfeld derselben Karte
    document.addEventListener("pointerdown", function (e) {
      var b = e.target.closest && e.target.closest(".anmelde-tasten button");
      if (!b) { return; }
      e.preventDefault();   // Fokus bleibt im Feld
      var tasten = b.closest(".anmelde-tasten"), form = b.closest("form"), feld = form && form.querySelector('input[name="passwort"]');
      if (!feld) { return; }
      var k = b.dataset.k;
      if (k === "shift") { tasten.classList.toggle("gross"); return; }
      if (k === "weg") { feld.value = feld.value.slice(0, -1); return; }
      if (k === "ok") { if (feld.value) { if (form.requestSubmit) { form.requestSubmit(); } else { form.submit(); } } else { feld.focus(); } return; }
      var z = b.dataset.t || "";
      feld.value += tasten.classList.contains("gross") ? z.toUpperCase() : z;
      tasten.classList.remove("gross");   // wie am Handy: nur ein Großbuchstabe
    }, true);

    // ---- Muster ziehen
    var zug = null;
    function punkte(feld) { return Array.prototype.slice.call(feld.querySelectorAll(".mf-punkt")); }
    function svgPunkt(svg, e) {
      var r = svg.getBoundingClientRect();
      return { x: (e.clientX - r.left) * 300 / r.width, y: (e.clientY - r.top) * 300 / r.height };
    }
    function zeichnen() {
      var pts = zug.folge.map(function (c) { return c.getAttribute("cx") + "," + c.getAttribute("cy"); }).join(" ");
      zug.feld.querySelector(".mf-linie").setAttribute("points", pts);
    }
    function treffen(p) {
      punkte(zug.feld).forEach(function (c) {
        var dx = p.x - +c.getAttribute("cx"), dy = p.y - +c.getAttribute("cy");
        if (dx * dx + dy * dy < 34 * 34 && zug.folge.indexOf(c) < 0) {
          zug.folge.push(c); c.classList.add("an"); zeichnen();
          if (navigator.vibrate) { try { navigator.vibrate(12); } catch (x) { /* egal */ } }
        }
      });
      var l = zug.feld.querySelector(".mf-zug"), letzt = zug.folge[zug.folge.length - 1];
      if (letzt) { l.setAttribute("x1", letzt.getAttribute("cx")); l.setAttribute("y1", letzt.getAttribute("cy")); l.setAttribute("x2", p.x); l.setAttribute("y2", p.y); }
    }
    function zuruecksetzen(feld, text) {
      punkte(feld).forEach(function (c) { c.classList.remove("an"); });
      feld.querySelector(".mf-linie").setAttribute("points", "");
      var l = feld.querySelector(".mf-zug"); l.setAttribute("x1", 0); l.setAttribute("y1", 0); l.setAttribute("x2", 0); l.setAttribute("y2", 0);
      feld.classList.remove("falsch", "gut");
      if (text !== undefined) { feld.querySelector(".mf-text").textContent = text; }
    }
    window.musterZuruecksetzen = zuruecksetzen;
    function wackeln(feld, text) {
      feld.classList.add("falsch"); feld.querySelector(".mf-text").textContent = text;
      if (feld.animate) { feld.animate([{ transform: "translateX(0)" }, { transform: "translateX(-9px)" }, { transform: "translateX(9px)" }, { transform: "translateX(0)" }], { duration: 300 }); }
      setTimeout(function () { zuruecksetzen(feld); }, 900);
    }
    document.addEventListener("pointerdown", function (e) {
      var feld = e.target.closest && e.target.closest(".muster-feld");
      if (!feld) { return; }
      e.preventDefault();
      zuruecksetzen(feld);
      zug = { feld: feld, svg: feld.querySelector("svg"), folge: [], id: e.pointerId };
      try { feld.setPointerCapture(e.pointerId); } catch (x) { /* egal */ }
      treffen(svgPunkt(zug.svg, e));
    });
    document.addEventListener("pointermove", function (e) { if (zug && e.pointerId === zug.id) { treffen(svgPunkt(zug.svg, e)); } });
    function ende(e) {
      if (!zug || e.pointerId !== zug.id) { return; }
      var z = zug; zug = null;
      var l = z.feld.querySelector(".mf-zug"); l.setAttribute("x2", l.getAttribute("x1")); l.setAttribute("y2", l.getAttribute("y1"));
      var muster = z.folge.map(function (c) { return c.dataset.n; }).join("-");
      if (z.folge.length < 4) { if (z.folge.length) { wackeln(z.feld, "Mindestens 4 Punkte verbinden"); } return; }
      var pid = z.feld.dataset.einrichten;
      if (pid) {   // Muster festlegen: zweimal gleich ziehen
        if (!z.feld.dataset.erstes) {
          z.feld.dataset.erstes = muster; z.feld.classList.add("gut");
          z.feld.querySelector(".mf-text").textContent = "Gut! Jetzt noch einmal zur Bestätigung";
          setTimeout(function () { zuruecksetzen(z.feld); }, 600);
          return;
        }
        if (z.feld.dataset.erstes !== muster) { delete z.feld.dataset.erstes; wackeln(z.feld, "Nicht gleich – bitte von vorn"); return; }
        delete z.feld.dataset.erstes;
        fetch("/personen/" + pid + "/muster", { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" },
                                                body: JSON.stringify({ muster: muster }) })
          .then(function (r) { return r.json(); })
          .then(function (j) { z.feld.classList.add(j.ok ? "gut" : "falsch"); z.feld.querySelector(".mf-text").textContent = j.text || j.fehler; })
          .catch(function () { wackeln(z.feld, "Das hat nicht geklappt"); });
        return;
      }
      var form = z.feld.closest("form"), f = form && form.querySelector('input[name="muster"]');
      if (!f) { return; }
      f.value = muster; z.feld.classList.add("gut");
      if (form.requestSubmit) { form.requestSubmit(); } else { form.submit(); }
    }
    document.addEventListener("pointerup", ende);
    document.addEventListener("pointercancel", ende);
    window.musterLoeschen = function (pid, knopf) {
      if (!confirm("Muster löschen? Danach geht die Anmeldung nur mit Passwort.")) { return; }
      fetch("/personen/" + pid + "/muster", { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" },
                                              body: JSON.stringify({ loeschen: true }) }).then(function () { knopf.textContent = "✓ gelöscht"; knopf.disabled = true; });
    };
  })();

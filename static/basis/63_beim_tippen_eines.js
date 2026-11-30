// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  // test003 (Wunsch 16.11.): beim Tippen eines Titels ähnliche frühere Einträge vorschlagen
  (function () {
    function artVon(f) {
      var a = f.querySelector('[name="art"]');
      if (a && a.value) { return a.value === "aufgabe" ? "aufgabe" : (a.value === "termin" ? "termin" : null); }
      if (/^\/aufgaben/.test(location.pathname)) { return "aufgabe"; }
      if (/^\/termine/.test(location.pathname)) { return "termin"; }
      return null;
    }
    function einrichten(inp) {
      if (inp._tv) { return; } inp._tv = true;
      inp.setAttribute("autocomplete", "off");
      var huelle = inp.parentNode;
      if (getComputedStyle(huelle).position === "static") { huelle.style.position = "relative"; }
      var liste = null, wahl = -1, uhr = null, frage = 0;
      function zu() { if (liste) { liste.remove(); liste = null; wahl = -1; } }
      function zeigen(vs) {
        zu(); if (!vs.length) { return; }
        liste = document.createElement("div"); liste.className = "tv-liste";
        liste.innerHTML = "<div class='tv-kopf'>Meintest du …?</div>";
        vs.forEach(function (v) {
          var b = document.createElement("button"); b.type = "button";
          b.appendChild(document.createTextNode(v.titel));
          if (v.punkte && window.PUNKTE_AN !== false) { var p = document.createElement("small"); p.textContent = "⭐ " + v.punkte; b.appendChild(p); }
          b.addEventListener("mousedown", function (e) { e.preventDefault(); uebernehmen(v); });
          liste.appendChild(b);
        });
        huelle.appendChild(liste);
      }
      function uebernehmen(v) {
        inp.value = v.titel;
        var pk = inp.form && inp.form.querySelector('[name="punkte"]');
        if (pk && v.punkte !== null && v.punkte !== undefined) { pk.value = v.punkte; }
        inp.dispatchEvent(new Event("input", { bubbles: true })); zu();
      }
      inp.addEventListener("input", function (e) {
        if (!e.isTrusted) { return; }
        clearTimeout(uhr);
        var art = artVon(inp.form), q = inp.value.trim();
        if (!art || q.length < 3) { zu(); return; }
        uhr = setTimeout(function () {
          var nr = ++frage;
          fetch("/titel-vorschlaege?art=" + art + "&q=" + encodeURIComponent(q), { credentials: "same-origin" })
            .then(function (r) { return r.json(); }).then(function (vs) { if (nr === frage && document.activeElement === inp) { zeigen(vs || []); } })
            .catch(function () {});
        }, 250);
      });
      inp.addEventListener("keydown", function (e) {
        if (!liste) { return; }
        var k = liste.querySelectorAll("button");
        if (e.key === "ArrowDown" || e.key === "ArrowUp") {
          e.preventDefault(); wahl = (wahl + (e.key === "ArrowDown" ? 1 : -1) + k.length) % k.length;
          k.forEach(function (x, i) { x.classList.toggle("an", i === wahl); });
        } else if (e.key === "Enter" && wahl >= 0) { e.preventDefault(); k[wahl].dispatchEvent(new MouseEvent("mousedown")); }
        else if (e.key === "Escape") { zu(); }
      });
      inp.addEventListener("blur", function () { setTimeout(zu, 150); });
    }
    function suchen() {
      document.querySelectorAll('form input[name="titel"]').forEach(function (inp) { if (inp.form && artVon(inp.form)) { einrichten(inp); } });
    }
    suchen();
    document.addEventListener("focusin", function (e) { if (e.target.matches && e.target.matches('input[name="titel"]')) { suchen(); } });
  })();

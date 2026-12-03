// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  // test003: Suche in den Einstellungen – Seiten + Stichwörter sofort, Unterpunkte (Überschriften) der Seiten beim ersten Suchen
  (function () {
    // 20.11.2026: Feld/Trefferliste immer frisch holen – der Seitenwechsel tauscht den Inhalt des Fensters aus
    function F() { return document.getElementById("epSuche"); }
    function X() { return document.getElementById("epTreffer"); }
    if (!F() || !X()) { return; }
    var index = JSON.parse(document.getElementById("epIndex").textContent || "[]");
    var unter = null, holt = false, SCHL = "epUnter_v1";
    function norm(t) { return String(t || "").toLowerCase().replace(/ä/g, "ae").replace(/ö/g, "oe").replace(/ü/g, "ue").replace(/ß/g, "ss"); }
    function esc(t) { return String(t).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
    function markiere(text, worte) {
      var t = esc(text);
      worte.forEach(function (w) {
        if (w.length < 2) { return; }
        var re = new RegExp("(" + w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + ")", "ig");
        t = t.replace(re, "<mark>$1</mark>");
      });
      return t;
    }
    try { unter = JSON.parse(sessionStorage.getItem(SCHL) || "null"); } catch (e) { unter = null; }
    function unterHolen() {   // Überschriften aller Einstellungsseiten einsammeln (einmal je Sitzung)
      if (unter || holt) { return; }
      holt = true;
      var ergebnis = [];
      Promise.all(index.map(function (s) {
        return fetch(s.pfad, { credentials: "same-origin" }).then(function (r) {
          if (!r.ok || r.redirected && /\/pin/.test(r.url)) { return; }
          return r.text().then(function (html) {
            var d = new DOMParser().parseFromString(html, "text/html");
            var bereich = d.querySelector(".einst-inhalt") || d.querySelector("main") || d.body;
            bereich.querySelectorAll("h2, h3, h4").forEach(function (h) {
              var t = (h.textContent || "").replace(/\s+/g, " ").trim();
              if (t && t.length < 70) { ergebnis.push({ pfad: s.pfad, symbol: s.symbol, seite: s.name, titel: t }); }
            });
          });
        }).catch(function () {});
      })).then(function () {
        unter = ergebnis; holt = false;
        try { sessionStorage.setItem(SCHL, JSON.stringify(unter)); } catch (e) {}
        if (F().value.trim().length >= 2) { suchen(); }
      });
    }
    function suchen() {
      var q = norm(F().value.trim()), worte = q.split(/\s+/).filter(Boolean), roh = F().value.trim().split(/\s+/);
      var bloecke = document.querySelectorAll("#einstPanel .en-block");
      if (q.length < 2) { X().hidden = true; bloecke.forEach(function (b) { b.style.display = ""; }); return; }
      bloecke.forEach(function (b) { b.style.display = "none"; });
      var passt = function (t) { t = norm(t); return worte.every(function (w) { return t.indexOf(w) >= 0; }); };
      var html = "", n = 0, gesehen = {};
      index.forEach(function (s) {
        if (passt(s.name + " " + s.text + " " + s.worte + " " + s.bereich)) {
          gesehen[s.pfad] = 1; n++;
          html += '<a href="' + s.pfad + '">' + s.symbol + " " + markiere(s.name, roh) + "<small>" + esc(s.bereich) + "</small></a>";
        }
      });
      (unter || []).forEach(function (u) {
        if (passt(u.titel)) {
          n++;
          html += '<a href="' + u.pfad + "#such=" + encodeURIComponent(u.titel) + '">↳ ' + markiere(u.titel, roh) +
                  "<small>" + u.symbol + " " + esc(u.seite) + "</small></a>";
        }
      });
      if (!unter) { html += '<div class="ep-leer">⏳ durchsuche auch die Unterpunkte …</div>'; unterHolen(); }
      else if (!n) { html = '<div class="ep-leer">Nichts gefunden. Anderes Wort probieren, z. B. „Farbe“, „Passwort“, „Hintergrund“.</div>'; }
      X().innerHTML = html; X().hidden = false;
      var erst = X().querySelector("a"); if (erst) { erst.classList.add("erst"); }
    }
    document.addEventListener("input", function (e) { if (e.target && e.target.id === "epSuche") { suchen(); } });
    document.addEventListener("keydown", function (e) {
      if (!e.target || e.target.id !== "epSuche") { return; }
      if (e.key === "Enter") { var a = X().querySelector("a"); if (a) { location.href = a.href; } }
      if (e.key === "Escape") { F().value = ""; suchen(); }
    });
    // Sprung zum gefundenen Unterpunkt nach dem Öffnen der Seite
    function springen() {
      var m = /#such=(.+)$/.exec(location.hash); if (!m) { return; }
      // nur Buchstaben/Zahlen vergleichen: der alte Kalender ersetzt Emojis in Überschriften nachträglich durch Bilder
      var kern = function (t) { return String(t || "").replace(/[^\p{L}\p{N}]+/gu, " ").trim().toLowerCase(); };
      var ziel = kern(decodeURIComponent(m[1])), treffer = null;
      document.querySelectorAll("main h2, main h3, main h4").forEach(function (h) {
        if (!treffer && kern(h.textContent) === ziel) { treffer = h; }
      });
      if (treffer) {
        // steht der Treffer auf einem zugeklappten Reiter (z. B. „Für die Familie“)? Dann den Reiter öffnen
        if (!treffer.offsetParent && treffer.closest("#tabFamilie")) {
          var r = document.querySelector('[data-reiter="familie"]'); if (r) { r.click(); }
        }
        var karte = treffer.closest(".karte") || treffer;
        karte.style.scrollMarginTop = "90px";   // nicht unter der oberen Leiste verschwinden
        karte.scrollIntoView({ behavior: "smooth", block: "start" });
        karte.classList.add("such-ziel");
      }
    }
    window.addEventListener("load", function () { setTimeout(springen, 300); });
    window.addEventListener("hashchange", springen);
    document.addEventListener("click", function (e) {   // Treffer auf derselben Seite: selbst hinspringen
      var a = e.target.closest && e.target.closest("#epTreffer a"); if (!a) { return; }
      var u = new URL(a.href, location.href);
      if (u.pathname === location.pathname && u.hash) {
        e.preventDefault();
        history.replaceState(null, "", u.hash);
        document.querySelectorAll(".such-ziel").forEach(function (k) { k.classList.remove("such-ziel"); });
        springen();
      }
    });
  })();

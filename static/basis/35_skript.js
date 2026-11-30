// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  (function () {
    var box = document.getElementById("erinnerungen");
    var KIOSK = location.hostname === "localhost" || location.hostname === "127.0.0.1";
    function laden(name) {
      try { return JSON.parse(localStorage.getItem(name) || "{}"); } catch (e) { return {}; }
    }
    function merken(name, key) {
      var g = laden(name);
      var grenze = Date.now() - 3 * 86400000;
      Object.keys(g).forEach(function (k) { if (g[k] < grenze) { delete g[k]; } });
      g[key] = Date.now();
      try { localStorage.setItem(name, JSON.stringify(g)); } catch (e) {}
    }
    function gong() {
      try {
        var ctx = new (window.AudioContext || window.webkitAudioContext)();
        [[784, 0], [659, 0.45]].forEach(function (t) {
          var o = ctx.createOscillator(), v = ctx.createGain();
          var s = ctx.currentTime + t[1];
          o.type = "sine";
          o.frequency.value = t[0];
          v.gain.setValueAtTime(0.0001, s);
          v.gain.exponentialRampToValueAtTime(0.5, s + 0.02);
          v.gain.exponentialRampToValueAtTime(0.0001, s + 1.4);
          o.connect(v);
          v.connect(ctx.destination);
          o.start(s);
          o.stop(s + 1.5);
        });
        setTimeout(function () { try { ctx.close(); } catch (e) {} }, 2500);
      } catch (e) {}
    }
    function wann(e) {
      if (e.art === "geburtstag") { return e.tag; }
      if (e.ganztaegig) { return e.tag + " ganztägig"; }
      var r = e.rest_min;
      if (r <= 0) { return "Beginnt jetzt"; }
      if (r < 60) { return "In " + r + " Min."; }
      if (r < 180) {
        var h = Math.floor(r / 60), m = r % 60;
        return "In " + h + " Std." + (m ? " " + m + " Min." : "");
      }
      return e.tag + " um " + e.uhr + " Uhr";
    }
    function zeigen(liste) {
      var gesehen = laden("erinnerungen_gesehen");
      var gegongt = laden("erinnerungen_gegongt");
      var klingeln = false;
      box.textContent = "";
      liste.forEach(function (e) {
        if (gesehen[e.key]) { return; }
        if (!gegongt[e.key]) {
          klingeln = true;
          merken("erinnerungen_gegongt", e.key);
        }
        var d = document.createElement("div");
        d.className = "erinnerung" + (e.wichtig ? " wichtig" : "");
        d.style.borderLeftColor = e.farbe;
        var sym = document.createElement("div");
        sym.style.fontSize = "2rem";
        sym.textContent = "🔔";
        var t = document.createElement("div");
        t.className = "erin-text";
        var z1 = document.createElement("strong");
        z1.textContent = wann(e) + ": " + e.titel;
        var z2 = document.createElement("small");
        z2.textContent = e.unter || (e.person ? e.emoji + " " + e.person + " · " : "") + e.tag +
          (e.ganztaegig ? ", ganztägig" : ", " + e.uhr + " Uhr");
        t.appendChild(z1);
        t.appendChild(z2);
        var k = document.createElement("button");
        k.type = "button";
        k.textContent = "✓ Gesehen";
        k.addEventListener("click", function (ev) {
          ev.stopPropagation();
          merken("erinnerungen_gesehen", e.key);
          d.remove();
        });
        d.appendChild(sym);
        d.appendChild(t);
        d.appendChild(k);
        box.appendChild(d);
      });
      if (klingeln && KIOSK) { gong(); }
    }
    function holen() {
      fetch("/erinnerungen.json", {cache: "no-store", credentials: "same-origin"})
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (j) { if (j) { zeigen(j.liste); } })
        .catch(function () {});
    }
    holen();
    setInterval(holen, 30000);
  })();

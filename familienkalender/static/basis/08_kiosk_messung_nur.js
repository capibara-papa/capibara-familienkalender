// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  // test003 (17.11.): Kiosk-Messung – nur auf dem Pi-Bildschirm (localhost): jede Minute 5 s Bildtakt messen und melden
  (function () {
    if (!/^(localhost|127\.0\.0\.1)$/.test(location.hostname) || !navigator.sendBeacon) { return; }
    var lang = { n: 0, ms: 0 };
    try { new PerformanceObserver(function (l) { l.getEntries().forEach(function (e) { lang.n++; lang.ms += e.duration; }); })
            .observe({ type: "longtask", buffered: false }); } catch (e) {}
    function messen() {
      if (document.hidden) { return; }
      var zeiten = [], letzt = 0, ende = performance.now() + 5000;
      function bild(t) {
        if (letzt) { zeiten.push(t - letzt); }
        letzt = t;
        if (t < ende) { requestAnimationFrame(bild); return; }
        var n = zeiten.length, max = 0, ruck = 0, sum = 0;
        zeiten.forEach(function (z) { sum += z; if (z > max) { max = z; } if (z > 34) { ruck++; } });
        var an = {};
        try { document.getAnimations().forEach(function (a) { if (a.playState === "running") { var k = a.animationName || "js"; an[k] = (an[k] || 0) + 1; } }); } catch (e) {}
        var sch = document.getElementById("schoner");
        var d = { seite: location.pathname, rahmen: window.top !== window, schoner: !!(sch && sch.style.display !== "none"),
                  hg: window.HG_PAKET || null, fps: n ? Math.round(1000 * n / sum) : 0, max_ms: Math.round(max), ruckler: ruck,
                  lang_n: lang.n, lang_ms: Math.round(lang.ms), anim: an, dom: document.getElementsByTagName("*").length,
                  hg_drossel: window.HG_DROSSEL || 0, versuch: window.__versuch || null };
        window.__versuch = null;
        lang = { n: 0, ms: 0 };
        try { navigator.sendBeacon("/kiosk-mess", new Blob([JSON.stringify(d)], { type: "application/json" })); } catch (e) {}
      }
      requestAnimationFrame(bild);
    }
    var versuch = null;
    function messenMit(id) { window.__versuch = id; messen(); }
    window.__messenFertig = null;
    setTimeout(function () { if (!versuch) { messen(); } }, 20000);
    setInterval(function () { if (!versuch) { messen(); } }, 60000);
    // Versuche (nur für Messungen): CSS-Regeln anwenden, 3 s warten, 5 s messen
    setInterval(function () {
      if (document.hidden || window.top !== window) { return; }
      fetch("/kiosk-mess/auftrag", { cache: "no-store" }).then(function (r) { return r.json(); }).then(function (a) {
        if (!a || !a.id || a.id === versuch) { return; }
        versuch = a.id;
        var st = document.getElementById("kioskVersuch");
        if (!st) { st = document.createElement("style"); st.id = "kioskVersuch"; document.head.appendChild(st); }
        st.textContent = a.css || "";
        clearInterval(window.__wachZeit);   // Versuch „wach“: Bildschirmschoner fernhalten (nur für Messungen)
        if (a.wach) {
          var aus = document.getElementById("schonerAus");
          if (aus && document.documentElement.classList.contains("schoner-an")) { aus.click(); }
          window.__wachZeit = setInterval(function () { document.dispatchEvent(new MouseEvent("click")); }, 4000);
        }
        var hg = document.getElementById("hgCanvas");   // Hintergrund wirklich anhalten / wieder starten
        if (a.hg === "aus" && hg && hg._stopp) { hg._stopp(); hg._stopp = null; }
        if (a.hg === "an" && hg && !hg._stopp && window.hgStarten) {
          try { window.hgStarten(hg, JSON.parse(document.getElementById("hgDaten").textContent)); } catch (e) {}
        }
        setTimeout(function () { messenMit(a.id); }, 3000);
      }).catch(function () {});
    }, 2500);
  })();

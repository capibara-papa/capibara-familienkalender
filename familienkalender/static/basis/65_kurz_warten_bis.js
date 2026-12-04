// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  (function () {
    var k = document.getElementById("monitorAusKnopf");
    if (!k || k.__an) { return; }
    k.__an = true;
    k.addEventListener("click", function (e) {
      e.preventDefault(); e.stopPropagation();
      k.style.opacity = "1";
      setTimeout(function () {   // kurz warten, bis der Finger weg ist – sonst weckt ihn derselbe Tipp gleich wieder
        // 04.12.2026: 🤫 Ruhe – danach weckt der Bewegungsmelder nicht, nur ein Tipp (höchstens 3 Stunden)
        fetch("/monitor/ruhe", { method: "POST" }).catch(function () {}).then(function () {
          k.style.opacity = "";
          if (window.__wachFrei) { window.__wachFrei(); }
        });
      }, 600);
    });
  })();

// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  // Schritt 244: Bereiche auf- und zuklappen - immer nur einer offen
  (function () {
    var panel = document.getElementById("einstPanel");
    if (!panel) { return; }
    // 20.11.2026 (Fehler „Bereiche klappen nach einer Weile nicht mehr auf“): der Seitenwechsel tauscht den INHALT des
    // Fensters aus – deshalb die Bereiche bei jedem Klick frisch suchen statt sie einmal beim Laden zu merken
    function bloeckeHolen() { return panel.querySelectorAll(".en-block"); }
    function setzen(block, auf) {
      block.classList.toggle("auf", auf);
      var k = block.querySelector(".en-gruppe");
      if (k) { k.setAttribute("aria-expanded", auf ? "true" : "false"); }
    }
    // von außen aufrufbar: den Bereich öffnen, in dem dieser Eintrag steht (beim Seitenwechsel ohne Neuladen)
    window.enGruppeAuf = function (el) {
      var block = el && el.closest(".en-block");
      if (!block) { return; }
      bloeckeHolen().forEach(function (x) { setzen(x, x === block); });
    };
    function einerOffen() { var b = bloeckeHolen(); if (b.length === 1) { setzen(b[0], true); } }   // Kinder haben nur einen Bereich: gleich offen
    einerOffen();
    document.addEventListener("einstNeu", einerOffen);   // nach dem Austausch durch den Seitenwechsel
    panel.addEventListener("click", function (e) {
      var k = e.target.closest && e.target.closest(".en-gruppe");
      if (!k) { return; }
      var block = k.closest(".en-block"), auf = !block.classList.contains("auf");
      bloeckeHolen().forEach(function (x) { setzen(x, x === block ? auf : false); });
    });
  })();

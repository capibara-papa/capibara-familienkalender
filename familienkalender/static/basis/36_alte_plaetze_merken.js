// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  (function () {
    var zeile = document.getElementById("kreiseZeile"), platz = document.getElementById("kreisPlatz");
    if (!zeile || !platz) { return; }
    var boxen = Array.prototype.slice.call(zeile.querySelectorAll(".kreis-box"));
    var vorher = boxen.map(function (b) { return b.getBoundingClientRect(); });  // alte Plätze merken
    platz.appendChild(zeile);  // Kreise in die blaue Leiste umziehen
    var schonOben = false;
    try { schonOben = sessionStorage.getItem("kreiseOben") === "1"; sessionStorage.setItem("kreiseOben", "1"); } catch (e) {}
    if (schonOben) { return; }  // nur nach dem Abmelden bzw. beim ersten Öffnen animieren
    boxen.forEach(function (b, i) {  // vom alten zum neuen Platz rutschen
      var n = b.getBoundingClientRect();
      b.style.transform = "translate(" + (vorher[i].left - n.left) + "px," + (vorher[i].top - n.top) + "px)";
      b.style.transition = "none";
    });
    requestAnimationFrame(function () { requestAnimationFrame(function () {
      boxen.forEach(function (b, i) {
        b.style.transition = "transform .8s cubic-bezier(.3,1.3,.5,1) " + (i * 0.07) + "s";
        b.style.transform = "";
      });
    }); });
  })();

// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  // Schritt 153: Kreise sofort (vor dem ersten Anzeigen) in die Leiste neben die Uhr umsetzen:
  // erste Hälfte links, zweite Hälfte rechts. Die Seiten behalten die Klasse "kreise",
  // damit alle bisherigen Animationen die Kreise weiterhin finden.
  (function () {
    var kopf = document.querySelector("header"), zeile = document.getElementById("kreiseZeile");
    if (!kopf || !zeile) { return; }
    var mitte = document.createElement("div"), links = document.createElement("div"), rechts = document.createElement("div");
    mitte.className = "kopf-zentrum"; mitte.id = "kopfZentrum";
    links.className = rechts.className = "kreise kreise-seite";
    var boxen = Array.prototype.slice.call(zeile.querySelectorAll(".kreis-box")), haelfte = Math.ceil(boxen.length / 2);
    boxen.forEach(function (bx, i) { (i < haelfte ? links : rechts).appendChild(bx); });
    var uhr = kopf.querySelector(".kopf-uhr");   // nur in der Wochenansicht vorhanden
    mitte.appendChild(links);
    if (uhr) { mitte.appendChild(uhr); }
    var spass = document.getElementById("spassKreise");   // test003 (17.11.): Beloni & Podest ganz rechts
    if (spass) { Array.prototype.slice.call(spass.children).forEach(function (x) { rechts.appendChild(x); }); spass.remove(); }
    mitte.appendChild(rechts);
    kopf.appendChild(mitte);
    zeile.style.display = "none";                // alte Zeile unter der Leiste wird nicht mehr gebraucht
  })();

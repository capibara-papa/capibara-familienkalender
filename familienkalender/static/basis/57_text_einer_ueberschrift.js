// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  // 20.11.2026: Text einer Überschrift für das Menü – Text + Emoji (auch wenn das Emoji gerade ein Bild ist: dann „alt“),
  // aber ohne Schildchen wie „🏠 für alle · nur Eltern“. Vorher wurde nur das erste Stück genommen – am Kiosk ist das
  // ein Emoji-Bild ohne Text, dann blieb die Zeile im Menü leer.
  window.ueberschriftText = function (h) {
    var t = "";
    Array.prototype.forEach.call(h.childNodes, function (k) {
      if (k.nodeType === 3) { t += k.textContent; return; }
      if (k.nodeType !== 1) { return; }
      if (k.tagName === "IMG") { t += k.getAttribute("alt") || ""; return; }
      var inhalt = (k.textContent || "").trim(), kurz = inhalt.length <= 4;
      if ((k.tagName === "SPAN" || k.tagName === "SMALL") && !(kurz || k.classList.contains("kein-anim"))) { return; }   // Schildchen
      t += k.querySelector && k.querySelector("img[alt]") && !inhalt ? k.querySelector("img[alt]").getAttribute("alt") : inhalt;
    });
    return t.replace(/\s+/g, " ").trim() || h.textContent.trim();
  };
  // Schritt 173: Unterpunkte der offenen Einstellungsseite aus ihren Überschriften bauen (zum Springen)
  // 21.11.2026: beim ersten Laden dieselbe Bau-Art wie nach einem Seitenwechsel (sortiert nach Reiter, öffnet den
  // richtigen Reiter) – vorher gab es hier eine ältere Fassung, deren Unterpunkte im falschen Reiter ins Leere sprangen.
  document.addEventListener("DOMContentLoaded", function () {
    if (window.einstUnterBauen && document.getElementById("einstUnter")) { window.einstUnterBauen(); }
  });

// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  // Schritt 162: kann der Browser Seitenwechsel selbst überblenden? (Chrome/Chromium ab 126, neuere Handys)
  window.VT = "onpagereveal" in window;
  if (window.VT) {   // dann alte Merker für Einzel-Animationen sofort verwerfen
    try { ["vonOben", "leisteRein", "menueRein", "kreisFlug", "kopfHalten"].forEach(function (k) { sessionStorage.removeItem(k); }); } catch (e) {}
  }
  try { sessionStorage.removeItem("leisteRein"); sessionStorage.removeItem("menueRein"); } catch (e) {}  // Schritt 165: Leiste, Uhr und Kreise bauen sich nie neu auf
  // Schritt 166: Soll die Leiste diesmal als Ganzes hereinfliegen? (erstes Öffnen oder Merker gesetzt)
  try {
    if (!sessionStorage.getItem("leisteDa")) { sessionStorage.setItem("leisteDa", "1"); sessionStorage.setItem("leisteEinflug", "1"); }
    if (sessionStorage.getItem("leisteEinflug")) {
      sessionStorage.removeItem("leisteEinflug");
      document.documentElement.classList.add("leiste-einflug");   // bis zum Einflug oben versteckt
    }
  } catch (e) {}
  if (false) {
  }

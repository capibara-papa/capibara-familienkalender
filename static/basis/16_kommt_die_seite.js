// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  // Schritt 170: kommt die Seite aus dem Bildschirmschoner? Dann das Foto sofort als Deckel zeigen
  try {
    var _deckel = sessionStorage.getItem("schonerDeckel");
    if (_deckel !== null) {
      sessionStorage.removeItem("schonerDeckel");
      document.documentElement.classList.add("schoner-deckel");
      if (_deckel) { document.documentElement.style.setProperty("--deckel-bild", 'url("' + _deckel.replace(/"/g, "") + '")'); }
    }
  } catch (e) {}

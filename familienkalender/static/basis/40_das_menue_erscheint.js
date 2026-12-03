// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  (function () {
    var rein = false;
    try { rein = sessionStorage.getItem("menueRein") === "1"; sessionStorage.removeItem("menueRein"); } catch (e) {}
    var nav = document.querySelector("header nav");
    if (!rein || !nav || !nav.animate) { document.documentElement.classList.remove("menue-rein"); return; }
    // Schritt 236: das Menue erscheint einfach - ohne Skript-Animation
    document.documentElement.classList.remove("menue-rein");
  })();

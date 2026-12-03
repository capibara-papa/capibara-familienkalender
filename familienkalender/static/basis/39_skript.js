// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  (function () {
    var rein = false;
    try { rein = sessionStorage.getItem("leisteRein") === "1"; sessionStorage.removeItem("leisteRein"); } catch (e) {}
    try { window.RUHIG = !!window.SCHNELL || sessionStorage.getItem("ruhig") === "1"; sessionStorage.removeItem("ruhig"); } catch (e) {}  // Schritt 131 (20.11.: im schnellen Browser immer ruhig – stehende Emojis)
    var kopf = document.querySelector("header");
    if (!rein || !kopf || !kopf.animate) { document.documentElement.classList.remove("leiste-rein"); return; }
    // Schritt 236: die Teile der Leiste erscheinen einfach - ohne Skript-Animation
    document.documentElement.classList.remove("leiste-rein");
  })();

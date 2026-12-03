// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  // Zeigt den Hinweis 2,5 Sekunden lang (Antippen schließt ihn sofort)
  function schonAngemeldet() {
    var h = document.getElementById("schonAn");
    h.style.display = "flex";
    var g = h.querySelector(".grinsen");
    g.style.animation = "none"; void g.offsetWidth; g.style.animation = "";  // Hüpfen neu starten
    // Schritt 95: Lottie-Animation abspielen; klappt das, wird das 😁 ausgeblendet
    if (window.lottie && window.GRINS_ANIMATION) {   // eigene Lottie-Datei: window.GRINS_ANIMATION = "/static/lottie/….json"
      var box = document.getElementById("grinsLottie");
      if (!window._grinsAnim) {
        window._grinsAnim = lottie.loadAnimation({ container: box, renderer: "svg",
          loop: true, autoplay: true, path: window.GRINS_ANIMATION });
        window._grinsAnim.addEventListener("DOMLoaded", function () {
          box.style.display = "block"; g.style.display = "none"; });
      } else { window._grinsAnim.goToAndPlay(0, true); }
    }
    clearTimeout(window._schonAnUhr);
    window._schonAnUhr = setTimeout(function () { h.style.display = "none"; }, 3500);  // Schritt 95: 3,5 Sekunden
  }

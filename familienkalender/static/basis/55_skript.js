// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  (function () {
    function uhrZeit() {
      var jetzt = new Date(), u = document.getElementById("uhr"), d = document.getElementById("datum");
      if (u) { u.textContent = jetzt.toLocaleTimeString("de-DE", { hour: "2-digit", minute: "2-digit" }); }
      if (d) { d.textContent = jetzt.toLocaleDateString("de-DE", { weekday: "long", day: "numeric", month: "long", year: "numeric" }); }
    }
    uhrZeit();
    setInterval(uhrZeit, 1000);
  })();

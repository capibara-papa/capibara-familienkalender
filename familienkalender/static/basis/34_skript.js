// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  document.addEventListener("click", function (e) {
    var d = document.querySelector("details.zahnrad");
    if (d && d.open && !d.contains(e.target)) { d.open = false; }
  });

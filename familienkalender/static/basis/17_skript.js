// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
try { var _vo = sessionStorage.getItem("vonOben"); if (_vo === "1") { document.documentElement.classList.add("von-oben"); } if (_vo === "unten") { document.documentElement.classList.add("von-oben", "von-unten"); } } catch (e) {}

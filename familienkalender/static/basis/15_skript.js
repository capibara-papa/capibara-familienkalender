// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
try { if (sessionStorage.getItem("schonerDirekt") === "1") { document.documentElement.classList.add("schoner-direkt"); } } catch (e) {}

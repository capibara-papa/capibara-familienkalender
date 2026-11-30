// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
try { if (sessionStorage.getItem("schnellRein")) { sessionStorage.removeItem("schnellRein"); document.documentElement.classList.add("schnell-rein"); } } catch (e) {}

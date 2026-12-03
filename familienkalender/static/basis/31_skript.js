// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  document.body.classList.add("mit-schiene");
  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest(".schiene-gast a[data-gast]");
    if (!a) { return; }
    e.preventDefault(); e.stopPropagation();
    var ziel = a.getAttribute("href");
    try { if (ziel !== "/login") { sessionStorage.setItem("zielNachAnmeldung", ziel); } else { sessionStorage.removeItem("zielNachAnmeldung"); } } catch (x) {}
    var feld = document.getElementById("famRund");
    if (feld) { feld.classList.add("offen"); } else { location.href = "/login"; }
  }, true);

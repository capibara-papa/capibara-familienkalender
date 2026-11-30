// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  function planenAuf(knopf, e) { untermenueAuf(knopf, e, "planenFenster"); }
  // test003: kleines Schiebe-Untermenü neben dem Knopf (Planen, Essen & Einkauf)
  function untermenueAuf(knopf, e, id) {
    if (e) { e.stopPropagation(); }
    var f = document.getElementById(id), r = knopf.getBoundingClientRect();
    if (!f) { return; }
    document.querySelectorAll(".planen-fenster").forEach(function (x) { if (x !== f) { x.hidden = true; } });
    if (!f.hidden) { f.hidden = true; return; }
    f.hidden = false;
    var neben = r.right + 8 + f.offsetWidth < window.innerWidth && r.left < 120;   // linke Leiste: rechts daneben
    var links = r.left > window.innerWidth - 120 && r.left - 8 - f.offsetWidth > 0;  // rechte Leiste: links daneben
    f.style.left = (neben ? r.right + 8 : links ? r.left - 8 - f.offsetWidth : Math.max(8, r.left - f.offsetWidth / 2)) + "px";
    var oben = r.bottom > window.innerHeight - 90;   // Leiste unten: nach oben aufklappen
    f.style.top = (neben || links ? Math.min(r.top, window.innerHeight - f.offsetHeight - 8) : oben ? r.top - f.offsetHeight - 8 : r.bottom + 6) + "px";
  }
  document.addEventListener("click", function (e) {
    document.querySelectorAll(".planen-fenster").forEach(function (f) { if (!f.hidden && !f.contains(e.target)) { f.hidden = true; } });
  });

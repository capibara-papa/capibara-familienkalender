// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  // Schritt 177: auf der Anmeldeseite Tasten merken, solange das Passwortfeld noch nicht bereit ist
  (function () {
    if (location.pathname.indexOf("/login") !== 0) { return; }
    window.tastenPuffer = "";
    document.addEventListener("keydown", function (e) {
      var ziel = document.activeElement;
      if (ziel && (ziel.tagName === "INPUT" || ziel.tagName === "TEXTAREA")) { return; }   // Feld hat schon den Fokus
      var feld = document.querySelector('input[name="passwort"]');
      if (feld) { try { feld.focus({ preventScroll: true }); } catch (x) {} return; }       // Feld da: Fokus rein, Taste landet dort
      if (e.key.length === 1 && !e.ctrlKey && !e.metaKey) { window.tastenPuffer += e.key; e.preventDefault(); }
      else if (e.key === "Backspace") { window.tastenPuffer = window.tastenPuffer.slice(0, -1); e.preventDefault(); }
    }, true);
  })();

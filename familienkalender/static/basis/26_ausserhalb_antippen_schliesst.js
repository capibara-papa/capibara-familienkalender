// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  document.addEventListener("click", function (e) {   // außerhalb antippen schließt das Menü
    if (document.body.classList.contains("feld-offen") && !e.target.closest(".schiene, #menueFeld, #einstPanel, .planen-fenster")) {
      document.body.classList.remove("feld-offen");
    }
  });

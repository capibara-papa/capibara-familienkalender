// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  (function () {
    var huelle = document.getElementById("haHuelle"), rahmen = document.getElementById("haRahmen"), uhr = null, offen = null;
    function zu() {
      clearTimeout(uhr); uhr = null; window.HA_OFFEN = false;
      huelle.hidden = true; rahmen.src = "about:blank";          // Seite ganz schließen (spart Rechenzeit)
      if (offen) { offen.classList.remove("offen"); offen.textContent = offen.dataset.symbol; offen.title = offen.getAttribute("aria-label"); }
      offen = null;
    }
    function auf(knopf) {
      if (offen) { zu(); }
      window.HA_OFFEN = true; offen = knopf;
      rahmen.name = knopf.dataset.name;                          // muss vor dem Laden stehen
      rahmen.src = knopf.dataset.url; huelle.hidden = false;
      knopf.classList.add("offen"); knopf.textContent = "↩"; knopf.title = "Zurück zum Kalender";
      uhr = setTimeout(zu, (+knopf.dataset.sek || 300) * 1000);
    }
    document.querySelectorAll(".kiosk-kreis").forEach(function (k) {
      k.addEventListener("click", function () { if (offen === k) { zu(); } else { auf(k); } });
    });
    // Tippen in die eingeblendete Seite kommt hier nicht an – nur das erste Antippen (Fokus wandert in den Rahmen) sieht
    // man: dann beginnt die Rückkehr-Zeit noch einmal von vorn.
    window.addEventListener("blur", function () {
      if (offen && document.activeElement === rahmen) { clearTimeout(uhr); uhr = setTimeout(zu, (+offen.dataset.sek || 300) * 1000); }
    });
  })();

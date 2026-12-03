// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  // Schritt 174: ⚙️ öffnet/schließt das angedockte Fenster; Tippen daneben schließt es (außer es ist fest)
  (function () {
    var knopf = document.getElementById("schieneEinst"), panel = document.getElementById("einstPanel");
    if (!knopf || !panel) { return; }
    // test003: am Handy deckt das fest offene Fenster die halbe Seite zu – dort zu lassen, ⚙️ öffnet es
    if (window.matchMedia("(max-width: 800px)").matches && panel.classList.contains("fest")) {
      panel.classList.remove("fest", "offen"); document.body.classList.remove("panel-fest");
    }
    knopf.addEventListener("click", function (e) {
      e.stopPropagation();
      // 18.11.2026: Menü als Feld in der Ecke – das grüne Menü schließen, sonst liegt es über dem Einstellungs-Fenster
      document.body.classList.remove("feld-offen");
      if (panel.classList.contains("fest")) { return; }
      panel.classList.toggle("offen");
      knopf.classList.toggle("aktiv", panel.classList.contains("offen"));
    });
    document.addEventListener("click", function (e) {
      if (panel.classList.contains("fest") || !panel.classList.contains("offen") || panel.contains(e.target)) { return; }
      panel.classList.remove("offen"); knopf.classList.remove("aktiv");
    });
  })();
  // Schritt 174: Klicks in Leiste und Fenster wie bisher gleitend wechseln (Inhalt gleitet, Leiste bleibt)
  document.querySelectorAll(".schiene a.sch-punkt").forEach(function (a) {  // Schritt 175: Fenster-Links siehe unten
    a.addEventListener("click", function (e) {
      if (!window.wegGleiten || e.ctrlKey || e.metaKey || e.shiftKey || a.getAttribute("href") === "/logout") { return; }
      if (a.getAttribute("href") !== "/" && window.seiteWechseln) {   // Schritt 176: ohne Neuladen
        e.preventDefault(); window.seiteWechseln(a.href, true); return;
      }
      e.preventDefault();
      window.wegGleiten(function () { location.href = a.href; });
    });
  });

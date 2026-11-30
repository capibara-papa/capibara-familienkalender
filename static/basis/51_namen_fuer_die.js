// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  // Schritt 162: Namen für die "fliegenden" Bilder vergeben und beim Verlassen der Seite umbenennen
  (function () {
    if (!window.VT) { return; }
    var gross = document.getElementById("grossesBild");                 // Anmeldekarte
    var pidKarte = (new URLSearchParams(location.search)).get("p");
    // jeder Kreis heißt kreis-<Nummer>; auf der Anmeldeseite heißt stattdessen das große Bild so
    document.querySelectorAll(".kreis-box[data-pid]").forEach(function (k) {
      var ziel = k.querySelector(".kreis");
      if (gross && k.dataset.pid === pidKarte) { gross.style.viewTransitionName = "kreis-" + k.dataset.pid; return; }
      if (ziel) { ziel.style.viewTransitionName = "kreis-" + k.dataset.pid; }
    });
    // Abmelden merken (die Adresse /logout leitet weiter, darum zählt der Klick bzw. der Zeitablauf)
    document.addEventListener("click", function (e) {
      if (e.target.closest && e.target.closest('a[href="/logout"]')) { window.__abmelden = true; }
    }, true);
    // kurz bevor der Browser die alte Seite festhält: wohin geht es?
    window.addEventListener("pageswap", function (e) {
      var hm = document.querySelector("main"); if (hm) { hm.style.viewTransitionName = window.__abmelden ? "inhalt-ab" : "inhalt-raus"; }  /* Schritt 209 */  // Schritt 163: alter Inhalt gleitet für sich hinaus
      var nach = e.activation && e.activation.entry ? new URL(e.activation.entry.url) : null;
      var kopf = document.querySelector('header img[src^="/kopfbild"]');
      if (gross && pidKarte && nach && nach.pathname.indexOf("/login") !== 0) {
        // Anmeldung geschafft: großes Bild fliegt nach oben links, der Kreis bleibt im Kreis
        // Schritt 245: kein Flug in die Ecke - das Bild oben links (kopfbild) blendet an seinem Platz über
        gross.style.viewTransitionName = "none";
        var kr = document.querySelector('.kreis-box[data-pid="' + pidKarte + '"] .kreis');
        if (kr) { kr.style.viewTransitionName = "kreis-" + pidKarte; }
      }
      var ich = document.querySelector(".kreis-box.aktiv[data-pid]");
      if (window.__abmelden && kopf && ich && /[?&]p=/.test(kopf.getAttribute("src"))) {
        // Abmelden: Foto oben links fliegt zurück in den eigenen Kreis
        var meiner = ich.querySelector(".kreis");
        if (meiner) { meiner.style.viewTransitionName = "none"; }
        kopf.style.viewTransitionName = "kreis-" + ich.dataset.pid;
      }
    });
  })();

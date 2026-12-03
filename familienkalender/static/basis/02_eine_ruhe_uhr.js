// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  // 24.11.2026 (Durchsicht Punkt 2 „Wandbildschirm: zu viele Uhren“): EINE Ruhe-Uhr für alle Abläufe.
  // Merkt sich, wann zuletzt jemand bedient hat (Finger, Maus, Tastatur, Mausrad, Eingabe) – auch über ein Neuladen
  // hinweg (sessionStorage). Abmelden, Rückkehr zur Woche, Bildschirmschoner, Nacht-Pause und das Lebenszeichen für den
  // Nacht-Wächter fragen nur noch RUHE.sek(). Programm-Scrollen zählt NICHT als Bedienung.
  (function () {
    if (window.RUHE) { return; }
    var bedient = Date.now();
    // Wer ist angemeldet? Hat sich das seit dem letzten Laden geändert (An-/Abmelden, z. B. per QR vom Handy), beginnt die
    // Uhr neu – sonst würde nach einer Anmeldung ohne Tipp am Bildschirm sofort wieder abgemeldet.
    var m = document.querySelector('meta[name="seiten-basis"]'), wer = m ? String(m.content).split("|")[0] : "";
    try {
      var alt = +sessionStorage.getItem("ruheBedient");
      if (sessionStorage.getItem("ruheWer") === wer && alt > 0 && alt <= bedient && bedient - alt < 6 * 3600000) { bedient = alt; }
      sessionStorage.setItem("ruheWer", wer); sessionStorage.setItem("ruheBedient", String(bedient));
    } catch (e) {}
    function tipp() { bedient = Date.now(); try { sessionStorage.setItem("ruheBedient", String(bedient)); } catch (e) {} }
    ["pointerdown", "touchstart", "keydown", "wheel", "input"].forEach(function (t) { document.addEventListener(t, tipp, { capture: true, passive: true }); });
    var mx = null, my = null;
    document.addEventListener("mousemove", function (e) {   // nur echte Bewegung (ab 4 px) zählt
      if (mx !== null && Math.abs(e.clientX - mx) + Math.abs(e.clientY - my) >= 4) { tipp(); }
      mx = e.clientX; my = e.clientY;
    }, { capture: true, passive: true });
    window.RUHE = { sek: function () { return Math.max(0, Math.floor((Date.now() - bedient) / 1000)); }, seit: function () { return bedient; }, tipp: tipp };
  })();

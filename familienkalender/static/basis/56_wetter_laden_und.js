// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  // Schritt 154: Wetter laden (alle 30 Minuten) und neben der Uhr anzeigen
  (function () {
    var feld = document.getElementById("wetterKopf"), fenster = document.getElementById("wetterFenster");
    if (!feld) { return; }
    // Wettercode (WMO) -> Emoji und Text
    function art(code, tag) {
      if (code === 0) { return [tag === 0 ? "🌙" : "☀️", "klar"]; }
      if (code <= 2) { return [tag === 0 ? "🌙" : "🌤", "leicht bewölkt"]; }
      if (code === 3) { return ["☁️", "bewölkt"]; }
      if (code <= 48) { return ["🌫", "Nebel"]; }
      if (code <= 57) { return ["🌦", "Niesel"]; }
      if (code <= 67) { return ["🌧", "Regen"]; }
      if (code <= 77) { return ["🌨", "Schnee"]; }
      if (code <= 82) { return ["🌦", "Schauer"]; }
      if (code <= 86) { return ["🌨", "Schneeschauer"]; }
      return ["⛈", "Gewitter"];
    }
    var daten = null;
    function zeichnen() {
      var d = daten.daten, jetzt = new Date(), h = jetzt.getHours();
      var a = art(d.current.weather_code, d.current.is_day);
      // erster Regen heute ab jetzt (Wahrscheinlichkeit mind. 50 %)
      var hinweis = "";
      for (var i = h + 1; i < 24; i++) {
        if ((d.hourly.precipitation_probability[i] || 0) >= 50) { hinweis = " · 🌧 ab " + i + " Uhr"; break; }
      }
      feld.innerHTML = a[0] + " " + Math.round(d.current.temperature_2m) + "°<small>" + hinweis + "</small>";
      feld.hidden = false;
      // Fenster: Stunden heute + heute/morgen
      var stunden = "";
      for (var s = h; s < Math.min(24, h + 12); s++) {
        stunden += "<div>" + s + "<br>" + art(d.hourly.weather_code[s], 1)[0] + "<br>" + Math.round(d.hourly.temperature_2m[s]) +
                   "°<br><small>" + (d.hourly.precipitation_probability[s] || 0) + "%</small></div>";
      }
      var tage = "";
      ["Heute", "Morgen"].forEach(function (name, t) {
        var at = art(d.daily.weather_code[t], 1);
        tage += '<div class="wt-tag"><span class="wt-emoji">' + at[0] + "</span><div><b>" + name + "</b> · " + at[1] +
                "<br>" + Math.round(d.daily.temperature_2m_min[t]) + "° bis " + Math.round(d.daily.temperature_2m_max[t]) +
                "° · Regen " + (d.daily.precipitation_probability_max[t] || 0) + " %</div></div>";
      });
      fenster.innerHTML = "<h4>🌦 Wetter " + daten.ort + "</h4><div class='wt-stunden'>" + stunden + "</div>" + tage +
                          "<small style='color:#999'>Daten: Open-Meteo</small>";
    }
    function laden() {
      fetch("/wetter.json").then(function (r) { return r.json(); }).then(function (x) {
        if (x.ok && x.daten && x.daten.current) { daten = x; zeichnen(); }
      }).catch(function () {});
    }
    laden();
    setInterval(laden, 30 * 60 * 1000);
    setInterval(function () { if (daten) { zeichnen(); } }, 10 * 60 * 1000);  // Regen-Hinweis zur vollen Stunde mitziehen
    // Antippen öffnet/schließt das Fenster; Tippen daneben schließt es
    feld.addEventListener("click", function (e) {
      e.stopPropagation();
      fenster.style.display = fenster.style.display === "block" ? "none" : "block";
    });
    document.addEventListener("click", function (e) {
      if (!fenster.contains(e.target)) { fenster.style.display = "none"; }
    });
  })();

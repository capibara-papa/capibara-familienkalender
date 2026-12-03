// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  // Kalenderblatt „Start“: um Mitternacht von selbst auf den neuen Tag umblättern
  (function () {
    var T = ["So", "Mo", "Di", "Mi", "Do", "Fr", "Sa"];
    setInterval(function () {
      var d = new Date();
      document.querySelectorAll('[data-kal="zahl"]').forEach(function (e) { if (e.textContent !== String(d.getDate())) e.textContent = d.getDate(); });
      document.querySelectorAll('[data-kal="tag"]').forEach(function (e) { e.textContent = T[d.getDay()]; });
    }, 60000);
  })();

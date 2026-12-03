// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  // 23.11.2026: Lebenszeichen für den Einfrier-Wächter – nur der Wandbildschirm (localhost, oberstes Fenster), alle 30 s.
  // Bleibt es 6 Minuten aus (Browser hängt oder ist auf einer fremden Seite), startet der Wächter den Browser neu.
  (function () {
    if (!/^(localhost|127\.0\.0\.1)$/.test(location.hostname) || window.top !== window || window.__lebt) { return; }
    window.__lebt = true;
    // 24.11.2026 (Wunsch „in der Monitor-Auszeit soll er immer wieder ausgehen“): mitschicken, wie lange niemand getippt hat –
    // der Wächter schaltet den Monitor nachts dann aus, egal welche Seite gerade offen ist
    // 24.11.2026: Zeit seit der letzten Bedienung kommt von der gemeinsamen Ruhe-Uhr (RUHE, siehe oben)
    var erstes = true;   // 24.11.: erstes Lebenszeichen nach dem Laden -> Server setzt sofort die gewünschte Auflösung
    function lebt() {
      var d = "ruhig=" + (window.RUHE ? RUHE.sek() : 0) + (erstes ? "&start=1" : ""); erstes = false;
      try { if (navigator.sendBeacon) { navigator.sendBeacon("/kiosk-lebt?" + d, ""); } else { fetch("/kiosk-lebt?" + d, { method: "POST" }); } } catch (e) {}
    }
    lebt(); setInterval(lebt, 30000);
  })();

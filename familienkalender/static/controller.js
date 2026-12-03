// 🎮 Controller für die Spiele im Bildschirmschoner (30.11.2026, Papa: „PS4 Controller als Option ein/aus“).
// Nur eingebunden, wenn System & Wartung → 🎮 Controller an ist. Liest den Controller NUR zwischen PAD.start(paket, leinwand)
// und PAD.stopp() (woche.html: spielLos / spielBeenden) – sonst läuft hier gar nichts (keine Last).
// Meldet nur WECHSEL (gedrückt ↔ losgelassen) an HG.taste – nie in jedem Bild, sonst würden Finger-/Tastatur-Tasten
// „losgelassen“ und Zähler (Tipp/Feuer) liefen hoch. Belegung je Tastenart wie die Bildschirm-Tasten (woche.html TASTEN).
// Knöpfe (Standard-Belegung): 0 ✕, 1 ○, 2 □, 3 △, 4 L1, 5 R1, 6 L2, 7 R2, 12–15 Steuerkreuz ↑↓←→; Achsen 0/1 linker Stick.
(function () {
  if (window.PAD) { return; }   // seitenwechsel.js führt Skripte erneut aus – nur einmal anlegen
  var art = null, rafId = 0, gedrueckt = {}, zeigerEl = null, lein = null, zx = 0.5, zy = 0.75, xAlt = false, zuletzt = 0;

  function pad() {   // Standard-Belegung bevorzugt, sonst irgendein verbundener Controller (01.12.2026)
    var l = navigator.getGamepads ? navigator.getGamepads() : [], notfalls = null;
    for (var i = 0; i < (l || []).length; i++) { var g = l[i]; if (g && g.connected) { if (g.mapping === "standard") { return g; } notfalls = notfalls || g; } }
    return notfalls;
  }
  var hutGesehen = false;   // Gate 2 (F1): Achse 9 gilt erst als Steuerkreuz, wenn sie einmal ihren Ruhewert (> 1,05) gezeigt hat
  function hut(g) {   // Steuerkreuz als eine Achse (manche Linux-Verbindungen): -1 = oben … im Uhrzeigersinn, > 1 = nichts
    var v = g.mapping === "standard" ? undefined : g.axes[9];
    if (typeof v === "number" && v > 1.05 && v < 1.5) { hutGesehen = true; }
    if (!hutGesehen || typeof v !== "number" || v > 1.05 || v < -1.05) { return {}; }
    var i = Math.round((v + 1) / (2 / 7)) % 8;
    return { o: i === 0 || i === 1 || i === 7, r: i >= 1 && i <= 3, u: i >= 3 && i <= 5, l: i >= 5 && i <= 7 };
  }
  function knopf(g, i) { var b = g.buttons[i]; return !!b && (b.pressed || b.value > 0.5); }
  function achse(g, i) { var v = g.axes[i] || 0; return Math.abs(v) < 0.25 ? 0 : v; }
  function richtung(g) {   // Steuerkreuz, linker ODER rechter Stick (Papa: „der rechte Stick wurde nicht angezeigt“)
    var h = hut(g);
    if (g.mapping !== "standard") {   // Gate 2 (F1): fremde Belegung – nur linker Stick + Steuerkreuz-Achse (Achse 2/3, Tasten 12–15 sind dort oft etwas anderes)
      return { l: !!h.l || achse(g, 0) < -0.5, r: !!h.r || achse(g, 0) > 0.5, o: !!h.o || achse(g, 1) < -0.5, u: !!h.u || achse(g, 1) > 0.5 };
    }
    return { l: knopf(g, 14) || achse(g, 0) < -0.5 || achse(g, 2) < -0.5, r: knopf(g, 15) || achse(g, 0) > 0.5 || achse(g, 2) > 0.5,
             o: knopf(g, 12) || achse(g, 1) < -0.5 || achse(g, 3) < -0.5, u: knopf(g, 13) || achse(g, 1) > 0.5 || achse(g, 3) > 0.5 };
  }
  // Soll-Zustand der Spiel-Tasten je Tastenart (Namen genau wie in woche.html TASTEN)
  function soll(g, a) {
    var R = richtung(g), x = knopf(g, 0), r2 = knopf(g, 7);
    switch (a) {
      case "pfeile": return { l: R.l, r: R.r, o: R.o, u: R.u };
      case "kloetzchen": return { l: R.l, r: R.r, u: R.u, drehen: x || knopf(g, 3) || R.o };
      case "zielen": case "zielen_rund": return { hoch: R.o, runter: R.u, weniger: R.l, mehr: R.r, feuer: x };
      case "lr_schub": return { links: R.l, rechts: R.r, schub: x || R.o || r2 };
      case "dreh_schub_feuer": return { links: R.l, rechts: R.r, schub: R.o || r2, feuer: x };
      case "schub": return { schub: x || R.o || r2 };
      case "flipper": return { links: R.l || knopf(g, 4) || knopf(g, 6), rechts: R.r || knopf(g, 5) || r2 };
      case "lr": return { links: R.l, rechts: R.r };
      case "lr_feuer": return { links: R.l, rechts: R.r, feuer: x || r2 || knopf(g, 5) };   // 01.12.2026 Sternen-Abwehr: X/R1/R2 = Feuer
      default: return { drall_l: knopf(g, 4), drall_r: knopf(g, 5) };   // Tipp-Spiele (Bowling: L1/R1 = Kurve)
    }
  }
  function setzen(d) {
    Object.keys(d).forEach(function (n) { var an = !!d[n]; if (an !== !!gedrueckt[n]) { gedrueckt[n] = an; window.HG.taste(n, an); } });
  }
  function allesLos() {
    Object.keys(gedrueckt).forEach(function (n) { if (gedrueckt[n] && window.HG) { window.HG.taste(n, false); } });
    gedrueckt = {};
  }
  function zeigerZeigen(an) {
    if (!an) { if (zeigerEl) { zeigerEl.style.display = "none"; } return; }
    if (!zeigerEl && lein && lein.parentElement) {
      zeigerEl = document.createElement("div"); zeigerEl.className = "pad-zeiger";
      zeigerEl.style.cssText = "position:absolute;z-index:21;width:56px;height:56px;margin:-28px 0 0 -28px;border-radius:50%;" +
        "border:4px solid rgba(255,255,255,.9);box-shadow:0 0 0 3px rgba(0,0,0,.35),0 0 18px rgba(255,255,255,.5);pointer-events:none;";
      lein.parentElement.appendChild(zeigerEl);
    }
    if (zeigerEl) { zeigerEl.style.display = "block"; zeigerEl.style.left = (zx * 100) + "%"; zeigerEl.style.top = (zy * 100) + "%"; }
  }
  function takt(t) {
    if (lein && !document.body.contains(lein)) { window.PAD.stopp(); return; }   // Gate 2: Seite weg → aufhören
    rafId = requestAnimationFrame(takt);
    var dt = zuletzt ? Math.min(0.1, (t - zuletzt) / 1000) : 0; zuletzt = t;
    var g = pad();
    if (!g || !window.HG || typeof window.HG.zeiger !== "function") { allesLos(); zeigerZeigen(false); xAlt = false; return; }   // abgezogen / noch keine Taste gedrückt
    setzen(soll(g, art));
    if (art) { return; }
    // Tipp-Spiele: Stick/Steuerkreuz bewegt einen Zeiger-Kringel, ✕ tippt dort an
    var std = g.mapping === "standard", R = richtung(g);
    var sx = achse(g, 0) || (std ? achse(g, 2) : 0) || (R.l ? -1 : R.r ? 1 : 0), sy = achse(g, 1) || (std ? achse(g, 3) : 0) || (R.o ? -1 : R.u ? 1 : 0);
    if (sx || sy) { zx = Math.max(0, Math.min(1, zx + sx * 0.6 * dt)); zy = Math.max(0, Math.min(1, zy + sy * 0.6 * dt)); window.HG.zeiger(zx, zy); }
    zeigerZeigen(true);
    var x = knopf(g, 0);
    if (x && !xAlt) { window.HG.zeiger(zx, zy); window.HG.antippen(); }
    xAlt = x;
  }
  window.PAD = {
    start: function (paket, leinwand) {
      window.PAD.stopp();
      art = window.HG && window.HG.tastenArt ? window.HG.tastenArt(paket) : null; lein = leinwand || null;
      zx = 0.5; zy = 0.75; xAlt = true; zuletzt = 0;   // xAlt = true: ein schon gedrücktes ✕ zählt erst nach dem Loslassen
      rafId = requestAnimationFrame(takt);
    },
    stopp: function () {
      if (rafId) { cancelAnimationFrame(rafId); } rafId = 0;
      allesLos(); if (zeigerEl) { zeigerEl.remove(); zeigerEl = null; }
    },
    gut: function (paket) {   // 01.12.2026: Spiele, die sich mit dem Controller richtig steuern lassen (andere Farbe im Menü)
      return !!(window.HG && window.HG.tastenArt && window.HG.tastenArt(paket)) || paket === "spiel_bowling";
    },
    _soll: soll, _richtung: richtung   // nur für Prüfungen
  };
})();

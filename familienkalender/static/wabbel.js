/* 24.11.2026 (Wunsch von Max: „viel Quatsch, mit rotierenden Animationen“): Knet-Wesen – eigene, wabbelige Figuren
   (nicht von einer Serie übernommen), die sich verwandeln, rollen, drehen und gemeinsam Unsinn treiben.
   Gezeichnet per Code (Canvas), ca. 20 Bilder/s (sparsam 14), Pause wenn unsichtbar / Schoner / Nacht – wie die Stickis.
   Einbau: <span class="sticki-ecke"><canvas class="wabbel-welt" data-farben='["#7c5cff","#ff8fab","#4cc9f0"]'></canvas></span> */
(function () {
  if (window.__wabbel) { return; }
  window.__wabbel = true;
  var TAU = Math.PI * 2;
  function zufall(a, b) { return a + Math.random() * (b - a); }
  function wahl(l) { return l[Math.floor(Math.random() * l.length)]; }
  function klemm(v, a, b) { return Math.max(a, Math.min(b, v)); }

  // ---- Formen als Radius je Winkel (1 = Grundgröße); Verwandeln = zwischen zwei Formen überblenden
  var FORMEN = {
    knet: function (a, t) { return 1 + 0.07 * Math.sin(3 * a + t * 3) + 0.04 * Math.sin(5 * a - t * 2); },
    kugel: function () { return 1; },
    stern: function (a) { return 0.72 + 0.42 * Math.pow(Math.abs(Math.cos(2.5 * a)), 3); },
    wuerfel: function (a) { return 0.9 / Math.max(Math.abs(Math.cos(a)), Math.abs(Math.sin(a))); },
    herz: function (a) { var b = a + Math.PI / 2, s = Math.sin(b); return 0.55 + 0.5 * Math.abs(Math.sin(b / 2 + Math.PI / 4)) + 0.12 * s; },
    blume: function (a) { return 0.85 + 0.25 * Math.cos(6 * a); }
  };
  var VERWANDLUNG = ["stern", "wuerfel", "herz", "blume", "kugel"];

  function Welt(lein) {
    this.lein = lein; this.c = lein.getContext("2d"); this.zelle = lein.parentElement;
    this.w = []; this.blasen = []; this.funken = []; this.szene = null; this.naechsteSzene = zufall(5, 9);
    var farben = []; try { farben = JSON.parse(lein.dataset.farben || "[]"); } catch (e) {}
    if (!farben.length) { farben = ["#7c5cff", "#ff8fab", "#4cc9f0"]; }
    this.messen();
    var s = this; farben.forEach(function (f, i) { s.w.push(new Wesen(s, f, i, farben.length)); });
  }
  Welt.prototype.messen = function () {
    var r = this.zelle.getBoundingClientRect(), dpr = Math.min(window.devicePixelRatio || 1, 1.5);
    this.b = Math.max(80, r.width); this.h = Math.max(40, r.height);
    this.lein.width = Math.round(this.b * dpr); this.lein.height = Math.round(this.h * dpr);
    this.c.setTransform(dpr, 0, 0, dpr, 0, 0);
    this.R = Math.max(7, Math.min(16, this.h * 0.17));   // Grundgröße eines Wesens
    this.boden = this.h - 2;
  };
  Welt.prototype.blase = function (x, y, t, d) { this.blasen.push({ x: x, y: y, t: t, a: 0, bis: d || 1.3 }); };
  Welt.prototype.funke = function (x, y, z, n) { for (var i = 0; i < (n || 6); i++) { this.funken.push({ x: x, y: y, vx: zufall(-50, 50), vy: zufall(-80, -20), a: 0, bis: zufall(.5, .9), z: z || "✨" }); } };

  // ---- ein Wesen
  var AKTIONEN = { huepfen: 5, salto: 4, rollen: 4, kreisel: 3, verwandeln: 5, strecken: 3, pfuetze: 2, wackeln: 3, gucken: 2 };
  function Wesen(welt, farbe, i, n) {
    this.welt = welt; this.f = farbe; this.nr = i;
    this.x = welt.b * (0.2 + 0.6 * i / Math.max(1, n - 1)); this.y = welt.boden; this.vx = 0; this.vy = 0;
    this.boden = true; this.dreh = 0; this.sx = 1; this.sy = 1; this.form = "knet"; this.ziel = "knet"; this.mix = 1;
    this.blick = i % 2 ? -1 : 1; this.groesse = 1; this.zuletzt = []; this.start("gucken", 1);
  }
  Wesen.prototype.start = function (a, dauer) {
    this.a = a; this.t = 0; this.dauer = dauer || zufall(1.5, 3); this.d = {};
    this.zuletzt.unshift(a); this.zuletzt = this.zuletzt.slice(0, 4);
    var R = this.welt.R;
    if (a === "huepfen") { this.springen(zufall(-30, 30), -R * zufall(14, 20)); this.dauer = 5; }
    if (a === "salto") { this.springen(this.blick * R * 3, -R * 22); this.d.dreh = this.blick * TAU * (Math.random() < .3 ? 2 : 1); this.dauer = 5; }
    if (a === "rollen") { this.verwandle("kugel"); this.vx = this.blick * R * 5; this.dauer = zufall(1.5, 2.5); }
    if (a === "kreisel") { this.dauer = zufall(1.5, 2.5); }
    if (a === "verwandeln") { this.verwandle(wahl(VERWANDLUNG)); this.dauer = zufall(2, 3); this.welt.funke(this.x, this.y - R, "✨", 5); }
    if (a === "strecken") { this.dauer = 1.6; }
    if (a === "pfuetze") { this.dauer = 2.2; }
  };
  Wesen.prototype.springen = function (vx, vy) { this.vx = vx; this.vy = vy; this.boden = false; };
  Wesen.prototype.verwandle = function (f) { if (f !== this.ziel) { this.form = this.ziel; this.ziel = f; this.mix = 0; } };
  Wesen.prototype.waehlen = function () {
    var s = this, liste = [], summe = 0;
    Object.keys(AKTIONEN).forEach(function (k) { var g = AKTIONEN[k]; var n = s.zuletzt.indexOf(k); if (n >= 0) { g *= (n + 1) / 6; } liste.push([k, g]); summe += g; });
    var r = Math.random() * summe;
    for (var i = 0; i < liste.length; i++) { r -= liste[i][1]; if (r <= 0) { return this.start(liste[i][0]); } }
    this.start("gucken");
  };
  Wesen.prototype.schritt = function (dt) {
    var W = this.welt, R = W.R * this.groesse, g = R * 55;
    this.t += dt; this.mix = Math.min(1, this.mix + dt * 2.5);
    if (!this.boden) {
      this.vy += g * dt; this.x += this.vx * dt; this.y += this.vy * dt;
      if (this.d.dreh) { this.dreh += this.d.dreh * dt * 1.6; }
      if (this.y >= W.boden) { this.y = W.boden; this.boden = true; this.vy = 0; this.vx *= 0.3; this.sy = 0.6; this.sx = 1.35;   // Plumps: quetschen
        if (this.d.dreh) { this.dreh = 0; this.d.dreh = 0; } if (this.a === "huepfen" || this.a === "salto") { this.t = this.dauer; } }
    } else { this.x += this.vx * dt; this.vx *= this.a === "rollen" ? 0.995 : 0.85; }
    // Quetschen erholt sich (federnd)
    this.sx += (1 - this.sx) * Math.min(1, dt * 9); this.sy += (1 - this.sy) * Math.min(1, dt * 9);
    var a = this.a, t = this.t;
    if (a === "rollen") { this.dreh += this.vx / R * dt; }
    if (a === "kreisel") { this.dreh += dt * 22; this.sy = 0.8 + 0.1 * Math.sin(t * 30); if (t > this.dauer - .05) { this.dreh = 0; W.blase(this.x, this.y - R * 2.4, wahl(["Schwindelig!", "@_@", "Wuiii!"])); } }
    if (a === "strecken") { var q = t < 1.1 ? t / 1.1 : 0; this.sy = 1 + q * 1.6; this.sx = 1 - q * 0.4; if (t >= 1.1 && !this.d.boing) { this.d.boing = true; W.blase(this.x, this.y - R * 2.5, "Boing!"); this.sy = 0.5; this.sx = 1.5; } }
    if (a === "pfuetze") { if (t < 1.4) { this.sy = Math.max(0.15, 1 - t); this.sx = 1 + t * 0.8; } else if (!this.d.buh) { this.d.buh = true; this.springen(0, -R * 16); this.sy = 1.6; this.sx = 0.7; W.blase(this.x, this.y - R * 2.6, "Buh!"); } }
    if (a === "wackeln") { this.sx = 1 + 0.15 * Math.sin(t * 18); this.sy = 1 - 0.15 * Math.sin(t * 18); this.dreh = 0.25 * Math.sin(t * 9); if (Math.random() < dt * 2) { W.funke(this.x, this.y - R * 2, "♪", 1); } }
    if (a === "gucken") { this.dreh *= 0.9; if (Math.random() < dt * 0.6) { this.blick *= -1; } }
    if (a === "verwandeln" && t > this.dauer - .3) { this.verwandle("knet"); }
    if (a === "rollen" && t > this.dauer - .2) { this.verwandle("knet"); this.dreh = 0; }
    // Ränder: abprallen
    if (this.x < R * 1.2) { this.x = R * 1.2; this.vx = Math.abs(this.vx); this.blick = 1; }
    if (this.x > W.b - R * 1.2) { this.x = W.b - R * 1.2; this.vx = -Math.abs(this.vx); this.blick = -1; }
    if (!this.szene && this.t >= this.dauer && this.boden) { this.dreh = 0; this.waehlen(); }
    if (!this.szene && this.t > 9) { this.boden = true; this.y = W.boden; this.dreh = 0; this.waehlen(); }   // Notbremse
    if (!isFinite(this.x) || !isFinite(this.y)) { this.x = W.b / 2; this.y = W.boden; this.boden = true; this.vx = this.vy = 0; }
  };
  Wesen.prototype.zeichnen = function (c, t) {
    var W = this.welt, R = W.R * this.groesse, alt = FORMEN[this.form] || FORMEN.knet, neu = FORMEN[this.ziel] || FORMEN.knet, m = this.mix;
    c.save();
    c.translate(this.x, this.y - R * this.sy);
    c.rotate(this.dreh); c.scale(this.sx, this.sy);
    c.beginPath();
    for (var i = 0; i <= 36; i++) {
      var a = i / 36 * TAU, r = R * ((1 - m) * alt(a, t) + m * neu(a, t));
      var x = Math.cos(a) * r, y = Math.sin(a) * r * (this.ziel === "knet" ? 1.05 : 1);
      if (i) { c.lineTo(x, y); } else { c.moveTo(x, y); }
    }
    c.closePath(); c.fillStyle = this.f; c.fill();
    c.fillStyle = "rgba(255,255,255,.35)"; c.beginPath(); c.ellipse(-R * .35, -R * .45, R * .28, R * .16, -0.5, 0, TAU); c.fill();   // Glanz
    // Kulleraugen (drehen mit) und Mund
    var bl = this.blick * R * .08;
    [-1, 1].forEach(function (s) {
      c.fillStyle = "#fff"; c.beginPath(); c.arc(s * R * .32, -R * .15, R * .22, 0, TAU); c.fill();
      c.fillStyle = "#222"; c.beginPath(); c.arc(s * R * .32 + bl, -R * .12, R * .1, 0, TAU); c.fill();
    });
    c.strokeStyle = "#222"; c.lineWidth = Math.max(1, R * .08); c.beginPath();
    if (this.a === "pfuetze" || this.a === "kreisel") { c.arc(0, R * .3, R * .14, 0, TAU); } else { c.arc(0, R * .18, R * .28, 0.15 * Math.PI, 0.85 * Math.PI); }
    c.stroke();
    c.restore();
  };

  // ---- Szenen für mehrere: Turm, Trampolin, Verschmelzen, Tanz
  var SZENEN = ["turm", "trampolin", "verschmelzen", "tanz"];
  Welt.prototype.regie = function (dt) {
    var W = this, R = this.R;
    if (this.w.length < 2) { return; }
    if (!this.szene) {
      this.naechsteSzene -= dt;
      if (this.naechsteSzene > 0 || this.w.some(function (x) { return !x.boden; })) { return; }
      this.szene = { name: wahl(SZENEN.filter(function (s) { return s !== W.letzteSzene; })), t: 0, phase: 0 };
      this.letzteSzene = this.szene.name;
      this.w.forEach(function (x) { x.szene = true; x.vx = 0; x.dreh = 0; x.verwandle("knet"); x.a = "szene"; });
    }
    var S = this.szene, L = this.w, mx = this.b / 2;
    S.t += dt;
    function hin(x, zx) { var d = zx - x.x; x.blick = d > 0 ? 1 : -1; x.x += klemm(d, -R * 4 * dt, R * 4 * dt); return Math.abs(d) < 2; }
    function ende() { L.forEach(function (x) { x.szene = false; x.groesse = 1; x.boden = true; x.y = W.boden; x.dreh = 0; x.waehlen(); }); W.szene = null; W.naechsteSzene = zufall(6, 12); }
    if (S.t > 14) { ende(); return; }   // Notbremse
    if (S.name === "turm") {   // alle stapeln sich, der Turm wackelt und kippt um
      if (S.phase === 0) { var fertig = true; L.forEach(function (x) { fertig = hin(x, mx) && fertig; }); if (fertig) { S.phase = 1; S.t = 0; } }
      if (S.phase >= 1) {
        L.forEach(function (x, i) { x.boden = true; x.y = W.boden - i * R * 1.7; x.x = mx + Math.sin(S.t * 3 + i) * (S.phase === 1 ? i * R * .2 * Math.min(1, S.t) : 0); x.dreh = Math.sin(S.t * 3) * 0.12 * i; });
        if (S.phase === 1 && S.t > 2.2) { W.blase(mx, W.boden - L.length * R * 1.8, wahl(["Wackel!", "Hilfeee!", "Uiii!"])); S.phase = 2; S.t = 0; }
        if (S.phase === 2) { L.forEach(function (x, i) { if (i) { x.boden = false; x.vx = (i % 2 ? 1 : -1) * R * 5; x.vy = -R * 6; x.d.dreh = (i % 2 ? 1 : -1) * TAU; } }); S.phase = 3; S.t = 0; }
        if (S.phase === 3) { L.forEach(function (x) { if (!x.boden) { x.vy += R * 55 * dt; x.x += x.vx * dt; x.y += x.vy * dt; x.dreh += (x.d.dreh || 0) * dt * 1.5; if (x.y >= W.boden) { x.y = W.boden; x.boden = true; x.sy = .6; x.sx = 1.4; } } });
          if (S.t > 1.6) { W.funke(mx, W.boden - R, "⭐", 6); ende(); } }
      }
    } else if (S.name === "trampolin") {   // einer wird flach wie ein Trampolin, der andere springt mit Saltos
      var A = L[0], B = L[1];
      if (S.phase === 0) { var a1 = hin(A, mx), b1 = hin(B, mx - R * 4); if (a1 && b1) { S.phase = 1; S.t = 0; } }
      if (S.phase === 1) { A.sy = 0.35; A.sx = 1.9; if (S.t > .4) { B.boden = false; B.vx = R * 4 / 0.5; B.vy = -R * 10; S.phase = 2; S.t = 0; S.n = 0; } }
      if (S.phase === 2) {
        A.sy = 0.35; A.sx = 1.9;
        B.vy += R * 55 * dt; B.x += B.vx * dt; B.y += B.vy * dt; B.dreh += TAU * dt * 2;
        if (B.vy > 0 && B.y >= W.boden - R * .7 && Math.abs(B.x - A.x) < R * 2) {   // auf dem Trampolin: hoch!
          B.y = W.boden - R * .7; B.vx = 0; B.vy = -R * zufall(22, 28); S.n++; A.sy = 0.15; W.blase(B.x, B.y - R * 2, wahl(["Juhuu!", "Höher!", "Wuiii!"]), .9);
          if (S.n > 3) { B.vx = R * 5; }
        }
        if (B.y >= W.boden) { B.y = W.boden; B.boden = true; B.dreh = 0; ende(); }
      }
    } else if (S.name === "verschmelzen") {   // zwei werden zu einem Riesen-Wabbel – und ploppen wieder auseinander
      var P = L[0], Q = L[1];
      if (S.phase === 0) { var p1 = hin(P, mx - R * .6), q1 = hin(Q, mx + R * .6); if (p1 && q1) { S.phase = 1; S.t = 0; } }
      if (S.phase === 1) { var k = Math.min(1, S.t / .8); P.groesse = 1 + k * .55; P.x = mx; Q.groesse = Math.max(.05, 1 - k); Q.x = mx; if (k >= 1) { W.blase(mx, W.boden - R * 3.6, "RIESIG!"); S.phase = 2; S.t = 0; } }
      if (S.phase === 2) { P.sx = 1 + .12 * Math.sin(S.t * 10); P.sy = 1 - .12 * Math.sin(S.t * 10); if (S.t > 1.8) { S.phase = 3; S.t = 0; W.funke(mx, W.boden - R * 2, "✨", 8); W.blase(mx, W.boden - R * 3.6, "Plopp!"); } }
      if (S.phase === 3) { P.groesse = 1; Q.groesse = 1; Q.boden = false; Q.vx = R * 6; Q.vy = -R * 12; P.boden = false; P.vx = -R * 6; P.vy = -R * 12; S.phase = 4; S.t = 0; }
      if (S.phase === 4) { [P, Q].forEach(function (x) { if (!x.boden) { x.vy += R * 55 * dt; x.x += x.vx * dt; x.y += x.vy * dt; x.dreh += x.vx / R * dt; if (x.y >= W.boden) { x.y = W.boden; x.boden = true; x.dreh = 0; } } }); if (S.t > 1.4) { ende(); } }
    } else if (S.name === "tanz") {   // alle tanzen im Takt und drehen sich nacheinander
      L.forEach(function (x, i) { x.boden = true; x.y = W.boden - Math.abs(Math.sin(S.t * 6 + i)) * R * .9; x.sx = 1 + .12 * Math.sin(S.t * 12 + i); x.sy = 1 - .12 * Math.sin(S.t * 12 + i);
        var welle = (S.t * 1.2 - i * .5) % 3; x.dreh = welle > 0 && welle < 1 ? welle * TAU : 0; });
      if (Math.random() < dt * 3) { W.funke(wahl(L).x, W.boden - R * 2.2, "♪", 1); }
      if (S.t > 6) { ende(); }
    }
  };

  Welt.prototype.schritt = function (dt) {
    var W = this, c = this.c, t = performance.now() / 1000;
    this.regie(dt);
    this.w.forEach(function (x) { if (!x.szene) { x.schritt(dt); } else { x.t += dt; x.mix = Math.min(1, x.mix + dt * 2.5); x.sx += (1 - x.sx) * Math.min(1, dt * 6); x.sy += (1 - x.sy) * Math.min(1, dt * 6); } });
    this.funken = this.funken.filter(function (f) { f.a += dt; f.x += f.vx * dt; f.y += f.vy * dt; f.vy += 90 * dt; return f.a < f.bis; });
    this.blasen = this.blasen.filter(function (b) { b.a += dt; b.y -= 6 * dt; return b.a < b.bis; });
    c.clearRect(0, 0, this.b, this.h);
    this.w.forEach(function (x) { x.zeichnen(c, t); });
    var R = this.R;
    this.funken.forEach(function (f) { c.globalAlpha = 1 - f.a / f.bis; c.font = Math.round(R * .9) + "px sans-serif"; c.fillText(f.z, f.x, f.y); c.globalAlpha = 1; });
    this.blasen.forEach(function (b) {
      c.globalAlpha = Math.min(1, (b.bis - b.a) * 3); c.font = "bold " + Math.round(R * .8) + "px system-ui, sans-serif";
      var tw = c.measureText(b.t).width, x = klemm(b.x, tw / 2 + 4, W.b - tw / 2 - 4), y = Math.max(R, b.y);
      c.fillStyle = "rgba(255,255,255,.92)"; c.beginPath(); if (c.roundRect) { c.roundRect(x - tw / 2 - 4, y - R * .85, tw + 8, R * 1.15, 6); } else { c.rect(x - tw / 2 - 4, y - R * .85, tw + 8, R * 1.15); } c.fill();
      c.fillStyle = "#222"; c.textAlign = "center"; c.fillText(b.t, x, y); c.textAlign = "start"; c.globalAlpha = 1;
    });
  };

  // ---- Schleife (sparsam), wie bei den Stickis
  var welten = [], letzt = 0;
  function ruht() { var h = document.documentElement; return document.hidden || h.classList.contains("schoner-an") || h.classList.contains("nacht-an") || h.classList.contains("still-jetzt"); }   // 03.12.: ❄️ Ganz ruhig
  function finden() {
    document.querySelectorAll("canvas.wabbel-welt").forEach(function (l) {
      if (l.__welt || !l.parentElement) { return; }
      l.__welt = new Welt(l); welten.push(l.__welt);
      if (window.ResizeObserver) { new ResizeObserver(function () { l.__welt.messen(); }).observe(l.parentElement); }
    });
    welten = welten.filter(function (w) { return document.contains(w.lein); });
  }
  function bild(jetzt) {
    requestAnimationFrame(bild);
    var takt = document.documentElement.classList.contains("kiosk-sparsam") ? 1000 / 14 : 1000 / 20;
    if (jetzt - letzt < takt || ruht()) { return; }
    var dt = Math.min(.1, (jetzt - letzt) / 1000 || .05); letzt = jetzt;
    welten.forEach(function (w) { if (w.lein.offsetParent) { try { w.schritt(dt); } catch (e) { w.szene = null; w.w.forEach(function (x) { x.szene = false; x.groesse = 1; x.y = w.boden; x.boden = true; x.start("gucken"); }); } } });
  }
  function los() { finden(); setInterval(finden, 3000); requestAnimationFrame(bild); }
  if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", los); } else { los(); }
  window.WabbelWelt = Welt;   // für Prüfseiten
})();

/* 23.11.2026 (Papas Wunsch): „Lebende Stickis“ – Strichmännchen, die per Code (Striche + Kreise im Canvas) gezeichnet
   werden, statt einer festen GIF-/CSS-Schleife. Jeder Sticki hat einen eigenen Zustand und wechselt zufällig (kürzlich
   Gemachtes wird seltener), ein „Regisseur“ startet Szenen zu zweit (Kissenschlacht, Fernseh-Streit, Fangen, High-Five …).
   Physik light: Schwerkraft, Sprünge, Landen auf Terminen (Plattformen), Abprallen an den Kachelrändern.
   Leistung: nur ~20 Bilder/s (sparsam 14), kleine Leinwand; Pause, wenn unsichtbar, im Schoner oder unter der Nacht-Uhr.
   Einbau: <canvas class="sticki-welt" data-farben='["#ff6b6b","#4dabf7"]'> in einer Kachel (position: relative). */
(function () {
  if (window.__stickis) { return; }
  window.__stickis = true;
  var TAU = Math.PI * 2;
  function zufall(a, b) { return a + Math.random() * (b - a); }
  function wahl(l) { return l[Math.floor(Math.random() * l.length)]; }

  // ------------------------------------------------------------------ Welt je Leinwand
  function G(H) { return 900 * H / 22; }   // Schwerkraft passend zur Figurengröße
  function wurf(w, von, zx, zy, T, art, ziel, extra) {   // Wurfbahn, die nach T Sekunden bei (zx, zy) ankommt
    var g = G(w.H), d = { art: art, x: von.x, y: von.y - w.H * .8, a: 0, bis: T + 1.5, ziel: ziel };
    d.vx = (zx - d.x) / T; d.vy = (zy - d.y - .5 * g * T * T) / T;
    if (extra) { for (var k in extra) { d[k] = extra[k]; } }
    w.dinge.push(d); return d;
  }
  function Welt(lein) {
    this.lein = lein; this.c = lein.getContext("2d"); this.zelle = lein.parentElement;
    this.st = []; this.dinge = []; this.blasen = []; this.funken = [];
    this.plattf = []; this.platZeit = 0; this.szene = null; this.naechsteSzene = zufall(4, 8);
    var farben = []; try { farben = JSON.parse(lein.dataset.farben || "[]"); } catch (e) {}
    if (!farben.length) { farben = ["#ff6b6b", "#4dabf7"]; }
    this.messen();
    var self = this;
    farben.forEach(function (f, i) { self.st.push(new Sticki(self, f, i)); });
  }
  Welt.prototype.messen = function () {
    var r = this.zelle.getBoundingClientRect(), dpr = Math.min(window.devicePixelRatio || 1, 1.5);
    this.w = Math.max(60, r.width); this.h = Math.max(40, r.height);
    this.lein.width = Math.round(this.w * dpr); this.lein.height = Math.round(this.h * dpr);
    this.c.setTransform(dpr, 0, 0, dpr, 0, 0);
    this.H = Math.max(14, Math.min(30, this.h * (this.lein.closest(".sticki-ecke") ? 0.36 : 0.24)));   // Größe eines Stickis (Ecke: größer)
    this.boden = this.h - 3;
  };
  Welt.prototype.plattformen = function () {   // Oberkanten der Termine/Buchstaben in der Kachel = Plattformen
    var zr = this.zelle.getBoundingClientRect(), l = [];
    this.zelle.querySelectorAll(".sk-e, .sk-klein-info, .mitnehmen, .mn-ding").forEach(function (el) {
      if (el.closest(".sticki-welt")) { return; }
      var r = el.getBoundingClientRect();
      if (r.width < 24 || r.height < 6) { return; }
      var y = r.top - zr.top;
      if (y < 8) { return; }
      l.push({ x1: r.left - zr.left + 2, x2: r.right - zr.left - 2, y: y });
    });
    this.plattf = l;
  };
  Welt.prototype.anderer = function (s) { return this.st.find(function (x) { return x !== s; }); };
  Welt.prototype.blase = function (x, y, text, dauer) { this.blasen.push({ x: x, y: y, t: text, bis: dauer || 1.4, a: 0 }); };
  Welt.prototype.funke = function (x, y, art, n) {
    for (var i = 0; i < (n || 6); i++) { this.funken.push({ x: x, y: y, vx: zufall(-60, 60), vy: zufall(-90, -20), a: 0, bis: zufall(.4, .8), art: art || "stern" }); }
  };

  // ------------------------------------------------------------------ Sticki
  var AKTIONEN = {   // solo-Quatsch: Gewicht, Dauer
    laufen: [5, 2, 5], rennen: [3, 1.5, 3], stehen: [3, 1, 2.5], kratzen: [2, 1.2, 2], winken: [2, 1.2, 2],
    springen: [4, 0, 0], plattform: [5, 0, 0], klettern: [3, 0, 0], rad: [3, 0, 0], handstand: [2, 2, 3.5],
    tanzen: [3, 2.5, 4.5], jonglieren: [2, 3, 5], gitarre: [2, 3, 5], ballon: [2, 0, 0], banane: [2, 0, 0],
    flieger: [2, 0, 0], liegestuetz: [2, 2.5, 4], schlafen: [2, 4, 7], purzel: [2, 0, 0], kopfstand: [1, 2, 3],
    skaten: [2, 2.5, 4], niesen: [2, 0, 0], yoga: [1, 2.5, 4], hampel: [2, 2, 3.5],
    // 24.11.2026 (Wunsch „mehr Abwechslung“)
    pupsen: [2, 0, 0], seifen: [2, 0, 0], angeln: [2, 0, 0], regen: [2, 0, 0], zaubern: [2, 0, 0], eis: [2, 0, 0]
  };
  function Sticki(welt, farbe, i) {
    this.w = welt; this.f = farbe; this.nr = i;
    this.x = welt.w * (i ? 0.7 : 0.3); this.y = welt.boden; this.vx = 0; this.vy = 0; this.blick = i ? -1 : 1;
    this.boden = true; this.rot = 0; this.a = null; this.t = 0; this.zuletzt = [];
    this.start("stehen", 1);
  }
  Sticki.prototype.start = function (name, dauer, daten) {
    this.a = name; this.t = 0; this.dauer = dauer || 2; this.d = daten || {}; this.rot = 0;
    this.zuletzt.unshift(name); this.zuletzt = this.zuletzt.slice(0, 5);
    var w = this.w, H = w.H, s = this;
    switch (name) {   // Startwerte
      case "springen": this.sprung(zufall(-80, 80), -zufall(160, 230) * H / 22); this.dauer = 9; break;
      case "plattform": {
        var p = w.plattf.filter(function (q) { return q.y < s.y - 6 && q.y > s.y - H * 4.5; });
        if (!p.length) { return this.start("springen"); }
        var z = wahl(p), zx = zufall(z.x1 + 4, z.x2 - 4), dy = s.y - z.y, g = G(H), vy = -Math.sqrt(2 * g * (dy + H * .8));
        var zeit = (-vy + Math.sqrt(vy * vy - 2 * g * dy)) / g;
        this.sprung((zx - s.x) / zeit, vy); this.blick = zx > s.x ? 1 : -1; this.dauer = 9; break;
      }
      case "klettern": this.d.seite = Math.random() < .5 ? 0 : 1; this.dauer = 12; break;
      case "rad": this.vx = this.blick * H * 2.2; this.dauer = 1.6; break;
      case "purzel": this.vx = this.blick * H * 1.6; this.dauer = 1.2; break;
      case "ballon": this.d.hoch = 0; this.dauer = zufall(3, 5); break;
      case "banane": this.d.x = this.x + this.blick * H * 1.4; this.dauer = 4.2; break;
      case "flieger": this.dauer = 1; w.dinge.push({ art: "flieger", x: this.x, y: this.y - H * .7, vx: this.blick * zufall(50, 90), vy: -20, a: 0, bis: 4, von: this }); break;
      case "niesen": this.dauer = 2; break;
      case "pupsen": this.dauer = 2; break;
      case "seifen": this.dauer = 3.5; break;
      case "angeln": this.dauer = 4.5; break;
      case "regen": this.dauer = 4; break;
      case "zaubern": this.dauer = 3; break;
      case "eis": this.dauer = 3.6; break;
      case "skaten": this.vx = this.blick * H * 2.5; break;
      case "laufen": this.vx = this.blick * H * 1.3; break;
      case "rennen": this.vx = this.blick * H * 3; break;
    }
  };
  Sticki.prototype.sprung = function (vx, vy) { this.vx = vx; this.vy = vy; this.boden = false; };
  Sticki.prototype.waehlen = function () {
    var s = this, liste = [];
    Object.keys(AKTIONEN).forEach(function (k) {
      var g = AKTIONEN[k][0];
      var n = s.zuletzt.indexOf(k); if (n >= 0) { g *= (n + 1) / 7; }   // kürzlich Gemachtes seltener
      if (k === "schlafen" && s.w.szene) { g *= .3; }
      liste.push([k, g]);
    });
    var summe = liste.reduce(function (a, b) { return a + b[1]; }, 0), r = Math.random() * summe;
    for (var i = 0; i < liste.length; i++) { r -= liste[i][1]; if (r <= 0) { var k = liste[i][0], a = AKTIONEN[k]; return this.start(k, zufall(a[1], a[2]) || 2); } }
    this.start("stehen", 1.5);
  };
  Sticki.prototype.schritt = function (dt) {
    var w = this.w, H = w.H;
    this.t += dt;
    // Physik
    if (!this.boden && this.a !== "klettern" && !(this.a === "ballon" && this.t < this.dauer)) {
      this.vy += G(H) * dt;
      var alt = this.y; this.y += this.vy * dt; this.x += this.vx * dt;
      if (this.vy > 0) {   // fallen: auf Plattform oder Boden landen
        var s = this, p = w.plattf.find(function (q) { return alt <= q.y && s.y >= q.y && s.x > q.x1 && s.x < q.x2; });
        if (p) { this.y = p.y; this.landen(); }
        else if (this.y >= w.boden) { this.y = w.boden; this.landen(); }
      }
    } else if (this.boden) {
      this.x += this.vx * dt;
      // von einer Plattform heruntergelaufen?
      if (this.y < w.boden - 1) {
        var s2 = this, steht = w.plattf.some(function (q) { return Math.abs(q.y - s2.y) < 2 && s2.x > q.x1 - 2 && s2.x < q.x2 + 2; });
        if (!steht) { this.boden = false; this.vy = 0; if (Math.random() < .5) { w.blase(this.x, this.y - H * 1.3, wahl(["Huch!", "Uiii", "😱"])); } }
      }
    }
    // Wände: abprallen
    var rand = H * .4;
    if (this.x < rand) { this.x = rand; this.vx = Math.abs(this.vx) * .8; this.blick = 1; if (this.a === "rennen" || this.a === "rad") { w.funke(this.x, this.y - H * .5, "stern", 3); } }
    if (this.x > w.w - rand) { this.x = w.w - rand; this.vx = -Math.abs(this.vx) * .8; this.blick = -1; }
    this.aktion(dt);
    if (this.t >= this.dauer && !this.d.szene) { this.vx = 0; this.waehlen(); }
    else if (this.t > 12 && !this.d.szene) { this.vx = 0; this.vy = 0; if (!this.boden && this.y >= w.boden - 1) { this.boden = true; } this.waehlen(); }   // Notbremse
    if (this.y > w.boden + 2 || !isFinite(this.x) || !isFinite(this.y)) { this.y = w.boden; this.x = Math.max(H, Math.min(w.w - H, this.x || w.w / 2)); this.boden = true; this.vy = 0; }
  };
  Sticki.prototype.landen = function () {
    this.boden = true; this.vy = 0;
    if (["springen", "plattform", "purzel"].indexOf(this.a) >= 0) { this.vx = 0; this.t = this.dauer; }
    if (this.a === "ballon") { this.t = this.dauer; }
  };
  Sticki.prototype.aktion = function (dt) {   // Verhalten je Zustand
    var w = this.w, H = w.H, a = this.a, t = this.t;
    if (a === "klettern") {
      var zx = this.d.seite ? w.w - H * .3 : H * .3;
      if (Math.abs(this.x - zx) > 2 && !this.d.oben) { this.boden = true; this.blick = zx > this.x ? 1 : -1; this.x += Math.sign(zx - this.x) * Math.min(Math.abs(zx - this.x), H * 2 * dt); this.d.lauf = true; return; }
      this.d.lauf = false; this.boden = false;
      if (!this.d.oben) { this.y -= H * 1.1 * dt; if (this.y < H * 1.4) { this.d.oben = true; this.d.ot = t; w.blase(this.x, this.y - H * 1.2, wahl(["Juhu!", "Gipfel!", "🏔", "Ich seh alles!"])); } }
      else if (t - this.d.ot > 1.2) { this.vx = (this.d.seite ? -1 : 1) * H * 1.5; this.vy = -H * 4; this.a = "springen"; this.dauer = 9; }
    }
    if (a === "ballon") {
      if (t < this.dauer) { this.boden = false; this.y -= H * .35 * dt; this.x += Math.sin(t * 2) * H * .3 * dt; }
      else if (!this.d.peng) { this.d.peng = true; w.funke(this.x, this.y - H * 1.6, "knall", 8); w.blase(this.x, this.y - H * 1.4, "PENG!"); this.vy = 0; }
    }
    if (a === "banane" && t > 1 && !this.d.rutsch) { this.d.rutsch = true; w.blase(this.x, this.y - H * 1.2, wahl(["Waaah!", "Huiii!", "Autsch!"])); }
    if (a === "niesen" && t > 1.2 && !this.d.hatschi) { this.d.hatschi = true; w.blase(this.x + this.blick * H, this.y - H, "HATSCHI!"); this.vx = -this.blick * H * 3; var s = this; setTimeout(function () { s.vx = 0; }, 300); }
    if (a === "schlafen" && Math.floor(t * 1.2) !== Math.floor((t - dt) * 1.2)) { w.blase(this.x + H * .4, this.y - H * .7, wahl(["z", "Zz", "Zzz"]), 1); }
    if (a === "pupsen" && t > .7 && !this.d.pff) { this.d.pff = true; w.funke(this.x - this.blick * H * .3, this.y - H * .4, "staub", 7); w.blase(this.x, this.y - H * 1.3, wahl(["Pffrt! 💨", "Upsi…", "War ich nicht!"])); this.sprung(this.blick * H * 1.5, -H * 5); }
    if (a === "seifen" && Math.random() < dt * 3) { w.dinge.push({ art: "seife", x: this.x + this.blick * H * .4, y: this.y - H * .8, vx: this.blick * zufall(8, 25), vy: -zufall(10, 22), a: 0, bis: zufall(1.5, 2.8), r: zufall(.07, .14) }); }
    if (a === "angeln" && t > 3.2 && !this.d.biss) { this.d.biss = true; w.blase(this.x, this.y - H * 1.3, wahl(["🐟 Fisch!", "👢 Ein Stiefel?!", "🧦 Socke…", "🐙 Huch!"])); wurf(w, { x: this.x + this.blick * H * 1.4, y: this.y }, this.x - this.blick * H * .5, this.y - H * .3, .8, "fisch"); }
    if (a === "regen" && t > 3 && !this.d.menno) { this.d.menno = true; w.blase(this.x, this.y - H * 1.9, wahl(["Menno! ☔", "Immer ich…", "Nass!"])); }
    if (a === "zaubern" && t > 1.6 && !this.d.tada) { this.d.tada = true; w.funke(this.x + this.blick * H * .5, this.y - H * .3, "stern", 10); w.blase(this.x, this.y - H * 1.3, wahl(["🐰 Ta-da!", "Simsalabim!", "🕊 Hokuspokus!"])); }
    if (a === "eis" && t > 2.2 && !this.d.platsch) { this.d.platsch = true; w.blase(this.x, this.y - H * 1.3, wahl(["NEIN! 🍦", "Mein Eis!!", "😭"])); w.dinge.push({ art: "kugel", x: this.x + this.blick * H * .35, y: this.y - H * .95, vx: 0, vy: 0, a: 0, bis: 2.5 }); }
    if (a === "gitarre" && Math.random() < dt * 2.5) { w.funke(this.x + this.blick * H * .3, this.y - H * .7, "note", 1); }
    if (a === "laufen" || a === "rennen" || a === "skaten") { if (Math.random() < dt * .25) { this.blick *= -1; this.vx = -this.vx; } }
  };

  // ------------------------------------------------------------------ Regisseur: Szenen zu zweit
  var SZENEN = ["kissen", "fernsehen", "fangen", "highfive", "ball", "tanzduell", "wettrennen", "huckepack", "rangeln",
                "tauziehen", "erschrecken", "zaubershow", "schneeball"];   // 24.11.: vier neue
  Welt.prototype.regie = function (dt) {
    if (this.st.length < 2) { return; }
    var A = this.st[0], B = this.st[1];
    if (Math.random() < .5) { var x = A; A = B; B = x; }
    if (!this.szene) {
      this.naechsteSzene -= dt;
      if (this.naechsteSzene > 0 || !A.boden || !B.boden) { return; }
      var n = wahl(SZENEN.filter(function (s) { return s !== (this.letzte || ""); }, this));
      this.letzte = n; this.szene = { name: n, t: 0, A: A, B: B, phase: 0 };
      A.d.szene = B.d.szene = true;
    }
    var S = this.szene, H = this.H, w = this;
    S.t += dt; S.gesamt = (S.gesamt || 0) + dt;
    function hin(s, zx, tempo) {   // 23.11.: Ziel immer innerhalb der Kachel (sonst prallte er ewig an der Wand ab)
      zx = Math.max(H * .6, Math.min(w.w - H * .6, zx));
      s.blick = zx > s.x ? 1 : -1; var d = zx - s.x; s.vx = Math.abs(d) > 3 ? s.blick * H * (tempo || 2) : 0; return Math.abs(d) <= 3;
    }
    function ende() { w.seil = null; [S.A, S.B].forEach(function (s) { s.d.szene = false; s.vx = 0; s.waehlen(); }); w.szene = null; w.naechsteSzene = zufall(6, 14); }
    A = S.A; B = S.B;
    if (S.gesamt > 15) { w.blase((A.x + B.x) / 2, A.y - H * 1.3, wahl(["Pause!", "Puh…", "Genug jetzt!"])); ende(); return; }   // Notbremse
    switch (S.name) {
      case "kissen":   // B schläft, A wirft Kissen, B wacht auf, Kissenschlacht
        if (S.phase === 0) { if (B.a !== "schlafen") { B.a = "schlafen"; B.t = 0; } B.vx = 0; A.a = "laufen"; if (S.t > 1.5 && hin(A, B.x + (A.x < B.x ? -H * 2.5 : H * 2.5))) { A.a = "stehen"; S.phase = 1; S.t = 0; w.blase(A.x, A.y - H * 1.3, wahl(["Hihi…", "Psst!", "😏"])); } }
        if (S.phase === 1 && S.t > .8) { A.a = "werfen"; A.t = 0; wurf(w, A, B.x, B.y - H * .7, .6, "kissen", B); S.phase = 2; S.t = 0; }
        if (S.phase === 2 && S.t > 1.4) { B.a = "wuetend"; B.t = 0; w.blase(B.x, B.y - H * 1.3, wahl(["HEY!!", "Na warte!", "😤"])); S.phase = 3; S.t = 0; }
        if (S.phase === 3 && S.t > 1) { if (Math.random() < dt * 2.5) { var s = Math.random() < .5 ? A : B, o = s === A ? B : A; s.a = "werfen"; s.t = 0; wurf(w, s, o.x, o.y - H * .7, .55, "kissen", o); } if (S.t > 5) { w.funke((A.x + B.x) / 2, A.y - H, "feder", 12); ende(); } }
        break;
      case "fernsehen":   // beide schauen fern, A schaltet um, Streit
        if (S.phase === 0) { var tx = w.w * .5; S.tv = S.tv || { x: tx, art: "tv" }; var ok1 = hin(A, tx - H * 1.6), ok2 = hin(B, tx + H * 1.6); A.a = ok1 ? "sitzen" : "laufen"; B.a = ok2 ? "sitzen" : "laufen"; if (ok1 && ok2) { A.blick = B.blick = 1; S.tvX = tx + H * 3.2; S.phase = 1; S.t = 0; } }
        if (S.phase === 1 && S.t > 2.5) { w.blase(A.x, A.y - H * 1.2, wahl(["*klick*", "Umschalten!", "📺⏭"])); S.kanal = 1; S.phase = 2; S.t = 0; }
        if (S.phase === 2 && S.t > .8) { w.blase(B.x, B.y - H * 1.3, wahl(["NEIN!", "Das wollt ich sehen!", "😡", "Gib her!"])); B.a = "wuetend"; S.phase = 3; S.t = 0; }
        if (S.phase === 3 && S.t > 1) { A.a = B.a = "kaempfen"; if (Math.random() < dt * 4) { w.funke((A.x + B.x) / 2, A.y - H * .8, "stern", 3); } if (S.t > 3) { ende(); } }
        break;
      case "fangen":
        B.a = "rennen"; B.vx = B.vx || Math.sign(B.x - A.x || 1) * H * 3; A.a = "rennen"; hin(A, B.x, 2.8);
        if (Math.random() < dt * .8) { w.blase(B.x, B.y - H * 1.2, wahl(["Fang mich!", "Hihi!", "😝", "Zu langsam!"])); }
        if (Math.abs(A.x - B.x) < H * .6 || S.t > 7) { w.blase(A.x, A.y - H * 1.3, "Hab dich!"); w.funke(B.x, B.y - H, "stern", 5); ende(); }
        break;
      case "highfive":
        if (S.phase === 0) { A.a = B.a = "laufen"; var mx = (A.x + B.x) / 2; if (hin(A, mx - H * .45) & hin(B, mx + H * .45)) { A.sprung(0, -H * 6); B.sprung(0, -H * 6); A.a = B.a = "highfive"; S.phase = 1; S.t = 0; } }
        if (S.phase === 1 && S.t > .3 && !S.klatsch) { S.klatsch = true; w.funke((A.x + B.x) / 2, A.y - H * 1.2, "stern", 10); w.blase((A.x + B.x) / 2, A.y - H * 1.7, "✋ KLATSCH!"); }
        if (S.phase === 1 && A.boden && B.boden && S.t > .8) { ende(); }
        break;
      case "ball":
        if (S.phase === 0) { A.a = B.a = "stehen"; hin(A, w.w * .2); hin(B, w.w * .8); A.a = A.vx ? "laufen" : "stehen"; B.a = B.vx ? "laufen" : "stehen"; if (!A.vx && !B.vx) { S.phase = 1; S.t = 0; S.n = 0; S.wer = A; } }
        if (S.phase === 1 && !S.ballDa && S.t > .5) { var v = S.wer, z = v === A ? B : A; v.a = "werfen"; v.t = 0; S.ballDa = true; S.t = 0; wurf(w, v, z.x, z.y - H * .8, 1.1, "ball", null, { fang: z, szene: S }); }
        if (S.n >= 6 || S.t > 14) { ende(); }
        break;
      case "tanzduell":
        A.a = B.a = "tanzen"; A.vx = B.vx = 0;
        if (Math.random() < dt * 1.5) { w.funke(wahl([A, B]).x, A.y - H, "note", 1); }
        if (S.t > 1.5 && !S.sieger && S.t > 5) { S.sieger = wahl([A, B]); w.blase(S.sieger.x, S.sieger.y - H * 1.3, wahl(["Gewonnen! 🏆", "Ich bin der King!", "💃"])); }
        if (S.t > 6.5) { ende(); }
        break;
      case "wettrennen":
        if (S.phase === 0) { w.blase(w.w / 2, H * 1.2, "3… 2… 1… LOS!", 1.5); A.x = Math.min(A.x, B.x); B.x = A.x + H; A.blick = B.blick = 1; S.phase = 1; S.t = 0; }
        if (S.phase === 1 && S.t > 1.4) { A.a = B.a = "rennen"; A.vx = H * zufall(2.6, 3.4); B.vx = H * zufall(2.6, 3.4); S.phase = 2; }
        if (S.phase === 2 && (A.x > w.w - H || B.x > w.w - H)) { var g = A.x > B.x ? A : B; w.blase(g.x - H, g.y - H * 1.3, "ERSTER! 🥇"); w.funke(g.x, g.y - H, "stern", 8); ende(); }
        if (S.t > 8) { ende(); }
        break;
      case "huckepack":   // A springt B auf den Kopf und reitet ein Stück
        if (S.phase === 0) { A.a = "laufen"; if (hin(A, B.x - A.blick * H * 1.5)) { A.sprung((B.x - A.x) / .55, -H * 7); A.a = "springen"; S.phase = 1; S.t = 0; } }
        if (S.phase === 1 && S.t > .55) { A.boden = true; A.vx = 0; A.vy = 0; A.a = "reiten"; S.phase = 2; S.t = 0; w.blase(A.x, A.y - H * 2.3, wahl(["Hüa!", "Galopp!", "🐎"])); B.a = "laufen"; B.vx = B.blick * H * 1.4; }
        if (S.phase === 2) { A.x = B.x; A.y = B.y - H * 1.05; if (S.t > 3) { w.blase(B.x, B.y - H * 1.2, "Runter da!"); A.boden = false; A.vy = -H * 3; A.vx = -B.blick * H * 2; A.a = "springen"; S.phase = 3; S.t = 0; } }
        if (S.phase === 3 && A.boden && S.t > .5) { ende(); }
        break;
      case "tauziehen":   // beide ziehen am Seil – dann reißt es und beide purzeln
        if (S.phase === 0) { var m = w.w / 2; A.a = B.a = "laufen"; var o1 = hin(A, m - H * 1.4, 2.5), o2 = hin(B, m + H * 1.4, 2.5); if (o1 && o2) { A.blick = 1; B.blick = -1; A.a = B.a = "ziehen"; w.seil = [A, B]; S.phase = 1; S.t = 0; S.m = m; w.blase(m, A.y - H * 1.5, "Hau ruck!"); } }
        if (S.phase === 1) { var zz = Math.sin(S.t * 2.3) * H * .25; A.x = S.m - H * 1.4 + zz; B.x = S.m + H * 1.4 + zz; if (Math.random() < dt * 1.2) { w.blase(wahl([A, B]).x, A.y - H * 1.3, wahl(["Hnngh!", "Zieh!", "Meins!"])); }
          if (S.t > 3.5) { w.seil = null; w.blase(S.m, A.y - H * 1.6, "RATSCH! 😵"); A.a = B.a = "purzel"; A.t = B.t = 0; A.dauer = B.dauer = 1.2; A.blick = -1; B.blick = 1; A.sprung(-H * 1.6, -H * 3); B.sprung(H * 1.6, -H * 3); S.phase = 2; S.t = 0; } }
        if (S.phase === 2 && S.t > 1.6) { ende(); }
        break;
      case "erschrecken":   // A schleicht sich an B heran: BUH! – B springt hoch
        if (S.phase === 0) { B.a = "stehen"; B.vx = 0; A.a = "laufen"; if (hin(A, B.x - B.blick * H * .8, .7)) { A.a = "hampel"; A.t = 0; w.blase(A.x, A.y - H * 1.3, "BUH!"); S.phase = 1; S.t = 0; } }
        if (S.phase === 1 && S.t > .25 && !S.hoch) { S.hoch = true; B.a = "springen"; B.sprung(0, -H * 8); w.blase(B.x, B.y - H * 1.4, wahl(["AAAH!", "😱", "Spinnst du?!"])); w.funke(B.x, B.y - H, "stern", 5); }
        if (S.phase === 1 && S.hoch && B.boden && S.t > 1) { A.a = "tanzen"; w.blase(A.x, A.y - H * 1.3, wahl(["Hahaha!", "Reingelegt!", "😂"])); S.phase = 2; S.t = 0; }
        if (S.phase === 2 && S.t > 1.5) { ende(); }
        break;
      case "zaubershow":   // A zaubert, B schaut zu und klatscht
        if (S.phase === 0) { A.a = "laufen"; B.a = "laufen"; var ok3 = hin(A, w.w * .65), ok4 = hin(B, w.w * .3); if (ok3 && ok4) { A.blick = -1; B.blick = 1; A.a = "zaubern"; A.t = 0; A.d.tada = false; B.a = "sitzen"; S.phase = 1; S.t = 0; } }
        if (S.phase === 1 && S.t > 2.2) { B.a = "hampel"; B.t = 0; w.blase(B.x, B.y - H * 1.3, wahl(["Bravo! 👏", "Wow!", "Nochmal!"])); S.phase = 2; S.t = 0; }
        if (S.phase === 2 && S.t > 1.8) { ende(); }
        break;
      case "schneeball":
        if (S.phase === 0) { A.a = B.a = "laufen"; var ok5 = hin(A, w.w * .2), ok6 = hin(B, w.w * .8); if (ok5 && ok6) { A.blick = 1; B.blick = -1; A.a = B.a = "stehen"; w.blase(w.w / 2, H * 1.1, "❄️ Schneeball!"); S.phase = 1; S.t = 0; } }
        if (S.phase === 1) { if (Math.random() < dt * 2.2) { var s3 = Math.random() < .5 ? A : B, o3 = s3 === A ? B : A; s3.a = "werfen"; s3.t = 0; wurf(w, s3, o3.x, o3.y - H * .7, .6, "schnee", o3); }
          if (S.t > 4.5) { w.funke(w.w / 2, A.y - H, "feder", 10); ende(); } }
        break;
      case "rangeln":
        A.a = "laufen"; if (hin(A, B.x - Math.sign(B.x - A.x || 1) * H * .8)) { A.a = B.a = "kaempfen"; A.vx = B.vx = 0; S.dran = true; }
        if (S.dran && Math.random() < dt * 5) { w.funke((A.x + B.x) / 2, A.y - H * .7, wahl(["stern", "staub"]), 2); }
        if (S.t > 5) { ende(); }
        break;
    }
    // Fernseher zeichnen lassen
    w.tv = S && S.name === "fernsehen" && S.phase > 0 ? { x: S.tvX, kanal: S.kanal || 0 } : null;
  };

  // ------------------------------------------------------------------ Dinge (Kissen, Ball, Flieger)
  Welt.prototype.dingeSchritt = function (dt) {
    var w = this, H = this.H;
    this.dinge = this.dinge.filter(function (d) {
      d.a += dt;
      if (d.art === "seife") { d.x += d.vx * dt + Math.sin(d.a * 5) * .3; d.y += d.vy * dt; if (d.a > d.bis - .05) { w.funke(d.x, d.y, "staub", 2); } return d.a < d.bis; }
      if (d.art === "flieger") { d.x += d.vx * dt; d.y += d.vy * dt + Math.sin(d.a * 4) * .5; d.vy += 8 * dt; if (d.x < 2 || d.x > w.w - 2) { d.vx = -d.vx; } }
      else { d.vy += G(H) * dt; d.x += d.vx * dt; d.y += d.vy * dt; }
      if (d.ziel && Math.abs(d.x - d.ziel.x) < H * .5 && Math.abs(d.y - (d.ziel.y - H * .7)) < H * .7) {
        w.funke(d.x, d.y, "feder", 6); w.blase(d.ziel.x, d.ziel.y - H * 1.3, wahl(["Uff!", "Bäm!", "Hey!", "💥"])); return false;
      }
      if (d.fang && d.a > .9 && Math.abs(d.x - d.fang.x) < H) { var S = d.szene; S.n++; S.wer = d.fang; S.ballDa = false; d.fang.a = "fangen"; d.fang.t = 0; return false; }
      if (d.y > w.boden) { d.y = w.boden; d.vy *= -.4; d.vx *= .7; if (d.szene) { d.szene.ballDa = false; d.szene.n++; } if (d.art === "ball" && d.szene) { return false; } }
      return d.a < d.bis;
    });
    this.funken = this.funken.filter(function (f) { f.a += dt; f.x += f.vx * dt; f.y += f.vy * dt; f.vy += 120 * dt; return f.a < f.bis; });
    this.blasen = this.blasen.filter(function (b) { b.a += dt; b.y -= 6 * dt; return b.a < b.bis; });
  };

  // ------------------------------------------------------------------ Zeichnen
  function glied(c, x, y, l1, w1, l2, w2) {   // zweiteiliges Glied ab (x,y), Winkel von „gerade nach unten“
    var x1 = x + Math.sin(w1) * l1, y1 = y + Math.cos(w1) * l1, x2 = x1 + Math.sin(w1 + w2) * l2, y2 = y1 + Math.cos(w1 + w2) * l2;
    c.moveTo(x, y); c.lineTo(x1, y1); c.lineTo(x2, y2); return [x2, y2];
  }
  function haltung(s) {   // Winkel: [armL1, armL2, armR1, armR2, beinL1, beinL2, beinR1, beinR2, neigung, absenken]
    var t = s.t, a = s.a, P = Math.PI;
    var gehen = function (f, amp) { var q = Math.sin(t * f) * amp; return [-q, .3, q, .3, q, Math.max(0, -q) * .9 + .1, -q, Math.max(0, q) * .9 + .1, 0, 0]; };
    switch (a) {
      case "laufen": case "highfive": return gehen(9, .55);
      case "rennen": { var g = gehen(15, .95); g[8] = .25; g[0] = 1.4 * Math.sin(t * 15); g[2] = -g[0]; return g; }
      case "skaten": return [.6, .4, -.6, .4, .25, .2, -.25, .2, .1, 2];
      case "springen": case "purzel": return [2.7, .2, -2.7, .2, .9, -1.6, .7, -1.4, 0, 0];
      case "plattform": return [2.4, .3, -2.4, .3, .8, -1.5, .6, -1.3, 0, 0];
      case "kratzen": return [.3, .1, -2.6, -2.2 + Math.sin(t * 18) * .3, .1, 0, -.1, 0, 0, 0];
      case "winken": return [.2, .1, -2.7 + Math.sin(t * 10) * .4, -.4, .1, 0, -.1, 0, 0, 0];
      case "tanzen": { var q = Math.sin(t * 7); return [2.4 * q, .5, -2.4 * q, .5, .4 * q, .2, -.4 * q, .2, .2 * q, Math.abs(q) * 2]; }
      case "hampel": { var h = (Math.sin(t * 10) + 1) / 2; return [.3 + 2.4 * h, 0, -.3 - 2.4 * h, 0, .1 + .5 * h, 0, -.1 - .5 * h, 0, 0, 0]; }
      case "jonglieren": { var j = Math.sin(t * 10); return [1.2 + .4 * j, 1, -1.2 + .4 * j, -1, .1, 0, -.1, 0, 0, 0]; }
      case "gitarre": return [.9, 1.4, -.6 + Math.sin(t * 16) * .3, 1.6, .15, 0, -.15, 0, 0, 0];
      case "ballon": return [.3, .2, -2.9, 0, .3 + Math.sin(t * 5) * .3, .3, -.3, .3, 0, 0];
      case "werfen": { var w2 = Math.min(1, s.t * 3); return [.3, .2, -(-1 + 3.6 * w2), .2, .3, 0, -.2, 0, -.15 + .3 * w2, 0]; }
      case "fangen": return [1.4, .6, -1.4, -.6, .2, 0, -.2, 0, 0, 0];
      case "kaempfen": { var k = Math.sin(t * 14), k2 = Math.sin(t * 9); return [1.2 + .4 * k, .8, -(1.6 + .2 * k2) * (k > 0 ? 1 : .4), .2, k2 > .6 ? 1.6 : .2, 0, -.2, 0, .1 * k, 0]; }
      case "wuetend": return [.6, 1.6, -.6, -1.6, .25, 0, -.25, 0, Math.sin(t * 30) * .05, 0];
      case "sitzen": case "reiten": return [.4 + (a === "reiten" ? Math.sin(t * 8) * .8 : 0), .4, -.4, .4, 1.5, -1.5, 1.4, -1.4, 0, 5];
      case "liegestuetz": { var l = (Math.sin(t * 5) + 1) / 2; return [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, l]; }
      case "yoga": return [2.8, 0, -2.8, 0, .1, 0, -1.3 + Math.sin(t) * .1, 2.4, 0, 0];
      case "klettern": { if (s.d.lauf) { return gehen(9, .55); } var c = Math.sin(t * 8); return [2.6 + .4 * c, .2, -2.6 + .4 * c, .2, .6 * c, -.6, -.6 * c, -.6, 0, 0]; }
      case "pupsen": return [.4, .3, -.4, .3, .2, 0, -.2, 0, s.t < .7 ? .35 : 0, 0];
      case "seifen": return [.3, .1, -1.7, -.8, .1, 0, -.1, 0, 0, 0];
      case "angeln": return [1.1, .5, -1.1, -.3, .3, 0, -.15, 0, s.t > 3.2 ? -.2 : .05, 0];
      case "regen": return [.15, .05, -.15, .05, .08, 0, -.08, 0, .2, 1];
      case "zaubern": { var z = s.t < 1.6 ? Math.sin(t * 14) * .3 : 0; return [2.6, .2, -1.4 + z, -.4, .1, 0, -.1, 0, 0, 0]; }
      case "eis": return s.d.platsch ? [.6, 1.6, -.6, -1.6, .25, 0, -.25, 0, 0, 0] : [.3, .1, -1.5, -1.2, .1, 0, -.1, 0, 0, 0];
      case "ziehen": return [1.5, .2, -1.5, -.2, .5, 0, -.5, 0, -.45 + Math.sin(t * 6) * .08, 0];
      case "niesen": { var n = s.t < 1.2 ? -.3 * s.t : .5; return [.5, 1.2, -.5, 1.2, .1, 0, -.1, 0, n, 0]; }
      default: return [.25, .1, -.25, .1, .12, 0, -.12, 0, 0, 0];
    }
  }
  Welt.prototype.zeichneSticki = function (s) {
    var c = this.c, H = this.H, a = s.a, t = s.t, P = Math.PI;
    var hw = haltung(s), absenken = (hw[9] || 0) * H * .06;
    c.save();
    c.translate(s.x, s.y);
    // Drehungen: Rad, Purzelbaum, Handstand, Kopfstand, schlafen (liegen), Bananen-Rutsch, Liegestütz
    var dreh = 0, hebe = 0;
    if (a === "rad") { dreh = s.t / s.dauer * TAU * s.blick; hebe = H * .5; }
    if (a === "purzel") { dreh = s.t / s.dauer * TAU * s.blick; hebe = H * .3; }
    if (a === "handstand" || a === "kopfstand") { dreh = P; hebe = H * (a === "kopfstand" ? .95 : 1.05); }
    if (a === "schlafen") { dreh = -P / 2 * s.blick; hebe = H * .08; }
    if (a === "banane") { if (s.t > 1 && s.t < 3.2) { dreh = -P / 2 * s.blick; hebe = H * .1; } }
    if (a === "liegestuetz") { dreh = P / 2.3 * s.blick; hebe = H * (.18 + (hw[10] || 0) * .12); }
    c.translate(0, -hebe); c.rotate(dreh); c.translate(0, hebe);
    c.scale(s.blick, 1);
    c.strokeStyle = s.f; c.fillStyle = s.f; c.lineWidth = Math.max(1.6, H * .09); c.lineCap = "round"; c.lineJoin = "round";
    var huefte = -H * .46 + absenken, schulter = -H * .76 + absenken, kopfY = -H * .9 + absenken, kr = H * .13;
    var neig = hw[8] || 0, sx = Math.sin(neig) * H * .3;
    if (a === "handstand" || a === "kopfstand") { /* gedreht wird oben */ }
    c.beginPath();
    c.moveTo(0, huefte); c.lineTo(sx, schulter);                        // Körper
    var beinL = H * .23, armL = H * .17;
    glied(c, 0, huefte, beinL, hw[4], beinL, hw[5]); glied(c, 0, huefte, beinL, hw[6], beinL, hw[7]);
    glied(c, sx, schulter, armL, hw[0], armL, hw[1]); var hand = glied(c, sx, schulter, armL, hw[2], armL, hw[3]);
    c.stroke();
    c.beginPath(); c.arc(sx * 1.2, kopfY - kr * .5, kr, 0, TAU); c.fill();     // Kopf
    // Gesicht
    c.fillStyle = "#fff";
    var auge = kr * .28, ex = sx * 1.2 + kr * .35, ey = kopfY - kr * .65;
    if (a === "schlafen") { c.fillRect(ex - auge, ey, auge * 2, auge * .6); }
    else if (a === "wuetend" || a === "kaempfen") { c.beginPath(); c.moveTo(ex - auge * 1.2, ey - auge); c.lineTo(ex + auge, ey - auge * .2); c.lineWidth = 1; c.strokeStyle = "#fff"; c.stroke(); c.beginPath(); c.arc(ex, ey + auge * .2, auge * .7, 0, TAU); c.fill(); }
    else { c.beginPath(); c.arc(ex, ey, auge, 0, TAU); c.fill(); }
    c.fillStyle = s.f; c.strokeStyle = s.f;
    // Requisiten in der Hand
    if (a === "gitarre") { c.save(); c.translate(sx + H * .12, schulter + H * .3); c.rotate(-.6); c.fillStyle = "#b5651d"; c.beginPath(); c.ellipse(0, 0, H * .14, H * .1, 0, 0, TAU); c.fill(); c.fillRect(H * .1, -H * .02, H * .32, H * .04); c.restore(); }
    if (a === "jonglieren") { ["#ffd43b", "#ff6b6b", "#69db7c"].forEach(function (f, i) { var ph = t * 5 + i * TAU / 3; c.fillStyle = f; c.beginPath(); c.arc(sx + Math.cos(ph) * H * .3, schulter - H * .35 - Math.abs(Math.sin(ph)) * H * .45, H * .06, 0, TAU); c.fill(); }); }
    if (a === "ballon") { c.strokeStyle = "#999"; c.lineWidth = 1; c.beginPath(); c.moveTo(hand[0], hand[1]); c.lineTo(hand[0] + Math.sin(t * 3) * 3, hand[1] - H * .7); c.stroke();
      if (!s.d.peng) { c.fillStyle = "#ff4d6d"; c.beginPath(); c.ellipse(hand[0] + Math.sin(t * 3) * 3, hand[1] - H * .95, H * .2, H * .25, 0, 0, TAU); c.fill(); } }
    if (a === "skaten") { c.fillStyle = "#555"; c.fillRect(-H * .35, -H * .04, H * .7, H * .05); c.fillStyle = "#222"; c.beginPath(); c.arc(-H * .22, 0, H * .04, 0, TAU); c.arc(H * .22, 0, H * .04, 0, TAU); c.fill(); }
    if (a === "angeln") { var bog = s.d.biss ? -1.2 : -.3 + Math.sin(t * 2) * .1; c.strokeStyle = "#8d5524"; c.lineWidth = Math.max(1.2, H * .05); c.beginPath(); c.moveTo(sx + H * .25, schulter + H * .2); c.quadraticCurveTo(sx + H * .8, schulter + H * bog * .6, sx + H * 1.3, schulter + H * bog); c.stroke();
      c.strokeStyle = "rgba(220,220,220,.8)"; c.lineWidth = 1; c.beginPath(); c.moveTo(sx + H * 1.3, schulter + H * bog); c.lineTo(sx + H * 1.4, 0); c.stroke(); c.strokeStyle = s.f; }
    if (a === "regen") { c.fillStyle = "#adb5bd"; c.beginPath(); c.arc(-H * .15, -H * 1.55, H * .16, 0, TAU); c.arc(H * .12, -H * 1.6, H * .2, 0, TAU); c.arc(H * .32, -H * 1.52, H * .13, 0, TAU); c.fill();
      c.fillStyle = "#74c0fc"; for (var r = 0; r < 4; r++) { var ry = ((t * 2.2 + r * .27) % 1) * H * 1.3; c.fillRect(-H * .2 + r * H * .16, -H * 1.42 + ry, 1.4, H * .1); } c.fillStyle = s.f; }
    if (a === "zaubern") { c.fillStyle = "#212529"; c.fillRect(H * .35, -H * .22, H * .3, H * .22); c.fillRect(H * .28, -H * .04, H * .44, H * .05); c.fillStyle = s.f; }
    if (a === "eis" && !s.d.platsch) { c.fillStyle = "#e0a96d"; c.beginPath(); c.moveTo(hand[0] - H * .07, hand[1] - H * .05); c.lineTo(hand[0] + H * .07, hand[1] - H * .05); c.lineTo(hand[0], hand[1] + H * .15); c.closePath(); c.fill();
      c.fillStyle = "#ffa8d8"; c.beginPath(); c.arc(hand[0], hand[1] - H * .1, H * .08, 0, TAU); c.fill(); c.fillStyle = s.f; }
    if (a === "sitzen") { c.fillStyle = "rgba(150,110,80,.9)"; c.fillRect(-H * .25, huefte + H * .05, H * .5, H * .08); }
    c.restore();
  };
  Welt.prototype.zeichnen = function () {
    var c = this.c, H = this.H, w = this;
    c.clearRect(0, 0, this.w, this.h);
    if (this.tv) {   // Fernseher mit flimmerndem Bild
      var x = this.tv.x, y = this.boden;
      c.fillStyle = "#333"; c.fillRect(x - H * .5, y - H * .85, H, H * .7); c.fillRect(x - H * .05, y - H * .15, H * .1, H * .15);
      var f = this.tv.kanal ? ["#ff922b", "#ffd43b"] : ["#4dabf7", "#69db7c"];
      c.fillStyle = f[Math.floor(performance.now() / 180) % 2]; c.fillRect(x - H * .42, y - H * .78, H * .84, H * .56);
      c.strokeStyle = "#333"; c.lineWidth = 1.2; c.beginPath(); c.moveTo(x - H * .1, y - H * .85); c.lineTo(x - H * .35, y - H * 1.15); c.moveTo(x + H * .1, y - H * .85); c.lineTo(x + H * .35, y - H * 1.15); c.stroke();
    }
    this.st.forEach(function (s) {
      if (s.a === "banane" && s.t < 1.2) { c.fillStyle = "#ffd43b"; c.beginPath(); c.ellipse(s.d.x, w.boden - H * .03, H * .14, H * .05, .3, 0, TAU); c.fill(); }
    });
    if (this.seil) { var sa = this.seil[0], sb = this.seil[1]; c.strokeStyle = "#c9a227"; c.lineWidth = Math.max(1.5, H * .07); c.beginPath(); c.moveTo(sa.x + sa.blick * H * .3, sa.y - H * .55); c.quadraticCurveTo((sa.x + sb.x) / 2, sa.y - H * .4, sb.x + sb.blick * H * .3, sb.y - H * .55); c.stroke(); }
    this.st.forEach(function (s) { w.zeichneSticki(s); });
    this.dinge.forEach(function (d) {
      c.save(); c.translate(d.x, d.y);
      if (d.art === "kissen") { c.rotate(d.a * 8); c.fillStyle = "#f8f9fa"; c.strokeStyle = "#adb5bd"; c.lineWidth = 1; c.beginPath(); c.rect(-H * .2, -H * .13, H * .4, H * .26); c.fill(); c.stroke(); }
      if (d.art === "ball") { c.fillStyle = "#ff922b"; c.beginPath(); c.arc(0, 0, H * .12, 0, TAU); c.fill(); }
      if (d.art === "seife") { c.strokeStyle = "rgba(180,220,255,.9)"; c.lineWidth = 1; c.beginPath(); c.arc(0, 0, H * d.r, 0, TAU); c.stroke(); c.fillStyle = "rgba(255,255,255,.6)"; c.fillRect(-H * d.r * .4, -H * d.r * .5, 1.5, 1.5); }
      if (d.art === "kugel") { c.fillStyle = "#ffa8d8"; c.beginPath(); c.arc(0, 0, H * .08, 0, TAU); c.fill(); }
      if (d.art === "fisch") { c.font = Math.round(H * .45) + "px sans-serif"; c.textAlign = "center"; c.fillText("🐟", 0, 0); c.textAlign = "start"; }
      if (d.art === "schnee") { c.fillStyle = "#fff"; c.beginPath(); c.arc(0, 0, H * .09, 0, TAU); c.fill(); }
      if (d.art === "flieger") { c.rotate(Math.atan2(d.vy, d.vx)); c.fillStyle = "#e9ecef"; c.beginPath(); c.moveTo(H * .3, 0); c.lineTo(-H * .2, -H * .12); c.lineTo(-H * .1, 0); c.lineTo(-H * .2, H * .12); c.closePath(); c.fill(); }
      c.restore();
    });
    this.funken.forEach(function (f) {
      var al = 1 - f.a / f.bis; c.globalAlpha = al;
      if (f.art === "stern") { c.fillStyle = "#ffd43b"; c.font = (H * .4) + "px sans-serif"; c.fillText("★", f.x, f.y); }
      else if (f.art === "note") { c.fillStyle = "#e599f7"; c.font = (H * .45) + "px sans-serif"; c.fillText("♪", f.x, f.y); }
      else if (f.art === "feder") { c.fillStyle = "#fff"; c.fillRect(f.x, f.y, H * .12, H * .04); }
      else if (f.art === "knall") { c.fillStyle = "#ff4d6d"; c.fillRect(f.x, f.y, H * .08, H * .08); }
      else { c.fillStyle = "rgba(200,200,200,.8)"; c.beginPath(); c.arc(f.x, f.y, H * .07, 0, TAU); c.fill(); }
      c.globalAlpha = 1;
    });
    this.blasen.forEach(function (b) {
      var al = Math.min(1, (b.bis - b.a) * 3); c.globalAlpha = al;
      c.font = "bold " + Math.round(H * .42) + "px system-ui, sans-serif";
      var tw = c.measureText(b.t).width, x = Math.max(tw / 2 + 4, Math.min(w.w - tw / 2 - 4, b.x)), y = Math.max(H * .5, b.y);
      c.fillStyle = "rgba(255,255,255,.92)"; c.beginPath(); c.roundRect ? c.roundRect(x - tw / 2 - 4, y - H * .45, tw + 8, H * .6, 6) : c.rect(x - tw / 2 - 4, y - H * .45, tw + 8, H * .6); c.fill();
      c.fillStyle = "#222"; c.textAlign = "center"; c.fillText(b.t, x, y); c.textAlign = "start";
      c.globalAlpha = 1;
    });
  };
  Welt.prototype.schritt = function (dt) {
    this.platZeit -= dt;
    if (this.platZeit <= 0) { this.platZeit = 4; this.plattformen(); }
    this.regie(dt);
    var w = this; this.st.forEach(function (s) { s.schritt(dt); });
    this.dingeSchritt(dt);
    this.zeichnen();
  };

  // ------------------------------------------------------------------ Schleife (sparsam)
  var welten = [], letzt = 0;
  function ruht() {
    var h = document.documentElement;
    return document.hidden || h.classList.contains("schoner-an") || h.classList.contains("nacht-an") || h.classList.contains("still-jetzt");   // 03.12.: ❄️ Ganz ruhig
  }
  function finden() {
    document.querySelectorAll("canvas.sticki-welt").forEach(function (l) {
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
    welten.forEach(function (w) { if (w.lein.offsetParent) { w.schritt(dt); } });
  }
  function los() { finden(); setInterval(finden, 3000); requestAnimationFrame(bild); }
  if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", los); } else { los(); }
})();

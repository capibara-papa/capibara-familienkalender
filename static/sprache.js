// 🔊 Sprache & Töne (26.11.2026, Wunsch Papa) – spielt Ansagen ab und zeigt dazu die Animation der Stimme:
// 8 × 8 cm (≈ 255 px am 27"-Wandbildschirm) am rechten Rand leicht unten. Antippen beendet sofort (Bedienung geht vor).
// Stimmen: schwarm (rotes Raster-Hologramm), butler (goldene Draht-Kugel), nova (blaue Wellenringe), argus (rotes Kamera-Auge),
// agent (grüner Zeichenregen), pixel (kleiner Roboter). Nur Canvas 2D, läuft nur solange gesprochen wird.
(function () {
  if (window.SPRACHE) { return; }
  var lauf = null;   // { audios: [], raf, widget, stopp }

  function anlass(name, daten) {
    var body = Object.assign({ anlass: name }, daten || {});
    return fetch("/sprache/anlass", { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" },
                                      body: JSON.stringify(body) })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (a) { if (a && a.teile && a.teile.length) { spielen(a); } })
      .catch(function () {});
  }

  function probe(stimme) {
    return fetch("/sprache/probe", { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" },
                                     body: JSON.stringify({ stimme: stimme }) })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (a) { if (a && a.teile) { spielen(a); } }).catch(function () {});
  }

  function stopp() {
    if (!lauf) { return; }
    var l = lauf; lauf = null;
    l.audios.forEach(function (a) { try { a.pause(); } catch (e) {} });
    cancelAnimationFrame(l.raf);
    l.widget.classList.add("weg");
    setTimeout(function () { l.widget.remove(); }, 520);
    try { l.ctx && l.ctx.close(); } catch (e) {}
  }

  function stil() {
    if (document.getElementById("spStil")) { return; }
    var s = document.createElement("style"); s.id = "spStil";
    s.textContent = "#spWidget{position:fixed;right:14px;bottom:170px;width:min(255px,45vw);height:min(255px,45vw);z-index:2147482000;" +
      /* 27.11.2026 (Papa: „überall den dunklen Rand weg“): kein dunkler Hof mehr hinter den Animationen */
      "background:none;border-radius:50%;cursor:pointer;animation:spRein .45s ease-out;touch-action:manipulation}" +
      "#spWidget canvas{width:100%;height:100%;display:block}" +
      "#spWidget.weg{animation:spRaus .5s cubic-bezier(.5,-0.6,.7,.2) forwards}" +
      "@keyframes spRein{0%{transform:scale(.6);opacity:0;filter:blur(6px)}70%{transform:scale(1.06);opacity:1;filter:blur(0)}100%{transform:scale(1)}}@keyframes spRaus{to{transform:scale(.6);opacity:0}}";
    document.head.appendChild(s);
  }

  var FARBE = { schwarm: "#ff2a2a", butler: "#ffb52e", nova: "#4fb8ff", argus: "#ff3030", agent: "#38ff7a", pixel: "#7fe3ff" };

  var MIT_BILD = false;   // 01.12.2026: Sprach-Animation aus (Papa)
  function spielen(a) {
    stopp(); stil();
    var w = document.createElement("div"); w.id = "spWidget"; w.title = "Antippen = still";
    var cv = document.createElement("canvas"); var groesse = 255; var dpr = Math.min(2, window.devicePixelRatio || 1);
    cv.width = cv.height = Math.round(groesse * dpr);
    var nm = document.createElement("div"); nm.className = "sp-name"; nm.style.color = FARBE[a.stimme] || "#fff";
    nm.textContent = (window.SPRACHE_NAMEN && SPRACHE_NAMEN[a.stimme]) || String(a.stimme || "").toUpperCase();
    w.appendChild(cv);
    w.addEventListener("pointerdown", function (e) { e.stopPropagation(); stopp(); });
    // 01.12.2026 (Papa: „nimm die Sprach-Animation komplett raus – das nervt“): nur noch Ton, kein Bild mehr auf dem Bildschirm
    if (MIT_BILD) { document.documentElement.appendChild(w); }
    var c = cv.getContext("2d"); c.scale(dpr, dpr);
    var l = lauf = { audios: [], raf: 0, widget: w, ctx: null, analyser: null, start: performance.now(), stimme: a.stimme, pegel: 0 };
    try {
      var AC = window.AudioContext || window.webkitAudioContext;
      l.ctx = new AC(); l.analyser = l.ctx.createAnalyser(); l.analyser.fftSize = 128; l.analyser.smoothingTimeConstant = 0.6;
      l.analyser.connect(l.ctx.destination);
    } catch (e) { l.ctx = null; }
    var daten = new Uint8Array(64);
    var laut = Math.max(0.1, Math.min(1, (a.laut || 85) / 100));

    function quelle(url) {
      var au = new Audio(url); au.volume = laut; au.crossOrigin = "anonymous"; l.audios.push(au);
      if (l.ctx) { try { l.ctx.createMediaElementSource(au).connect(l.analyser); } catch (e) {} }
      return au;
    }
    var i = 0;
    function weiter() {
      if (lauf !== l) { return; }
      if (i >= a.teile.length) { setTimeout(function () { if (lauf === l) { stopp(); } }, 500); return; }
      var t = a.teile[i++]; if (!t || !t.url) { weiter(); return; }
      var au = quelle(t.url);
      if (t.parallel) { au.volume = laut * 0.55; au.play().catch(function () {}); setTimeout(weiter, 1200); return; }
      au.onended = weiter; au.onerror = weiter;
      au.play().catch(function () { weiter(); });
    }
    if (l.ctx && l.ctx.state === "suspended") { l.ctx.resume().catch(function () {}); }
    weiter();

    function bild(jetzt) {
      if (lauf !== l) { return; }
      var t = (jetzt - l.start) / 1000, p = 0, f = daten;
      if (l.analyser) { l.analyser.getByteFrequencyData(daten); var s = 0; for (var k = 2; k < 40; k++) { s += daten[k]; } p = Math.min(1, s / 38 / 170); }
      l.pegel += (p - l.pegel) * 0.35;
      (MALEN[a.anim || a.stimme] || MALEN.butler)(c, groesse, t, l.pegel, f);
      if ((a.anim || a.stimme) !== "pixel") {   // weich auslaufen lassen – kein Rand
        c.globalCompositeOperation = "destination-in"; c.globalAlpha = 1;
        var mk = c.createRadialGradient(groesse / 2, groesse / 2, groesse * 0.4, groesse / 2, groesse / 2, groesse * 0.5);   // 27.11.: erst später ausblenden (kräftiger)
        mk.addColorStop(0, "rgba(0,0,0,1)"); mk.addColorStop(1, "rgba(0,0,0,0)"); c.fillStyle = mk; c.fillRect(0, 0, groesse, groesse);
        c.globalCompositeOperation = "source-over";
      }
      l.raf = requestAnimationFrame(bild);
    }
    if (MIT_BILD) { l.raf = requestAnimationFrame(bild); }
  }

  // ------------------------------------------------------------------------------------------------ die Animationen
  function zufall(n) { var x = Math.sin(n * 12.9898) * 43758.5453; return x - Math.floor(x); }
  var MALEN = {};

  // ---- weicher Glanzpunkt (einmal vorbereitet, dann nur noch drawImage – schont den Wandbildschirm)
  var GLANZ = {};
  function glanz(farbe) {
    if (GLANZ[farbe]) { return GLANZ[farbe]; }
    var k = document.createElement("canvas"); k.width = k.height = 64; var x = k.getContext("2d");
    var gr = x.createRadialGradient(32, 32, 0, 32, 32, 32);
    gr.addColorStop(0, "rgba(" + farbe + ",1)"); gr.addColorStop(0.18, "rgba(" + farbe + ",.55)"); gr.addColorStop(0.5, "rgba(" + farbe + ",.12)"); gr.addColorStop(1, "rgba(" + farbe + ",0)");
    x.fillStyle = gr; x.fillRect(0, 0, 64, 64); GLANZ[farbe] = k; return k;
  }

  // ---- Leuchten (Bloom): verkleinert kopieren und weich vergrößert drüberlegen – billig, sieht aus wie Licht
  var BLOOM = null;
  function leuchten(c, g, staerke) {
    if (!BLOOM) { BLOOM = document.createElement("canvas"); BLOOM.width = BLOOM.height = 48; BLOOM.x = BLOOM.getContext("2d"); }
    BLOOM.x.clearRect(0, 0, 48, 48); BLOOM.x.drawImage(c.canvas, 0, 0, 48, 48);
    c.save(); c.setTransform(1, 0, 0, 1, 0, 0); c.globalCompositeOperation = "lighter"; c.globalAlpha = staerke; c.imageSmoothingEnabled = true;
    c.drawImage(BLOOM, -c.canvas.width * 0.04, -c.canvas.height * 0.04, c.canvas.width * 1.08, c.canvas.height * 1.08);
    c.restore();
  }

  // 🔴 Schwarm: rotes Hologramm eines Mädchens (eigenes Gesicht, im Stil eines Film-Hologramms):
  //    fein schattiertes Gesicht in Rot-Tönen, Rastergitter, Leuchten, Flackern, Störstreifen; die Lippen sprechen mit
  var HV = null;
  function rot(h, a) { return "rgba(" + Math.round(70 + h * 185) + "," + Math.round(h * h * 150) + "," + Math.round(h * h * 135) + "," + (a === undefined ? 1 : a) + ")"; }
  function schwarmGesicht(x, g, t, p) {
    x.clearRect(0, 0, g, g);
    var cx = g / 2 + Math.sin(t * 0.5) * 1.5, cy = g * 0.42;
    // Haare hinten: Volumen bis über die Schultern
    x.fillStyle = rot(0.22, 0.85); x.beginPath(); x.moveTo(cx - 64, cy + 128);
    x.bezierCurveTo(cx - 98, cy + 40, cx - 92, cy - 72, cx - 20, cy - 84); x.bezierCurveTo(cx + 40, cy - 92, cx + 96, cy - 60, cx + 92, cy + 10);
    x.bezierCurveTo(cx + 96, cy + 70, cx + 84, cy + 110, cx + 66, cy + 128); x.closePath(); x.fill();
    for (var s = 0; s < 70; s++) {   // Strähnen
      var seite = s < 35 ? -1 : 1, i = s % 35, ax = cx + seite * (20 + i * 2.1), w = Math.sin(t * 0.9 + s * 1.7) * 2.5;
      x.strokeStyle = rot(0.3 + zufall(s) * 0.4, 0.25 + zufall(s + 9) * 0.3); x.lineWidth = 0.5 + zufall(s + 3) * 0.8;
      x.beginPath(); x.moveTo(cx + seite * i * 1.2, cy - 82); x.bezierCurveTo(ax + seite * 18, cy - 50, ax + seite * 10 + w, cy + 40, ax + seite * (6 + zufall(s) * 14) + w, cy + 110 + zufall(s + 5) * 20); x.stroke();
    }
    // Hals, Schultern, Kleid mit Netz
    var hals = x.createLinearGradient(cx - 16, 0, cx + 16, 0); hals.addColorStop(0, rot(0.35)); hals.addColorStop(0.5, rot(0.62)); hals.addColorStop(1, rot(0.3));
    x.fillStyle = hals; x.fillRect(cx - 15, cy + 44, 30, 36);
    x.fillStyle = rot(0.2, 0.9); x.beginPath(); x.ellipse(cx, cy + 50, 16, 7, 0, 0, Math.PI); x.fill();   // Schatten unterm Kinn
    var kl = x.createLinearGradient(0, cy + 70, 0, g); kl.addColorStop(0, rot(0.55)); kl.addColorStop(1, rot(0.15, 0.2));
    x.fillStyle = kl; x.beginPath(); x.moveTo(cx - 16, cy + 74); x.quadraticCurveTo(cx - 84, cy + 82, cx - 110, g); x.lineTo(cx + 110, g); x.quadraticCurveTo(cx + 84, cy + 82, cx + 16, cy + 74); x.fill();
    x.strokeStyle = rot(0.9, 0.35); x.lineWidth = 0.6;
    for (var k = -7; k <= 7; k++) { x.beginPath(); x.moveTo(cx, cy + 130); x.lineTo(cx + k * 18, cy + 80); x.stroke(); x.beginPath(); x.moveTo(cx, cy + 130); x.lineTo(cx + k * 26, g); x.stroke(); }
    for (var rr = 12; rr < 90; rr += 14) { x.beginPath(); x.arc(cx, cy + 130, rr, Math.PI * 1.05, Math.PI * 1.95); x.stroke(); }
    // Gesicht: Grundform + Schattierung
    var form = function () { x.beginPath(); x.moveTo(cx, cy - 60); x.bezierCurveTo(cx + 38, cy - 60, cx + 45, cy - 18, cx + 41, cy + 12);
      x.bezierCurveTo(cx + 37, cy + 40, cx + 16, cy + 58, cx, cy + 59); x.bezierCurveTo(cx - 16, cy + 58, cx - 37, cy + 40, cx - 41, cy + 12);
      x.bezierCurveTo(cx - 45, cy - 18, cx - 38, cy - 60, cx, cy - 60); };
    form(); x.fillStyle = rot(0.84); x.fill();
    x.save(); form(); x.clip();
    var sch = function (px, py, r, h, a) { var gr = x.createRadialGradient(px, py, 0, px, py, r); gr.addColorStop(0, rot(h, a)); gr.addColorStop(1, rot(h, 0)); x.fillStyle = gr; x.fillRect(px - r, py - r, r * 2, r * 2); };
    sch(cx - 44, cy + 8, 34, 0.25, 0.8); sch(cx + 44, cy + 8, 34, 0.25, 0.8);          // Wangenschatten seitlich
    sch(cx - 4, cy - 30, 34, 1, 0.75); sch(cx, cy + 8, 30, 1, 0.35);                                                  // Stirnlicht
    sch(cx - 20, cy + 16, 14, 0.95, 0.35); sch(cx + 20, cy + 16, 14, 0.95, 0.3);        // Wangen hell
    sch(cx - 17, cy + 4, 12, 0.35, 0.5); sch(cx + 17, cy + 4, 12, 0.35, 0.5);           // Augenringe
    sch(cx, cy + 50, 22, 0.35, 0.7);                                                    // Kinnschatten
    x.restore();
    // Nase: Rücken hell, Flügel dunkel
    x.strokeStyle = rot(1, 0.55); x.lineWidth = 2; x.beginPath(); x.moveTo(cx - 1, cy - 4); x.lineTo(cx - 1, cy + 16); x.stroke();
    x.fillStyle = rot(0.25, 0.8); x.beginPath(); x.ellipse(cx - 6, cy + 20, 3, 1.6, 0.3, 0, Math.PI * 2); x.ellipse(cx + 5, cy + 20, 3, 1.6, -0.3, 0, Math.PI * 2); x.fill();
    x.strokeStyle = rot(0.35, 0.6); x.lineWidth = 1; x.beginPath(); x.moveTo(cx - 9, cy + 17); x.quadraticCurveTo(cx, cy + 23, cx + 8, cy + 17); x.stroke();
    // Augen
    var zu = (t % 4.6) < 0.13 ? 0.15 : 1, blick = Math.sin(t * 0.45) * 1.3;
    [-1, 1].forEach(function (sd) {
      var ex = cx + sd * 17, ey = cy - 3;
      x.fillStyle = rot(1); x.beginPath(); x.moveTo(ex - 12, ey); x.quadraticCurveTo(ex, ey - 8.5 * zu, ex + 12, ey); x.quadraticCurveTo(ex, ey + 6 * zu, ex - 12, ey); x.fill();
      if (zu > 0.5) {
        var ir = x.createRadialGradient(ex + blick, ey, 0.5, ex + blick, ey, 5); ir.addColorStop(0, rot(0.1)); ir.addColorStop(0.45, rot(0.45)); ir.addColorStop(1, rot(0.2));
        x.fillStyle = ir; x.beginPath(); x.arc(ex + blick, ey, 5.2, 0, Math.PI * 2); x.fill();
        x.fillStyle = "rgba(255,240,240,.95)"; x.fillRect(ex + blick + 1, ey - 2.5, 1.6, 1.6);
      }
      x.strokeStyle = rot(0.12); x.lineWidth = 1.8; x.beginPath(); x.moveTo(ex - 12, ey + 0.5); x.quadraticCurveTo(ex, ey - 8 * zu, ex + 12, ey - 1); x.stroke();   // Lid
      x.lineWidth = 0.8; for (var w2 = 0; w2 < 6; w2++) { var lx = ex - 9 + w2 * 3.6 * (sd > 0 ? 1 : 1); x.beginPath(); x.moveTo(lx, ey - 5 * zu - 0.5); x.lineTo(lx + sd * 1.5, ey - 7.5 * zu - 1); x.stroke(); }   // Wimpern
      x.strokeStyle = rot(0.3, 0.9); x.lineWidth = 2.2; x.beginPath(); x.moveTo(ex - 12, ey - 13 + (sd > 0 ? 1 : 0)); x.quadraticCurveTo(ex - sd * 2, ey - 18, ex + 12, ey - 13); x.stroke();   // Brauen
    });
    // Lippen – sprechen mit
    var auf = p * 6;
    x.fillStyle = rot(0.15); x.beginPath(); x.ellipse(cx, cy + 33 + auf * 0.3, 9, 0.8 + auf * 0.6, 0, 0, Math.PI * 2); x.fill();
    x.fillStyle = rot(0.55); x.beginPath(); x.moveTo(cx - 11, cy + 33); x.bezierCurveTo(cx - 6, cy + 27, cx - 2, cy + 29, cx, cy + 30); x.bezierCurveTo(cx + 2, cy + 29, cx + 6, cy + 27, cx + 11, cy + 33);
    x.quadraticCurveTo(cx, cy + 32, cx - 11, cy + 33); x.fill();
    x.fillStyle = rot(0.62); x.beginPath(); x.moveTo(cx - 10, cy + 34 + auf); x.quadraticCurveTo(cx, cy + 41 + auf, cx + 10, cy + 34 + auf); x.quadraticCurveTo(cx, cy + 35 + auf, cx - 10, cy + 34 + auf); x.fill();
    x.fillStyle = rot(1, 0.5); x.fillRect(cx - 3, cy + 36 + auf, 6, 1.2);
    // Pony vorne
    for (var b2 = 0; b2 < 24; b2++) {
      var bx = cx - 38 + b2 * 3.3, by = cy - 64 - Math.sin(b2 / 23 * Math.PI) * 14;
      x.strokeStyle = rot(0.35 + zufall(b2 + 70) * 0.5, 0.8); x.lineWidth = 1 + zufall(b2) * 1.2;
      x.beginPath(); x.moveTo(bx + 5, by); x.quadraticCurveTo(bx - 1, cy - 50, bx - 3 + zufall(b2 + 2) * 5, cy - 38 - zufall(b2 + 4) * 8); x.stroke();
    }
    // heller Lichtpunkt auf der Brust
    x.drawImage(glanz("255,235,235"), cx - 12 - p * 6, cy + 118 - p * 6, 24 + p * 12, 24 + p * 12);
  }
  MALEN.schwarm = function (c, g, t, p) {
    if (!HV || HV.g !== g) { HV = { g: g, k: document.createElement("canvas") }; HV.k.width = HV.k.height = g; HV.x = HV.k.getContext("2d"); }
    schwarmGesicht(HV.x, g, t, p);
    c.clearRect(0, 0, g, g);
    var takt = Math.floor(t * 14), stoer = zufall(takt) > 0.92;
    var flim = 0.9 + 0.08 * Math.sin(t * 41) * Math.sin(t * 7) - (stoer ? 0.2 : 0);
    // Gesicht projizieren: Zeile für Zeile, mit leichtem Zittern und Störstreifen
    c.globalCompositeOperation = "source-over";
    for (var y = 0; y < g; y += 2) {
      var dx = Math.sin(y * 0.07 + t * 5) * 0.5 + (stoer && Math.abs(y - zufall(takt + 1) * g) < 14 ? (zufall(takt + y) - 0.5) * 22 : 0);
      c.globalAlpha = flim; c.drawImage(HV.k, 0, y, g, 1.4, dx, y, g, 1.4);
    }
    c.globalAlpha = 1;
    // Rastergitter (waagrecht dunkel, senkrecht fein) – nur auf dem Hologramm
    c.globalCompositeOperation = "source-atop";
    c.fillStyle = "rgba(0,0,0,.14)"; for (var gx = 0; gx < g; gx += 3) { c.fillRect(gx, 0, 1, g); }
    c.fillStyle = "rgba(255,90,80,.07)"; c.fillRect(0, 0, g, g);
    // Leuchten, Farbversatz, Funkeln
    c.globalCompositeOperation = "lighter";
    c.globalAlpha = 0.18; c.drawImage(c.canvas, 0, 0, c.canvas.width, c.canvas.height, 2, 0, g, g); c.globalAlpha = 1;
    leuchten(c, g, 0.55);
    for (var i = 0; i < 30; i++) { var a = zufall(i + takt * 0.37); if (a > 0.85) { c.fillStyle = "rgba(255,150,140," + (a - 0.7) + ")"; c.fillRect(zufall(i * 3 + takt) * g, zufall(i * 7 + takt) * g, 1.4, 1.4); } }
    c.fillStyle = "rgba(255,70,60,.6)"; c.font = "bold 8px monospace"; c.fillText("THE SCHWARM · " + String(Math.floor(t * 100) % 10000).padStart(4, "0"), g * 0.14, g * 0.15);
    c.globalCompositeOperation = "source-over";
  };

  // 🟡 Butler: goldene Hologramm-Kugel aus verschlungenen Lichtfäden, strahlendes Auge im Kern, gekippte Ringe, Glitzer
  var JV = null;
  function butlerInit() {
    var faeden = [];
    for (var i = 0; i < 95; i++) {   // zufällige Großkreis-Bögen auf der Kugel
      var u = zufall(i * 3.1) * Math.PI * 2, v = Math.acos(2 * zufall(i * 5.7) - 1);
      var ax = [Math.sin(v) * Math.cos(u), Math.cos(v), Math.sin(v) * Math.sin(u)];
      var h = Math.abs(ax[1]) < 0.9 ? [0, 1, 0] : [1, 0, 0];
      var e1 = [ax[1] * h[2] - ax[2] * h[1], ax[2] * h[0] - ax[0] * h[2], ax[0] * h[1] - ax[1] * h[0]], n1 = Math.hypot(e1[0], e1[1], e1[2]);
      e1 = e1.map(function (q) { return q / n1; });
      var e2 = [ax[1] * e1[2] - ax[2] * e1[1], ax[2] * e1[0] - ax[0] * e1[2], ax[0] * e1[1] - ax[1] * e1[0]];
      faeden.push({ e1: e1, e2: e2, a0: zufall(i + 11) * Math.PI * 2, len: 0.6 + zufall(i + 13) * 2.4, r: 0.96 + zufall(i + 17) * 0.08,
                    hell: 0.4 + zufall(i + 19) * 0.6, v: (zufall(i + 23) - 0.5) * 0.5 });
    }
    var pkte = [];
    for (var j = 0; j < 520; j++) { var yy = 1 - (j / 519) * 2, rr = Math.sqrt(1 - yy * yy), w = j * 2.39996; pkte.push([Math.cos(w) * rr, yy, Math.sin(w) * rr, zufall(j + 99)]); }
    return { faeden: faeden, pkte: pkte, funken: [] };
  }
  MALEN.butler = function (c, g, t, p) {
    if (!JV) { JV = butlerInit(); }
    c.clearRect(0, 0, g, g);
    c.globalCompositeOperation = "lighter";
    var cx = g / 2, cy = g / 2, R = g * 0.31 * (1 + p * 0.04), ry = t * 0.28, rx = 0.38 + Math.sin(t * 0.2) * 0.05;
    var cY = Math.cos(ry), sY = Math.sin(ry), cX = Math.cos(rx), sX = Math.sin(rx);
    var proj = function (q) { var x = q[0] * cY + q[2] * sY, z = -q[0] * sY + q[2] * cY, y = q[1] * cX - z * sX; z = q[1] * sX + z * cX; return [cx + x * R, cy + y * R, (z + 1) / 2]; };
    c.globalAlpha = 0.35 + p * 0.3; c.drawImage(glanz("255,140,20"), cx - R * 1.8, cy - R * 1.8, R * 3.6, R * 3.6); c.globalAlpha = 1;
    // Lichtfäden: erst breit und schwach (Schein), dann dünn und hell
    JV.faeden.forEach(function (f) {
      var pts = [], st = 26;
      for (var s = 0; s <= st; s++) { var w = f.a0 + t * f.v + f.len * s / st, cw = Math.cos(w) * f.r, sw = Math.sin(w) * f.r;
        pts.push(proj([f.e1[0] * cw + f.e2[0] * sw, f.e1[1] * cw + f.e2[1] * sw, f.e1[2] * cw + f.e2[2] * sw])); }
      for (var s2 = 1; s2 < pts.length; s2++) {
        var a = pts[s2 - 1], b = pts[s2], d = (a[2] + b[2]) / 2, hell = f.hell * (0.15 + d * 0.85);
        c.strokeStyle = "rgba(255,160,40," + (hell * 0.18) + ")"; c.lineWidth = 3.2; c.beginPath(); c.moveTo(a[0], a[1]); c.lineTo(b[0], b[1]); c.stroke();
        c.strokeStyle = "rgba(255," + Math.round(190 + d * 50) + "," + Math.round(90 + d * 90) + "," + (hell * 0.85) + ")"; c.lineWidth = 0.7 + d * 0.5;
        c.beginPath(); c.moveTo(a[0], a[1]); c.lineTo(b[0], b[1]); c.stroke();
      }
    });
    // Glitzerpunkte
    var gl = glanz("255,210,120");
    JV.pkte.forEach(function (q) { var pp = proj(q); if (pp[2] < 0.35) { return; } var bl = Math.sin(t * 4 + q[3] * 40);
      if (bl > 0.6) { c.globalAlpha = (bl - 0.6) * 2 * pp[2]; c.drawImage(gl, pp[0] - 5, pp[1] - 5, 10, 10); }
      c.globalAlpha = 0.5 * pp[2]; c.fillStyle = "#ffd890"; c.fillRect(pp[0] - 0.6, pp[1] - 0.6, 1.2, 1.2); });
    c.globalAlpha = 1;
    // gekippte Außenringe mit Strichmarken (HUD)
    for (var k = 0; k < 3; k++) {
      c.save(); c.translate(cx, cy); c.rotate(-0.5 + k * 0.55 + t * (k % 2 ? -0.06 : 0.04)); c.scale(1, 0.22 + k * 0.12);
      var rr = R * (1.22 + k * 0.13), a0 = t * (0.5 - k * 0.3) + k;
      c.strokeStyle = "rgba(255,180,60," + (0.45 + p * 0.3) + ")"; c.lineWidth = 1.4; c.beginPath(); c.arc(0, 0, rr, a0, a0 + Math.PI * 1.3); c.stroke();
      c.strokeStyle = "rgba(255,200,110,.5)"; c.lineWidth = 1;
      for (var m = 0; m < 48; m++) { var w2 = a0 + m / 48 * Math.PI * 1.3; c.beginPath(); c.moveTo(Math.cos(w2) * rr, Math.sin(w2) * rr); c.lineTo(Math.cos(w2) * (rr + (m % 4 ? 3 : 7)), Math.sin(w2) * (rr + (m % 4 ? 3 : 7))); c.stroke(); }
      c.drawImage(gl, Math.cos(a0 + Math.PI * 1.3) * rr - 8, Math.sin(a0 + Math.PI * 1.3) * rr - 8, 16, 16);
      c.restore();
    }
    // strahlendes Auge im Kern: Iris-Ring, Pupille, Strahlen
    var ox = cx - R * 0.08, oy = cy - R * 0.04, kern = 0.85 + p * 0.5 + Math.sin(t * 2.2) * 0.05;
    c.strokeStyle = "rgba(255,210,120," + (0.5 + p * 0.4) + ")"; c.lineWidth = 2; c.beginPath(); c.arc(ox, oy, R * 0.2 * kern, 0, Math.PI * 2); c.stroke();
    c.lineWidth = 0.8; c.setLineDash([3, 4]); c.beginPath(); c.arc(ox, oy, R * 0.32 * kern, t, t + Math.PI * 2); c.stroke(); c.setLineDash([]);
    for (var r2 = 0; r2 < 16; r2++) { var w3 = r2 / 16 * Math.PI * 2 + t * 0.3; c.strokeStyle = "rgba(255,220,150,.35)"; c.lineWidth = 0.8;
      c.beginPath(); c.moveTo(ox + Math.cos(w3) * R * 0.22, oy + Math.sin(w3) * R * 0.22); c.lineTo(ox + Math.cos(w3) * R * (0.5 + zufall(r2) * 0.3), oy + Math.sin(w3) * R * (0.5 + zufall(r2) * 0.3)); c.stroke(); }
    c.drawImage(glanz("255,250,230"), ox - R * 0.35 * kern, oy - R * 0.35 * kern, R * 0.7 * kern, R * 0.7 * kern);
    c.drawImage(glanz("255,250,230"), ox - R * 0.12, oy - R * 0.12, R * 0.24, R * 0.24);
    c.globalAlpha = 0.7; c.drawImage(glanz("255,190,80"), ox - R * 1.5, oy - 2 - p * 2, R * 3, 4 + p * 4);                 // Lichtstreifen
    c.save(); c.translate(ox, oy); c.rotate(-0.6); c.drawImage(glanz("255,200,100"), -R * 0.9, -1.5, R * 1.8, 3); c.restore();
    c.globalAlpha = 1;
    // Funken fliegen davon
    if (JV.funken.length < 36 && Math.random() < 0.25 + p) { var fw = Math.random() * Math.PI * 2; JV.funken.push({ x: Math.cos(fw) * R, y: Math.sin(fw) * R, vx: Math.cos(fw) * 1.1, vy: Math.sin(fw) * 1.1, l: 1 }); }
    JV.funken = JV.funken.filter(function (f) { f.x += f.vx; f.y += f.vy; f.l -= 0.022; c.globalAlpha = Math.max(0, f.l); c.drawImage(gl, cx + f.x - 4, cy + f.y - 4, 8, 8); return f.l > 0; });
    c.globalAlpha = 1;
    leuchten(c, g, 0.6);
    c.globalCompositeOperation = "source-over";
  };

  // 🔵 Nova: blaue Wellenringe, Frequenz-Strahlen im Kreis
  MALEN.nova = function (c, g, t, p, f) {
    c.clearRect(0, 0, g, g);
    var cx = g / 2, cy = g / 2;
    c.globalCompositeOperation = "lighter";
    for (var r = 0; r < 5; r++) {
      var rad = ((t * 40 + r * 30) % 150);
      c.strokeStyle = "rgba(80,180,255," + (0.5 * (1 - rad / 150)) + ")"; c.lineWidth = 2;
      c.beginPath(); c.arc(cx, cy, rad, 0, Math.PI * 2); c.stroke();
    }
    for (var i = 0; i < 48; i++) {
      var w = i / 48 * Math.PI * 2 - Math.PI / 2, v = (f[(i % 24) + 2] || 0) / 255, l1 = 40, l2 = 40 + 10 + v * 70;
      c.strokeStyle = "rgba(120,210,255," + (0.35 + v * 0.65) + ")"; c.lineWidth = 3;
      c.beginPath(); c.moveTo(cx + Math.cos(w) * l1, cy + Math.sin(w) * l1); c.lineTo(cx + Math.cos(w) * l2, cy + Math.sin(w) * l2); c.stroke();
    }
    var kern = c.createRadialGradient(cx, cy, 0, cx, cy, 34);
    kern.addColorStop(0, "rgba(220,245,255,.95)"); kern.addColorStop(1, "rgba(40,140,255," + (0.15 + p * 0.5) + ")");
    c.fillStyle = kern; c.beginPath(); c.arc(cx, cy, 30 + p * 6, 0, Math.PI * 2); c.fill();
    c.globalCompositeOperation = "source-over";
  };

  // 👁 Argus: rotes Kamera-Auge in Metallfassung
  MALEN.argus = function (c, g, t, p) {
    c.clearRect(0, 0, g, g);
    var cx = g / 2, cy = g / 2;
    c.globalCompositeOperation = "lighter"; c.globalAlpha = 0.35 + p * 0.4; c.drawImage(glanz("255,40,20"), -g * 0.1, -g * 0.1, g * 1.2, g * 1.2);
    c.globalAlpha = 1; c.globalCompositeOperation = "source-over";
    var m = c.createRadialGradient(cx - 30, cy - 30, 10, cx, cy, 110);
    m.addColorStop(0, "#9a9a9a"); m.addColorStop(0.5, "#3a3a3a"); m.addColorStop(1, "#111");
    c.fillStyle = m; c.beginPath(); c.arc(cx, cy, 100, 0, Math.PI * 2); c.fill();
    c.fillStyle = "#000"; c.beginPath(); c.arc(cx, cy, 78, 0, Math.PI * 2); c.fill();
    var r = 34 + p * 12 + Math.sin(t * 1.3) * 2;
    var lin = c.createRadialGradient(cx, cy, 2, cx, cy, r * 2.1);
    lin.addColorStop(0, "#fff4d0"); lin.addColorStop(0.12, "#ffd24a"); lin.addColorStop(0.3, "#ff2200"); lin.addColorStop(0.75, "rgba(120,0,0,.6)"); lin.addColorStop(1, "rgba(60,0,0,0)");
    c.fillStyle = lin; c.beginPath(); c.arc(cx, cy, r * 2.1, 0, Math.PI * 2); c.fill();
    c.fillStyle = "rgba(255,255,255,.55)"; c.beginPath(); c.ellipse(cx - 28, cy - 34, 16, 7, -0.6, 0, Math.PI * 2); c.fill();
    c.strokeStyle = "rgba(255,255,255,.08)"; c.lineWidth = 1;
    for (var k = 0; k < 6; k++) { c.beginPath(); c.arc(cx, cy, 80 + k * 3, 0, Math.PI * 2); c.stroke(); }
  };

  // 🟢 Agent: grüner Zeichenregen mit Schwingungslinie
  var REGEN = null;
  MALEN.agent = function (c, g, t, p, f) {
    c.globalCompositeOperation = "destination-out"; c.fillStyle = "rgba(0,0,0,.3)"; c.fillRect(0, 0, g, g); c.globalCompositeOperation = "source-over";
    var spalten = 18, b = g / spalten;
    if (!REGEN || REGEN.length !== spalten) { REGEN = []; for (var i = 0; i < spalten; i++) { REGEN.push(zufall(i) * g); } }
    c.font = "bold " + Math.round(b * 0.9) + "px monospace";
    for (var s = 0; s < spalten; s++) {
      REGEN[s] += (1.5 + zufall(s + 2) * 2.5) * (1 + p * 2);
      if (REGEN[s] > g + 60) { REGEN[s] = -zufall(s + t) * 80; }
      var ch = String.fromCharCode(0x30A0 + Math.floor(zufall(s * 7 + Math.floor(t * 8)) * 90));
      c.fillStyle = "#d8ffe0"; c.fillText(ch, s * b, REGEN[s]);
      c.fillStyle = "rgba(90,255,140,.95)"; c.fillText(String.fromCharCode(0x30A0 + Math.floor(zufall(s + Math.floor(t * 5)) * 90)), s * b, REGEN[s] - b);
    }
    c.strokeStyle = "rgba(160,255,190," + (0.5 + p * 0.5) + ")"; c.lineWidth = 2; c.beginPath();
    for (var x = 0; x <= 32; x++) { var v = ((f[x + 2] || 0) / 255) * (x % 2 ? 1 : -1); c.lineTo(x / 32 * g, g / 2 + v * 50); }
    c.stroke();
  };

  // 🤖 Pixel: kleiner Roboter mit Bildschirm-Gesicht
  MALEN.pixel = function (c, g, t, p) {
    c.clearRect(0, 0, g, g);
    var cx = g / 2, cy = g / 2 + 10, h = Math.sin(t * 4) * 3;
    c.fillStyle = "#c9d6e3"; c.beginPath(); c.roundRect(cx - 80, cy - 70 + h, 160, 130, 26); c.fill();
    c.fillStyle = "#102030"; c.beginPath(); c.roundRect(cx - 66, cy - 56 + h, 132, 102, 16); c.fill();
    c.strokeStyle = "#c9d6e3"; c.lineWidth = 5; c.beginPath(); c.moveTo(cx, cy - 70 + h); c.lineTo(cx, cy - 96 + h); c.stroke();
    c.fillStyle = Math.sin(t * 6) > 0 ? "#ff4f6d" : "#ffd24a"; c.beginPath(); c.arc(cx, cy - 100 + h, 8, 0, Math.PI * 2); c.fill();
    var blink = (t % 3.1) < 0.14, px = 8;
    c.fillStyle = "#7fe3ff";
    [-32, 32].forEach(function (dx) {
      if (blink) { c.fillRect(cx + dx - 14, cy - 18 + h, 28, 5); return; }
      for (var yy = 0; yy < 3; yy++) { for (var xx = 0; xx < 3; xx++) { if (!(yy === 0 && xx !== 1 && p > 0.5)) { c.fillRect(cx + dx - 12 + xx * px, cy - 30 + yy * px + h, px - 1, px - 1); } } }
    });
    var mw = 4 + Math.round(p * 6);
    for (var m = -mw; m < mw; m++) { c.fillRect(cx + m * 5, cy + 16 + h - (p > 0.2 && Math.abs(m) < mw - 1 ? 6 : 0), 4, p > 0.2 && Math.abs(m) < mw - 1 ? 12 : 4); }
    c.fillStyle = "#ff8fb0"; c.globalAlpha = 0.5; c.beginPath(); c.arc(cx - 52, cy + 8 + h, 8, 0, Math.PI * 2); c.arc(cx + 52, cy + 8 + h, 8, 0, Math.PI * 2); c.fill(); c.globalAlpha = 1;
  };

  // ================= 26.11.2026: 10 weitere Assistenten (eigene Zeichnungen im Stil bekannter Film-KIs, keine Filmbilder) =========
  function rund(c, x, y, w, h, r) { c.beginPath(); c.roundRect(x, y, w, h, r); }

  // Auto-KI: rotes LED-Lauflicht mit Nachleuchten + 3 Sprach-Balken
  var KT = { spur: [] };
  MALEN.autoki = function (c, g, t, p, f) {
    c.clearRect(0, 0, g, g);
    var n = 8, bw = g * 0.085, gap = g * 0.018, x0 = (g - n * bw - (n - 1) * gap) / 2, y = g * 0.27;
    var pos = (Math.sin(t * 2.6) + 1) / 2 * (n - 1);
    KT.spur.push(pos); if (KT.spur.length > 14) { KT.spur.shift(); }
    for (var i = 0; i < n; i++) {
      var h = 0; KT.spur.forEach(function (q, k) { h = Math.max(h, Math.max(0, 1 - Math.abs(q - i)) * (k + 1) / KT.spur.length); });
      c.fillStyle = "rgba(60,0,0,.9)"; rund(c, x0 + i * (bw + gap), y, bw, g * 0.07, 4); c.fill();
      if (h > 0.02) { c.fillStyle = "rgba(255," + Math.round(30 + 60 * h) + ",20," + h + ")"; rund(c, x0 + i * (bw + gap), y, bw, g * 0.07, 4); c.fill();
        c.globalCompositeOperation = "lighter"; c.globalAlpha = h * 0.7; c.drawImage(glanz("255,30,10"), x0 + i * (bw + gap) - bw, y - bw, bw * 3, g * 0.07 + bw * 2); c.globalAlpha = 1; c.globalCompositeOperation = "source-over"; }
    }
    var bx = [g * 0.34, g * 0.5, g * 0.66];
    bx.forEach(function (x, k) {
      var v = Math.min(1, ((f[4 + k * 6] || 0) / 255) * 1.3 + p * 0.3), hh = g * 0.06 + v * g * (k === 1 ? 0.42 : 0.32);
      for (var s = 0; s < hh; s += 7) { var a = 0.45 + 0.55 * (1 - s / (g * 0.5)); c.fillStyle = "rgba(255,40,30," + a + ")";
        c.fillRect(x - g * 0.045, g * 0.66 - s / 2 - 3, g * 0.09, 4); c.fillRect(x - g * 0.045, g * 0.66 + s / 2 - 1, g * 0.09, 4); }
    });
    c.strokeStyle = "rgba(255,60,40,.35)"; c.lineWidth = 1; rund(c, g * 0.22, g * 0.4, g * 0.56, g * 0.52, 10); c.stroke();
  };

  // Bordrechner: schwarze Linse, Chromring, tiefroter Ring, glühendes gelb-weißes Zentrum (flackert mit der Lautstärke)
  MALEN.bordrechner = function (c, g, t, p) {
    c.clearRect(0, 0, g, g);
    var cx = g / 2, cy = g / 2;
    var chrom = c.createLinearGradient(cx - 100, cy - 100, cx + 100, cy + 100);
    chrom.addColorStop(0, "#f4f4f4"); chrom.addColorStop(0.35, "#8a8a8a"); chrom.addColorStop(0.55, "#e0e0e0"); chrom.addColorStop(1, "#3a3a3a");
    c.fillStyle = chrom; c.beginPath(); c.arc(cx, cy, g * 0.42, 0, Math.PI * 2); c.fill();
    c.fillStyle = "#050505"; c.beginPath(); c.arc(cx, cy, g * 0.37, 0, Math.PI * 2); c.fill();
    var hell = 0.55 + p * 0.9 + (Math.random() - 0.5) * 0.08 * p;
    var r = c.createRadialGradient(cx, cy, 1, cx, cy, g * 0.33);
    r.addColorStop(0, "rgba(255,255,230," + Math.min(1, hell) + ")"); r.addColorStop(0.08, "rgba(255,230,90," + Math.min(1, hell) + ")");
    r.addColorStop(0.22, "rgba(255,60,0," + Math.min(1, 0.7 + p * 0.3) + ")"); r.addColorStop(0.55, "rgba(230,0,0,.75)"); r.addColorStop(1, "rgba(80,0,0,0)");
    c.fillStyle = r; c.beginPath(); c.arc(cx, cy, g * 0.33, 0, Math.PI * 2); c.fill();
    c.strokeStyle = "rgba(230,0,0,.55)"; c.lineWidth = 2; c.beginPath(); c.arc(cx, cy, g * 0.3, 0, Math.PI * 2); c.stroke();
    c.fillStyle = "rgba(255,255,255,.35)"; c.beginPath(); c.ellipse(cx - g * 0.12, cy - g * 0.15, g * 0.08, g * 0.03, -0.7, 0, Math.PI * 2); c.fill();
  };

  // Labor-KI-Stil: mechanische Blende aus Lamellen – öffnet sich beim Sprechen, gelb-oranger Kern
  MALEN.laborki = function (c, g, t, p) {
    c.clearRect(0, 0, g, g);
    var cx = g / 2, cy = g / 2, R = g * 0.4, auf = 0.25 + p * 0.65;
    c.fillStyle = "#1c1c1c"; c.beginPath(); c.arc(cx, cy, R + 8, 0, Math.PI * 2); c.fill();
    c.globalCompositeOperation = "lighter"; c.globalAlpha = 0.6 + p * 0.4;
    c.drawImage(glanz("255,170,0"), cx - R * 0.9, cy - R * 0.9, R * 1.8, R * 1.8); c.globalAlpha = 1; c.globalCompositeOperation = "source-over";
    c.fillStyle = "#ffaa00"; c.beginPath(); c.arc(cx, cy, R * 0.18, 0, Math.PI * 2); c.fill();
    var n = 8, innen = R * auf * 0.8;
    for (var i = 0; i < n; i++) {
      var w = i / n * Math.PI * 2 + t * 0.15 + auf * 0.8;
      c.save(); c.translate(cx, cy); c.rotate(w);
      var gr = c.createLinearGradient(0, 0, R, 0); gr.addColorStop(0, "#d9d9d9"); gr.addColorStop(1, "#6f6f6f");
      c.fillStyle = gr; c.strokeStyle = "#222"; c.lineWidth = 1.5;
      c.beginPath(); c.moveTo(innen, 0); c.lineTo(R, -R * 0.45); c.arc(0, 0, R, -0.45, 0.42); c.lineTo(innen * Math.cos(0.8), innen * Math.sin(0.8)); c.closePath(); c.fill(); c.stroke();
      c.restore();
    }
    c.strokeStyle = "#8c8c8c"; c.lineWidth = 6; c.beginPath(); c.arc(cx, cy, R + 4, 0, Math.PI * 2); c.stroke();
  };

  // Konsole-Stil: abgerundete Balken in Blau/Violett/Apricot + Oszilloskop-Sinuslinie
  MALEN.konsole = function (c, g, t, p, f) {
    c.clearRect(0, 0, g, g);
    c.fillStyle = "#000"; rund(c, g * 0.06, g * 0.12, g * 0.88, g * 0.76, 18); c.fill();
    var farben = ["#5599ff", "#9977cc", "#ff9966", "#cc6699", "#ffcc99"];
    c.fillStyle = "#ff9966"; rund(c, g * 0.08, g * 0.14, g * 0.16, g * 0.36, [24, 0, 0, 0]); c.fill();
    c.fillStyle = "#5599ff"; rund(c, g * 0.08, g * 0.52, g * 0.16, g * 0.34, [0, 0, 0, 24]); c.fill();
    c.fillStyle = "#9977cc"; c.fillRect(g * 0.26, g * 0.14, g * 0.66, g * 0.05);
    c.fillStyle = "#ffcc99"; c.fillRect(g * 0.26, g * 0.81, g * 0.42, g * 0.05); c.fillStyle = "#cc6699"; c.fillRect(g * 0.7, g * 0.81, g * 0.22, g * 0.05);
    for (var i = 0; i < 5; i++) { var v = (f[3 + i * 5] || 0) / 255; c.fillStyle = farben[i]; rund(c, g * 0.3 + i * g * 0.12, g * 0.68 - v * g * 0.16, g * 0.09, g * 0.04 + v * g * 0.16, 6); c.fill(); }
    c.strokeStyle = "#5599ff"; c.lineWidth = 2; c.beginPath();
    for (var x = 0; x <= 60; x++) { var xx = g * 0.28 + x / 60 * g * 0.62; c.lineTo(xx, g * 0.36 + Math.sin(x * 0.45 + t * 7) * g * (0.02 + p * 0.1)); }
    c.stroke();
    c.fillStyle = "#ff9966"; c.font = "bold 10px sans-serif"; c.fillText("FAMILIE " + (47000 + Math.floor(t * 10) % 1000), g * 0.3, g * 0.27);
  };

  // Kasten-Stil: monolithische eisblaue Blöcke, die wie Klapp-Segmente im Takt aufleuchten
  MALEN.kasten = function (c, g, t, p, f) {
    c.clearRect(0, 0, g, g);
    var n = 4, bw = g * 0.15, x0 = (g - n * bw - 3 * g * 0.03) / 2;
    for (var i = 0; i < n; i++) {
      var v = (f[3 + i * 7] || 0) / 255, x = x0 + i * (bw + g * 0.03), kipp = Math.sin(t * 1.3 + i) * 2;
      var gr = c.createLinearGradient(x, 0, x + bw, 0); gr.addColorStop(0, "#9aa8b5"); gr.addColorStop(0.5, "#d8e6f3"); gr.addColorStop(1, "#7d8a96");
      c.fillStyle = gr; c.fillRect(x, g * 0.12 + kipp, bw, g * 0.76);
      for (var s = 0; s < 8; s++) { var an = v * 8 > s; c.fillStyle = an ? "rgba(235,248,255," + (0.6 + p * 0.4) + ")" : "rgba(40,55,70,.55)"; c.fillRect(x + bw * 0.18, g * 0.2 + s * g * 0.07 + kipp, bw * 0.64, g * 0.045); }
    }
  };

  // Cyborg-Stil: rotes HUD-Fadenkreuz, Scanlines, Telemetrie, gezackte Wellenlinie
  MALEN.cyborg = function (c, g, t, p, f) {
    c.clearRect(0, 0, g, g);
    c.fillStyle = "rgba(60,0,0,.55)"; c.beginPath(); c.arc(g / 2, g / 2, g * 0.48, 0, Math.PI * 2); c.fill();
    c.strokeStyle = "#cc0000"; c.lineWidth = 1.5; var cx = g / 2, cy = g * 0.42;
    c.beginPath(); c.arc(cx, cy, g * 0.16, 0, Math.PI * 2); c.moveTo(cx - g * 0.3, cy); c.lineTo(cx - g * 0.06, cy); c.moveTo(cx + g * 0.06, cy); c.lineTo(cx + g * 0.3, cy);
    c.moveTo(cx, cy - g * 0.3); c.lineTo(cx, cy - g * 0.06); c.moveTo(cx, cy + g * 0.06); c.lineTo(cx, cy + g * 0.22); c.stroke();
    for (var k = -6; k <= 6; k++) { c.beginPath(); c.moveTo(cx + k * g * 0.04, cy + g * 0.17); c.lineTo(cx + k * g * 0.04, cy + g * (k % 3 ? 0.185 : 0.2)); c.stroke(); }
    c.fillStyle = "#ff2020"; c.font = "bold 9px monospace";
    ["ANALYSE ...", "ZIEL: FAMILIE", "STATUS " + (p > 0.3 ? "SPRICHT" : "BEREIT"), "PEGEL " + Math.round(p * 100) + "%"].forEach(function (z, i) { c.fillText(z, g * 0.08, g * 0.12 + i * 11); });
    c.strokeStyle = "#ff1a1a"; c.lineWidth = 2; c.beginPath();
    for (var x = 0; x <= 40; x++) { var v = ((f[(x % 30) + 2] || 0) / 255) * (x % 2 ? 1 : -1); c.lineTo(g * 0.1 + x / 40 * g * 0.8, g * 0.78 + v * g * 0.12); }
    c.stroke();
    c.fillStyle = "rgba(0,0,0,.25)"; for (var y = 0; y < g; y += 3) { c.fillRect(0, y, g, 1); }
  };

  // Roboter-Stil: kantige glühende Augen- und Kiefer-Konturen in Crimson, blitzen bei Betonung
  MALEN.roboter = function (c, g, t, p) {
    c.clearRect(0, 0, g, g);
    var cx = g / 2, cy = g / 2, blitz = 0.55 + p * 0.9;
    c.strokeStyle = "rgba(160,160,170,.8)"; c.lineWidth = 2;
    c.beginPath(); c.moveTo(cx - g * 0.3, cy - g * 0.25); c.lineTo(cx, cy - g * 0.38); c.lineTo(cx + g * 0.3, cy - g * 0.25); c.lineTo(cx + g * 0.33, cy + g * 0.05);
    c.lineTo(cx + g * 0.18, cy + g * 0.34); c.lineTo(cx - g * 0.18, cy + g * 0.34); c.lineTo(cx - g * 0.33, cy + g * 0.05); c.closePath(); c.stroke();
    c.globalCompositeOperation = "lighter";
    [-1, 1].forEach(function (s) {
      c.fillStyle = "rgba(255,42,42," + Math.min(1, blitz) + ")"; c.beginPath();
      c.moveTo(cx + s * g * 0.05, cy - g * 0.07); c.lineTo(cx + s * g * 0.25, cy - g * 0.13); c.lineTo(cx + s * g * 0.2, cy - g * 0.03); c.closePath(); c.fill();
      c.globalAlpha = Math.min(1, blitz) * 0.8; c.drawImage(glanz("255,40,40"), cx + s * g * 0.15 - g * 0.15, cy - g * 0.22, g * 0.3, g * 0.3); c.globalAlpha = 1;
    });
    var kiefer = p * g * 0.06;
    c.strokeStyle = "rgba(255,42,42," + Math.min(1, 0.5 + p) + ")"; c.lineWidth = 2.5; c.beginPath();
    c.moveTo(cx - g * 0.16, cy + g * 0.14); c.lineTo(cx - g * 0.06, cy + g * 0.18 + kiefer); c.lineTo(cx + g * 0.06, cy + g * 0.18 + kiefer); c.lineTo(cx + g * 0.16, cy + g * 0.14);
    for (var z = -3; z <= 3; z++) { c.moveTo(cx + z * g * 0.035, cy + g * 0.15); c.lineTo(cx + z * g * 0.035, cy + g * 0.19 + kiefer * 0.6); }
    c.stroke(); c.globalCompositeOperation = "source-over";
  };

  // Großrechner-Stil: grüner Röhrenmonitor mit Scanlines, Block-Cursor, eckiger 70er-Pegelanzeige
  MALEN.grossrechner = function (c, g, t, p, f) {
    c.clearRect(0, 0, g, g);
    c.fillStyle = "#031a08"; rund(c, g * 0.06, g * 0.08, g * 0.88, g * 0.84, 22); c.fill();
    c.fillStyle = "#33ff66"; c.font = "bold 11px monospace";
    ["INTERFACE 2037", "FAMILIEN-KALENDER", "> NACHRICHT EMPFANGEN", "> AUSGABE LÄUFT"].forEach(function (z, i) { c.fillText(z, g * 0.12, g * 0.2 + i * 15); });
    if (Math.floor(t * 2.5) % 2) { c.fillRect(g * 0.12 + 17 * 6.6, g * 0.2 + 3 * 15 - 10, 7, 12); }
    for (var i = 0; i < 12; i++) { var v = (f[2 + i * 2] || 0) / 255, h = Math.round(v * 8);
      for (var s = 0; s < 8; s++) { c.fillStyle = s < h ? "#33ff66" : "rgba(51,255,102,.12)"; c.fillRect(g * 0.13 + i * g * 0.062, g * 0.82 - s * g * 0.04, g * 0.045, g * 0.03); } }
    c.fillStyle = "rgba(0,0,0,.35)"; for (var y = 0; y < g; y += 3) { c.fillRect(0, y, g, 1.2); }
    c.globalCompositeOperation = "lighter"; c.globalAlpha = 0.12 + p * 0.1; c.drawImage(glanz("51,255,102"), 0, 0, g, g); c.globalAlpha = 1; c.globalCompositeOperation = "source-over";
  };

  // Protokoll-Roboter-Stil: zwei goldene Fotorezeptor-Ringe mit Speichen, pulsieren bei hektischer Sprache
  MALEN.protokoll = function (c, g, t, p) {
    c.clearRect(0, 0, g, g);
    var puls = 1 + p * 0.12 * Math.sin(t * 30);
    [-1, 1].forEach(function (s) {
      var cx = g / 2 + s * g * 0.2, cy = g * 0.45, R = g * 0.15 * puls;
      var gr = c.createRadialGradient(cx - R * 0.3, cy - R * 0.3, 2, cx, cy, R * 1.3);
      gr.addColorStop(0, "#fff3a0"); gr.addColorStop(0.5, "#ffd700"); gr.addColorStop(1, "#8a6a00");
      c.fillStyle = gr; c.beginPath(); c.arc(cx, cy, R * 1.25, 0, Math.PI * 2); c.fill();
      c.fillStyle = "#1a1200"; c.beginPath(); c.arc(cx, cy, R * 0.85, 0, Math.PI * 2); c.fill();
      c.strokeStyle = "rgba(255,215,0,.8)"; c.lineWidth = 1.4;
      for (var k = 0; k < 12; k++) { var w = k / 12 * Math.PI * 2 + t * 0.3 * s; c.beginPath(); c.moveTo(cx + Math.cos(w) * R * 0.3, cy + Math.sin(w) * R * 0.3); c.lineTo(cx + Math.cos(w) * R * 0.8, cy + Math.sin(w) * R * 0.8); c.stroke(); }
      c.globalCompositeOperation = "lighter"; c.globalAlpha = 0.6 + p * 0.4; c.drawImage(glanz("255,230,120"), cx - R * 0.5, cy - R * 0.5, R, R); c.globalAlpha = 1; c.globalCompositeOperation = "source-over";
    });
    c.fillStyle = "#b8960a"; rund(c, g * 0.38, g * 0.72, g * 0.24, g * 0.04 + p * g * 0.05, 6); c.fill();
  };

  // Juwel-Stil: schwebende cyanblaue Partikel-Kugel mit Daten-Ringen und Hologramm-Flimmern
  var GD = null;
  // 14-e Riese (erfunden): warme Pfanne, Bohnen hüpfen mit der Lautstärke, Dampf steigt auf – bewusst wenig Zeichenarbeit
  MALEN.riese = function (c, g, t, p) {
    c.clearRect(0, 0, g, g);
    var cx = g / 2, cy = g * 0.58, r = g * 0.3;
    c.fillStyle = "rgba(255,140,40," + (0.25 + p * 0.35) + ")"; c.beginPath(); c.arc(cx, cy, r * 1.25, 0, Math.PI * 2); c.fill();
    c.strokeStyle = "#5a3a22"; c.lineWidth = g * 0.05; c.beginPath(); c.moveTo(cx + r * 0.9, cy); c.lineTo(cx + r * 1.9, cy - r * 0.35); c.stroke();
    c.fillStyle = "#2b2b2b"; c.beginPath(); c.arc(cx, cy, r, 0, Math.PI * 2); c.fill();
    c.fillStyle = "#8a3b12"; c.beginPath(); c.arc(cx, cy, r * 0.82, 0, Math.PI * 2); c.fill();
    c.fillStyle = "#d9772b";
    for (var i = 0; i < 9; i++) {
      var w = i * 2.4, rr = r * (0.2 + (i % 3) * 0.2), hop = Math.abs(Math.sin(t * 0.009 + i * 1.7)) * p * g * 0.09;
      c.beginPath(); c.ellipse(cx + Math.cos(w) * rr, cy + Math.sin(w) * rr * 0.6 - hop, g * 0.035, g * 0.024, w, 0, Math.PI * 2); c.fill();
    }
    c.strokeStyle = "rgba(255,255,255," + (0.35 + p * 0.5) + ")"; c.lineWidth = 2;
    for (var k = -1; k <= 1; k++) {
      c.beginPath(); for (var y = 0; y <= 10; y++) { c.lineTo(cx + k * g * 0.1 + Math.sin(t * 0.004 + y * 0.8 + k) * g * 0.02, cy - r * 1.05 - y * g * 0.018); } c.stroke();
    }
  };

  MALEN.juwel = function (c, g, t, p) {
    if (!GD) { GD = []; for (var i = 0; i < 420; i++) { var y = 1 - (i / 419) * 2, r = Math.sqrt(1 - y * y), w = i * 2.39996; GD.push([Math.cos(w) * r, y, Math.sin(w) * r]); } }
    c.clearRect(0, 0, g, g);
    var cx = g / 2, cy = g / 2 + Math.sin(t * 1.2) * 4, R = g * 0.3 * (1 + p * 0.06), ry = t * 0.5, cY = Math.cos(ry), sY = Math.sin(ry), flim = 0.85 + 0.15 * Math.sin(t * 23);
    c.globalCompositeOperation = "lighter";
    // 27.11.2026 (Papa: „Juwel kräftiger in der Farbe“ – ohne dunklen Hof war sie zu blass): satteres Blau, größere Punkte
    c.globalAlpha = 0.6 + p * 0.3; c.drawImage(glanz("0,150,255"), cx - R * 1.6, cy - R * 1.6, R * 3.2, R * 3.2); c.globalAlpha = 1;
    c.globalCompositeOperation = "source-over";
    GD.forEach(function (q) { var x = q[0] * cY + q[2] * sY, z = -q[0] * sY + q[2] * cY, d = (z + 1) / 2;
      c.fillStyle = "rgba(" + Math.round(d * 30) + "," + Math.round(80 + d * 120) + "," + Math.round(220 + d * 35) + "," + (0.75 + d * 0.25) * flim + ")";
      c.fillRect(cx + x * R - 1.2, cy + q[1] * R - 1.2, 2.2 + d * 1.6, 2.2 + d * 1.6); });
    for (var k = 0; k < 3; k++) { c.save(); c.translate(cx, cy); c.rotate(t * (0.3 + k * 0.2) * (k % 2 ? -1 : 1)); c.scale(1, 0.3);
      c.strokeStyle = "rgba(0,170,255,.9)"; c.lineWidth = 2; c.setLineDash([5, 6]); c.beginPath(); c.arc(0, 0, R * (1.2 + k * 0.12), 0, Math.PI * 2); c.stroke(); c.setLineDash([]); c.restore(); }
    c.globalCompositeOperation = "source-over";
  };

  window.SPRACHE = { anlass: anlass, probe: probe, spielen: spielen, stopp: stopp };
  // ☀️ Morgen-Briefing: am Wandbildschirm beim ersten Antippen der Seite fragen (der Server sagt es nur einmal am Tag, bis 11 Uhr)
  if (/^(localhost|127\.0\.0\.1)$/.test(location.hostname)) {
    document.addEventListener("pointerdown", function erst() {
      document.removeEventListener("pointerdown", erst, true);
      if (new Date().getHours() < 11) { setTimeout(function () { anlass("morgen"); }, 9500); }   // nach dem Aufwachen des Monitors (5–8 s)
    }, true);
  }
})();

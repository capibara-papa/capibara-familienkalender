// test003: Animierte Hintergründe – 1:1 aus der FamilyOS-App (Flutter, app/lib/hintergrund) in den Browser übertragen.
// ZWECK:          Dieselben Bilder wie in der App: gleiche Motive, Farben, Bewegungen und gleicher „fester Zufall“.
// VERANTWORTUNG:  Nur Zeichnen (Canvas 2D). Bedienung geht vor: Bildrate je Leistungsstufe, Pause bei verstecktem Tab
//                 und während der Bedienung, automatisches Drosseln, wenn der Pi nicht mitkommt.
// AUFBAU:         Eine Datei (maßgeblich). Oben Zeichen-Hilfen (zufall, massstab, lichtfleck, glimmer …), dann die Zeichner
//                 (MALER.<id>), dann Liste PAKETE (alphabetisch) und Steuerung. Szenen mit Bildern: static/hg_bilder/.
//                 25.11.2026: veraltete Teile static/hg/ + werkzeuge/hg_bauen.py und 16 abgeschaltete Zeichner entfernt.
// AUFRUF:         HG.starten(canvas, "weltraum_galaxy", {geschwindigkeit, helligkeit, intensitaet, stufe, schleier}) → stop()
(function () {
  "use strict";
  const TAU = Math.PI * 2;
  const MALER = {};

  // fester „Zufall“ 0…1 – dieselbe Formel wie in der App (paket.dart), also dieselben Positionen
  function zufall(a, b, c) {
    const x = Math.sin(a * 12.9898 + (b || 0) * 78.233 + (c || 0) * 37.719) * 43758.5453;
    return x - Math.floor(x);
  }
  const mod = (a, b) => ((a % b) + b) % b;              // Dart-% (nie negativ)
  const klemm = (v, a, b) => Math.min(b, Math.max(a, v));
  const massstab = (w, h) => klemm(Math.min(w, h) / 1080, 0.2, 2);   // auf Full-HD bezogen

  // Farben wie in Flutter: F(0xAARRGGBB), rgbo(r, g, b, deckkraft), mitA(farbe, deckkraft)
  function F(argb) { return { r: (argb >>> 16) & 255, g: (argb >>> 8) & 255, b: argb & 255, a: ((argb >>> 24) & 255) / 255 }; }
  function rgbo(r, g, b, o) { return { r: r, g: g, b: b, a: klemm(o, 0, 1) }; }
  function mitA(f, a) { return { r: f.r, g: f.g, b: f.b, a: klemm(a, 0, 1) }; }
  function css(f) { return typeof f === "string" ? f : "rgba(" + f.r + "," + f.g + "," + f.b + "," + Math.round(f.a * 1000) / 1000 + ")"; }
  function mischen(a, b, t) {   // Color.lerp
    return { r: Math.round(a.r + (b.r - a.r) * t), g: Math.round(a.g + (b.g - a.g) * t), b: Math.round(a.b + (b.b - a.b) * t), a: a.a + (b.a - a.a) * t };
  }

  function linear(c, x0, y0, x1, y1, farben, stops) {
    const g = c.createLinearGradient(x0, y0, x1, y1);
    farben.forEach((f, i) => g.addColorStop(klemm(stops ? stops[i] : i / (farben.length - 1), 0, 1), css(f)));
    return g;
  }
  function radial(c, cx, cy, r, farben, stops) {
    const g = c.createRadialGradient(cx, cy, 0, cx, cy, Math.max(r, 0.01));
    farben.forEach((f, i) => g.addColorStop(klemm(stops ? stops[i] : i / (farben.length - 1), 0, 1), css(f)));
    return g;
  }
  function flaeche(c, w, h, stil) { c.fillStyle = typeof stil === "object" && stil.r !== undefined ? css(stil) : stil; c.fillRect(0, 0, w, h); }
  function himmel(c, w, h, farben, stops) { flaeche(c, w, h, linear(c, 0, 0, 0, h, farben, stops)); }   // senkrechter Verlauf

  function kreis(c, x, y, r, f) {
    if (r <= 0) return;
    c.fillStyle = css(f); c.beginPath(); c.arc(x, y, r, 0, TAU); c.fill();
  }
  function lichtfleck(c, x, y, r, f) {   // weicher Lichtfleck (radialer Verlauf)
    if (r <= 0 || f.a <= 0) return;
    c.fillStyle = radial(c, x, y, r, [f, mitA(f, 0)]);
    c.beginPath(); c.arc(x, y, r, 0, TAU); c.fill();
  }
  function glimmer(c, x, y, r, f) {      // kleiner Leuchtpunkt ohne Verlauf (zwei einfache Kreise)
    kreis(c, x, y, r, mitA(f, f.a * 0.22));
    kreis(c, x, y, r * 0.45, mitA(f, f.a * 0.55));
  }
  // drawRawPoints: liste = [x0, y0, x1, y1, …]; rund = StrokeCap.round (Kreise), sonst Quadrate
  function punkte(c, liste, f, breite, rund) {
    const r = breite / 2;
    c.fillStyle = css(f);
    if (rund) {
      c.beginPath();
      for (let i = 0; i < liste.length; i += 2) { c.moveTo(liste[i] + r, liste[i + 1]); c.arc(liste[i], liste[i + 1], r, 0, TAU); }
      c.fill();
    } else {
      for (let i = 0; i < liste.length; i += 2) c.fillRect(liste[i] - r, liste[i + 1] - r, breite, breite);
    }
  }
  function linie(c, x0, y0, x1, y1, stil, breite, rund) {
    c.strokeStyle = typeof stil === "object" && stil.r !== undefined ? css(stil) : stil;
    c.lineWidth = breite || 1; c.lineCap = rund ? "round" : "butt";
    c.beginPath(); c.moveTo(x0, y0); c.lineTo(x1, y1); c.stroke();
  }
  function oval(c, cx, cy, bw, bh) { c.beginPath(); c.ellipse(cx, cy, Math.max(bw / 2, 0), Math.max(bh / 2, 0), 0, 0, TAU); }
  function fuellen(c, stil) { c.fillStyle = typeof stil === "object" && stil.r !== undefined ? css(stil) : stil; c.fill(); }
  function ziehen(c, stil, breite, rund) {
    c.strokeStyle = typeof stil === "object" && stil.r !== undefined ? css(stil) : stil;
    c.lineWidth = breite; c.lineCap = rund ? "round" : "butt"; c.lineJoin = rund ? "round" : "miter"; c.stroke();
  }

  // ================= Deep Space (weltraum.dart) =================

  // ================= Farbfluss (ambient.dart) =================

  // ================= Blue Cyber (cyber.dart) =================
  MALER.cyber_blau = function (c, w, h, t, p) {
    const m = massstab(w, h);
    flaeche(c, w, h, radial(c, w / 2, h / 2, Math.max(w, h) * 0.7, [F(0xFF06204A), F(0xFF020B1E)]));
    const raster = 64 * m;
    c.strokeStyle = css(F(0x1A3FA9FF)); c.lineWidth = 1; c.beginPath();
    for (let x = mod(t * 4 * m, raster); x < w; x += raster) { c.moveTo(x, 0); c.lineTo(x, h); }
    for (let y = 0; y < h; y += raster) { c.moveTo(0, y); c.lineTo(w, y); }
    c.stroke();
    const bahnen = klemm(Math.round(14 * p.menge), 4, 22), mb = klemm(m, 0.5, 2);
    for (let i = 0; i < bahnen; i++) {
      const y = Math.floor(zufall(i, 1) * h / raster) * raster;
      const knickX = zufall(i, 2) * w, knickY = y + (zufall(i, 3) < 0.5 ? -raster : raster);
      c.beginPath(); c.moveTo(0, y); c.lineTo(knickX, y); c.lineTo(knickX + raster, knickY); c.lineTo(w, knickY);
      ziehen(c, F(0x332A8CFF), 2 * mb, false);
      const tempo = 0.08 + zufall(i, 4) * 0.12, f = mod(t * tempo + zufall(i, 5), 1), x = f * w;
      const yy = x < knickX ? y : (x < knickX + raster ? y + (knickY - y) * (x - knickX) / raster : knickY);
      linie(c, x - 80 * m, yy, x, yy, linear(c, x - 80 * m, yy, x, yy, [F(0x0038BDF8), F(0xFF7DD3FC)]), 3 * mb, true);
      glimmer(c, x, yy, 14 * m, F(0xAA60C8FF));
    }
    const anzahl = klemm(Math.round(120 * p.menge), 10, 200), l = [];
    for (let i = 0; i < anzahl; i++) {
      l.push(mod(zufall(i, 6) * w + t * (8 + zufall(i, 7) * 18) * m, w), zufall(i, 8) * h + Math.sin(t * 0.6 + i) * 6 * m);
    }
    punkte(c, l, F(0xAA4FB3FF), 3 * mb, false);
  };

  // ================= Kosmos (kosmos.dart): Galaxy, Nebula, Nordlichter, Planeten =================
  function sterneK(c, w, h, t, menge, hell) {
    hell = hell == null ? 0.8 : hell;
    const m = massstab(w, h);
    const anzahl = klemm(Math.round(260 * menge * klemm(w * h / (1920 * 1080), 0.08, 2.5)), 10, 900);
    for (let g = 0; g < 3; g++) {
      const l = [];
      for (let i = g; i < anzahl; i += 3) l.push(zufall(i, 101) * w, zufall(i, 102) * h);
      const funkeln = 0.6 + 0.4 * Math.sin(t * (0.7 + g * 0.5) + g * 2);
      punkte(c, l, rgbo(230, 235, 255, hell * funkeln), Math.max(1.3, (1.2 + g * 0.6) * klemm(m, 0.5, 2)), true);
    }
  }

  MALER.weltraum_galaxy = function (c, w, h, t, p) {
    const farben = [F(0xFF7DD3FC), F(0xFFA78BFA), F(0xFFF472B6), F(0xFF5EEAD4)];
    function galaxie(mx, my, radius, drehung, arme, saat, neigung) {
      lichtfleck(c, mx, my, radius * 0.55, F(0x55C4B5FD));
      lichtfleck(c, mx, my, radius * 0.18, F(0xCCFFF1F2));
      const proArm = klemm(Math.round(260 * p.menge), 30, 420);
      const breite = 2.2 * klemm(massstab(radius * 2.4, radius * 2.4), 0.6, 2);
      for (let gruppe = 0; gruppe < farben.length; gruppe++) {
        const l = [];
        for (let a = 0; a < arme; a++) {
          for (let i = gruppe; i < proArm; i += farben.length) {
            const f = i / proArm;
            const winkel = drehung + a * TAU / arme + f * 3.6 + (zufall(i, a, saat) - 0.5) * 0.5;
            const r = radius * (0.08 + f * 0.92) * (0.9 + zufall(i, a, saat + 1) * 0.2);
            l.push(mx + Math.cos(winkel) * r, my + Math.sin(winkel) * r * neigung);
          }
        }
        punkte(c, l, mitA(farben[gruppe], 0.75), breite, true);
      }
    }
    himmel(c, w, h, [F(0xFF05030F), F(0xFF0D0726)]);
    sterneK(c, w, h, t, p.menge);
    const kurz = Math.min(w, h);
    galaxie(w * 0.33, h * 0.48, kurz * 0.42, t * 0.05, 2, 1, 0.6);
    if (p.menge > 0.5) galaxie(w * 0.8, h * 0.22, kurz * 0.18, -t * 0.08, 3, 7, 0.8);
  };




  // ================= Zeichenregen (matrix.dart) – Zeichen aus Strichen + Ziffern, wie in der App =================
  const STRICHE = [[[0.15, 0.2, 0.85, 0.2, 0.6, 0.45], [0.5, 0.35, 0.45, 0.85]], [[0.75, 0.15, 0.3, 0.55], [0.5, 0.35, 0.5, 0.9]], [[0.5, 0.1, 0.5, 0.25], [0.2, 0.3, 0.8, 0.3, 0.75, 0.55, 0.35, 0.9]], [[0.25, 0.25, 0.75, 0.25], [0.5, 0.25, 0.5, 0.8], [0.15, 0.8, 0.85, 0.8]], [[0.15, 0.35, 0.85, 0.35], [0.6, 0.1, 0.6, 0.9, 0.45, 0.8], [0.6, 0.4, 0.2, 0.8]], [[0.2, 0.35, 0.8, 0.35, 0.75, 0.85], [0.45, 0.1, 0.4, 0.5, 0.15, 0.85]], [[0.2, 0.3, 0.8, 0.25], [0.15, 0.55, 0.85, 0.5], [0.45, 0.1, 0.6, 0.9]], [[0.4, 0.1, 0.2, 0.4], [0.35, 0.25, 0.8, 0.25, 0.65, 0.6, 0.3, 0.9]], [[0.3, 0.1, 0.15, 0.5], [0.25, 0.35, 0.85, 0.35], [0.6, 0.35, 0.5, 0.9]], [[0.2, 0.25, 0.8, 0.25, 0.8, 0.8], [0.2, 0.8, 0.8, 0.8]], [[0.15, 0.4, 0.85, 0.4], [0.35, 0.15, 0.35, 0.6], [0.65, 0.15, 0.65, 0.55, 0.4, 0.9]], [[0.2, 0.2, 0.35, 0.3], [0.15, 0.45, 0.3, 0.55], [0.2, 0.85, 0.85, 0.3]], [[0.2, 0.25, 0.75, 0.25, 0.25, 0.85], [0.5, 0.55, 0.85, 0.85]], [[0.2, 0.2, 0.3, 0.4], [0.5, 0.15, 0.55, 0.35], [0.85, 0.2, 0.4, 0.9]], [[0.2, 0.2, 0.8, 0.2], [0.15, 0.45, 0.85, 0.45], [0.5, 0.45, 0.4, 0.9]], [[0.4, 0.1, 0.4, 0.9], [0.4, 0.45, 0.8, 0.6]], [[0.15, 0.4, 0.85, 0.4], [0.5, 0.1, 0.5, 0.6, 0.25, 0.9]], [[0.25, 0.25, 0.75, 0.25], [0.15, 0.8, 0.85, 0.8]], [[0.8, 0.1, 0.2, 0.9]], [[0.35, 0.3, 0.15, 0.8], [0.6, 0.3, 0.85, 0.8]], [[0.3, 0.15, 0.3, 0.8, 0.8, 0.8], [0.3, 0.4, 0.75, 0.3]], [[0.2, 0.2, 0.8, 0.2, 0.6, 0.6, 0.3, 0.9]], [[0.1, 0.65, 0.4, 0.3, 0.9, 0.8]], [[0.15, 0.35, 0.85, 0.35], [0.5, 0.1, 0.5, 0.9], [0.3, 0.55, 0.2, 0.75], [0.7, 0.55, 0.8, 0.75]], [[0.15, 0.25, 0.85, 0.25, 0.5, 0.65], [0.4, 0.55, 0.6, 0.85]], [[0.3, 0.2, 0.7, 0.3], [0.3, 0.45, 0.7, 0.55], [0.25, 0.75, 0.75, 0.85]], [[0.6, 0.1, 0.2, 0.85, 0.85, 0.7], [0.7, 0.5, 0.85, 0.9]], [[0.25, 0.3, 0.75, 0.3, 0.75, 0.85, 0.25, 0.85, 0.25, 0.3], [0.25, 0.57, 0.75, 0.57]]];
  const MTEXT = "0123456789ZXEAH";
  const BLAETTER = {};
  // Zeichenblatt (Atlas): alle Zeichen einmal vorgezeichnet – je Farbe eingefärbt und gemerkt
  function blatt(zelle, farbe) {
    const schl = Math.round(zelle) + "|" + farbe;
    if (BLAETTER[schl]) return BLAETTER[schl];
    const z = Math.round(zelle), spalten = 8, anzahl = STRICHE.length + MTEXT.length;
    const cv = leinwand(1, 1);   // test003: geht auch im Worker (OffscreenCanvas)
    cv.width = spalten * z; cv.height = Math.ceil(anzahl / spalten) * z;
    const c = cv.getContext("2d");
    c.strokeStyle = farbe; c.fillStyle = farbe; c.lineCap = "round"; c.lineJoin = "round"; c.lineWidth = z * 0.09;
    c.font = "600 " + (z * 0.78) + "px sans-serif"; c.textAlign = "center"; c.textBaseline = "middle";
    for (let i = 0; i < anzahl; i++) {
      const ox = (i % spalten) * z, oy = Math.floor(i / spalten) * z;
      if (i < STRICHE.length) {
        for (const l of STRICHE[i]) {
          c.beginPath(); c.moveTo(ox + l[0] * z, oy + l[1] * z);
          for (let k = 2; k < l.length; k += 2) c.lineTo(ox + l[k] * z, oy + l[k + 1] * z);
          c.stroke();
        }
      } else {
        c.fillText(MTEXT[i - STRICHE.length], ox + z / 2, oy + z / 2 + z * 0.04);
      }
    }
    return (BLAETTER[schl] = { bild: cv, z: z, anzahl: anzahl, spalten: spalten });
  }
  function matrixMaler(stil) {
    return function (c, w, h, t, p) {
      flaeche(c, w, h, stil.grund || "#000");
      const m = massstab(w, h), grund = klemm(22 * m * (stil.fein || 1), 6, 40);   // fein < 1: kleinere Zeichen
      const spalten = Math.ceil(w / grund), zeilen = Math.ceil(h / grund) + 1;
      const schweif = klemm(Math.round(stil.schweif * (0.6 + 0.4 * p.menge)), 4, 40);
      const koepfe = [];
      for (let s = 0; s < spalten; s++) {
        if (zufall(s, 7) > stil.dichte * klemm(p.menge, 0.2, 1.2)) continue;
        const skala = stil.groessenWechsel ? 0.7 + zufall(s, 3) * 0.7 : 1.0, hoehe = grund * skala;
        const tempo = stil.tempo * (0.5 + zufall(s, 1) * 1.1), laenge = zeilen + schweif;
        const kopf = mod(t * tempo + zufall(s, 2) * laenge, laenge);
        const farbe = stil.farben[Math.floor(zufall(s, 4) * stil.farben.length) % stil.farben.length];
        const b = blatt(grund, farbe), bs = blatt(grund, stil.spitze);
        for (let j = 0; j < schweif; j++) {
          const zeile = Math.floor(kopf) - j;
          if (zeile < 0 || zeile * hoehe > h) continue;
          const wechsel = Math.floor(t * (j === 0 ? 6 : 1.2) + zufall(s, zeile));
          const g = Math.floor(zufall(s, zeile, wechsel) * b.anzahl) % b.anzahl;
          const staerke = 1 - j / schweif, q = j === 0 ? bs : b;
          c.globalAlpha = j === 0 ? 1 : klemm(0.15 + 0.85 * staerke * staerke, 0, 1);
          c.drawImage(q.bild, (g % q.spalten) * q.z, Math.floor(g / q.spalten) * q.z, q.z, q.z,
                      s * grund + (grund - hoehe) / 2, zeile * hoehe, q.z * skala, q.z * skala);
          if (j === 0) koepfe.push([s * grund + grund / 2, zeile * hoehe + hoehe / 2]);
        }
      }
      c.globalAlpha = 1;
      if (stil.leuchten && p.voll) {
        const f = mitA(F(stil.spitzeArgb), 0.35);
        for (const k of koepfe) glimmer(c, k[0], k[1], grund * 1.6, f);
      }
    };
  }
  MALER.matrix_original = matrixMaler({ dichte: 0.85, tempo: 9, schweif: 20, farben: ["#00FF41", "#00C832", "#00A827"], spitze: "#D8FFD8", spitzeArgb: 0xFFD8FFD8 });
  MALER.matrix_dezent = matrixMaler({ dichte: 0.35, tempo: 3.5, schweif: 14, farben: ["#1E7A3A", "#15602C", "#2A8F47"], spitze: "#7FC896", spitzeArgb: 0xFF7FC896 });
  // 20.11.2026 (Wunsch „Zeichenregen in Blautönen und fein“): kleinere Zeichen, ruhiger, Blau/Türkis auf sehr dunklem Nachtblau
  // 23.11.2026 (Wunsch „Zeichenregen Blau = Futuristisch, nur in Blau“, ohne helle Leuchtkreise): gleiche Dichte, Tempo,
  // Schweif und wechselnde Zeichengrößen wie Futuristisch – Farben Blau/Türkis auf Nachtblau
  MALER.matrix_blau = matrixMaler({ dichte: 0.75, tempo: 11, schweif: 22, grund: "#020614", groessenWechsel: true,
                                    farben: ["#1E88E5", "#42A5F5", "#29B6F6", "#4FC3F7", "#82B1FF"],
                                    spitze: "#E3F2FD", spitzeArgb: 0xFFE3F2FD });
  MALER.matrix_futur = matrixMaler({ dichte: 0.75, tempo: 11, schweif: 22, farben: ["#00FF9C", "#39FF14", "#00D46A", "#A8FF60"], spitze: "#F0FFF4", spitzeArgb: 0xFFF0FFF4, groessenWechsel: true, leuchten: true });

  // ================= Natur (natur.dart): Unterwasser, Magischer Wald, Sonnenuntergang =================
  function strahlen(c, w, h, t, farbe, anzahl) {
    for (let i = 0; i < anzahl; i++) {
      const x = w * (zufall(i, 61) + 0.04 * Math.sin(t * 0.1 + i)), breite = w * (0.03 + zufall(i, 62) * 0.05);
      const alpha = 0.5 + 0.5 * Math.sin(t * 0.3 + i * 1.7);
      c.beginPath(); c.moveTo(x, 0); c.lineTo(x + breite, 0); c.lineTo(x + breite * 3 + w * 0.08, h); c.lineTo(x + w * 0.08, h); c.closePath();
      fuellen(c, linear(c, x, 0, x, h, [mitA(farbe, farbe.a * alpha), mitA(farbe, 0)]));
    }
  }




  // ================= Jahreszeiten (jahreszeiten.dart): Winterzauber, Herbstwind =================


  // ================= Fantasy (fantasy.dart): Märchenschloss mit Drache =================
  function drachenSilhouette(c, ox, oy, g, schlag, farbe) {
    c.save(); c.translate(ox, oy); c.fillStyle = css(farbe);
    c.beginPath(); c.moveTo(-g * 1.6, 0); c.quadraticCurveTo(-g * 1.2, -g * 0.45, -g * 0.4, -g * 0.25); c.quadraticCurveTo(g * 0.6, -g * 0.35, g * 1.1, 0);
    c.quadraticCurveTo(g * 0.5, g * 0.3, -g * 0.4, g * 0.2); c.quadraticCurveTo(-g * 1.1, g * 0.3, -g * 1.6, 0); c.closePath(); c.fill();
    c.beginPath(); c.moveTo(-g * 1.55, -g * 0.05); c.lineTo(-g * 2.15, -g * 0.12); c.lineTo(-g * 1.6, g * 0.15); c.closePath(); c.fill();
    c.beginPath(); c.moveTo(-g * 1.55, -g * 0.12); c.lineTo(-g * 1.35, -g * 0.42); c.lineTo(-g * 1.45, -g * 0.08); c.closePath(); c.fill();
    c.beginPath(); c.moveTo(g * 1.05, -g * 0.05); c.quadraticCurveTo(g * 1.9, g * 0.1, g * 2.4, -g * 0.25 + schlag * g * 0.1);
    c.lineTo(g * 2.6, -g * 0.45 + schlag * g * 0.1); c.lineTo(g * 2.5, -g * 0.15 + schlag * g * 0.1); c.quadraticCurveTo(g * 1.8, g * 0.25, g * 1.0, g * 0.08); c.closePath(); c.fill();
    const spitze = -g * (0.4 + 1.1 * (0.5 + 0.5 * schlag));
    c.beginPath(); c.moveTo(-g * 0.6, -g * 0.25); c.lineTo(-g * 0.1, spitze); c.lineTo(g * 0.3, spitze * 0.55); c.lineTo(g * 0.55, spitze * 0.7);
    c.lineTo(g * 0.75, spitze * 0.35); c.lineTo(g * 0.6, -g * 0.2); c.closePath(); c.fill();
    c.restore();
  }


  // ================= Dinosaurier (dinos.dart): Jurassic, Silhouetten, Vulkan =================
  const DINO_ARTEN = ["trex", "langhals", "dreihorn", "stego"];
  function dino(c, art, fx, fy, g, schritt, farbe, rechts) {
    const fc = css(farbe);
    c.save();
    c.translate(fx, fy - g * (0.03 * Math.abs(Math.sin(schritt * 2))));
    if (rechts) c.scale(-1, 1);
    c.fillStyle = fc; c.strokeStyle = fc; c.lineCap = "round";
    let bein = g * 0.12;
    function strich(x0, y0, x1, y1) { c.lineWidth = bein; c.beginPath(); c.moveTo(x0, y0); c.lineTo(x1, y1); c.stroke(); }
    function beine(x1, x2, hueft) {
      for (const [x, ph] of [[x1, 0], [x2, Math.PI]]) {
        const w = Math.sin(schritt + ph) * 0.35;
        strich(x, -hueft, x + Math.sin(w) * hueft, 0);
      }
    }
    c.beginPath();
    if (art === "trex") {
      c.moveTo(-g * 0.95, -g * 0.82); c.lineTo(-g * 0.55, -g * 0.92); c.quadraticCurveTo(-g * 0.25, -g * 0.85, -g * 0.15, -g * 0.65);
      c.quadraticCurveTo(g * 0.35, -g * 0.7, g * 1.3, -g * 0.55); c.quadraticCurveTo(g * 0.4, -g * 0.35, -g * 0.05, -g * 0.38);
      c.quadraticCurveTo(-g * 0.35, -g * 0.55, -g * 0.55, -g * 0.7); c.lineTo(-g * 0.95, -g * 0.72); c.closePath(); c.fill();
      bein = g * 0.05; strich(-g * 0.3, -g * 0.6, -g * 0.42, -g * 0.5);   // Ärmchen (wie in der App: dünne Beine danach)
      beine(-g * 0.05, g * 0.2, g * 0.42);
    } else if (art === "langhals") {
      c.moveTo(-g * 1.0, -g * 1.65); c.quadraticCurveTo(-g * 0.7, -g * 1.75, -g * 0.6, -g * 1.55); c.quadraticCurveTo(-g * 0.5, -g * 0.9, -g * 0.2, -g * 0.75);
      c.quadraticCurveTo(g * 0.5, -g * 0.95, g * 1.0, -g * 0.55); c.quadraticCurveTo(g * 1.6, -g * 0.35, g * 2.1, -g * 0.3);
      c.quadraticCurveTo(g * 1.2, -g * 0.25, g * 0.7, -g * 0.35); c.quadraticCurveTo(g * 0.2, -g * 0.25, -g * 0.3, -g * 0.45);
      c.quadraticCurveTo(-g * 0.7, -g * 0.9, -g * 0.8, -g * 1.5); c.quadraticCurveTo(-g * 0.95, -g * 1.5, -g * 1.0, -g * 1.65); c.closePath(); c.fill();
      bein = g * 0.16; beine(-g * 0.15, g * 0.65, g * 0.45);
    } else if (art === "dreihorn") {
      c.moveTo(-g * 1.0, -g * 0.35); c.lineTo(-g * 0.75, -g * 0.55); c.lineTo(-g * 0.55, -g * 0.95); c.quadraticCurveTo(-g * 0.25, -g * 0.85, -g * 0.3, -g * 0.55);
      c.quadraticCurveTo(g * 0.3, -g * 0.75, g * 0.9, -g * 0.4); c.lineTo(g * 1.25, -g * 0.3); c.quadraticCurveTo(g * 0.6, -g * 0.2, -g * 0.1, -g * 0.25);
      c.lineTo(-g * 0.8, -g * 0.2); c.closePath(); c.fill();
      bein = g * 0.05; strich(-g * 0.78, -g * 0.55, -g * 1.15, -g * 0.75);
      bein = g * 0.14; beine(-g * 0.35, g * 0.55, g * 0.28);
    } else {
      c.moveTo(-g * 0.9, -g * 0.25); c.quadraticCurveTo(-g * 0.3, -g * 0.75, g * 0.4, -g * 0.65); c.quadraticCurveTo(g * 1.0, -g * 0.55, g * 1.4, -g * 0.25);
      c.quadraticCurveTo(g * 0.5, -g * 0.2, -g * 0.9, -g * 0.15); c.closePath(); c.fill();
      for (let k = 0; k < 6; k++) {
        const x = -g * 0.35 + k * g * 0.27, y = -g * (0.62 + 0.08 * Math.sin(k / 5 * Math.PI));
        c.beginPath(); c.moveTo(x - g * 0.1, y + g * 0.08); c.lineTo(x, y - g * 0.28); c.lineTo(x + g * 0.1, y + g * 0.08); c.closePath(); c.fill();
      }
      bein = g * 0.14; beine(-g * 0.25, g * 0.65, g * 0.22);
    }
    c.restore();
  }
  function flugsaurier(c, ox, oy, g, schlag, farbe) {
    const hh = g * 0.6 * schlag;
    c.beginPath(); c.moveTo(ox - g * 0.6, oy); c.lineTo(ox - g * 0.1, oy - g * 0.08); c.lineTo(ox - g * 1.2, oy - g * 0.2 - hh);
    c.lineTo(ox + g * 0.05, oy + g * 0.05); c.lineTo(ox + g * 1.25, oy - g * 0.2 - hh); c.lineTo(ox + g * 0.2, oy + g * 0.08);
    c.lineTo(ox + g * 0.35, oy - g * 0.1); c.lineTo(ox - g * 0.05, oy + g * 0.1); c.closePath(); fuellen(c, farbe);
  }
  function palme(c, fx, fy, hh, wiegen, farbe) {
    const kx = fx + hh * 0.15 + wiegen, ky = fy - hh;
    c.beginPath(); c.moveTo(fx, fy); c.quadraticCurveTo(fx, fy - hh * 0.6, kx, ky); ziehen(c, farbe, hh * 0.05, true);
    c.fillStyle = css(farbe);
    for (let k = 0; k < 7; k++) {
      const w = -Math.PI + k * Math.PI / 6 + wiegen * 0.01;
      const ex = kx + Math.cos(w) * hh * 0.45, ey = ky + Math.abs(Math.sin(w)) * hh * 0.25 + hh * 0.05;
      c.beginPath(); c.moveTo(kx, ky); c.quadraticCurveTo((kx + ex) / 2, ky - hh * 0.15, ex, ey); c.quadraticCurveTo((kx + ex) / 2, ky - hh * 0.05, kx, ky); c.fill();
    }
  }
  function herde(c, w, t, menge, y, g, tempo, farbe, saat) {
    const anzahl = klemm(Math.round(4 * menge), 1, 6), weg = w + g * 6;
    for (let i = 0; i < anzahl; i++) {
      const art = DINO_ARTEN[Math.floor(zufall(i, saat) * 4) % 4];
      const groesse = g * (0.7 + zufall(i, saat + 1) * 0.6) * (art === "langhals" ? 1.0 : 0.8);
      const x = w + g * 3 - mod(t * tempo + zufall(i, saat + 2) * weg, weg);
      dino(c, art, x, y, groesse, t * tempo / g * 2.2 + i, farbe, false);
    }
  }




  // ================= Anime (anime.dart): Ninja-Welt, Drachen & Sternenkugeln =================
  function wolkeA(c, ox, oy, g, farbe) {
    c.fillStyle = css(farbe);
    for (let k = 0; k < 5; k++) { oval(c, ox + (k - 2) * g * 0.5, oy + (k % 2 === 0 ? 0 : -g * 0.18), g * 1.1, g * 0.55); c.fill(); }
  }
  function sternPfad(c, ox, oy, r) {
    c.beginPath();
    for (let i = 0; i < 10; i++) {
      const w = -Math.PI / 2 + i * Math.PI / 5, rr = i % 2 === 0 ? r : r * 0.45;
      if (i === 0) c.moveTo(ox + Math.cos(w) * rr, oy + Math.sin(w) * rr); else c.lineTo(ox + Math.cos(w) * rr, oy + Math.sin(w) * rr);
    }
    c.closePath();
  }



  // ================= Eigene Fotos (eigene.dart): langsamer Kamera-Schwenk, weiches Überblenden =================
  MALER.eigene_fotos = function (c, w, h, t, p, k) {
    const fotos = k.fotos || [];
    if (!fotos.length) { MALER.weltraum_galaxy(c, w, h, t, p); return; }   // 24.11.2026: ohne Fotos Galaxy (leicht) statt Farbfluss
    flaeche(c, w, h, F(0xFF1F2937));
    const dauer = 25, nr = Math.floor(t / dauer), lokal = mod(t, dauer) / dauer, ueber = 1.8 / dauer;
    function zeichne(n, lk, alpha) {
      const bild = k.bild(fotos[mod(n, fotos.length)]);
      if (!bild || !bild.complete || !bild.naturalWidth || alpha <= 0) return;
      const richtung = n % 2 === 0 ? 1 : -1, zoom = 1.08 + 0.08 * lk;
      const s = Math.max(w / bild.naturalWidth, h / bild.naturalHeight) * zoom, bw = bild.naturalWidth * s, bh = bild.naturalHeight * s;
      c.globalAlpha = alpha;
      c.drawImage(bild, (w - bw) / 2 + richtung * (lk - 0.5) * 0.06 * w, (h - bh) / 2 + Math.sin(n * 1.7) * 0.03 * h, bw, bh);
      c.globalAlpha = 1;
    }
    if (lokal < ueber) zeichne(nr - 1, 1, 1 - lokal / ueber);
    zeichne(nr, lokal, lokal < ueber ? lokal / ueber : 1);
    k.bild(fotos[mod(nr + 1, fotos.length)]);   // nächstes Foto schon laden
  };

  // ================= 24.11.2026: Retro-Hintergründe im 8/16-Bit-Look (Wunsch: Snake, Läufer, Klötzchen, Feuerwerk, Asteroiden) =================
  // Eigene Figuren und Farben (keine Nachbauten bestimmter Spiele). Leicht: nur wenige Rechtecke pro Bild, kein Verlauf, kein Weichzeichner.
  // Wer Zustand braucht (Schlange, Steine, Funken), merkt ihn sich an der Zeichenfläche; t ist die Zeit in Sekunden.
  function retroZustand(c, name, w, h, neu) {
    const z = c.__retro || (c.__retro = {});
    if (!z[name] || z[name].w !== w || z[name].h !== h) { z[name] = neu(); z[name].w = w; z[name].h = h; z[name].t = null; }
    return z[name];
  }
  function retroDt(z, t) { const dt = z.t === null ? 0 : klemm(t - z.t, 0, 0.25); z.t = t; return dt; }
  function pixel(c, f, x, y, b, h) { c.fillStyle = f; c.fillRect(Math.round(x), Math.round(y), Math.ceil(b), Math.ceil(h || b)); }
  function figur(c, zeilen, farben, x, y, px, spiegeln) {   // kleines Pixelbild aus Textzeilen („.“ = durchsichtig)
    for (let r = 0; r < zeilen.length; r++) {
      const z = zeilen[r];
      for (let s = 0; s < z.length; s++) {
        const f = farben[z[s]]; if (!f) continue;
        const sx = spiegeln ? z.length - 1 - s : s;
        c.fillStyle = f; c.fillRect(Math.round(x + sx * px), Math.round(y + r * px), px, px);
      }
    }
  }
  function sterne(c, w, h, n, t, tempo, farbe) {   // Pixel-Sternenhimmel (fest verteilt, wandert langsam nach links)
    c.fillStyle = farbe || "#cfd8ff";
    for (let i = 0; i < n; i++) {
      const g = 1 + Math.floor(zufall(i, 3) * 2), x = mod(zufall(i, 1) * w - t * tempo * g, w), y = zufall(i, 2) * h;
      if (zufall(i, 4) < 0.15 && mod(t * 2 + i, 3) < 0.4) continue;   // ein paar funkeln
      c.fillRect(Math.round(x), Math.round(y), g, g);
    }
  }

  // ---- 🐍 Snake: sucht sich selbst den Weg zu den Äpfeln, wird länger; steckt sie fest, beginnt eine neue Runde
  MALER.retro_snake = function (c, w, h, t, p) {
    const sp = 40, zl = Math.max(12, Math.round(sp * h / w)), zelle = w / sp;
    const z = retroZustand(c, "snake", w, h, () => ({ schlange: [[8, 8], [7, 8], [6, 8]], r: [1, 0], apfel: [20, 10], schritt: 0, aus: 0, punkte: 0 }));
    const dt = retroDt(z, t);
    // 27.11.2026 (Papa: „Snake wie bei Asteroiden ohne Wände“): wer rechts rausfährt, kommt links wieder rein
    const rund = (x, y) => [mod(x, sp), mod(y, zl)];
    const frei = (x, y) => { const [a, b] = rund(x, y); return !z.schlange.some(s => s[0] === a && s[1] === b); };
    z.schritt += dt;
    const takt = selbst("retro_snake") ? 0.2 : 0.11;   // 26.11.2026: selbst gespielt langsamer
    while (z.schritt > takt) {
      z.schritt -= takt;
      if (z.aus > 0) { z.aus -= 0.11; if (z.aus <= 0) { z.schlange = [[8, 8], [7, 8], [6, 8]]; z.r = [1, 0]; z.punkte = 0; } continue; }
      const k = z.schlange[0], ri = [[1, 0], [-1, 0], [0, 1], [0, -1]].filter(d => !(d[0] === -z.r[0] && d[1] === -z.r[1]));
      // Richtung: frei, möglichst zum Apfel, mit etwas Platz voraus (zählt freie Nachbarn)
      let beste = null, wert = -1e9;
      if (selbst("retro_snake")) {   // 26.11.2026: selbst spielen – wischen lenkt
        const W = { l: [-1, 0], r: [1, 0], o: [0, -1], u: [0, 1] }[SPIEL.wisch]; SPIEL.wisch = null;
        if (W && !(W[0] === -z.r[0] && W[1] === -z.r[1])) { if (W !== z.r) ton("retro_snake", "tipp", { hoehe: 0.7 }); z.r = W; }
        beste = frei(k[0] + z.r[0], k[1] + z.r[1]) ? z.r : null;
      } else ri.forEach(d => {
        const nx = k[0] + d[0], ny = k[1] + d[1];
        if (!frei(nx, ny)) return;
        let platz = 0; [[1, 0], [-1, 0], [0, 1], [0, -1]].forEach(e => { if (frei(nx + e[0], ny + e[1])) platz++; });
        const v = -Math.abs(nx - z.apfel[0]) - Math.abs(ny - z.apfel[1]) + platz * 1.5 + (d === z.r ? 0.3 : 0) + Math.random() * 0.4;
        if (v > wert) { wert = v; beste = d; }
      });
      if (!beste) { z.aus = 1.6; spielLeben("retro_snake"); continue; }   // festgefahren: kurz blinken, dann neu
      z.r = beste;
      const n = rund(k[0] + beste[0], k[1] + beste[1]);
      z.schlange.unshift(n);
      if (n[0] === z.apfel[0] && n[1] === z.apfel[1]) {
        z.punkte++; spielPunkt("retro_snake", 10);
        if (z.schlange.length > sp * zl * 0.35) { z.aus = 1.6; }
        for (let v = 0; v < 50; v++) { const a = [Math.floor(Math.random() * sp), Math.floor(Math.random() * zl)]; if (frei(a[0], a[1])) { z.apfel = a; break; } }
      } else { z.schlange.pop(); }
    }
    // 25.11.2026 (fein): durchgehende Neon-Schlange, gleitet weich von Feld zu Feld, leuchtender Apfel
    const m = Math.min(w, h) / 1080, q = klemm(z.schritt / 0.11, 0, 1);
    flaeche(c, w, h, "#03100a");
    c.strokeStyle = "rgba(80,200,120,0.07)"; c.lineWidth = 1;
    for (let x = 0; x <= sp; x++) { c.beginPath(); c.moveTo(x * zelle, 0); c.lineTo(x * zelle, h); c.stroke(); }
    for (let y = 0; y <= zl; y++) { c.beginPath(); c.moveTo(0, y * zelle); c.lineTo(w, y * zelle); c.stroke(); }
    const ax = (z.apfel[0] + 0.5) * zelle, ay = (z.apfel[1] + 0.5) * zelle, puls = 1 + 0.12 * Math.sin(t * 5);
    c.fillStyle = "rgba(255,80,90,0.22)"; c.beginPath(); c.arc(ax, ay, zelle * 0.75 * puls, 0, TAU); c.fill();
    c.fillStyle = "#ff5a64"; c.beginPath(); c.arc(ax, ay, zelle * 0.32, 0, TAU); c.fill();
    c.strokeStyle = "#7bd85a"; c.lineWidth = 2 * m; c.beginPath(); c.moveTo(ax, ay - zelle * 0.3);
    c.quadraticCurveTo(ax + zelle * 0.2, ay - zelle * 0.55, ax + zelle * 0.3, ay - zelle * 0.45); c.stroke();
    const sichtbar = !(z.aus > 0 && mod(t * 6, 1) < 0.5);
    if (sichtbar && z.schlange.length) {
      const S = z.schlange, mitte = (k) => [(k[0] + 0.5) * zelle, (k[1] + 0.5) * zelle];
      const kopf = mitte(S[0]), vor = [kopf[0] + z.r[0] * zelle * q, kopf[1] + z.r[1] * zelle * q];   // Kopf gleitet schon weiter
      const pfad = () => { c.beginPath(); c.moveTo(vor[0], vor[1]);
        for (let i = 0; i < S.length; i++) { const a = mitte(S[i]);
          const sprung = i > 0 && (Math.abs(S[i][0] - S[i - 1][0]) > 1 || Math.abs(S[i][1] - S[i - 1][1]) > 1);   // über den Rand: Linie absetzen
          if (sprung) c.moveTo(a[0], a[1]); else c.lineTo(a[0], a[1]); } };
      c.lineCap = "round"; c.lineJoin = "round";
      c.strokeStyle = "rgba(120,255,140,0.18)"; c.lineWidth = zelle * 1.0; pfad(); c.stroke();
      c.strokeStyle = "#5fe07a"; c.lineWidth = zelle * 0.58; pfad(); c.stroke();
      c.strokeStyle = "rgba(220,255,200,0.55)"; c.lineWidth = zelle * 0.14; pfad(); c.stroke();
      c.fillStyle = "#d7f56b"; c.beginPath(); c.arc(vor[0], vor[1], zelle * 0.36, 0, TAU); c.fill();
      const nx = -z.r[1], ny = z.r[0];
      [-1, 1].forEach(sn => { c.fillStyle = "#0b2010"; c.beginPath();
        c.arc(vor[0] + nx * sn * zelle * 0.15 + z.r[0] * zelle * 0.1, vor[1] + ny * sn * zelle * 0.15 + z.r[1] * zelle * 0.1, zelle * 0.07, 0, TAU); c.fill(); });
    }
  };

  // ---- 🏃 Pixel-Läufer: eigene kleine Figur (grüne Mütze, orangener Pulli) rennt, springt über Lücken, sammelt Münzen

  // ---- 🧱 Klötzchen-Regen: Steine fallen, drehen sich, volle Reihen blinken und verschwinden
  const KLOTZ = [
    [[0, 0], [1, 0], [2, 0], [3, 0]], [[0, 0], [1, 0], [0, 1], [1, 1]], [[0, 0], [1, 0], [2, 0], [1, 1]],
    [[0, 0], [1, 0], [2, 0], [0, 1]], [[0, 0], [1, 0], [2, 0], [2, 1]], [[1, 0], [2, 0], [0, 1], [1, 1]], [[0, 0], [1, 0], [1, 1], [2, 1]],
  ];
  const KLOTZ_F = ["#4dd4ff", "#ffd43b", "#c77dff", "#ff922b", "#4c6ef5", "#69db7c", "#ff6b6b"];
  function drehen(form, n) { let f = form; for (let i = 0; i < n; i++) f = f.map(([x, y]) => [-y, x]); const mx = Math.min(...f.map(q => q[0])), my = Math.min(...f.map(q => q[1])); return f.map(([x, y]) => [x - mx, y - my]); }
  MALER.retro_kloetzchen = function (c, w, h, t, p) {
    const B = 10, H = 20;
    const z = retroZustand(c, "klotz", w, h, () => ({ feld: Array.from({ length: H }, () => Array(B).fill(-1)), stein: null, schritt: 0, blitz: null, leeren: 0 }));
    const dt = retroDt(z, t);
    const passt = (f, x, y) => f.every(([a, b]) => x + a >= 0 && x + a < B && y + b < H && (y + b < 0 || z.feld[y + b][x + a] < 0));
    function neuerStein() {   // „KI“: probiert alle Lagen und nimmt die mit den wenigsten Löchern und niedrigster Höhe
      const art = Math.floor(Math.random() * 7); let beste = null, wert = -1e9;
      for (let r = 0; r < 4; r++) {
        const f = drehen(KLOTZ[art], r), br = Math.max(...f.map(q => q[0])) + 1;
        for (let x = 0; x <= B - br; x++) {
          let y = -2; while (passt(f, x, y + 1)) y++;
          if (!passt(f, x, y)) continue;
          let v = y * 2 + Math.random() * 1.5;
          f.forEach(([a, b]) => { if (y + b + 1 >= 0 && y + b + 1 < H && z.feld[y + b + 1][x + a] < 0 && !f.some(q => q[0] === a && q[1] === b + 1)) v -= 4; });
          if (v > wert) { wert = v; beste = { f, x, ziel: x, art, r }; }
        }
      }
      if (!beste) { z.leeren = 1.2; return; }
      z.stein = { f: KLOTZ[art], art, r: 0, zielR: beste.r, x: Math.floor(B / 2) - 1, ziel: beste.x, y: -2 };
    }
    z.schritt += dt;
    if (selbst("retro_kloetzchen") && z.stein) {   // 26.11.2026: selbst spielen – wischen schiebt, tippen dreht, nach unten fallen lassen
      const s = z.stein; s.ziel = s.x; s.zielR = s.r;
      if (SPIEL.wisch === "l" || SPIEL.wisch === "r") { const nx = s.x + (SPIEL.wisch === "r" ? 1 : -1); if (passt(s.f, nx, s.y)) { s.x = nx; s.ziel = nx; } }
      if (SPIEL.wisch === "u") { while (passt(s.f, s.x, s.y + 1)) s.y++; ton("retro_kloetzchen", "wisch", { richtung: "runter" }); }
      if (SPIEL.tipp !== z.tipp || SPIEL.wisch === "o") { z.tipp = SPIEL.tipp; const f = drehen(KLOTZ[s.art], s.r + 1); if (passt(f, s.x, s.y)) { s.r++; s.f = f; ton("retro_kloetzchen", "tipp"); } s.zielR = s.r; }
      SPIEL.wisch = null;
    }
    while (z.schritt > 0.09) {
      z.schritt -= 0.09;
      if (z.leeren > 0) { z.leeren -= 0.09; if (z.leeren <= 0) { z.feld = Array.from({ length: H }, () => Array(B).fill(-1)); } continue; }
      if (z.blitz) { z.blitz.zeit -= 0.09; if (z.blitz.zeit <= 0) { z.blitz.reihen.forEach(r => { z.feld.splice(r, 1); z.feld.unshift(Array(B).fill(-1)); }); z.blitz = null; } continue; }
      if (!z.stein) { neuerStein(); continue; }
      const s = z.stein;
      if (s.r !== s.zielR) { const f = drehen(KLOTZ[s.art], s.r + 1); if (passt(f, s.x, s.y)) { s.r++; s.f = f; } else s.zielR = s.r; continue; }
      if (s.x !== s.ziel) { const nx = s.x + Math.sign(s.ziel - s.x); if (passt(s.f, nx, s.y)) { s.x = nx; continue; } s.ziel = s.x; }
      if (selbst("retro_kloetzchen") && ((z.lang = (z.lang || 0) + 1) % 6)) continue;   // selbst gespielt: langsamer fallen
      if (passt(s.f, s.x, s.y + 1)) { s.y++; continue; }
      if (s.y < 0) { z.leeren = 1.2; z.stein = null; spielEnde("retro_kloetzchen"); continue; }   // oben angekommen: Feld leeren, neue Runde
      s.f.forEach(([a, b]) => { z.feld[s.y + b][s.x + a] = s.art; });
      z.stein = null;
      const voll = []; z.feld.forEach((r, i) => { if (r.every(v => v >= 0)) voll.push(i); });
      if (voll.length) { z.blitz = { reihen: voll, zeit: 0.45 }; spielPunkt("retro_kloetzchen", [0, 100, 300, 500, 800][voll.length], voll.length >= 4 ? "level" : "gross"); }
      else ton("retro_kloetzchen", "holz", { hoehe: 1.3 });   // Stein setzt auf
    }
    // 25.11.2026 (fein): Glas-Neon-Steine mit leuchtender Kante, feines Raster
    const m = Math.min(w, h) / 1080;
    flaeche(c, w, h, "#05061a");
    for (let i = 0; i < 90; i++) { c.fillStyle = "rgba(170,180,255," + (0.15 + 0.4 * zufall(i, 81)).toFixed(2) + ")"; c.fillRect(zufall(i, 82) * w, zufall(i, 83) * h, 1.2 * m, 1.2 * m); }
    const zelle = Math.floor(h * 0.9 / H), fx = Math.round((w - zelle * B) / 2), fy = Math.round((h - zelle * H) / 2);
    c.strokeStyle = "rgba(120,140,255,0.08)"; c.lineWidth = 1;
    for (let x = 0; x <= B; x++) { c.beginPath(); c.moveTo(fx + x * zelle, fy); c.lineTo(fx + x * zelle, fy + H * zelle); c.stroke(); }
    for (let y = 0; y <= H; y++) { c.beginPath(); c.moveTo(fx, fy + y * zelle); c.lineTo(fx + B * zelle, fy + y * zelle); c.stroke(); }
    c.strokeStyle = "rgba(130,150,255,0.25)"; c.lineWidth = 6 * m; c.strokeRect(fx - 6 * m, fy - 6 * m, zelle * B + 12 * m, zelle * H + 12 * m);
    c.strokeStyle = "rgba(170,190,255,0.9)"; c.lineWidth = 1.5 * m; c.strokeRect(fx - 6 * m, fy - 6 * m, zelle * B + 12 * m, zelle * H + 12 * m);
    const stein = (x, y, f) => {
      const sx = fx + x * zelle + 2, sy = fy + y * zelle + 2, sw = zelle - 4;
      c.fillStyle = f + "33"; c.fillRect(sx, sy, sw, sw);                            // gläserne Füllung
      c.strokeStyle = f + "55"; c.lineWidth = 5 * m; c.strokeRect(sx, sy, sw, sw);   // Glühen
      c.strokeStyle = f; c.lineWidth = 1.6 * m; c.strokeRect(sx, sy, sw, sw);        // Kante
      c.fillStyle = "rgba(255,255,255,0.18)"; c.fillRect(sx + 2, sy + 2, sw * 0.35, sw * 0.12);   // Glanz
    };
    z.feld.forEach((r, y) => r.forEach((v, x) => {
      if (v < 0) return;
      if (z.blitz && z.blitz.reihen.indexOf(y) >= 0) { if (mod(t * 10, 1) < 0.5) stein(x, y, "#ffffff"); return; }
      if (z.leeren > 0 && mod(t * 6, 1) < 0.5) return;
      stein(x, y, KLOTZ_F[v]);
    }));
    if (z.stein) z.stein.f.forEach(([a, b]) => { if (z.stein.y + b >= 0) stein(z.stein.x + a, z.stein.y + b, KLOTZ_F[z.stein.art]); });
  };

  // ---- 🎆 Feuerwerk: Raketen steigen auf und zerplatzen in bunte Pixel-Funken über einer kleinen Pixel-Stadt
  MALER.retro_feuerwerk = function (c, w, h, t, p) {
    const px = Math.max(3, Math.round(h / 110));
    const z = retroZustand(c, "fw", w, h, () => ({ raketen: [], funken: [], bis: 0 }));
    const dt = retroDt(z, t), g = h * 0.35;
    const FARBEN = [["#ff6b6b", "#ffa8a8"], ["#ffd43b", "#fff3bf"], ["#69db7c", "#d3f9d8"], ["#4dabf7", "#d0ebff"], ["#da77f2", "#f3d9fa"], ["#ff922b", "#ffe8cc"]];
    z.bis -= dt;
    if (z.bis <= 0 && z.raketen.length < 4) {
      z.bis = 0.35 + Math.random() * 0.9;
      z.raketen.push({ x: w * (0.15 + Math.random() * 0.7), y: h * 0.85, vy: -h * (0.55 + Math.random() * 0.25), vx: (Math.random() - 0.5) * w * 0.05, f: FARBEN[Math.floor(Math.random() * FARBEN.length)] });
    }
    z.raketen = z.raketen.filter(r => {
      r.vy += g * dt; r.x += r.vx * dt; r.y += r.vy * dt;
      if (r.vy > -h * 0.05) {   // ganz oben: zerplatzen
        const n = Math.round(90 * klemm(p.menge, 0.6, 1.2)), ring = Math.random() < 0.4;
        for (let i = 0; i < n; i++) {
          const a = i / n * TAU + Math.random() * 0.2, v = h * (ring ? 0.3 : 0.1 + Math.random() * 0.25);
          z.funken.push({ x: r.x, y: r.y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, a: 0, bis: 1.3 + Math.random() * 0.8, f: r.f });
        }
        return false;
      }
      return true;
    });
    z.funken = z.funken.filter(f => { f.a += dt; f.vy += g * 0.35 * dt; f.vx *= 0.985; f.vy *= 0.985; f.x += f.vx * dt; f.y += f.vy * dt; return f.a < f.bis; }).slice(-700);
    // 25.11.2026 (Wunsch „fein wie die Asteroiden“): leuchtende Schweife, Licht addiert sich, feine Stadt
    const m = Math.min(w, h) / 1080;
    flaeche(c, w, h, "#04061a");
    const himmel = c.createLinearGradient(0, 0, 0, h); himmel.addColorStop(0, "rgba(20,24,70,0.6)"); himmel.addColorStop(1, "rgba(60,30,80,0.5)");
    c.fillStyle = himmel; c.fillRect(0, 0, w, h);
    for (let i = 0; i < 120; i++) { const a = 0.2 + 0.5 * Math.abs(Math.sin(t * (0.3 + zufall(i, 61)) + i));
      c.fillStyle = "rgba(220,225,255," + a.toFixed(2) + ")"; c.fillRect(zufall(i, 62) * w, zufall(i, 63) * h * 0.7, 1.3 * m, 1.3 * m); }
    c.save(); c.globalCompositeOperation = "lighter"; c.lineCap = "round";
    z.raketen.forEach(r => {   // Rakete mit Funkenschweif
      c.strokeStyle = "rgba(255,200,120,0.55)"; c.lineWidth = 2.2 * m; c.beginPath(); c.moveTo(r.x, r.y); c.lineTo(r.x - r.vx * 0.06, r.y - r.vy * 0.06); c.stroke();
      c.fillStyle = "#fff6dc"; c.beginPath(); c.arc(r.x, r.y, 2.2 * m, 0, TAU); c.fill();
    });
    z.funken.forEach(f => {
      const rest = 1 - f.a / f.bis; if (rest < 0.22 && mod(t * 14 + f.x, 2) < 1) return;   // am Ende knistern
      const farbe = rest > 0.6 ? f.f[1] : f.f[0], al = klemm(rest * 1.3, 0, 1);
      c.globalAlpha = al * 0.45; c.strokeStyle = farbe; c.lineWidth = 9 * m;
      c.beginPath(); c.moveTo(f.x, f.y); c.lineTo(f.x - f.vx * 0.09, f.y - f.vy * 0.09); c.stroke();   // Glühen
      c.globalAlpha = al; c.lineWidth = 2.6 * m;
      c.beginPath(); c.moveTo(f.x, f.y); c.lineTo(f.x - f.vx * 0.07, f.y - f.vy * 0.07); c.stroke();
      c.fillStyle = "#ffffff"; c.beginPath(); c.arc(f.x, f.y, 1.8 * m, 0, TAU); c.fill();              // heller Kopf
    });
    c.restore(); c.globalAlpha = 1;
    // feine Stadt-Silhouette unten, Fenster leuchten warm, ein paar gehen an und aus
    const st = Math.round(h * 0.88); c.fillStyle = "#070914"; c.fillRect(0, st, w, h - st);
    for (let i = 0; i < 34; i++) {
      const bx = Math.round(i / 34 * w), bb = Math.ceil(w / 34) + 1, bh = Math.round(h * (0.04 + zufall(i, 41) * 0.13));
      c.fillStyle = "#070914"; c.fillRect(bx, st - bh, bb, bh);
      if (zufall(i, 49) < 0.25) c.fillRect(bx + bb * 0.45, st - bh - h * 0.03, 2 * m, h * 0.03);   // Antenne
      for (let f = 0; f < 8; f++) if (zufall(i, 42 + f) < 0.35) {
        if (zufall(i, 70 + f) < 0.1 && Math.sin(t * 0.5 + i + f) < 0) continue;
        c.fillStyle = "rgba(255,214,120,0.85)";
        c.fillRect(bx + bb * (0.18 + 0.22 * (f % 4)), st - bh + bh * (0.15 + 0.18 * Math.floor(f / 4)) + 2 * m, 3 * m, 3.5 * m);
      }
    }
  };

  // ---- ☄️ Asteroiden (fein, 25.11.2026 – Wunsch „wie das Spiel, sehr fein, die Pixel-Szenen sind mir zu grob“):
  //      feine, leuchtende Vektorlinien. Ein Raumschiff fliegt kreuz und quer, dreht sich zum nächsten Brocken und schießt;
  //      getroffene Brocken teilen sich (groß → mittel → klein → Funken). Zu nah? Sprung durch den Hyperraum.
  //      Eigene Gestaltung im Stil der klassischen Vektor-Spiele (kein Nachbau eines bestimmten Spiels).
  MALER.retro_asteroiden = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080, LINIE = Math.max(1, 2.2 * m);
    const z = retroZustand(c, "asteroiden2", w, h, () => ({ schiff: null, brocken: [], schuesse: [], funken: [], welle: 0, nachlade: 0, sprung: 0 }));
    const dt = retroDt(z, t);
    const wrap = (o) => { o.x = mod(o.x, w); o.y = mod(o.y, h); };
    const brocken = (x, y, gr) => {   // gr: 3 groß, 2 mittel, 1 klein – unregelmäßiger Umriss
      const r = [0, 22, 44, 78][gr] * m, n = 10 + Math.floor(Math.random() * 5), form = [];
      for (let i = 0; i < n; i++) form.push(0.6 + Math.random() * 0.5);   // zackiger Umriss
      const tempo = (40 + Math.random() * 50) * (4 - gr) * m, a = Math.random() * TAU;
      return { x, y, gr, r, form, dx: Math.cos(a) * tempo, dy: Math.sin(a) * tempo, w: Math.random() * TAU, dw: (Math.random() - 0.5) * 0.9 };
    };
    if (!z.schiff) z.schiff = { x: w / 2, y: h / 2, dx: 0, dy: 0, a: -Math.PI / 2, schub: 0 };
    if (!z.brocken.length) {   // neue Welle vom Rand
      z.welle++; ton("retro_asteroiden", "welle");
      for (let i = 0; i < 3 + Math.min(4, z.welle); i++) {
        const rand = Math.random() < 0.5;
        z.brocken.push(brocken(rand ? 0 : Math.random() * w, rand ? Math.random() * h : 0, 3));
      }
    }
    const s = z.schiff;
    // Schiff: nächsten Brocken anvisieren, Abstand halten, schießen
    let ziel = null, best = 1e12;
    z.brocken.forEach(b => { let ex = b.x - s.x, ey = b.y - s.y; ex -= Math.round(ex / w) * w; ey -= Math.round(ey / h) * h; const d = ex * ex + ey * ey; if (d < best) { best = d; ziel = { ex, ey, b }; } });
    if (z.sprung > 0) z.sprung -= dt;
    if (selbst("retro_asteroiden")) {   // 26.11.2026: selbst spielen – Schiff dreht zum Finger, halten = Schub + Dauerfeuer, tippen = Schuss
      const K = SPIEL.knopf; if (K.links || K.rechts || K.schub || K.feuer) z.tasten = true; if (SPIEL.halten) z.tasten = false;
      if (z.tasten) s.a += ((K.rechts ? 1 : 0) - (K.links ? 1 : 0)) * 4 * dt;
      else { const diff = mod(Math.atan2(SPIEL.y - s.y, SPIEL.x - s.x) - s.a + Math.PI, TAU) - Math.PI; s.a += klemm(diff, -5 * dt, 5 * dt); }
      s.schub = SPIEL.halten || K.schub ? 1 : 0; z.nachlade -= dt;
      // 29.11.2026 (Papa: „gerade bei Asteroiden richtig Gas geben“): satter Schub als Dauerklang, Spannungs-Puls wird mit
      // wenigen übrigen Brocken schneller, Laser bei Dauerfeuer etwas leiser
      dauerTon("retro_asteroiden", "schub", s.schub);
      dauerTon("retro_asteroiden", "puls", klemm(1 - (z.brocken.length - 1) / 12, 0.05, 1));
      if ((SPIEL.tipp !== z.tipp || SPIEL.halten || K.feuer) && z.nachlade <= 0) { const einzeln = SPIEL.tipp !== z.tipp; z.tipp = SPIEL.tipp;
        ton("retro_asteroiden", "laser", { laut: einzeln ? 1 : 0.65 });
        z.schuesse.push({ x: s.x + Math.cos(s.a) * 22 * m, y: s.y + Math.sin(s.a) * 22 * m, dx: Math.cos(s.a) * 720 * m + s.dx, dy: Math.sin(s.a) * 720 * m + s.dy, l: 1.1 }); z.nachlade = 0.25; }
    } else if (ziel) {
      const soll = Math.atan2(ziel.ey, ziel.ex), dist = Math.sqrt(best);
      let diff = mod(soll - s.a + Math.PI, TAU) - Math.PI;
      s.a += klemm(diff, -3.2 * dt, 3.2 * dt);
      s.schub = dist > 380 * m ? 1 : (dist < 200 * m ? -0.6 : 0.15);
      if (dist < ziel.b.r + 40 * m && z.sprung <= 0) {   // zu nah → Hyperraum
        for (let i = 0; i < 18; i++) z.funken.push({ x: s.x, y: s.y, dx: (Math.random() - 0.5) * 300 * m, dy: (Math.random() - 0.5) * 300 * m, l: 0.6, f: "#9fd8ff" });
        s.x = Math.random() * w; s.y = Math.random() * h; s.dx = s.dy = 0; z.sprung = 1.2;
      }
      z.nachlade -= dt;
      if (Math.abs(diff) < 0.18 && z.nachlade <= 0 && dist < 700 * m) {
        z.schuesse.push({ x: s.x + Math.cos(s.a) * 22 * m, y: s.y + Math.sin(s.a) * 22 * m, dx: Math.cos(s.a) * 720 * m + s.dx, dy: Math.sin(s.a) * 720 * m + s.dy, l: 1.1 });
        z.nachlade = 0.28;
      }
    }
    s.dx += Math.cos(s.a) * s.schub * 260 * m * dt; s.dy += Math.sin(s.a) * s.schub * 260 * m * dt;
    const reib = Math.pow(0.55, dt); s.dx *= reib; s.dy *= reib;
    s.x += s.dx * dt; s.y += s.dy * dt; wrap(s);
    z.brocken.forEach(b => { b.x += b.dx * dt; b.y += b.dy * dt; b.w += b.dw * dt; wrap(b); });
    z.schutz = Math.max(0, (z.schutz || 0) - dt);
    if (selbst("retro_asteroiden") && z.schutz <= 0 && z.brocken.some(b => Math.hypot(b.x - s.x, b.y - s.y) < b.r * 0.85 + 14 * m)) {
      for (let i = 0; i < 40; i++) { const a = Math.random() * TAU, v = (80 + Math.random() * 320) * m; z.funken.push({ x: s.x, y: s.y, dx: Math.cos(a) * v, dy: Math.sin(a) * v, l: 1, f: "#ffb050", strich: true }); }
      spielLeben("retro_asteroiden", "schild"); s.x = w / 2; s.y = h / 2; s.dx = s.dy = 0; z.schutz = 2.5; }
    // Schüsse treffen Brocken → teilen
    z.schuesse = z.schuesse.filter(q => {
      q.x += q.dx * dt; q.y += q.dy * dt; q.l -= dt; wrap(q);
      if (q.l <= 0) return false;
      const i = z.brocken.findIndex(b => Math.hypot(b.x - q.x, b.y - q.y) < b.r);
      if (i < 0) return true;
      const b = z.brocken.splice(i, 1)[0]; spielPunkt("retro_asteroiden", [0, 100, 50, 20][b.gr], "explosion", { groesse: b.gr });
      for (let k = 0; k < 10 + b.gr * 6; k++) { const a = Math.random() * TAU, v = (60 + Math.random() * 220) * m;
        z.funken.push({ x: b.x, y: b.y, dx: Math.cos(a) * v * 1.4, dy: Math.sin(a) * v * 1.4, l: 0.5 + Math.random() * 0.7, f: Math.random() < 0.7 ? "#6ff4ff" : "#ffffff", strich: Math.random() < 0.6 }); }
      if (b.gr > 1) { z.brocken.push(brocken(b.x, b.y, b.gr - 1)); z.brocken.push(brocken(b.x, b.y, b.gr - 1)); }
      return false;
    });
    z.funken = z.funken.filter(f => { f.x += f.dx * dt; f.y += f.dy * dt; f.l -= dt; return f.l > 0; });
    // ---- zeichnen
    flaeche(c, w, h, "#02040b");
    const g = c.createRadialGradient(w * 0.5, h * 0.5, 0, w * 0.5, h * 0.5, Math.max(w, h) * 0.7);
    g.addColorStop(0, "rgba(30,40,90,0.35)"); g.addColorStop(1, "rgba(0,0,0,0)"); c.fillStyle = g; c.fillRect(0, 0, w, h);
    for (let i = 0; i < 160; i++) {   // feiner Sternenhimmel, funkelt leicht
      const a = 0.25 + 0.55 * Math.abs(Math.sin(t * (0.3 + zufall(i, 3)) + i));
      c.fillStyle = "rgba(210,225,255," + a.toFixed(2) + ")";
      c.fillRect(zufall(i, 1) * w, zufall(i, 2) * h, zufall(i, 4) < 0.1 ? 2 * m : 1.2 * m, zufall(i, 4) < 0.1 ? 2 * m : 1.2 * m);
    }
    const leuchtStrich = (zeichnen, farbe) => {   // erst breit und schwach (Glühen), dann dünn und hell
      c.lineJoin = "round"; c.lineCap = "round";
      c.strokeStyle = farbe.replace("1)", "0.18)"); c.lineWidth = LINIE * 5; c.beginPath(); zeichnen(); c.stroke();
      c.strokeStyle = farbe; c.lineWidth = LINIE; c.beginPath(); zeichnen(); c.stroke();
    };
    // 26.11.2026 (Bild-Wunsch „Leucht-Look“): roter Glutball in der Ferne, türkiser Schein um jeden Brocken, Leuchtstaub
    const rx = mod(w * 0.78 + t * 6 * m, w * 1.3) - w * 0.15, ry = h * 0.82 + Math.sin(t * 0.1) * h * 0.04, rr = 70 * m;
    const rg = c.createRadialGradient(rx, ry, 0, rx, ry, rr * 1.6); rg.addColorStop(0, "rgba(255,40,40,0.95)"); rg.addColorStop(0.45, "rgba(220,20,30,0.75)"); rg.addColorStop(1, "rgba(160,0,20,0)");
    c.fillStyle = rg; c.beginPath(); c.arc(rx, ry, rr * 1.6, 0, TAU); c.fill();
    for (let i = 0; i < 40; i++) { c.fillStyle = "rgba(80,220,255," + (0.25 + 0.35 * zufall(i, 501)).toFixed(2) + ")"; c.beginPath(); c.arc(mod(zufall(i, 502) * w + t * 4 * m, w), zufall(i, 503) * h, 2.2 * m, 0, TAU); c.fill(); }
    c.save(); c.globalCompositeOperation = "lighter";
    z.brocken.forEach(b => { const hg = c.createRadialGradient(b.x, b.y, b.r * 0.3, b.x, b.y, b.r * 2); hg.addColorStop(0, "rgba(40,210,230,0.32)"); hg.addColorStop(1, "rgba(40,210,230,0)");
      c.fillStyle = hg; c.beginPath(); c.arc(b.x, b.y, b.r * 2, 0, TAU); c.fill(); });
    c.restore();
    z.brocken.forEach(b => leuchtStrich(() => {
      b.form.forEach((f, i) => { const a = b.w + i / b.form.length * TAU, x = b.x + Math.cos(a) * b.r * f, y = b.y + Math.sin(a) * b.r * f;
        if (i) c.lineTo(x, y); else c.moveTo(x, y); });
      c.closePath();
    }, "rgba(240,250,255,1)"));
    if (z.sprung <= 0.9 && !(z.schutz > 0 && mod(t * 8, 1) < 0.5)) {
      const ca = Math.cos(s.a), sa = Math.sin(s.a), P = (vx, vy) => [s.x + vx * ca - vy * sa, s.y + vx * sa + vy * ca], k = 28 * m;
      leuchtStrich(() => { const a = P(k * 1.3, 0), b = P(-k, k * 0.8), d = P(-k * 0.6, 0), e = P(-k, -k * 0.8);
        c.moveTo(a[0], a[1]); c.lineTo(b[0], b[1]); c.lineTo(d[0], d[1]); c.lineTo(e[0], e[1]); c.closePath(); }, "rgba(255,170,60,1)");
      if (s.schub > 0.2 && Math.sin(t * 40) > -0.3) leuchtStrich(() => {   // flackernder Antrieb
        const a = P(-k * 0.75, k * 0.4), b = P(-k * (1.4 + Math.random() * 0.5), 0), d = P(-k * 0.75, -k * 0.4);
        c.moveTo(a[0], a[1]); c.lineTo(b[0], b[1]); c.lineTo(d[0], d[1]); }, "rgba(255,170,90,1)");
    }
    z.schuesse.forEach(q => { c.fillStyle = "rgba(255,240,180,0.25)"; c.beginPath(); c.arc(q.x, q.y, 5 * m, 0, TAU); c.fill();
      c.fillStyle = "#fff6d8"; c.beginPath(); c.arc(q.x, q.y, 1.8 * m, 0, TAU); c.fill(); });
    c.save(); c.globalCompositeOperation = "lighter"; c.lineCap = "round";
    z.funken.forEach(f => { c.globalAlpha = klemm(f.l * 1.6, 0, 1);
      if (f.strich) { c.strokeStyle = f.f; c.lineWidth = 2 * m; c.beginPath(); c.moveTo(f.x, f.y); c.lineTo(f.x - f.dx * 0.05, f.y - f.dy * 0.05); c.stroke(); }
      else { c.fillStyle = f.f; c.beginPath(); c.arc(f.x, f.y, 2.2 * m, 0, TAU); c.fill(); } });
    c.restore(); c.globalAlpha = 1;
  };

  // ---- 🐸 Frosch-Kissenschlacht: zwei Frösche auf Seerosenblättern werfen sich abwechselnd Kissen zu
  const FROSCH = ["...gg.gg..", "..gwkgwkg.", ".ggggggggg", "gggggggmmg", ".gllllllg.", ".gg.gg.gg."];

  // ---- 🤠 Cowboy-Ritt: ein Pixel-Cowboy galoppiert durch die Prärie (Tafelberge, Kakteen, rollende Steppenläufer)
  const REITER = [
    [".....hhh........", "....hhhhh.......", ".....fff........", ".....sss........", "....sssss.....dd", ".....jjb.....dbb",
     "..bbbbbbbbbbbbb.", ".bbbbbbbbbbbbb..", "t.bbbbbbbbbbb...", "..b.b.....b.b...", ".b...b...b...b.."],
    [".....hhh........", "....hhhhh.......", ".....fff........", ".....sss........", "....sssss.....dd", ".....jjb.....dbb",
     "..bbbbbbbbbbbbb.", ".bbbbbbbbbbbbb..", "tt.bbbbbbbbbb...", "...bb.....bb....", "...b.b...b.b...."],
  ];
  const REITER_F = { h: "#6b3f19", f: "#f2c29b", s: "#e03131", j: "#3b5bdb", b: "#8d5524", d: "#3d2510", t: "#3d2510" };



  // ================= 25.11.2026 (Wunsch „die neuen Schoner dürfen wesentlich detailreicher sein“) =================
  // Fertige, freie Grafiken (CC0, siehe static/hg_bilder/LIZENZEN.txt) statt selbst gemalter Pixel. Mehrere Bildebenen.
  const HGB = "/static/hg_bilder/";
  function bildDa(b) { return !!(b && b.complete && b.naturalWidth); }
  function streifenBild(c, bild, nr, bw, bh, x, y, s, spiegeln) {   // Bild nr aus einem Streifen gleich großer Bilder (25.11.: eigener Name – „blatt“ ist der Matrix-Zeichensatz!)
    if (!bildDa(bild)) return false;
    if (spiegeln) {
      c.save(); c.translate(Math.round(x + bw * s), Math.round(y)); c.scale(-1, 1);
      c.drawImage(bild, nr * bw, 0, bw, bh, 0, 0, Math.round(bw * s), Math.round(bh * s)); c.restore();
    } else c.drawImage(bild, nr * bw, 0, bw, bh, Math.round(x), Math.round(y), Math.round(bw * s), Math.round(bh * s));
    return true;
  }
  function band(c, bild, sx, sy, sw, sh, versatz, y, s, w) {   // waagrecht endlos wiederholen (y in Bildschirm-Punkten!)
    if (!bildDa(bild)) return;
    const bw = sw * s, x0 = -mod(versatz * s, bw);
    for (let x = x0; x < w; x += bw) c.drawImage(bild, sx, sy, sw, sh, Math.floor(x), Math.round(y), Math.ceil(bw) + 1, Math.round(sh * s));
  }

  // ---- 🦊 Fuchs-Abenteuer: Fuchs rennt durch den Zauberwald, springt über Lücken, Opossums und Frösche, sammelt Kirschen
  //      und Edelsteine; ein Adler zieht vorbei, Glühwürmchen schweben. Welt = fester Zufall je Abschnitt (64 Bildpunkte).
  MALER.retro_fuchs = function (c, w, h, t, p, k) {
    // 25.11.2026: ganzzahlig vergrößern (jedes Pixel gleich groß), Szene unten ausrichten; oben ragt nur das dunkle Blätterdach heraus
    const V = 272, s = Math.max(1, Math.round(h / V)), B = (n) => k.bild(HGB + "fuchs/" + n + ".png");
    const z = retroZustand(c, "fuchs", w, h, () => ({ x: 0, y: 0, vy: 0, boden: true, gesammelt: {}, funken: [] }));
    const dt = retroDt(z, t), TEMPO = 82, G = 640, BODEN = 205, ABS = 64;
    c.imageSmoothingEnabled = false;
    z.x += TEMPO * dt;
    const sichtV = w / s, fx = Math.round(sichtV * 0.3), fw = z.x + fx;          // Fuchs: Bildschirm- und Welt-Position
    const istLuecke = (i) => i > 3 && zufall(i, 71) < 0.2 && !(zufall(i - 1, 71) < 0.2);
    const abschnitt = (i) => {
      const luecke = istLuecke(i), r = zufall(i, 72);
      return { luecke, opossum: !luecke && i > 4 && r < 0.22, frosch: !luecke && i > 4 && r >= 0.22 && r < 0.36,
               kirschen: !luecke && zufall(i, 73) < 0.45, edel: luecke };
    };
    // Hintergrund: Waldtiefe (langsam), Bäume (mittel)
    flaeche(c, w, h, "#232200");
    c.save(); c.translate(0, Math.round(h - V * s));
    band(c, B("wald_hinten"), 0, 0, 160, 272, z.x * 0.12, 0, s, w);
    band(c, B("wald_mitte"), 0, 0, 384, 272, z.x * 0.4, 0, s, w);
    // Glühwürmchen vor den Bäumen
    const nGl = Math.round(26 * klemm(p.menge, 0.4, 1.2));
    for (let i = 0; i < nGl; i++) {
      const gx = mod(zufall(i, 81) * sichtV * 1.3 - z.x * 0.55 + Math.sin(t * 0.7 + i) * 8, sichtV * 1.3) - sichtV * 0.15;
      const gy = 70 + zufall(i, 82) * 120 + Math.sin(t * 0.9 + i * 2.1) * 6, hell = 0.35 + 0.65 * Math.max(0, Math.sin(t * 2 + i * 1.3));
      c.fillStyle = "rgba(220,255,140," + (hell * 0.9).toFixed(2) + ")";
      c.fillRect(Math.round(gx * s), Math.round(gy * s), Math.ceil(s), Math.ceil(s));
      c.fillStyle = "rgba(220,255,140," + (hell * 0.18).toFixed(2) + ")";
      c.fillRect(Math.round((gx - 1) * s), Math.round((gy - 1) * s), Math.ceil(3 * s), Math.ceil(3 * s));
    }
    // Boden, Gegenstände, Tiere
    const boden = B("boden"), hindernisse = [];
    const bodenStueck = (sx, xs, spiegeln) => {
      const bw = Math.ceil(64 * s) + 1, y = Math.round((BODEN - 2) * s), bh = Math.round(69 * s);
      if (spiegeln) { c.save(); c.translate(Math.floor(xs) + bw - 1, 0); c.scale(-1, 1); c.drawImage(boden, sx, 11, 64, 69, 0, y, bw, bh); c.restore(); }
      else c.drawImage(boden, sx, 11, 64, 69, Math.floor(xs), y, bw, bh);
    };
    const erster = Math.floor(z.x / ABS) - 1, letzter = Math.floor((z.x + sichtV) / ABS) + 1;
    for (let i = erster; i <= letzter; i++) {
      const a = abschnitt(i), xw = i * ABS, xs = (xw - z.x) * s;
      if (a.luecke) { hindernisse.push([xw + 4, xw + ABS - 4]); }
      else {
        if (bildDa(boden)) {   // Kante nach einer Lücke: rundes Stück, vor einer Lücke dasselbe gespiegelt, sonst glatter Block
          if (istLuecke(i - 1)) bodenStueck(96, xs, false);
          else if (istLuecke(i + 1)) bodenStueck(96, xs, true);
          else bodenStueck(16, xs, false);
        }
        c.fillStyle = "#1c1612"; c.fillRect(Math.floor(xs), Math.round((BODEN + 66) * s), Math.ceil(64 * s) + 1, h);
      }
      if (a.kirschen) for (let m = 0; m < 3; m++) {
        const id = i * 10 + m, ix = xw + 14 + m * 16;
        if (z.gesammelt[id]) continue;
        if (ix < fw + 14) { z.gesammelt[id] = 1; z.funken.push({ x: ix, y: BODEN - 34, t0: t }); continue; }
        streifenBild(c, B("kirsche"), Math.floor(t * 8 + m) % 5, 21, 21, (ix - 10 - z.x) * s, (BODEN - 44 + Math.sin(t * 3 + m) * 2) * s, s);
      }
      if (a.edel) {
        const id = i * 10 + 9, ix = xw + ABS / 2;
        if (!z.gesammelt[id]) {
          if (ix < fw + 12) { z.gesammelt[id] = 1; z.funken.push({ x: ix, y: BODEN - 62, t0: t }); }
          else streifenBild(c, B("edelstein"), Math.floor(t * 8) % 5, 15, 13, (ix - 7 - z.x) * s, (BODEN - 66 + Math.sin(t * 2.5) * 3) * s, s);
        }
      }
      if (a.opossum) {   // trippelt auf seinem Stück Boden hin und her
        const ox = xw + 14 + (Math.sin(t * 0.8 + i) * 0.5 + 0.5) * 16;
        hindernisse.push([ox + 4, ox + 32]);
        streifenBild(c, B("opossum"), Math.floor(t * 10) % 6, 36, 28, (ox - z.x) * s, (BODEN - 26) * s, s);
      }
      if (a.frosch) {   // sitzt und quakt, hüpft ab und zu auf der Stelle
        const fxw = xw + 26, ph = mod(t + zufall(i, 75) * 4, 4), hoch = ph < 0.6 ? Math.sin(ph / 0.6 * Math.PI) * 18 : 0;
        hindernisse.push([fxw + 4, fxw + 30]);
        if (hoch > 0) streifenBild(c, B("frosch_sprung"), ph < 0.3 ? 1 : 2, 35, 32, (fxw - z.x) * s, (BODEN - 30 - hoch) * s, s, true);
        else {   // meistens ruhig sitzen, ab und zu die Kehle aufblasen (quaken)
          const QUAK = [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 2, 3, 3, 2, 1];
          streifenBild(c, B("frosch_sitzt"), QUAK[Math.floor(t * 6 + zufall(i, 76) * 16) % QUAK.length], 35, 32, (fxw - z.x) * s, (BODEN - 30) * s, s, true);
        }
      }
    }
    // Fuchs: springt, sobald ein Hindernis kurz vor ihm liegt; landet immer wieder auf Bodenhöhe (fällt nie hinein)
    if (z.boden) {
      const vorne = fw + 26;
      if (hindernisse.some(([a]) => a > vorne - 4 && a < vorne + 16)) { z.vy = -215; z.boden = false; }
    } else {
      z.vy += G * dt; z.y += z.vy * dt;
      if (z.y >= 0) { z.y = 0; z.vy = 0; z.boden = true; }
    }
    if (z.boden) streifenBild(c, B("fuchs_lauf"), Math.floor(t * 12) % 6, 33, 32, fx * s, (BODEN - 30) * s, s);
    else streifenBild(c, B("fuchs_sprung"), z.vy < 0 ? 0 : 1, 33, 32, fx * s, (BODEN - 30 + z.y) * s, s);
    // Funkeln beim Einsammeln
    z.funken = z.funken.filter(f => t - f.t0 < 0.4 && t >= f.t0);
    z.funken.forEach(f => streifenBild(c, B("funkeln"), Math.min(3, Math.floor((t - f.t0) / 0.1)), 32, 32, (f.x - 16 - z.x) * s, (f.y - 16) * s, s));
    if (Object.keys(z.gesammelt).length > 400) {   // alte Merker aufräumen (längst vorbei)
      const grenze = Math.floor(z.x / ABS) * 10 - 50; Object.keys(z.gesammelt).forEach(key => { if (+key < grenze) delete z.gesammelt[key]; });
    }
    // Adler: alle 25 s quer über den Himmel (von rechts nach links), mit Flügelschlag
    const ap = mod(t, 25) / 9;
    if (ap < 1) streifenBild(c, B("adler"), Math.floor(t * 9) % 4, 40, 41, sichtV * s * (1.05 - ap * 1.25), (40 + Math.sin(ap * 6) * 14) * s, s);
    c.restore();
  };

  // ---- 🐠 Aquarium: Lichtstrahlen, Seegras, das sich wiegt, Fische in mehreren Tiefen, aufsteigende Luftblasen
  MALER.natur_aquarium = function (c, w, h, t, p, k) {
    const B = (n) => k.bild(HGB + "aquarium/" + n + ".png"), s = h / 1080, G0 = 128;
    c.imageSmoothingEnabled = true;
    const wasser = c.createLinearGradient(0, 0, 0, h);
    wasser.addColorStop(0, "#3aa0d8"); wasser.addColorStop(0.55, "#1f6fae"); wasser.addColorStop(1, "#0f3f73");
    flaeche(c, w, h, wasser);
    // Lichtstrahlen von oben (wandern langsam)
    for (let i = 0; i < 6; i++) {
      const x = w * (zufall(i, 91) + 0.04 * Math.sin(t * 0.13 + i)), b = w * (0.05 + zufall(i, 92) * 0.06), a = 0.06 + 0.04 * Math.sin(t * 0.4 + i * 1.7);
      const g = c.createLinearGradient(0, 0, 0, h * 0.85);
      g.addColorStop(0, "rgba(255,255,230," + a.toFixed(3) + ")"); g.addColorStop(1, "rgba(255,255,230,0)");
      c.fillStyle = g; c.beginPath(); c.moveTo(x - b * 0.3, 0); c.lineTo(x + b * 0.3, 0);
      c.lineTo(x + b * 1.4 - w * 0.08, h * 0.85); c.lineTo(x - b * 0.4 - w * 0.08, h * 0.85); c.closePath(); c.fill();
    }
    // hinten: blasse Felsen und Seegras
    const HINTEN = ["background_seaweed_a", "background_rock_a", "background_seaweed_c", "background_seaweed_e", "background_rock_b", "background_seaweed_g"];
    for (let i = 0; i < 10; i++) {
      const bild = B(HINTEN[i % HINTEN.length]); if (!bildDa(bild)) continue;
      const g = (1.6 + zufall(i, 93) * 1.2) * s * G0, x = (i / 10) * w + zufall(i, 94) * w * 0.08 - g * 0.2;
      c.globalAlpha = 0.5; c.drawImage(bild, x, h * 0.88 - g, g, g); c.globalAlpha = 1;
    }
    const FISCHE = ["fish_blue", "fish_orange", "fish_green", "fish_pink", "fish_red", "fish_brown"];
    // 26.11.2026 (Wunsch „Aquarium mit den neuen Fischen“): gezeichnete Riff-Fische (NUIAZ/aquarium-screensaver, MIT), dazu Wal und Hai
    const RIFF = ["butterflyfish", "copperband", "emperor", "regalTang", "clownfish"], R = n => k.bild(HGB + "riff/" + n + ".png");
    function fisch(i, tiefe) {
      const riff = zufall(i, 120) < 0.55, name = riff ? RIFF[i % RIFF.length] : FISCHE[i % FISCHE.length], bild = riff ? R(name) : B(name); if (!bildDa(bild)) return;
      const tempo = (28 + zufall(i, 95) * 40) * (0.5 + tiefe) * s, rechts = zufall(i, 96) < 0.5, weg = w + 300 * s;
      const lauf = mod(zufall(i, 97) * weg + t * tempo, weg), x = (rechts ? lauf : weg - lauf) - 150 * s;
      const y = h * (0.1 + zufall(i, 98) * 0.6) + Math.sin(t * 0.8 + i * 2.3) * 18 * s;
      const g = G0 * s * (0.5 + tiefe * 1.4), kipp = Math.cos(t * 0.8 + i * 2.3) * 0.08;
      c.save(); c.translate(x, y); c.rotate(rechts ? kipp : -kipp); c.scale(rechts ? 1 : -1, 1 + Math.sin(t * 6 + i) * 0.02);
      c.globalAlpha = 0.5 + tiefe * 0.5; if (riff) c.drawImage(bild, -g * 0.45, -g * 0.3, g * 0.9, g * 0.6); else c.drawImage(bild, -g / 2, -g / 2, g, g); c.restore(); c.globalAlpha = 1;
    }
    const gross = (name, periode, y0, g, alpha, versatz) => {   // Wal/Hai: zieht langsam hin und zurück
      const bild = R(name); if (!bildDa(bild)) return;
      const runde = Math.floor((t + versatz) / periode), q = mod(t + versatz, periode) / periode, rechts = runde % 2 === 0;
      const x = (rechts ? q : 1 - q) * (w + g * 2) - g, y = y0 + Math.sin(t * 0.4 + versatz) * 20 * s;
      c.save(); c.translate(x, y); c.scale(rechts ? 1 : -1, 1 + Math.sin(t * 1.2) * 0.015); c.globalAlpha = alpha; c.drawImage(bild, -g / 2, -g * 0.21, g, g * 0.42); c.restore(); c.globalAlpha = 1;
    };
    const n = Math.round(22 * klemm(p.menge, 0.5, 1.2));
    gross("whale", 110, h * 0.28, w * 0.42, 0.4, 0);   // ganz hinten der Wal, blass
    for (let i = 0; i < n; i++) if (zufall(i, 99) < 0.5) fisch(i, 0.1 + zufall(i, 100) * 0.3);   // hinten: klein, blass
    gross("shark", 70, h * 0.52, w * 0.24, 0.85, 35);
    // Fischschwarm: kleine Fische ziehen gemeinsam in einem Bogen durchs Bild (alle 40 s, abwechselnd hin und zurück)
    const sb = B("fish_orange"), runde = Math.floor(t / 40), sp = mod(t, 40) / 40;
    if (bildDa(sb)) for (let j = 0; j < 14; j++) {
      const rechts = runde % 2 === 0, q = sp * 1.4 - 0.2 - zufall(j, 107) * 0.12;
      if (q < -0.1 || q > 1.1) continue;
      const x = (rechts ? q : 1 - q) * w, y = h * (0.35 + 0.12 * Math.sin(q * 5 + runde)) + (zufall(j, 108) - 0.5) * h * 0.12 + Math.sin(t * 3 + j) * 4 * s;
      const g = G0 * s * (0.32 + zufall(j, 109) * 0.1);
      c.save(); c.translate(x, y); c.scale(rechts ? 1 : -1, 1); c.globalAlpha = 0.8; c.drawImage(sb, -g / 2, -g / 2, g, g); c.restore(); c.globalAlpha = 1;
    }
    // Sandboden mit wanderndem Lichtschimmer
    const sg = G0 * s * 1.6;
    for (let x = 0, j = 0; x < w; x += sg - 2, j++) {
      const b = B(j % 2 ? "terrain_sand_top_b" : "terrain_sand_top_a"); if (bildDa(b)) c.drawImage(b, x, h - sg * 0.92, sg, sg);
    }
    for (let i = 0; i < 18; i++) {
      const x = mod(zufall(i, 110) * w + Math.sin(t * 0.35 + i) * 60 * s, w), y = h - sg * (0.15 + zufall(i, 111) * 0.6);
      const a = 0.08 + 0.08 * Math.sin(t * 1.3 + i * 2.2);
      c.fillStyle = "rgba(255,255,255," + Math.max(0, a).toFixed(3) + ")";
      c.beginPath(); c.ellipse(x, y, (40 + zufall(i, 112) * 50) * s, (8 + zufall(i, 113) * 8) * s, 0, 0, Math.PI * 2); c.fill();
    }
    // vorne: Seegras, das sich in der Strömung wiegt, und Steine
    const GRAS = ["seaweed_green_a", "seaweed_pink_b", "seaweed_green_c", "seaweed_orange_a", "seaweed_green_b", "seaweed_pink_c",
                  "seaweed_grass_a", "seaweed_green_d", "seaweed_pink_a", "seaweed_orange_b"];
    for (let i = 0; i < 15; i++) {
      const stein = i % 5 === 2, bild = B(stein ? (i % 2 ? "rock_a" : "rock_b") : GRAS[i % GRAS.length]); if (!bildDa(bild)) continue;
      const g = (stein ? 1.1 : 1.5 + zufall(i, 101) * 1.1) * G0 * s, x = (i / 15) * w + zufall(i, 102) * w * 0.05, y = h - sg * 0.42;
      c.save(); c.translate(x + g / 2, y);
      if (!stein) c.transform(1, 0, Math.sin(t * 0.9 + i * 0.8) * 0.12, 1, 0, 0);   // wiegen: oben stärker als unten
      c.drawImage(bild, -g / 2, -g, g, g); c.restore();
    }
    for (let i = 0; i < n; i++) if (zufall(i, 99) >= 0.5) fisch(i, 0.6 + zufall(i, 100) * 0.4);   // vorne: groß, kräftig
    // feines Schwebeplankton: winzige Punkte, die langsam treiben und im Licht glitzern
    for (let i = 0; i < Math.round(90 * klemm(p.menge, 0.5, 1.2)); i++) {
      const x = mod(zufall(i, 120) * w + t * (6 + zufall(i, 121) * 10) * s + Math.sin(t * 0.5 + i) * 12 * s, w);
      const y = mod(zufall(i, 122) * h * 0.85 - t * (2 + zufall(i, 123) * 4) * s, h * 0.85), g = (1 + zufall(i, 124) * 2.2) * s;
      const a = 0.25 + 0.35 * Math.max(0, Math.sin(t * 1.7 + i * 1.9));
      c.fillStyle = "rgba(220,240,255," + a.toFixed(2) + ")"; c.fillRect(x, y, g, g);
    }
    // Luftblasen steigen auf und wackeln
    const BL = ["bubble_a", "bubble_b", "bubble_c"], nb = Math.round(24 * klemm(p.menge, 0.5, 1.2));
    for (let i = 0; i < nb; i++) {
      const bild = B(BL[i % 3]); if (!bildDa(bild)) continue;
      const tempo = (60 + zufall(i, 103) * 90) * s, y = h * 1.05 - mod(zufall(i, 104) * h * 1.1 + t * tempo, h * 1.1), g = (14 + zufall(i, 105) * 26) * s;
      const x = w * (0.1 + 0.8 * zufall(Math.floor(i / 3), 106)) + Math.sin(t * 2 + i) * 10 * s + (i % 3) * 18 * s;
      c.globalAlpha = 0.85; c.drawImage(bild, x, y, g, g); c.globalAlpha = 1;
    }
  };


  // ---- 🏰 Burg bei Nacht (25.11.2026): Kamera schwenkt langsam an der Burg entlang, Fackeln flackern mit Funken,
  //      Sterne funkeln, ein Adler zieht vorbei, ein Fuchs hält auf der Mauer Wache.
  //      Grafik: „Fort of Illusion“ von ansimuz (frei verwendbar), Fuchs/Adler aus „Sunny Land“ (gemeinfrei).
  MALER.retro_burg = function (c, w, h, t, p, k) {
    const V = 272, BW = 895, s = Math.max(1, Math.round(h / V)), B = (n) => k.bild(HGB + n + ".png");
    c.imageSmoothingEnabled = false;
    flaeche(c, w, h, "#202020");
    c.save(); c.translate(0, Math.round(h - V * s));
    const sicht = w / s, weg = Math.max(0, BW - sicht);
    const ox = weg * (0.5 - 0.5 * Math.cos(t * 2 * Math.PI / 150));   // Schwenk hin und zurück (2,5 Min.), stufenlos
    const burg = B("burg/burg");
    if (bildDa(burg)) c.drawImage(burg, Math.round(-ox * s), 0, BW * s, V * s);
    // Sterne im dunklen Himmel oben
    for (let i = 0; i < 40; i++) {
      const x = zufall(i, 160) * BW - ox, y = 2 + zufall(i, 161) * 26;
      const a = 0.3 + 0.7 * Math.max(0, Math.sin(t * (0.8 + zufall(i, 162)) + i * 3.1));
      c.fillStyle = "rgba(220,230,255," + a.toFixed(2) + ")"; c.fillRect(Math.round(x * s), Math.round(y * s), s, s);
    }
    // Fackeln: warmer, flackernder Schein + aufsteigende Funken
    [[144, 66], [478, 164]].forEach(([fx, fy], j) => {
      const x = (fx - ox) * s, y = fy * s, fl = 0.75 + 0.25 * Math.sin(t * 9 + j) * Math.sin(t * 5.3 + j * 2);
      const g = c.createRadialGradient(x, y, 0, x, y, 46 * s * fl);
      g.addColorStop(0, "rgba(255,190,80,0.28)"); g.addColorStop(1, "rgba(255,150,40,0)");
      c.fillStyle = g; c.fillRect(x - 50 * s, y - 50 * s, 100 * s, 100 * s);
      for (let i = 0; i < 6; i++) {
        const lt = mod(t * 0.9 + zufall(i + j * 10, 163), 1), sx = fx + Math.sin(t * 3 + i * 2) * 3 * lt, sy = fy - 4 - lt * 26;
        c.fillStyle = "rgba(255," + Math.round(200 - lt * 120) + ",60," + (1 - lt).toFixed(2) + ")";
        c.fillRect(Math.round((sx - ox) * s), Math.round(sy * s), s, s);
      }
    });
    // Fuchs als Wache auf dem rechten Laufweg: geht hin und her, bleibt ab und zu stehen
    const lauf = mod(t, 40) / 40, hin = lauf < 0.5, q = hin ? lauf * 2 : (1 - lauf) * 2;
    const steht = Math.sin(t * 0.9) > 0.85;
    const fuchsX = 560 + q * 280;
    if (steht) streifenBild(c, B("fuchs/fuchs_sitzt"), Math.floor(t * 6) % 4, 33, 32, (fuchsX - ox) * s, 178 * s, s, !hin);
    else streifenBild(c, B("fuchs/fuchs_lauf"), Math.floor(t * 10) % 6, 33, 32, (fuchsX - ox) * s, 178 * s, s, !hin);
    // Adler: alle 30 s quer über die Burg
    const ap = mod(t, 30) / 10;
    if (ap < 1) streifenBild(c, B("fuchs/adler"), Math.floor(t * 9) % 4, 40, 41, sicht * s * (1.05 - ap * 1.25), (36 + Math.sin(ap * 5) * 10) * s, s);
    c.restore();
  };

  // ---- 👾 Sternen-Abwehr (25.11.2026, Wunsch „wie Free Invaders, sehr fein“): eigene Wesen in feinen Neonlinien –
  //      Quallen, Sechseck-Käfer und Augen-Wesen – rücken in Formation hin und her und kommen tiefer; unten wehrt ein
  //      Schiff sie ab und weicht ihren Leuchttropfen aus. Eigene Figuren im Spielprinzip (kein Nachbau eines Spiels).
  function gluehStrich(c, zeichnen, farbe, linie) {   // breit und schwach (Glühen), dann dünn und hell
    c.lineJoin = "round"; c.lineCap = "round";
    c.strokeStyle = farbe.replace("1)", "0.2)"); c.lineWidth = linie * 5; c.beginPath(); zeichnen(); c.stroke();
    c.strokeStyle = farbe; c.lineWidth = linie; c.beginPath(); zeichnen(); c.stroke();
  }
  MALER.retro_abwehr = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080, L = Math.max(1, 1.7 * m), SP = 9, ZE = 4, AB = 120 * m, ZA = 92 * m;
    const z = retroZustand(c, "abwehr", w, h, () => ({ welle: 0, wesen: [], ox: 0, oy: 0, richt: 1, schiff: w / 2, ziel: w / 2,
      schuesse: [], tropfen: [], funken: [], nachlade: 0, kapseln: [], waffe: null, waffeZeit: 0, manuell: false, feuerZ: SPIEL.feuer,
      wackel: 0, blitz: 0, altX: w / 2, boss: null }));
    const dt = retroDt(z, t);
    const breite = (SP - 1) * AB;
    if ((!z.wesen.some(a => a.lebt) && !z.boss) || z.oy > h * 0.42) {   // neue Welle (alle getroffen oder zu tief)
      if (z.oy > h * 0.42) spielLeben("retro_abwehr");   // gelandet: kostet ein Leben
      z.welle++; ton("retro_abwehr", "welle"); z.wesen = []; z.ox = (w - breite) / 2; z.oy = 0; z.richt = 1;
      // 01.12.2026 (Papa/Max: „und ein Boss-Endgegner“): jede 3. Welle kommt das Mutterschiff statt der Formation
      if (z.welle % 3 === 0) { const leben = 30 + z.welle * 4; z.boss = { x: w / 2, y: 230 * m, hp: leben, max: leben, richt: 1, takt: 1.5, treffer: 0 }; }
      else for (let r = 0; r < ZE; r++) for (let s = 0; s < SP; s++) z.wesen.push({ r, s, art: r === 0 ? 2 : (r === 1 ? 1 : 0), lebt: true });
    }
    const lebende = z.wesen.filter(a => a.lebt);
    const tempo = (40 + (SP * ZE - lebende.length) * 4.5) * m;   // je weniger, desto schneller
    z.ox += z.richt * tempo * dt;
    const minS = Math.min(...lebende.map(a => a.s)), maxS = Math.max(...lebende.map(a => a.s));
    if (z.ox + maxS * AB > w - 90 * m || z.ox + minS * AB < 90 * m) { z.richt *= -1; z.ox += z.richt * tempo * dt * 2; z.oy += 26 * m; }
    const pos = (a) => [z.ox + a.s * AB, 150 * m + z.oy + a.r * ZA];
    // Schiff: zielt auf eine Spalte, weicht Tropfen aus
    const sy = h - 120 * m;
    if (Math.abs(z.ziel - z.schiff) < 6 * m || Math.random() < dt * 0.4) {
      const a = lebende[Math.floor(Math.random() * lebende.length)]; if (a) z.ziel = pos(a)[0];
    }
    const gefahr = z.tropfen.find(d => Math.abs(d.x - z.schiff) < 40 * m && d.y > sy - 260 * m && d.y < sy);
    if (gefahr) z.ziel = z.schiff + (gefahr.x < z.schiff ? 1 : -1) * 160 * m;
    else if (z.kapseln.length && z.kapseln[0].y > h * 0.45) z.ziel = z.kapseln[0].x;   // Vorführung: Extra-Waffe einsammeln
    else if (z.boss && Math.random() < dt * 2) z.ziel = z.boss.x;
    if (selbst("retro_abwehr")) { const K = SPIEL.knopf; if (K.links || K.rechts) { z.tasten = true; z.ziel = z.schiff + (K.rechts ? 200 : -200) * m; } else if (SPIEL.halten || !z.tasten) { z.tasten = false; z.ziel = SPIEL.x; } else z.ziel = z.schiff; }   // Finger oder ◀ ▶
    z.ziel = klemm(z.ziel, 80 * m, w - 80 * m);
    z.schiff += klemm(z.ziel - z.schiff, -420 * m * dt, 420 * m * dt);
    z.nachlade -= dt;
    // 01.12.2026 (Papa/Max: „3 Extra-Waffen“, „mit Controller schneller und selber schießen“): 🔥-Taste bzw. Controller-X
    // schaltet auf eigenes Schießen um (schneller nachladen, mehr Schüsse); ohne 🔥 schießt das Schiff wie bisher von selbst.
    z.waffeZeit = Math.max(0, z.waffeZeit - dt); if (z.waffeZeit <= 0) z.waffe = null;
    const K2 = SPIEL.knopf || {}, neuDruck = selbst("retro_abwehr") && SPIEL.feuer !== z.feuerZ;
    if (neuDruck || (selbst("retro_abwehr") && K2.feuer)) z.manuell = true;
    z.feuerZ = SPIEL.feuer;
    const blitzW = z.waffe === "blitz", maxSchuss = z.manuell ? (blitzW ? 14 : 8) : (blitzW ? 6 : 2);
    const will = z.manuell ? (neuDruck || K2.feuer) : true;
    if (will && (z.nachlade <= 0 || (neuDruck && z.nachlade < 0.1)) && z.schuesse.length < maxSchuss) {
      const v = (blitzW ? 1500 : 900) * m, y0 = sy - 30 * m;
      if (z.waffe === "doppel") z.schuesse.push({ x: z.schiff - 16 * m, y: y0, dx: 0, v }, { x: z.schiff + 16 * m, y: y0, dx: 0, v });
      else if (z.waffe === "faecher") [-260, 0, 260].forEach(dx => z.schuesse.push({ x: z.schiff, y: y0, dx: dx * m, v }));
      else z.schuesse.push({ x: z.schiff, y: y0, dx: 0, v });
      z.nachlade = (z.manuell ? 0.18 : 0.55) * (blitzW ? 0.4 : 1);
      ton("retro_abwehr", "laser", { hoehe: z.waffe ? 1.5 : 1.25, laut: 0.5 });
    }
    if (z.boss) {   // Mutterschiff: schwebt hin und her, schießt Salven aus drei Tropfen
      const B = z.boss; B.x += B.richt * (150 + (1 - B.hp / B.max) * 160) * m * dt;
      if (B.x > w - 230 * m || B.x < 230 * m) { B.richt *= -1; B.x = klemm(B.x, 230 * m, w - 230 * m); }
      B.y = 230 * m + Math.sin(t * 1.3) * 30 * m; B.takt -= dt; B.treffer = Math.max(0, B.treffer - dt);
      if (B.takt <= 0) { B.takt = Math.max(0.55, 1.4 - (1 - B.hp / B.max)); ton("retro_abwehr", "laser", { hoehe: 0.5, laut: 0.4 });
        for (const dx of [-70, 0, 70]) z.tropfen.push({ x: B.x + dx * m, y: B.y + 60 * m, f: "rgba(255,90,90,1)", dx: dx * 0.9 * m }); }
    }
    if (Math.random() < dt * (0.6 + z.welle * 0.15) && lebende.length) {   // ein Wesen lässt einen Leuchttropfen fallen
      const a = lebende[Math.floor(Math.random() * lebende.length)], q = pos(a);
      z.tropfen.push({ x: q[0], y: q[1] + 20 * m, f: ["rgba(120,255,200,1)", "rgba(255,120,220,1)", "rgba(140,200,255,1)"][a.art] });
    }
    z.schuesse = z.schuesse.filter(q => {
      q.y -= (q.v || 900 * m) * dt; q.x += (q.dx || 0) * dt; if (q.y < 0 || q.x < 0 || q.x > w) return false;
      const B = z.boss;
      if (B && Math.abs(q.x - B.x) < 150 * m && Math.abs(q.y - B.y) < 55 * m) {   // Treffer am Boss
        B.hp--; B.treffer = 0.12; spielPunkt("retro_abwehr", 5, "explosion", { groesse: 1 });
        for (let k = 0; k < 8; k++) { const an = Math.random() * TAU, v = (80 + Math.random() * 200) * m;
          z.funken.push({ x: q.x, y: q.y, dx: Math.cos(an) * v, dy: Math.sin(an) * v, l: 0.5, f: "#ff9d5c" }); }
        if (B.hp <= 0) {   // besiegt: Riesen-Explosion, 500 Punkte, sicher eine Extra-Waffe
          spielPunkt("retro_abwehr", 500, "explosion", { groesse: 3 }); z.wackel = 0.6;
          for (let k = 0; k < 160; k++) { const an = Math.random() * TAU, v = (80 + Math.random() * 650) * m;
            z.funken.push({ x: B.x + (Math.random() - 0.5) * 200 * m, y: B.y, dx: Math.cos(an) * v, dy: Math.sin(an) * v, l: 0.8 + Math.random() * 1.4, f: ["#ff5a5a", "#ffd25a", "#ffffff", "#ff8ce6"][k % 4] }); }
          z.kapseln.push({ x: B.x, y: B.y, art: ["doppel", "faecher", "blitz"][Math.floor(Math.random() * 3)] }); z.boss = null; }
        return false;
      }
      const a = lebende.find(b => { const [bx, by] = pos(b); return Math.abs(bx - q.x) < 34 * m && Math.abs(by - q.y) < 26 * m; });
      if (!a) return true;
      a.lebt = false; spielPunkt("retro_abwehr", [10, 20, 30][a.art], "explosion", { groesse: 1 }); const [bx, by] = pos(a);
      if (!z.kapseln.length && Math.random() < 0.1) z.kapseln.push({ x: bx, y: by, art: ["doppel", "faecher", "blitz"][Math.floor(Math.random() * 3)] });   // Extra-Waffe fällt
      for (let k = 0; k < 22; k++) { const an = Math.random() * TAU, v = (50 + Math.random() * 240) * m;
        z.funken.push({ x: bx, y: by, dx: Math.cos(an) * v, dy: Math.sin(an) * v, l: 0.4 + Math.random() * 0.6, f: ["#7dffd0", "#ff8ce6", "#9fd0ff"][a.art] }); }
      return false;
    });
    z.schutz = Math.max(0, (z.schutz || 0) - dt);
    z.tropfen = z.tropfen.filter(d => { d.y += 330 * m * dt; d.x += (d.dx || 0) * dt;
      if (selbst("retro_abwehr") && z.schutz <= 0 && Math.abs(d.x - z.schiff) < 36 * m && Math.abs(d.y - sy) < 26 * m) {   // Treffer!
        // 01.12.2026 (Papa: „muss sich katastrophal anhören – buumm bäähn krabum ächts“): Riesen-Krach, Wackeln, roter Blitz
        z.schutz = 2; z.wackel = 0.8; z.blitz = 1; spielLeben("retro_abwehr", "katastrophe"); z.waffe = null;
        for (let k = 0; k < 90; k++) { const an = Math.random() * TAU, v = (60 + Math.random() * 520) * m;
          z.funken.push({ x: z.schiff, y: sy, dx: Math.cos(an) * v, dy: Math.sin(an) * v - 120 * m, l: 0.6 + Math.random() * 1.1, f: ["#ffb070", "#ff4a2a", "#ffe28a", "#ffffff"][k % 4] }); }
        return false; }
      return d.y < h; });
    z.funken = z.funken.filter(f => { f.x += f.dx * dt; f.y += f.dy * dt; f.dy += 120 * m * dt; f.l -= dt; return f.l > 0; });
    z.kapseln = z.kapseln.filter(k => { k.y += 170 * m * dt;
      if (Math.abs(k.x - z.schiff) < 48 * m && Math.abs(k.y - sy) < 40 * m) { z.waffe = k.art; z.waffeZeit = 12; ton("retro_abwehr", "gross");
        for (let i = 0; i < 24; i++) { const an = i / 24 * TAU; z.funken.push({ x: k.x, y: k.y, dx: Math.cos(an) * 220 * m, dy: Math.sin(an) * 220 * m, l: 0.7, f: "#fff6a0" }); }
        return false; }
      return k.y < h; });
    if (z.funken.length > 600) z.funken.splice(0, z.funken.length - 600);
    z.wackel = Math.max(0, z.wackel - dt); z.blitz = Math.max(0, z.blitz - dt * 2.5);
    const neig = klemm((z.schiff - z.altX) / Math.max(dt, 0.001) / (420 * m), -1, 1); z.altX = z.schiff;
    // ---- zeichnen
    c.save();
    if (z.wackel > 0) c.translate((Math.random() - 0.5) * 34 * m * z.wackel, (Math.random() - 0.5) * 34 * m * z.wackel);
    flaeche(c, w, h, "#03030c");
    for (let i = 0; i < 140; i++) {
      const a = 0.2 + 0.5 * Math.abs(Math.sin(t * (0.4 + zufall(i, 5)) + i));
      c.fillStyle = "rgba(200,210,255," + a.toFixed(2) + ")";
      c.fillRect(zufall(i, 6) * w, mod(zufall(i, 7) * h + t * (6 + zufall(i, 8) * 14) * m, h), 1.3 * m, 1.3 * m);
    }
    const schwing = Math.sin(t * 6) > 0;
    lebende.forEach(a => {
      const [x, y] = pos(a), k = 22 * m;
      if (a.art === 0) gluehStrich(c, () => {        // Qualle: Kuppel + drei wehende Tentakel
        c.arc(x, y, k, Math.PI, 0); c.lineTo(x - k, y);
        for (let i = -1; i <= 1; i++) { c.moveTo(x + i * k * 0.6, y);
          for (let j = 1; j <= 4; j++) c.lineTo(x + i * k * 0.6 + Math.sin(t * 5 + j + i) * 5 * m, y + j * 6 * m); }
      }, "rgba(120,255,200,1)", L);
      else if (a.art === 1) gluehStrich(c, () => {   // Sechseck-Käfer mit zappelnden Beinen
        for (let i = 0; i <= 6; i++) { const an = i / 6 * TAU + Math.PI / 6, px = x + Math.cos(an) * k, py = y + Math.sin(an) * k * 0.75;
          if (i) c.lineTo(px, py); else c.moveTo(px, py); }
        const b = schwing ? 6 * m : -6 * m;
        c.moveTo(x - k, y); c.lineTo(x - k - 12 * m, y + 10 * m + b); c.moveTo(x + k, y); c.lineTo(x + k + 12 * m, y + 10 * m - b);
        c.moveTo(x - k * 0.5, y + k * 0.7); c.lineTo(x - k * 0.7, y + k * 1.2 - b); c.moveTo(x + k * 0.5, y + k * 0.7); c.lineTo(x + k * 0.7, y + k * 1.2 + b);
        c.moveTo(x - 5 * m, y - 3 * m); c.arc(x - 7 * m, y - 3 * m, 2.5 * m, 0, TAU); c.moveTo(x + 9.5 * m, y - 3 * m); c.arc(x + 7 * m, y - 3 * m, 2.5 * m, 0, TAU);
      }, "rgba(255,120,220,1)", L);
      else gluehStrich(c, () => {                     // Augen-Wesen: Kreis mit Strahlen, Pupille schaut umher
        c.arc(x, y, k * 0.8, 0, TAU);
        for (let i = 0; i < 8; i++) { const an = i / 8 * TAU + t * 0.8; c.moveTo(x + Math.cos(an) * k * 0.95, y + Math.sin(an) * k * 0.95);
          c.lineTo(x + Math.cos(an) * k * 1.25, y + Math.sin(an) * k * 1.25); }
        const px = x + Math.sin(t * 1.3 + a.s) * 7 * m, py = y + Math.cos(t * 1.1 + a.s) * 4 * m;
        c.moveTo(px + 6 * m, py); c.arc(px, py, 6 * m, 0, TAU);
      }, "rgba(140,200,255,1)", L);
    });
    if (z.boss) abwehrBoss(c, z.boss, m, t, L);
    abwehrSchiff(c, z.schiff, sy, m, t, neig, z.schutz > 0 && Math.sin(t * 30) > 0, z.waffe);   // 01.12.2026: das coole Raumschiff (Wunsch von Max)
    z.kapseln.forEach(k => {   // Extra-Waffe: leuchtende Kapsel mit Zeichen
      const f = WAFFE_F[k.art], r = 22 * m * (1 + 0.12 * Math.sin(t * 8));
      c.save(); c.shadowColor = f; c.shadowBlur = 24 * m; c.fillStyle = "rgba(10,10,30,0.85)"; c.strokeStyle = f; c.lineWidth = 3 * m;
      c.beginPath(); c.roundRect(k.x - r, k.y - r * 0.8, r * 2, r * 1.6, r * 0.6); c.fill(); c.stroke();
      c.shadowBlur = 0; c.fillStyle = f; c.font = "bold " + Math.round(20 * m) + "px sans-serif"; c.textAlign = "center"; c.textBaseline = "middle";
      c.fillText({ doppel: "II", faecher: "⋔", blitz: "⚡" }[k.art], k.x, k.y + 1 * m); c.restore();
    });
    z.schuesse.forEach(q => { c.fillStyle = z.waffe ? WAFFE_F[z.waffe] : "rgba(255,240,170,0.9)";
      c.save(); c.translate(q.x, q.y); c.rotate(-Math.atan2(q.dx || 0, q.v || 900 * m)); c.fillRect(-1.6 * m, -12 * m, 3.2 * m, 20 * m); c.restore(); });
    z.tropfen.forEach(d => { c.fillStyle = d.f.replace("1)", "0.25)"); c.beginPath(); c.arc(d.x, d.y, 8 * m, 0, TAU); c.fill();
      c.fillStyle = d.f; c.beginPath(); c.arc(d.x, d.y, 3 * m, 0, TAU); c.fill(); });
    z.funken.forEach(f => { c.globalAlpha = klemm(f.l * 1.6, 0, 1); c.fillStyle = f.f; c.fillRect(f.x, f.y, 1.8 * m, 1.8 * m); });
    c.globalAlpha = 1;
    // Boden-Linie, fein
    c.strokeStyle = "rgba(120,140,255,0.35)"; c.lineWidth = L; c.beginPath(); c.moveTo(0, h - 60 * m); c.lineTo(w, h - 60 * m); c.stroke();
    c.restore();
    if (z.blitz > 0) { c.fillStyle = "rgba(255,40,20," + (0.45 * z.blitz).toFixed(2) + ")"; c.fillRect(0, 0, w, h); }
    if (z.waffe) {   // aktive Extra-Waffe oben rechts mit ablaufendem Balken
      const f = WAFFE_F[z.waffe], x0 = w - 330 * m, y0 = 40 * m;
      c.fillStyle = f; c.font = "bold " + Math.round(30 * m) + "px sans-serif"; c.textAlign = "left"; c.textBaseline = "top";
      c.fillText({ doppel: "II  DOPPEL-LASER", faecher: "⋔  FÄCHER", blitz: "⚡  BLITZFEUER" }[z.waffe], x0, y0);
      c.fillStyle = "rgba(255,255,255,0.15)"; c.fillRect(x0, y0 + 42 * m, 280 * m, 8 * m); c.fillStyle = f; c.fillRect(x0, y0 + 42 * m, 280 * m * z.waffeZeit / 12, 8 * m);
      c.textAlign = "start"; c.textBaseline = "alphabetic";
    }
  };
  const WAFFE_F = { doppel: "#5cf2ff", faecher: "#ff7af0", blitz: "#ffe14d" };
  // 01.12.2026 (Max: „ein richtig cooles Raumschiff“): Pfeil-Jäger mit Metallverlauf, Glaskanzel, zwei Triebwerken mit
  // flackernden Flammen, blinkenden Flügelspitzen; legt sich beim Ausweichen in die Kurve; Schild-Blase nach einem Treffer.
  function abwehrSchiff(c, x, y, m, t, neig, schild, waffe) {
    const k = 42 * m, b = 1 - Math.abs(neig) * 0.22;   // Kurvenlage = schmaler
    c.save(); c.translate(x, y); c.scale(b, 1); c.rotate(neig * 0.12);
    for (const sx of [-0.42, 0.42]) {   // Triebwerks-Flammen
      const l = k * (0.9 + Math.random() * 0.5), g = c.createLinearGradient(0, k * 0.55, 0, k * 0.55 + l);
      g.addColorStop(0, "rgba(255,255,255,0.95)"); g.addColorStop(0.25, "rgba(120,220,255,0.9)"); g.addColorStop(1, "rgba(60,90,255,0)");
      c.fillStyle = g; c.beginPath(); c.moveTo(sx * k - 7 * m, k * 0.55); c.quadraticCurveTo(sx * k, k * 0.55 + l * 1.2, sx * k + 7 * m, k * 0.55); c.fill();
    }
    const rumpf = c.createLinearGradient(-k, 0, k, 0);
    rumpf.addColorStop(0, "#5b6478"); rumpf.addColorStop(0.45, "#e9eef8"); rumpf.addColorStop(0.55, "#c9d2e4"); rumpf.addColorStop(1, "#4a5266");
    c.shadowColor = "rgba(120,200,255,0.8)"; c.shadowBlur = 18 * m;
    c.fillStyle = rumpf; c.beginPath();   // gepfeilte Flügel + Rumpf
    c.moveTo(0, -k * 1.35); c.lineTo(k * 0.28, -k * 0.35); c.lineTo(k * 1.35, k * 0.42); c.lineTo(k * 1.3, k * 0.62); c.lineTo(k * 0.5, k * 0.5);
    c.lineTo(k * 0.42, k * 0.62); c.lineTo(-k * 0.42, k * 0.62); c.lineTo(-k * 0.5, k * 0.5); c.lineTo(-k * 1.3, k * 0.62); c.lineTo(-k * 1.35, k * 0.42);
    c.lineTo(-k * 0.28, -k * 0.35); c.closePath(); c.fill();
    c.shadowBlur = 0;
    c.strokeStyle = WAFFE_F[waffe] || "#ff5a3c"; c.lineWidth = 2.5 * m; c.beginPath();   // Zierstreifen in Waffenfarbe
    c.moveTo(-k * 1.2, k * 0.47); c.lineTo(-k * 0.35, k * 0.05); c.moveTo(k * 1.2, k * 0.47); c.lineTo(k * 0.35, k * 0.05); c.stroke();
    c.fillStyle = "#2b3142"; c.fillRect(-k * 0.55, k * 0.4, k * 0.26, k * 0.26); c.fillRect(k * 0.29, k * 0.4, k * 0.26, k * 0.26);   // Düsen
    const glas = c.createLinearGradient(0, -k, 0, 0); glas.addColorStop(0, "#bff3ff"); glas.addColorStop(1, "#1f6fd0");
    c.fillStyle = glas; c.beginPath(); c.ellipse(0, -k * 0.42, k * 0.15, k * 0.42, 0, 0, TAU); c.fill();   // Kanzel
    c.fillStyle = "rgba(255,255,255,0.7)"; c.beginPath(); c.ellipse(-k * 0.05, -k * 0.58, k * 0.04, k * 0.16, 0, 0, TAU); c.fill();
    const an = Math.sin(t * 7) > 0;   // Flügelspitzen-Lichter
    c.fillStyle = an ? "#ff3b3b" : "rgba(255,59,59,0.25)"; c.beginPath(); c.arc(-k * 1.33, k * 0.52, 3.5 * m, 0, TAU); c.fill();
    c.fillStyle = !an ? "#3bff7a" : "rgba(59,255,122,0.25)"; c.beginPath(); c.arc(k * 1.33, k * 0.52, 3.5 * m, 0, TAU); c.fill();
    if (schild) { c.strokeStyle = "rgba(140,220,255,0.8)"; c.lineWidth = 3 * m; c.beginPath(); c.ellipse(0, 0, k * 1.6, k * 1.3, 0, 0, TAU); c.stroke(); }
    c.restore();
  }
  // 01.12.2026 (Papa/Max: „und ein Boss-Endgegner“): Mutterschiff in Neonlinien – Kuppel mit großem Auge, Ring mit
  // pulsierenden Lichtern, Greifarmen; blinkt weiß bei Treffern; Lebensbalken darüber.
  function abwehrBoss(c, B, m, t, L) {
    const x = B.x, y = B.y, r = 140 * m, f = B.treffer > 0 ? "rgba(255,255,255,1)" : "rgba(255,90,120,1)";
    gluehStrich(c, () => {
      c.ellipse(x, y, r, r * 0.32, 0, 0, TAU);                                   // Ring
      c.moveTo(x + r * 0.55, y - r * 0.12); c.ellipse(x, y - r * 0.12, r * 0.55, r * 0.5, 0, Math.PI, 0);   // Kuppel
      for (let i = -2; i <= 2; i++) { const bx = x + i * r * 0.32, a = Math.sin(t * 3 + i) * 12 * m;   // Greifarme
        c.moveTo(bx, y + r * 0.25); c.lineTo(bx + a, y + r * 0.55); c.lineTo(bx + a * 1.6, y + r * 0.7); }
    }, f, L * 1.6);
    const auge = 26 * m, px = x + Math.sin(t * 1.7) * 12 * m;
    gluehStrich(c, () => { c.arc(x, y - r * 0.3, auge, 0, TAU); c.moveTo(px + 10 * m, y - r * 0.3); c.arc(px, y - r * 0.3, 10 * m, 0, TAU); }, "rgba(255,230,120,1)", L * 1.4);
    for (let i = 0; i < 10; i++) { const an = i / 10 * TAU + t * 1.5, lx = x + Math.cos(an) * r * 0.85, ly = y + Math.sin(an) * r * 0.27;
      c.fillStyle = (i + Math.floor(t * 6)) % 3 ? "rgba(120,255,220,0.9)" : "rgba(255,120,220,0.9)"; c.beginPath(); c.arc(lx, ly, 5 * m, 0, TAU); c.fill(); }
    const bb = 320 * m, by = y - r * 0.8;   // Lebensbalken
    c.fillStyle = "rgba(255,255,255,0.15)"; c.fillRect(x - bb / 2, by, bb, 10 * m);
    c.fillStyle = "#ff4d6d"; c.fillRect(x - bb / 2, by, bb * B.hp / B.max, 10 * m);
    c.fillStyle = "#ffd0d8"; c.font = "bold " + Math.round(20 * m) + "px sans-serif"; c.textAlign = "center"; c.fillText("👾 MUTTERSCHIFF", x, by - 8 * m); c.textAlign = "start";
  }

  // ================= 25.11.2026 (Wunsch „die anderen auch so fein“): Figuren-Szenen neu – weiche Verläufe, Vektorformen =================
  function feinHimmel(c, w, h, farben) {
    const g = c.createLinearGradient(0, 0, 0, h);
    farben.forEach((f, i) => g.addColorStop(i / (farben.length - 1), f));
    c.fillStyle = g; c.fillRect(0, 0, w, h);
  }
  function feinHuegel(c, w, h, versatz, hoehe, wellen, farbe, basis) {   // weiche Hügelkette, endlos
    c.fillStyle = farbe; c.beginPath(); c.moveTo(0, h);
    for (let x = 0; x <= w + 20; x += 20) {
      const u = (x + versatz) / w * TAU;
      c.lineTo(x, basis - hoehe * (0.55 + 0.25 * Math.sin(u * wellen) + 0.2 * Math.sin(u * wellen * 2.3 + 1.7)));
    }
    c.lineTo(w, h); c.closePath(); c.fill();
  }
  // Strichfigur mit runden Gliedern; phase: Laufzyklus (rad), haltung: { arme, beine } überschreibt Winkel
  function feinMensch(c, x, y, g, phase, farbe, extra) {
    extra = extra || {};
    const lw = g * 0.13, kopf = g * 0.17, huefte = [x, y - g * 0.5], schulter = [x + (extra.neigung || 0) * g, y - g * 0.95];
    c.strokeStyle = farbe; c.fillStyle = farbe; c.lineCap = "round"; c.lineJoin = "round"; c.lineWidth = lw;
    const glied = (von, w1, l1, w2, l2) => {
      const k = [von[0] + Math.sin(w1) * l1, von[1] + Math.cos(w1) * l1], e = [k[0] + Math.sin(w2) * l2, k[1] + Math.cos(w2) * l2];
      c.beginPath(); c.moveTo(von[0], von[1]); c.lineTo(k[0], k[1]); c.lineTo(e[0], e[1]); c.stroke(); return e;
    };
    const s = Math.sin(phase), s2 = Math.sin(phase + Math.PI);
    const beine = extra.beine || [[s * 0.7, s * 0.7 - 0.5 - Math.max(0, -s) * 0.6], [s2 * 0.7, s2 * 0.7 - 0.5 - Math.max(0, -s2) * 0.6]];
    beine.forEach(b => glied(huefte, b[0], g * 0.27, -b[1] * -1 + b[0] * 0, g * 0.27));
    c.beginPath(); c.moveTo(huefte[0], huefte[1]); c.lineTo(schulter[0], schulter[1]); c.stroke();
    const arme = extra.arme || [[-s * 0.9, -s * 0.9 + 1.2], [-s2 * 0.9, -s2 * 0.9 + 1.2]];
    const haende = arme.map(a => glied(schulter, a[0], g * 0.24, a[1], g * 0.22));
    c.beginPath(); c.arc(schulter[0] + (extra.neigung || 0) * g * 0.3, schulter[1] - kopf * 1.25, kopf, 0, TAU); c.fill();
    return { haende, kopf: [schulter[0] + (extra.neigung || 0) * g * 0.3, schulter[1] - kopf * 1.25], kr: kopf };
  }



  // ---- 🤠 Cowboy-Ritt: Schattenriss von Pferd und Reiter vor dem Wüsten-Sonnenuntergang
  MALER.retro_cowboy = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080, weg = t * 300 * m, boden = h * 0.82;
    feinHimmel(c, w, h, ["#2b1d4d", "#8d3b6b", "#f07a4a", "#ffc46b"]);
    c.fillStyle = "rgba(255,228,150,0.95)"; c.beginPath(); c.arc(w * 0.62, h * 0.58, 120 * m, 0, TAU); c.fill();
    c.fillStyle = "rgba(255,210,130,0.25)"; c.beginPath(); c.arc(w * 0.62, h * 0.58, 190 * m, 0, TAU); c.fill();
    feinHuegel(c, w, h, weg * 0.1, h * 0.18, 0.8, "#6a2c4f", h * 0.7);   // ferne Tafelberge
    feinHuegel(c, w, h, weg * 0.3, h * 0.08, 1.7, "#4a1f3c", h * 0.77);
    c.fillStyle = "#2a1226"; c.fillRect(0, boden, w, h - boden);
    const kaktus = (x, gr) => { c.fillStyle = "#2a1226"; c.lineCap = "round"; c.strokeStyle = "#2a1226";
      c.lineWidth = 22 * gr; c.beginPath(); c.moveTo(x, boden); c.lineTo(x, boden - 150 * gr); c.stroke();
      c.lineWidth = 14 * gr; c.beginPath(); c.moveTo(x, boden - 70 * gr); c.lineTo(x - 40 * gr, boden - 70 * gr); c.lineTo(x - 40 * gr, boden - 115 * gr); c.stroke();
      c.beginPath(); c.moveTo(x, boden - 95 * gr); c.lineTo(x + 36 * gr, boden - 95 * gr); c.lineTo(x + 36 * gr, boden - 135 * gr); c.stroke(); };
    for (let i = Math.floor(weg / (700 * m)) - 1; i < Math.floor((weg + w) / (700 * m)) + 2; i++) kaktus(i * 700 * m - weg + zufall(i, 221) * 300 * m, (0.8 + zufall(i, 222) * 0.6) * m);
    const px = w * 0.38, ph = t * 9, hb = Math.abs(Math.sin(ph)) * 16 * m, py = boden - 130 * m - hb, S = "#170a15";
    for (let i = 0; i < 6; i++) {   // Staub
      const lt = mod(t * 1.5 + i / 6, 1); c.fillStyle = "rgba(255,200,160," + (0.25 * (1 - lt)).toFixed(2) + ")";
      c.beginPath(); c.arc(px - 120 * m - lt * 160 * m, boden - 10 * m - lt * 30 * m, (14 + lt * 30) * m, 0, TAU); c.fill(); }
    c.fillStyle = S; c.strokeStyle = S; c.lineCap = "round";
    c.beginPath(); c.ellipse(px, py, 105 * m, 42 * m, -0.05, 0, TAU); c.fill();                     // Rumpf
    c.lineWidth = 34 * m; c.beginPath(); c.moveTo(px + 80 * m, py - 10 * m); c.lineTo(px + 130 * m, py - 70 * m); c.stroke();   // Hals
    c.beginPath(); c.ellipse(px + 150 * m, py - 78 * m, 38 * m, 18 * m, 0.5, 0, TAU); c.fill();       // Kopf
    c.beginPath(); c.moveTo(px + 122 * m, py - 98 * m); c.lineTo(px + 128 * m, py - 120 * m); c.lineTo(px + 136 * m, py - 96 * m); c.fill();   // Ohr
    c.lineWidth = 10 * m; c.beginPath(); c.moveTo(px - 100 * m, py - 10 * m); c.quadraticCurveTo(px - 160 * m, py + Math.sin(ph) * 20 * m, px - 150 * m, py + 60 * m); c.stroke();   // Schweif
    c.lineWidth = 13 * m;
    [[px + 70 * m, 0], [px + 50 * m, Math.PI], [px - 70 * m, Math.PI * 0.5], [px - 90 * m, Math.PI * 1.5]].forEach(([bx, ver]) => {   // Beine im Galopp
      const a = Math.sin(ph + ver) * 0.6, k = [bx + Math.sin(a) * 55 * m, py + 25 * m + Math.cos(a) * 55 * m], f = [k[0] + Math.sin(a * 1.6 - 0.3) * 55 * m, k[1] + Math.cos(a * 1.6 - 0.3) * 55 * m];
      c.beginPath(); c.moveTo(bx, py + 20 * m); c.lineTo(k[0], k[1]); c.lineTo(f[0], f[1]); c.stroke(); });
    // Reiter sitzt im Sattel (Hüfte auf dem Pferderücken), Beine seitlich am Pferd, Hände an den Zügeln
    const r = feinMensch(c, px - 5 * m, py - 32 * m + 75 * m + Math.sin(ph * 2) * 3 * m, 150 * m, 0, S,
                         { beine: [[0.55, -0.35], [0.7, -0.2]], arme: [[1.15, 1.75], [1.3, 1.9]], neigung: 0.1 });
    c.lineWidth = 2 * m; c.beginPath(); c.moveTo(r.haende[0][0], r.haende[0][1]); c.lineTo(px + 135 * m, py - 80 * m); c.stroke();   // Zügel
    c.beginPath(); c.ellipse(r.kopf[0], r.kopf[1] - r.kr * 0.6, r.kr * 2.1, r.kr * 0.35, -0.08, 0, TAU); c.fill();   // Hut-Krempe
    c.beginPath(); c.ellipse(r.kopf[0], r.kopf[1] - r.kr * 1.05, r.kr * 0.95, r.kr * 0.7, 0, Math.PI, 0); c.fill();
  };



  // ---- 🧱 Neon-Mauerbrecher (25.11.2026, Wunsch „Spiele wie auf den freien Spieleseiten“ – eigenes Aussehen, allgemeines
  //      Spielprinzip): ein Schläger spielt von selbst Leuchtkugeln gegen eine Wand aus Glas-Steinen. Manche Steine halten
  //      zwei Treffer, manche lassen Kapseln fallen (Mehrfach-Kugel, breiter Schläger). Ist die Wand weg, schwebt eine neue
  //      in anderer Form herein (Pyramide, Herz, Wellen, Schachbrett, voll).
  const MAUER_F = ["#ff4f7b", "#ff8a3d", "#ffd23f", "#5ef08a", "#3fd4ff", "#5b7bff", "#b05bff", "#ff5bd6"];
  const MAUER_SP = 14, MAUER_ZE = 8;
  const MAUER_FORMEN = [
    (s, r) => true,
    (s, r) => Math.abs(s - 6.5) <= r + 0.5,
    (s, r) => { const x = (s - 6.5) / 6, y = (3.6 - r) / 4.2; return Math.pow(x * x + y * y - 0.55, 3) - x * x * y * y * y <= 0; },
    (s, r) => mod(r + Math.round(1.6 * Math.sin(s * 0.7)), 3) !== 0,
    (s, r) => (s + r) % 2 === 0,
  ];
  function mauerNeu(z) {   // neue Wand in der nächsten Form
    z.form = (z.form + 1 + Math.floor(Math.random() * (MAUER_FORMEN.length - 1))) % MAUER_FORMEN.length;
    const f = MAUER_FORMEN[z.form];
    z.steine = [];
    for (let r = 0; r < MAUER_ZE; r++) for (let s = 0; s < MAUER_SP; s++) if (f(s, r))
      z.steine.push({ s, r, hp: Math.random() < 0.15 ? 2 : 1, kapsel: Math.random() < 0.08 ? (Math.random() < 0.55 ? "multi" : "breit") : null });
    z.einflug = 1; z.kugeln = []; z.warte = 1.2;
  }
  MALER.retro_mauer = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080, rand = w * 0.05, fw = w - 2 * rand, sb = fw / MAUER_SP, sh = h * 0.042, oben = h * 0.1;
    const py = h * 0.9, R = 9 * m;
    const z = retroZustand(c, "mauer", w, h, () => { const n = { form: -1, steine: [], kugeln: [], kapseln: [], splitter: [], blitze: [],
      sx: w / 2, breit: 0, warte: 0, einflug: 0, zielVers: 0, tempo: 1.0 }; mauerNeu(n); return n; });
    const dt = retroDt(z, t);
    const sw = w * (z.breit > 0 ? 0.16 : 0.11); z.breit = Math.max(0, z.breit - dt);
    z.einflug = Math.max(0, z.einflug - dt * 0.9);
    const ein = z.einflug * z.einflug * h * 0.5;   // Wand schwebt von oben herein
    const lage = q => [rand + q.s * sb, oben + q.r * sh - ein];
    const feld = {}; z.steine.forEach(q => { feld[q.s + "," + q.r] = q; });
    const steinBei = (x, y) => { const s = Math.floor((x - rand) / sb), r = Math.floor((y - oben + ein) / sh); return feld[s + "," + r]; };
    const treffen = (q, x, y) => {
      q.hp--; z.blitze.push({ x, y, a: 0, f: MAUER_F[q.r] });
      if (q.hp > 0) { ton("retro_mauer", "klack", { hoehe: 1.6 }); return; }
      z.steine.splice(z.steine.indexOf(q), 1); delete feld[q.s + "," + q.r]; spielPunkt("retro_mauer", 10);
      const [bx, by] = lage(q);
      for (let i = 0; i < 12; i++) z.splitter.push({ x: bx + Math.random() * sb, y: by + Math.random() * sh, dx: (Math.random() - 0.5) * 500 * m,
        dy: (Math.random() - 0.8) * 400 * m, d: Math.random() * TAU, dd: (Math.random() - 0.5) * 12, l: 0.6 + Math.random() * 0.6, f: MAUER_F[q.r] });
      if (q.kapsel) z.kapseln.push({ x: bx + sb / 2, y: by + sh / 2, art: q.kapsel });
      z.tempo = Math.min(1.45, z.tempo + 0.006);
    };
    // Kugel abschießen, wenn keine mehr im Spiel ist
    if (!z.kugeln.length) { z.warte -= dt; if (z.warte <= 0 && z.einflug <= 0) { const a = (Math.random() - 0.5) * 0.8;
      z.kugeln.push({ x: z.sx, y: py - R - 2, vx: Math.sin(a), vy: -Math.cos(a), spur: [] }); } }
    // Kugeln bewegen (in kleinen Schritten, damit sie nie durch Steine rutschen)
    const v = z.tempo * h;
    z.kugeln.forEach(k => {
      const n = Math.max(1, Math.ceil(v * dt / (R * 0.7)));
      for (let i = 0; i < n; i++) {
        const st = v * dt / n;
        k.x += k.vx * st;
        if (k.x < rand + R) { k.x = rand + R; k.vx = Math.abs(k.vx); } else if (k.x > w - rand - R) { k.x = w - rand - R; k.vx = -Math.abs(k.vx); }
        let q = steinBei(k.x + Math.sign(k.vx) * R, k.y);
        if (q) { k.x -= k.vx * st; k.vx = -k.vx; treffen(q, k.x, k.y); }
        k.y += k.vy * st;
        if (k.y < oben * 0.4 + R) { k.y = oben * 0.4 + R; k.vy = Math.abs(k.vy); }
        q = steinBei(k.x, k.y + Math.sign(k.vy) * R);
        if (q) { k.y -= k.vy * st; k.vy = -k.vy; treffen(q, k.x, k.y); }
        if (k.vy > 0 && k.y + R >= py && k.y - R <= py + 14 * m && Math.abs(k.x - z.sx) <= sw / 2 + R) {   // Schläger
          const a = klemm((k.x - z.sx) / (sw / 2), -1, 1) * 1.05; k.vx = Math.sin(a); k.vy = -Math.cos(a); k.y = py - R;
          z.blitze.push({ x: k.x, y: py, a: 0, f: "#7ff6ff" }); z.zielVers = (Math.random() - 0.5) * 1.4; ton("retro_mauer", "plopp", { hoehe: 0.6 });
        }
      }
      k.spur.push([k.x, k.y]); if (k.spur.length > 10) k.spur.shift();
    });
    z.kugeln = z.kugeln.filter(k => k.y < h + 40 * m);
    if (!z.kugeln.length && z.warte <= 0) { z.warte = 0.8; spielLeben("retro_mauer"); }
    // Kapseln fallen; der Schläger fängt sie, wenn er darunter ist
    z.kapseln = z.kapseln.filter(k => {
      k.y += h * 0.28 * dt;
      if (k.y >= py - 8 * m && k.y <= py + 14 * m && Math.abs(k.x - z.sx) <= sw / 2) {
        ton("retro_mauer", "gross");   // Kapsel gefangen
        if (k.art === "breit") z.breit = 10;
        else { const neu = []; z.kugeln.slice(0, 3).forEach(b => [-0.5, 0.5].forEach(d => { const a = Math.atan2(b.vx, -b.vy) + d;
          neu.push({ x: b.x, y: b.y, vx: Math.sin(a), vy: -Math.cos(a), spur: [] }); })); z.kugeln.push(...neu); }
        z.blitze.push({ x: k.x, y: py, a: 0, f: "#ffffff" }); return false;
      }
      return k.y < h;
    });
    // „KI“ des Schlägers: sagt voraus, wo die nächste fallende Kugel ankommt, und zielt mit der Kante zur Wand
    let ziel = z.sx, frueh = 1e9;
    z.kugeln.forEach(k => { if (k.vy <= 0) return; const zeit = (py - R - k.y) / (k.vy * v); if (zeit < 0 || zeit > frueh) return; frueh = zeit;
      let x = k.x + k.vx * v * zeit; const l = rand + R, br = w - 2 * rand - 2 * R;
      x = mod(x - l, 2 * br); if (x > br) x = 2 * br - x; ziel = l + x - z.zielVers * sw * 0.35; });
    if (frueh === 1e9) { const kap = z.kapseln.find(k => k.y > h * 0.5); ziel = kap ? kap.x : (z.kugeln[0] ? z.kugeln[0].x : w / 2); }
    if (!z.kugeln.length) ziel = w / 2;
    if (selbst("retro_mauer")) { const K = SPIEL.knopf; if (K.links || K.rechts) { z.tasten = true; ziel = z.sx + (K.rechts ? 1 : -1) * w * 0.3; } else if (SPIEL.halten || !z.tasten) { z.tasten = false; ziel = SPIEL.x; } else ziel = z.sx; }   // Finger oder ◀ ▶
    const schritt = w * 1.7 * dt; z.sx += klemm(ziel - z.sx, -schritt, schritt);
    z.sx = klemm(z.sx, rand + sw / 2, w - rand - sw / 2);
    if (!z.steine.length && z.einflug <= 0) mauerNeu(z);
    // ===== zeichnen =====
    flaeche(c, w, h, "#05051a");
    const boden = c.createLinearGradient(0, h * 0.55, 0, h); boden.addColorStop(0, "rgba(60,30,120,0)"); boden.addColorStop(1, "rgba(80,40,160,0.35)");
    c.fillStyle = boden; c.fillRect(0, h * 0.55, w, h * 0.45);
    c.strokeStyle = "rgba(140,90,255,0.12)"; c.lineWidth = 1;   // Fluchtlinien-Gitter unten
    for (let i = -10; i <= 10; i++) { c.beginPath(); c.moveTo(w / 2 + i * w * 0.02, h * 0.6); c.lineTo(w / 2 + i * w * 0.14, h); c.stroke(); }
    for (let i = 0; i < 7; i++) { const y = h * 0.6 + h * 0.4 * Math.pow(mod(i / 7 + t * 0.05, 1), 2); c.beginPath(); c.moveTo(0, y); c.lineTo(w, y); c.stroke(); }
    for (let i = 0; i < 80; i++) { c.fillStyle = "rgba(180,190,255," + (0.15 + 0.35 * zufall(i, 281)).toFixed(2) + ")"; c.fillRect(zufall(i, 282) * w, zufall(i, 283) * h * 0.6, 1.3 * m, 1.3 * m); }
    // Rahmen
    c.strokeStyle = "rgba(120,140,255,0.25)"; c.lineWidth = 6 * m; c.strokeRect(rand - 4 * m, oben * 0.4 - 4 * m, fw + 8 * m, h);
    c.strokeStyle = "rgba(170,190,255,0.85)"; c.lineWidth = 1.5 * m; c.strokeRect(rand - 4 * m, oben * 0.4 - 4 * m, fw + 8 * m, h);
    // Steine
    z.steine.forEach(q => {
      const [x, y] = lage(q), f = MAUER_F[q.r], sx = x + 3 * m, sy = y + 3 * m, b = sb - 6 * m, hh = sh - 6 * m;
      c.fillStyle = f + "30"; c.fillRect(sx, sy, b, hh);
      c.strokeStyle = f + "55"; c.lineWidth = 5 * m; c.strokeRect(sx, sy, b, hh);
      c.strokeStyle = f; c.lineWidth = 1.6 * m; c.strokeRect(sx, sy, b, hh);
      c.fillStyle = "rgba(255,255,255,0.16)"; c.fillRect(sx + 3 * m, sy + 3 * m, b * 0.4, hh * 0.18);
      if (q.hp > 1) { c.strokeStyle = "rgba(255,255,255,0.7)"; c.lineWidth = 1.2 * m; c.strokeRect(sx + 6 * m, sy + 6 * m, b - 12 * m, hh - 12 * m); }
      if (q.kapsel) { c.fillStyle = "rgba(255,255,255," + (0.5 + 0.4 * Math.sin(t * 5 + q.s)).toFixed(2) + ")"; c.beginPath(); c.arc(sx + b / 2, sy + hh / 2, 3.5 * m, 0, TAU); c.fill(); }
    });
    c.save(); c.globalCompositeOperation = "lighter"; c.lineCap = "round";
    // Kapseln
    z.kapseln.forEach(k => { const f = k.art === "multi" ? "#ff5bd6" : "#5ef08a";
      c.fillStyle = f + "44"; c.beginPath(); c.ellipse(k.x, k.y, 30 * m, 16 * m, 0, 0, TAU); c.fill();
      c.strokeStyle = f; c.lineWidth = 2 * m; c.beginPath(); c.ellipse(k.x, k.y, 22 * m, 10 * m, 0, 0, TAU); c.stroke();
      c.fillStyle = "#ffffff"; if (k.art === "multi") [-8, 0, 8].forEach(d => { c.beginPath(); c.arc(k.x + d * m, k.y, 2.4 * m, 0, TAU); c.fill(); });
      else c.fillRect(k.x - 10 * m, k.y - 1.5 * m, 20 * m, 3 * m); });
    // Kugeln mit Leuchtspur
    z.kugeln.forEach(k => {
      k.spur.forEach((q, i) => { const a = (i + 1) / k.spur.length; c.fillStyle = "rgba(120,240,255," + (a * 0.25).toFixed(2) + ")";
        c.beginPath(); c.arc(q[0], q[1], R * (0.4 + a * 0.6), 0, TAU); c.fill(); });
      c.fillStyle = "rgba(160,245,255,0.35)"; c.beginPath(); c.arc(k.x, k.y, R * 2.2, 0, TAU); c.fill();
      c.fillStyle = "#f2feff"; c.beginPath(); c.arc(k.x, k.y, R, 0, TAU); c.fill();
    });
    if (!z.kugeln.length && z.einflug <= 0) { c.fillStyle = "rgba(242,254,255," + (0.5 + 0.5 * Math.sin(t * 8)).toFixed(2) + ")"; c.beginPath(); c.arc(z.sx, py - R - 2, R, 0, TAU); c.fill(); }
    // Splitter und Lichtblitze
    z.splitter = z.splitter.filter(s => { s.x += s.dx * dt; s.y += s.dy * dt; s.dy += 900 * m * dt; s.d += s.dd * dt; s.l -= dt; return s.l > 0 && s.y < h; }).slice(-500);
    z.splitter.forEach(s => { c.globalAlpha = klemm(s.l * 1.5, 0, 1); c.strokeStyle = s.f; c.lineWidth = 2.2 * m;
      c.beginPath(); c.moveTo(s.x - Math.cos(s.d) * 7 * m, s.y - Math.sin(s.d) * 7 * m); c.lineTo(s.x + Math.cos(s.d) * 7 * m, s.y + Math.sin(s.d) * 7 * m); c.stroke(); });
    c.globalAlpha = 1;
    z.blitze = z.blitze.filter(b => (b.a += dt * 4) < 1);
    z.blitze.forEach(b => { c.strokeStyle = b.f; c.globalAlpha = 1 - b.a; c.lineWidth = 2 * m; c.beginPath(); c.arc(b.x, b.y, (6 + b.a * 40) * m, 0, TAU); c.stroke(); });
    c.globalAlpha = 1;
    // Schläger
    const sl = z.sx - sw / 2, rr = 7 * m;
    c.fillStyle = "rgba(90,230,255,0.22)"; c.beginPath(); c.ellipse(z.sx, py + 7 * m, sw * 0.62, 26 * m, 0, 0, TAU); c.fill();
    c.restore();
    c.fillStyle = "#0b2a3a"; c.strokeStyle = z.breit > 0 ? "#5ef08a" : "#5fe8ff"; c.lineWidth = 2.5 * m;
    c.beginPath(); c.moveTo(sl + rr, py); c.lineTo(sl + sw - rr, py); c.arc(sl + sw - rr, py + rr, rr, -Math.PI / 2, Math.PI / 2);
    c.lineTo(sl + rr, py + 2 * rr); c.arc(sl + rr, py + rr, rr, Math.PI / 2, Math.PI * 1.5); c.closePath(); c.fill(); c.stroke();
    c.fillStyle = "rgba(255,255,255,0.35)"; c.fillRect(sl + rr, py + 3 * m, sw - 2 * rr, 2 * m);
  };


  // ================= 25.11.2026 (Wunsch „drift ist sehr spannend“): ruhige Szenen nach Ideen aus dem Terminal-
  //                   Bildschirmschoner „drift“ (phlx0, MIT-Lizenz) – eigene Umsetzung, fein gezeichnet =================

  // ---- ✨ Sternbilder: Sterne treiben langsam, nahe Sterne verbinden sich mit Lichtfäden, ab und zu eine Sternschnuppe
  MALER.ruhe_sternbilder = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080;
    const z = retroZustand(c, "sternbilder", w, h, () => ({ schnuppe: null, sterne: Array.from({ length: 85 }, () => ({ x: Math.random() * w, y: Math.random() * h,
      vx: (Math.random() - 0.5) * 16 * m, vy: (Math.random() - 0.5) * 16 * m, g: 0.7 + Math.random() * Math.random() * 2.6, ph: Math.random() * TAU })) }));
    const dt = retroDt(z, t);
    const hg = c.createRadialGradient(w * 0.35, h * 0.4, 0, w * 0.5, h * 0.5, Math.max(w, h) * 0.8);
    hg.addColorStop(0, "#141b3f"); hg.addColorStop(1, "#04060f"); c.fillStyle = hg; c.fillRect(0, 0, w, h);
    [[0.25, 0.3, "rgba(120,60,170,0.10)"], [0.75, 0.65, "rgba(40,140,170,0.08)"], [0.55, 0.2, "rgba(170,70,120,0.06)"]].forEach(([nx, ny, f], i) => {   // Nebelschleier
      const x = w * (nx + 0.04 * Math.sin(t * 0.05 + i * 2)), y = h * (ny + 0.04 * Math.cos(t * 0.04 + i)), r = Math.max(w, h) * 0.35;
      const g = c.createRadialGradient(x, y, 0, x, y, r); g.addColorStop(0, f); g.addColorStop(1, "rgba(0,0,0,0)"); c.fillStyle = g; c.fillRect(x - r, y - r, 2 * r, 2 * r); });
    for (let i = 0; i < 160; i++) { c.fillStyle = "rgba(200,210,255," + (0.12 + 0.25 * zufall(i, 301)).toFixed(2) + ")"; c.fillRect(zufall(i, 302) * w, zufall(i, 303) * h, 1.1 * m, 1.1 * m); }
    // 26.11.2026 (Wunsch „Sterne zum Anfassen“): liegt ein Finger auf, weichen die Sterne aus und sammeln sich als Ring
    // („Knubbel“) um ihn; danach treiben sie sanft wieder in ihre alte Drift zurück.
    const S = z.sterne;
    const fing = selbst("ruhe_sternbilder") && SPIEL.halten, r0 = 120 * m, weit = 460 * m;
    S.forEach(s => {
      if (s.bvx === undefined) { s.bvx = s.vx; s.bvy = s.vy; }
      if (fing) { let dx = s.x - SPIEL.x, dy = s.y - SPIEL.y; dx -= Math.round(dx / w) * w; dy -= Math.round(dy / h) * h; const d = Math.hypot(dx, dy) || 1;
        if (d < weit) { const ziel = r0 + (s.g - 0.7) * 25 * m, kraft = (ziel - d) * (d < ziel ? 9 : 2.2); s.vx += dx / d * kraft * dt; s.vy += dy / d * kraft * dt;
          s.vx += -dy / d * 40 * m * dt; s.vy += dx / d * 40 * m * dt; } }   // leichtes Kreisen um den Finger
      const dmp = Math.min(1, dt * (fing ? 2.5 : 0.8)); s.vx += (s.bvx - s.vx) * dmp; s.vy += (s.bvy - s.vy) * dmp;
      s.x = mod(s.x + s.vx * dt, w); s.y = mod(s.y + s.vy * dt, h); });
    if (fing) { const fg = c.createRadialGradient(SPIEL.x, SPIEL.y, 0, SPIEL.x, SPIEL.y, r0 * 1.6); fg.addColorStop(0, "rgba(150,190,255,0.10)"); fg.addColorStop(1, "rgba(150,190,255,0)");
      c.fillStyle = fg; c.fillRect(SPIEL.x - r0 * 2, SPIEL.y - r0 * 2, r0 * 4, r0 * 4); }
    const max = 200 * m; c.lineWidth = 1.1 * m;
    for (let i = 0; i < S.length; i++) for (let j = i + 1; j < S.length; j++) {
      const dx = S[i].x - S[j].x, dy = S[i].y - S[j].y; if (Math.abs(dx) > max || Math.abs(dy) > max) continue;
      const d = Math.hypot(dx, dy); if (d >= max) continue;
      c.strokeStyle = "rgba(150,190,255," + (Math.pow(1 - d / max, 1.5) * 0.55).toFixed(3) + ")";
      c.beginPath(); c.moveTo(S[i].x, S[i].y); c.lineTo(S[j].x, S[j].y); c.stroke();
    }
    c.save(); c.globalCompositeOperation = "lighter";
    S.forEach(s => { const fu = 0.7 + 0.3 * Math.sin(t * 1.7 + s.ph), r = s.g * m;
      c.fillStyle = "rgba(160,190,255," + (0.18 * fu).toFixed(2) + ")"; c.beginPath(); c.arc(s.x, s.y, r * 5, 0, TAU); c.fill();
      c.fillStyle = "rgba(240,245,255," + fu.toFixed(2) + ")"; c.beginPath(); c.arc(s.x, s.y, r * 1.3, 0, TAU); c.fill();
      if (s.g > 2.1) { c.strokeStyle = "rgba(220,230,255," + (0.5 * fu).toFixed(2) + ")"; c.lineWidth = 1 * m; c.beginPath();
        c.moveTo(s.x - r * 9, s.y); c.lineTo(s.x + r * 9, s.y); c.moveTo(s.x, s.y - r * 9); c.lineTo(s.x, s.y + r * 9); c.stroke(); } });
    if (!z.schnuppe && Math.random() < dt * 0.07) z.schnuppe = { x: Math.random() * w * 0.8, y: Math.random() * h * 0.3, a: 0 };
    if (z.schnuppe) { const s = z.schnuppe; s.a += dt * 1.1; const x = s.x + s.a * w * 0.35, y = s.y + s.a * h * 0.22;
      const g = c.createLinearGradient(x, y, x - 160 * m, y - 100 * m); g.addColorStop(0, "rgba(255,255,255," + (1 - s.a).toFixed(2) + ")"); g.addColorStop(1, "rgba(255,255,255,0)");
      c.strokeStyle = g; c.lineWidth = 2 * m; c.beginPath(); c.moveTo(x, y); c.lineTo(x - 160 * m, y - 100 * m); c.stroke(); if (s.a >= 1) z.schnuppe = null; }
    c.restore();
  };

  // ---- 🌀 Labyrinth: baut sich Gang für Gang selbst, ein Lichtpunkt findet den Weg hindurch, dann löst es sich auf
  MALER.ruhe_labyrinth = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080, zg = Math.max(14, Math.round(48 * m)), sp = Math.floor(w * 0.92 / zg), zl = Math.floor(h * 0.88 / zg);
    const ox = Math.round((w - sp * zg) / 2), oy = Math.round((h - zl * zg) / 2), N = sp * zl;
    const z = retroZustand(c, "labyrinth", w, h, () => ({ wand: null }));
    const neu = () => { z.wand = new Uint8Array(N).fill(15); z.besucht = new Uint8Array(N); z.stapel = [0]; z.besucht[0] = 1;
      z.phase = "bau"; z.zeit = 0; z.vorrat = 0; z.weg = null; z.ton = Math.floor(Math.random() * 360); };
    if (!z.wand) neu();
    const dt = retroDt(z, t); z.zeit += dt;
    const nachbarn = i => { const s = i % sp, r = (i - s) / sp, l = [];
      if (r > 0) l.push([i - sp, 1, 4]); if (s < sp - 1) l.push([i + 1, 2, 8]); if (r < zl - 1) l.push([i + sp, 4, 1]); if (s > 0) l.push([i - 1, 8, 2]); return l; };
    if (z.phase === "bau") {
      z.vorrat += dt * N * 2 / 24;   // in etwa 24 Sekunden fertig
      while (z.vorrat >= 1 && z.stapel.length) { z.vorrat--;
        const i = z.stapel[z.stapel.length - 1], frei = nachbarn(i).filter(n => !z.besucht[n[0]]);
        if (!frei.length) { z.stapel.pop(); continue; }
        const [j, a, b] = frei[Math.floor(Math.random() * frei.length)]; z.wand[i] &= ~a; z.wand[j] &= ~b; z.besucht[j] = 1; z.stapel.push(j);
      }
      if (!z.stapel.length) {   // fertig → kürzesten Weg von oben links nach unten rechts suchen
        const vor = new Int32Array(N).fill(-1); vor[0] = 0; const q = [0];
        for (let k = 0; k < q.length; k++) { const i = q[k]; nachbarn(i).forEach(([j, a]) => { if (!(z.wand[i] & a) && vor[j] < 0) { vor[j] = i; q.push(j); } }); }
        const weg = [N - 1]; while (weg[weg.length - 1] !== 0) weg.push(vor[weg[weg.length - 1]]);
        z.weg = weg.reverse(); z.phase = "loesen"; z.zeit = 0;
      }
    } else if (z.phase === "loesen" && z.zeit > z.weg.length / 22 + 5) { z.phase = "weg"; z.zeit = 0; }
    else if (z.phase === "weg" && z.zeit > 2.5) neu();
    const deck = z.phase === "weg" ? 1 - z.zeit / 2.5 : 1, farbe = "hsla(" + z.ton + ",85%,66%,", farbe2 = "hsla(" + ((z.ton + 170) % 360) + ",95%,65%,";
    flaeche(c, w, h, "#05060f");
    const hg = c.createRadialGradient(w / 2, h / 2, 0, w / 2, h / 2, Math.max(w, h) * 0.7); hg.addColorStop(0, "hsla(" + z.ton + ",60%,20%,0.35)"); hg.addColorStop(1, "rgba(0,0,0,0)");
    c.fillStyle = hg; c.fillRect(0, 0, w, h);
    c.fillStyle = "rgba(150,160,220,0.18)";   // Raster-Punkte, wo noch nichts gebaut ist
    for (let i = 0; i < N; i++) if (!z.besucht[i]) c.fillRect(ox + (i % sp) * zg + zg / 2 - m, oy + Math.floor(i / sp) * zg + zg / 2 - m, 2 * m, 2 * m);
    c.beginPath();
    for (let i = 0; i < N; i++) { if (!z.besucht[i]) continue; const s = i % sp, r = (i - s) / sp, x = ox + s * zg, y = oy + r * zg, wd = z.wand[i];
      if (wd & 1) { c.moveTo(x, y); c.lineTo(x + zg, y); }
      if (wd & 8) { c.moveTo(x, y); c.lineTo(x, y + zg); }
      if ((wd & 2) && (s === sp - 1 || !z.besucht[i + 1])) { c.moveTo(x + zg, y); c.lineTo(x + zg, y + zg); }
      if ((wd & 4) && (r === zl - 1 || !z.besucht[i + sp])) { c.moveTo(x, y + zg); c.lineTo(x + zg, y + zg); } }
    c.lineCap = "round"; c.strokeStyle = farbe + (0.16 * deck).toFixed(2) + ")"; c.lineWidth = 7 * m; c.stroke();
    c.strokeStyle = farbe + (0.9 * deck).toFixed(2) + ")"; c.lineWidth = 2 * m; c.stroke();
    const mitte = i => [ox + (i % sp) * zg + zg / 2, oy + Math.floor(i / sp) * zg + zg / 2];
    c.save(); c.globalCompositeOperation = "lighter";
    if (z.phase === "bau" && z.stapel.length) { const [x, y] = mitte(z.stapel[z.stapel.length - 1]);
      c.fillStyle = "rgba(255,255,255,0.25)"; c.beginPath(); c.arc(x, y, zg * 0.6, 0, TAU); c.fill(); c.fillStyle = "#ffffff"; c.beginPath(); c.arc(x, y, zg * 0.18, 0, TAU); c.fill(); }
    if (z.weg) { const n = Math.min(z.weg.length, Math.floor(z.zeit * 22) + 1);
      c.lineJoin = "round"; c.beginPath(); for (let k = 0; k < n; k++) { const [x, y] = mitte(z.weg[k]); k ? c.lineTo(x, y) : c.moveTo(x, y); }
      c.strokeStyle = farbe2 + (0.25 * deck).toFixed(2) + ")"; c.lineWidth = zg * 0.45; c.stroke();
      c.strokeStyle = farbe2 + (0.95 * deck).toFixed(2) + ")"; c.lineWidth = zg * 0.12; c.stroke();
      const [x, y] = mitte(z.weg[n - 1]); c.fillStyle = "rgba(255,255,255," + deck.toFixed(2) + ")"; c.beginPath(); c.arc(x, y, zg * 0.2, 0, TAU); c.fill(); }
    c.restore();
  };

  // ---- 🐦 Vogelschwarm: ein Starenschwarm zieht im Abendrot seine Kreise (Schwarm-Regeln: Abstand, gleiche Richtung, zusammenbleiben)
  MALER.ruhe_schwarm = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080;
    const z = retroZustand(c, "schwarm", w, h, () => ({ v: Array.from({ length: 150 }, () => { const a = Math.random() * TAU;
      return { x: w * (0.3 + Math.random() * 0.4), y: h * (0.25 + Math.random() * 0.3), vx: Math.cos(a) * 150 * m, vy: Math.sin(a) * 150 * m, ph: Math.random() * TAU }; }) }));
    const dt = retroDt(z, t);
    feinHimmel(c, w, h, ["#1b1d4a", "#5a2d63", "#c0506a", "#f39a5a", "#ffd08a"]);
    c.fillStyle = "rgba(255,232,170,0.9)"; c.beginPath(); c.arc(w * 0.68, h * 0.8, 110 * m, 0, TAU); c.fill();
    c.fillStyle = "rgba(255,220,160,0.2)"; c.beginPath(); c.arc(w * 0.68, h * 0.8, 180 * m, 0, TAU); c.fill();
    for (let i = 0; i < 4; i++) { c.fillStyle = "rgba(120,50,90,0.35)"; c.beginPath();
      c.ellipse(mod(zufall(i, 311) * w + t * 8 * m * (i + 1), w * 1.4) - w * 0.2, h * (0.3 + i * 0.1), 300 * m, 12 * m, 0, 0, TAU); c.fill(); }
    feinHuegel(c, w, h, 0, h * 0.1, 1.2, "#3a1a3c", h * 0.9);
    feinHuegel(c, w, h, w * 0.3, h * 0.06, 2.3, "#24102a", h * 0.95);
    const V = z.v, sicht = 95 * m, nah = 40 * m, vmax = 260 * m, vmin = 130 * m;
    const zx = w * (0.5 + 0.3 * Math.sin(t * 0.13)), zy = h * (0.42 + 0.15 * Math.sin(t * 0.21 + 1));   // wandernder Lockpunkt → Schwünge
    V.forEach(b => {
      let ax = 0, ay = 0, cx = 0, cy = 0, n = 0, sx = 0, sy = 0;
      for (const o of V) { if (o === b) continue; const dx = o.x - b.x, dy = o.y - b.y; if (Math.abs(dx) > sicht || Math.abs(dy) > sicht) continue;
        const d = Math.hypot(dx, dy); if (d > sicht) continue; n++; ax += o.vx; ay += o.vy; cx += o.x; cy += o.y;
        if (d < nah && d > 0) { sx -= dx / d * (nah - d); sy -= dy / d * (nah - d); } }
      let fx = (zx - b.x) * 0.35, fy = (zy - b.y) * 0.35;
      if (n) { fx += (ax / n - b.vx) * 1.0 + (cx / n - b.x) * 0.25; fy += (ay / n - b.vy) * 1.0 + (cy / n - b.y) * 0.25; }
      fx += sx * 16; fy += sy * 16;
      const rx = w * 0.15, oben = h * 0.22, unten = h * 0.68;   // weiche Ränder: je näher am Rand, desto stärker zurück
      if (b.x < rx) fx += (rx - b.x) * 9; if (b.x > w - rx) fx -= (b.x - w + rx) * 9; if (b.y < oben) fy += (oben - b.y) * 12; if (b.y > unten) fy -= (b.y - unten) * 12;
      b.vx += fx * dt; b.vy += fy * dt;
      const sp = Math.hypot(b.vx, b.vy) || 1, ziel = klemm(sp, vmin, vmax); b.vx *= ziel / sp; b.vy *= ziel / sp;
      b.x += b.vx * dt; b.y += b.vy * dt;
    });
    c.fillStyle = "#1a0d1e";
    V.forEach(b => { const a = Math.atan2(b.vy, b.vx), fl = Math.sin(t * 14 + b.ph) * 0.8, l = 13 * m;
      const ca = Math.cos(a), sa = Math.sin(a), px = -sa, py = ca;
      c.beginPath(); c.moveTo(b.x + ca * l, b.y + sa * l);
      c.lineTo(b.x - ca * l * 0.3 + px * l * (0.9 + fl * 0.3) - ca * l * 0.6 * fl, b.y - sa * l * 0.3 + py * l * (0.9 + fl * 0.3) - sa * l * 0.6 * fl);
      c.lineTo(b.x - ca * l * 0.6, b.y - sa * l * 0.6);
      c.lineTo(b.x - ca * l * 0.3 - px * l * (0.9 + fl * 0.3) - ca * l * 0.6 * fl, b.y - sa * l * 0.3 - py * l * (0.9 + fl * 0.3) - sa * l * 0.6 * fl);
      c.closePath(); c.fill(); });
  };

  // ---- 🌳 Bonsai: ein kleiner Baum wächst Ast für Ast aus der Schale, bekommt Blätterpolster oder Blüten, dann wächst ein neuer
  MALER.ruhe_bonsai = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080, bx = w * 0.5, by = h * 0.74;
    const z = retroZustand(c, "bonsai", w, h, () => ({ aeste: null, runde: 0 }));
    const dt = retroDt(z, t);
    if (z.aeste && z.zeit > 28.5) z.aeste = null;   // nächster Baum
    if (!z.aeste) {
      z.aeste = []; z.blaetter = []; z.zeit = 0; z.bluete = z.runde++ % 2 === 1; z.fall = [];
      const neig = (Math.random() - 0.5) * 0.5;
      const ast = (x, y, wi, l, d, tiefe, start) => {
        let px = x, py = y, a = wi; const teile = 3, dauer = 0.5 + l / (h * 0.25);
        for (let k = 0; k < teile; k++) { a += (Math.random() - 0.5) * 0.45; const nx = px + Math.sin(a) * l / teile, ny = py - Math.cos(a) * l / teile;
          z.aeste.push({ x1: px, y1: py, x2: nx, y2: ny, d1: d * (1 - k * 0.12), d2: d * (1 - (k + 1) * 0.12), start: start + dauer * k / teile, dauer: dauer / teile }); px = nx; py = ny; }
        const ende = start + dauer;
        if (tiefe >= 5 || l < 30 * m) { for (let k = 0; k < 4; k++) z.blaetter.push({ x: px + (Math.random() - 0.5) * 60 * m, y: py + (Math.random() - 0.6) * 26 * m,
          r: (14 + Math.random() * 14) * m, start: 9 + Math.random() * 3.5, ton: Math.random() }); return; }
        const n = tiefe < 2 ? 2 : (Math.random() < 0.3 ? 3 : 2);
        for (let k = 0; k < n; k++) { const seite = n === 2 ? (k ? 1 : -1) : k - 1;
          ast(px, py, a + seite * (0.45 + Math.random() * 0.4) + (tiefe === 0 ? neig * 0.3 : 0), l * (0.62 + Math.random() * 0.15), d * 0.62, tiefe + 1, ende + Math.random() * 0.4); }
      };
      ast(bx, by, neig, h * 0.17, 38 * m, 0, 0.5);
      z.blaetter.sort((a, b) => a.y - b.y);
    }
    z.zeit += dt; const T = z.zeit, deck = T > 26 ? klemm(1 - (T - 26) / 2, 0, 1) : 1;
    feinHimmel(c, w, h, ["#0d1320", "#1d2238", "#2e2a3c"]);
    c.fillStyle = "rgba(255,240,215,0.08)"; c.beginPath(); c.arc(w * 0.5, h * 0.42, 330 * m, 0, TAU); c.fill();
    c.fillStyle = "rgba(255,240,215,0.06)"; c.beginPath(); c.arc(w * 0.5, h * 0.42, 260 * m, 0, TAU); c.fill();
    for (let i = 0; i < 8; i++) { c.fillStyle = "rgba(255,255,255,0.025)"; c.fillRect(w * (0.1 + i * 0.115), 0, 2 * m, h * 0.78); }   // Papierwand-Leisten
    c.fillStyle = "#18131a"; c.fillRect(0, h * 0.84, w, h * 0.16);   // Tisch
    c.fillStyle = "rgba(255,230,200,0.06)"; c.fillRect(0, h * 0.84, w, 3 * m);
    c.globalAlpha = deck; c.lineCap = "round";
    z.aeste.forEach(a => { if (T < a.start) return; const q = klemm((T - a.start) / a.dauer, 0, 1);
      c.strokeStyle = "#5a3a28"; c.lineWidth = Math.max(1.5 * m, a.d1 * (0.6 + 0.4 * q));
      c.beginPath(); c.moveTo(a.x1, a.y1); c.lineTo(a.x1 + (a.x2 - a.x1) * q, a.y1 + (a.y2 - a.y1) * q); c.stroke(); });
    z.aeste.forEach(a => { if (T < a.start + a.dauer || a.d1 < 8 * m) return;   // helle Kante am Stamm
      c.strokeStyle = "rgba(200,150,110,0.35)"; c.lineWidth = a.d1 * 0.25; c.beginPath(); c.moveTo(a.x1 - a.d1 * 0.25, a.y1); c.lineTo(a.x2 - a.d2 * 0.25, a.y2); c.stroke(); });
    z.blaetter.forEach(b => { if (T < b.start) return; const q = klemm((T - b.start) / 0.8, 0, 1), s = q < 1 ? 1 + Math.sin(q * Math.PI) * 0.25 : 1, r = b.r * q * s;
      if (z.bluete) { c.fillStyle = "hsl(" + (335 + b.ton * 20) + ",70%," + (68 + b.ton * 12) + "%)"; c.beginPath(); c.ellipse(b.x, b.y, r * 1.2, r * 0.85, 0, 0, TAU); c.fill();
        c.fillStyle = "rgba(255,255,255,0.35)"; c.beginPath(); c.ellipse(b.x - r * 0.3, b.y - r * 0.3, r * 0.5, r * 0.3, 0, 0, TAU); c.fill(); }
      else { c.fillStyle = "hsl(" + (100 + b.ton * 30) + ",35%," + (20 + b.ton * 10) + "%)"; c.beginPath(); c.ellipse(b.x, b.y, r * 1.6, r * 0.75, 0, 0, TAU); c.fill();
        c.fillStyle = "hsla(" + (95 + b.ton * 30) + ",40%,42%,0.55)"; c.beginPath(); c.ellipse(b.x, b.y - r * 0.25, r * 1.25, r * 0.4, 0, 0, TAU); c.fill(); } });
    if (T > 12 && T < 26 && Math.random() < dt * 3 && z.blaetter.length) { const b = z.blaetter[Math.floor(Math.random() * z.blaetter.length)];   // fallende Blätter/Blüten
      z.fall.push({ x: b.x, y: b.y, ph: Math.random() * TAU }); }
    z.fall = z.fall.filter(f => { f.y += 45 * m * dt; f.x += Math.sin(T * 2 + f.ph) * 30 * m * dt - 12 * m * dt; return f.y < h * 0.84; });
    z.fall.forEach(f => { c.fillStyle = z.bluete ? "#f6b3c8" : "#7f9a4a"; c.beginPath(); c.ellipse(f.x, f.y, 5 * m, 2.5 * m, T * 3 + f.ph, 0, TAU); c.fill(); });
    c.globalAlpha = 1;
    // Schale
    c.fillStyle = "#2f4f5c"; c.beginPath(); c.moveTo(bx - 190 * m, by - 4 * m); c.lineTo(bx + 190 * m, by - 4 * m); c.lineTo(bx + 160 * m, by + 70 * m); c.lineTo(bx - 160 * m, by + 70 * m); c.closePath(); c.fill();
    c.fillStyle = "#3d6575"; c.fillRect(bx - 200 * m, by - 12 * m, 400 * m, 16 * m);
    c.fillStyle = "rgba(255,255,255,0.12)"; c.fillRect(bx - 200 * m, by - 12 * m, 400 * m, 3 * m);
    c.fillStyle = "#24363e"; c.fillRect(bx - 140 * m, by + 70 * m, 30 * m, h * 0.84 - by - 70 * m); c.fillRect(bx + 110 * m, by + 70 * m, 30 * m, h * 0.84 - by - 70 * m);
    c.fillStyle = "#3a2a20"; c.beginPath(); c.ellipse(bx, by - 10 * m, 185 * m, 9 * m, 0, 0, TAU); c.fill();   // Erde
  };

  // ---- 🪐 Planetenbahnen: Sonne in der Mitte, Planeten ziehen ihre Bahnen (schräg von der Seite gesehen), ab und zu ein Komet
  const PLANETEN = [[0.12, 7, "#c9b8a0", "#6b5a48", 0], [0.155, 11, "#f2c98a", "#9a6a30", 0], [0.215, 12, "#6fb3ff", "#1d4f8a", 1],
    [0.275, 9, "#ff8a5c", "#8a3a20", 0], [0.35, 24, "#f0c890", "#8a6040", 0], [0.43, 20, "#f5e0a8", "#a08050", 2], [0.5, 14, "#9fe8f0", "#3a8a9a", 0]];
  MALER.ruhe_planeten = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080, cx = w * 0.5, cy = h * 0.5, R = Math.min(w * 0.95, h * 2.3), neig = 0.36;
    const z = retroZustand(c, "planeten", w, h, () => ({ komet: null }));
    const dt = retroDt(z, t);
    flaeche(c, w, h, "#03040b");
    for (let i = 0; i < 220; i++) { c.fillStyle = "rgba(220,225,255," + (0.15 + 0.5 * zufall(i, 321) * (0.75 + 0.25 * Math.sin(t + i))).toFixed(2) + ")";
      c.fillRect(zufall(i, 322) * w, zufall(i, 323) * h, (0.8 + zufall(i, 324)) * m, (0.8 + zufall(i, 324)) * m); }
    c.lineWidth = 1.2 * m; PLANETEN.forEach(q => { c.strokeStyle = "rgba(140,160,230,0.18)"; c.beginPath(); c.ellipse(cx, cy, q[0] * R, q[0] * R * neig, 0, 0, TAU); c.stroke(); });
    const lage = PLANETEN.map((q, i) => { const a = zufall(i, 325) * TAU + t * 0.9 / Math.pow(q[0] * 10, 1.5);
      return { q, x: cx + Math.cos(a) * q[0] * R, y: cy + Math.sin(a) * q[0] * R * neig, s: Math.sin(a), a }; });
    const planet = L => { const r = L.q[1] * 1.9 * m * (1 + L.s * 0.12), dx = cx - L.x, dy = cy - L.y, d = Math.hypot(dx, dy) || 1;
      if (L.q[4] === 2) { c.strokeStyle = "rgba(240,220,170,0.55)"; c.lineWidth = 3 * m; c.beginPath(); c.ellipse(L.x, L.y, r * 2.1, r * 0.6, -0.25, Math.PI, TAU); c.stroke(); }
      const g = c.createRadialGradient(L.x + dx / d * r * 0.5, L.y + dy / d * r * 0.5, r * 0.1, L.x, L.y, r * 1.05);
      g.addColorStop(0, L.q[2]); g.addColorStop(1, L.q[3]); c.fillStyle = g; c.beginPath(); c.arc(L.x, L.y, r, 0, TAU); c.fill();
      if (L.q[4] === 2) { c.strokeStyle = "rgba(240,220,170,0.7)"; c.lineWidth = 3 * m; c.beginPath(); c.ellipse(L.x, L.y, r * 2.1, r * 0.6, -0.25, 0, Math.PI); c.stroke(); }
      if (L.q[4] === 1) { const b = t * 2.2, mx = L.x + Math.cos(b) * r * 2.2, my = L.y + Math.sin(b) * r * 0.8;   // Mond
        c.fillStyle = "#d8d8e0"; c.beginPath(); c.arc(mx, my, 5 * m, 0, TAU); c.fill(); } };
    lage.filter(L => L.s < 0).sort((a, b) => a.y - b.y).forEach(planet);
    const puls = 1 + 0.04 * Math.sin(t * 1.3);
    const sg = c.createRadialGradient(cx, cy, 0, cx, cy, 240 * m * puls); sg.addColorStop(0, "rgba(255,240,200,1)"); sg.addColorStop(0.22, "rgba(255,200,90,0.95)");
    sg.addColorStop(0.45, "rgba(255,140,40,0.35)"); sg.addColorStop(1, "rgba(255,120,30,0)"); c.fillStyle = sg; c.fillRect(cx - 250 * m, cy - 250 * m, 500 * m, 500 * m);
    lage.filter(L => L.s >= 0).sort((a, b) => a.y - b.y).forEach(planet);
    if (!z.komet && Math.random() < dt * 0.04) { const v = Math.random() < 0.5 ? 1 : -1; z.komet = { x: v > 0 ? -50 * m : w + 50 * m, y: h * (0.1 + Math.random() * 0.3), vx: v * w * 0.09, vy: h * 0.03 }; }
    if (z.komet) { const k = z.komet; k.x += k.vx * dt; k.y += k.vy * dt; const dx = k.x - cx, dy = k.y - cy, d = Math.hypot(dx, dy) || 1;
      const g = c.createLinearGradient(k.x, k.y, k.x + dx / d * 200 * m, k.y + dy / d * 200 * m); g.addColorStop(0, "rgba(200,240,255,0.8)"); g.addColorStop(1, "rgba(200,240,255,0)");
      c.strokeStyle = g; c.lineWidth = 4 * m; c.beginPath(); c.moveTo(k.x, k.y); c.lineTo(k.x + dx / d * 200 * m, k.y + dy / d * 200 * m); c.stroke();
      c.fillStyle = "#ffffff"; c.beginPath(); c.arc(k.x, k.y, 3.5 * m, 0, TAU); c.fill();
      if (k.x < -100 * m || k.x > w + 100 * m) z.komet = null; }
  };


  // ================= 26.11.2026 (Wunsch „30 Spiele als Bildschirmschoner, mit verstecktem 🎮 selbst spielbar“) =================
  // Paket 1: Turmbau, Höhlenflug, Blasen-Schießer, Fruchtschnitt, Zahlen-Schieber – allgemeine Spielprinzipien, eigenes Aussehen.
  // Jedes Spiel spielt sich selbst (KI). Übernimmt jemand mit dem 🎮-Knopf, steht in SPIEL die Eingabe des Fingers:
  //   SPIEL.id = Szene, die gerade gespielt wird; x/y = Fingerposition (Zeichenfläche); halten = Finger liegt auf;
  //   tipp = Zähler für kurze Tipps; wisch = "l"/"r"/"o"/"u" (wird vom Spiel verbraucht); spur = letzte Fingerpunkte.
  //   echt = ein Mensch hat per 🎮 übernommen (nicht nur „Sterne zum Anfassen“) – nur dann flüssigere Bildrate.
  const SPIEL = { id: null, echt: false, x: 0, y: 0, halten: false, tipp: 0, wisch: null, spur: [], knopf: {}, feuer: 0, punkte: 0, leben: null, gameover: 0 };
  // 30.11.2026 (🎮 Controller, Gate 1): Tipp-Bremse und Spiel-Leinwand auf Modulebene – gemeinsam für Finger und Controller
  let letzterTipp = 0, spielLein = null;
  function antippen() { if (!SPIEL.id) return; const j = performance.now(); if (j - letzterTipp >= 120) { letzterTipp = j; SPIEL.tipp++; } }
  function zeiger(fx, fy) {   // Anteile 0..1 der Leinwand (controller.js kennt die Leinwand nicht)
    if (!SPIEL.id || !spielLein || !Number.isFinite(fx) || !Number.isFinite(fy)) return;
    SPIEL.x = klemm(fx, 0, 1) * spielLein.width; SPIEL.y = klemm(fy, 0, 1) * spielLein.height;
  }
  // 26.11.2026 (Wünsche „Score für Papa, Lena, Max, Mama“ und „ich kann nicht getroffen werden – keine Herausforderung“):
  // Punkte zählen nur, wenn jemand selbst spielt; diese Spiele haben 3 Leben, danach „Game Over“ (Punkte werden gespeichert).
  const LEBEN_SPIELE = ["retro_snake", "retro_asteroiden", "retro_abwehr", "retro_mauer", "spiel_hoehle", "spiel_frucht", "spiel_helix", "spiel_flipper", "spiel_lander", "spiel_leuchtbikes", "spiel_keksigel"];
  // 29.11.2026 (Wunsch „bei allen Spielen passende Töne, wenn das Spiel übernommen wird – richtig schöne“): Klänge kommen aus
  // static/spiel_toene.js (window.SPIELTON). ton() klingt NUR, wenn jemand genau dieses Spiel selbst spielt (selbst(id));
  // SPIELTON prüft dazu Schalter „🎵 Spiel-Töne“, Modul „Stimme“ und Ruhezeit. Im Worker und im Auto-Spiel bleibt es still.
  // Punkte, Leben und Spielende klingen zentral (3. Argument = Klangname, false = still); dazu wenige gezielte Stellen je Spiel.
  function ton(id, name, opt) { if (IM_WORKER || !selbst(id) || !self.SPIELTON) return false; try { return SPIELTON.spiele(name, opt); } catch (e) { return false; } }
  function dauerTon(id, name, wert) {   // Dauerklang (schub, summen, puls): läuft, solange selbst gespielt wird; wert 0 = still
    if (IM_WORKER || !self.SPIELTON || !selbst(id)) return;
    try { if (wert > 0) SPIELTON.start(name, wert); else SPIELTON.stell(name, 0); } catch (e) { /* ohne Ton weiter */ }
  }
  function spielPunkt(id, n, klang, opt) { if (!selbst(id)) return; SPIEL.punkte += Math.max(0, Math.round(n)); if (klang !== false) ton(id, klang || "punkt", opt); }
  function spielLeben(id, klang) { if (!selbst(id) || SPIEL.leben === null) return; SPIEL.leben--; ton(id, klang || "autsch", { groesse: 2 });
    if (SPIEL.leben <= 0) { SPIEL.gameover++; setTimeout(() => ton(id, "ende"), 550); } }
  function spielEnde(id, klang) { if (!selbst(id)) return; SPIEL.gameover++; if (klang !== false) ton(id, klang || "ende"); }
  const selbst = id => SPIEL.id === id;
  // 26.11.2026 (Wunsch „Tasten zu den Spielen – Snake und Steinschleuder sind eine Katastrophe“): Bildschirm-Tasten im Schoner.
  // Welche Tasten ein Spiel bekommt, steht hier; woche.html baut sie und meldet Drücken/Loslassen über HG.taste().
  const TASTEN_ART = { retro_snake: "pfeile", spiel_leuchtbikes: "pfeile", spiel_keksigel: "pfeile", spiel_kisten: "pfeile", spiel_zahlen: "pfeile", retro_kloetzchen: "kloetzchen",
    spiel_schleuder: "zielen", spiel_korb: "zielen", spiel_golf: "zielen_rund", spiel_lander: "lr_schub", retro_asteroiden: "dreh_schub_feuer",
    spiel_hoehle: "schub", spiel_flipper: "flipper", retro_abwehr: "lr_feuer", retro_mauer: "lr" };
  function taste(name, an) {
    if (an) { if (["l", "r", "o", "u"].indexOf(name) >= 0) SPIEL.wisch = name; if (name === "drehen") SPIEL.tipp++; if (name === "feuer") SPIEL.feuer++; }
    SPIEL.knopf[name] = !!an;
  }
  function zielWerte(z, w0, k0, wMin, wMax, kMin, kMax, dt) {   // Winkel/Kraft mit den Tasten einstellen; true = FEUER gedrückt
    const K = SPIEL.knopf;
    if (z.zw === undefined) { z.zw = w0; z.zk = k0; z.feuer = SPIEL.feuer; }
    z.zw = klemm(z.zw + ((K.runter ? 1 : 0) - (K.hoch ? 1 : 0)) * dt * 0.9, wMin, wMax);
    z.zk = klemm(z.zk + ((K.mehr ? 1 : 0) - (K.weniger ? 1 : 0)) * dt * (kMax - kMin) * 0.45, kMin, kMax);
    const los = SPIEL.feuer !== z.feuer; z.feuer = SPIEL.feuer; return los;
  }
  function bahnVorschau(c, x, y, vx, vy, g, m, unten) {   // gepunktete Flugbahn als Zielhilfe
    for (let i = 1; i < 45; i++) { const t = i * 0.05, px = x + vx * t, py = y + vy * t + 0.5 * g * t * t; if (py > unten) break;
      c.fillStyle = "rgba(255,255,255," + (0.85 - i / 60).toFixed(2) + ")"; c.beginPath(); c.arc(px, py, Math.max(1.5, 5 * m * (1 - i / 50)), 0, TAU); c.fill(); }
  }
  function neonKasten(c, x, y, b, h, farbe, m, r) {   // gläserner Neon-Stein: Füllung, Glühen, Kante, Glanz
    c.fillStyle = farbe + "38"; c.beginPath(); c.roundRect(x, y, b, h, r || 4 * m); c.fill();
    c.strokeStyle = farbe + "66"; c.lineWidth = 6 * m; c.stroke();
    c.strokeStyle = farbe; c.lineWidth = 1.8 * m; c.stroke();
    c.fillStyle = "rgba(255,255,255,0.18)"; c.fillRect(x + 4 * m, y + 3 * m, b * 0.45, Math.max(2, h * 0.14));
  }
  const hslHex = (h, s, l) => { s /= 100; l /= 100; const k = n => (n + h / 30) % 12, a = s * Math.min(l, 1 - l),
    f = n => Math.round(255 * (l - a * Math.max(-1, Math.min(k(n) - 3, 9 - k(n), 1)))).toString(16).padStart(2, "0"); return "#" + f(0) + f(8) + f(4); };

  // ---- 🏗️ Turmbau: Steine gleiten hin und her; was übersteht, bricht ab. Der Himmel wird mit der Höhe zum Weltall.
  MALER.spiel_turm = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080, bh = h * 0.055, boden = h * 0.92;
    const z = retroZustand(c, "turm", w, h, () => ({ steine: [], laeuft: null, brocken: [], ringe: [], kam: 0, ende: 0, tipp: 0 }));
    const dt = retroDt(z, t);
    const neu = () => { z.steine = [{ x: w / 2, b: w * 0.36 }]; z.laeuft = null; z.kam = 0; z.ende = 0; };
    if (!z.steine.length) neu();
    const n = z.steine.length, oben = z.steine[n - 1], ich = selbst("spiel_turm");
    // 29.11.2026 (Fehler „Turmbau hängt nach vielen schnellen Tipps“): Tipps aus der Game-Over-Pause, ohne gleitenden Stein
    // oder vom Spielstart (spielen() setzt SPIEL.tipp = 0) gelten nicht – sonst fiel jeder neue Stein sofort.
    if (ich !== z.ich || z.ende || !z.laeuft) { z.ich = ich; z.tipp = SPIEL.tipp; }
    if (!z.laeuft && !z.ende) z.laeuft = { b: oben.b, ph: Math.random() < 0.5 ? 0 : Math.PI, tempo: 1.3 + Math.min(1.6, n * 0.035), fehler: (Math.random() - 0.5) * w * (Math.random() < 0.05 ? 0.25 : 0.03) };
    const s = z.laeuft;
    if (s) {
      s.ph += dt * s.tempo; s.x = w / 2 + Math.sin(s.ph) * w * 0.4; s.alter = (s.alter || 0) + dt;
      let fallen = false;
      if (ich) { if (SPIEL.tipp !== z.tipp) { z.tipp = SPIEL.tipp; fallen = s.alter > 0.2; } }   // neuer Stein: erst 0,2 s gleiten
      else if (Math.abs(s.x - (oben.x + s.fehler)) < w * 0.004 * s.tempo + 2) fallen = true;
      if (fallen) {
        const l = Math.max(s.x - s.b / 2, oben.x - oben.b / 2), r = Math.min(s.x + s.b / 2, oben.x + oben.b / 2), farbe = hslHex((n * 13) % 360, 85, 62);
        if (r - l <= 0) { z.brocken.push({ x: s.x, y: n, b: s.b, vx: 0, vy: 0, d: 0, f: farbe }); z.laeuft = null; z.ende = 3; spielEnde("spiel_turm"); }
        else {
          if (Math.abs(s.x - oben.x) < 6 * m) { z.steine.push({ x: oben.x, b: oben.b }); z.ringe.push({ y: n, a: 0 }); ton("spiel_turm", "holz"); spielPunkt("spiel_turm", 3, "gross"); }   // perfekt: Glitzer
          else { z.steine.push({ x: (l + r) / 2, b: r - l }); spielPunkt("spiel_turm", 1, "holz", { hoehe: 0.85 + Math.min(0.5, n * 0.01) });   // Stein setzt auf: tiefer Holz-Plopp
            const ab = s.x > oben.x ? [r, s.x + s.b / 2] : [s.x - s.b / 2, l];
            z.brocken.push({ x: (ab[0] + ab[1]) / 2, y: n, b: ab[1] - ab[0], vx: (s.x > oben.x ? 1 : -1) * 60 * m, vy: 0, d: 0, f: farbe }); }
          z.laeuft = null;
        }
      }
    }
    if (z.ende) { z.ende -= dt; if (z.ende <= 0) { neu(); } }
    z.kam += (Math.max(0, (z.steine.length - 9) * bh) - z.kam) * Math.min(1, dt * 3);
    const hoch = klemm(z.steine.length / 60, 0, 1);   // Himmel: Abendrot → Nacht → Weltall
    feinHimmel(c, w, h, [hslHex(250 - hoch * 20, 60, 10 - hoch * 6), hslHex(290 - hoch * 60, 50, 22 - hoch * 14), hslHex(20 + hoch * 200, 70, 45 - hoch * 33)]);
    for (let i = 0; i < 120; i++) { c.fillStyle = "rgba(230,235,255," + (hoch * 0.8 * zufall(i, 401)).toFixed(2) + ")"; c.fillRect(zufall(i, 402) * w, mod(zufall(i, 403) * h + z.kam * 0.2, h), 1.5 * m, 1.5 * m); }
    const sy = i => boden - (i + 1) * bh + z.kam;   // obere Kante von Stein i auf dem Bildschirm
    c.fillStyle = "#0a0b1a"; c.fillRect(0, boden + z.kam, w, h);
    feinHuegel(c, w, h, 0, h * 0.08, 1.4, "rgba(20,15,40,0.9)", boden + z.kam);
    z.steine.forEach((q, i) => { if (sy(i) > h || sy(i) < -bh) return; neonKasten(c, q.x - q.b / 2, sy(i), q.b, bh - 2 * m, hslHex((i * 13) % 360, 85, 62), m); });
    if (s) neonKasten(c, s.x - s.b / 2, sy(n), s.b, bh - 2 * m, hslHex((n * 13) % 360, 85, 62), m);
    // 01.12.2026 (Papa: „beim Turmbau bitte die Zahlen der Ebenen einbauen“): Nummer auf jedem Stein (schmal: daneben) + Höhe oben rechts
    c.save(); c.textAlign = "center"; c.textBaseline = "middle"; c.font = "bold " + Math.round(bh * 0.55) + "px sans-serif";
    z.steine.forEach((q, i) => { if (!i || sy(i) > h || sy(i) < -bh) return;
      const breit = q.b > bh * 1.2, x = breit ? q.x : q.x + q.b / 2 + bh * 0.6, y = sy(i) + bh / 2;
      c.lineWidth = 4 * m; c.strokeStyle = "rgba(0,0,0,0.55)"; c.strokeText(String(i), x, y); c.fillStyle = "#ffffff"; c.fillText(String(i), x, y); });
    c.textAlign = "right"; c.textBaseline = "top"; c.font = "bold " + Math.round(30 * m) + "px sans-serif"; c.fillStyle = "rgba(255,255,255,0.75)";
    c.fillText("EBENE", w - 40 * m, 36 * m); c.font = "900 " + Math.round(84 * m) + "px sans-serif"; c.fillStyle = "#ffffff";
    c.fillText(String(n - 1), w - 40 * m, 70 * m);
    c.restore();
    z.brocken = z.brocken.filter(b => { b.vy += 1400 * m * dt; b.x += b.vx * dt; b.y -= b.vy * dt / bh; b.d += (b.vx >= 0 ? 2 : -2) * dt; return sy(b.y) < h + 100; });
    z.brocken.forEach(b => { c.save(); c.translate(b.x, sy(b.y) + bh / 2); c.rotate(b.d); neonKasten(c, -b.b / 2, -bh / 2, b.b, bh - 2 * m, b.f, m); c.restore(); });
    c.save(); c.globalCompositeOperation = "lighter";
    z.ringe = z.ringe.filter(r => (r.a += dt * 2) < 1);
    z.ringe.forEach(r => { const q = z.steine[r.y]; if (!q) return; c.strokeStyle = "rgba(255,255,255," + (1 - r.a).toFixed(2) + ")"; c.lineWidth = 3 * m;
      c.beginPath(); c.roundRect(q.x - q.b / 2 - r.a * 30 * m, sy(r.y) - r.a * 14 * m, q.b + r.a * 60 * m, bh + r.a * 28 * m, 8 * m); c.stroke(); });
    c.restore();
  };

  // ---- 🚁 Höhlenflug: ein Gleiter fliegt durch eine enge Leuchthöhle (halten = steigen, loslassen = sinken)
  MALER.spiel_hoehle = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080, dx = 12 * m, sx = w * 0.25, tempo = w * 0.3;
    const z = retroZustand(c, "hoehle", w, h, () => ({ stuecke: [], y: h / 2, vy: 0, weg: 0, mitte: h / 2, mv: 0, luecke: h * 0.6, aus: 0, funken: [], spur: [] }));
    const dt = retroDt(z, t);
    const anhaengen = () => {   // nächstes Stück Höhle: Mitte wandert weich, die Lücke wird enger
      z.mv = klemm(z.mv + (Math.random() - 0.5) * h * 0.012, -h * 0.012, h * 0.012);
      z.mitte += z.mv; if (z.mitte < z.luecke / 2 + h * 0.06 || z.mitte > h - z.luecke / 2 - h * 0.06) { z.mv = -z.mv; z.mitte = klemm(z.mitte, z.luecke / 2 + h * 0.06, h - z.luecke / 2 - h * 0.06); }
      z.luecke = Math.max(h * 0.32, z.luecke - h * 0.0004);
      const zahl = z.stuecke.length + Math.floor(z.weg / dx), saeule = zahl % 70 === 0 && zahl > 60;
      z.stuecke.push({ o: z.mitte - z.luecke / 2, u: z.mitte + z.luecke / 2, s: saeule ? { y: z.mitte + (Math.random() - 0.5) * z.luecke * 0.3, h: z.luecke * 0.3 } : null });
    };
    const neu = () => { z.stuecke = []; z.weg = 0; z.mitte = h / 2; z.mv = 0; z.luecke = h * 0.6; z.y = h / 2; z.vy = 0; z.aus = 0; while (z.stuecke.length * dx < w + 4 * dx) anhaengen(); };
    if (!z.stuecke.length) neu();
    if (z.aus > 0) { z.aus -= dt; if (z.aus <= 0) neu(); }
    else {
      z.weg += tempo * dt;
      while (z.weg >= dx) { z.weg -= dx; z.stuecke.shift(); anhaengen(); spielPunkt("spiel_hoehle", 1, SPIEL.punkte % 100 === 99 ? "punkt" : false); }   // Pling alle 100 Punkte
      let schub;
      if (selbst("spiel_hoehle")) { schub = SPIEL.halten || !!SPIEL.knopf.schub; dauerTon("spiel_hoehle", "schub", schub ? 0.45 : 0); }
      else {   // KI: Mitte der Höhle etwas voraus anpeilen, Säulen ausweichen
        const k = Math.floor((sx + w * 0.12) / dx), q = z.stuecke[Math.min(k, z.stuecke.length - 1)];
        let ziel = (q.o + q.u) / 2;
        for (let j = Math.floor(sx / dx); j < Math.floor((sx + w * 0.3) / dx) && j < z.stuecke.length; j++) { const s2 = z.stuecke[j].s;
          if (s2) { ziel = s2.y > (z.stuecke[j].o + z.stuecke[j].u) / 2 ? (z.stuecke[j].o + s2.y - s2.h / 2) / 2 : (s2.y + s2.h / 2 + z.stuecke[j].u) / 2; break; } }
        schub = z.y + z.vy * 0.18 > ziel;
      }
      z.vy += (schub ? -1500 : 1100) * m * dt; z.vy = klemm(z.vy, -600 * m, 700 * m); z.y += z.vy * dt;
      const q = z.stuecke[Math.floor(sx / dx)], r = 14 * m;
      if (z.y - r < q.o || z.y + r > q.u || (q.s && Math.abs(z.y - q.s.y) < q.s.h / 2 + r)) {   // Treffer → Funken, neu
        for (let i = 0; i < 60; i++) { const a = Math.random() * TAU, v = (100 + Math.random() * 500) * m; z.funken.push({ x: sx, y: z.y, dx: Math.cos(a) * v, dy: Math.sin(a) * v, l: 1 }); }
        z.aus = 1.6; dauerTon("spiel_hoehle", "schub", 0); spielLeben("spiel_hoehle", "explosion");
      }
      if (schub) for (let i = 0; i < 2; i++) z.funken.push({ x: sx - 18 * m, y: z.y + 6 * m, dx: -200 * m - Math.random() * 150 * m, dy: (Math.random() - 0.3) * 120 * m, l: 0.4, flamme: 1 });
    }
    // zeichnen
    feinHimmel(c, w, h, ["#06041a", "#120a30", "#06041a"]);
    for (let i = 0; i < 26; i++) {   // Kristalle in der Tiefe (ziehen langsam)
      const x = mod(zufall(i, 411) * w * 1.5 - t * tempo * 0.25, w * 1.5) - w * 0.25, y = zufall(i, 412) * h, gr = (20 + zufall(i, 413) * 50) * m;
      c.fillStyle = "hsla(" + (180 + zufall(i, 414) * 120) + ",80%,60%,0.12)"; c.beginPath(); c.moveTo(x, y - gr); c.lineTo(x + gr * 0.4, y); c.lineTo(x, y + gr); c.lineTo(x - gr * 0.4, y); c.fill(); }
    const wand = (seite) => { c.beginPath(); c.moveTo(-z.weg, seite ? 0 : h);
      z.stuecke.forEach((q, i) => c.lineTo(i * dx - z.weg, seite ? q.o : q.u)); c.lineTo(w + dx, seite ? 0 : h); c.closePath(); };
    const fels = c.createLinearGradient(0, 0, 0, h); fels.addColorStop(0, "#1a1236"); fels.addColorStop(0.5, "#0c0820"); fels.addColorStop(1, "#1a1236");
    [1, 0].forEach(sei => { wand(sei); c.fillStyle = fels; c.fill(); });
    c.save(); c.globalCompositeOperation = "lighter"; c.lineJoin = "round";
    [1, 0].forEach(sei => { c.beginPath(); z.stuecke.forEach((q, i) => { const y = sei ? q.o : q.u; i ? c.lineTo(i * dx - z.weg, y) : c.moveTo(-z.weg, y); });
      c.strokeStyle = "rgba(60,220,255,0.25)"; c.lineWidth = 8 * m; c.stroke(); c.strokeStyle = "rgba(140,240,255,0.95)"; c.lineWidth = 2 * m; c.stroke(); });
    z.stuecke.forEach((q, i) => { if (!q.s) return; const x = i * dx - z.weg;
      c.fillStyle = "rgba(255,80,160,0.2)"; c.fillRect(x - 14 * m, q.s.y - q.s.h / 2 - 6 * m, 28 * m, q.s.h + 12 * m);
      c.strokeStyle = "#ff6ab4"; c.lineWidth = 2 * m; c.strokeRect(x - 9 * m, q.s.y - q.s.h / 2, 18 * m, q.s.h); });
    z.funken = z.funken.filter(f => { f.x += f.dx * dt; f.y += f.dy * dt; f.l -= dt * (f.flamme ? 2.5 : 1); return f.l > 0; }).slice(-400);
    z.funken.forEach(f => { c.fillStyle = f.flamme ? "rgba(255," + Math.round(140 + 100 * f.l) + ",60," + f.l.toFixed(2) + ")" : "rgba(160,240,255," + f.l.toFixed(2) + ")";
      c.beginPath(); c.arc(f.x, f.y, (f.flamme ? 5 : 3) * m * (0.5 + f.l), 0, TAU); c.fill(); });
    c.restore();
    if (z.aus <= 0) {   // Gleiter: schlanker Rumpf, leicht geneigt
      c.save(); c.translate(sx, z.y); c.rotate(klemm(z.vy / (900 * m), -0.5, 0.5));
      c.fillStyle = "rgba(120,240,255,0.25)"; c.beginPath(); c.ellipse(0, 0, 40 * m, 20 * m, 0, 0, TAU); c.fill();
      c.fillStyle = "#e8fbff"; c.beginPath(); c.moveTo(26 * m, 0); c.lineTo(-18 * m, -11 * m); c.lineTo(-10 * m, 0); c.lineTo(-18 * m, 11 * m); c.closePath(); c.fill();
      c.fillStyle = "#3fd4ff"; c.beginPath(); c.ellipse(6 * m, -2 * m, 7 * m, 4 * m, 0, 0, TAU); c.fill(); c.restore();
    }
  };

  // ---- 🫧 Blasen-Schießer: Blasen hängen oben im Wabenmuster; drei gleiche oder mehr platzen, lose Blasen fallen
  const BLASEN_F = ["#ff5a7a", "#ffb43c", "#5ee08a", "#47b8ff", "#b27cff"];
  MALER.spiel_blasen = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080, SP = 13, ZMAX = 15, fw = Math.min(w * 0.46, h * 0.82), R = fw / (2 * SP + 1), rh = R * Math.sqrt(3);
    const fx = (w - fw) / 2, fy = h * 0.06, kx = w / 2, ky = fy + rh * ZMAX + R * 3;
    const z = retroZustand(c, "blasen", w, h, () => ({ feld: [], par: 0, kugel: null, jetzt: 0, naechst: 0, winkel: -Math.PI / 2, ziel: null, warte: 0.8, schuesse: 0, fall: [], platzer: [], tipp: 0 }));
    const dt = retroDt(z, t);
    const lage = (r, s) => [fx + R + s * 2 * R + ((r + z.par) % 2) * R, fy + R + r * rh];
    const passt = (r, s) => r >= 0 && s >= 0 && s < SP - ((r + z.par) % 2) && r < ZMAX;
    const zufallF = () => { const da = new Set(); z.feld.forEach(r => r.forEach(v => { if (v >= 0) da.add(v); })); const l = da.size ? [...da] : [0, 1, 2, 3, 4]; return l[Math.floor(Math.random() * l.length)]; };
    const neu = () => { z.feld = []; z.par = 0; for (let r = 0; r < ZMAX; r++) z.feld.push(Array(SP).fill(-1));
      for (let r = 0; r < 6; r++) for (let s = 0; s < SP; s++) if (passt(r, s)) z.feld[r][s] = Math.floor(Math.random() * 5);
      z.jetzt = zufallF(); z.naechst = zufallF(); z.schuesse = 0; };
    if (!z.feld.length) neu();
    const nachbarn = (r, s) => { const o = (r + z.par) % 2, l = [[r, s - 1], [r, s + 1], [r - 1, s - 1 + o], [r - 1, s + o], [r + 1, s - 1 + o], [r + 1, s + o]]; return l.filter(([a, b]) => passt(a, b)); };
    const gruppe = (feld, r, s) => { const f = feld[r][s], weg = [[r, s]], ges = new Set([r + "," + s]);
      for (let i = 0; i < weg.length; i++) nachbarn(...weg[i]).forEach(([a, b]) => { const k = a + "," + b; if (!ges.has(k) && feld[a][b] === f) { ges.add(k); weg.push([a, b]); } }); return weg; };
    const lose = feld => { const fest = new Set(), q = []; for (let s = 0; s < SP; s++) if (feld[0][s] >= 0) { fest.add("0," + s); q.push([0, s]); }
      for (let i = 0; i < q.length; i++) nachbarn(...q[i]).forEach(([a, b]) => { const k = a + "," + b; if (!fest.has(k) && feld[a][b] >= 0) { fest.add(k); q.push([a, b]); } });
      const raus = []; feld.forEach((row, r) => row.forEach((v, s) => { if (v >= 0 && !fest.has(r + "," + s)) raus.push([r, s]); })); return raus; };
    const flug = (winkel, schritte) => {   // Bahn der Kugel bis zum Andocken → [Zeile, Spalte]
      let x = kx, y = ky, vx = Math.cos(winkel) * R * 0.5, vy = Math.sin(winkel) * R * 0.5;
      for (let i = 0; i < (schritte || 4000); i++) {
        x += vx; y += vy; if (x < fx + R) { x = fx + R; vx = -vx; } if (x > fx + fw - R) { x = fx + fw - R; vx = -vx; }
        const r0 = Math.round((y - fy - R) / rh); let stoss = y < fy + R;
        for (let r = Math.max(0, r0 - 1); r <= Math.min(ZMAX - 1, r0 + 1) && !stoss; r++) for (let s = 0; s < SP; s++) {
          if (z.feld[r][s] < 0) continue; const [bx, by] = lage(r, s); if ((bx - x) ** 2 + (by - y) ** 2 < (1.75 * R) ** 2) { stoss = true; break; } }
        if (stoss) { let best = null, bd = 1e9;   // nächste freie Wabe
          for (let r = Math.max(0, r0 - 1); r <= Math.min(ZMAX - 1, r0 + 1); r++) for (let s = 0; s < SP; s++) { if (!passt(r, s) || z.feld[r][s] >= 0) continue;
            const [bx, by] = lage(r, s), d = (bx - x) ** 2 + (by - y) ** 2; if (d < bd) { bd = d; best = [r, s]; } }
          return best; }
      }
      return null;
    };
    const andocken = (r, s, f) => {
      z.feld[r][s] = f; const g = gruppe(z.feld, r, s);
      if (g.length >= 3) { spielPunkt("spiel_blasen", g.length * 10, "plopp", { anzahl: g.length, hoehe: 1.1 }); g.forEach(([a, b]) => { const [x, y] = lage(a, b); z.platzer.push({ x, y, f: BLASEN_F[z.feld[a][b]], a: 0 }); z.feld[a][b] = -1; });
        const fallen = lose(z.feld); if (fallen.length) ton("spiel_blasen", "gross");   // lose Blasen fallen: Glitzer
        fallen.forEach(([a, b]) => { spielPunkt("spiel_blasen", 20, false); const [x, y] = lage(a, b); z.fall.push({ x, y, vy: -Math.random() * 200 * m, vx: (Math.random() - 0.5) * 120 * m, f: BLASEN_F[z.feld[a][b]] }); z.feld[a][b] = -1; });
      } else {
        ton("spiel_blasen", "tipp", { hoehe: 0.55 });   // dockt nur an: kurzer, tiefer Tipp
        if (++z.schuesse % 7 === 0) {   // neue Reihe oben
          z.feld.pop(); z.par ^= 1; z.feld.unshift(Array(SP).fill(-1)); for (let s = 0; s < SP; s++) if (passt(0, s)) z.feld[0][s] = zufallF();
        }
      }
      const leer = z.feld.every(row => row.every(v => v < 0)), voll = z.feld[ZMAX - 1].some(v => v >= 0) || z.feld[ZMAX - 2].some(v => v >= 0);
      if (voll) spielEnde("spiel_blasen");
      if (leer || voll) { z.feld.forEach((row, a) => row.forEach((v, b) => { if (v >= 0) { const [x, y] = lage(a, b); z.fall.push({ x, y, vy: 0, vx: (Math.random() - 0.5) * 200 * m, f: BLASEN_F[v] }); } }));
        z.feld = []; neu(); z.warte = 1.5; }
    };
    // zielen und schießen
    if (!z.kugel) {
      z.warte -= dt;
      if (selbst("spiel_blasen")) { z.winkel = klemm(Math.atan2(SPIEL.y - ky, SPIEL.x - kx), -Math.PI + 0.2, -0.2);
        if (SPIEL.tipp !== z.tipp && z.warte <= 0) { z.tipp = SPIEL.tipp; z.ziel = z.winkel; ton("spiel_blasen", "wisch", { staerke: 0.6 }); } }
      else if (z.ziel === null && z.warte <= 0) {   // KI: alle Winkel durchprobieren, größte Gruppe / meiste fallende Blasen
        let best = -Math.PI / 2, bw = -1e9;
        for (let a = -Math.PI + 0.22; a < -0.22; a += 0.025) { const ziel = flug(a); if (!ziel) continue;
          const kopie = z.feld.map(r => r.slice()); kopie[ziel[0]][ziel[1]] = z.jetzt; const g = gruppe(kopie, ziel[0], ziel[1]);
          let wert = g.length >= 3 ? g.length * 10 : g.length * 2 - ziel[0] * 0.5;
          if (g.length >= 3) { g.forEach(([x, y]) => { kopie[x][y] = -1; }); wert += lose(kopie).length * 15; }
          wert += Math.random() * 3; if (wert > bw) { bw = wert; best = a; } }
        z.ziel = best;
      }
      if (z.ziel !== null) { const d = z.ziel - z.winkel; z.winkel += klemm(d, -dt * 2.5, dt * 2.5);
        if (Math.abs(d) < 0.01) { z.kugel = { x: kx, y: ky, vx: Math.cos(z.winkel), vy: Math.sin(z.winkel), f: z.jetzt }; z.jetzt = z.naechst; z.naechst = zufallF(); z.ziel = null; } }
    } else {
      const k = z.kugel, v = h * 1.6, n = Math.ceil(v * dt / (R * 0.5));
      for (let i = 0; i < n && z.kugel; i++) {
        k.x += k.vx * v * dt / n; k.y += k.vy * v * dt / n;
        if (k.x < fx + R) { k.x = fx + R; k.vx = -k.vx; } if (k.x > fx + fw - R) { k.x = fx + fw - R; k.vx = -k.vx; }
        const r0 = Math.round((k.y - fy - R) / rh); let stoss = k.y < fy + R;
        for (let r = Math.max(0, r0 - 1); r <= Math.min(ZMAX - 1, r0 + 1) && !stoss; r++) for (let s = 0; s < SP; s++) {
          if (z.feld[r][s] < 0) continue; const [bx, by] = lage(r, s); if ((bx - k.x) ** 2 + (by - k.y) ** 2 < (1.75 * R) ** 2) { stoss = true; break; } }
        if (stoss) { let best = null, bd = 1e9;
          for (let r = Math.max(0, r0 - 1); r <= Math.min(ZMAX - 1, r0 + 1); r++) for (let s = 0; s < SP; s++) { if (!passt(r, s) || z.feld[r][s] >= 0) continue;
            const [bx, by] = lage(r, s), d = (bx - k.x) ** 2 + (by - k.y) ** 2; if (d < bd) { bd = d; best = [r, s]; } }
          z.kugel = null; if (best) andocken(best[0], best[1], k.f); z.warte = 0.35; }
      }
    }
    // zeichnen
    feinHimmel(c, w, h, ["#0a0620", "#1a0d3a", "#0c1a3a"]);
    for (let i = 0; i < 40; i++) { const y = mod(zufall(i, 421) * h - t * (20 + 30 * zufall(i, 422)) * m, h), x = zufall(i, 423) * w;
      c.strokeStyle = "rgba(150,200,255,0.12)"; c.lineWidth = 1.2 * m; c.beginPath(); c.arc(x, y, (4 + 10 * zufall(i, 424)) * m, 0, TAU); c.stroke(); }
    c.fillStyle = "rgba(255,255,255,0.03)"; c.fillRect(fx, fy, fw, ky - fy + R * 2);
    c.strokeStyle = "rgba(160,180,255,0.5)"; c.lineWidth = 2 * m; c.strokeRect(fx, fy, fw, ky - fy + R * 2);
    c.strokeStyle = "rgba(255,120,120,0.3)"; c.setLineDash([8 * m, 8 * m]); c.beginPath(); c.moveTo(fx, fy + rh * (ZMAX - 2) + R); c.lineTo(fx + fw, fy + rh * (ZMAX - 2) + R); c.stroke(); c.setLineDash([]);
    const blase = (x, y, f, rr) => { const g = c.createRadialGradient(x - rr * 0.35, y - rr * 0.35, rr * 0.1, x, y, rr);
      g.addColorStop(0, "#ffffff"); g.addColorStop(0.25, f); g.addColorStop(1, f + "88"); c.fillStyle = g; c.beginPath(); c.arc(x, y, rr * 0.94, 0, TAU); c.fill();
      c.strokeStyle = f; c.lineWidth = 1.4 * m; c.stroke(); };
    z.feld.forEach((row, r) => row.forEach((v, s) => { if (v >= 0) { const [x, y] = lage(r, s); blase(x, y, BLASEN_F[v], R); } }));
    // Zielhilfe, Kanone, nächste Blase
    if (!z.kugel) { c.strokeStyle = "rgba(255,255,255,0.25)"; c.setLineDash([4 * m, 10 * m]); c.lineWidth = 2 * m; c.beginPath(); c.moveTo(kx, ky);
      c.lineTo(kx + Math.cos(z.winkel) * h * 0.35, ky + Math.sin(z.winkel) * h * 0.35); c.stroke(); c.setLineDash([]); }
    c.save(); c.translate(kx, ky); c.rotate(z.winkel + Math.PI / 2); c.fillStyle = "#2a2f5a"; c.fillRect(-R * 0.5, -R * 2.4, R, R * 1.8); c.restore();
    c.fillStyle = "#1a1d3a"; c.beginPath(); c.arc(kx, ky, R * 1.5, 0, TAU); c.fill(); c.strokeStyle = "#8a9cff"; c.lineWidth = 2 * m; c.stroke();
    blase(kx, ky, BLASEN_F[z.jetzt], R); blase(kx + R * 4, ky + R * 0.6, BLASEN_F[z.naechst], R * 0.7);
    if (z.kugel) blase(z.kugel.x, z.kugel.y, BLASEN_F[z.kugel.f], R);
    z.fall = z.fall.filter(b => { b.vy += 1500 * m * dt; b.y += b.vy * dt; b.x += b.vx * dt; return b.y < h + R; });
    z.fall.forEach(b => blase(b.x, b.y, b.f, R));
    c.save(); c.globalCompositeOperation = "lighter";
    z.platzer = z.platzer.filter(q => (q.a += dt * 3) < 1);
    z.platzer.forEach(q => { c.strokeStyle = q.f; c.globalAlpha = 1 - q.a; c.lineWidth = 3 * m; c.beginPath(); c.arc(q.x, q.y, R * (1 + q.a * 1.5), 0, TAU); c.stroke();
      for (let i = 0; i < 6; i++) { const a = i / 6 * TAU; c.beginPath(); c.arc(q.x + Math.cos(a) * R * (1 + q.a * 2.5), q.y + Math.sin(a) * R * (1 + q.a * 2.5), 3 * m, 0, TAU); c.fillStyle = q.f; c.fill(); } });
    c.restore(); c.globalAlpha = 1;
  };

  // ---- 🍉 Fruchtschnitt: Früchte fliegen hoch, die Klinge zerschneidet sie (Bomben nicht!), Saft spritzt
  const FRUECHTE = [["#ff9a2e", "#ffd28a", 1], ["#e8343a", "#fff1d0", 1], ["#3fae4a", "#ff4d5e", 1.45], ["#8bc34a", "#e9f7b0", 0.9], ["#7b4bb8", "#e8d5ff", 0.8]];
  MALER.spiel_frucht = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080, g = h * 1.15;
    const z = retroZustand(c, "frucht", w, h, () => ({ stuecke: [], haelften: [], tropfen: [], flecken: [], spur: [], wurf: 1, klinge: { x: w / 2, y: h * 0.6, zug: null }, blitz: 0 }));
    const dt = retroDt(z, t);
    z.wurf -= dt;
    if (z.wurf <= 0) { z.wurf = 1.1 + Math.random() * 1.2; const n = 1 + Math.floor(Math.random() * 4);
      for (let i = 0; i < n; i++) { const bombe = Math.random() < 0.12, art = Math.floor(Math.random() * FRUECHTE.length), x = w * (0.2 + Math.random() * 0.6);
        z.stuecke.push({ x, y: h + 60 * m, vx: (w / 2 - x) * (0.2 + Math.random() * 0.3), vy: -Math.sqrt(2 * g * h * (0.55 + Math.random() * 0.3)), d: 0, dd: (Math.random() - 0.5) * 4,
          r: (bombe ? 38 : 44 * FRUECHTE[art][2]) * m, art, bombe }); } }
    z.stuecke.forEach(f => { f.vy += g * dt; f.x += f.vx * dt; f.y += f.vy * dt; f.d += f.dd * dt; });
    z.stuecke = z.stuecke.filter(f => f.y < h + 120 * m);
    // Klinge: Finger oder KI
    const k = z.klinge, alt = [k.x, k.y];
    let schneidet = false;
    if (selbst("spiel_frucht")) { k.x = SPIEL.x; k.y = SPIEL.y; schneidet = SPIEL.halten;
      if (schneidet && Math.hypot(k.x - alt[0], k.y - alt[1]) > 1800 * m * dt && t - (z.wischT || 0) > 0.28) { z.wischT = t; ton("spiel_frucht", "wisch", { staerke: 0.8 }); } }   // schneller Klingen-Wisch
    else {
      if (!k.zug) { const ziel = z.stuecke.filter(f => !f.bombe && f.vy > -g * 0.5 && f.y < h * 0.85).sort((a, b) => b.vy - a.vy)[0];
        if (ziel) { const a = Math.random() * TAU, l = ziel.r * 2.6, nach = 0.12;
          const px = ziel.x + ziel.vx * nach, py = ziel.y + ziel.vy * nach + g * nach * nach / 2;
          const von = [px - Math.cos(a) * l, py - Math.sin(a) * l], bis = [px + Math.cos(a) * l, py + Math.sin(a) * l];
          const gefahr = z.stuecke.some(b => b.bombe && Math.hypot(b.x - px, b.y - py) < l + b.r);
          if (!gefahr) k.zug = { von, bis, a: -0.08 }; } }
      if (k.zug) { k.zug.a += dt / 0.11;
        if (k.zug.a < 0) { k.x += (k.zug.von[0] - k.x) * Math.min(1, dt * 30); k.y += (k.zug.von[1] - k.y) * Math.min(1, dt * 30); }
        else { const q = Math.min(1, k.zug.a); k.x = k.zug.von[0] + (k.zug.bis[0] - k.zug.von[0]) * q; k.y = k.zug.von[1] + (k.zug.bis[1] - k.zug.von[1]) * q; schneidet = true; if (q >= 1) k.zug = null; } }
    }
    if (schneidet) z.spur.push({ x: k.x, y: k.y, a: 0 });
    z.spur.forEach(s => { s.a += dt; }); z.spur = z.spur.filter(s => s.a < 0.16);
    if (schneidet) {   // getroffen? Abstand Frucht ↔ Klingenweg dieses Bildes
      const ax = alt[0], ay = alt[1], bx = k.x - ax, by = k.y - ay, l2 = bx * bx + by * by || 1;
      z.stuecke = z.stuecke.filter(f => { const u = klemm(((f.x - ax) * bx + (f.y - ay) * by) / l2, 0, 1), d = Math.hypot(ax + bx * u - f.x, ay + by * u - f.y);
        if (d > f.r || Math.hypot(bx, by) < 6 * m) return true;
        if (f.bombe) { spielLeben("spiel_frucht", "explosion"); z.blitz = 1; for (let i = 0; i < 50; i++) { const a = Math.random() * TAU, v = Math.random() * 700 * m; z.tropfen.push({ x: f.x, y: f.y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, f: "#ffd080", l: 0.8 }); }
          z.stuecke = []; return false; }
        spielPunkt("spiel_frucht", 1, "saftig");
        const wi = Math.atan2(by, bx), [schale, innen] = FRUECHTE[f.art];
        [-1, 1].forEach(sei => z.haelften.push({ x: f.x, y: f.y, vx: f.vx + Math.cos(wi + Math.PI / 2) * sei * 140 * m, vy: f.vy * 0.5 + Math.sin(wi + Math.PI / 2) * sei * 140 * m,
          d: wi + (sei > 0 ? 0 : Math.PI), dd: sei * 3, r: f.r, schale, innen }));
        for (let i = 0; i < 18; i++) { const a = Math.random() * TAU, v = (100 + Math.random() * 400) * m; z.tropfen.push({ x: f.x, y: f.y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, f: innen === "#fff1d0" ? schale : innen, l: 0.7 }); }
        z.flecken.push({ x: f.x, y: f.y, r: f.r * (0.8 + Math.random() * 0.4), f: innen === "#fff1d0" ? schale : innen, a: 1 }); if (z.flecken.length > 14) z.flecken.shift();
        return false; });
    }
    // zeichnen: dunkles Holzbrett, Saftflecken, Früchte, Hälften, Spritzer, Klingenspur
    flaeche(c, w, h, "#2a1a10");
    for (let i = 0; i < 9; i++) { const y = i * h / 9; c.fillStyle = i % 2 ? "#33200f" : "#2c1b0e"; c.fillRect(0, y, w, h / 9);
      c.strokeStyle = "rgba(0,0,0,0.35)"; c.lineWidth = 3 * m; c.beginPath(); c.moveTo(0, y); c.lineTo(w, y); c.stroke();
      for (let j = 0; j < 5; j++) { c.strokeStyle = "rgba(80,50,25,0.4)"; c.lineWidth = 1.5 * m; c.beginPath(); const yy = y + h / 9 * (0.2 + j * 0.15);
        c.moveTo(0, yy); c.bezierCurveTo(w * 0.3, yy + 6 * m * Math.sin(i + j), w * 0.6, yy - 6 * m, w, yy + 3 * m); c.stroke(); } }
    const v = c.createRadialGradient(w / 2, h / 2, h * 0.3, w / 2, h / 2, w * 0.75); v.addColorStop(0, "rgba(0,0,0,0)"); v.addColorStop(1, "rgba(0,0,0,0.6)"); c.fillStyle = v; c.fillRect(0, 0, w, h);
    z.flecken.forEach(f => { f.a -= dt * 0.08; c.fillStyle = f.f + Math.round(klemm(f.a, 0, 1) * 40).toString(16).padStart(2, "0"); c.beginPath(); c.arc(f.x, f.y, f.r, 0, TAU); c.fill(); });
    z.flecken = z.flecken.filter(f => f.a > 0);
    const frucht = f => { c.save(); c.translate(f.x, f.y); c.rotate(f.d);
      if (f.bombe) { c.fillStyle = "rgba(255,60,60,0.25)"; c.beginPath(); c.arc(0, 0, f.r * 1.5, 0, TAU); c.fill(); c.fillStyle = "#2a2a36"; c.beginPath(); c.arc(0, 0, f.r, 0, TAU); c.fill(); c.strokeStyle = "#ff3b3b"; c.lineWidth = 3 * m; c.stroke();
        c.strokeStyle = "#c8a060"; c.lineWidth = 4 * m; c.beginPath(); c.moveTo(0, -f.r); c.quadraticCurveTo(f.r * 0.4, -f.r * 1.4, f.r * 0.2, -f.r * 1.6); c.stroke();
        c.fillStyle = mod(t * 12, 1) < 0.5 ? "#fff3a0" : "#ff8a2a"; c.beginPath(); c.arc(f.r * 0.2, -f.r * 1.6, 7 * m, 0, TAU); c.fill(); }
      else { const [schale] = FRUECHTE[f.art], gr = c.createRadialGradient(-f.r * 0.35, -f.r * 0.35, f.r * 0.1, 0, 0, f.r);
        gr.addColorStop(0, "#ffffffaa"); gr.addColorStop(0.2, schale); gr.addColorStop(1, schale); c.fillStyle = gr; c.beginPath(); c.arc(0, 0, f.r, 0, TAU); c.fill();
        if (f.art === 2) { c.strokeStyle = "#1f6a2a"; c.lineWidth = 4 * m; for (let i = -2; i <= 2; i++) { c.beginPath(); c.ellipse(i * f.r * 0.3, 0, f.r * 0.12, f.r * 0.95, 0, 0, TAU); c.stroke(); } }
        c.fillStyle = "#5a3a1a"; c.fillRect(-2 * m, -f.r - 8 * m, 4 * m, 10 * m);
        c.fillStyle = "#4caf50"; c.beginPath(); c.ellipse(8 * m, -f.r - 4 * m, 10 * m, 4 * m, -0.4, 0, TAU); c.fill(); }
      c.restore(); };
    z.stuecke.forEach(frucht);
    z.haelften = z.haelften.filter(q => { q.vy += g * dt; q.x += q.vx * dt; q.y += q.vy * dt; q.d += q.dd * dt; return q.y < h + 100 * m; });
    z.haelften.forEach(q => { c.save(); c.translate(q.x, q.y); c.rotate(q.d);
      c.fillStyle = q.schale; c.beginPath(); c.arc(0, 0, q.r, 0, Math.PI); c.closePath(); c.fill();
      c.fillStyle = q.innen; c.beginPath(); c.ellipse(0, 0, q.r * 0.88, q.r * 0.14, 0, 0, TAU); c.fill(); c.restore(); });
    z.tropfen = z.tropfen.filter(q => { q.vy += g * 0.6 * dt; q.x += q.vx * dt; q.y += q.vy * dt; q.l -= dt; return q.l > 0; });
    z.tropfen.forEach(q => { c.fillStyle = q.f; c.globalAlpha = klemm(q.l * 1.4, 0, 1); c.beginPath(); c.arc(q.x, q.y, 4 * m, 0, TAU); c.fill(); }); c.globalAlpha = 1;
    if (z.spur.length > 1) { c.save(); c.globalCompositeOperation = "lighter"; c.lineCap = "round";
      for (let i = 1; i < z.spur.length; i++) { const a = z.spur[i - 1], b = z.spur[i], q = i / z.spur.length;
        c.strokeStyle = "rgba(160,230,255," + (0.35 * q).toFixed(2) + ")"; c.lineWidth = 22 * m * q; c.beginPath(); c.moveTo(a.x, a.y); c.lineTo(b.x, b.y); c.stroke();
        c.strokeStyle = "rgba(255,255,255," + (0.95 * q).toFixed(2) + ")"; c.lineWidth = 7 * m * q; c.beginPath(); c.moveTo(a.x, a.y); c.lineTo(b.x, b.y); c.stroke(); }
      c.restore(); }
    if (z.blitz > 0) { c.fillStyle = "rgba(255,245,220," + (z.blitz * 0.7).toFixed(2) + ")"; c.fillRect(0, 0, w, h); z.blitz -= dt * 1.5; }
  };

  // ---- 🔢 Zahlen-Schieber: 4 × 4 Feld; wischen schiebt alle Kacheln, gleiche Zahlen verschmelzen
  MALER.spiel_zahlen = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080, N = 4, gr = Math.min(w, h) * 0.78, fx = (w - gr) / 2, fy = (h - gr) / 2, sp = gr * 0.03, zg = (gr - sp * (N + 1)) / N;
    const z = retroZustand(c, "zahlen", w, h, () => ({ kacheln: [], id: 0, takt: 0.6, ende: 0, zeit: 0 }));
    const dt = retroDt(z, t); z.zeit += dt;
    const brett = () => { const b = Array.from({ length: N }, () => Array(N).fill(0)); z.kacheln.forEach(k => { if (!k.weg) b[k.r][k.s] = k.v; }); return b; };
    const setzen = () => { const frei = []; const b = brett(); for (let r = 0; r < N; r++) for (let s = 0; s < N; s++) if (!b[r][s]) frei.push([r, s]);
      if (!frei.length) return; const [r, s] = frei[Math.floor(Math.random() * frei.length)];
      z.kacheln.push({ id: z.id++, v: Math.random() < 0.9 ? 2 : 4, r, s, vr: r, vs: s, seit: z.zeit, neu: true }); };
    if (!z.kacheln.length) { setzen(); setzen(); }
    const schieben = (b, ri) => {   // auf einem Zahlenbrett rechnen: [neues Brett, Punkte, bewegt?]
      const n = b.map(r => r.slice()); let punkte = 0, bewegt = false;
      for (let i = 0; i < N; i++) {
        const zelle = j => ri === "l" ? [i, j] : ri === "r" ? [i, N - 1 - j] : ri === "o" ? [j, i] : [N - 1 - j, i];
        const reihe = []; for (let j = 0; j < N; j++) { const [r, s] = zelle(j); if (n[r][s]) reihe.push(n[r][s]); }
        const raus = []; for (let j = 0; j < reihe.length; j++) { if (reihe[j] === reihe[j + 1]) { raus.push(reihe[j] * 2); punkte += reihe[j] * 2; j++; } else raus.push(reihe[j]); }
        for (let j = 0; j < N; j++) { const [r, s] = zelle(j), v = raus[j] || 0; if (n[r][s] !== v) bewegt = true; n[r][s] = v; }
      }
      return [n, punkte, bewegt];
    };
    const zug = ri => {   // mit Kacheln (für die Bewegung): jede Kachel bekommt ihr Ziel
      let bewegt = false;
      for (let i = 0; i < N; i++) {
        const zelle = j => ri === "l" ? [i, j] : ri === "r" ? [i, N - 1 - j] : ri === "o" ? [j, i] : [N - 1 - j, i];
        const reihe = []; for (let j = 0; j < N; j++) { const [r, s] = zelle(j), k = z.kacheln.find(q => !q.weg && q.r === r && q.s === s); if (k) reihe.push(k); }
        let ziel = 0;
        for (let j = 0; j < reihe.length; j++) { const k = reihe[j], [r, s] = zelle(ziel);
          k.vr = k.r; k.vs = k.s; k.seit = z.zeit; k.neu = false;
          if (k.r !== r || k.s !== s) bewegt = true; k.r = r; k.s = s;
          const n2 = reihe[j + 1];
          if (n2 && n2.v === k.v) { n2.vr = n2.r; n2.vs = n2.s; n2.r = r; n2.s = s; n2.seit = z.zeit; n2.weg = true; k.v *= 2; spielPunkt("spiel_zahlen", k.v, k.v >= 1024 ? "gross" : "plopp", { hoehe: 0.55 + Math.log2(k.v) * 0.09 }); k.platz = z.zeit; bewegt = true; j++; }
          ziel++; }
      }
      return bewegt;
    };
    z.kacheln = z.kacheln.filter(k => !(k.weg && z.zeit - k.seit > 0.15));
    if (z.ende > 0) { z.ende -= dt; if (z.ende <= 0) { z.kacheln = []; } }
    else {
      let ri = null;
      if (selbst("spiel_zahlen")) { ri = SPIEL.wisch; SPIEL.wisch = null; }
      else { z.takt -= dt; if (z.takt <= 0) { z.takt = 0.38;   // KI: große Zahl in der Ecke unten links halten
        const b = brett(); let bw = -1e9;
        ["u", "l", "r", "o"].forEach((r2, idx) => { const [n2, pk, bew] = schieben(b, r2); if (!bew) return;
          let wert = pk + n2.flat().filter(v => !v).length * 12 - idx * (idx === 3 ? 40 : 4);
          const max = Math.max(...n2.flat()); if (n2[N - 1][0] === max) wert += max;
          for (let r = 0; r < N; r++) for (let s = 0; s < N - 1; s++) wert -= Math.abs(Math.log2(n2[r][s] || 1) - Math.log2(n2[r][s + 1] || 1)) * 2;
          wert += Math.random() * 4; if (wert > bw) { bw = wert; ri = r2; } }); } }
      if (ri && zug(ri)) { setzen(); ton("spiel_zahlen", "wisch", { staerke: 0.5 }); }
      const b = brett(); if (!["l", "r", "o", "u"].some(r2 => schieben(b, r2)[2])) { z.ende = 3; spielEnde("spiel_zahlen"); }
    }
    // zeichnen
    feinHimmel(c, w, h, ["#0b0a20", "#1b1240", "#0b1830"]);
    for (let i = 0; i < 18; i++) { const x = zufall(i, 431) * w, y = mod(zufall(i, 432) * h - t * 15 * m, h);
      c.fillStyle = "rgba(160,140,255,0.06)"; c.font = "bold " + Math.round((40 + 60 * zufall(i, 433)) * m) + "px sans-serif"; c.fillText(String(2 ** (1 + Math.floor(zufall(i, 434) * 10))), x, y); }
    c.fillStyle = "rgba(20,18,50,0.85)"; c.beginPath(); c.roundRect(fx, fy, gr, gr, 18 * m); c.fill();
    c.strokeStyle = "rgba(150,140,255,0.6)"; c.lineWidth = 2 * m; c.stroke();
    for (let r = 0; r < N; r++) for (let s = 0; s < N; s++) { c.fillStyle = "rgba(255,255,255,0.05)"; c.beginPath(); c.roundRect(fx + sp + s * (zg + sp), fy + sp + r * (zg + sp), zg, zg, 10 * m); c.fill(); }
    const reihenfolge = z.kacheln.slice().sort((a, b) => (b.weg ? 1 : 0) - (a.weg ? 1 : 0));
    reihenfolge.forEach(k => {
      const q = klemm((z.zeit - k.seit) / 0.12, 0, 1), e = 1 - (1 - q) * (1 - q);
      const r = k.neu ? k.r : k.vr + (k.r - k.vr) * e, s = k.neu ? k.s : k.vs + (k.s - k.vs) * e;
      let sk = k.neu ? klemm((z.zeit - k.seit) / 0.15, 0, 1) : 1;
      if (k.platz && z.zeit - k.platz < 0.25) sk = 1 + Math.sin((z.zeit - k.platz) / 0.25 * Math.PI) * 0.15;
      const x = fx + sp + s * (zg + sp) + zg / 2, y = fy + sp + r * (zg + sp) + zg / 2, gz = zg * sk, f = hslHex((Math.log2(k.v) * 32 + 180) % 360, 85, 60);
      neonKasten(c, x - gz / 2, y - gz / 2, gz, gz, f, m, 12 * m);
      c.fillStyle = "#ffffff"; c.font = "bold " + Math.round(zg * (k.v < 100 ? 0.42 : k.v < 1000 ? 0.34 : 0.26) * sk) + "px sans-serif";
      c.textAlign = "center"; c.textBaseline = "middle"; c.fillText(String(k.v), x, y + 2 * m);
    });
    c.textAlign = "start"; c.textBaseline = "alphabetic";
    if (z.ende > 0) { c.fillStyle = "rgba(10,8,30," + (0.5 * (1 - z.ende / 3) + 0.2).toFixed(2) + ")"; c.beginPath(); c.roundRect(fx, fy, gr, gr, 18 * m); c.fill(); }
  };


  // ================= 26.11.2026 Spiele-Paket 2: Airhockey, Memory, Wasser sortieren, Korbwurf, Maulwurf hauen =================

  // ---- 🏒 Airhockey: Puck gleitet auf dem Luftkissen-Tisch, zwei Schläger, Tore links und rechts
  MALER.spiel_hockey = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080, tb = Math.min(w * 0.9, h * 1.6), th = tb * 0.55, tx = (w - tb) / 2, ty = (h - th) / 2;
    const PR = th * 0.045, SR = th * 0.07, tor = th * 0.34;
    const z = retroZustand(c, "hockey", w, h, () => ({ puck: null, s: [{ x: tx + tb * 0.15, y: h / 2, vx: 0, vy: 0 }, { x: tx + tb * 0.85, y: h / 2, vx: 0, vy: 0 }], tore: [0, 0], pause: 1, blitz: 0, spur: [] }));
    const dt = retroDt(z, t);
    if (!z.puck) z.puck = { x: w / 2, y: h / 2, vx: 0, vy: 0 };
    const P = z.puck;
    // 27.11.2026 (Papa: „Airhockey ein bissel entschärfen“): wenn jemand selbst spielt – Gegner langsamer und zahmer, Puck langsamer
    const leicht = selbst("spiel_hockey");
    if (z.pause > 0) { z.pause -= dt; if (z.pause <= 0) { const a = (Math.random() - 0.5) * 1.2 + (Math.random() < 0.5 ? 0 : Math.PI); P.vx = Math.cos(a) * th * 0.6; P.vy = Math.sin(a) * th * 0.6; } }
    z.s.forEach((s, i) => {   // Schläger: Finger (links) oder KI – verteidigen, wenn der Puck kommt, sonst angreifen
      const eigen = i === 0 ? tx : tx + tb, mitteX = w / 2, seite = i === 0 ? 1 : -1;
      let zx, zy;
      if (i === 0 && selbst("spiel_hockey")) { zx = SPIEL.x; zy = SPIEL.y; }
      else {
        const kommt = (P.vx * seite < 0), naheEigen = (P.x - mitteX) * seite < 0;
        if (naheEigen && Math.hypot(P.vx, P.vy) < th * 1.4) { zx = P.x - seite * PR * 1.5; zy = P.y + (P.y - h / 2) * 0.15; }
        else if (kommt) { zx = eigen + seite * tb * 0.12; zy = h / 2 + (P.y - h / 2) * 0.7; }
        else { zx = eigen + seite * tb * 0.2; zy = h / 2 + (P.y - h / 2) * 0.4; }
      }
      const max = th * (leicht && i === 1 ? 1.55 : 2.6) * dt, nx = s.x + klemm(zx - s.x, -max, max), ny = s.y + klemm(zy - s.y, -max, max);
      const lx = i === 0 ? [tx + SR, mitteX - SR] : [mitteX + SR, tx + tb - SR];
      const fx2 = klemm(nx, lx[0], lx[1]), fy2 = klemm(ny, ty + SR, ty + th - SR);
      s.vx = (fx2 - s.x) / Math.max(dt, 1e-3); s.vy = (fy2 - s.y) / Math.max(dt, 1e-3); s.x = fx2; s.y = fy2;
      const dx = P.x - s.x, dy = P.y - s.y, d = Math.hypot(dx, dy);
      if (d < PR + SR && d > 0) { const nx2 = dx / d, ny2 = dy / d, rel = (P.vx - s.vx) * nx2 + (P.vy - s.vy) * ny2;
        const prall = leicht && i === 1 ? 1.6 : 1.9;
        if (rel < 0) { P.vx -= prall * rel * nx2; P.vy -= prall * rel * ny2; ton("spiel_hockey", "klack", { hoehe: i === 0 ? 1 : 0.8 }); } P.x = s.x + nx2 * (PR + SR); P.y = s.y + ny2 * (PR + SR);
        const v = Math.hypot(P.vx, P.vy), vmax = th * (leicht ? 2.4 : 3.2); if (v > vmax) { P.vx *= vmax / v; P.vy *= vmax / v; } }
    });
    P.x += P.vx * dt; P.y += P.vy * dt; P.vx *= 1 - 0.25 * dt; P.vy *= 1 - 0.25 * dt;
    if (P.y < ty + PR) { P.y = ty + PR; P.vy = Math.abs(P.vy); } if (P.y > ty + th - PR) { P.y = ty + th - PR; P.vy = -Math.abs(P.vy); }
    const imTor = Math.abs(P.y - h / 2) < tor / 2;
    if (P.x < tx + PR && !imTor) { P.x = tx + PR; P.vx = Math.abs(P.vx); } if (P.x > tx + tb - PR && !imTor) { P.x = tx + tb - PR; P.vx = -Math.abs(P.vx); }
    if (P.x < tx - PR || P.x > tx + tb + PR) { if (P.x > w / 2) spielPunkt("spiel_hockey", 1, "level"); else ton("spiel_hockey", "autsch"); z.tore[P.x < w / 2 ? 1 : 0]++; z.blitz = 1; z.puck = null; z.pause = 1.2; if (Math.max(...z.tore) >= 7) z.tore = [0, 0]; }
    z.spur.push([P.x, P.y]); if (z.spur.length > 12) z.spur.shift();
    // zeichnen
    flaeche(c, w, h, "#050816");
    c.fillStyle = "#0d1a3a"; c.beginPath(); c.roundRect(tx - 18 * m, ty - 18 * m, tb + 36 * m, th + 36 * m, 40 * m); c.fill();
    const g = c.createLinearGradient(0, ty, 0, ty + th); g.addColorStop(0, "#132a5a"); g.addColorStop(1, "#0d1f48"); c.fillStyle = g; c.beginPath(); c.roundRect(tx, ty, tb, th, 30 * m); c.fill();
    c.fillStyle = "rgba(255,255,255,0.05)"; for (let x = tx + 20 * m; x < tx + tb; x += 28 * m) for (let y = ty + 20 * m; y < ty + th; y += 28 * m) c.fillRect(x, y, 2 * m, 2 * m);   // Luftlöcher
    c.save(); c.globalCompositeOperation = "lighter"; c.lineWidth = 3 * m;
    c.strokeStyle = "rgba(90,200,255,0.6)"; c.beginPath(); c.roundRect(tx, ty, tb, th, 30 * m); c.stroke();
    c.strokeStyle = "rgba(255,90,140,0.6)"; c.beginPath(); c.moveTo(w / 2, ty); c.lineTo(w / 2, ty + th); c.stroke(); c.beginPath(); c.arc(w / 2, h / 2, th * 0.16, 0, TAU); c.stroke();
    [tx, tx + tb].forEach((x, i) => { c.strokeStyle = i ? "rgba(255,120,80,0.9)" : "rgba(80,220,255,0.9)"; c.lineWidth = 8 * m; c.beginPath(); c.moveTo(x, h / 2 - tor / 2); c.lineTo(x, h / 2 + tor / 2); c.stroke();
      c.lineWidth = 2 * m; c.beginPath(); c.arc(x, h / 2, tor * 0.6, i ? Math.PI / 2 : -Math.PI / 2, i ? Math.PI * 1.5 : Math.PI / 2); c.stroke(); });
    c.font = "bold " + Math.round(th * 0.22) + "px sans-serif"; c.textAlign = "center"; c.textBaseline = "middle";
    c.fillStyle = "rgba(80,220,255,0.12)"; c.fillText(String(z.tore[0]), w / 2 - tb * 0.22, h / 2); c.fillStyle = "rgba(255,120,80,0.12)"; c.fillText(String(z.tore[1]), w / 2 + tb * 0.22, h / 2);
    c.textAlign = "start"; c.textBaseline = "alphabetic";
    z.spur.forEach((q, i) => { c.fillStyle = "rgba(255,255,255," + (i / z.spur.length * 0.18).toFixed(2) + ")"; c.beginPath(); c.arc(q[0], q[1], PR * (0.4 + 0.6 * i / z.spur.length), 0, TAU); c.fill(); });
    c.restore();
    if (z.puck) { c.fillStyle = "#111"; c.beginPath(); c.arc(P.x, P.y, PR, 0, TAU); c.fill(); c.strokeStyle = "#f5f5f5"; c.lineWidth = 3 * m; c.stroke(); }
    z.s.forEach((s, i) => { const f = i ? "#ff7a50" : "#50dcff";
      c.fillStyle = f + "44"; c.beginPath(); c.arc(s.x, s.y, SR * 1.3, 0, TAU); c.fill();
      const gg = c.createRadialGradient(s.x - SR * 0.3, s.y - SR * 0.3, SR * 0.1, s.x, s.y, SR); gg.addColorStop(0, "#ffffff"); gg.addColorStop(0.3, f); gg.addColorStop(1, f + "aa");
      c.fillStyle = gg; c.beginPath(); c.arc(s.x, s.y, SR, 0, TAU); c.fill(); c.fillStyle = "rgba(0,0,0,0.25)"; c.beginPath(); c.arc(s.x, s.y, SR * 0.45, 0, TAU); c.fill(); });
    if (z.blitz > 0) { c.fillStyle = "rgba(255,255,255," + (z.blitz * 0.25).toFixed(2) + ")"; c.fillRect(0, 0, w, h); z.blitz -= dt * 2; }
  };

  // ---- 🃏 Memory: 24 Karten, zwei aufdecken – gleiche Bilder bleiben offen (die KI vergisst manchmal)
  const MEMORY_BILD = ["kreis", "dreieck", "quadrat", "stern", "herz", "raute", "mond", "plus", "ring", "sechseck", "pfeil", "blitz"];
  function memorySymbol(c, art, x, y, r, f) {
    c.fillStyle = f; c.strokeStyle = f; c.lineWidth = r * 0.22; c.lineJoin = "round"; c.beginPath();
    if (art === "kreis") c.arc(x, y, r, 0, TAU);
    else if (art === "dreieck") { c.moveTo(x, y - r); c.lineTo(x + r, y + r * 0.8); c.lineTo(x - r, y + r * 0.8); c.closePath(); }
    else if (art === "quadrat") c.rect(x - r * 0.85, y - r * 0.85, r * 1.7, r * 1.7);
    else if (art === "stern") for (let i = 0; i < 10; i++) { const a = -Math.PI / 2 + i * Math.PI / 5, rr = i % 2 ? r * 0.45 : r; c.lineTo(x + Math.cos(a) * rr, y + Math.sin(a) * rr); }
    else if (art === "herz") { c.moveTo(x, y + r); c.bezierCurveTo(x - r * 1.6, y - r * 0.2, x - r * 0.6, y - r * 1.3, x, y - r * 0.4); c.bezierCurveTo(x + r * 0.6, y - r * 1.3, x + r * 1.6, y - r * 0.2, x, y + r); }
    else if (art === "raute") { c.moveTo(x, y - r); c.lineTo(x + r * 0.7, y); c.lineTo(x, y + r); c.lineTo(x - r * 0.7, y); c.closePath(); }
    else if (art === "mond") { c.arc(x, y, r, Math.PI * 0.3, Math.PI * 1.7); c.arc(x + r * 0.45, y, r * 0.75, Math.PI * 1.6, Math.PI * 0.4, true); }
    else if (art === "sechseck") for (let i = 0; i < 6; i++) { const a = i * Math.PI / 3; c.lineTo(x + Math.cos(a) * r, y + Math.sin(a) * r); }
    else if (art === "pfeil") { c.moveTo(x - r, y - r * 0.3); c.lineTo(x, y - r * 0.3); c.lineTo(x, y - r); c.lineTo(x + r, y); c.lineTo(x, y + r); c.lineTo(x, y + r * 0.3); c.lineTo(x - r, y + r * 0.3); c.closePath(); }
    else if (art === "blitz") { c.moveTo(x + r * 0.2, y - r); c.lineTo(x - r * 0.6, y + r * 0.1); c.lineTo(x, y + r * 0.1); c.lineTo(x - r * 0.2, y + r); c.lineTo(x + r * 0.6, y - r * 0.1); c.lineTo(x, y - r * 0.1); c.closePath(); }
    if (art === "plus") { c.fillRect(x - r, y - r * 0.3, r * 2, r * 0.6); c.fillRect(x - r * 0.3, y - r, r * 0.6, r * 2); return; }
    if (art === "ring") { c.arc(x, y, r * 0.8, 0, TAU); c.stroke(); return; }
    c.fill();
  }
  MALER.spiel_memory = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080, SP = 6, ZE = 4, kb = Math.min(w * 0.12, h * 0.155), kh = kb * 1.3, ab = kb * 0.14;
    const fx = (w - SP * kb - (SP - 1) * ab) / 2, fy = (h - ZE * kh - (ZE - 1) * ab) / 2;
    const z = retroZustand(c, "memory", w, h, () => ({ karten: [], offen: [], takt: 1, gedaechtnis: {}, fertig: 0, tipp: 0, sterne: [] }));
    const dt = retroDt(z, t);
    const neu = () => { const l = []; MEMORY_BILD.forEach((b, i) => { l.push(i, i); }); for (let i = l.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [l[i], l[j]] = [l[j], l[i]]; }
      z.karten = l.map(b => ({ b, auf: 0, ziel: 0, weg: false })); z.offen = []; z.gedaechtnis = {}; z.fertig = 0; };
    if (!z.karten.length) neu();
    z.karten.forEach(k => { k.auf += klemm(k.ziel - k.auf, -dt * 5, dt * 5); });
    const aufdecken = i => { const k = z.karten[i]; if (k.weg || k.ziel || z.offen.length >= 2) return; k.ziel = 1; z.offen.push(i); ton("spiel_memory", "tipp", { hoehe: 1.2 }); if (Math.random() < 0.85) z.gedaechtnis[i] = k.b; };
    z.takt -= dt;
    if (z.offen.length === 2 && z.takt <= 0) {
      const [a, b] = z.offen;
      if (z.karten[a].b === z.karten[b].b) { spielPunkt("spiel_memory", 10); [a, b].forEach(i => { z.karten[i].weg = true; delete z.gedaechtnis[i];
        const [x, y] = [fx + (i % SP) * (kb + ab) + kb / 2, fy + Math.floor(i / SP) * (kh + ab) + kh / 2]; for (let j = 0; j < 12; j++) { const wi = Math.random() * TAU; z.sterne.push({ x, y, vx: Math.cos(wi) * 250 * m, vy: Math.sin(wi) * 250 * m, l: 0.8 }); } }); }
      else [a, b].forEach(i => { z.karten[i].ziel = 0; });
      z.offen = []; z.takt = 0.5;
    }
    if (z.karten.every(k => k.weg)) { z.fertig += dt; if (z.fertig > 2.5) neu(); }
    else if (selbst("spiel_memory")) { if (SPIEL.tipp !== z.tipp) { z.tipp = SPIEL.tipp;
      const s = Math.floor((SPIEL.x - fx) / (kb + ab)), r = Math.floor((SPIEL.y - fy) / (kh + ab)); if (s >= 0 && s < SP && r >= 0 && r < ZE) { aufdecken(r * SP + s); z.takt = 1.0; } } }
    else if (z.takt <= 0 && z.offen.length < 2) {   // KI: bekanntes Paar? sonst unbekannte Karte; zweite Karte: passende aus dem Gedächtnis
      const zu = z.karten.map((k, i) => i).filter(i => !z.karten[i].weg && !z.karten[i].ziel);
      let wahl = null;
      if (z.offen.length === 1) { const b = z.karten[z.offen[0]].b; wahl = zu.find(i => z.gedaechtnis[i] === b); }
      else { const paar = {}; for (const i of zu) { const b = z.gedaechtnis[i]; if (b === undefined) continue; if (paar[b] !== undefined) { wahl = paar[b]; break; } paar[b] = i; } }
      if (wahl === undefined || wahl === null) { const neuK = zu.filter(i => z.gedaechtnis[i] === undefined); const l = neuK.length ? neuK : zu; wahl = l[Math.floor(Math.random() * l.length)]; }
      if (wahl !== undefined) aufdecken(wahl); z.takt = z.offen.length === 2 ? 1.1 : 0.55;
    }
    // zeichnen
    feinHimmel(c, w, h, ["#14082a", "#2a0f3e", "#0e1a3a"]);
    for (let i = 0; i < 50; i++) { c.fillStyle = "rgba(255,220,255," + (0.08 + 0.15 * zufall(i, 441)).toFixed(2) + ")"; c.beginPath(); c.arc(zufall(i, 442) * w, zufall(i, 443) * h, (1 + 2 * zufall(i, 444)) * m, 0, TAU); c.fill(); }
    z.karten.forEach((k, i) => {
      if (k.weg && k.auf >= 1 && z.fertig === 0) { /* bleibt offen liegen */ }
      const x = fx + (i % SP) * (kb + ab), y = fy + Math.floor(i / SP) * (kh + ab), sx = Math.abs(Math.cos(k.auf * Math.PI)), vorn = k.auf > 0.5;
      c.save(); c.translate(x + kb / 2, y + kh / 2); c.scale(Math.max(0.02, sx), 1);
      if (vorn) { const f = hslHex((k.b * 30) % 360, 80, 62); c.fillStyle = k.weg ? "rgba(255,255,255,0.10)" : "#f6f2ff"; c.beginPath(); c.roundRect(-kb / 2, -kh / 2, kb, kh, 12 * m); c.fill();
        if (k.weg) { c.strokeStyle = f; c.lineWidth = 3 * m; c.stroke(); } memorySymbol(c, MEMORY_BILD[k.b], 0, 0, kb * 0.28, f); }
      else { const g = c.createLinearGradient(-kb / 2, -kh / 2, kb / 2, kh / 2); g.addColorStop(0, "#5b3bd6"); g.addColorStop(1, "#c03b9e");
        c.fillStyle = g; c.beginPath(); c.roundRect(-kb / 2, -kh / 2, kb, kh, 12 * m); c.fill(); c.strokeStyle = "rgba(255,255,255,0.5)"; c.lineWidth = 2 * m; c.stroke();
        c.strokeStyle = "rgba(255,255,255,0.18)"; c.lineWidth = 1.5 * m; for (let j = -3; j <= 3; j++) { c.beginPath(); c.moveTo(-kb / 2, j * kh / 7); c.lineTo(kb / 2, j * kh / 7 + kb / 2); c.stroke(); } }
      c.restore();
    });
    z.sterne = z.sterne.filter(s => { s.x += s.vx * dt; s.y += s.vy * dt; s.l -= dt; return s.l > 0; });
    z.sterne.forEach(s => memorySymbol(c, "stern", s.x, s.y, 9 * m * s.l, "rgba(255,240,150," + s.l.toFixed(2) + ")"));
  };

  // 01.12.2026: gemeinsamer „🔄 Neu starten“-Knopf (Wasser sortieren, Sudoku) – zeichnen + Treffer prüfen
  function neuKnopf(c, kx, ky, kb, kh, m) {
    c.save(); c.fillStyle = "rgba(255,255,255,0.16)"; c.strokeStyle = "rgba(200,225,255,0.8)"; c.lineWidth = 2.5 * m;
    c.beginPath(); c.roundRect(kx, ky, kb, kh, kh / 2); c.fill(); c.stroke();
    c.fillStyle = "#ffffff"; c.font = `bold ${30 * m}px sans-serif`; c.textAlign = "center"; c.textBaseline = "middle";
    c.fillText("🔄 Neu starten", kx + kb / 2, ky + kh / 2 + 1 * m); c.restore();
  }
  const aufNeuKnopf = (kx, ky, kb, kh, m) => SPIEL.x >= kx - 10 * m && SPIEL.x <= kx + kb + 10 * m && SPIEL.y >= ky - 10 * m && SPIEL.y <= ky + kh + 10 * m;
  // ---- 🧪 Wasser sortieren: Farben umgießen, bis jedes Glas nur noch eine Farbe hat (die Lösung rechnet das Spiel selbst)
  const WASSER_F = ["#ff4f6d", "#ffb03a", "#ffe14d", "#4fd97a", "#3fb8ff", "#8a6bff", "#ff6bd6"];
  MALER.spiel_wasser = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080, NF = 7, NG = NF + 2, K = 4, gb = Math.min(w / (NG * 1.6), h * 0.09), gh = gb * 4.6, ab = gb * 0.6;
    const gx = i => (w - NG * gb - (NG - 1) * ab) / 2 + i * (gb + ab), gy = h * 0.62 - gh / 2;
    const z = retroZustand(c, "wasser", w, h, () => ({ glaeser: null, plan: [], zug: null, takt: 1, fertig: 0, wahl: null, tipp: 0 }));
    const dt = retroDt(z, t);
    // 01.12.2026 (Papa: „bei Wasser sortieren macht ein Button Sinn, der das Spiel neu starten lässt“): 🔄 unten rechts
    // unten MITTIG (links „Spiel beenden“/„⭐ → +5 Min“, rechts Uhr + ⏻ Schoner-Aus, oben Uhr/Spielname) – tippen = neue Runde
    const kb = 270 * m, kh = 76 * m, kx = (w - kb) / 2, ky = h - kh - 30 * m;   // Mitte unten: rechts unten liegt der ⏻-Aus-Knopf des Schoners (Papa 01.12.)
    const aufKnopf = () => aufNeuKnopf(kx, ky, kb, kh, m);
    const oben = g => g[g.length - 1], oberste = g => { let n = 0; for (let i = g.length - 1; i >= 0 && g[i] === oben(g); i--) n++; return n; }, darf = (a, b) => a !== b && a.length && b.length < K && (!b.length || oben(b) === oben(a));   // 26.11.: nie in sich selbst gießen (Endlosschleife)
    const loesen = start => {   // Tiefensuche mit Gedächtnis; liefert Liste von Zügen [von, nach]
      const gesehen = new Set(), weg = [];
      const schluessel = gl => gl.map(g => g.join("")).sort().join("|");
      const fertig = gl => gl.every(g => !g.length || (g.length === K && g.every(v => v === g[0])));
      const tief = (gl, n) => { if (fertig(gl)) return true; if (n > 300) return false; const k = schluessel(gl); if (gesehen.has(k) || gesehen.size > 25000) return false; gesehen.add(k);
        for (let a = 0; a < gl.length; a++) for (let b = 0; b < gl.length; b++) { if (a === b || !darf(gl[a], gl[b])) continue;
          if (gl[a].every(v => v === gl[a][0]) && !gl[b].length) continue;   // einfarbiges Glas nicht in leeres gießen
          const neu = gl.map(g => g.slice()); while (darf(neu[a], neu[b])) neu[b].push(neu[a].pop()); weg.push([a, b]); if (tief(neu, n + 1)) return true; weg.pop(); }
        return false; };
      return tief(start, 0) ? weg : null;
    };
    if (!z.glaeser) {
      for (let v = 0; v < 20; v++) { const l = []; for (let f = 0; f < NF; f++) for (let k = 0; k < K; k++) l.push(f); for (let i = l.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [l[i], l[j]] = [l[j], l[i]]; }
        const gl = []; for (let i = 0; i < NF; i++) gl.push(l.slice(i * K, i * K + K)); gl.push([], []);
        const plan = loesen(gl); if (plan) { z.glaeser = gl; z.plan = plan; break; } }
      z.fertig = 0; z.takt = 1.2;
    }
    if (!z.glaeser) return;
    if (z.neuIn > 0) { z.neuIn -= dt; if (z.neuIn <= 0) { z.glaeser = null; return; } }
    if (z.zug) { z.tipp = SPIEL.tipp; z.zug.a += dt / 0.9; if (z.zug.a >= 1) { const [a, b] = z.zug.ab; while (darf(z.glaeser[a], z.glaeser[b])) z.glaeser[b].push(z.glaeser[a].pop()); z.zug = null; z.takt = 0.25;
      if (selbst("spiel_wasser") && z.glaeser.every(g => !g.length || (g.length === K && g.every(v => v === g[0])))) { spielPunkt("spiel_wasser", 100, "level"); z.neuIn = 2.5; } } }
    else if (selbst("spiel_wasser") && !(z.neuIn > 0)) { if (SPIEL.tipp !== z.tipp) { z.tipp = SPIEL.tipp;
        if (aufKnopf()) { ton("spiel_wasser", "tipp"); z.glaeser = null; z.wahl = null; return; }   // 🔄 neue Runde
        const i = [...Array(NG).keys()].find(j => SPIEL.x > gx(j) - ab / 2 && SPIEL.x < gx(j) + gb + ab / 2);
        if (i !== undefined) { if (z.wahl === null) { if (z.glaeser[i].length) { z.wahl = i; ton("spiel_wasser", "tipp"); } } else if (z.wahl === i) z.wahl = null; else { if (darf(z.glaeser[z.wahl], z.glaeser[i])) { z.zug = { ab: [z.wahl, i], a: 0 }; ton("spiel_wasser", "gluck"); } z.wahl = null; } } }
      // 26.11.: Sackgasse (kein Zug mehr möglich) → nach kurzer Pause neue Runde statt Stillstand
      if (!z.zug && !(z.neuIn > 0) && !z.glaeser.some((a, x) => z.glaeser.some((bb, y) => x !== y && darf(a, bb)))) z.neuIn = 2; }
    else if (!selbst("spiel_wasser")) { z.takt -= dt; if (z.takt <= 0) { if (z.plan.length) z.zug = { ab: z.plan.shift(), a: 0 }; else if (!z.fertig) { z.fertig = 1; z.takt = 2.5; } else z.glaeser = null; } }
    // 29.11.2026 (Papa: „macht dumm Zeug, wenn man ein Level beendet hat, und macht dann selber Züge“): beim Selbstspielen
    // läuft in der Pause nach dem Level/der Sackgasse KEIN Vorführ-Zug mehr – vorher spielte hier der alte Lösungsplan weiter.
    // zeichnen
    feinHimmel(c, w, h, ["#0b1424", "#13233e", "#0a1220"]);
    c.fillStyle = "#1a2236"; c.fillRect(0, gy + gh + 6 * m, w, h); c.fillStyle = "rgba(255,255,255,0.08)"; c.fillRect(0, gy + gh + 6 * m, w, 3 * m);
    const glas = (i, x, y, kipp, inhalt, anteil) => {
      c.save(); c.translate(x + gb / 2, y + gh); c.rotate(kipp);
      const sh = (gh - gb * 0.4) / K;
      c.save(); c.beginPath(); c.roundRect(-gb / 2, -gh, gb, gh, [4 * m, 4 * m, gb / 2, gb / 2]); c.clip();
      inhalt.forEach((f, k) => { let hh = sh; if (anteil && k === inhalt.length - 1) hh = sh * anteil; c.fillStyle = WASSER_F[f]; c.fillRect(-gb, -k * sh - hh, gb * 2, hh + 1);
        c.fillStyle = "rgba(255,255,255,0.15)"; c.fillRect(-gb / 2 + gb * 0.12, -k * sh - hh, gb * 0.12, hh); });
      c.restore();
      c.strokeStyle = z.wahl === i ? "#ffffff" : "rgba(200,225,255,0.75)"; c.lineWidth = 2.5 * m; c.beginPath(); c.roundRect(-gb / 2, -gh, gb, gh, [4 * m, 4 * m, gb / 2, gb / 2]); c.stroke();
      c.fillStyle = "rgba(255,255,255,0.12)"; c.fillRect(gb * 0.22, -gh * 0.92, gb * 0.08, gh * 0.75);
      c.restore();
    };
    z.glaeser.forEach((g, i) => {
      if (z.zug && z.zug.ab[0] === i) return;
      let inhalt = g, anteil = 0;
      if (z.zug && z.zug.ab[1] === i) { const q = klemm((z.zug.a - 0.35) / 0.5, 0, 1), von = z.glaeser[z.zug.ab[0]], n = Math.min(K - g.length, oberste(von));
        if (q > 0) { inhalt = g.concat(Array(Math.ceil(q * n)).fill(oben(von))); anteil = (q * n) % 1 || 0; } }
      glas(i, gx(i), gy - (z.wahl === i ? 30 * m : 0), 0, inhalt, anteil);
    });
    if (z.zug) {   // das gießende Glas hebt sich über das Ziel und kippt
      // 29.11.2026 (Papa: „Farbe soll richtig oben aus dem Reagenzglas rausfließen und ins richtige einfließen“): Das Glas wird so
      // geführt, dass seine Öffnung (Lippe) am Ende schräg über der Öffnung des Ziel-Glases steht; von dort fällt der Strahl
      // nur nach unten bis auf die Flüssigkeit im Ziel-Glas (am Anfang wächst er, am Ende reißt er von oben ab).
      const [a, b] = z.zug.ab, q = z.zug.a, hin = klemm(q / 0.3, 0, 1), zurueck = klemm((q - 0.85) / 0.15, 0, 1), e = hin * (1 - zurueck);
      const von = z.glaeser[a], s = Math.sign(gx(b) - gx(a) || 1), KMAX = 1.3, kipp = s * KMAX * e, n = oberste(von);
      const lippe = th => [s * gb / 2 * Math.cos(th) + gh * Math.sin(th), s * gb / 2 * Math.sin(th) - gh * Math.cos(th)];   // Lippe relativ zum Glasboden
      const tx = gx(b) + gb / 2, ende = lippe(s * KMAX), zielX = tx - s * gb * 0.12, zielY = gy - gb * 1.15;
      const px0 = gx(a) + gb / 2, py0 = gy + gh, px1 = zielX - ende[0], py1 = zielY - ende[1];
      const px = px0 + (px1 - px0) * e, py = py0 + (py1 - py0) * e - Math.sin(e * Math.PI) * gb * 0.8;   // leichter Bogen beim Hinführen
      const raus = Math.min(K - z.glaeser[b].length, n), q2 = klemm((q - 0.35) / 0.5, 0, 1), rest = von.slice(0, von.length - Math.ceil(q2 * raus));
      glas(a, px - gb / 2, py - gh, kipp, rest, 0);
      if (q > 0.33 && q < 0.9 && von.length) {
        const lp = lippe(kipp), mx = px + lp[0], my = py + lp[1];
        const sh = (gh - gb * 0.4) / K, gefuellt = z.glaeser[b].length + q2 * raus, ty = gy + gh - gefuellt * sh;
        const knick = Math.max(my + gb * 0.35, gy + gb * 0.15);   // ab hier senkrecht im Glas
        const L = Math.hypot(tx - mx, knick - my) * 1.1 + Math.max(0, ty - knick), an = klemm((q - 0.33) / 0.07, 0, 1), ab2 = klemm((q - 0.8) / 0.1, 0, 1);
        const farbe = WASSER_F[oben(von)], dick = gb * (0.15 + 0.03 * Math.sin(t * 9));
        c.save(); c.lineCap = "round"; c.strokeStyle = farbe; c.lineWidth = dick;
        c.setLineDash([L * an * (1 - ab2), L * 2]); c.lineDashOffset = -L * ab2;
        c.beginPath(); c.moveTo(mx, my); c.quadraticCurveTo(tx, my, tx, knick); c.lineTo(tx, ty); c.stroke();
        c.globalAlpha = 0.35; c.strokeStyle = "#ffffff"; c.lineWidth = dick * 0.25; c.stroke(); c.restore();
        if (an >= 1 && ab2 < 1) {   // kleine Spritzer auf der Oberfläche im Ziel-Glas
          c.save(); c.beginPath(); c.roundRect(gx(b), gy, gb, gh, [4 * m, 4 * m, gb / 2, gb / 2]); c.clip(); c.fillStyle = farbe;
          for (let k = 0; k < 5; k++) { const ph = (t * 1.6 + k * 0.37) % 1, sx = tx + Math.sin(k * 2.1 + t * 2) * gb * 0.3 * ph, sy = ty - Math.sin(ph * Math.PI) * gb * 0.35;
            c.globalAlpha = 1 - ph; c.beginPath(); c.arc(sx, sy, gb * 0.05 * (1 - ph * 0.5), 0, 7); c.fill(); }
          c.restore(); }
      }
    }
    if (selbst("spiel_wasser")) neuKnopf(c, kx, ky, kb, kh, m);   // 🔄-Knopf (01.12.2026)
  };

  // ---- 🏀 Korbwurf: Würfe im Bogen auf den Korb, Ring und Brett lassen den Ball abprallen, das Netz schwingt
  MALER.spiel_korb = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080, g = h * 1.6, BR = 36 * m, boden = h * 0.88, u = 1.5 * m;
    const z = retroZustand(c, "korb", w, h, () => ({ ball: null, takt: 1, treffer: 0, serie: 0, netz: 0, korb: { x: w * 0.8, y: h * 0.36 }, start: null, funken: [], tipp: 0, spur: [] }));
    const dt = retroDt(z, t);
    const K = z.korb, ring = [[K.x - 55 * u, K.y], [K.x + 55 * u, K.y]], brett = { x: K.x + 75 * u, y1: K.y - 120 * u, y2: K.y + 30 * u };
    if (!z.ball) { z.takt -= dt;
      if (!z.start) z.start = { x: w * (0.12 + Math.random() * 0.35), y: boden - BR - Math.random() * h * 0.15 };
      let werfen = null;
      if (selbst("spiel_korb")) { if (zielWerte(z, -1.0, 1500 * m, -1.5, -0.2, 500 * m, 2700 * m, dt)) { werfen = [Math.cos(z.zw) * z.zk, Math.sin(z.zw) * z.zk]; ton("spiel_korb", "wisch"); }
        else if (!SPIEL.halten && z.ziehen) { werfen = [(z.start.x - SPIEL.x) * 4, (z.start.y - SPIEL.y) * 4]; z.ziehen = false; } else if (SPIEL.halten) z.ziehen = true; }
      else if (z.takt <= 0) {   // KI: Flugzeit wählen, Geschwindigkeit ausrechnen, mit kleinem Fehler
        const T = 0.95 + Math.random() * 0.35, dx = K.x - z.start.x, dy = K.y - 10 * u - z.start.y, f = Math.random() < 0.7 ? 0.004 : 0.03;
        werfen = [dx / T * (1 + (Math.random() - 0.5) * f * 4), (dy - 0.5 * g * T * T) / T * (1 + (Math.random() - 0.5) * f * 2)]; }
      if (werfen) { z.ball = { x: z.start.x, y: z.start.y, vx: werfen[0], vy: werfen[1], d: 0, drin: false, oben: false, zeit: 0 }; z.spur = []; }
    } else {
      const b = z.ball, n = 4;
      for (let i = 0; i < n; i++) { const st = dt / n;
        b.vy += g * st; b.x += b.vx * st; b.y += b.vy * st; b.d += b.vx * st / BR;
        ring.forEach(([rx, ry]) => { const dx = b.x - rx, dy = b.y - ry, d = Math.hypot(dx, dy); if (d < BR + 4 * m && d > 0) { const nx = dx / d, ny = dy / d, v = b.vx * nx + b.vy * ny;
          if (v < 0) { b.vx -= 1.7 * v * nx; b.vy -= 1.7 * v * ny; } b.x = rx + nx * (BR + 4 * m); b.y = ry + ny * (BR + 4 * m); } });
        if (b.x + BR > brett.x && b.x < brett.x + 10 * u && b.y > brett.y1 && b.y < brett.y2 && b.vx > 0) { b.vx = -b.vx * 0.7; b.x = brett.x - BR; }
        if (b.y < K.y - BR) b.oben = true;
        if (b.oben && !b.drin && b.vy > 0 && Math.abs(b.y - K.y) < 12 * m && b.x > ring[0][0] && b.x < ring[1][0]) { b.drin = true; z.treffer++; z.serie++; spielPunkt("spiel_korb", 2 + Math.min(z.serie, 5), z.serie >= 3 ? "gross" : "punkt", { stufe: z.serie + 1 }); z.netz = 1;
          for (let j = 0; j < 30; j++) { const a = Math.random() * TAU; z.funken.push({ x: K.x, y: K.y, vx: Math.cos(a) * 300 * m, vy: Math.sin(a) * 300 * m - 200 * m, l: 1 }); } }
        if (b.y > boden - BR) { b.y = boden - BR; b.vy = -b.vy * 0.55; b.vx *= 0.8; }
      }
      b.zeit += dt; z.spur.push([b.x, b.y]); if (z.spur.length > 14) z.spur.shift();
      if (b.zeit > 3 || b.x < -100 || b.x > w + 100) { if (!b.drin) z.serie = 0; z.ball = null; z.start = null; z.takt = 0.6;
        if (z.treffer && z.treffer % 5 === 0 && b.drin) { K.x = w * (0.62 + Math.random() * 0.25); K.y = h * (0.3 + Math.random() * 0.15); } }
    }
    z.netz = Math.max(0, z.netz - dt * 1.5);
    // zeichnen: Halle mit Scheinwerfern
    feinHimmel(c, w, h, ["#0c0a1c", "#1c1636", "#2a1d3a"]);
    for (let i = 0; i < 4; i++) { const x = w * (0.15 + i * 0.23), sg = c.createRadialGradient(x, 0, 0, x, 0, h * 0.7); sg.addColorStop(0, "rgba(255,240,200,0.18)"); sg.addColorStop(1, "rgba(255,240,200,0)");
      c.fillStyle = sg; c.beginPath(); c.moveTo(x - 20 * m, 0); c.lineTo(x - 180 * m, h); c.lineTo(x + 180 * m, h); c.lineTo(x + 20 * m, 0); c.fill(); }
    const pg = c.createLinearGradient(0, boden, 0, h); pg.addColorStop(0, "#b87a3e"); pg.addColorStop(1, "#7a4a22"); c.fillStyle = pg; c.fillRect(0, boden, w, h - boden);
    c.strokeStyle = "rgba(255,255,255,0.5)"; c.lineWidth = 3 * m; c.beginPath(); c.moveTo(0, boden + 10 * u); c.lineTo(w, boden + 10 * u); c.stroke();
    c.fillStyle = "#3a3f55"; c.fillRect(brett.x + 10 * u, K.y - 120 * u, 14 * u, boden - K.y + 120 * u);   // Ständer
    c.fillStyle = "rgba(230,240,255,0.85)"; c.fillRect(brett.x, brett.y1, 10 * u, brett.y2 - brett.y1);
    c.strokeStyle = "#ff5a3a"; c.lineWidth = 3 * m; c.strokeRect(brett.x - 2 * m, K.y - 70 * u, 12 * u, 50 * u);
    const netz = (vorn) => { c.strokeStyle = "rgba(255,255,255,0.8)"; c.lineWidth = 1.6 * m; const tief = 70 * u * (1 + z.netz * 0.35), schw = Math.sin(t * 25) * z.netz * 8 * m;
      for (let i = 0; i <= 6; i++) { const u = i / 6, x1 = ring[0][0] + (ring[1][0] - ring[0][0]) * u, x2 = K.x + (x1 - K.x) * 0.55 + schw;
        if ((u > 0.5) === vorn || u === 0.5) { c.beginPath(); c.moveTo(x1, K.y); c.lineTo(x2, K.y + tief); c.stroke(); } }
      for (let j = 1; j <= 3; j++) { const y = K.y + tief * j / 3, br = 55 * u * (1 - 0.45 * j / 3); c.beginPath(); c.moveTo(K.x - br + schw * j / 3, y); c.lineTo(K.x + br + schw * j / 3, y); c.stroke(); } };
    netz(false);
    if (z.start && !z.ball) { c.fillStyle = "rgba(255,255,255,0.15)"; c.beginPath(); c.ellipse(z.start.x, boden + 4 * m, BR * 1.2, BR * 0.3, 0, 0, TAU); c.fill(); }
    const ball = (x, y, d) => { c.save(); c.translate(x, y); c.rotate(d); const bg = c.createRadialGradient(-BR * 0.35, -BR * 0.35, BR * 0.1, 0, 0, BR);
      bg.addColorStop(0, "#ffb070"); bg.addColorStop(1, "#d8641e"); c.fillStyle = bg; c.beginPath(); c.arc(0, 0, BR, 0, TAU); c.fill();
      c.strokeStyle = "#3a1a08"; c.lineWidth = 2 * m; c.beginPath(); c.arc(0, 0, BR, 0, TAU); c.moveTo(-BR, 0); c.lineTo(BR, 0); c.moveTo(0, -BR); c.lineTo(0, BR); c.stroke();
      c.beginPath(); c.arc(-BR * 1.3, 0, BR * 0.9, -0.8, 0.8); c.stroke(); c.beginPath(); c.arc(BR * 1.3, 0, BR * 0.9, Math.PI - 0.8, Math.PI + 0.8); c.stroke(); c.restore(); };
    z.spur.forEach((q, i) => { c.fillStyle = "rgba(255,170,90," + (i / z.spur.length * 0.25).toFixed(2) + ")"; c.beginPath(); c.arc(q[0], q[1], BR * 0.7, 0, TAU); c.fill(); });
    if (selbst("spiel_korb") && !z.ball && z.start && z.zw !== undefined) bahnVorschau(c, z.start.x, z.start.y, Math.cos(z.zw) * z.zk, Math.sin(z.zw) * z.zk, g, m, boden);
    if (z.ball) ball(z.ball.x, z.ball.y, z.ball.d); else if (z.start) ball(z.start.x, z.start.y, 0);
    c.strokeStyle = "#ff5a2a"; c.lineWidth = 6 * m; c.beginPath(); c.moveTo(ring[0][0], K.y); c.lineTo(ring[1][0], K.y); c.stroke();   // Ring vorn
    netz(true);
    c.save(); c.globalCompositeOperation = "lighter";
    z.funken = z.funken.filter(f => { f.vy += 600 * m * dt; f.x += f.vx * dt; f.y += f.vy * dt; f.l -= dt; return f.l > 0; });
    z.funken.forEach(f => { c.fillStyle = "hsla(" + ((f.x + f.y) % 360) + ",90%,65%," + f.l.toFixed(2) + ")"; c.beginPath(); c.arc(f.x, f.y, 4 * m, 0, TAU); c.fill(); });
    c.restore();
    for (let i = 0; i < Math.min(z.serie, 10); i++) { c.fillStyle = "rgba(255,200,80,0.8)"; memorySymbol(c, "stern", w * 0.05 + i * 34 * m, h * 0.08, 12 * m, "rgba(255,210,90,0.85)"); }
  };

  // ---- 🔨 Maulwurf hauen: Maulwürfe schauen aus den Löchern, der Hammer saust herunter
  MALER.spiel_maulwurf = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080, SP = 4, ZE = 3, ab = Math.min(w * 0.2, h * 0.27), LR = ab * 0.38;
    const lx = i => w / 2 + ((i % SP) - (SP - 1) / 2) * ab, ly = i => h * 0.42 + (Math.floor(i / SP) - (ZE - 1) / 2) * ab * 0.82;
    const z = retroZustand(c, "maulwurf", w, h, () => ({ loch: Array.from({ length: SP * ZE }, () => ({ hoch: 0, ziel: 0, bleib: 0, getroffen: 0 })), takt: 0.5, hammer: { x: w / 2, y: h / 2, schlag: 0, ziel: null }, sterne: [], tipp: 0 }));
    const dt = retroDt(z, t);
    z.takt -= dt;
    if (z.takt <= 0) { z.takt = 0.25 + Math.random() * 0.35; const frei = z.loch.map((l, i) => i).filter(i => z.loch[i].ziel === 0 && z.loch[i].hoch < 0.05);
      if (frei.length) { const l = z.loch[frei[Math.floor(Math.random() * frei.length)]]; l.ziel = 1; l.bleib = 0.9 + Math.random() * 0.9; l.getroffen = 0; } }
    z.loch.forEach(l => { if (l.ziel === 1) { l.bleib -= dt; if (l.bleib <= 0) l.ziel = 0; } l.hoch += klemm(l.ziel - l.hoch, -dt * 6, dt * 7); if (l.getroffen > 0) l.getroffen -= dt; });
    const H = z.hammer;
    const hauen = (x, y) => { H.schlag = 1; z.loch.forEach((l, i) => { if (l.hoch > 0.4 && !(l.getroffen > 0) && Math.hypot(x - lx(i), y - (ly(i) - LR * 0.6)) < LR * 1.3) {
      l.getroffen = 0.6; l.ziel = 0; spielPunkt("spiel_maulwurf", 1, "bonk"); for (let j = 0; j < 7; j++) z.sterne.push({ x: lx(i), y: ly(i) - LR, a: j / 7 * TAU, l: 0.9 }); } }); };
    if (selbst("spiel_maulwurf")) { H.x = SPIEL.x; H.y = SPIEL.y; if (SPIEL.tipp !== z.tipp) { z.tipp = SPIEL.tipp; hauen(H.x, H.y); } }
    else {
      if (!H.ziel || z.loch[H.ziel.i].ziel === 0) { const auf = z.loch.map((l, i) => i).filter(i => z.loch[i].ziel === 1 && !(z.loch[i].getroffen > 0));
        H.ziel = auf.length ? { i: auf[Math.floor(Math.random() * auf.length)], warte: 0.45 + Math.random() * 0.5 } : null; }
      if (H.ziel) { const tx = lx(H.ziel.i) + 20 * m, ty = ly(H.ziel.i) - LR * 0.6; H.x += (tx - H.x) * Math.min(1, dt * 9); H.y += (ty - H.y) * Math.min(1, dt * 9);
        H.ziel.warte -= dt; if (H.ziel.warte <= 0 && H.schlag <= 0) { hauen(H.x - 20 * m, H.y); H.ziel = null; } }
    }
    H.schlag = Math.max(0, H.schlag - dt * 5);
    // zeichnen: Wiese im Abendlicht
    feinHimmel(c, w, h, ["#4a7ad6", "#8fc0ff", "#ffe0a8"]);
    feinHuegel(c, w, h, t * 6 * m, h * 0.1, 1.1, "#5aa84a", h * 0.3);
    c.fillStyle = "#4b9a3c"; c.fillRect(0, h * 0.28, w, h);
    for (let i = 0; i < 140; i++) { const x = zufall(i, 451) * w, y = h * 0.3 + zufall(i, 452) * h * 0.7; c.strokeStyle = "rgba(40,110,40,0.6)"; c.lineWidth = 2 * m;
      c.beginPath(); c.moveTo(x, y); c.quadraticCurveTo(x + 4 * m * Math.sin(t * 2 + i), y - 10 * m, x + 2 * m, y - 18 * m); c.stroke(); }
    z.loch.forEach((l, i) => {
      const x = lx(i), y = ly(i);
      c.fillStyle = "#2b1a0e"; c.beginPath(); c.ellipse(x, y, LR * 1.15, LR * 0.42, 0, 0, TAU); c.fill();
      c.save(); c.beginPath(); c.rect(x - LR * 1.5, y - LR * 3, LR * 3, LR * 3); c.clip();
      const hy = y + LR * 0.3 - l.hoch * LR * 1.55;
      c.fillStyle = "#7a5134"; c.beginPath(); c.ellipse(x, hy + LR * 0.4, LR * 0.78, LR * 0.95, 0, 0, TAU); c.fill();   // Körper
      c.fillStyle = "#c9a07a"; c.beginPath(); c.ellipse(x, hy + LR * 0.55, LR * 0.45, LR * 0.5, 0, 0, TAU); c.fill();   // Bauch
      const dreh = l.getroffen > 0;
      c.fillStyle = "#1a1010"; [-1, 1].forEach(s => { if (dreh) { c.strokeStyle = "#1a1010"; c.lineWidth = 2.5 * m; c.beginPath(); c.moveTo(x + s * LR * 0.28 - 5 * m, hy - LR * 0.15 - 5 * m); c.lineTo(x + s * LR * 0.28 + 5 * m, hy - LR * 0.15 + 5 * m);
          c.moveTo(x + s * LR * 0.28 + 5 * m, hy - LR * 0.15 - 5 * m); c.lineTo(x + s * LR * 0.28 - 5 * m, hy - LR * 0.15 + 5 * m); c.stroke(); }
        else { c.beginPath(); c.arc(x + s * LR * 0.28, hy - LR * 0.15, LR * 0.08, 0, TAU); c.fill(); } });
      c.fillStyle = "#ff8aa0"; c.beginPath(); c.ellipse(x, hy + LR * 0.05, LR * 0.16, LR * 0.11, 0, 0, TAU); c.fill();   // Nase
      c.fillStyle = "#f5d0b0"; [-1, 1].forEach(s => { c.beginPath(); c.ellipse(x + s * LR * 0.55, hy + LR * 0.45, LR * 0.2, LR * 0.12, s * 0.5, 0, TAU); c.fill(); });   // Pfoten
      c.restore();
      c.fillStyle = "#3a2414"; c.beginPath(); c.ellipse(x, y + LR * 0.1, LR * 1.2, LR * 0.32, 0, 0, Math.PI); c.fill();   // Erdwall vorn
    });
    z.sterne = z.sterne.filter(s => (s.l -= dt) > 0);
    z.sterne.forEach(s => { s.a += dt * 4; memorySymbol(c, "stern", s.x + Math.cos(s.a) * 50 * m, s.y - 20 * m + Math.sin(s.a) * 18 * m, 10 * m, "rgba(255,230,80," + s.l.toFixed(2) + ")"); });
    c.save(); c.translate(H.x, H.y); c.rotate(-0.9 + H.schlag * 0.9 + 0.5);   // Hammer
    c.fillStyle = "#8a5a2a"; c.fillRect(-6 * m, -10 * m, 12 * m, 120 * m);
    c.fillStyle = "#c8323c"; c.beginPath(); c.roundRect(-45 * m, -40 * m, 90 * m, 50 * m, 10 * m); c.fill();
    c.fillStyle = "rgba(255,255,255,0.3)"; c.fillRect(-40 * m, -36 * m, 80 * m, 8 * m); c.restore();
  };


  // ================= 26.11.2026 Spiele-Paket 3: Vier in einer Reihe, Ballon-Platzen, Elfmeter, Minenräumer, Sudoku =================

  // ---- 🔴 Vier in einer Reihe: Rot gegen Gelb, Steine fallen in die Spalten, wer zuerst vier in einer Linie hat, gewinnt
  MALER.spiel_vier = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080, SP = 7, ZE = 6, zg = Math.min(w * 0.09, h * 0.12), bx = (w - SP * zg) / 2, by = (h - ZE * zg) / 2 + zg * 0.3;
    const z = retroZustand(c, "vier", w, h, () => ({ feld: null, dran: 1, faellt: null, takt: 0.8, sieg: null, leeren: 0, tipp: 0 }));
    const dt = retroDt(z, t);
    if (!z.feld) { z.feld = Array.from({ length: ZE }, () => Array(SP).fill(0)); z.dran = Math.random() < 0.5 ? 1 : 2; z.sieg = null; z.leeren = 0; }
    const F = z.feld, frei = (f, s) => { for (let r = ZE - 1; r >= 0; r--) if (!f[r][s]) return r; return -1; };
    const linien = f => { const l = []; for (let r = 0; r < ZE; r++) for (let s = 0; s < SP; s++) [[0, 1], [1, 0], [1, 1], [1, -1]].forEach(([dr, ds]) => {
      const zellen = []; for (let k = 0; k < 4; k++) { const rr = r + dr * k, ss = s + ds * k; if (rr < 0 || rr >= ZE || ss < 0 || ss >= SP) return; zellen.push([rr, ss]); } l.push(zellen); }); return l; };
    const LIN = linien(F);
    const gewinner = f => { for (const l of LIN) { const v = f[l[0][0]][l[0][1]]; if (v && l.every(([r, s]) => f[r][s] === v)) return { v, l }; } return null; };
    const bewerten = (f, ich) => { let w2 = 0; for (const l of LIN) { let a = 0, b = 0; l.forEach(([r, s]) => { if (f[r][s] === ich) a++; else if (f[r][s]) b++; });
      if (a && !b) w2 += [0, 1, 6, 30, 1000][a]; if (b && !a) w2 -= [0, 1, 7, 40, 1000][b]; } for (let r = 0; r < ZE; r++) if (f[r][3] === ich) w2 += 3; return w2; };
    const minimax = (f, tiefe, ich, dran, a, b) => {
      const g = gewinner(f); if (g) return g.v === ich ? 1e5 + tiefe : -1e5 - tiefe; if (!tiefe) return bewerten(f, ich);
      let best = dran === ich ? -1e9 : 1e9;
      for (const s of [3, 2, 4, 1, 5, 0, 6]) { const r = frei(f, s); if (r < 0) continue; f[r][s] = dran; const v = minimax(f, tiefe - 1, ich, 3 - dran, a, b); f[r][s] = 0;
        if (dran === ich) { best = Math.max(best, v); a = Math.max(a, v); } else { best = Math.min(best, v); b = Math.min(b, v); } if (a >= b) break; }
      return best === 1e9 || best === -1e9 ? 0 : best; };
    if (z.leeren > 0) { z.leeren -= dt; if (z.leeren <= 0) z.feld = null; }
    else if (z.faellt) { const q = z.faellt; q.vy += 4000 * m * dt; q.y += q.vy * dt; const ziel = by + q.r * zg + zg / 2;
      if (q.y >= ziel) { if (q.vy > 600 * m) { q.y = ziel; q.vy = -q.vy * 0.3; } else { F[q.r][q.s] = q.v; z.faellt = null; z.sieg = gewinner(F); ton("spiel_vier", "holz", { hoehe: q.v === 1 ? 1.25 : 0.95 }); if (z.sieg && z.sieg.v === 1) spielPunkt("spiel_vier", 100, "level"); else if (z.sieg) ton("spiel_vier", "ende"); z.dran = 3 - q.v; z.takt = 0.6;
        if (z.sieg || F[0].every(v => v)) z.leeren = z.sieg ? 3 : 2; } } }
    else { z.takt -= dt; let wahl = null;
      if (selbst("spiel_vier") && z.dran === 1) { if (SPIEL.tipp !== z.tipp) { z.tipp = SPIEL.tipp; const s = Math.floor((SPIEL.x - bx) / zg); if (s >= 0 && s < SP && frei(F, s) >= 0) wahl = s; } }
      else if (z.takt <= 0) { let bw = -1e9; const f = F.map(r => r.slice());
        for (let s = 0; s < SP; s++) { const r = frei(f, s); if (r < 0) continue; f[r][s] = z.dran; const v = minimax(f, 3, z.dran, 3 - z.dran, -1e9, 1e9) + Math.random() * 8; f[r][s] = 0; if (v > bw) { bw = v; wahl = s; } } }
      if (wahl !== null) { const r = frei(F, wahl); z.faellt = { s: wahl, r, v: z.dran, y: by - zg, vy: 0 }; } }
    // zeichnen
    feinHimmel(c, w, h, ["#0b1030", "#18204a", "#0b1030"]);
    const stein = (x, y, v, glanz) => { const f = v === 1 ? ["#ff6a6a", "#c0182a"] : ["#ffe27a", "#d8a10a"], g = c.createRadialGradient(x - zg * 0.15, y - zg * 0.15, zg * 0.05, x, y, zg * 0.42);
      g.addColorStop(0, f[0]); g.addColorStop(1, f[1]); c.fillStyle = g; c.beginPath(); c.arc(x, y, zg * 0.4, 0, TAU); c.fill();
      c.strokeStyle = "rgba(0,0,0,0.25)"; c.lineWidth = 3 * m; c.beginPath(); c.arc(x, y, zg * 0.28, 0, TAU); c.stroke();
      if (glanz) { c.strokeStyle = "#ffffff"; c.lineWidth = 4 * m; c.beginPath(); c.arc(x, y, zg * 0.44, 0, TAU); c.stroke(); } };
    const leerY = z.leeren > 0 && z.sieg ? 0 : 0;
    F.forEach((row, r) => row.forEach((v, s) => { if (!v) return; const fall = z.leeren > 0 && z.leeren < 1.5 ? (1.5 - z.leeren) ** 2 * h * 1.4 : 0;
      const glanz = z.sieg && z.sieg.l.some(([a, b]) => a === r && b === s) && mod(t * 4, 1) < 0.6; stein(bx + s * zg + zg / 2, by + r * zg + zg / 2 + fall + leerY, v, glanz); }));
    if (z.faellt) stein(bx + z.faellt.s * zg + zg / 2, z.faellt.y, z.faellt.v);
    else if (!z.leeren) { const s = selbst("spiel_vier") ? klemm(Math.floor((SPIEL.x - bx) / zg), 0, SP - 1) : 3; c.globalAlpha = 0.5; stein(bx + s * zg + zg / 2, by - zg * 0.7, z.dran); c.globalAlpha = 1; }
    c.fillStyle = "#1f4fd8"; c.beginPath(); c.rect(bx - zg * 0.2, by - zg * 0.1, SP * zg + zg * 0.4, ZE * zg + zg * 0.3);   // Gestell mit Löchern
    for (let r = 0; r < ZE; r++) for (let s = 0; s < SP; s++) { c.moveTo(bx + s * zg + zg / 2 + zg * 0.42, by + r * zg + zg / 2); c.arc(bx + s * zg + zg / 2, by + r * zg + zg / 2, zg * 0.42, 0, TAU, true); }
    c.fill("evenodd"); c.strokeStyle = "#6f9bff"; c.lineWidth = 3 * m; c.strokeRect(bx - zg * 0.2, by - zg * 0.1, SP * zg + zg * 0.4, ZE * zg + zg * 0.3);
    c.fillStyle = "#173ba8"; c.fillRect(bx - zg * 0.5, by + ZE * zg + zg * 0.2, zg * 0.4, zg * 0.5); c.fillRect(bx + SP * zg + zg * 0.1, by + ZE * zg + zg * 0.2, zg * 0.4, zg * 0.5);
  };

  // ---- 🎈 Ballon-Platzen: bunte Ballons steigen auf, der Pfeil lässt sie platzen – goldene geben Konfetti
  MALER.spiel_ballon = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080;
    const z = retroZustand(c, "ballon", w, h, () => ({ ballons: [], teile: [], takt: 0, ziel: { x: w / 2, y: h / 2, b: null, warte: 0 }, tipp: 0 }));
    const dt = retroDt(z, t);
    z.takt -= dt;
    if (z.takt <= 0) { z.takt = 0.18 + Math.random() * 0.3; const gold = Math.random() < 0.08;
      z.ballons.push({ x: w * (0.08 + Math.random() * 0.84), y: h + 80 * m, r: (42 + Math.random() * 22) * m, v: (90 + Math.random() * 90) * m, ph: Math.random() * TAU, f: gold ? "#ffd23a" : hslHex(Math.random() * 360, 85, 60), gold }); }
    z.ballons.forEach(b => { b.y -= b.v * dt; b.x += Math.sin(t * 1.3 + b.ph) * 20 * m * dt; });
    z.ballons = z.ballons.filter(b => b.y > -b.r * 3);
    const platzen = (x, y) => { let traf = false; z.ballons = z.ballons.filter(b => { if (Math.hypot(x - b.x, y - b.y) > b.r * 1.1) return true; traf = true; spielPunkt("spiel_ballon", b.gold ? 5 : 1, b.gold ? "gross" : "plopp", { hoehe: 1.3 });
      for (let i = 0; i < (b.gold ? 60 : 16); i++) { const a = Math.random() * TAU, v = (100 + Math.random() * (b.gold ? 600 : 300)) * m;
        z.teile.push({ x: b.x, y: b.y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, d: Math.random() * TAU, f: b.gold ? hslHex(Math.random() * 360, 90, 60) : b.f, l: 1.2, konfetti: b.gold }); } return false; }); return traf; };
    const Z = z.ziel;
    if (selbst("spiel_ballon")) { Z.x = SPIEL.x; Z.y = SPIEL.y; if (SPIEL.tipp !== z.tipp) { z.tipp = SPIEL.tipp; platzen(Z.x, Z.y); } }
    else { if (!Z.b || z.ballons.indexOf(Z.b) < 0) { const l = z.ballons.filter(b => b.y < h * 0.5 && b.y > h * 0.08); Z.b = l[Math.floor(Math.random() * l.length)] || null; Z.warte = 0.4 + Math.random() * 0.6; }
      if (Z.b) { Z.x += (Z.b.x - Z.x) * Math.min(1, dt * 7); Z.y += (Z.b.y - Z.y) * Math.min(1, dt * 7); Z.warte -= dt;
        if (Z.warte <= 0 && Math.hypot(Z.x - Z.b.x, Z.y - Z.b.y) < Z.b.r * 0.5) { platzen(Z.x, Z.y); Z.b = null; } } }
    // zeichnen: Himmel mit Wolken
    feinHimmel(c, w, h, ["#3a7bd5", "#6fb1ff", "#bfe3ff"]);
    for (let i = 0; i < 6; i++) { const x = mod(zufall(i, 461) * w * 1.4 + t * (8 + i * 3) * m, w * 1.4) - w * 0.2, y = h * (0.1 + zufall(i, 462) * 0.5), gr = (60 + 60 * zufall(i, 463)) * m;
      c.fillStyle = "rgba(255,255,255,0.75)"; [[0, 0, 1], [-0.8, 0.2, 0.7], [0.8, 0.25, 0.75], [0.3, -0.35, 0.65]].forEach(([a, b2, s]) => { c.beginPath(); c.arc(x + a * gr, y + b2 * gr, gr * s, 0, TAU); c.fill(); }); }
    z.ballons.forEach(b => { c.strokeStyle = "rgba(80,80,80,0.6)"; c.lineWidth = 1.5 * m; c.beginPath(); c.moveTo(b.x, b.y + b.r * 1.15);
      c.bezierCurveTo(b.x + 15 * m * Math.sin(t * 3 + b.ph), b.y + b.r * 1.8, b.x - 15 * m, b.y + b.r * 2.3, b.x + 5 * m, b.y + b.r * 2.8); c.stroke();
      const g = c.createRadialGradient(b.x - b.r * 0.35, b.y - b.r * 0.4, b.r * 0.1, b.x, b.y, b.r * 1.1); g.addColorStop(0, "#ffffff"); g.addColorStop(0.25, b.f); g.addColorStop(1, b.f);
      c.fillStyle = g; c.beginPath(); c.ellipse(b.x, b.y, b.r * 0.88, b.r * 1.05, 0, 0, TAU); c.fill();
      c.fillStyle = b.f; c.beginPath(); c.moveTo(b.x, b.y + b.r * 1.02); c.lineTo(b.x - 7 * m, b.y + b.r * 1.17); c.lineTo(b.x + 7 * m, b.y + b.r * 1.17); c.fill();
      if (b.gold) { c.strokeStyle = "rgba(255,255,255," + (0.5 + 0.5 * Math.sin(t * 8)).toFixed(2) + ")"; c.lineWidth = 3 * m; c.beginPath(); c.ellipse(b.x, b.y, b.r, b.r * 1.17, 0, 0, TAU); c.stroke(); } });
    z.teile = z.teile.filter(q => { q.vy += (q.konfetti ? 300 : 900) * m * dt; q.vx *= 1 - dt; q.x += q.vx * dt; q.y += q.vy * dt; q.d += dt * 6; q.l -= dt; return q.l > 0; });
    z.teile.forEach(q => { c.save(); c.translate(q.x, q.y); c.rotate(q.d); c.globalAlpha = klemm(q.l, 0, 1); c.fillStyle = q.f;
      if (q.konfetti) c.fillRect(-5 * m, -3 * m, 10 * m, 6 * m); else { c.beginPath(); c.moveTo(0, -8 * m); c.lineTo(6 * m, 6 * m); c.lineTo(-6 * m, 4 * m); c.fill(); } c.restore(); });
    c.globalAlpha = 1;
    c.strokeStyle = "rgba(255,255,255,0.9)"; c.lineWidth = 3 * m; c.beginPath(); c.arc(Z.x, Z.y, 22 * m, 0, TAU);   // Fadenkreuz
    c.moveTo(Z.x - 34 * m, Z.y); c.lineTo(Z.x - 10 * m, Z.y); c.moveTo(Z.x + 10 * m, Z.y); c.lineTo(Z.x + 34 * m, Z.y); c.moveTo(Z.x, Z.y - 34 * m); c.lineTo(Z.x, Z.y - 10 * m); c.moveTo(Z.x, Z.y + 10 * m); c.lineTo(Z.x, Z.y + 34 * m); c.stroke();
  };

  // ---- ⚽ Elfmeter: Blick vom Schützen aufs Tor; der Ball fliegt in eine Ecke, der Torwart hechtet
  MALER.spiel_elfmeter = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080, tb = w * 0.52, th = tb * 0.33, tx = (w - tb) / 2, tyU = h * 0.55, tyO = tyU - th;
    const z = retroZustand(c, "elfmeter", w, h, () => ({ schuss: null, takt: 1.2, tore: 0, gehalten: 0, netz: 0, jubel: [], tipp: 0 }));
    const dt = retroDt(z, t);
    if (!z.schuss) { z.takt -= dt; let ziel = null;
      if (selbst("spiel_elfmeter")) { if (SPIEL.tipp !== z.tipp) { z.tipp = SPIEL.tipp; ziel = [klemm((SPIEL.x - tx) / tb, -0.1, 1.1), klemm((tyU - SPIEL.y) / th, 0, 1.2)]; ton("spiel_elfmeter", "klack", { hoehe: 0.7 }); ton("spiel_elfmeter", "wisch"); } }
      else if (z.takt <= 0) ziel = [Math.random() * 1.0, Math.random() * 0.9];
      if (ziel) { const tw = Math.random() < 0.5 ? ziel[0] + (Math.random() - 0.5) * 0.35 : Math.random();
        z.schuss = { ziel, a: 0, kurve: (Math.random() - 0.5) * 0.3, tw: klemm(tw, 0, 1), twHoch: Math.random() * 0.8, ende: null }; } }
    else { const s = z.schuss; s.a += dt / (s.ende ? 1.6 : 0.75);
      if (s.a >= 1 && !s.ende) { const tw = s.tw, ab = Math.hypot((s.ziel[0] - tw) * tb, (s.ziel[1] - s.twHoch) * th);
        const drin = s.ziel[0] > 0.02 && s.ziel[0] < 0.98 && s.ziel[1] < 0.96;
        s.ende = drin && ab > th * 0.38 ? "tor" : drin ? "gehalten" : "vorbei"; s.a = 0;
        if (s.ende === "tor") { z.tore++; spielPunkt("spiel_elfmeter", 1, "level"); z.netz = 1; for (let i = 0; i < 60; i++) { const a = Math.random() * TAU; z.jubel.push({ x: w / 2, y: h * 0.3, vx: Math.cos(a) * 500 * m, vy: Math.sin(a) * 500 * m - 300 * m, f: hslHex(Math.random() * 360, 90, 60), l: 1.5 }); } }
        else if (s.ende === "gehalten") { z.gehalten++; ton("spiel_elfmeter", "treffer"); } else ton("spiel_elfmeter", "autsch"); }
      else if (s.ende && s.a >= 1) { z.schuss = null; z.takt = 0.8; } }
    z.netz = Math.max(0, z.netz - dt * 1.2);
    // zeichnen: Stadion bei Flutlicht
    feinHimmel(c, w, h, ["#050a1a", "#0e1838", "#1a2a48"]);
    for (let i = 0; i < 2; i++) { const x = i ? w * 0.9 : w * 0.1; c.fillStyle = "#2a3048"; c.fillRect(x - 4 * m, h * 0.05, 8 * m, h * 0.35);
      for (let j = 0; j < 8; j++) { c.fillStyle = "#fffbe8"; c.beginPath(); c.arc(x - 28 * m + (j % 4) * 19 * m, h * 0.05 + Math.floor(j / 4) * 19 * m, 7 * m, 0, TAU); c.fill(); }
      const g = c.createRadialGradient(x, h * 0.06, 0, x, h * 0.06, h * 0.5); g.addColorStop(0, "rgba(255,250,220,0.25)"); g.addColorStop(1, "rgba(255,250,220,0)"); c.fillStyle = g; c.fillRect(0, 0, w, h); }
    for (let i = 0; i < 260; i++) { c.fillStyle = hslHex(zufall(i, 471) * 360, 50, 35 + 20 * zufall(i, 472)); c.fillRect(zufall(i, 473) * w, h * (0.2 + zufall(i, 474) * 0.2) + Math.sin(t * 6 + i) * (z.netz > 0 ? 4 : 0.5) * m, 5 * m, 7 * m); }   // Zuschauer
    c.fillStyle = "#1c2a1e"; c.fillRect(0, h * 0.4, w, h * 0.04);
    const rasen = c.createLinearGradient(0, h * 0.44, 0, h); rasen.addColorStop(0, "#2e7d32"); rasen.addColorStop(1, "#43a047"); c.fillStyle = rasen; c.fillRect(0, h * 0.44, w, h);
    for (let i = 0; i < 8; i++) { c.fillStyle = i % 2 ? "rgba(255,255,255,0.04)" : "rgba(0,0,0,0.04)"; const y1 = h * 0.44 + (h * 0.56) * (i / 8) ** 1.5, y2 = h * 0.44 + (h * 0.56) * ((i + 1) / 8) ** 1.5; c.fillRect(0, y1, w, y2 - y1); }
    c.strokeStyle = "rgba(255,255,255,0.85)"; c.lineWidth = 3 * m; c.beginPath(); c.moveTo(0, tyU); c.lineTo(w, tyU); c.stroke();
    c.beginPath(); c.moveTo(tx - tb * 0.35, tyU); c.lineTo(tx - tb * 0.55, h * 0.78); c.lineTo(tx + tb * 1.55, h * 0.78); c.lineTo(tx + tb * 1.35, tyU); c.stroke();
    c.fillStyle = "#ffffff"; c.beginPath(); c.ellipse(w / 2, h * 0.86, 8 * m, 3 * m, 0, 0, TAU); c.fill();   // Elfmeterpunkt
    // Netz (beult bei Tor nach hinten)
    c.strokeStyle = "rgba(255,255,255,0.35)"; c.lineWidth = 1.2 * m; const beule = z.netz * 25 * m;
    for (let i = 0; i <= 20; i++) { const x = tx + tb * i / 20; c.beginPath(); c.moveTo(x, tyO); c.quadraticCurveTo(x, tyU - th / 2 - beule, x + (x - w / 2) * 0.02, tyU); c.stroke(); }
    for (let j = 0; j <= 7; j++) { const y = tyO + th * j / 7; c.beginPath(); c.moveTo(tx, y); c.quadraticCurveTo(w / 2, y - beule, tx + tb, y); c.stroke(); }
    // Torwart
    const s = z.schuss; let twx = 0.5, twy = 0, kipp = 0;
    if (s) { const q = s.ende ? 1 : klemm((s.a - 0.25) / 0.6, 0, 1); twx = 0.5 + (s.tw - 0.5) * q; twy = s.twHoch * q * 0.6; kipp = (s.tw - 0.5) * 2.2 * q; }
    const kx = tx + tb * twx, ky = tyU - th * 0.42 - twy * th;
    c.save(); c.translate(kx, ky); c.rotate(kipp);
    c.fillStyle = "#ff8a1a"; c.beginPath(); c.roundRect(-th * 0.09, -th * 0.2, th * 0.18, th * 0.36, 8 * m); c.fill();
    c.fillStyle = "#222"; c.fillRect(-th * 0.09, th * 0.14, th * 0.18, th * 0.1);
    c.strokeStyle = "#ff8a1a"; c.lineWidth = th * 0.06; c.lineCap = "round"; c.beginPath(); c.moveTo(-th * 0.08, -th * 0.15); c.lineTo(-th * 0.26, -th * 0.34); c.moveTo(th * 0.08, -th * 0.15); c.lineTo(th * 0.26, -th * 0.34); c.stroke();
    c.strokeStyle = "#1a1a1a"; c.beginPath(); c.moveTo(-th * 0.05, th * 0.22); c.lineTo(-th * 0.08, th * 0.42); c.moveTo(th * 0.05, th * 0.22); c.lineTo(th * 0.08, th * 0.42); c.stroke();
    c.fillStyle = "#f2c9a0"; c.beginPath(); c.arc(0, -th * 0.28, th * 0.08, 0, TAU); c.fill();
    c.fillStyle = "#ffffff"; [-1, 1].forEach(sei => { c.beginPath(); c.arc(sei * th * 0.27, -th * 0.36, th * 0.05, 0, TAU); c.fill(); });
    c.restore();
    // Pfosten
    c.strokeStyle = "#ffffff"; c.lineWidth = 9 * m; c.beginPath(); c.moveTo(tx, tyU); c.lineTo(tx, tyO); c.lineTo(tx + tb, tyO); c.lineTo(tx + tb, tyU); c.stroke();
    // Ball: von vorn unten ins Tor, kleiner werdend
    let bxp = w / 2, byp = h * 0.86, br = 34 * m;
    if (s) { const q = s.ende ? 1 : s.a, e = q, zx = tx + tb * s.ziel[0], zy = tyU - th * s.ziel[1];
      bxp = w / 2 + (zx - w / 2) * e + Math.sin(e * Math.PI) * s.kurve * tb; byp = h * 0.86 + (zy - h * 0.86) * e - Math.sin(e * Math.PI) * h * 0.06; br = 34 * m * (1 - e * 0.68);
      if (s.ende === "gehalten") { bxp = kx; byp = ky - th * 0.3; } else if (s.ende === "tor") { byp += Math.min(1, s.a * 3) * 10 * m; } else if (s.ende === "vorbei") { bxp += s.a * (s.ziel[0] < 0.5 ? -1 : 1) * 200 * m; byp -= s.a * 60 * m; } }
    c.fillStyle = "rgba(0,0,0,0.25)"; if (!s) { c.beginPath(); c.ellipse(bxp, byp + br * 0.9, br, br * 0.25, 0, 0, TAU); c.fill(); }
    c.fillStyle = "#ffffff"; c.beginPath(); c.arc(bxp, byp, br, 0, TAU); c.fill(); c.strokeStyle = "#222"; c.lineWidth = Math.max(1, br * 0.08); c.stroke();
    c.fillStyle = "#222"; for (let i = 0; i < 5; i++) { const a = i / 5 * TAU + t * (s && !s.ende ? 10 : 0); c.beginPath(); c.arc(bxp + Math.cos(a) * br * 0.55, byp + Math.sin(a) * br * 0.55, br * 0.18, 0, TAU); c.fill(); }
    c.beginPath(); c.arc(bxp, byp, br * 0.22, 0, TAU); c.fill();
    z.jubel = z.jubel.filter(q => { q.vy += 500 * m * dt; q.x += q.vx * dt; q.y += q.vy * dt; q.l -= dt; return q.l > 0; });
    z.jubel.forEach(q => { c.fillStyle = q.f; c.globalAlpha = klemm(q.l, 0, 1); c.fillRect(q.x, q.y, 8 * m, 5 * m); }); c.globalAlpha = 1;
  };

  // ---- 💣 Minenräumer: Felder aufdecken, Zahlen zeigen die Minen ringsum; die KI denkt logisch und rät nur, wenn sie muss
  MALER.spiel_minen = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080, SP = 26, ZE = 15, zg = Math.min(w * 0.92 / SP, h * 0.9 / ZE), fx = (w - SP * zg) / 2, fy = (h - ZE * zg) / 2;
    const z = retroZustand(c, "minen", w, h, () => ({ feld: null, takt: 0.5, ende: 0, knall: [], tipp: 0 }));
    const dt = retroDt(z, t);
    const nb = i => { const s = i % SP, r = (i - s) / SP, l = []; for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) { if (!a && !b) continue; const rr = r + a, ss = s + b; if (rr >= 0 && rr < ZE && ss >= 0 && ss < SP) l.push(rr * SP + ss); } return l; };
    if (!z.feld) { z.feld = Array.from({ length: SP * ZE }, () => ({ mine: false, offen: false, flagge: false, zahl: 0, seit: 0 })); z.gelegt = false; z.ende = 0; }
    const F = z.feld;
    const legen = erst => { const sicher = new Set([erst, ...nb(erst)]); let n = Math.round(SP * ZE * 0.16);
      while (n > 0) { const i = Math.floor(Math.random() * F.length); if (F[i].mine || sicher.has(i)) continue; F[i].mine = true; n--; }
      F.forEach((f, i) => { f.zahl = nb(i).filter(j => F[j].mine).length; }); z.gelegt = true; };
    const oeffnen = i => { if (!z.gelegt) legen(i); const st = [i]; let boom = false;
      while (st.length) { const j = st.pop(), f = F[j]; if (f.offen || f.flagge) continue; f.offen = true; f.seit = t; if (!f.mine) spielPunkt("spiel_minen", 1, false);
        if (f.mine) { boom = true; break; } if (!f.zahl) nb(j).forEach(k => { if (!F[k].offen) st.push(k); }); }
      if (boom) { z.ende = 4; ton("spiel_minen", "explosion", { groesse: 3 }); spielEnde("spiel_minen", false); F.forEach((f, j) => { if (f.mine) { f.offen = true; f.seit = t + Math.random() * 1.2; } });
        const s = i % SP, r = (i - s) / SP; for (let k = 0; k < 50; k++) { const a = Math.random() * TAU, v = Math.random() * 600 * m; z.knall.push({ x: fx + (s + 0.5) * zg, y: fy + (r + 0.5) * zg, vx: Math.cos(a) * v, vy: Math.sin(a) * v, l: 1 }); } }
      else if (F.every(f => f.mine || f.offen)) { z.ende = 3; spielPunkt("spiel_minen", 100, "level"); } };
    if (z.ende > 0) { z.ende -= dt; if (z.ende <= 0) z.feld = null; }
    else if (selbst("spiel_minen")) { if (SPIEL.tipp !== z.tipp) { z.tipp = SPIEL.tipp; const s = Math.floor((SPIEL.x - fx) / zg), r = Math.floor((SPIEL.y - fy) / zg); if (s >= 0 && s < SP && r >= 0 && r < ZE) { ton("spiel_minen", "tipp"); oeffnen(r * SP + s); } } }
    else { z.takt -= dt; if (z.takt <= 0) { z.takt = 0.09;   // KI: sichere Züge zuerst
      if (!z.gelegt) { oeffnen(Math.floor(ZE / 2) * SP + Math.floor(SP / 2)); }
      else { let tat = false;
        for (let i = 0; i < F.length && !tat; i++) { const f = F[i]; if (!f.offen || !f.zahl) continue; const um = nb(i), zu = um.filter(j => !F[j].offen && !F[j].flagge), fl = um.filter(j => F[j].flagge).length;
          if (!zu.length) continue;
          if (fl === f.zahl) { oeffnen(zu[0]); tat = true; } else if (fl + zu.length === f.zahl) { F[zu[0]].flagge = true; F[zu[0]].seit = t; tat = true; } }
        if (!tat) { const zu = F.map((f, i) => i).filter(i => !F[i].offen && !F[i].flagge); oeffnen(zu[Math.floor(Math.random() * zu.length)]); z.takt = 0.6; } } } }
    // zeichnen
    feinHimmel(c, w, h, ["#0d1424", "#152036", "#0d1424"]);
    const ZF = ["", "#5ab0ff", "#5ee08a", "#ff6a6a", "#b07cff", "#ffb03a", "#3fe0d0", "#ffffff", "#aaaaaa"];
    c.textAlign = "center"; c.textBaseline = "middle"; c.font = "bold " + Math.round(zg * 0.6) + "px sans-serif";
    F.forEach((f, i) => { const s = i % SP, r = (i - s) / SP, x = fx + s * zg, y = fy + r * zg;
      if (f.offen && t >= f.seit) { c.fillStyle = f.mine ? "#5a1a1a" : "#1a2438"; c.fillRect(x + 1, y + 1, zg - 2, zg - 2);
        if (f.mine) { c.fillStyle = "#111"; c.beginPath(); c.arc(x + zg / 2, y + zg / 2, zg * 0.28, 0, TAU); c.fill(); c.fillStyle = "#ff5a3a"; c.beginPath(); c.arc(x + zg * 0.42, y + zg * 0.42, zg * 0.08, 0, TAU); c.fill(); }
        else if (f.zahl) { c.fillStyle = ZF[f.zahl]; c.fillText(String(f.zahl), x + zg / 2, y + zg / 2 + 1); } }
      else { const g = c.createLinearGradient(x, y, x + zg, y + zg); g.addColorStop(0, "#4a5a86"); g.addColorStop(1, "#2c3a62"); c.fillStyle = g; c.fillRect(x + 1, y + 1, zg - 2, zg - 2);
        c.fillStyle = "rgba(255,255,255,0.15)"; c.fillRect(x + 1, y + 1, zg - 2, 2 * m);
        if (f.flagge) { c.fillStyle = "#ff3b3b"; c.beginPath(); c.moveTo(x + zg * 0.38, y + zg * 0.22); c.lineTo(x + zg * 0.75, y + zg * 0.38); c.lineTo(x + zg * 0.38, y + zg * 0.52); c.fill();
          c.fillStyle = "#ddd"; c.fillRect(x + zg * 0.35, y + zg * 0.2, zg * 0.06, zg * 0.6); } } });
    c.textAlign = "start"; c.textBaseline = "alphabetic";
    c.save(); c.globalCompositeOperation = "lighter";
    z.knall = z.knall.filter(q => { q.x += q.vx * dt; q.y += q.vy * dt; q.vx *= 1 - dt * 2; q.vy *= 1 - dt * 2; q.l -= dt; return q.l > 0; });
    z.knall.forEach(q => { c.fillStyle = "rgba(255," + Math.round(120 + 120 * q.l) + ",60," + q.l.toFixed(2) + ")"; c.beginPath(); c.arc(q.x, q.y, 8 * m * q.l + 2, 0, TAU); c.fill(); });
    c.restore();
  };

  // ---- 🔢 Sudoku: ein Rätsel entsteht, dann füllt sich Feld für Feld – zum Schluss leuchtet alles im Regenbogen
  MALER.spiel_sudoku = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080, gr = Math.min(w * 0.6, h * 0.86), zg = gr / 9, fx = (w - gr) / 2 - (selbst("spiel_sudoku") ? zg * 1.2 : 0), fy = (h - gr) / 2;
    const z = retroZustand(c, "sudoku", w, h, () => ({ loesung: null, feld: null, vorgabe: null, takt: 1, fertig: 0, wahl: -1, neu: {}, tipp: 0 }));
    const dt = retroDt(z, t);
    const passt = (f, i, v) => { const r = Math.floor(i / 9), s = i % 9, br = r - r % 3, bs = s - s % 3;
      for (let k = 0; k < 9; k++) { if (f[r * 9 + k] === v || f[k * 9 + s] === v || f[(br + Math.floor(k / 3)) * 9 + bs + k % 3] === v) return false; } return true; };
    if (!z.loesung) { const f = Array(81).fill(0);
      const fuellen = i => { if (i === 81) return true; const l = [1, 2, 3, 4, 5, 6, 7, 8, 9].sort(() => Math.random() - 0.5);
        for (const v of l) if (passt(f, i, v)) { f[i] = v; if (fuellen(i + 1)) return true; f[i] = 0; } return false; };
      fuellen(0); z.loesung = f.slice(); const r = f.slice(); const reihe = [...Array(81).keys()].sort(() => Math.random() - 0.5); reihe.slice(0, 46).forEach(i => { r[i] = 0; });
      z.feld = r; z.vorgabe = r.map(v => v > 0); z.fertig = 0; z.neu = {}; z.takt = 1.2; z.fehler = 0; }
    const F = z.feld;
    // 01.12.2026 (Papa: „ist eine Zahl fertig, soll sie rechts verschwinden“): alle 9 Stellen dieser Zahl richtig gefüllt
    const zahlFertig = v => z.loesung.every((l, i) => l !== v || F[i] === v);
    // 01.12.2026 (Papa: „Neu muss noch zu Sudoku“): 🔄 links unter dem Fehlerzähler (rechts Zahlenleiste, unten Schoner-Knöpfe)
    const kb = 270 * m, kh = 76 * m, kx = Math.max(10 * m, fx - 30 * m - kb), ky = fy + 150 * m;
    if (z.fertig > 0) { z.fertig += dt; if (z.fertig > 4) z.loesung = null; }
    else if (selbst("spiel_sudoku")) { if (SPIEL.tipp !== z.tipp) { z.tipp = SPIEL.tipp;
        if (aufNeuKnopf(kx, ky, kb, kh, m)) { ton("spiel_sudoku", "tipp"); z.loesung = null; z.wahl = -1; return; }
        const s = Math.floor((SPIEL.x - fx) / zg), r = Math.floor((SPIEL.y - fy) / zg);
        if (s >= 0 && s < 9 && r >= 0 && r < 9) { z.wahl = r * 9 + s; ton("spiel_sudoku", "tipp", { hoehe: 1.2 }); }
        const px = fx + gr + zg * 0.6, k = Math.floor((SPIEL.y - fy) / zg);
        if (SPIEL.x > px && SPIEL.x < px + zg && k >= 0 && k < 9 && z.wahl >= 0 && !z.vorgabe[z.wahl] && !zahlFertig(k + 1)) { if (F[z.wahl] !== k + 1 && k + 1 === z.loesung[z.wahl]) spielPunkt("spiel_sudoku", 5); else { ton("spiel_sudoku", "tipp", { hoehe: 0.7 }); if (F[z.wahl] !== k + 1) { z.fehler = (z.fehler || 0) + 1; z.fehlerT = t; } } /* 01.12.2026 Papa: „Fehler zählen“ */ F[z.wahl] = k + 1; z.neu[z.wahl] = t; } }
      if (F.every((v, i) => v === z.loesung[i])) z.fertig = 0.01; }
    else { z.takt -= dt; if (z.takt <= 0) { z.takt = 0.32;   // KI: Feld mit den wenigsten Möglichkeiten zuerst
      let best = -1, bn = 10; F.forEach((v, i) => { if (v) return; let n = 0; for (let k = 1; k <= 9; k++) if (passt(F, i, k)) n++; if (n < bn) { bn = n; best = i; } });
      if (best >= 0) { F[best] = z.loesung[best]; z.neu[best] = t; } else z.fertig = 0.01; } }
    // zeichnen
    feinHimmel(c, w, h, ["#101826", "#1a2438", "#101826"]);
    c.fillStyle = "#f7f3ea"; c.beginPath(); c.roundRect(fx - 8 * m, fy - 8 * m, gr + 16 * m, gr + 16 * m, 12 * m); c.fill();
    c.textAlign = "center"; c.textBaseline = "middle";
    // 01.12.2026 (Papa: „wenn ich eine Zahl im Spiel antippe, bitte alle der gleichen Zahl hervorheben“)
    const gleich = selbst("spiel_sudoku") && z.wahl >= 0 && !(z.fertig > 0) ? F[z.wahl] : 0;
    F.forEach((v, i) => { const r = Math.floor(i / 9), s = i % 9, x = fx + s * zg, y = fy + r * zg;
      if (z.fertig > 0) { const welle = mod((r + s) / 16 - z.fertig * 0.6, 1); c.fillStyle = "hsla(" + Math.round(welle * 360) + ",80%,70%,0.55)"; c.fillRect(x, y, zg, zg); }
      if (gleich && v === gleich) { c.fillStyle = "rgba(255,196,40,0.5)"; c.fillRect(x, y, zg, zg); }
      if (i === z.wahl) { c.fillStyle = "rgba(80,140,255,0.25)"; c.fillRect(x, y, zg, zg); }
      if (!v) return; const neu = z.neu[i] !== undefined ? klemm((t - z.neu[i]) / 0.3, 0, 1) : 1, gr2 = z.vorgabe[i] ? 1 : (1 + (1 - neu) * 0.6);
      if (z.neu[i] !== undefined && neu < 1) { c.fillStyle = "rgba(255,210,80," + (0.5 * (1 - neu)).toFixed(2) + ")"; c.fillRect(x, y, zg, zg); }
      c.font = (z.vorgabe[i] ? "bold " : "") + Math.round(zg * 0.58 * gr2) + "px sans-serif";
      c.fillStyle = z.vorgabe[i] ? "#1a2238" : v === z.loesung[i] ? "#2a6ad8" : "#d83a3a"; c.fillText(String(v), x + zg / 2, y + zg / 2 + 2 * m); });
    for (let k = 0; k <= 9; k++) { c.strokeStyle = k % 3 ? "rgba(26,34,56,0.3)" : "#1a2238"; c.lineWidth = k % 3 ? 1.2 * m : 3.5 * m;
      c.beginPath(); c.moveTo(fx + k * zg, fy); c.lineTo(fx + k * zg, fy + gr); c.moveTo(fx, fy + k * zg); c.lineTo(fx + gr, fy + k * zg); c.stroke(); }
    if (selbst("spiel_sudoku")) { const px = fx + gr + zg * 0.6; for (let k = 0; k < 9; k++) { if (z.loesung && zahlFertig(k + 1)) continue; c.fillStyle = gleich === k + 1 ? "#d89a10" : "#2a3a62"; c.beginPath(); c.roundRect(px, fy + k * zg + 3 * m, zg, zg - 6 * m, 8 * m); c.fill();
      c.fillStyle = "#ffffff"; c.font = "bold " + Math.round(zg * 0.5) + "px sans-serif"; c.fillText(String(k + 1), px + zg / 2, fy + k * zg + zg / 2); } }
    if (selbst("spiel_sudoku")) {   // 01.12.2026 (Papa: „Fehler zählen“): links neben dem Feld, kurz rot aufblinkend
      const blink = z.fehlerT !== undefined ? klemm(1 - (t - z.fehlerT) / 0.8, 0, 1) : 0, bx = fx - 30 * m, gross = 1 + blink * 0.35;
      c.textAlign = "right"; c.textBaseline = "top";
      c.fillStyle = "rgba(255,255,255,0.75)"; c.font = "bold " + Math.round(26 * m) + "px sans-serif"; c.fillText("Fehler", bx, fy);
      c.fillStyle = blink > 0 ? "#ff5a5a" : (z.fehler ? "#ff9b9b" : "#7be38f"); c.font = "bold " + Math.round(64 * m * gross) + "px sans-serif";
      c.fillText((z.fehler ? "❌ " : "✅ ") + (z.fehler || 0), bx, fy + 36 * m);
      neuKnopf(c, kx, ky, kb, kh, m);
    }
    c.textAlign = "start"; c.textBaseline = "alphabetic";
  };


  // ================= 26.11.2026 Spiele-Paket 4: Wendespiel, Minigolf, Bowling, Schiffe versenken, Spiralturm =================

  // ---- ⚫⚪ Wendespiel: wer einschließt, dreht die Steine des anderen um; Ecken sind Gold wert
  MALER.spiel_wende = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080, N = 8, zg = Math.min(w, h) * 0.105, bx = (w - N * zg) / 2, by = (h - N * zg) / 2;
    const z = retroZustand(c, "wende", w, h, () => ({ feld: null, dran: 1, takt: 0.8, dreh: {}, ende: 0, tipp: 0, passen: 0 }));
    const dt = retroDt(z, t);
    if (!z.feld) { z.feld = Array(64).fill(0); z.feld[27] = z.feld[36] = 2; z.feld[28] = z.feld[35] = 1; z.dran = 1; z.ende = 0; z.dreh = {}; z.passen = 0; }
    const F = z.feld, RI = [[-1, -1], [-1, 0], [-1, 1], [0, -1], [0, 1], [1, -1], [1, 0], [1, 1]];
    const fang = (f, i, v) => { if (f[i]) return []; const r = i >> 3, s = i & 7, raus = [];
      RI.forEach(([dr, ds]) => { const l = []; let rr = r + dr, ss = s + ds;
        while (rr >= 0 && rr < N && ss >= 0 && ss < N && f[rr * 8 + ss] === 3 - v) { l.push(rr * 8 + ss); rr += dr; ss += ds; }
        if (l.length && rr >= 0 && rr < N && ss >= 0 && ss < N && f[rr * 8 + ss] === v) raus.push(...l); }); return raus; };
    const WERT = [100, -20, 10, 5, 5, 10, -20, 100, -20, -50, -2, -2, -2, -2, -50, -20, 10, -2, 1, 1, 1, 1, -2, 10, 5, -2, 1, 0, 0, 1, -2, 5];
    const wert = i => { const r = i >> 3, s = i & 7, rr = r < 4 ? r : 7 - r, ss = s < 4 ? s : 7 - s; return WERT[rr * 8 + ss] !== undefined ? WERT[rr * 8 + ss] : WERT[ss * 8 + rr]; };
    const setzen = i => { const l = fang(F, i, z.dran); if (!l.length) return false; ton("spiel_wende", "holz", { hoehe: z.dran === 1 ? 1.2 : 0.95, anzahl: Math.min(4, 1 + l.length) }); F[i] = z.dran; z.dreh[i] = t; l.forEach((j, k) => { F[j] = z.dran; z.dreh[j] = t + 0.05 * (k + 1); }); z.dran = 3 - z.dran; z.takt = 0.9; z.passen = 0; return true; };
    if (z.ende > 0) { z.ende -= dt; if (z.ende <= 0) z.feld = null; }
    else { const moeglich = F.map((v, i) => i).filter(i => fang(F, i, z.dran).length);
      if (!moeglich.length) { z.passen++; z.dran = 3 - z.dran; if (z.passen >= 2) { z.ende = 4; const n = F.filter(v => v === 1).length; if (n > 32) spielPunkt("spiel_wende", n, "level"); else ton("spiel_wende", "ende"); } }
      else if (selbst("spiel_wende") && z.dran === 1) { if (SPIEL.tipp !== z.tipp) { z.tipp = SPIEL.tipp; const s = Math.floor((SPIEL.x - bx) / zg), r = Math.floor((SPIEL.y - by) / zg); if (s >= 0 && s < N && r >= 0 && r < N) setzen(r * 8 + s); } }
      else { z.takt -= dt; if (z.takt <= 0) { let best = moeglich[0], bw = -1e9; moeglich.forEach(i => { const v = wert(i) + fang(F, i, z.dran).length * 2 + Math.random() * 6; if (v > bw) { bw = v; best = i; } }); setzen(best); } } }
    // zeichnen
    feinHimmel(c, w, h, ["#0e1a12", "#14281a", "#0e1a12"]);
    c.fillStyle = "#3a2414"; c.beginPath(); c.roundRect(bx - zg * 0.4, by - zg * 0.4, N * zg + zg * 0.8, N * zg + zg * 0.8, 18 * m); c.fill();
    const g = c.createLinearGradient(bx, by, bx + N * zg, by + N * zg); g.addColorStop(0, "#1f8a4c"); g.addColorStop(1, "#146b38"); c.fillStyle = g; c.fillRect(bx, by, N * zg, N * zg);
    c.strokeStyle = "rgba(0,0,0,0.45)"; c.lineWidth = 2 * m; for (let k = 0; k <= N; k++) { c.beginPath(); c.moveTo(bx + k * zg, by); c.lineTo(bx + k * zg, by + N * zg); c.moveTo(bx, by + k * zg); c.lineTo(bx + N * zg, by + k * zg); c.stroke(); }
    [[2, 2], [2, 6], [6, 2], [6, 6]].forEach(([a, b]) => { c.fillStyle = "rgba(0,0,0,0.5)"; c.beginPath(); c.arc(bx + a * zg, by + b * zg, 5 * m, 0, TAU); c.fill(); });
    F.forEach((v, i) => { if (!v) return; const x = bx + (i & 7) * zg + zg / 2, y = by + (i >> 3) * zg + zg / 2, q = z.dreh[i] !== undefined ? klemm((t - z.dreh[i]) / 0.3, 0, 1) : 1;
      const sx = Math.abs(Math.cos(q * Math.PI)), zeigt = q < 0.5 ? 3 - v : v; if (t < (z.dreh[i] || 0)) return;
      c.save(); c.translate(x, y); c.scale(Math.max(0.05, q < 1 ? sx : 1), 1);
      c.fillStyle = "rgba(0,0,0,0.35)"; c.beginPath(); c.arc(2 * m, 4 * m, zg * 0.4, 0, TAU); c.fill();
      const sg = c.createRadialGradient(-zg * 0.12, -zg * 0.12, zg * 0.05, 0, 0, zg * 0.42); if (zeigt === 1) { sg.addColorStop(0, "#5a5a66"); sg.addColorStop(1, "#111116"); } else { sg.addColorStop(0, "#ffffff"); sg.addColorStop(1, "#cfcfd8"); }
      c.fillStyle = sg; c.beginPath(); c.arc(0, 0, zg * 0.4, 0, TAU); c.fill(); c.restore(); });
    if (z.ende > 0) { const s = F.filter(v => v === 1).length, w2 = F.filter(v => v === 2).length; const sieger = s === w2 ? 0 : s > w2 ? 1 : 2;
      F.forEach((v, i) => { if (v === sieger && mod(t * 3, 1) < 0.5) { c.strokeStyle = "#ffd23a"; c.lineWidth = 3 * m; c.beginPath(); c.arc(bx + (i & 7) * zg + zg / 2, by + (i >> 3) * zg + zg / 2, zg * 0.44, 0, TAU); c.stroke(); } }); }
  };

  // ---- ⛳ Minigolf: Bahn von oben mit Hindernissen und drehendem Balken; der Ball wird mit Gefühl eingelocht
  MALER.spiel_golf = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080, bw = w * 0.8, bh = h * 0.7, ox = (w - bw) / 2, oy = (h - bh) / 2, BR = 12 * m, LR = 22 * m;
    const z = retroZustand(c, "golf", w, h, () => ({ bahn: null, ball: null, ziel: null, takt: 1, schlaege: 0, fertig: 0, ziehen: false }));
    const dt = retroDt(z, t);
    const neu = () => { const hind = []; for (let i = 0; i < 4; i++) { const hx = ox + bw * (0.25 + Math.random() * 0.5), hy = oy + bh * (0.15 + Math.random() * 0.7);
        hind.push(Math.random() < 0.5 ? { x: hx - 15 * m, y: hy - 70 * m, b: 30 * m, h: 140 * m } : { x: hx - 70 * m, y: hy - 15 * m, b: 140 * m, h: 30 * m }); }
      z.bahn = { start: [ox + bw * 0.08, oy + bh * (0.2 + Math.random() * 0.6)], loch: [ox + bw * 0.92, oy + bh * (0.2 + Math.random() * 0.6)], hind, dreh: [ox + bw * 0.5, oy + bh * 0.5] };
      z.ball = { x: z.bahn.start[0], y: z.bahn.start[1], vx: 0, vy: 0, drin: 0 }; z.schlaege = 0; z.fertig = 0; z.takt = 1; };
    if (!z.bahn) neu();
    const B = z.bahn, balken = tt => { const a = tt * 0.9, l = bh * 0.22; return [[B.dreh[0] - Math.cos(a) * l, B.dreh[1] - Math.sin(a) * l], [B.dreh[0] + Math.cos(a) * l, B.dreh[1] + Math.sin(a) * l]]; };
    const schritt = (b, st, tt) => {   // Ball um st Sekunden weiter (Wände, Hindernisse, Balken, Loch)
      b.x += b.vx * st; b.y += b.vy * st; const reib = Math.max(0, 1 - 1.1 * st); b.vx *= reib; b.vy *= reib;
      if (b.x < ox + BR) { b.x = ox + BR; b.vx = Math.abs(b.vx) * 0.8; } if (b.x > ox + bw - BR) { b.x = ox + bw - BR; b.vx = -Math.abs(b.vx) * 0.8; }
      if (b.y < oy + BR) { b.y = oy + BR; b.vy = Math.abs(b.vy) * 0.8; } if (b.y > oy + bh - BR) { b.y = oy + bh - BR; b.vy = -Math.abs(b.vy) * 0.8; }
      B.hind.forEach(q => { const nx = klemm(b.x, q.x, q.x + q.b), ny = klemm(b.y, q.y, q.y + q.h), dx = b.x - nx, dy = b.y - ny, d = Math.hypot(dx, dy);
        if (d < BR && d > 0) { const ux = dx / d, uy = dy / d, v = b.vx * ux + b.vy * uy; if (v < 0) { b.vx -= 1.8 * v * ux; b.vy -= 1.8 * v * uy; } b.x = nx + ux * BR; b.y = ny + uy * BR; } });
      const [a1, a2] = balken(tt), lx = a2[0] - a1[0], ly = a2[1] - a1[1], u = klemm(((b.x - a1[0]) * lx + (b.y - a1[1]) * ly) / (lx * lx + ly * ly), 0, 1);
      const px = a1[0] + lx * u, py = a1[1] + ly * u, dx = b.x - px, dy = b.y - py, d = Math.hypot(dx, dy);
      if (d < BR + 5 * m && d > 0) { const ux = dx / d, uy = dy / d, v = b.vx * ux + b.vy * uy; if (v < 0) { b.vx -= 1.8 * v * ux; b.vy -= 1.8 * v * uy; } b.x = px + ux * (BR + 5 * m); b.y = py + uy * (BR + 5 * m); }
      const dl = Math.hypot(b.x - B.loch[0], b.y - B.loch[1]), sp = Math.hypot(b.vx, b.vy);
      if (dl < LR * 0.9 && sp < 700 * m) { b.drin = 1; b.vx = b.vy = 0; spielPunkt("spiel_golf", Math.max(1, 12 - z.schlaege * 2), "level"); b.x = B.loch[0]; b.y = B.loch[1]; }
      else if (dl < LR * 1.6) { b.vx += (B.loch[0] - b.x) * 3 * st; b.vy += (B.loch[1] - b.y) * 3 * st; } };
    const ruht = b => Math.hypot(b.vx, b.vy) < 6 * m;
    if (z.ball.drin) { z.fertig += dt; if (z.fertig > 2.2) z.bahn = null; }
    else if (ruht(z.ball)) { z.ball.vx = z.ball.vy = 0;
      if (selbst("spiel_golf")) { if (zielWerte(z, Math.atan2(B.loch[1] - z.ball.y, B.loch[0] - z.ball.x), 700 * m, -1e9, 1e9, 150 * m, 1500 * m, dt)) { z.ball.vx = Math.cos(z.zw) * z.zk; z.ball.vy = Math.sin(z.zw) * z.zk; z.schlaege++; ton("spiel_golf", "klack", { hoehe: 1.3 }); }
        else if (SPIEL.halten) z.ziehen = true; else if (z.ziehen) { z.ziehen = false; z.ball.vx = (z.ball.x - SPIEL.x) * 3; z.ball.vy = (z.ball.y - SPIEL.y) * 3; z.schlaege++; } }
      else { z.takt -= dt; if (z.takt <= 0) {   // KI: Schläge durchprobieren und den besten nehmen
        let best = null, bd = 1e9;
        for (let k = 0; k < 140; k++) { const a = Math.random() * TAU, v = (300 + Math.random() * 1100) * m, b = { x: z.ball.x, y: z.ball.y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, drin: 0 };
          let tt = t; for (let s = 0; s < 240 && !b.drin && !ruht(b); s++) { schritt(b, 1 / 40, tt); tt += 1 / 40; }
          const d = b.drin ? -1 : Math.hypot(b.x - B.loch[0], b.y - B.loch[1]); if (d < bd) { bd = d; best = [b.vx === 0 && b.drin ? Math.cos(a) * v : Math.cos(a) * v, Math.sin(a) * v]; } }
        z.ball.vx = best[0] * (1 + (Math.random() - 0.5) * 0.04); z.ball.vy = best[1] * (1 + (Math.random() - 0.5) * 0.04); z.schlaege++; z.takt = 0.9; z.ziel = Math.atan2(best[1], best[0]); } } }
    else for (let s = 0; s < 4; s++) schritt(z.ball, dt / 4, t);
    // zeichnen
    feinHimmel(c, w, h, ["#1d3a5a", "#2a5a7a", "#1d3a5a"]);
    for (let i = 0; i < 30; i++) { c.fillStyle = "rgba(40,90,50,0.5)"; c.beginPath(); c.arc(zufall(i, 481) * w, zufall(i, 482) * h, (20 + 40 * zufall(i, 483)) * m, 0, TAU); c.fill(); }
    c.fillStyle = "#5a3a22"; c.beginPath(); c.roundRect(ox - 16 * m, oy - 16 * m, bw + 32 * m, bh + 32 * m, 20 * m); c.fill();
    const gg = c.createLinearGradient(ox, oy, ox + bw, oy + bh); gg.addColorStop(0, "#3dbb5a"); gg.addColorStop(1, "#2a9a48"); c.fillStyle = gg; c.fillRect(ox, oy, bw, bh);
    for (let i = 0; i < 12; i++) { c.fillStyle = i % 2 ? "rgba(255,255,255,0.04)" : "rgba(0,0,0,0.03)"; c.fillRect(ox + i * bw / 12, oy, bw / 12, bh); }
    B.hind.forEach(q => { c.fillStyle = "#8a5a32"; c.fillRect(q.x, q.y, q.b, q.h); c.fillStyle = "rgba(255,255,255,0.2)"; c.fillRect(q.x, q.y, q.b, 4 * m); });
    const [a1, a2] = balken(t); c.strokeStyle = "#e04a4a"; c.lineWidth = 10 * m; c.lineCap = "round"; c.beginPath(); c.moveTo(a1[0], a1[1]); c.lineTo(a2[0], a2[1]); c.stroke();
    c.fillStyle = "#ffd23a"; c.beginPath(); c.arc(B.dreh[0], B.dreh[1], 12 * m, 0, TAU); c.fill();
    c.fillStyle = "#0d1a10"; c.beginPath(); c.arc(B.loch[0], B.loch[1], LR, 0, TAU); c.fill();
    c.strokeStyle = "#ffffff"; c.lineWidth = 3 * m; c.beginPath(); c.moveTo(B.loch[0], B.loch[1]); c.lineTo(B.loch[0], B.loch[1] - 90 * m); c.stroke();
    c.fillStyle = "#ff4a4a"; c.beginPath(); c.moveTo(B.loch[0], B.loch[1] - 90 * m); c.lineTo(B.loch[0] + 40 * m + Math.sin(t * 5) * 4 * m, B.loch[1] - 78 * m); c.lineTo(B.loch[0], B.loch[1] - 66 * m); c.fill();
    c.fillStyle = "rgba(255,255,255,0.35)"; c.beginPath(); c.arc(B.start[0], B.start[1], 16 * m, 0, TAU); c.fill();
    const b = z.ball; if (!b.drin || z.fertig < 0.3) { c.fillStyle = "rgba(0,0,0,0.3)"; c.beginPath(); c.arc(b.x + 3 * m, b.y + 4 * m, BR, 0, TAU); c.fill();
      c.fillStyle = "#ffffff"; c.beginPath(); c.arc(b.x, b.y, BR * (b.drin ? 1 - z.fertig * 2 : 1), 0, TAU); c.fill(); }
    if (ruht(b) && !b.drin && z.ziel !== null && !selbst("spiel_golf") && z.takt < 0.6) { c.strokeStyle = "rgba(255,255,255,0.5)"; c.setLineDash([6 * m, 8 * m]); c.lineWidth = 3 * m; c.beginPath(); c.moveTo(b.x, b.y); c.lineTo(b.x + Math.cos(z.ziel) * 80 * m, b.y + Math.sin(z.ziel) * 80 * m); c.stroke(); c.setLineDash([]); }
    if (selbst("spiel_golf") && !z.ziehen && ruht(b) && !b.drin && z.zw !== undefined) {   // Tasten-Zielhilfe: Pfeil, Länge = Kraft
      const l = z.zk * 0.18, ex = b.x + Math.cos(z.zw) * l, ey = b.y + Math.sin(z.zw) * l; c.strokeStyle = "rgba(255,255,255,0.85)"; c.lineWidth = 4 * m; c.setLineDash([8 * m, 6 * m]);
      c.beginPath(); c.moveTo(b.x, b.y); c.lineTo(ex, ey); c.stroke(); c.setLineDash([]); c.fillStyle = "#ffffff"; c.beginPath(); c.arc(ex, ey, 7 * m, 0, TAU); c.fill(); }
    if (selbst("spiel_golf") && z.ziehen) { c.strokeStyle = "rgba(255,255,255,0.7)"; c.lineWidth = 3 * m; c.beginPath(); c.moveTo(b.x, b.y); c.lineTo(b.x * 2 - SPIEL.x, b.y * 2 - SPIEL.y); c.stroke(); }
    for (let i = 0; i < z.schlaege; i++) { c.fillStyle = "rgba(255,255,255,0.8)"; c.beginPath(); c.arc(ox + 16 * m + i * 26 * m, oy - 40 * m, 8 * m, 0, TAU); c.fill(); }
    if (b.drin) { c.save(); c.globalCompositeOperation = "lighter"; for (let i = 0; i < 12; i++) { const a = i / 12 * TAU + z.fertig, r = z.fertig * 160 * m; memorySymbol(c, "stern", B.loch[0] + Math.cos(a) * r, B.loch[1] + Math.sin(a) * r, 10 * m, "rgba(255,230,90," + klemm(1 - z.fertig / 2, 0, 1).toFixed(2) + ")"); } c.restore(); }
  };

  // ---- 🎳 Bowling: Kugel rollt mit leichtem Effet die Bahn hinunter, Pins fliegen durcheinander
  MALER.spiel_bowling = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080, L = 18, B = 1.05, KR = 0.11, PR = 0.06;   // Bahn in Metern: 18 lang, 1,05 breit
    const z = retroZustand(c, "bowling", w, h, () => ({ pins: null, kugel: null, wurf: 0, takt: 1.2, stand: 0, tipp: 0, zielX: 0, emo: [] }));
    // 30.11.2026 (Wunsch Sohn: „viel mehr Emojis“): aufsteigende Emojis, höchstens 12 gleichzeitig, je ~1,2 s (Kiosk-Leistung)
    // vorne = true: bx/by sind Anteile des Bildes (groß in der Mitte, für Strike/Spare/Rinne) – sonst Bahn-Meter (an den Pins)
    const emoji = (zeichen, bx, by, gross, vorne) => { if (z.emo.length >= 12) z.emo.shift(); z.emo.push({ e: zeichen, x: bx, y: by, a: 0, g: gross || 1, v: !!vorne, dx: (Math.random() - 0.5) * 0.6 }); };
    const dt = retroDt(z, t);
    const aufstellen = () => { z.pins = []; for (let r = 0; r < 4; r++) for (let k = 0; k <= r; k++) z.pins.push({ x: (k - r / 2) * 0.3, y: L - 1.2 + r * 0.26, vx: 0, vy: 0, um: 0, kipp: 0, ri: 0 }); };
    if (!z.pins) { aufstellen(); z.wurf = 0; }
    // 30.11.2026 (Wunsch Sohn: „nicht nur gerade – mit Spin und schräg“): Bildschirmpunkt → Bahn (Umkehr von proj unten),
    // damit ein gerader Wisch vom Rand auch gerade wirft (Perspektive) und ein Tipp genau dort zielt, wo der Finger ist.
    const zuBahn = (sx, sy) => { const s = klemm((sy + 0.2 * h) / (1.22 * h), 0.05, 1); return [(sx - w / 2) / (w * 0.55 * s), (1 / s - 1) / 0.1]; };
    const wurfAus = sp => {   // Fingerweg → { x0, vx, spin } oder null (nach unten / zu flach)
      if (!sp || sp.length < 2) return null;
      const a = sp[0], e = sp[sp.length - 1], dxs = e[0] - a[0], dys = a[1] - e[1];
      if (!(dys > 0.4 * Math.abs(dxs)) || !(dys > 20)) return null;
      const ax = zuBahn(a[0], a[1])[0];
      // Zielhilfe (Gate 1/2): ein senkrechter Wisch am Rand zielt leicht zur Mitte (Korrektur −(sx0−w/2)/(sy0+0,2h)),
      // sonst ginge er durch die Perspektive in die Rinne – kinderfreundlich gewollt; 0,045 → Rinne aus der Mitte erst ab ~30°
      const vxW = 9 * 0.045 * klemm(dxs / dys - (a[0] - w / 2) / (a[1] + 0.2 * h), -0.8, 0.8);
      let lang = 0; for (let i = 1; i < sp.length; i++) lang += Math.hypot(sp[i][0] - sp[i - 1][0], sp[i][1] - sp[i - 1][1]);
      let rest = 0, q = a; for (let i = sp.length - 1; i > 0; i--) { rest += Math.hypot(sp[i][0] - sp[i - 1][0], sp[i][1] - sp[i - 1][1]); if (rest >= 0.3 * lang) { q = sp[i - 1]; break; } }
      let spin = 0;   // Drall: knickt das letzte Wegstück (30 % der Länge) gegenüber der Sehne ab, biegt die Kugel dorthin
      if (Math.hypot(e[0] - q[0], e[1] - q[1]) >= 20) { let d = Math.atan2(e[0] - q[0], q[1] - e[1]) - Math.atan2(dxs, dys);
        d = Math.atan2(Math.sin(d), Math.cos(d)); spin = klemm(d * 0.25, -0.12, 0.12); }   // höchstens ~0,23 m Kurve (im Browser abgestimmt)
      return { x0: klemm(ax, -0.4, 0.4), vx: vxW, spin };
    };
    if (!z.kugel) { z.takt -= dt; let los = null;
      if (selbst("spiel_bowling")) {
        z.zielX = Number.isFinite(SPIEL.x) && Number.isFinite(SPIEL.y) ? klemm(zuBahn(SPIEL.x, SPIEL.y)[0], -0.4, 0.4) : 0;   /* ±0,4 = nie schon in der Wand */
        z.vorschau = SPIEL.halten ? wurfAus(SPIEL.spur) : null;
        if (SPIEL.wisch) { const wurf = SPIEL.wisch !== "u" ? wurfAus(SPIEL.spur) : null;
          if (wurf) los = [wurf.x0, wurf.spin, wurf.vx]; else if (SPIEL.wisch === "o") los = [z.zielX, 0, 0];   // ↑-Taste / kurze Spur: gerade
          SPIEL.wisch = null; }
        if (!los && SPIEL.tipp !== z.tipp) los = [z.zielX, SPIEL.knopf.drall_l ? -0.12 : SPIEL.knopf.drall_r ? 0.12 : 0, 0];   // 🎮 L1/R1 = Kurve
        if (los) { z.tipp = SPIEL.tipp; SPIEL.spur = []; z.vorschau = null; ton("spiel_bowling", "wisch", { richtung: "runter" }); } }
      else { z.zielX = Math.sin(t * 1.3) * 0.3; if (z.takt <= 0) { const steh = z.pins.filter(q => !q.um), mx = steh.length ? steh.reduce((a, q) => a + q.x, 0) / steh.length : 0;
        los = [klemm(mx * 0.4 + 0.12 + (Math.random() - 0.5) * 0.12, -0.4, 0.4), -0.08 - Math.random() * 0.08]; } }
      if (los) z.kugel = { x: los[0], y: 0.5, vx: los[2] || 0, vy: 9, spin: los[1], dreh: 0, zeit: 0, rinne: 0 }; }
    else { const k = z.kugel, n = 6; k.zeit += dt;
      if (selbst("spiel_bowling")) { z.tipp = SPIEL.tipp; SPIEL.wisch = null; if (!SPIEL.halten) SPIEL.spur = []; }   // Gate 2 (B): alte Spur nicht für ↑ nachnutzen   // Gate 1 (30.11.): Tippen/Wischen während des Rollens verfällt
      for (let s = 0; s < n; s++) { const st = dt / n;
        if (!k.rinne) k.vx += k.spin * (k.y / L) * 4 * st;
        k.x += k.vx * st; k.y += k.vy * st; k.dreh += k.vy * st * 3;
        // 30.11.2026 (Gate 1): echte Rinne – einmal drin, bleibt die Kugel dort und trifft keinen Pin mehr (vorher räumte
        // die Wandkugel die äußeren Pins ab; und die Wandbremse je Teilschritt ließ das Spiel hängen)
        if (!k.rinne && Math.abs(k.x) > B / 2 - KR) { k.rinne = 1; ton("spiel_bowling", "wisch", { richtung: "runter" }); emoji("😱", 0.5 + Math.sign(k.x) * 0.3, 0.55, 2.2, true); }
        if (k.rinne) { k.x = Math.sign(k.x) * (B / 2 + 0.1); k.vx = 0; }
        const alle = [k, ...z.pins];
        z.pins.forEach(q => { if (q.vx || q.vy) { q.x += q.vx * st; q.y += q.vy * st; q.vx *= 1 - 1.5 * st; q.vy *= 1 - 1.5 * st; q.ri += (Math.hypot(q.vx, q.vy)) * st * 4; } });
        for (let i = k.rinne ? 1 : 0; i < alle.length; i++) for (let j = i + 1; j < alle.length; j++) { const a = alle[i], b = alle[j], ra = a === k ? KR : PR, rb = PR;
          const dx = b.x - a.x, dy = b.y - a.y, d = Math.hypot(dx, dy); if (!(d <= ra + rb) || d === 0) continue;
          const nx = dx / d, ny = dy / d, v = (a.vx - b.vx) * nx + (a.vy - b.vy) * ny; if (v <= 0) continue;
          const ma = a === k ? 7 : 1.5, mb = 1.5, imp = 2 * v / (ma + mb);
          a.vx -= imp * mb * nx; a.vy -= imp * mb * ny; b.vx += imp * ma * nx; b.vy += imp * ma * ny;
          [a, b].forEach(q => { if (q !== k && !q.um) { q.um = 1; q.kipp = Math.atan2(q.vy, q.vx); ton("spiel_bowling", "holz", { hoehe: 1.5 + Math.random() * 0.4 });
            if (Math.random() < 0.6) emoji(Math.random() < 0.5 ? "💥" : "✨", q.x, q.y, 0.8); } }); }
        k.vy = Math.max(k.vy, 3);   // Kugel bleibt nie stehen
      }
      z.pins.forEach(q => { if (q.um && q.um < 2) q.um = Math.min(2, q.um + dt * 4); });
      if (k.y > L + 1 || k.zeit > 10 || !Number.isFinite(k.y)) { z.kugel = null;   // Sicherung: Wurf endet immer
        z.takt = 1.4; z.wurf++;
        const umgefallen = z.pins.filter(q => q.um).length; spielPunkt("spiel_bowling", umgefallen, umgefallen === z.pins.length ? "gross" : (umgefallen ? "punkt" : false), { stufe: umgefallen });
        if (umgefallen === 10 && z.wurf === 1) ["🎳", "🔥", "⭐", "🤩", "🔥", "⭐"].forEach((e, i) => emoji(e, 0.2 + i * 0.12, 0.5 + (i % 2) * 0.12, 2.4, true));   // Strike
        else if (umgefallen > 0 && umgefallen === z.pins.length && z.wurf === 2) ["🙌", "🎉", "👏"].forEach((e, i) => emoji(e, 0.35 + i * 0.15, 0.5, 2.2, true));   // Spare
        else if (umgefallen >= 7) emoji("😎", 0.5, 0.5, 2.2, true);
        else if (umgefallen >= 1) emoji(umgefallen >= 4 ? "👍" : "🙂", 0.5, 0.5, 1.8, true);
        else if (!k.rinne) emoji("😅", 0.5, 0.5, 2, true);
        if (z.wurf >= 2 || umgefallen === z.pins.length) { z.stand = umgefallen === 10 && z.wurf === 1 ? 2 : 0; z.pins = null; }
        else z.pins = z.pins.filter(q => !q.um); } }
    // zeichnen: Bahn in Zentralperspektive
    const vx = w / 2, vy = -h * 0.2, hb = h * 1.02;
    const proj = (x, y) => { const s = 1 / (1 + y * 0.1); return [vx + x * w * 0.55 * s, vy + (hb - vy) * s, s]; };
    feinHimmel(c, w, h, ["#0b0820", "#1a1236", "#2a1a40"]);
    for (let i = 0; i < 9; i++) { const x = mod(i / 9 + t * 0.03, 1) * w; c.fillStyle = "hsla(" + (i * 40) + ",80%,60%,0.08)"; c.fillRect(x, 0, w / 18, h * 0.5); }
    const ecke = [proj(-B / 2 - 0.25, 0), proj(B / 2 + 0.25, 0), proj(B / 2 + 0.25, L + 1), proj(-B / 2 - 0.25, L + 1)];
    c.fillStyle = "#1a1a26"; c.beginPath(); ecke.forEach(([x, y], i) => i ? c.lineTo(x, y) : c.moveTo(x, y)); c.fill();
    const bahn = [proj(-B / 2, 0), proj(B / 2, 0), proj(B / 2, L + 1), proj(-B / 2, L + 1)];
    const hg = c.createLinearGradient(0, hb, 0, vy); hg.addColorStop(0, "#d9a466"); hg.addColorStop(1, "#8a5a2c"); c.fillStyle = hg; c.beginPath(); bahn.forEach(([x, y], i) => i ? c.lineTo(x, y) : c.moveTo(x, y)); c.fill();
    c.strokeStyle = "rgba(90,50,20,0.35)"; c.lineWidth = 1; for (let i = 1; i < 12; i++) { const x = -B / 2 + B * i / 12, [x1, y1] = proj(x, 0), [x2, y2] = proj(x, L + 1); c.beginPath(); c.moveTo(x1, y1); c.lineTo(x2, y2); c.stroke(); }
    for (let i = -3; i <= 3; i++) { const [x, y, s] = proj(i * 0.13, 4.5); c.fillStyle = "#6a2a1a"; c.beginPath(); c.moveTo(x, y - 18 * s * m); c.lineTo(x + 7 * s * m, y); c.lineTo(x - 7 * s * m, y); c.fill(); }   // Pfeile
    const pinsSort = (z.pins || []).slice().sort((a, b) => b.y - a.y);
    const pin = q => { const [x, y, s] = proj(q.x, q.y), ph = 0.38 * w * 0.55 * s, pb = PR * w * 0.55 * s;
      c.save(); c.translate(x, y); if (q.um) c.rotate((q.kipp > -Math.PI / 2 && q.kipp < Math.PI / 2 ? 1 : -1) * Math.min(1, q.um - 1 + 0.001 > 0 ? 1 : q.um) * 1.4);
      c.fillStyle = "#f8f8f8"; c.beginPath(); c.moveTo(-pb * 0.6, 0); c.bezierCurveTo(-pb * 1.3, -ph * 0.4, -pb * 0.3, -ph * 0.6, -pb * 0.45, -ph * 0.8);
      c.arc(0, -ph * 0.85, pb * 0.5, Math.PI, 0); c.bezierCurveTo(pb * 0.3, -ph * 0.6, pb * 1.3, -ph * 0.4, pb * 0.6, 0); c.closePath(); c.fill();
      c.fillStyle = "#d62a2a"; c.fillRect(-pb * 0.45, -ph * 0.68, pb * 0.9, ph * 0.05); c.fillRect(-pb * 0.5, -ph * 0.6, pb * 1, ph * 0.04); c.restore(); };
    let kugelGemalt = false;
    pinsSort.forEach(q => { if (z.kugel && !kugelGemalt && z.kugel.y > q.y) { kugelZ(); kugelGemalt = true; } pin(q); });
    function kugelZ() { const k = z.kugel, [x, y, s] = proj(k.x, k.y), r = KR * w * 0.55 * s;
      c.fillStyle = "rgba(0,0,0,0.3)"; c.beginPath(); c.ellipse(x, y, r, r * 0.3, 0, 0, TAU); c.fill();
      const g = c.createRadialGradient(x - r * 0.3, y - r * 1.3, r * 0.1, x, y - r, r); g.addColorStop(0, "#8ab4ff"); g.addColorStop(1, "#1a3a9a"); c.fillStyle = g; c.beginPath(); c.arc(x, y - r, r, 0, TAU); c.fill();
      c.fillStyle = "#0a1030"; [0, 1, 2].forEach(i => { const a = k.dreh + i * 0.5; if (Math.sin(a) > 0) { c.beginPath(); c.arc(x + Math.cos(i * 0.9) * r * 0.25, y - r - Math.cos(a) * r * 0.5, r * 0.1, 0, TAU); c.fill(); } }); }
    if (z.kugel && !kugelGemalt) kugelZ();
    if (!z.kugel && !z.vorschau) { const [x, y, s] = proj(z.zielX, 0.6); c.strokeStyle = "rgba(255,255,255,0.5)"; c.lineWidth = 3 * m; c.setLineDash([10 * m, 10 * m]); const [x2, y2] = proj(z.zielX, 10); c.beginPath(); c.moveTo(x, y); c.lineTo(x2, y2); c.stroke(); c.setLineDash([]); }
    if (selbst("spiel_bowling") && !z.kugel) { c.fillStyle = "rgba(255,255,255,0.85)"; c.font = "bold " + Math.round(36 * m) + "px sans-serif"; c.textAlign = "center";   // 30.11. (Papa: „Bowling geht nicht“)
      c.fillText("👆 Tippen = gerade · schräg wischen = schräg · am Ende abknicken = Kurve", w / 2, h * 0.94); c.textAlign = "start";
      const v = z.vorschau;   // Vorschau beim Wischen: dieselbe Rechnung wie der Wurf (x = x0 + vx·t + spin·t³/3, t = y/9)
      if (v) { c.strokeStyle = "rgba(255,230,90,0.9)"; c.lineWidth = 4 * m; c.setLineDash([12 * m, 10 * m]); c.beginPath();
        let rinneX = null;   // wie im Wurf: einmal in der Rinne, bleibt die Linie dort
        for (let i = 0; i <= 24; i++) { const y = 0.5 + i / 24 * (L - 1.5), tt = (y - 0.5) / 9;
          let x = v.x0 + v.vx * tt + v.spin * tt * tt * tt / 3; if (rinneX === null && Math.abs(x) > B / 2 - KR) rinneX = Math.sign(x) * (B / 2 + 0.1);
          if (rinneX !== null) x = rinneX; const [px, py] = proj(x, y); if (i) c.lineTo(px, py); else c.moveTo(px, py); }
        c.stroke(); c.setLineDash([]); } }
    if (z.emo.length) { c.save(); c.textAlign = "center"; c.textBaseline = "middle";   // Emojis steigen auf und verblassen
      z.emo = z.emo.filter(q => (q.a += dt) < 1.2);
      z.emo.forEach(q => { const [ex, ey, es] = q.v ? [q.x * w + q.dx * q.a * 80 * m, q.y * h, 1] : proj(q.x + q.dx * q.a, q.y); c.globalAlpha = klemm(1.4 - q.a, 0, 1);
        c.font = Math.round(70 * m * q.g * Math.max(es, 0.7) * (1 + q.a * 0.4)) + "px sans-serif"; c.fillText(q.e, ex, ey - q.a * 160 * m); });
      c.restore(); }
    if (z.stand > 0) { z.stand -= dt; c.fillStyle = "rgba(255,220,80," + Math.min(1, z.stand).toFixed(2) + ")"; c.font = "bold " + Math.round(120 * m) + "px sans-serif"; c.textAlign = "center"; c.fillText("STRIKE!", w / 2, h * 0.3); c.textAlign = "start"; }
  };

  // ---- 🚢 Schiffe versenken: zwei Flotten, abwechselnd wird geschossen – Wassersäulen, Treffer brennen
  const SCHIFFE = [5, 4, 3, 3, 2];
  MALER.spiel_schiffe = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080, N = 10, zg = Math.min(w * 0.042, h * 0.07), ab = zg * 2, gx = [w / 2 - ab / 2 - N * zg, w / 2 + ab / 2], gy = (h - N * zg) / 2 + zg * 0.4;
    const z = retroZustand(c, "schiffe", w, h, () => ({ seiten: null, dran: 0, takt: 1, effekte: [], ende: 0, tipp: 0 }));
    const dt = retroDt(z, t);
    const flotte = () => { const f = Array(N * N).fill(-1), schiffe = [];
      SCHIFFE.forEach((l, nr) => { for (let v = 0; v < 500; v++) { const quer = Math.random() < 0.5, r = Math.floor(Math.random() * (quer ? N : N - l + 1)), s = Math.floor(Math.random() * (quer ? N - l + 1 : N));
        const z2 = []; for (let k = 0; k < l; k++) z2.push(quer ? r * N + s + k : (r + k) * N + s);
        if (z2.every(i => { const rr = Math.floor(i / N), ss = i % N; for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) { const r2 = rr + a, s2 = ss + b; if (r2 >= 0 && r2 < N && s2 >= 0 && s2 < N && f[r2 * N + s2] >= 0) return false; } return true; })) {
          z2.forEach(i => { f[i] = nr; }); schiffe.push({ zellen: z2, quer, sink: false }); break; } } });
      return { f, schiffe, schuss: Array(N * N).fill(0), jagd: [] }; };
    if (!z.seiten) { z.seiten = [flotte(), flotte()]; z.dran = 0; z.ende = 0; }
    const schiessen = (ziel, i) => { const S = z.seiten[ziel]; if (S.schuss[i]) return false; const r = Math.floor(i / N), s = i % N, x = gx[ziel] + s * zg + zg / 2, y = gy + r * zg + zg / 2;
      if (S.f[i] >= 0) { S.schuss[i] = 2; if (ziel === 1) spielPunkt("spiel_schiffe", 10, "explosion", { groesse: 1 }); else ton("spiel_schiffe", "treffer"); const sch = S.schiffe[S.f[i]]; z.effekte.push({ x, y, art: "knall", a: 0 });
        if (sch.zellen.every(j => S.schuss[j] === 2)) { sch.sink = true; ton("spiel_schiffe", "explosion", { groesse: ziel === 1 ? 3 : 2 }); S.jagd = S.jagd.filter(j => !sch.zellen.includes(j)); }
        else [[-1, 0], [1, 0], [0, -1], [0, 1]].forEach(([a, b]) => { const r2 = r + a, s2 = s + b; if (r2 >= 0 && r2 < N && s2 >= 0 && s2 < N && !S.schuss[r2 * N + s2]) S.jagd.push(r2 * N + s2); });
        if (S.schiffe.every(q => q.sink)) { z.ende = 4; if (ziel === 1) spielPunkt("spiel_schiffe", 100, "level"); else spielEnde("spiel_schiffe"); } }
      else { S.schuss[i] = 1; ton("spiel_schiffe", "gluck", { hoehe: 0.7 }); z.effekte.push({ x, y, art: "platsch", a: 0 }); z.dran = 1 - z.dran; }
      z.takt = 0.55; return true; };
    if (z.ende > 0) { z.ende -= dt; if (z.ende <= 0) z.seiten = null; }
    else { const ziel = 1 - z.dran, S = z.seiten[ziel];
      if (selbst("spiel_schiffe") && z.dran === 0) { if (SPIEL.tipp !== z.tipp) { z.tipp = SPIEL.tipp; const s = Math.floor((SPIEL.x - gx[1]) / zg), r = Math.floor((SPIEL.y - gy) / zg); if (s >= 0 && s < N && r >= 0 && r < N) schiessen(1, r * N + s); } }
      else { z.takt -= dt; if (z.takt <= 0) { let i = null; while (S.jagd.length && i === null) { const j = S.jagd.pop(); if (!S.schuss[j]) i = j; }
        if (i === null) { const frei = S.schuss.map((v, k) => k).filter(k => !S.schuss[k] && (Math.floor(k / N) + k % N) % 2 === 0); const l = frei.length ? frei : S.schuss.map((v, k) => k).filter(k => !S.schuss[k]); i = l[Math.floor(Math.random() * l.length)]; }
        schiessen(ziel, i); } } }
    // zeichnen: Meer bei Dämmerung
    feinHimmel(c, w, h, ["#0a1a30", "#0e2a48", "#0a1a30"]);
    for (let i = 0; i < 40; i++) { const y = zufall(i, 491) * h, x = mod(zufall(i, 492) * w + t * 10 * m, w); c.strokeStyle = "rgba(120,180,255,0.1)"; c.lineWidth = 2 * m; c.beginPath(); c.moveTo(x, y); c.quadraticCurveTo(x + 20 * m, y - 6 * m, x + 40 * m, y); c.stroke(); }
    [0, 1].forEach(sei => { const S = z.seiten[sei], x0 = gx[sei];
      c.fillStyle = "rgba(20,70,130,0.6)"; c.fillRect(x0, gy, N * zg, N * zg);
      for (let r = 0; r < N; r++) for (let s = 0; s < N; s++) { const wl = Math.sin(t * 2 + r * 0.7 + s * 0.5) * 0.06; c.fillStyle = "rgba(60,140,220," + (0.15 + wl).toFixed(2) + ")"; c.fillRect(x0 + s * zg + 1, gy + r * zg + 1, zg - 2, zg - 2); }
      S.schiffe.forEach(q => { if (sei === 1 && !q.sink && !selbst("spiel_schiffe") === false) return;
        const a = q.zellen[0], e = q.zellen[q.zellen.length - 1], x1 = x0 + (a % N) * zg, y1 = gy + Math.floor(a / N) * zg, x2 = x0 + (e % N) * zg + zg, y2 = gy + Math.floor(e / N) * zg + zg;
        c.fillStyle = q.sink ? "#3a2a2a" : "#7a8698"; c.beginPath(); c.roundRect(x1 + 4 * m, y1 + 4 * m, x2 - x1 - 8 * m, y2 - y1 - 8 * m, zg * 0.4); c.fill();
        c.fillStyle = q.sink ? "#2a1a1a" : "#5a6678"; const cx = (x1 + x2) / 2, cy = (y1 + y2) / 2; c.fillRect(cx - zg * 0.2, cy - zg * 0.2, zg * 0.4, zg * 0.4); });
      S.schuss.forEach((v, i) => { if (!v) return; const x = x0 + (i % N) * zg + zg / 2, y = gy + Math.floor(i / N) * zg + zg / 2;
        if (v === 1) { c.strokeStyle = "rgba(255,255,255,0.6)"; c.lineWidth = 2 * m; c.beginPath(); c.arc(x, y, zg * 0.18, 0, TAU); c.stroke(); }
        else { c.fillStyle = "#ff5a2a"; c.beginPath(); c.arc(x, y, zg * 0.22, 0, TAU); c.fill();
          for (let k = 0; k < 3; k++) { const f = mod(t * 1.5 + k / 3 + i * 0.13, 1); c.fillStyle = "rgba(255," + Math.round(200 - 150 * f) + ",60," + (1 - f).toFixed(2) + ")"; c.beginPath(); c.arc(x + Math.sin(i + k) * 4 * m, y - f * zg * 0.9, zg * 0.16 * (1 - f * 0.5), 0, TAU); c.fill(); } } });
      c.strokeStyle = sei === 1 - z.dran && !z.ende ? "#ffd23a" : "rgba(160,200,255,0.5)"; c.lineWidth = 3 * m; c.strokeRect(x0, gy, N * zg, N * zg);
      c.fillStyle = sei ? "rgba(255,140,100,0.9)" : "rgba(120,220,255,0.9)"; c.beginPath(); c.arc(x0 + N * zg / 2, gy - zg * 0.9, zg * 0.35, 0, TAU); c.fill(); });
    z.effekte = z.effekte.filter(e => (e.a += dt * 1.4) < 1);
    z.effekte.forEach(e => { if (e.art === "platsch") { c.strokeStyle = "rgba(200,230,255," + (1 - e.a).toFixed(2) + ")"; c.lineWidth = 3 * m; c.beginPath(); c.arc(e.x, e.y, zg * (0.2 + e.a * 0.9), 0, TAU); c.stroke();
        for (let k = 0; k < 5; k++) { c.fillStyle = "rgba(220,240,255," + (1 - e.a).toFixed(2) + ")"; c.beginPath(); c.arc(e.x + (k - 2) * 5 * m, e.y - Math.sin(e.a * Math.PI) * zg * (1 + (k % 2) * 0.5), 3 * m, 0, TAU); c.fill(); } }
      else { const g = c.createRadialGradient(e.x, e.y, 0, e.x, e.y, zg * 1.6 * e.a + 1); g.addColorStop(0, "rgba(255,240,180," + (1 - e.a).toFixed(2) + ")"); g.addColorStop(1, "rgba(255,80,20,0)"); c.fillStyle = g; c.beginPath(); c.arc(e.x, e.y, zg * 1.6 * e.a + 1, 0, TAU); c.fill(); } });
  };

  // ---- 🌀 Spiralturm: eine Kugel hüpft auf Ringen; der Turm dreht sich, bis die Lücke unter ihr ist – rote Stücke meiden
  MALER.spiel_helix = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080, R = Math.min(w, h) * 0.28, ab = h * 0.16, mx = w / 2, BR = 24 * m;
    const z = retroZustand(c, "helix", w, h, () => ({ ringe: [], dreh: 0, dv: 0, y: 0, vy: 0, kam: 0, ende: 0, klecks: [], startX: null }));
    const dt = retroDt(z, t);
    const ring = i => { const luecke = Math.random() * TAU, rot = []; if (i > 2 && Math.random() < 0.6) rot.push(luecke + 1.6 + Math.random() * (TAU - 3.2)); return { luecke, breit: 0.9 + Math.random() * 0.3, rot, weg: 0 }; };
    if (!z.ringe.length) { for (let i = 0; i < 60; i++) z.ringe.push(ring(i)); z.y = -ab * 0.5; z.vy = 0; z.kam = 0; z.ende = 0; z.dreh = 0; }
    const winkelDiff = (a, b) => { let d = mod(a - b + Math.PI, TAU) - Math.PI; return d; };
    const vorne = Math.PI / 2;   // die Kugel springt vorne (unten im Bild) auf den Ringen
    if (z.ende > 0) { z.ende -= dt; if (z.ende <= 0) z.ringe = []; }
    else {
      const naechst = z.ringe.findIndex((q, i) => !q.weg && (i + 1) * ab > z.y);
      if (selbst("spiel_helix")) { if (SPIEL.halten) { if (z.startX === null) z.startX = SPIEL.x; z.dreh += (SPIEL.x - z.startX) * 0.008; z.startX = SPIEL.x; } else z.startX = null; }
      else if (naechst >= 0) { const q = z.ringe[naechst], ziel = vorne - q.luecke - q.breit / 2; const d = winkelDiff(ziel, z.dreh); z.dreh += klemm(d, -dt * 4.5, dt * 4.5); }
      z.vy += 2600 * m * dt; z.y += z.vy * dt;
      z.ringe.forEach((q, i) => { const ry = (i + 1) * ab; if (q.weg || z.y + BR < ry || z.y + BR - z.vy * dt > ry + 2) return;
        const a = mod(vorne - z.dreh - q.luecke, TAU);
        if (a < q.breit) { q.weg = 1; spielPunkt("spiel_helix", 1); for (let k = 0; k < 14; k++) z.klecks.push({ x: mx + (Math.random() - 0.5) * R * 1.6, y: ry, vx: (Math.random() - 0.5) * 600 * m, vy: -Math.random() * 400 * m, l: 1, f: hslHex((i * 25) % 360, 70, 60) }); return; }
        if (q.rot.some(r => Math.abs(winkelDiff(vorne - z.dreh, r)) < 0.22)) { z.ende = 2; spielLeben("spiel_helix"); for (let k = 0; k < 40; k++) { const wi = Math.random() * TAU; z.klecks.push({ x: mx, y: z.y, vx: Math.cos(wi) * 500 * m, vy: Math.sin(wi) * 500 * m, l: 1, f: "#ff3b3b" }); } return; }
        z.y = ry - BR; z.vy = -Math.sqrt(2 * 2600 * m * ab * 0.55); ton("spiel_helix", "plopp", { hoehe: 0.75 }); });
      if (z.y > (z.ringe.length - 2) * ab) z.ende = 2;
      z.kam += (Math.max(z.kam, z.y - h * 0.35) - z.kam) * Math.min(1, dt * 6);
    }
    // zeichnen
    feinHimmel(c, w, h, ["#1a1240", "#3a1a5a", "#0a1a3a"]);
    const sy = y => y - z.kam;
    const saeule = () => { c.fillStyle = "#e6e0ff"; c.fillRect(mx - R * 0.18, 0, R * 0.36, h); c.fillStyle = "rgba(0,0,0,0.12)"; c.fillRect(mx + R * 0.05, 0, R * 0.13, h); };
    const stueck = (i, q, vorn) => { const ry = sy((i + 1) * ab); if (ry < -ab || ry > h + ab || q.weg) return;
      for (let k = 0; k < 48; k++) { const a0 = k / 48 * TAU, a = a0 + z.dreh, s = Math.sin(a); if ((s > 0) !== vorn) continue;
        const rel = mod(a0 - q.luecke, TAU); if (rel < q.breit) continue;
        const rot = q.rot.some(r => Math.abs(winkelDiff(a0, r)) < 0.22);
        const x1 = mx + Math.cos(a) * R, y1 = ry + Math.sin(a) * R * 0.32, a2 = a + TAU / 48, x2 = mx + Math.cos(a2) * R, y2 = ry + Math.sin(a2) * R * 0.32;
        const xi1 = mx + Math.cos(a) * R * 0.2, yi1 = ry + Math.sin(a) * R * 0.065, xi2 = mx + Math.cos(a2) * R * 0.2, yi2 = ry + Math.sin(a2) * R * 0.065;
        c.fillStyle = rot ? "#ff3b4e" : hslHex((i * 25) % 360, 70, 45 + 15 * s); c.beginPath(); c.moveTo(xi1, yi1); c.lineTo(x1, y1); c.lineTo(x2, y2); c.lineTo(xi2, yi2); c.closePath(); c.fill();
        if (vorn) { c.fillStyle = rot ? "#a01a2a" : hslHex((i * 25) % 360, 70, 30); c.beginPath(); c.moveTo(x1, y1); c.lineTo(x2, y2); c.lineTo(x2, y2 + 14 * m); c.lineTo(x1, y1 + 14 * m); c.closePath(); c.fill(); } } };
    z.ringe.forEach((q, i) => stueck(i, q, false));   // 26.11.2026 (Meldung „Stange steht dahinter“): hintere Ringhälften,
    saeule();                                          // dann die Säule, dann die vorderen Hälften – die Säule führt durch die Scheiben
    z.ringe.forEach((q, i) => stueck(i, q, true));
    if (!(z.ende > 0 && z.ende < 1.9)) { const by = sy(z.y), bx = mx, bz = vorne; void bz;
      c.fillStyle = "rgba(0,0,0,0.2)"; c.beginPath(); c.ellipse(bx, by + R * 0.3 + BR, BR, BR * 0.3, 0, 0, TAU); c.fill();
      const g = c.createRadialGradient(bx - BR * 0.3, by + R * 0.3 - BR * 0.3, BR * 0.1, bx, by + R * 0.3, BR); g.addColorStop(0, "#ffffff"); g.addColorStop(1, "#ff9a2a"); c.fillStyle = g;
      c.beginPath(); c.arc(bx, by + R * 0.3, BR, 0, TAU); c.fill(); }
    z.klecks = z.klecks.filter(q => { q.vy += 1500 * m * dt; q.x += q.vx * dt; q.y += q.vy * dt; q.l -= dt; return q.l > 0; });
    z.klecks.forEach(q => { c.fillStyle = q.f; c.globalAlpha = klemm(q.l, 0, 1); c.beginPath(); c.arc(q.x, sy(q.y) + R * 0.3, 6 * m, 0, TAU); c.fill(); }); c.globalAlpha = 1;
  };


  // ================= 26.11.2026 Spiele-Paket 5: Steinschleuder, Lichter aus, Farb-Echo, Kisten schieben, Flipper =================

  // ---- 🎯 Steinschleuder: Kanonenkugeln auf Türme aus Holz- und Steinkisten; oben wackeln grüne Würfel, die herunter müssen
  MALER.spiel_schleuder = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080, bs = 52 * m, boden = h * 0.86, gx0 = w * 0.55, SP = Math.floor(w * 0.4 / bs), g = 1500 * m, kx = w * 0.12, ky = boden - 60 * m;
    const z = retroZustand(c, "schleuder", w, h, () => ({ gitter: null, kugel: null, takt: 1.4, truemmer: [], puff: [], ende: 0, ziehen: false }));
    const dt = retroDt(z, t);
    if (!z.gitter) { z.gitter = []; for (let s = 0; s < SP; s++) { const col = [], hoehe = (s % 3 === 1) ? 0 : 2 + Math.floor(Math.random() * 5);
        for (let r = 0; r < hoehe; r++) col.push({ art: Math.random() < 0.3 ? "stein" : "holz", hp: 1, dy: 0 }); if (hoehe && Math.random() < 0.6) col.push({ art: "ziel", hp: 1, dy: 0 }); z.gitter.push(col); }
      if (!z.gitter.some(col => col.some(q => q.art === "ziel"))) z.gitter[0].push({ art: "ziel", hp: 1, dy: 0 }); z.ende = 0; z.takt = 1.2; }
    const G = z.gitter, zelle = (s, r) => [gx0 + s * bs, boden - (r + 1) * bs];
    const ziele = () => { const l = []; G.forEach((col, s) => col.forEach((q, r) => { if (q.art === "ziel") l.push([s, r]); })); return l; };
    if (!z.kugel && !z.ende) { z.takt -= dt; let v = null;
      if (selbst("spiel_schleuder")) { if (zielWerte(z, -0.75, 1150 * m, -1.45, -0.05, 400 * m, 2300 * m, dt)) { v = [Math.cos(z.zw) * z.zk, Math.sin(z.zw) * z.zk]; ton("spiel_schleuder", "wisch"); }
        else if (SPIEL.halten) z.ziehen = true; else if (z.ziehen) { z.ziehen = false; v = [(kx - SPIEL.x) * 4, (ky - SPIEL.y) * 4]; } }
      else if (z.takt <= 0) { const l = ziele(); if (l.length) { const [s, r] = l[Math.floor(Math.random() * l.length)], [zx, zy] = zelle(s, r), dx = zx + bs / 2 - kx, dy = zy + bs / 2 - ky, T = 0.9 + Math.random() * 0.5;
          v = [dx / T * (1 + (Math.random() - 0.5) * 0.08), (dy - 0.5 * g * T * T) / T]; } }
      if (v) z.kugel = { x: kx, y: ky, vx: v[0], vy: v[1], zeit: 0 }; }
    else if (z.kugel) { const k = z.kugel; for (let n = 0; n < 4; n++) { const st = dt / 4; k.vy += g * st; k.x += k.vx * st; k.y += k.vy * st;
        const s = Math.floor((k.x - gx0) / bs), r = Math.floor((boden - k.y) / bs);
        if (s >= 0 && s < SP && r >= 0 && G[s][r]) {   // Einschlag: Kisten im Umkreis fliegen weg, Steine brauchen Wucht
          ton("spiel_schleuder", "holz", { anzahl: 3, hoehe: 0.9 });
          for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) { const col = G[s + a]; if (!col || !col[r + b]) continue; const q = col[r + b];
            if (q.art === "stein" && (Math.abs(a) + Math.abs(b) > 1 || Math.hypot(k.vx, k.vy) < 900 * m)) continue;
            const [x, y] = zelle(s + a, r + b); z.truemmer.push({ x: x + bs / 2, y: y + bs / 2, vx: k.vx * 0.3 + a * 200 * m + (Math.random() - 0.5) * 200 * m, vy: -300 * m - Math.random() * 300 * m, d: 0, dd: (Math.random() - 0.5) * 10, art: q.art });
            if (q.art === "ziel") spielPunkt("spiel_schleuder", 50, "gross");
            if (q.art === "ziel") for (let i = 0; i < 16; i++) { const wi = Math.random() * TAU; z.puff.push({ x: x + bs / 2, y: y + bs / 2, vx: Math.cos(wi) * 250 * m, vy: Math.sin(wi) * 250 * m, l: 1 }); }
            q.weg = true; }
          G.forEach(col => { const rest = []; col.forEach((q, i) => { if (!q.weg) { q.dy += (i - rest.length) * bs; rest.push(q); } }); col.length = 0; col.push(...rest); });
          k.vx *= -0.25; k.vy *= 0.3; }
        if (k.y > boden - 14 * m) { k.y = boden - 14 * m; k.vy *= -0.35; k.vx *= 0.7; } }
      k.zeit += dt; if (k.zeit > 3 || k.x > w + 50) { z.kugel = null; z.takt = 1.1; if (!ziele().length) z.ende = 2.5; } }
    if (z.ende > 0) { z.ende -= dt; if (z.ende <= 0) z.gitter = null; }
    G.forEach(col => col.forEach(q => { q.dy = Math.max(0, q.dy - dt * 900 * m); }));
    // zeichnen
    feinHimmel(c, w, h, ["#5a8fd8", "#9cc8f0", "#f5e2b8"]);
    feinHuegel(c, w, h, 0, h * 0.18, 0.9, "#7aa860", boden + 10 * m); feinHuegel(c, w, h, w * 0.4, h * 0.1, 1.7, "#5c8f48", boden + 10 * m);
    c.fillStyle = "#4a7a38"; c.fillRect(0, boden, w, h - boden); c.fillStyle = "#6a4a2a"; c.fillRect(0, boden + 16 * m, w, h);
    G.forEach((col, s) => col.forEach((q, r) => { const [x, y0] = zelle(s, r), y = y0 - q.dy;
      if (q.art === "ziel") { const wack = Math.sin(t * 5 + s) * 0.08; c.save(); c.translate(x + bs / 2, y + bs); c.rotate(wack);
        c.fillStyle = "#5ee06a"; c.beginPath(); c.roundRect(-bs * 0.42, -bs * 0.84, bs * 0.84, bs * 0.84, 10 * m); c.fill(); c.strokeStyle = "#2a8a3a"; c.lineWidth = 3 * m; c.stroke();
        c.fillStyle = "#ffffff"; [-1, 1].forEach(e => { c.beginPath(); c.arc(e * bs * 0.16, -bs * 0.52, bs * 0.12, 0, TAU); c.fill(); });
        c.fillStyle = "#111"; [-1, 1].forEach(e => { c.beginPath(); c.arc(e * bs * 0.16 + Math.sin(t * 2) * 2 * m, -bs * 0.52, bs * 0.06, 0, TAU); c.fill(); });
        c.strokeStyle = "#111"; c.lineWidth = 2.5 * m; c.beginPath(); c.arc(0, -bs * 0.3, bs * 0.12, 0.2, Math.PI - 0.2); c.stroke(); c.restore(); }
      else { c.fillStyle = q.art === "stein" ? "#8a8e98" : "#c88a4a"; c.fillRect(x + 1, y + 1, bs - 2, bs - 2);
        c.strokeStyle = q.art === "stein" ? "#5a5e68" : "#8a5a2a"; c.lineWidth = 3 * m; c.strokeRect(x + 3 * m, y + 3 * m, bs - 6 * m, bs - 6 * m);
        if (q.art === "holz") { c.beginPath(); c.moveTo(x + 3 * m, y + 3 * m); c.lineTo(x + bs - 3 * m, y + bs - 3 * m); c.stroke(); } } }));
    z.truemmer = z.truemmer.filter(q => { q.vy += g * dt; q.x += q.vx * dt; q.y += q.vy * dt; q.d += q.dd * dt; return q.y < h + bs; });
    z.truemmer.forEach(q => { c.save(); c.translate(q.x, q.y); c.rotate(q.d); c.fillStyle = q.art === "stein" ? "#8a8e98" : q.art === "ziel" ? "#5ee06a" : "#c88a4a"; c.fillRect(-bs * 0.4, -bs * 0.4, bs * 0.8, bs * 0.8); c.restore(); });
    z.puff = z.puff.filter(q => { q.x += q.vx * dt; q.y += q.vy * dt; q.l -= dt * 1.5; return q.l > 0; });
    z.puff.forEach(q => { c.fillStyle = "rgba(255,255,255," + (q.l * 0.8).toFixed(2) + ")"; c.beginPath(); c.arc(q.x, q.y, 14 * m * (1.5 - q.l), 0, TAU); c.fill(); });
    if (selbst("spiel_schleuder") && !z.kugel && z.zw !== undefined) bahnVorschau(c, kx, ky, Math.cos(z.zw) * z.zk, Math.sin(z.zw) * z.zk, g, m, boden);
    const winkel = z.kugel ? Math.atan2(z.kugel.vy, z.kugel.vx) : (selbst("spiel_schleuder") && z.zw !== undefined ? z.zw : -0.6);   // Kanone
    c.save(); c.translate(kx, ky); c.rotate(Math.max(-1.4, Math.min(0, winkel))); c.fillStyle = "#2a2a36"; c.beginPath(); c.roundRect(-10 * m, -16 * m, 90 * m, 32 * m, 8 * m); c.fill(); c.restore();
    c.fillStyle = "#6a3a1a"; c.beginPath(); c.arc(kx, ky + 24 * m, 30 * m, 0, TAU); c.fill(); c.fillStyle = "#3a1a0a"; c.beginPath(); c.arc(kx, ky + 24 * m, 10 * m, 0, TAU); c.fill();
    if (z.kugel) { c.fillStyle = "#1a1a22"; c.beginPath(); c.arc(z.kugel.x, z.kugel.y, 14 * m, 0, TAU); c.fill(); c.fillStyle = "rgba(255,255,255,0.4)"; c.beginPath(); c.arc(z.kugel.x - 4 * m, z.kugel.y - 4 * m, 4 * m, 0, TAU); c.fill(); }
  };

  // ---- 💡 Lichter aus: jeder Tipp schaltet eine Lampe und ihre vier Nachbarn um – am Ende sollen alle aus sein
  MALER.spiel_lichter = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080, N = 5, zg = Math.min(w, h) * 0.15, fx = (w - N * zg) / 2, fy = (h - N * zg) / 2;
    const z = retroZustand(c, "lichter", w, h, () => ({ an: null, loesung: [], takt: 1.2, fertig: 0, wellen: [], tipp: 0 }));
    const dt = retroDt(z, t);
    const druecken = i => { const r = Math.floor(i / N), s = i % N; [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1]].forEach(([a, b]) => { const rr = r + a, ss = s + b; if (rr >= 0 && rr < N && ss >= 0 && ss < N) z.an[rr * N + ss] ^= 1; });
      z.wellen.push({ i, a: 0 }); };
    if (!z.an) { z.an = Array(N * N).fill(0); z.loesung = []; const n = 5 + Math.floor(Math.random() * 6); while (z.loesung.length < n) { const i = Math.floor(Math.random() * N * N); if (!z.loesung.includes(i)) z.loesung.push(i); }
      z.loesung.forEach(druecken); z.wellen = []; z.loesung.sort(() => Math.random() - 0.5); z.fertig = 0; z.takt = 1.5; }
    if (z.fertig > 0) { z.fertig += dt; if (z.fertig > 3) z.an = null; }
    else if (selbst("spiel_lichter")) { if (SPIEL.tipp !== z.tipp) { z.tipp = SPIEL.tipp; const s = Math.floor((SPIEL.x - fx) / zg), r = Math.floor((SPIEL.y - fy) / zg); if (s >= 0 && s < N && r >= 0 && r < N) { druecken(r * N + s); ton("spiel_lichter", "tipp", { hoehe: 0.8 + ((r + s) % 5) * 0.12 }); } } if (z.an.every(v => !v)) { z.fertig = 0.01; spielPunkt("spiel_lichter", 50, "level"); } }
    else { z.takt -= dt; if (z.takt <= 0) { z.takt = 0.8; if (z.loesung.length) druecken(z.loesung.shift()); if (z.an.every(v => !v)) z.fertig = 0.01; } }
    // zeichnen
    feinHimmel(c, w, h, ["#0a0a18", "#141430", "#0a0a18"]);
    c.fillStyle = "#1a1a30"; c.beginPath(); c.roundRect(fx - 20 * m, fy - 20 * m, N * zg + 40 * m, N * zg + 40 * m, 24 * m); c.fill();
    c.save(); c.globalCompositeOperation = "lighter";
    z.an && z.an.forEach((v, i) => { const x = fx + (i % N) * zg + zg / 2, y = fy + Math.floor(i / N) * zg + zg / 2, f = z.fertig > 0 ? "hsla(" + Math.round((i * 15 + z.fertig * 200) % 360) + ",90%,60%," : "rgba(255,210,90,";
      if (v || z.fertig > 0) { const gl = c.createRadialGradient(x, y, 0, x, y, zg * 0.75); gl.addColorStop(0, f + "0.55)"); gl.addColorStop(1, f + "0)"); c.fillStyle = gl; c.fillRect(x - zg, y - zg, zg * 2, zg * 2); } });
    c.restore();
    z.an && z.an.forEach((v, i) => { const x = fx + (i % N) * zg + zg / 2, y = fy + Math.floor(i / N) * zg + zg / 2;
      const g = c.createRadialGradient(x - zg * 0.1, y - zg * 0.12, zg * 0.05, x, y, zg * 0.38);
      if (v) { g.addColorStop(0, "#fffbe0"); g.addColorStop(0.5, "#ffd25a"); g.addColorStop(1, "#d8901a"); } else { g.addColorStop(0, "#4a4a66"); g.addColorStop(1, "#22223a"); }
      c.fillStyle = g; c.beginPath(); c.arc(x, y, zg * 0.36, 0, TAU); c.fill(); c.strokeStyle = "rgba(255,255,255,0.15)"; c.lineWidth = 2 * m; c.stroke(); });
    z.wellen = z.wellen.filter(q => (q.a += dt * 2.5) < 1);
    z.wellen.forEach(q => { const x = fx + (q.i % N) * zg + zg / 2, y = fy + Math.floor(q.i / N) * zg + zg / 2; c.strokeStyle = "rgba(255,255,255," + (1 - q.a).toFixed(2) + ")"; c.lineWidth = 3 * m; c.beginPath(); c.arc(x, y, zg * (0.4 + q.a * 0.9), 0, TAU); c.stroke(); });
  };

  // 27.11.2026 (Papa: „Farb-Echo braucht vier Töne“): jedes Feld hat seinen Ton, Fehler = tiefes Brummen. Nur wenn wirklich jemand spielt – im Schoner-Demo bleibt es still.
  // 29.11.2026 (Spiel-Töne): eigene Tonfolge G-C-E-A (C-Dur-Pentatonik, kein Nachbau eines bekannten Merkspiels) und warmer
  // Glocken-Klang aus spiel_toene.js – damit gelten Schalter „🎵 Spiel-Töne“, Modul „Stimme“ und Ruhezeit auch hier.
  const ECHO_TOENE = [392.0, 261.63, 329.63, 440.0];   // grün, rot, gelb, blau
  function echoTon(freq, dauer, art) {
    if (IM_WORKER || !self.SPIELTON) return;
    try { SPIELTON.note(freq, dauer, { art: art === "sawtooth" ? "brumm" : "glocke" }); } catch (e) { /* ohne Ton weiterspielen */ }
  }

  // ---- 🎵 Farb-Echo: vier Farbfelder leuchten in einer Folge auf, die jede Runde länger wird – dann wird sie nachgespielt
  MALER.spiel_echo = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080, R = Math.min(w, h) * 0.38, mx = w / 2, my = h / 2;
    const F = [["#2ecc71", "#a8ffc8"], ["#e74c3c", "#ffb3a8"], ["#f1c40f", "#fff3a0"], ["#3498db", "#b3dcff"]];
    const z = retroZustand(c, "echo", w, h, () => ({ folge: [], phase: "zeigen", pos: 0, takt: 1.2, leucht: [0, 0, 0, 0], fehler: 0, hand: { x: mx, y: my }, grenze: 6 + Math.floor(Math.random() * 8), tipp: 0 }));
    const dt = retroDt(z, t);
    const ich = selbst("spiel_echo");   // 27.11.: wer selbst spielt, beginnt frisch – die erste Folge wird hörbar vorgespielt
    if (ich && !z.ich) { z.folge = []; z.tipp = SPIEL.tipp; } z.ich = ich;
    const feld = (x, y) => { const d = Math.hypot(x - mx, y - my); if (d < R * 0.3 || d > R) return -1; const a = Math.atan2(y - my, x - mx); return a < -Math.PI / 2 ? 2 : a < 0 ? 0 : a < Math.PI / 2 ? 1 : 3; };
    const mitte = k => { const a = [-Math.PI / 4, Math.PI / 4, -Math.PI * 3 / 4, Math.PI * 3 / 4][k]; return [mx + Math.cos(a) * R * 0.65, my + Math.sin(a) * R * 0.65]; };
    z.leucht = z.leucht.map(v => Math.max(0, v - dt * 3));
    if (!z.folge.length) { z.folge = [Math.floor(Math.random() * 4)]; z.phase = "zeigen"; z.pos = 0; z.takt = 1; }
    z.takt -= dt;
    const druecken = k => { z.leucht[k] = 1; if (selbst("spiel_echo")) echoTon(ECHO_TOENE[k], 0.32);
      if (k === z.folge[z.pos]) { z.pos++; if (z.pos >= z.folge.length) { spielPunkt("spiel_echo", z.folge.length * 10); z.folge.push(Math.floor(Math.random() * 4)); z.phase = "zeigen"; z.pos = 0; z.takt = 1.1; } }
      else { z.fehler = 1.5; z.phase = "fehler"; z.takt = 1.6; if (selbst("spiel_echo")) echoTon(65.41, 0.9, "sawtooth"); spielEnde("spiel_echo"); } };
    if (z.phase === "fehler") { z.fehler -= dt; if (z.takt <= 0) { z.folge = []; z.grenze = 6 + Math.floor(Math.random() * 8); } }
    else if (z.phase === "zeigen") { if (z.takt <= 0) { if (z.pos < z.folge.length) { z.leucht[z.folge[z.pos]] = 1; if (selbst("spiel_echo")) echoTon(ECHO_TOENE[z.folge[z.pos]], Math.max(0.25, 0.5 - z.folge.length * 0.02)); z.pos++; z.takt = Math.max(0.3, 0.6 - z.folge.length * 0.02); } else { z.phase = "nach"; z.pos = 0; z.takt = 0.6; } } }
    else if (selbst("spiel_echo")) { if (SPIEL.tipp !== z.tipp) { z.tipp = SPIEL.tipp; const k = feld(SPIEL.x, SPIEL.y); if (k >= 0) druecken(k); } }
    else { const k = z.folge[z.pos], [zx, zy] = mitte(k); z.hand.x += (zx - z.hand.x) * Math.min(1, dt * 8); z.hand.y += (zy - z.hand.y) * Math.min(1, dt * 8);
      if (z.takt <= 0) { const falsch = z.folge.length >= z.grenze && z.pos === z.folge.length - 1; druecken(falsch ? (k + 1 + Math.floor(Math.random() * 3)) % 4 : k); z.takt = 0.45; } }
    // zeichnen
    feinHimmel(c, w, h, ["#0e0e1c", "#1a1a30", "#0e0e1c"]);
    c.fillStyle = "#222236"; c.beginPath(); c.arc(mx, my, R * 1.06, 0, TAU); c.fill();
    [[2, -Math.PI, -Math.PI / 2], [0, -Math.PI / 2, 0], [1, 0, Math.PI / 2], [3, Math.PI / 2, Math.PI]].forEach(([k, a1, a2]) => {
      const l = z.leucht[k], fe = z.phase === "fehler" && mod(t * 6, 1) < 0.5;
      c.fillStyle = fe ? "#5a1a1a" : F[k][0]; c.globalAlpha = 0.35 + 0.65 * l; c.beginPath(); c.arc(mx, my, R, a1 + 0.04, a2 - 0.04); c.arc(mx, my, R * 0.32, a2 - 0.12, a1 + 0.12, true); c.closePath(); c.fill(); c.globalAlpha = 1;
      if (l > 0) { c.save(); c.globalCompositeOperation = "lighter"; const [x, y] = mitte(k), g = c.createRadialGradient(x, y, 0, x, y, R * 0.7); g.addColorStop(0, F[k][1] + Math.round(l * 150).toString(16).padStart(2, "0")); g.addColorStop(1, F[k][1] + "00");
        c.fillStyle = g; c.fillRect(x - R, y - R, R * 2, R * 2); c.restore(); } });
    c.fillStyle = "#111122"; c.beginPath(); c.arc(mx, my, R * 0.3, 0, TAU); c.fill();
    c.fillStyle = "#ffffff"; c.font = "bold " + Math.round(R * 0.22) + "px sans-serif"; c.textAlign = "center"; c.textBaseline = "middle"; c.fillText(String(z.folge.length), mx, my + 2 * m); c.textAlign = "start"; c.textBaseline = "alphabetic";
    if (z.phase === "nach" && !selbst("spiel_echo")) { const H = z.hand; c.fillStyle = "rgba(255,255,255,0.9)"; c.beginPath(); c.arc(H.x, H.y, 16 * m, 0, TAU); c.fill(); c.strokeStyle = "rgba(0,0,0,0.4)"; c.lineWidth = 3 * m; c.stroke(); }
  };

  // ---- 📦 Kisten schieben: der Lagerarbeiter schiebt alle Kisten auf die markierten Plätze (nur schieben, nie ziehen)
  MALER.spiel_kisten = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080, SP = 11, ZE = 8, zg = Math.min(w * 0.8 / SP, h * 0.82 / ZE), fx = (w - SP * zg) / 2, fy = (h - ZE * zg) / 2;
    const z = retroZustand(c, "kisten", w, h, () => ({ level: null, plan: [], takt: 1, fertig: 0, schritt: null, tipp: 0 }));
    const dt = retroDt(z, t);
    const RI = { r: [1, 0], l: [-1, 0], u: [0, 1], o: [0, -1] }, GEGEN = { r: "l", l: "r", u: "o", o: "u" };
    const bauen = () => {   // rückwärts erzeugen: Kisten stehen auf den Zielen, der Arbeiter zieht sie zufällig weg → Lösung = Rückweg
      for (let v = 0; v < 40; v++) {
        const wand = new Set(); for (let s = 0; s < SP; s++) { wand.add(s + ",0"); wand.add(s + "," + (ZE - 1)); } for (let r = 0; r < ZE; r++) { wand.add("0," + r); wand.add((SP - 1) + "," + r); }
        for (let i = 0; i < 6; i++) wand.add((2 + Math.floor(Math.random() * (SP - 4))) + "," + (2 + Math.floor(Math.random() * (ZE - 4))));
        const frei = []; for (let s = 1; s < SP - 1; s++) for (let r = 1; r < ZE - 1; r++) if (!wand.has(s + "," + r)) frei.push([s, r]);
        frei.sort(() => Math.random() - 0.5); const ziele = frei.slice(0, 3), kisten = ziele.map(q => q.slice()); let ich = frei[3].slice();
        const belegt = (s, r) => wand.has(s + "," + r) || kisten.some(k => k[0] === s && k[1] === r);
        const rueck = [];
        for (let n = 0; n < 400; n++) { const d = "rluo"[Math.floor(Math.random() * 4)], [dx, dy] = RI[d], ns = ich[0] + dx, nr = ich[1] + dy; if (belegt(ns, nr)) continue;
          const hinten = kisten.find(k => k[0] === ich[0] - dx && k[1] === ich[1] - dy), ziehen = hinten && Math.random() < 0.7;
          if (ziehen) { hinten[0] = ich[0]; hinten[1] = ich[1]; } ich = [ns, nr]; rueck.push([d, !!ziehen]); }
        if (kisten.some(k => ziele.some(q => q[0] === k[0] && q[1] === k[1]))) continue;
        // Lösung: Rückweg umgekehrt; überflüssige Hin-und-her-Schritte ohne Kiste kürzen
        const plan = rueck.slice().reverse().map(([d, z2]) => [GEGEN[d], z2]); const kurz = [];
        plan.forEach(q => { const l = kurz[kurz.length - 1]; if (l && !l[1] && !q[1] && l[0] === GEGEN[q[0]]) kurz.pop(); else kurz.push(q); });
        z.level = { wand, ziele, kisten, ich, start: kisten.map(k => k.slice()) }; z.plan = kurz.map(q => q[0]); return; } };
    if (!z.level) { bauen(); z.fertig = 0; z.takt = 1.2; }
    const L = z.level; if (!L) return;
    const gehen = d => { const [dx, dy] = RI[d], ns = L.ich[0] + dx, nr = L.ich[1] + dy; if (L.wand.has(ns + "," + nr)) return;
      const k = L.kisten.find(q => q[0] === ns && q[1] === nr);
      if (k) { const ks = ns + dx, kr = nr + dy; if (L.wand.has(ks + "," + kr) || L.kisten.some(q => q[0] === ks && q[1] === kr)) return; k[0] = ks; k[1] = kr; ton("spiel_kisten", "holz", { hoehe: 0.8 }); }
      z.schritt = { von: L.ich.slice(), a: 0, d }; L.ich = [ns, nr];
      if (L.kisten.every(q => L.ziele.some(g => g[0] === q[0] && g[1] === q[1]))) { z.fertig = 0.01; spielPunkt("spiel_kisten", 100, "level"); } };
    if (z.schritt) { z.schritt.a += dt / 0.16; if (z.schritt.a >= 1) z.schritt = null; }
    if (z.fertig > 0) { z.fertig += dt; if (z.fertig > 3) z.level = null; }
    else if (!z.schritt) { if (selbst("spiel_kisten")) { if (SPIEL.wisch) { ton("spiel_kisten", "tipp", { hoehe: 0.6 }); gehen(SPIEL.wisch); SPIEL.wisch = null; } }
      else { z.takt -= dt; if (z.takt <= 0 && z.plan.length) { gehen(z.plan.shift()); z.takt = 0.06; } } }
    // zeichnen
    feinHimmel(c, w, h, ["#1a1410", "#2a2018", "#1a1410"]);
    for (let s = 0; s < SP; s++) for (let r = 0; r < ZE; r++) { const x = fx + s * zg, y = fy + r * zg;
      if (L.wand.has(s + "," + r)) { c.fillStyle = "#5a4a3a"; c.fillRect(x, y, zg, zg); c.strokeStyle = "#3a2e24"; c.lineWidth = 2 * m; c.strokeRect(x + 2, y + 2, zg - 4, zg / 2 - 2); c.strokeRect(x + 2, y + zg / 2, zg - 4, zg / 2 - 2); }
      else { c.fillStyle = (s + r) % 2 ? "#3a3632" : "#34302c"; c.fillRect(x, y, zg, zg); } }
    L.ziele.forEach(([s, r]) => { c.strokeStyle = "rgba(255,210,80,0.8)"; c.lineWidth = 3 * m; c.setLineDash([6 * m, 5 * m]); c.strokeRect(fx + s * zg + zg * 0.15, fy + r * zg + zg * 0.15, zg * 0.7, zg * 0.7); c.setLineDash([]); });
    const e = z.schritt ? Math.min(1, z.schritt.a) : 1;
    L.kisten.forEach(k => { let [s, r] = k; if (z.schritt && L.ich[0] + RI[z.schritt.d][0] === s && L.ich[1] + RI[z.schritt.d][1] === r) { s -= RI[z.schritt.d][0] * (1 - e); r -= RI[z.schritt.d][1] * (1 - e); }
      const x = fx + s * zg, y = fy + r * zg, auf = L.ziele.some(g => g[0] === k[0] && g[1] === k[1]);
      c.fillStyle = auf ? "#e0a030" : "#b8783a"; c.fillRect(x + zg * 0.08, y + zg * 0.08, zg * 0.84, zg * 0.84); c.strokeStyle = auf ? "#fff0a0" : "#7a4a1a"; c.lineWidth = 3 * m;
      c.strokeRect(x + zg * 0.14, y + zg * 0.14, zg * 0.72, zg * 0.72); c.beginPath(); c.moveTo(x + zg * 0.14, y + zg * 0.14); c.lineTo(x + zg * 0.86, y + zg * 0.86); c.moveTo(x + zg * 0.86, y + zg * 0.14); c.lineTo(x + zg * 0.14, y + zg * 0.86); c.stroke(); });
    let [ps, pr] = L.ich; if (z.schritt) { ps = z.schritt.von[0] + (L.ich[0] - z.schritt.von[0]) * e; pr = z.schritt.von[1] + (L.ich[1] - z.schritt.von[1]) * e; }
    const px = fx + ps * zg + zg / 2, py = fy + pr * zg + zg / 2, hupf = z.schritt ? Math.sin(e * Math.PI) * 4 * m : 0;
    c.fillStyle = "#3a6ad8"; c.beginPath(); c.roundRect(px - zg * 0.22, py - zg * 0.12 - hupf, zg * 0.44, zg * 0.46, 6 * m); c.fill();
    c.fillStyle = "#f2c9a0"; c.beginPath(); c.arc(px, py - zg * 0.24 - hupf, zg * 0.17, 0, TAU); c.fill();
    c.fillStyle = "#ffcc22"; c.beginPath(); c.arc(px, py - zg * 0.3 - hupf, zg * 0.17, Math.PI, 0); c.fill(); c.fillRect(px - zg * 0.22, py - zg * 0.3 - hupf, zg * 0.44, zg * 0.04);
    if (z.fertig > 0) { c.save(); c.globalCompositeOperation = "lighter"; L.ziele.forEach(([s, r]) => { for (let i = 0; i < 6; i++) { const a = i / 6 * TAU + z.fertig * 2, rr = z.fertig * 50 * m;
      memorySymbol(c, "stern", fx + s * zg + zg / 2 + Math.cos(a) * rr, fy + r * zg + zg / 2 + Math.sin(a) * rr, 9 * m, "rgba(255,230,90," + klemm(1 - z.fertig / 3, 0, 1).toFixed(2) + ")"); } }); c.restore(); }
  };

  // ---- 🕹️ Flipper: Kugel, Bumper und zwei Flipperarme auf einem leuchtenden Tisch
  MALER.spiel_flipper = function (c, w, h, t, p) {
    // 27.11.2026 (Papa „Flipper mal selber spielen“): wer selbst spielt, bekommt eine langsamere Kugel (mehr Reaktionszeit)
    const m = Math.min(w, h) / 1080, TH = h * 0.94, TB = TH * 0.56, tx = (w - TB) / 2, ty = (h - TH) / 2, BR = TB * 0.028, g = TH * (selbst("spiel_flipper") ? 0.82 : 1.1);
    const P = (u, v) => [tx + u * TB, ty + v * TH];
    const z = retroZustand(c, "flipper", w, h, () => ({ kugel: null, arme: [{ a: 0, v: 0 }, { a: 0, v: 0 }], leucht: [0, 0, 0, 0, 0], punkte: [], warte: 0.8 }));
    const dt = retroDt(z, t);
    const WAND = [[P(0.06, 0.95), P(0.06, 0.15)], [P(0.06, 0.15), P(0.2, 0.04)], [P(0.2, 0.04), P(0.8, 0.04)], [P(0.8, 0.04), P(0.94, 0.15)], [P(0.94, 0.15), P(0.94, 0.95)],
      [P(0.06, 0.74), P(0.3, 0.86)], [P(0.94, 0.74), P(0.7, 0.86)], [P(0.18, 0.6), P(0.25, 0.7)], [P(0.82, 0.6), P(0.75, 0.7)]];
    const BUMP = [[P(0.35, 0.25), TB * 0.07], [P(0.65, 0.25), TB * 0.07], [P(0.5, 0.38), TB * 0.07], [P(0.28, 0.48), TB * 0.045], [P(0.72, 0.48), TB * 0.045]];
    const DREH = [P(0.3, 0.86), P(0.7, 0.86)], AL = TB * 0.19, RUHE = 0.5, OBEN = -0.45;
    const armEnde = (i, a) => { const s = i ? -1 : 1, wi = RUHE + (OBEN - RUHE) * a; return [DREH[i][0] + Math.cos(wi) * AL * s, DREH[i][1] + Math.sin(wi) * AL]; };
    if (!z.kugel) { z.warte -= dt; if (z.warte <= 0) { const [x, y] = P(0.85, 0.12); z.kugel = { x, y, vx: -TB * (0.6 + Math.random() * 0.6), vy: 0 }; z.start = t; } }
    const K = z.kugel;
    z.arme.forEach((arm, i) => { let druck;
      if (selbst("spiel_flipper")) druck = (SPIEL.halten && (i === 0 ? SPIEL.x < w / 2 : SPIEL.x >= w / 2)) || !!SPIEL.knopf[i === 0 ? "links" : "rechts"];
      else druck = K && K.vy > 0 && K.y > DREH[i][1] - TH * 0.12 && K.y < DREH[i][1] + BR && (i === 0 ? K.x < w / 2 + TB * 0.05 : K.x > w / 2 - TB * 0.05);
      if (druck && !arm.druck) ton("spiel_flipper", "klack"); arm.druck = druck;   // Flipperarm schlägt hoch
      const alt = arm.a; arm.a = klemm(arm.a + (druck ? 1 : -1) * dt * 12, 0, 1); arm.v = (arm.a - alt) / Math.max(dt, 1e-3); });
    const stoss = (a, b, kick, extra) => { const lx = b[0] - a[0], ly = b[1] - a[1], u = klemm(((K.x - a[0]) * lx + (K.y - a[1]) * ly) / (lx * lx + ly * ly), 0, 1);
      const qx = a[0] + lx * u, qy = a[1] + ly * u, dx = K.x - qx, dy = K.y - qy, d = Math.hypot(dx, dy); if (d >= BR || d === 0) return false;
      const nx = dx / d, ny = dy / d; let vn = K.vx * nx + K.vy * ny; const zus = extra ? extra(u) : 0;
      if (vn < zus) { K.vx += (zus - vn) * nx * (1 + kick); K.vy += (zus - vn) * ny * (1 + kick); } K.x = qx + nx * BR; K.y = qy + ny * BR; return true; };
    if (K) for (let n = 0; n < 8; n++) { const st = dt / 8; K.vy += g * st; K.x += K.vx * st; K.y += K.vy * st;
      WAND.forEach(([a, b]) => stoss(a, b, -0.3));
      BUMP.forEach(([q, r], i) => { const dx = K.x - q[0], dy = K.y - q[1], d = Math.hypot(dx, dy); if (d < r + BR && d > 0) { const nx = dx / d, ny = dy / d, v = Math.max(TB * 1.4, Math.hypot(K.vx, K.vy));
        K.vx = nx * v; K.vy = ny * v; K.x = q[0] + nx * (r + BR); K.y = q[1] + ny * (r + BR); z.leucht[i] = 1; spielPunkt("spiel_flipper", i < 3 ? 100 : 50, "bumper", { hoehe: [1, 1.122, 1.26, 0.84, 0.75][i] || 1 }); z.punkte.push({ x: q[0], y: q[1] - r, l: 1, n: i < 3 ? 100 : 50 }); } });
      z.arme.forEach((arm, i) => { const e = armEnde(i, arm.a); stoss(DREH[i], e, 0, u => Math.max(0, arm.v) * u * AL * 1.2); });
      const sp = Math.hypot(K.vx, K.vy), vmax = TH * 2.2; if (sp > vmax) { K.vx *= vmax / sp; K.vy *= vmax / sp; } }
    if (K && K.y > ty + TH + BR * 2) {   // Kugel-Retter: fällt sie in den ersten 6 s durch, kommt sie ohne Lebensverlust zurück
      z.kugel = null;
      if (selbst("spiel_flipper") && t - (z.start || 0) < 6) { z.warte = 0.5; z.gerettet = 1.8; } else { z.warte = 1; spielLeben("spiel_flipper"); } }
    z.leucht = z.leucht.map(v => Math.max(0, v - dt * 4));
    // zeichnen
    flaeche(c, w, h, "#05030f");
    if (z.gerettet > 0) z.gerettet -= dt;
    const tg = c.createLinearGradient(tx, ty, tx, ty + TH); tg.addColorStop(0, "#1a0a3a"); tg.addColorStop(1, "#0a1a3a"); c.fillStyle = tg; c.beginPath(); c.roundRect(tx, ty, TB, TH, 30 * m); c.fill();
    for (let i = 0; i < 7; i++) { const [x, y] = P(0.2 + i * 0.1, 0.62 + Math.abs(i - 3) * 0.02); c.fillStyle = "hsla(" + (i * 50) + ",90%,60%," + (0.3 + 0.3 * Math.sin(t * 4 + i)).toFixed(2) + ")"; c.beginPath(); c.moveTo(x, y - 10 * m); c.lineTo(x + 8 * m, y + 6 * m); c.lineTo(x - 8 * m, y + 6 * m); c.fill(); }
    c.save(); c.globalCompositeOperation = "lighter"; c.lineCap = "round";
    WAND.forEach(([a, b]) => { c.strokeStyle = "rgba(120,200,255,0.3)"; c.lineWidth = 10 * m; c.beginPath(); c.moveTo(a[0], a[1]); c.lineTo(b[0], b[1]); c.stroke(); c.strokeStyle = "#a8e0ff"; c.lineWidth = 3 * m; c.stroke(); });
    BUMP.forEach(([q, r], i) => { const l = z.leucht[i], f = i < 3 ? "255,90,180" : "255,200,60";
      c.fillStyle = "rgba(" + f + "," + (0.2 + l * 0.5).toFixed(2) + ")"; c.beginPath(); c.arc(q[0], q[1], r * (1.4 + l * 0.3), 0, TAU); c.fill();
      c.strokeStyle = "rgb(" + f + ")"; c.lineWidth = 4 * m; c.beginPath(); c.arc(q[0], q[1], r, 0, TAU); c.stroke(); c.fillStyle = "rgba(255,255,255," + (0.3 + l * 0.7).toFixed(2) + ")"; c.beginPath(); c.arc(q[0], q[1], r * 0.45, 0, TAU); c.fill(); });
    z.arme.forEach((arm, i) => { const e = armEnde(i, arm.a); c.strokeStyle = "rgba(255,120,60,0.35)"; c.lineWidth = 26 * m; c.beginPath(); c.moveTo(DREH[i][0], DREH[i][1]); c.lineTo(e[0], e[1]); c.stroke();
      c.strokeStyle = "#ff9a5a"; c.lineWidth = 14 * m; c.stroke(); });
    c.restore();
    z.punkte = z.punkte.filter(q => (q.l -= dt) > 0); z.punkte.forEach(q => { c.fillStyle = "rgba(255,255,255," + q.l.toFixed(2) + ")"; c.font = "bold " + Math.round(26 * m) + "px sans-serif"; c.textAlign = "center"; c.fillText(String(q.n), q.x, q.y - (1 - q.l) * 50 * m); }); c.textAlign = "start";
    if (K) { const kg = c.createRadialGradient(K.x - BR * 0.3, K.y - BR * 0.3, BR * 0.1, K.x, K.y, BR); kg.addColorStop(0, "#ffffff"); kg.addColorStop(1, "#8a9ab0"); c.fillStyle = kg; c.beginPath(); c.arc(K.x, K.y, BR, 0, TAU); c.fill(); }
    if (z.gerettet > 0) { c.save(); c.globalAlpha = Math.min(1, z.gerettet); c.fillStyle = "#ffe14d"; c.font = "bold " + Math.round(46 * m) + "px sans-serif";
      c.textAlign = "center"; c.fillText("🛟 Kugel gerettet!", w / 2, ty + TH * 0.62); c.restore(); }
  };


  // ---- 🌲 Fraktal-Zauberwald (26.11.2026, Idee aus „The Fractal Garden“, MIT – eigene Umsetzung): Bäume aus sich
  //      verzweigenden Ästen wiegen sich im Wind, leuchtende Farne (Barnsley-Formel), Glühwürmchen und Nebel im Mondlicht
  MALER.ruhe_zauberwald = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080;
    const z = retroZustand(c, "zauberwald", w, h, () => {
      const baeume = []; for (let i = 0; i < 7; i++) baeume.push({ x: w * (0.06 + i * 0.145 + (Math.random() - 0.5) * 0.05), gr: h * (0.13 + Math.random() * 0.09), knick: 0.35 + Math.random() * 0.2,
        ton: 260 + Math.random() * 80, ph: Math.random() * TAU, tiefe: i % 2 ? 0.6 : 1 });
      const farn = leinwand(Math.round(260 * m), Math.round(360 * m)), fc = farn.getContext("2d"); let x = 0, y = 0;
      fc.fillStyle = "rgba(120,255,200,0.55)";
      for (let i = 0; i < 9000; i++) { const r = Math.random(); let nx, ny;
        if (r < 0.01) { nx = 0; ny = 0.16 * y; } else if (r < 0.86) { nx = 0.85 * x + 0.04 * y; ny = -0.04 * x + 0.85 * y + 1.6; }
        else if (r < 0.93) { nx = 0.2 * x - 0.26 * y; ny = 0.23 * x + 0.22 * y + 1.6; } else { nx = -0.15 * x + 0.28 * y; ny = 0.26 * x + 0.24 * y + 0.44; }
        x = nx; y = ny; fc.fillRect(farn.width / 2 + x * farn.width / 11, farn.height - y * farn.height / 10.5, 1.2 * m, 1.2 * m); }
      return { baeume, farn, gluehen: Array.from({ length: 50 }, () => ({ x: Math.random() * w, y: h * (0.4 + Math.random() * 0.5), ph: Math.random() * TAU, v: 0.3 + Math.random() * 0.7 })) };
    });
    feinHimmel(c, w, h, ["#070a1e", "#141a3e", "#1e1840", "#0a1a24"]);
    for (let i = 0; i < 120; i++) { c.fillStyle = "rgba(220,230,255," + (0.2 + 0.5 * zufall(i, 511) * (0.6 + 0.4 * Math.sin(t + i))).toFixed(2) + ")"; c.fillRect(zufall(i, 512) * w, zufall(i, 513) * h * 0.5, 1.3 * m, 1.3 * m); }
    const mg = c.createRadialGradient(w * 0.75, h * 0.2, 0, w * 0.75, h * 0.2, 260 * m); mg.addColorStop(0, "rgba(255,250,230,1)"); mg.addColorStop(0.18, "rgba(255,245,220,0.9)"); mg.addColorStop(0.22, "rgba(200,210,255,0.25)"); mg.addColorStop(1, "rgba(150,160,255,0)");
    c.fillStyle = mg; c.fillRect(w * 0.75 - 260 * m, h * 0.2 - 260 * m, 520 * m, 520 * m);
    const boden = h * 0.88;
    feinHuegel(c, w, h, 0, h * 0.06, 1.3, "#0c1424", boden);
    const wind = t * 0.9;
    const ast = (x, y, l, a, tiefe, b, ton, ph, alpha) => {   // rekursiver Ast; Wind biegt die dünnen Spitzen mehr
      const biege = Math.sin(wind + ph + tiefe * 0.5) * 0.04 * (9 - tiefe) / 4;
      const x2 = x + Math.sin(a + biege) * l, y2 = y - Math.cos(a + biege) * l;
      c.strokeStyle = "hsla(" + (ton + tiefe * 8) + "," + (30 + tiefe * 7) + "%," + (18 + tiefe * 6) + "%," + alpha + ")"; c.lineWidth = Math.max(1, (9 - tiefe) * 2.2 * m);
      c.beginPath(); c.moveTo(x, y); c.lineTo(x2, y2); c.stroke();
      if (tiefe >= 8) { c.fillStyle = "hsla(" + (ton + 60) + ",90%,70%," + (0.35 * alpha) + ")"; c.beginPath(); c.arc(x2, y2, 3.5 * m, 0, TAU); c.fill(); return; }
      ast(x2, y2, l * 0.74, a - b + biege, tiefe + 1, b, ton, ph, alpha); ast(x2, y2, l * 0.72, a + b * 0.9 + biege, tiefe + 1, b, ton, ph, alpha);
    };
    c.lineCap = "round";
    z.baeume.filter(q => q.tiefe < 1).forEach(q => ast(q.x, boden, q.gr * 0.75, 0, 1, q.knick, q.ton, q.ph, 0.55));
    // Nebelschleier zwischen den Baumreihen
    for (let i = 0; i < 3; i++) { const x = mod(t * (10 + i * 6) * m + i * w * 0.4, w * 1.6) - w * 0.3, ng = c.createRadialGradient(x, boden - h * 0.05, 0, x, boden - h * 0.05, w * 0.35);
      ng.addColorStop(0, "rgba(160,180,255,0.12)"); ng.addColorStop(1, "rgba(160,180,255,0)"); c.fillStyle = ng; c.fillRect(x - w * 0.35, boden - h * 0.4, w * 0.7, h * 0.5); }
    z.baeume.filter(q => q.tiefe >= 1).forEach(q => ast(q.x, boden, q.gr, 0, 1, q.knick, q.ton, q.ph, 1));
    c.fillStyle = "#070c16"; c.fillRect(0, boden, w, h - boden);
    for (let i = 0; i < 6; i++) { const x = w * (0.08 + i * 0.17), s2 = 0.5 + zufall(i, 514) * 0.35, fw = z.farn.width * s2, fh = z.farn.height * s2;   // Farne wiegen sich
      c.save(); c.translate(x, boden + 6 * m); c.transform(1, 0, Math.sin(wind * 1.3 + i) * 0.08, 1, 0, 0); c.globalCompositeOperation = "lighter"; c.globalAlpha = 0.8;
      c.drawImage(z.farn, -fw / 2, -fh, fw, fh); c.restore(); }
    c.save(); c.globalCompositeOperation = "lighter";
    z.gluehen.forEach((g, i) => { g.ph += 0.016 * g.v; const x = mod(g.x + Math.sin(t * 0.3 * g.v + i) * 60 * m + t * 8 * m, w), y = g.y + Math.sin(t * 0.5 * g.v + i * 2) * 40 * m;
      const a = 0.4 + 0.6 * Math.max(0, Math.sin(t * 2 * g.v + i)); const gg = c.createRadialGradient(x, y, 0, x, y, 16 * m);
      gg.addColorStop(0, "rgba(220,255,140," + a.toFixed(2) + ")"); gg.addColorStop(1, "rgba(160,255,120,0)"); c.fillStyle = gg; c.fillRect(x - 16 * m, y - 16 * m, 32 * m, 32 * m); });
    c.restore(); c.globalAlpha = 1;
  };

  // ---- 🚀 Raketen-Lander: eine kleine Rakete landet mit Gefühl auf den Plattformen über der Mondlandschaft
  //      (🎮: Finger halten = Schub, Fingerposition links/rechts = kippen)
  MALER.spiel_lander = function (c, w, h, t, p) {
    const m = Math.min(w, h) / 1080, g = 120 * m, SCHUB = 300 * m;
    const z = retroZustand(c, "lander", w, h, () => ({ gelaende: null, r: null, staub: [], funken: [], warte: 0, sterne: Array.from({ length: 150 }, () => [Math.random() * w, Math.random() * h * 0.7, Math.random()]) }));
    const dt = retroDt(z, t);
    const neu = () => { const pk = []; const n = 40; let y = h * 0.8; const pads = [];
      const padAn = [8 + Math.floor(Math.random() * 6), 22 + Math.floor(Math.random() * 6), 33 + Math.floor(Math.random() * 4)];
      for (let i = 0; i <= n; i++) { if (padAn.some(a => i === a + 1 || i === a + 2)) { pk.push([i / n * w, y]); continue; }
        y = klemm(y + (Math.random() - 0.5) * h * 0.14, h * 0.58, h * 0.93); pk.push([i / n * w, y]); if (padAn.includes(i)) pads.push({ x1: i / n * w, x2: (i + 2) / n * w, y }); }
      z.gelaende = { pk, pads, ziel: Math.floor(Math.random() * pads.length) };
      z.r = { x: w * (0.1 + Math.random() * 0.8), y: h * 0.08, vx: (Math.random() - 0.5) * 80 * m, vy: 0, a: 0, schub: 0, gelandet: 0, kaputt: 0, brennstoff: 1 }; };
    if (!z.gelaende) neu();
    const G = z.gelaende, R = z.r, pad = G.pads[G.ziel], bodenBei = x => { const i = klemm(Math.floor(x / w * 40), 0, 39), a = G.pk[i], b = G.pk[i + 1]; return a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]); };
    if (R.gelandet > 0 || R.kaputt > 0) { if (R.gelandet) R.gelandet += dt; if (R.kaputt) R.kaputt += dt;
      if (R.gelandet > 2.5) { G.ziel = (G.ziel + 1 + Math.floor(Math.random() * (G.pads.length - 1))) % G.pads.length; R.gelandet = 0; R.vy = -60 * m; R.y -= 6 * m; }   // weiter zur nächsten Plattform
      if (R.kaputt > 2.5) neu(); }
    else {
      let schub = 0, kipp = 0;
      if (selbst("spiel_lander")) { const K = SPIEL.knopf; schub = SPIEL.halten || K.schub ? 1 : 0; dauerTon("spiel_lander", "schub", schub * 0.8);
        kipp = K.links ? -0.45 : K.rechts ? 0.45 : klemm((SPIEL.x - R.x) / (w * 0.25), -1, 1) * 0.5 * (SPIEL.halten ? 1 : 0); }
      else {   // KI: erst über die Plattform, dann sanft runter
        const zx = (pad.x1 + pad.x2) / 2, dx = zx - R.x, hoehe = pad.y - R.y - 30 * m;
        const sollVx = klemm(dx * 0.6, -160 * m, 160 * m); kipp = klemm((sollVx - R.vx) * 0.006 / m, -0.45, 0.45);
        const sollVy = Math.abs(dx) > 40 * m ? klemm((hoehe - h * 0.25) * 0.5, -80 * m, 40 * m) : klemm(hoehe * 0.4, 12 * m, 90 * m);
        schub = klemm((R.vy - sollVy) * 0.03 / m + (g / SCHUB) * Math.cos(R.a), 0, 1);
        if (hoehe > h * 0.4 && Math.abs(dx) > 40 * m) schub = Math.max(schub, 0); }
      R.a += klemm(kipp - R.a, -2 * dt, 2 * dt); R.schub = schub;
      R.vx += Math.sin(R.a) * schub * SCHUB * dt; R.vy += (g - Math.cos(R.a) * schub * SCHUB) * dt; R.x += R.vx * dt; R.y += R.vy * dt;
      if (R.x < 20 * m) { R.x = 20 * m; R.vx = Math.abs(R.vx) * 0.3; } if (R.x > w - 20 * m) { R.x = w - 20 * m; R.vx = -Math.abs(R.vx) * 0.3; }
      if (R.y < 20 * m) { R.y = 20 * m; R.vy = Math.max(0, R.vy); }
      if (schub > 0.1) for (let i = 0; i < 3; i++) z.funken.push({ x: R.x - Math.sin(R.a) * 36 * m, y: R.y + Math.cos(R.a) * 36 * m, vx: -Math.sin(R.a) * 260 * m + (Math.random() - 0.5) * 60 * m + R.vx, vy: Math.cos(R.a) * 260 * m + R.vy, l: 0.35 });
      const fuss = R.y + 39 * m, bo = bodenBei(R.x);
      if (fuss >= bo) { const aufPad = G.pads.some(q => R.x > q.x1 + 10 * m && R.x < q.x2 - 10 * m), sanft = R.vy < 75 * m && Math.abs(R.vx) < 45 * m && Math.abs(R.a) < 0.25;
        R.y = bo - 39 * m;
        if (aufPad && sanft) { R.gelandet = 0.01; dauerTon("spiel_lander", "schub", 0); spielPunkt("spiel_lander", 50, "level"); R.vx = R.vy = 0; R.a = 0; for (let i = 0; i < 24; i++) z.staub.push({ x: R.x, y: bo, vx: (Math.random() - 0.5) * 300 * m, vy: -Math.random() * 60 * m, l: 1 }); }
        else { R.kaputt = 0.01; dauerTon("spiel_lander", "schub", 0); spielLeben("spiel_lander", "explosion"); for (let i = 0; i < 70; i++) { const a = Math.random() * TAU, v = Math.random() * 400 * m; z.funken.push({ x: R.x, y: R.y, vx: Math.cos(a) * v, vy: Math.sin(a) * v - 100 * m, l: 1.2, knall: 1 }); } } }
    }
    // zeichnen
    flaeche(c, w, h, "#02030a");
    z.sterne.forEach(([x, y, b], i) => { c.fillStyle = "rgba(230,235,255," + (0.3 + 0.6 * b * (0.7 + 0.3 * Math.sin(t + i))).toFixed(2) + ")"; c.fillRect(x, y, 1.5 * m, 1.5 * m); });
    const ex = w * 0.18, ey = h * 0.2, er = 70 * m, eg = c.createRadialGradient(ex - er * 0.3, ey - er * 0.3, er * 0.1, ex, ey, er);   // Erde
    eg.addColorStop(0, "#7fd0ff"); eg.addColorStop(0.6, "#2a6ad8"); eg.addColorStop(1, "#0a2a6a"); c.fillStyle = eg; c.beginPath(); c.arc(ex, ey, er, 0, TAU); c.fill();
    c.fillStyle = "rgba(80,190,90,0.8)"; c.beginPath(); c.ellipse(ex - er * 0.2, ey - er * 0.1, er * 0.35, er * 0.22, 0.6, 0, TAU); c.fill(); c.beginPath(); c.ellipse(ex + er * 0.35, ey + er * 0.3, er * 0.2, er * 0.3, -0.4, 0, TAU); c.fill();
    c.fillStyle = "rgba(255,255,255,0.5)"; c.beginPath(); c.ellipse(ex + er * 0.1, ey - er * 0.55, er * 0.4, er * 0.08, 0.2, 0, TAU); c.fill();
    const gg = c.createLinearGradient(0, h * 0.55, 0, h); gg.addColorStop(0, "#8a8c98"); gg.addColorStop(1, "#3a3c48"); c.fillStyle = gg;
    c.beginPath(); c.moveTo(0, h); G.pk.forEach(([x, y]) => c.lineTo(x, y)); c.lineTo(w, h); c.closePath(); c.fill();
    c.strokeStyle = "rgba(230,232,245,0.8)"; c.lineWidth = 2 * m; c.beginPath(); G.pk.forEach(([x, y], i) => i ? c.lineTo(x, y) : c.moveTo(x, y)); c.stroke();
    for (let i = 0; i < 22; i++) { const x = zufall(i, 521) * w, y = bodenBei(x) + (10 + zufall(i, 522) * 60) * m, r = (6 + zufall(i, 523) * 18) * m; c.fillStyle = "rgba(40,42,55,0.5)"; c.beginPath(); c.ellipse(x, y, r, r * 0.4, 0, 0, TAU); c.fill(); }   // Krater
    G.pads.forEach((q, i) => { const ziel = i === G.ziel; c.fillStyle = ziel ? "#ffd23a" : "#9aa0b0"; c.fillRect(q.x1, q.y - 4 * m, q.x2 - q.x1, 6 * m);
      [q.x1 + 4 * m, q.x2 - 4 * m].forEach(x => { c.fillStyle = ziel && mod(t * 2, 1) < 0.5 ? "#ff4a4a" : "#552020"; c.beginPath(); c.arc(x, q.y - 8 * m, 4 * m, 0, TAU); c.fill(); }); });
    c.save(); c.globalCompositeOperation = "lighter";
    z.funken = z.funken.filter(f => { f.vy += (f.knall ? 150 : 0) * m * dt; f.x += f.vx * dt; f.y += f.vy * dt; f.l -= dt; return f.l > 0; }).slice(-500);
    z.funken.forEach(f => { c.fillStyle = f.knall ? "rgba(255," + Math.round(120 + 100 * f.l) + ",60," + klemm(f.l, 0, 1).toFixed(2) + ")" : "rgba(255," + Math.round(150 + 250 * f.l) + ",80," + (f.l * 2.5).toFixed(2) + ")";
      c.beginPath(); c.arc(f.x, f.y, (f.knall ? 5 : 6 * f.l + 2) * m, 0, TAU); c.fill(); });
    c.restore();
    z.staub = z.staub.filter(q => { q.x += q.vx * dt; q.y += q.vy * dt; q.vx *= 1 - dt * 2; q.l -= dt * 0.8; return q.l > 0; });
    z.staub.forEach(q => { c.fillStyle = "rgba(200,200,210," + (q.l * 0.4).toFixed(2) + ")"; c.beginPath(); c.arc(q.x, q.y, (20 - q.l * 12) * m, 0, TAU); c.fill(); });
    if (!R.kaputt) { c.save(); c.translate(R.x, R.y); c.rotate(R.a); c.scale(1.5, 1.5);   // Rakete (1,5-fach)
      c.fillStyle = "#e8ecf5"; c.beginPath(); c.moveTo(0, -30 * m); c.quadraticCurveTo(12 * m, -16 * m, 11 * m, 14 * m); c.lineTo(-11 * m, 14 * m); c.quadraticCurveTo(-12 * m, -16 * m, 0, -30 * m); c.fill();
      c.fillStyle = "#e0453a"; c.beginPath(); c.moveTo(0, -30 * m); c.quadraticCurveTo(7 * m, -24 * m, 8.5 * m, -18 * m); c.lineTo(-8.5 * m, -18 * m); c.quadraticCurveTo(-7 * m, -24 * m, 0, -30 * m); c.fill();
      c.fillStyle = "#3fb8ff"; c.beginPath(); c.arc(0, -4 * m, 5 * m, 0, TAU); c.fill(); c.strokeStyle = "#8a90a0"; c.lineWidth = 2 * m; c.stroke();
      c.fillStyle = "#e0453a"; [-1, 1].forEach(s => { c.beginPath(); c.moveTo(s * 10 * m, 4 * m); c.lineTo(s * 20 * m, 22 * m); c.lineTo(s * 10 * m, 16 * m); c.fill(); });
      c.strokeStyle = "#8a90a0"; c.lineWidth = 2.5 * m; [-1, 1].forEach(s => { c.beginPath(); c.moveTo(s * 8 * m, 14 * m); c.lineTo(s * 16 * m, 26 * m); c.stroke(); });
      if (R.schub > 0.05) { const fl = (14 + Math.random() * 10) * m * R.schub + 6 * m; c.fillStyle = "rgba(255,200,90,0.9)"; c.beginPath(); c.moveTo(-6 * m, 14 * m); c.lineTo(0, 14 * m + fl); c.lineTo(6 * m, 14 * m); c.fill();
        c.fillStyle = "rgba(255,255,220,0.95)"; c.beginPath(); c.moveTo(-3 * m, 14 * m); c.lineTo(0, 14 * m + fl * 0.6); c.lineTo(3 * m, 14 * m); c.fill(); }
      c.restore(); }
    if (R.gelandet > 0) { c.save(); c.globalCompositeOperation = "lighter"; for (let i = 0; i < 8; i++) { const a = i / 8 * TAU + R.gelandet; memorySymbol(c, "stern", R.x + Math.cos(a) * R.gelandet * 60 * m, R.y - 30 * m + Math.sin(a) * R.gelandet * 30 * m, 9 * m, "rgba(255,230,90," + klemm(1 - R.gelandet / 2.5, 0, 1).toFixed(2) + ")"); } c.restore(); }
  };


  // ---- 🏍 LeuchtBikes (29.11.2026, Wunsch Papa): Lichtrad-Duell – allgemeines Spielprinzip (Bikes ziehen Lichtspuren,
  //      wer in eine Spur oder die Bande fährt, ist raus), eigenes Aussehen: violette Arena mit Punktraster, Bike in
  //      Goldgelb, Gegner in Pink/Lindgrün/Lila. Ohne Spieler fahren alle selbst (Schoner). Selbst gespielt: Pfeile/Wischen,
  //      3 Leben; alle Gegner abgehängt → +100 und nächste Runde mit einem Gegner mehr (höchstens 3).
  const LB_FARBEN = ["#3ff3ff", "#ff9b2f", "#ff4fd8", "#b6ff3f"];   // 01.12.2026: Neon-Gitter-Stil (Cyan, Orange, Magenta, Gelbgrün)
  MALER.spiel_leuchtbikes = function (c, w, h, t, p) {
    const sp = 72, zl = Math.max(24, Math.round(sp * h / w)), zelle = w / sp, m = Math.min(w, h) / 1080;
    const z = retroZustand(c, "leuchtbikes", w, h, () => ({ runde: 0, gegner: 1, schritt: 0, pause: 0.8, bikes: [], feld: null, funken: [], schritte: 0 }));
    const dt = retroDt(z, t);
    const ich = selbst("spiel_leuchtbikes");
    const R4 = [[1, 0], [0, 1], [-1, 0], [0, -1]];
    function neueRunde() {
      z.feld = new Uint8Array(sp * zl); z.funken = []; z.schritte = 0;
      const n = 1 + z.gegner, plaetze = [[Math.round(sp * 0.2), Math.round(zl / 2), 0], [Math.round(sp * 0.8), Math.round(zl / 2), 2],
        [Math.round(sp / 2), Math.round(zl * 0.2), 1], [Math.round(sp / 2), Math.round(zl * 0.8), 3]];
      z.bikes = [];
      for (let i = 0; i < n; i++) { const [x, y, r] = plaetze[i];
        z.bikes.push({ x, y, r, lebt: true, farbe: LB_FARBEN[i], spur: [[x, y]], ki: !(i === 0 && ich) }); z.feld[y * sp + x] = i + 1; }
      z.pause = 0.9;
    }
    if (!z.feld || (z.ichWar !== ich)) { z.ichWar = ich; z.gegner = 1; neueRunde(); }
    const frei = (x, y) => x >= 0 && y >= 0 && x < sp && y < zl && !z.feld[y * sp + x];
    function platz(x, y, r) {   // wie weit ist es geradeaus frei (Blick voraus für die Fahrer)
      let n = 0; while (n < 14 && frei(x + R4[r][0] * (n + 1), y + R4[r][1] * (n + 1))) n++; return n;
    }
    function crash(b, i) {
      b.lebt = false; if (i !== 0 && ich) ton("spiel_leuchtbikes", "explosion", { groesse: 1 });   // Gegner kracht
      for (let k = 0; k < 26; k++) { const a = Math.random() * TAU, v = (60 + Math.random() * 240) * m;
        z.funken.push({ x: (b.x + 0.5) * zelle, y: (b.y + 0.5) * zelle, vx: Math.cos(a) * v, vy: Math.sin(a) * v, a: 1, f: b.farbe }); }
      if (i === 0 && ich) { spielLeben("spiel_leuchtbikes", "explosion"); z.pause = 1.6; z.gegner = Math.max(1, z.gegner); z.neu = true; }
    }
    if (z.pause > 0) { z.pause -= dt; if (z.pause <= 0 && z.neu) { z.neu = false; neueRunde(); } }
    else {
      z.schritt += dt;
      const takt = ich ? 0.085 : 0.06;
      // Eingabe sofort übernehmen (keine Umkehr)
      if (ich && z.bikes[0] && z.bikes[0].lebt) {
        const K = SPIEL.knopf, W = SPIEL.wisch || (K.l ? "l" : K.r ? "r" : K.o ? "o" : K.u ? "u" : null); SPIEL.wisch = null;
        const nr = { r: 0, u: 1, l: 2, o: 3 }[W];
        if (nr !== undefined && nr !== (z.bikes[0].r + 2) % 4) { if (nr !== z.bikes[0].r) ton("spiel_leuchtbikes", "tipp", { hoehe: 0.8 }); z.bikes[0].r = nr; }
      }
      while (z.schritt > takt) {
        z.schritt -= takt; z.schritte++;
        z.bikes.forEach((b, i) => {
          if (!b.lebt || !b.ki) return;
          const opt = [b.r, (b.r + 1) % 4, (b.r + 3) % 4].map(r => ({ r, p: platz(b.x, b.y, r) + (r === b.r ? 1.5 : 0) + Math.random() * 1.2 }));
          if (Math.random() < 0.04) opt.forEach(o => { if (o.r !== b.r) o.p += 2; });   // ab und zu bewusst abbiegen
          opt.sort((a, c2) => c2.p - a.p); b.r = opt[0].r;
        });
        const ziele = z.bikes.map(b => b.lebt ? [b.x + R4[b.r][0], b.y + R4[b.r][1]] : null);
        z.bikes.forEach((b, i) => {   // Zusammenstoß: Wand, Spur oder zwei Bikes auf demselben Feld
          if (!b.lebt) return; const [nx, ny] = ziele[i];
          const kopf = ziele.some((q, j) => j !== i && q && q[0] === nx && q[1] === ny);
          if (!frei(nx, ny) || kopf) { crash(b, i); return; }
        });
        z.bikes.forEach((b, i) => { if (!b.lebt) return; const [nx, ny] = ziele[i];
          b.x = nx; b.y = ny; z.feld[ny * sp + nx] = i + 1; const l = b.spur[b.spur.length - 1];
          if (b.spur.length > 1) { const v = b.spur[b.spur.length - 2]; if ((v[0] === l[0] && l[0] === nx) || (v[1] === l[1] && l[1] === ny)) b.spur.pop(); }
          b.spur.push([nx, ny]); });
        if (ich && z.bikes[0].lebt && z.schritte % 4 === 0) spielPunkt("spiel_leuchtbikes", 1, false);
        const lebend = z.bikes.filter(b => b.lebt);
        if (ich) {
          if (z.bikes[0].lebt && lebend.length === 1) { spielPunkt("spiel_leuchtbikes", 100, "level"); z.gegner = Math.min(3, z.gegner + 1); z.pause = 1.4; z.neu = true; break; }
          if (!z.bikes[0].lebt) break;
        } else if (lebend.length <= 1) { z.gegner = 1 + Math.floor(Math.random() * 3); z.pause = 1.4; z.neu = true; break; }
      }
    }
    // --- zeichnen (01.12.2026, Papa: „mehr wie im Neon-Gitter-Film“ – eigener Entwurf im Neon-Gitter-Stil): fast schwarzer
    //     Boden mit leuchtendem Raster, Rand als Lichtband, Spuren als glühende Lichtwände mit Schattenkante und weißem Kern,
    //     Bikes als lange Leucht-Maschinen mit zwei Radringen; Crash = Lichtring + Splitter.
    flaeche(c, w, h, "#01040b");
    const vg = c.createRadialGradient(w / 2, h / 2, h * 0.1, w / 2, h / 2, Math.max(w, h) * 0.75);
    vg.addColorStop(0, "rgba(10,40,70,0.55)"); vg.addColorStop(1, "rgba(0,0,0,0)"); c.fillStyle = vg; c.fillRect(0, 0, w, h);
    c.lineWidth = 1;
    for (let x = 0; x <= sp; x += 3) { c.strokeStyle = x % 12 ? "rgba(60,200,255,0.10)" : "rgba(80,220,255,0.28)"; c.beginPath(); c.moveTo(x * zelle, 0); c.lineTo(x * zelle, zl * zelle); c.stroke(); }
    for (let y = 0; y <= zl; y += 3) { c.strokeStyle = y % 12 ? "rgba(60,200,255,0.10)" : "rgba(80,220,255,0.28)"; c.beginPath(); c.moveTo(0, y * zelle); c.lineTo(sp * zelle, y * zelle); c.stroke(); }
    c.strokeStyle = "rgba(70,230,255,0.25)"; c.lineWidth = 12 * m; c.strokeRect(4 * m, 4 * m, sp * zelle - 8 * m, zl * zelle - 8 * m);   // Rand: Lichtband
    c.strokeStyle = "rgba(150,250,255,0.95)"; c.lineWidth = 2.5 * m; c.strokeRect(4 * m, 4 * m, sp * zelle - 8 * m, zl * zelle - 8 * m);
    c.lineCap = "round"; c.lineJoin = "round";
    const q = z.pause > 0 ? 1 : klemm(z.schritt / (ich ? 0.085 : 0.06), 0, 1);
    z.bikes.forEach(b => {
      const pts = b.spur.map(([x, y]) => [(x + 0.5) * zelle, (y + 0.5) * zelle]);
      const kx = (b.x + 0.5 + (b.lebt && z.pause <= 0 ? R4[b.r][0] * q : 0)) * zelle, ky = (b.y + 0.5 + (b.lebt && z.pause <= 0 ? R4[b.r][1] * q : 0)) * zelle;
      const linie = (breite, farbe, alpha, dx, dy) => { c.globalAlpha = alpha * (b.lebt ? 1 : 0.4); c.lineWidth = breite; c.strokeStyle = farbe; c.beginPath();
        pts.forEach(([x, y], k) => k ? c.lineTo(x + dx, y + dy) : c.moveTo(x + dx, y + dy)); if (b.lebt) c.lineTo(kx + dx, ky + dy); c.stroke(); };
      linie(zelle * 0.5, "#000814", 0.8, zelle * 0.22, zelle * 0.3);   // Schattenkante: die Lichtwand „steht“ auf dem Boden
      linie(zelle * 1.3, b.farbe, 0.12, 0, 0); linie(zelle * 0.62, b.farbe, 0.45, 0, 0); linie(zelle * 0.34, b.farbe, 1, 0, 0); linie(zelle * 0.1, "#ffffff", 0.9, 0, 0);
      c.globalAlpha = 1;
      if (b.lebt) {   // Leucht-Maschine: langer Rumpf, zwei Radringe, Kanzel, helle Front
        const L = zelle * 2.3, B = zelle * 0.95;
        c.save(); c.translate(kx, ky); c.rotate(b.r * Math.PI / 2); c.shadowColor = b.farbe; c.shadowBlur = 16 * m;
        c.fillStyle = "#06121c"; c.strokeStyle = b.farbe; c.lineWidth = Math.max(1.5, zelle * 0.12);
        c.beginPath(); c.moveTo(-L * 0.75, -B * 0.42); c.lineTo(L * 0.35, -B * 0.5); c.quadraticCurveTo(L * 0.85, -B * 0.4, L * 0.85, 0);
        c.quadraticCurveTo(L * 0.85, B * 0.4, L * 0.35, B * 0.5); c.lineTo(-L * 0.75, B * 0.42); c.closePath(); c.fill(); c.stroke();
        c.shadowBlur = 0;
        for (const rx of [-L * 0.5, L * 0.45]) { c.beginPath(); c.arc(rx, 0, B * 0.34, 0, TAU); c.stroke();   // Radringe
          c.fillStyle = b.farbe; c.beginPath(); c.arc(rx, 0, B * 0.12, 0, TAU); c.fill(); }
        c.fillStyle = "rgba(255,255,255,0.9)"; c.beginPath(); c.ellipse(-L * 0.02, 0, L * 0.2, B * 0.17, 0, 0, TAU); c.fill();   // Kanzel
        c.fillStyle = "#ffffff"; c.fillRect(L * 0.72, -B * 0.22, L * 0.1, B * 0.44);   // Frontlicht
        c.restore();
      } else if (b.crashT === undefined) b.crashT = t;
      if (!b.lebt && t - b.crashT < 0.8) {   // Lichtring beim Crash
        const a = (t - b.crashT) / 0.8; c.globalAlpha = 1 - a; c.strokeStyle = b.farbe; c.lineWidth = 3 * m;
        c.beginPath(); c.arc((b.x + 0.5) * zelle, (b.y + 0.5) * zelle, zelle * (1 + a * 6), 0, TAU); c.stroke(); c.globalAlpha = 1; }
    });
    c.globalAlpha = 1;
    z.funken = z.funken.filter(f => (f.a -= dt * 1.2) > 0);
    z.funken.forEach(f => { f.x += f.vx * dt; f.y += f.vy * dt; f.vx *= 0.96; f.vy *= 0.96; c.globalAlpha = f.a; c.fillStyle = f.f; c.fillRect(f.x - 2 * m, f.y - 2 * m, 4 * m + 1, 4 * m + 1); });
    c.globalAlpha = 1;
    if (z.pause > 0 && z.neu) { c.fillStyle = "rgba(255,255,255,0.85)"; c.font = `bold ${Math.round(48 * m)}px system-ui, sans-serif`; c.textAlign = "center";
      c.fillText(ich && z.bikes[0] && z.bikes[0].lebt ? "Runde geschafft! 🏁" : (ich ? "Crash! 💥" : ""), w / 2, h * 0.45); c.textAlign = "left"; }
  };

  // ================= 29.11.2026 (Wunsch Papa „Labyrinth mit Keksen zum Selberspielen – richtig schön, nix billo“) =================
  // 🦔 Keks-Igel: eigenes Labyrinth-Spiel im Garten (kein Nachbau eines bekannten Spiels). Ein Igel sammelt Butterkekse zwischen
  // Hecken; vier Wespen mit eigenem Charakter: Flitzer jagt direkt, Schneiderin schneidet den Weg ab, Wächterin kreist um ihr
  // Beet, Bummler fliegt eher zufällig. Schokokekse machen den Igel kurz stark: die Wespen werden blass und fliehen; berührt er
  // sie, werden sie weggeschubst und fliegen benommen (Sternchen) ins Nest zurück. Drei selbst entworfene Gärten (spiegelgleich,
  // Durchschlupf am Rand); jedes Level ein anderer Garten, das Tempo steigt leicht.
  // Leistung: Himmel, Kies, Hecken, Nest und Licht werden EINMAL in ein Hilfsbild gezeichnet (neu nur bei Level- oder
  // Größenwechsel), Kekse kommen aus zwei kleinen Vorlagen-Bildern; pro Bild nur Figuren, Glühwürmchen und Partikel.
  // Gärten als halbe Zeilen (14 Zeichen, Spalte 13 = Mitte, wird gespiegelt): # Hecke · . Keks · o Schokokeks · S Start des Igels
  // N Wespennest · G Nest-Tor (nur Wespen) · < Durchschlupf (am Rand auf die andere Seite).
  const KI_GAERTEN = [
    { name: "Rosengarten", himmel: ["#141a38", "#231c36", "#1a1426"], kies: "#6b5843", kiesHell: "#9c8466", kiesDunkel: "#4a3c2e",
      hecke: ["#173d22", "#245a31", "#3a8a47", "#7fcf7a"], bluete: "#e2506f", bluete2: "#ffc3d0", halb: [
      "##############",
      "#o...#.....#NN",
      "#.##.#.###.##G",
      "#.............",
      "#.##.#.##.##.#",
      "#....#.....#..",
      "###.##.#.#.#.#",
      "<......#......",
      "###.##.#.#.#.#",
      "#....#.....#..",
      "#.##.#.##.##.#",
      "#.............",
      "#.##.#.###.#.#",
      "#o...#.....#.S",
      "##############"] },
    { name: "Lavendelhof", himmel: ["#12163a", "#211d44", "#171330"], kies: "#625a55", kiesHell: "#968c84", kiesDunkel: "#423c39",
      hecke: ["#163f33", "#22604b", "#358a68", "#86d6ad"], bluete: "#a57ce6", bluete2: "#eadcff", halb: [
      "##############",
      "#...#....#....",
      "#.#.#.##.#.#.#",
      "#.#...#.......",
      "#.###.#.###.##",
      "#o....#.....#N",
      "##.##.#.###.#N",
      "<..#....###.#N",
      "##.#.##.###.#G",
      "#o....#.......",
      "#.###.#.####.#",
      "#.#...#.......",
      "#.#.#.##.#.#.#",
      "#...#....#...S",
      "##############"] },
    { name: "Sonnenblumenfeld", himmel: ["#24183a", "#3a2236", "#24151e"], kies: "#735638", kiesHell: "#a8865f", kiesDunkel: "#4d3924",
      hecke: ["#223f1b", "#335f27", "#4f8f38", "#a6dc72"], bluete: "#f4c430", bluete2: "#7a4a1c", sonne: true, halb: [
      "##############",
      "#.....#......S",
      "#.###.#.###.##",
      "#.#.......#...",
      "#o..#.###.#.#.",
      "###.#...#...#.",
      "#...###.#.###.",
      "<.#.....#.....",
      "#.#.###.###.##",
      "#...#.........",
      "#o#.#.##.##.#.",
      "#.#...#.......",
      "#.###.#.##.##G",
      "#.....#....#NN",
      "##############"] }];
  const KI_R = [[1, 0], [0, 1], [-1, 0], [0, -1]];   // rechts, unten, links, oben
  const KI_WESPEN = [{ name: "Flitzer", farbe: "#f2b33d", art: "jagd" }, { name: "Schneiderin", farbe: "#a86ad8", art: "schneiden" },
    { name: "Wächterin", farbe: "#a9d84a", art: "kreisen" }, { name: "Bummler", farbe: "#c4475e", art: "bummeln" }];
  const KI_MELODIE = [[587.33, 0], [739.99, 0.13], [880, 0.26], [987.77, 0.39], [880, 0.6], [1174.66, 0.76]];   // eigene kleine Gartenweise
  // 30.11.2026 (Wunsch Papa „richtiges Automaten-Spiel“, j): Spielprinzip wie in den alten Labyrinth-Automaten, alles eigen.
  // Takt: Rückzug (jede Wespe fliegt in ihre Ecke) und Jagd wechseln sich ab, danach Jagd dauerhaft; ab Level 3 kürzerer Rückzug.
  const KI_TAKT = [7, 20, 7, 20, 5, 20, 5];
  const kiTaktDauer = (L, n) => n >= KI_TAKT.length ? Infinity : n % 2 ? KI_TAKT[n] : Math.max(3, KI_TAKT[n] * (L >= 3 ? 0.7 : 1));
  const kiRueckzug = z => z.taktNr < KI_TAKT.length && z.taktNr % 2 === 0;
  // Ecken außerhalb des Feldes: die Wespe kreist dann von selbst um den Heckenblock in ihrer Ecke
  const kiEcke = (F, i) => [[F.B + 1, -2], [-2, -2], [-2, F.H + 1], [F.B + 1, F.H + 1]][i];
  // Bonusfrucht je Garten (eigene Zeichnung), erscheint nach 70 und 170 Keksen für 9,5 s am Start des Igels
  const KI_FRUECHTE = ["Erdbeere", "Pflaume", "Birne"];
  const KI_FRUCHT_WERT = [100, 300, 500, 700, 1000, 2000, 3000, 5000];
  const kiFruchtWert = L => KI_FRUCHT_WERT[Math.min(L, KI_FRUCHT_WERT.length) - 1];
  function kiFruchtBild(art, s) {   // EINMAL je Level vorab gemalt (wie die Keks-Bilder) – pro Bild nur ein Kopiervorgang
    const m = Math.max(18, Math.ceil(s * 0.9)), g = leinwand(m, m), d = g.getContext("2d"), q = m / 2, b = m * 0.36;
    const blatt = (x, y, wi, gr) => { d.fillStyle = "#3f9a3a"; d.beginPath(); d.ellipse(x, y, gr, gr * 0.42, wi, 0, TAU); d.fill();
      d.strokeStyle = "rgba(200,255,170,0.5)"; d.lineWidth = Math.max(1, gr * 0.12); d.beginPath(); d.moveTo(x - Math.cos(wi) * gr * 0.8, y - Math.sin(wi) * gr * 0.8);
      d.lineTo(x + Math.cos(wi) * gr * 0.8, y + Math.sin(wi) * gr * 0.8); d.stroke(); };
    if (art === 0) {   // Erdbeere: breit oben, spitz unten, goldene Kerne, grüner Kelch
      d.fillStyle = radial(d, q - b * 0.35, q - b * 0.1, b * 1.6, [F(0xFFFF7A7A), F(0xFFE0283C), F(0xFF8E1024)]);
      d.beginPath(); d.moveTo(q, q + b * 1.15); d.bezierCurveTo(q - b * 1.25, q + b * 0.35, q - b * 1.15, q - b * 0.7, q, q - b * 0.55);
      d.bezierCurveTo(q + b * 1.15, q - b * 0.7, q + b * 1.25, q + b * 0.35, q, q + b * 1.15); d.fill();
      d.fillStyle = "#ffe08a"; for (let i = 0; i < 11; i++) { const u = zufall(i, 41), v = zufall(i, 42), x = q + (u - 0.5) * b * 1.3 * (1 - v * 0.6), y = q - b * 0.3 + v * b * 1.15;
        d.beginPath(); d.ellipse(x, y, b * 0.06, b * 0.09, 0, 0, TAU); d.fill(); }
      for (let i = 0; i < 5; i++) { const wi = -Math.PI / 2 + (i - 2) * 0.62; blatt(q + Math.cos(wi) * b * 0.32, q - b * 0.62 + Math.sin(wi) * b * 0.18, wi, b * 0.34); }
    } else if (art === 1) {   // Pflaume: tiefes Violett, Duftschleier, feine Naht, Stiel mit Blatt
      d.fillStyle = radial(d, q - b * 0.4, q - b * 0.35, b * 1.5, [F(0xFFB48CE8), F(0xFF5B2A92), F(0xFF2C1050)]);
      d.beginPath(); d.ellipse(q, q + b * 0.15, b * 0.92, b * 1.02, 0.15, 0, TAU); d.fill();
      d.strokeStyle = "rgba(30,8,50,0.55)"; d.lineWidth = Math.max(1, b * 0.07); d.beginPath(); d.moveTo(q + b * 0.05, q - b * 0.8);
      d.quadraticCurveTo(q + b * 0.45, q + b * 0.1, q + b * 0.1, q + b * 1.1); d.stroke();
      d.fillStyle = "rgba(220,210,255,0.22)"; d.beginPath(); d.ellipse(q - b * 0.35, q - b * 0.3, b * 0.32, b * 0.5, 0.3, 0, TAU); d.fill();
      d.strokeStyle = "#6b4523"; d.lineWidth = Math.max(1.5, b * 0.12); d.beginPath(); d.moveTo(q, q - b * 0.8); d.lineTo(q + b * 0.15, q - b * 1.2); d.stroke();
      blatt(q + b * 0.5, q - b * 1.05, -0.5, b * 0.38);
    } else {   // Birne: gelbgrün, rote Backe, Stiel mit Blatt
      d.fillStyle = radial(d, q - b * 0.35, q + b * 0.1, b * 1.7, [F(0xFFF4F08A), F(0xFFC9C83C), F(0xFF7E8A22)]);
      d.beginPath(); d.arc(q, q + b * 0.45, b * 0.78, 0, TAU); d.fill(); d.beginPath(); d.arc(q, q - b * 0.35, b * 0.48, 0, TAU); d.fill();
      d.beginPath(); d.moveTo(q - b * 0.48, q - b * 0.35); d.lineTo(q - b * 0.78, q + b * 0.45); d.lineTo(q + b * 0.78, q + b * 0.45); d.lineTo(q + b * 0.48, q - b * 0.35); d.fill();
      d.fillStyle = "rgba(230,90,50,0.3)"; d.beginPath(); d.ellipse(q + b * 0.35, q + b * 0.4, b * 0.32, b * 0.4, 0, 0, TAU); d.fill();
      d.strokeStyle = "#6b4523"; d.lineWidth = Math.max(1.5, b * 0.12); d.beginPath(); d.moveTo(q, q - b * 0.8); d.quadraticCurveTo(q + b * 0.05, q - b * 1.05, q - b * 0.12, q - b * 1.25); d.stroke();
      blatt(q + b * 0.32, q - b * 1.08, -0.4, b * 0.34);
    }
    d.fillStyle = "rgba(255,255,255,0.45)"; d.beginPath(); d.ellipse(q - b * 0.4, q - b * 0.15, b * 0.14, b * 0.26, 0.5, 0, TAU); d.fill();   // Glanzpunkt
    return g;
  }
  function kiFeld(g) {   // Garten → Feld: B×H Zeichen, Start, Nest, Tor, Ausgang, Mitte des Nests
    const zeilen = g.halb.map(r => r + r.slice(0, 13).split("").reverse().join(""));
    const H = zeilen.length, B = zeilen[0].length, z = [], nest = [];
    let start = [13, 13], tor = null;
    for (let y = 0; y < H; y++) for (let x = 0; x < B; x++) { const ch = zeilen[y][x]; z.push(ch);
      if (ch === "S") start = [x, y]; if (ch === "G") tor = [x, y]; if (ch === "N") nest.push([x, y]); }
    const innen = nest.filter(n => Math.abs(n[0] - tor[0]) + Math.abs(n[1] - tor[1]) === 1)[0];
    return { B, H, z, start, tor, nest, innen, ausgang: [tor[0] * 2 - innen[0], tor[1] * 2 - innen[1]] };
  }
  function kiZeichen(F, x, y) {
    if (y < 0 || y >= F.H) return "#";
    if (x < 0 || x >= F.B) { if (F.z[y * F.B] !== "<") return "#"; x = mod(x, F.B); }
    return F.z[y * F.B + x];
  }
  const kiIgelFrei = (F, x, y) => { const ch = kiZeichen(F, x, y); return ch !== "#" && ch !== "N" && ch !== "G"; };
  const kiWespeFrei = (F, x, y, durchsTor) => { const ch = kiZeichen(F, x, y); return ch === "N" || ch === "G" ? !!durchsTor : ch !== "#"; };
  function kiWeite(F, ziele, frei) {   // Breitensuche: Schritte von jedem Feld bis zum nächsten Ziel (-1 = unerreichbar)
    const n = F.B * F.H, d = new Int16Array(n).fill(-1), q = new Int16Array(n); let k = 0, e = 0;
    ziele.forEach(([x, y]) => { const i = y * F.B + x; if (d[i] < 0) { d[i] = 0; q[e++] = i; } });
    while (k < e) { const i = q[k++], x = i % F.B, y = (i - x) / F.B;
      for (let r = 0; r < 4; r++) { const nx = x + KI_R[r][0], ny = y + KI_R[r][1]; if (!frei(nx, ny)) continue;
        const j = ny * F.B + mod(nx, F.B); if (d[j] < 0) { d[j] = d[i] + 1; q[e++] = j; } } }
    return d;
  }
  function kiSuche(F, sx, sy, sperre, passt) {   // Schritte von (sx, sy) bis zum ersten Feld, auf das passt(i) zutrifft (99 = keins)
    const n = F.B * F.H, d = new Int16Array(n).fill(-1), q = new Int16Array(n); let k = 0, e = 0;
    const s0 = sy * F.B + sx; d[s0] = 0; q[e++] = s0; if (sperre >= 0 && sperre !== s0) d[sperre] = 999;
    while (k < e) { const i = q[k++]; if (passt(i)) return d[i]; const x = i % F.B, y = (i - x) / F.B;
      for (let r = 0; r < 4; r++) { const nx = x + KI_R[r][0], ny = y + KI_R[r][1]; if (!kiIgelFrei(F, nx, ny)) continue;
        const j = ny * F.B + mod(nx, F.B); if (d[j] < 0) { d[j] = d[i] + 1; q[e++] = j; } } }
    return 99;
  }
  function kiSchritt(F, e, weg, waehle, an) {   // e = {x, y, r (-1 = steht), f 0…1}: weg Felder weit, an jeder Feldmitte neu wählen
    let rest = weg, n = 0;
    while (rest > 0.000001 && n++ < 6) {
      if (e.r < 0) { const r = waehle(e); if (r < 0) return; e.r = r; e.f = 0; }
      const noch = 1 - e.f;
      if (rest < noch) { e.f += rest; return; }
      rest -= noch; e.x = mod(e.x + KI_R[e.r][0], F.B); e.y += KI_R[e.r][1]; e.f = 0;
      if (an) an(e);
      e.r = waehle(e);
    }
  }
  const kiPos = e => [e.x + (e.r >= 0 ? KI_R[e.r][0] * e.f : 0), e.y + (e.r >= 0 ? KI_R[e.r][1] * e.f : 0)];
  function kiUmkehr(F, e) { if (e.r < 0) return; e.x = mod(e.x + KI_R[e.r][0], F.B); e.y += KI_R[e.r][1]; e.r = (e.r + 2) % 4; e.f = 1 - e.f; }

  function kiKeksBilder(s) {   // zwei kleine Vorlagen: Butterkeks mit Wellenrand, Schokokeks mit Stückchen
    const n = Math.max(10, Math.ceil(s * 0.44)), k = leinwand(n, n), c = k.getContext("2d"), r = n / 2, a = r * 0.66;
    const welle = (dy, farbe) => { c.fillStyle = farbe; c.beginPath(); c.rect(r - a, r - a + dy, a * 2, a * 2);
      for (let i = 0; i < 4; i++) { const p = -a + (i + 0.5) * a / 2;
        [[r + p, r - a + dy], [r + p, r + a + dy], [r - a, r + p + dy], [r + a, r + p + dy]].forEach(([x, y]) => { c.moveTo(x + a * 0.2, y); c.arc(x, y, a * 0.2, 0, TAU); }); }
      c.fill(); };
    welle(r * 0.1, "#7a4f22"); welle(0, "#c98b3f");
    c.fillStyle = linear(c, 0, r - a, 0, r + a, ["#f4cf86", "#d99d4c"]); c.beginPath(); c.roundRect(r - a * 0.8, r - a * 0.8, a * 1.6, a * 1.6, a * 0.25); c.fill();
    c.fillStyle = "#9a6428"; for (let i = 0; i < 6; i++) { c.beginPath(); c.arc(r + (i % 3 - 1) * a * 0.5, r + (i < 3 ? -0.28 : 0.28) * a, Math.max(0.6, a * 0.07), 0, TAU); c.fill(); }
    c.fillStyle = "rgba(255,255,255,0.35)"; c.fillRect(r - a * 0.7, r - a * 0.72, a * 0.9, Math.max(1, a * 0.12));
    const m = Math.max(16, Math.ceil(s * 0.8)), g = leinwand(m, m), d = g.getContext("2d"), q = m / 2, b = q * 0.86;
    d.fillStyle = "#5e3a1c"; d.beginPath(); d.arc(q, q + b * 0.08, b, 0, TAU); d.fill();
    d.fillStyle = radial(d, q - b * 0.3, q - b * 0.35, b * 1.4, [F(0xFFE2AE6E), F(0xFFB9783F), F(0xFF8A5528)]); d.beginPath(); d.arc(q, q, b * 0.94, 0, TAU); d.fill();
    for (let i = 0; i < 7; i++) { const w = i * 2.4 + 0.5, rr = (i ? 0.52 : 0) * b + zufall(i, 5) * b * 0.12, x = q + Math.cos(w) * rr, y = q + Math.sin(w) * rr, gr = b * (0.13 + zufall(i, 6) * 0.07);
      d.fillStyle = "#3b2112"; d.beginPath(); d.ellipse(x, y, gr, gr * 0.8, w, 0, TAU); d.fill();
      d.fillStyle = "#7a4a2a"; d.beginPath(); d.arc(x - gr * 0.3, y - gr * 0.3, gr * 0.35, 0, TAU); d.fill(); }
    d.fillStyle = "rgba(255,245,220,0.28)"; d.beginPath(); d.ellipse(q - b * 0.3, q - b * 0.45, b * 0.4, b * 0.16, -0.4, 0, TAU); d.fill();
    return { klein: k, gross: g };
  }

  function kiHintergrund(z, F, g, w, h) {   // EINMAL je Level/Größe: Abendhimmel, Kiesweg, Hecken, Blüten, Nest, Licht
    const bg = leinwand(w, h), c = bg.getContext("2d"), s = z.s, ox = z.ox, oy = z.oy, B = F.B, H = F.H;
    c.fillStyle = linear(c, 0, 0, 0, h, g.himmel); c.fillRect(0, 0, w, h);
    c.fillStyle = g.kies; c.beginPath(); c.roundRect(ox - s * 0.2, oy - s * 0.2, B * s + s * 0.4, H * s + s * 0.4, s * 0.6); c.fill();
    const mitte = (x, y) => [ox + (x + 0.5) * s, oy + (y + 0.5) * s];
    for (let y = 0; y < H; y++) for (let x = 0; x < B; x++) {   // Kies-Körnchen und kleine Deko auf dem Weg
      const ch = F.z[y * B + x]; if (ch === "#") continue; const [cx, cy] = mitte(x, y);
      for (let k = 0; k < 7; k++) { const u = zufall(x, y, k), v = zufall(y, x, k + 9), gr = s * (0.035 + zufall(k, x, y) * 0.05);
        c.fillStyle = u < 0.5 ? g.kiesHell : g.kiesDunkel; c.globalAlpha = 0.55; c.beginPath(); c.ellipse(cx + (u - 0.5) * s, cy + (v - 0.5) * s, gr, gr * 0.75, u * 3, 0, TAU); c.fill(); }
      c.globalAlpha = 1;
      const d = zufall(x * 3, y * 7, 2);
      if (ch !== "N" && ch !== "G" && d < 0.12) {   // Steinchen am Wegrand (nicht in der Mitte, wo der Keks liegt)
        const ex = cx + (zufall(x, y, 3) < 0.5 ? -1 : 1) * s * 0.34, ey = cy + (zufall(x, y, 4) - 0.5) * s * 0.6;
        c.fillStyle = "rgba(0,0,0,0.3)"; c.beginPath(); c.ellipse(ex, ey + s * 0.04, s * 0.09, s * 0.05, 0, 0, TAU); c.fill();
        c.fillStyle = linear(c, 0, ey - s * 0.06, 0, ey + s * 0.05, ["#b8b4ad", "#6f6a64"]); c.beginPath(); c.ellipse(ex, ey, s * 0.085, s * 0.06, 0.3, 0, TAU); c.fill();
      } else if (ch !== "N" && ch !== "G" && d < 0.26) {   // Grasbüschel
        const ex = cx + (zufall(x, y, 5) - 0.5) * s * 0.8, ey = cy + (zufall(x, y, 6) < 0.5 ? -1 : 1) * s * 0.36;
        c.strokeStyle = g.hecke[2]; c.lineWidth = Math.max(1, s * 0.025); c.lineCap = "round";
        for (let k = -1; k <= 1; k++) { c.beginPath(); c.moveTo(ex + k * s * 0.03, ey); c.quadraticCurveTo(ex + k * s * 0.05, ey - s * 0.08, ex + k * s * 0.09, ey - s * 0.13); c.stroke(); }
      }
    }
    // Hecken: eine gemeinsame Form aus Kreisen + Brücken zu den Nachbarn → weich gerundet, ohne Nähte
    const hecke = new Path2D(), r = s * 0.56, ist = (x, y) => x < 0 || y < 0 || x >= B || y >= H || F.z[y * B + x] === "#";
    for (let y = 0; y < H; y++) for (let x = 0; x < B; x++) { if (!ist(x, y)) continue; const [cx, cy] = mitte(x, y);
      hecke.moveTo(cx + r, cy); hecke.arc(cx, cy, r, 0, TAU);
      if (x + 1 < B && ist(x + 1, y)) hecke.rect(cx, cy - r, s, r * 2);
      if (y + 1 < H && ist(x, y + 1)) hecke.rect(cx - r, cy, r * 2, s);
      if (x + 1 < B && y + 1 < H && ist(x + 1, y) && ist(x, y + 1) && ist(x + 1, y + 1)) hecke.rect(cx, cy, s, s); }
    c.save(); c.translate(0, s * 0.17); c.fillStyle = "rgba(0,0,0,0.45)"; c.fill(hecke); c.restore();   // Schatten nach unten
    c.fillStyle = g.hecke[0]; c.fill(hecke);
    c.save(); c.translate(0, -s * 0.07); c.fillStyle = g.hecke[1]; c.fill(hecke); c.restore();
    c.save(); c.clip(hecke);
    for (let y = 0; y < H; y++) for (let x = 0; x < B; x++) { if (!ist(x, y)) continue; const [cx, cy] = mitte(x, y);
      if (!ist(x, y + 1)) { c.fillStyle = linear(c, 0, cy + s * 0.05, 0, cy + s * 0.6, ["rgba(0,0,0,0)", "rgba(0,0,0,0.34)"]); c.fillRect(cx - s * 0.62, cy + s * 0.05, s * 1.24, s * 0.57); }   // Schatten unten (weich)
      for (let k = 0; k < 12; k++) {   // Blätter: oben hell (Licht), unten dunkler
        const u = zufall(x, y, k + 20) - 0.5, v = zufall(y, x, k + 40) - 0.5, ly = cy + v * s * 1.05 - s * 0.05;
        const hell = v < -0.12 && !ist(x, y - 1) ? 3 : (v < 0.15 ? 2 : 1);
        c.fillStyle = g.hecke[hell]; c.globalAlpha = hell === 3 ? 0.55 : 0.75;
        c.beginPath(); c.ellipse(cx + u * s * 1.05, ly, s * 0.13, s * 0.065, zufall(x, y, k) * TAU, 0, TAU); c.fill(); }
      if (!ist(x, y - 1)) { c.globalAlpha = 0.35; c.fillStyle = g.hecke[3]; c.fillRect(cx - s * 0.5, cy - s * 0.6, s, s * 0.08); }   // Lichtkante oben
      c.globalAlpha = 1; }
    c.restore();
    for (let y = 0; y < H; y++) for (let x = 0; x < B; x++) {   // Blüten auf den Hecken
      if (!ist(x, y) || zufall(x, y, 77) > (g.sonne ? 0.1 : 0.17)) continue; const [cx0, cy0] = mitte(x, y);
      const cx = cx0 + (zufall(x, y, 78) - 0.5) * s * 0.6, cy = cy0 + (zufall(x, y, 79) - 0.6) * s * 0.5, br = s * (g.sonne ? 0.13 : 0.085);
      c.fillStyle = g.bluete; for (let k = 0; k < (g.sonne ? 9 : 5); k++) { const a = k * TAU / (g.sonne ? 9 : 5) + zufall(x, y, 80);
        c.beginPath(); c.ellipse(cx + Math.cos(a) * br, cy + Math.sin(a) * br, br * 0.75, br * 0.42, a, 0, TAU); c.fill(); }
      c.fillStyle = g.bluete2; c.beginPath(); c.arc(cx, cy, br * (g.sonne ? 0.7 : 0.5), 0, TAU); c.fill(); }
    // Wespennest (Papier-Nest mit Wellenringen) über den Nest-Feldern, Tor als kleines Zweig-Gatter
    const xs = F.nest.map(n => n[0]), ys = F.nest.map(n => n[1]);   // waagerechtes Nest oder hängendes (senkrechtes) Nest
    const [nx, ny] = mitte((Math.min(...xs) + Math.max(...xs)) / 2, (Math.min(...ys) + Math.max(...ys)) / 2);
    const nb = (Math.max(...xs) - Math.min(...xs) + 1) * s * 0.5, nh = (Math.max(...ys) - Math.min(...ys) + 1) * s * 0.47;
    c.fillStyle = "rgba(0,0,0,0.35)"; c.beginPath(); c.ellipse(nx, ny + s * 0.12, nb, nh + s * 0.04, 0, 0, TAU); c.fill();
    c.fillStyle = radial(c, nx - nb * 0.3, ny - nh * 0.5, Math.max(nb, nh) * 1.3, ["#d8c7a3", "#a38d69", "#6b5a42"]); c.beginPath(); c.ellipse(nx, ny, nb, nh, 0, 0, TAU); c.fill();
    c.save(); c.beginPath(); c.ellipse(nx, ny, nb, nh, 0, 0, TAU); c.clip(); c.lineWidth = Math.max(1, s * 0.035);
    for (let k = -Math.ceil(nh / (s * 0.11)); k <= Math.ceil(nh / (s * 0.11)); k++) { c.strokeStyle = k % 2 ? "rgba(90,70,45,0.45)" : "rgba(240,225,195,0.35)"; c.beginPath();
      for (let i = 0; i <= 12; i++) { const px = nx - nb + i * nb / 6, py = ny + k * s * 0.11 + Math.sin(i * 1.3 + k) * s * 0.025; if (i) c.lineTo(px, py); else c.moveTo(px, py); } c.stroke(); }
    c.restore();
    const [tx, ty] = mitte(F.tor[0], F.tor[1]);
    c.fillStyle = "#1c120c"; c.beginPath(); c.ellipse(tx, ty + (F.innen[1] - F.tor[1]) * s * 0.42, s * 0.22, s * 0.13, 0, 0, TAU); c.fill();   // Flugloch
    c.strokeStyle = "#6b4a2c"; c.lineWidth = Math.max(1.5, s * 0.06); c.lineCap = "round";
    c.beginPath(); c.moveTo(tx - s * 0.42, ty); c.lineTo(tx + s * 0.42, ty); c.stroke();
    c.lineWidth = Math.max(1, s * 0.035); c.beginPath(); c.moveTo(tx - s * 0.2, ty - s * 0.12); c.lineTo(tx - s * 0.12, ty); c.moveTo(tx + s * 0.15, ty); c.lineTo(tx + s * 0.25, ty + s * 0.1); c.stroke();
    // Durchschlupf: dunkle Öffnung in der Randhecke
    for (let y = 0; y < H; y++) { if (F.z[y * B] !== "<") continue; const [, cy] = mitte(0, y);
      [ox, ox + B * s].forEach(ex => { const gr = c.createRadialGradient(ex, cy, 0, ex, cy, s * 0.9);
        gr.addColorStop(0, "rgba(8,6,4,0.85)"); gr.addColorStop(1, "rgba(8,6,4,0)"); c.fillStyle = gr; c.beginPath(); c.ellipse(ex, cy, s * 0.55, s * 0.5, 0, 0, TAU); c.fill(); }); }
    // Abendlicht: bläuliche Dämmerung, Mondschein von oben links, warmer Laternenschein unten rechts, dunkle Ränder
    c.fillStyle = "rgba(24,22,72,0.2)"; c.fillRect(0, 0, w, h);
    lichtfleck(c, w * 0.15, -h * 0.1, h * 1.1, rgbo(150, 170, 255, 0.15));
    lichtfleck(c, w * 0.88, h * 0.95, h * 0.7, rgbo(255, 190, 110, 0.09));
    const vg = c.createRadialGradient(w / 2, h / 2, Math.min(w, h) * 0.45, w / 2, h / 2, Math.hypot(w, h) * 0.6);
    vg.addColorStop(0, "rgba(5,4,18,0)"); vg.addColorStop(1, "rgba(5,4,18,0.6)"); c.fillStyle = vg; c.fillRect(0, 0, w, h);
    return bg;
  }

  function kiIgel(c, x, y, R, blick, lauf, roll, kraft, t, einfach) {   // liebevoller kleiner Igel, von der Seite
    c.save(); c.translate(x, y); c.scale(blick, 1);
    c.fillStyle = "rgba(0,0,0,0.35)"; c.beginPath(); c.ellipse(0, R * 0.66, R * 0.95, R * 0.2, 0, 0, TAU); c.fill();
    if (kraft > 0 && !einfach) lichtfleck(c, -R * 0.1, -R * 0.05, R * 2.2, rgbo(255, 205, 90, 0.5 * kraft));
    if (roll < 0.6) [[-R * 0.5, 0], [R * 0.3, Math.PI], [-R * 0.22, Math.PI], [R * 0.55, 0]].forEach(([bx, ph]) => {   // Beinchen
      const hub = Math.max(0, Math.sin(lauf + ph)) * R * 0.16; c.fillStyle = "#4a2f1c"; c.beginPath(); c.ellipse(bx, R * 0.5 - hub, R * 0.12, R * 0.15, 0, 0, TAU); c.fill(); });
    const bx = -R * 0.12, by = 0;
    c.fillStyle = "#6b4a30"; c.beginPath(); c.ellipse(bx, by + R * 0.08, R * 0.82, R * 0.58, 0, 0, TAU); c.fill();   // Körper
    const fs = 1 - roll * 0.85;
    if (fs > 0.15) {   // Gesicht mit Schnäuzchen, Knopfnase, Auge mit Glanzpunkt, Bäckchen
      c.save(); c.translate(R * 0.32, R * 0.12); c.scale(fs, fs);
      c.fillStyle = einfach ? "#e4c497" : linear(c, 0, -R * 0.4, 0, R * 0.4, ["#f5e2c0", "#cfa674"]);
      c.beginPath(); c.moveTo(-R * 0.38, -R * 0.4); c.quadraticCurveTo(R * 0.38, -R * 0.44, R * 0.8, R * 0.04); c.quadraticCurveTo(R * 0.42, R * 0.4, -R * 0.32, R * 0.38); c.closePath(); c.fill();
      c.fillStyle = "#b8865a"; c.beginPath(); c.ellipse(-R * 0.08, -R * 0.36, R * 0.11, R * 0.09, -0.3, 0, TAU); c.fill();
      c.fillStyle = "#e8a8a0"; c.beginPath(); c.ellipse(-R * 0.08, -R * 0.35, R * 0.055, R * 0.045, -0.3, 0, TAU); c.fill();
      c.fillStyle = "#24160f"; c.beginPath(); c.arc(R * 0.8, R * 0.03, R * 0.11, 0, TAU); c.fill();
      c.fillStyle = "rgba(255,255,255,0.75)"; c.beginPath(); c.arc(R * 0.77, -R * 0.01, R * 0.035, 0, TAU); c.fill();
      const zu = mod(t + 0.7, 3.9) < 0.13 ? 0.15 : 1;
      c.fillStyle = "#1a100b"; c.beginPath(); c.ellipse(R * 0.3, -R * 0.1, R * 0.085, R * 0.1 * zu, 0, 0, TAU); c.fill();
      if (zu === 1) { c.fillStyle = "#ffffff"; c.beginPath(); c.arc(R * 0.33, -R * 0.14, R * 0.033, 0, TAU); c.fill(); }
      c.fillStyle = "rgba(240,110,110,0.35)"; c.beginPath(); c.ellipse(R * 0.3, R * 0.14, R * 0.1, R * 0.06, 0, 0, TAU); c.fill();
      c.strokeStyle = "#5a3a26"; c.lineWidth = Math.max(1, R * 0.04); c.lineCap = "round"; c.beginPath(); c.arc(R * 0.52, R * 0.16, R * 0.09, 0.3, 1.6); c.stroke();
      c.restore();
    }
    // Stachelkleid: Zacken entlang eines Bogens; beim Einrollen wird daraus eine Kugel
    const a2 = -Math.PI * 1.15, a1 = -Math.PI * 0.27 + roll * Math.PI * 1.05, L = a1 - a2, n = 2 * Math.round(8 + L * 2.2);
    c.beginPath();
    for (let i = 0; i <= n; i++) { const a = a2 + L * i / n, rr = i % 2 ? R * 0.74 : R * (1.02 + 0.05 * Math.sin(i * 1.7)); const px = bx + Math.cos(a) * rr, py = by + Math.sin(a) * rr;
      if (i) c.lineTo(px, py); else c.moveTo(px, py); }
    for (let i = 8; i >= 0; i--) { const a = a2 + L * i / 8; c.lineTo(bx + Math.cos(a) * R * 0.5, by + Math.sin(a) * R * 0.5); }
    c.closePath();
    c.fillStyle = einfach ? "#4a301f" : radial(c, bx - R * 0.15, by - R * 0.35, R * 1.15, [F(0xFF8C6242), F(0xFF4E3220), F(0xFF2A1910)]); c.fill();
    c.strokeStyle = kraft > 0 ? "rgba(255,214,110," + (0.55 + 0.4 * kraft).toFixed(2) + ")" : "rgba(255,232,195,0.55)";   // Lichtkante der Stacheln
    c.lineWidth = Math.max(1, R * (kraft > 0 ? 0.09 : 0.06)); c.lineCap = "round"; c.beginPath();
    for (let i = 0; i <= n; i += 2) { const a = a2 + L * i / n; if (!(kraft > 0) && (a > -Math.PI * 0.2 || a < -Math.PI * 0.95)) continue;
      const ca = Math.cos(a), sa = Math.sin(a); c.moveTo(bx + ca * R * 0.8, by + sa * R * 0.8); c.lineTo(bx + ca * R * 0.98, by + sa * R * 0.98); }
    c.stroke();
    c.restore();
  }

  function kiWespe(c, x, y, r, farbe, blick, t, i, angst, weiss, benommen) {   // Wespe: gestreifter Hinterleib, schwirrende Flügel, Fühler
    c.save(); c.translate(x, y);
    c.fillStyle = "rgba(0,0,0,0.25)"; c.beginPath(); c.ellipse(0, r * 1.05, r * 0.65, r * 0.16, 0, 0, TAU); c.fill();
    c.scale(blick, 1);
    const leib = angst ? (weiss ? "#f4f7ff" : "#c3cde3") : farbe, streif = angst ? "#7d8aa8" : "#2b1c12";
    const fl = 0.45 + 0.55 * Math.abs(Math.sin(t * 41 + i * 1.7));
    c.fillStyle = "rgba(225,240,255,0.4)"; c.strokeStyle = "rgba(255,255,255,0.65)"; c.lineWidth = Math.max(1, r * 0.05);
    c.beginPath(); c.ellipse(-r * 0.12, -r * 0.52, r * 0.3, r * 0.6 * fl, -0.55, 0, TAU); c.fill(); c.stroke();
    c.beginPath(); c.ellipse(r * 0.16, -r * 0.48, r * 0.24, r * 0.5 * fl, 0.35, 0, TAU); c.fill(); c.stroke();
    c.fillStyle = streif; c.beginPath(); c.moveTo(-r * 0.98, r * 0.12); c.lineTo(-r * 1.22, r * 0.24); c.lineTo(-r * 0.94, r * 0.28); c.fill();   // Stachel
    c.save(); c.beginPath(); c.ellipse(-r * 0.48, r * 0.12, r * 0.55, r * 0.38, -0.12, 0, TAU); c.fillStyle = leib; c.fill(); c.clip();
    c.fillStyle = streif; for (let k = 0; k < 3; k++) c.fillRect(-r * 0.86 + k * r * 0.3, -r, r * 0.13, r * 2);
    c.fillStyle = "rgba(255,255,255,0.3)"; c.beginPath(); c.ellipse(-r * 0.45, -r * 0.08, r * 0.35, r * 0.1, -0.12, 0, TAU); c.fill();
    c.restore();
    c.strokeStyle = streif; c.lineWidth = Math.max(1, r * 0.06); c.lineCap = "round"; c.beginPath();   // Beinchen
    for (let k = 0; k < 3; k++) { c.moveTo(r * (0.02 + k * 0.12), r * 0.18); c.lineTo(r * (-0.04 + k * 0.14), r * 0.42 + Math.sin(t * 9 + k + i) * r * 0.04); } c.stroke();
    c.fillStyle = angst ? "#9aa6c2" : "#3a2818"; c.beginPath(); c.ellipse(r * 0.12, r * 0.02, r * 0.24, r * 0.22, 0, 0, TAU); c.fill();   // Brust
    c.fillStyle = leib; c.beginPath(); c.arc(r * 0.5, -r * 0.05, r * 0.27, 0, TAU); c.fill();   // Kopf
    const w = Math.sin(t * 5 + i) * r * 0.06;   // Fühler
    c.strokeStyle = streif; c.lineWidth = Math.max(1, r * 0.045); c.beginPath();
    c.moveTo(r * 0.55, -r * 0.28); c.quadraticCurveTo(r * 0.6, -r * 0.62, r * 0.82 + w, -r * 0.7);
    c.moveTo(r * 0.45, -r * 0.3); c.quadraticCurveTo(r * 0.42, -r * 0.66, r * 0.58 - w, -r * 0.8); c.stroke();
    c.fillStyle = streif; c.beginPath(); c.arc(r * 0.82 + w, -r * 0.7, r * 0.05, 0, TAU); c.arc(r * 0.58 - w, -r * 0.8, r * 0.05, 0, TAU); c.fill();
    if (benommen) { c.strokeStyle = "#1d1410"; c.lineWidth = Math.max(1, r * 0.05); c.beginPath();   // Kringel-Augen
      c.arc(r * 0.6, -r * 0.08, r * 0.08, 0, Math.PI * 1.6); c.stroke(); }
    else { c.fillStyle = "#1d1410"; c.beginPath(); c.ellipse(r * 0.6, -r * 0.08, r * (angst ? 0.08 : 0.11), r * (angst ? 0.11 : 0.15), 0, 0, TAU); c.fill();
      c.fillStyle = "#ffffff"; c.beginPath(); c.arc(r * 0.63, -r * 0.14, r * 0.04, 0, TAU); c.fill();
      if (!angst) { c.strokeStyle = "#1d1410"; c.lineWidth = Math.max(1, r * 0.05); c.beginPath(); c.moveTo(r * 0.47, -r * 0.27); c.lineTo(r * 0.7, -r * 0.21); c.stroke(); }   // grimmige Braue
      else { c.strokeStyle = "#5a6684"; c.lineWidth = Math.max(1, r * 0.04); c.beginPath(); c.moveTo(r * 0.5, r * 0.1);   // zittriger Mund
        c.quadraticCurveTo(r * 0.56, r * 0.04, r * 0.62, r * 0.1); c.quadraticCurveTo(r * 0.68, r * 0.16, r * 0.74, r * 0.08); c.stroke(); } }
    c.restore();
    if (benommen) for (let k = 0; k < 3; k++) { const a = t * 4 + k * TAU / 3;   // Sternchen kreisen über dem Kopf
      c.fillStyle = k === 1 ? "#fff3a0" : "#ffd447"; sternPfad(c, x + Math.cos(a) * r * 0.55, y - r * 0.95 + Math.sin(a) * r * 0.18, r * 0.16); c.fill(); }
  }

  MALER.spiel_keksigel = function (c, w, h, t, p) {
    const z = retroZustand(c, "keksigel", w, h, () => ({ level: 0 }));
    const dt = retroDt(z, t), ich = selbst("spiel_keksigel");
    if (z.ichWar !== ich || !z.F) { z.ichWar = ich; z.punkte = 0; kiLevel(z, 1, w, h, p, ich); }
    const F = z.F, s = z.s, ox = z.ox, oy = z.oy, I = z.igel;
    const L = z.level, vIgel = Math.min(7.6, 5.6 + 0.25 * (L - 1)) * (z.kraft > 0 ? 1.06 : 1), vWespe = Math.min(7.3, 4.9 + 0.3 * (L - 1)) * (ich ? 1 : 0.93);
    z.zeit += dt;
    const punkte = (n, klang, opt, x, y) => { z.punkte += n; spielPunkt("spiel_keksigel", n, klang, opt);
      if (x !== undefined && n >= 50) z.texte.push({ x, y, txt: "+" + n, a: 1, gr: n >= 100 ? 1.25 : 1 }); };
    const px = x => ox + (x + 0.5) * s, py = y => oy + (y + 0.5) * s;
    const igelWahl = e => {
      if (ich) { if (z.wunsch >= 0 && kiIgelFrei(F, e.x + KI_R[z.wunsch][0], e.y + KI_R[z.wunsch][1])) { const r = z.wunsch; z.wunsch = -1; return r; }
        return e.r >= 0 && kiIgelFrei(F, e.x + KI_R[e.r][0], e.y + KI_R[e.r][1]) ? e.r : -1; }
      return kiDenken(z, F, e);
    };
    const igelAn = e => {   // Feldmitte erreicht: Keks?
      const i = e.y * F.B + e.x, k = z.kekse[i]; if (!k) return;
      z.kekse[i] = 0; z.rest--; z.roll = k === 2 ? 1 : 0.5; z.biss++;
      if ((z.biss === 70 || z.biss === 170) && z.fruchtMarke < z.biss) { z.fruchtMarke = z.biss; z.frucht = { uhr: 9.5 }; }   // je Marke einmal
      for (let n = 0; n < (k === 2 ? 16 : 7); n++) { const a = Math.random() * TAU, v = (0.6 + Math.random() * 1.6) * s;
        z.teile.push({ x: px(e.x), y: py(e.y), vx: Math.cos(a) * v, vy: Math.sin(a) * v - s * 1.2, l: 0.5 + Math.random() * 0.4, f: k === 2 ? (n % 3 ? "#3b2112" : "#c98b3f") : (n % 2 ? "#e9b86a" : "#b67a35"), art: 0 }); }
      if (k === 1) punkte(10, "knusper", { variante: z.biss % 4 });
      else { punkte(50, "gross", undefined, px(e.x), py(e.y) - s * 0.4); z.kraft = Math.max(3, 7.5 - 0.6 * (L - 1)); z.kraftVoll = z.kraft; z.kombo = 0;
        z.wespen.forEach(wp => { if (wp.zustand === "jagd") { if (!wp.angst) kiUmkehr(F, wp); wp.angst = true; } }); }
    };
    // ---- Eingabe (selbst gespielt): Wischen / Bildschirm-Pfeile / Pfeiltasten, Tipp neben den Igel; Puffer bis zur nächsten Kreuzung
    if (ich) {
      const K = SPIEL.knopf, W = SPIEL.wisch || (K.l ? "l" : K.r ? "r" : K.o ? "o" : K.u ? "u" : null); SPIEL.wisch = null;
      const nr = { r: 0, u: 1, l: 2, o: 3 }[W]; if (nr !== undefined) z.wunsch = nr;
      if (SPIEL.tipp !== z.tipp) { z.tipp = SPIEL.tipp; const [gx, gy] = kiPos(I), dx = SPIEL.x - px(gx), dy = SPIEL.y - py(gy);
        if (Math.hypot(dx, dy) > s * 0.6) z.wunsch = Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? 0 : 2) : (dy > 0 ? 1 : 3); }
      if (z.phase === "spiel" && z.wunsch >= 0 && I.r >= 0 && z.wunsch === (I.r + 2) % 4) { kiUmkehr(F, I); z.wunsch = -1; }
    }
    // ---- Ablauf: bereit → spiel → (autsch | geschafft → blende) → bereit
    z.uhr -= dt;
    if (z.phase === "spiel") {
      if (!ich && I.r >= 0 && z.uhr < -0.5) {   // Vorführung: kommt eine Wespe genau entgegen, kehrt der Igel um
        const [gx, gy] = kiPos(I);
        const nah = z.wespen.some(wp => { if (wp.zustand !== "jagd" || (wp.angst && z.kraft > 1)) return false; const [wx, wy] = kiPos(wp), dx = wx - gx, dy = wy - gy;
          const vor = dx * KI_R[I.r][0] + dy * KI_R[I.r][1], quer = Math.abs(dx * KI_R[I.r][1]) + Math.abs(dy * KI_R[I.r][0]); return quer < 0.5 && vor > 0 && vor < 1.7; });
        if (nah) { kiUmkehr(F, I); z.uhr = 0; }
      }
      kiSchritt(F, I, vIgel * dt, igelWahl, igelAn);
      if (I.r >= 0) { I.lauf += dt * vIgel * 5.5; if (KI_R[I.r][0]) I.blick = KI_R[I.r][0]; }
      if (z.kraft > 0) { z.kraft -= dt; if (z.kraft <= 0) z.wespen.forEach(wp => { wp.angst = false; }); }
      else {   // Takt Rückzug/Jagd läuft nur ohne Kraft; beim Wechsel kehren die jagenden Wespen um (sichtbares Zeichen)
        z.taktUhr += dt;
        if (z.taktUhr >= kiTaktDauer(L, z.taktNr)) { z.taktUhr = 0; z.taktNr++; z.wespen.forEach(wp => { if (wp.zustand === "jagd" && !wp.angst) kiUmkehr(F, wp); }); }
      }
      z.rueck = kiRueckzug(z);
      if (z.frucht) {   // Bonusfrucht am Start des Igels
        z.frucht.uhr -= dt; const [fx, fy] = F.start, [ix0, iy0] = kiPos(I);
        if (Math.abs(ix0 - fx) < 0.5 && Math.abs(iy0 - fy) < 0.5) {
          punkte(kiFruchtWert(L), "saftig", undefined, px(fx), py(fy) - s * 0.4); z.fruechte = (z.fruechte || []).concat(z.fruchtArt).slice(-7); z.frucht = null;
          for (let n = 0; n < 12; n++) { const a = Math.random() * TAU, v = (1 + Math.random() * 1.8) * s; z.teile.push({ x: px(fx), y: py(fy), vx: Math.cos(a) * v, vy: Math.sin(a) * v - s, l: 0.6, f: ["#ff5a6e", "#9a6ad8", "#e4e25a"][z.fruchtArt], art: 0 }); }
        } else if (z.frucht.uhr <= 0) z.frucht = null;
      }
      z.wespen.forEach((wp, i) => kiWespeZug(z, F, wp, i, dt, vWespe, L));
      const [gx, gy] = kiPos(I);
      for (const wp of z.wespen) {   // Berührung?
        if (wp.zustand !== "jagd") continue; const [wx, wy] = kiPos(wp); let dx = Math.abs(wx - gx); dx = Math.min(dx, F.B - dx);
        if (dx > 0.6 || Math.abs(wy - gy) > 0.6) continue;
        if (wp.angst) {   // weggeschubst: benommen zurück ins Nest
          z.kombo++; wp.zustand = "heim"; wp.angst = false; wp.stoss = 1; const ab = Math.hypot(wx - gx, wy - gy) || 1; wp.sx = (wx - gx) / ab; wp.sy = (wy - gy) / ab;
          punkte(Math.min(1600, 200 * 2 ** (z.kombo - 1)), "bonk", undefined, px(wx), py(wy) - s * 0.5);
          for (let n = 0; n < 10; n++) { const a = Math.random() * TAU, v = (1 + Math.random() * 2) * s; z.teile.push({ x: px(wx), y: py(wy), vx: Math.cos(a) * v, vy: Math.sin(a) * v, l: 0.6, f: "#ffe27a", art: 1 }); }
        } else { z.phase = "autsch"; z.uhr = 1.6; spielLeben("spiel_keksigel", "autsch"); break; }
      }
      if (z.phase === "spiel" && z.rest <= 0) { z.phase = "geschafft"; z.uhr = 1.9; punkte(250, "level", undefined, px(gx), py(gy) - s * 0.6); }
    } else if (z.phase === "bereit") { if (z.uhr <= 0) z.phase = "spiel"; }
    else if (z.phase === "autsch") {
      I.drehung = (I.drehung || 0) + dt * 9;
      if (z.uhr <= 0) { if (ich && SPIEL.leben !== null && SPIEL.leben <= 0) { z.punkte = 0; kiLevel(z, 1, w, h, p, ich); } else kiAufstellen(z, F, 1.1); }
    } else if (z.phase === "geschafft") { if (z.uhr <= 0) { z.phase = "blende"; z.uhr = 0.7; } }
    else if (z.phase === "blende") { if (z.uhr <= 0) {
      if (L % 3 === 0) { z.phase = "pause"; z.uhr = 5.5; z.pauseTipp = SPIEL.tipp; }   // nach jedem dritten Garten: Zwischenszene
      else kiLevel(z, L + 1, w, h, p, ich); } }
    else if (z.phase === "pause") { if (z.uhr <= 0 || (ich && SPIEL.tipp !== z.pauseTipp)) kiLevel(z, L + 1, w, h, p, ich); }   // Tipp überspringt
    z.roll = Math.max(0, z.roll - dt * 6);
    // Summen der nächsten Wespe (0…1 nach Nähe), nur im Spiel
    if (ich) { let nah = 0; if (z.phase === "spiel") { const [gx, gy] = kiPos(I);
        z.wespen.forEach(wp => { if (wp.zustand !== "jagd" || wp.angst) return; const [wx, wy] = kiPos(wp); nah = Math.max(nah, klemm(1 - Math.hypot(wx - gx, wy - gy) / 8, 0, 1)); }); }
      dauerTon("spiel_keksigel", "summen", nah > 0.03 ? nah * 0.9 : 0); }

    if (z.phase === "pause") kiZwischen(c, z, w, h, ich); else kiZeichnen(c, z, w, h, t, p, dt, ich);
  };
  function kiZwischen(c, z, w, h, ich) {   // 30.11.2026: kleine eigene Zwischenszene – Igel flüchtet vor der Wespe, kommt leuchtend zurück
    const u = 5.5 - z.uhr, s = z.s, g = z.garten, R = s * 0.9, boden = h * 0.64;
    c.fillStyle = linear(c, 0, 0, 0, h, g.himmel); c.fillRect(0, 0, w, h);
    lichtfleck(c, w * 0.8, h * 0.2, s * 3.2, rgbo(255, 240, 200, 0.16)); c.fillStyle = "#fff3d0"; c.beginPath(); c.arc(w * 0.8, h * 0.2, s * 0.8, 0, TAU); c.fill();
    for (let i = 0; i < 40; i++) { c.fillStyle = "rgba(255,250,230," + (0.3 + 0.5 * zufall(i, 51)).toFixed(2) + ")"; c.fillRect(zufall(i, 52) * w, zufall(i, 53) * h * 0.5, 2, 2); }
    // hintere Hecke (dunkel, mit Blüten), Kiesweg, vordere Hecke – gibt der Szene Tiefe
    const hinten = boden - R * 0.9, weg0 = boden + R * 0.45, weg1 = boden + R * 1.5;
    c.fillStyle = g.hecke[0]; c.fillRect(0, hinten, w, weg0 - hinten);
    for (let x = 0, i = 0; x < w + s; x += s * 1.1, i++) { c.beginPath(); c.arc(x, hinten + s * 0.1, s * (0.55 + zufall(i, 55) * 0.3), Math.PI, 0); c.fill(); }
    for (let i = 0; i < 60; i++) { c.fillStyle = i % 3 ? g.hecke[1] : g.hecke[2]; c.globalAlpha = 0.5; c.beginPath();
      c.ellipse(zufall(i, 56) * w, hinten + zufall(i, 57) * (weg0 - hinten), s * 0.16, s * 0.08, zufall(i, 58) * 3, 0, TAU); c.fill(); }
    c.globalAlpha = 1;
    for (let i = 0; i < 18; i++) { const bx = zufall(i, 59) * w, by = hinten + s * 0.1 + zufall(i, 60) * (weg0 - hinten) * 0.6;
      c.fillStyle = g.bluete; c.beginPath(); c.arc(bx, by, s * 0.13, 0, TAU); c.fill(); c.fillStyle = g.bluete2; c.beginPath(); c.arc(bx, by, s * 0.05, 0, TAU); c.fill(); }
    c.fillStyle = linear(c, 0, weg0, 0, weg1, [g.kiesHell, g.kies, g.kiesDunkel]); c.fillRect(0, weg0, w, weg1 - weg0);
    for (let i = 0; i < 140; i++) { c.fillStyle = i % 2 ? g.kiesHell : g.kiesDunkel; c.globalAlpha = 0.6; c.beginPath();
      c.ellipse(zufall(i, 61) * w, weg0 + zufall(i, 62) * (weg1 - weg0), s * 0.05, s * 0.035, 0, 0, TAU); c.fill(); }
    c.globalAlpha = 1;
    c.fillStyle = g.hecke[1]; c.fillRect(0, weg1 + s * 0.6, w, h - weg1);
    for (let x = 0, i = 0; x < w + s; x += s * 1.2, i++) { c.beginPath(); c.arc(x, weg1 + s * 0.85, s * (0.6 + zufall(i, 63) * 0.25), Math.PI, 0); c.fill(); }
    for (let i = 0; i < 80; i++) { c.fillStyle = i % 2 ? g.hecke[2] : g.hecke[3]; c.globalAlpha = 0.45; c.beginPath();
      c.ellipse(zufall(i, 64) * w, weg1 + s * 0.2 + zufall(i, 65) * (h - weg1), s * 0.18, s * 0.09, zufall(i, 66) * 3, 0, TAU); c.fill(); }
    c.globalAlpha = 1;
    if (u < 2.7) {   // 1. der Igel flitzt nach links, die Wespe dicht dahinter
      const ix = w * (1.1 - u / 2.6 * 1.35);
      kiIgel(c, ix, boden, R, -1, u * 40, 0, 0, u);
      kiWespe(c, ix + s * 2.4, boden - R * 0.7 + Math.sin(u * 9) * s * 0.15, R * 0.8, KI_WESPEN[0].farbe, -1, u, 0, false, false, false);
    } else if (u > 2.9) {   // 2. zurück mit Schokokeks-Glanz: groß und golden, die Wespe flieht blass
      const q = (u - 2.9) / 2.4, ix = w * (-0.12 + q * 1.35);
      kiWespe(c, ix + s * 2.8, boden - R * 0.8 + Math.sin(u * 14) * s * 0.22, R * 0.8, KI_WESPEN[0].farbe, 1, u, 0, true, mod(u * 6, 1) < 0.5, false);
      kiIgel(c, ix, boden - R * 0.35, R * 1.5, 1, u * 40, 0, 1, u);
    }
    c.textAlign = "center"; c.font = `600 ${Math.round(s * 0.45)}px system-ui, sans-serif`; c.fillStyle = "rgba(255,244,220,0.8)";
    c.fillText("Verschnaufpause im Garten 🌙", w / 2, h * 0.16);
    if (ich) { c.font = `${Math.round(s * 0.3)}px system-ui, sans-serif`; c.fillStyle = "rgba(255,244,220,0.6)"; c.fillText("Tippen = weiter", w / 2, h * 0.16 + s * 0.6); }
    c.textAlign = "left";
    const a = Math.max(klemm(1 - u / 0.5, 0, 1), klemm((u - 5) / 0.5, 0, 1));   // weich ein- und ausblenden
    if (a > 0) { c.fillStyle = "rgba(6,5,14," + a.toFixed(3) + ")"; c.fillRect(0, 0, w, h); }
  }
  function kiZeichnen(c, z, w, h, t, p, dt, ich) {   // Bild: Hilfsbild, Kekse, Figuren, Partikel, Glühwürmchen, Anzeige, Blende
    const F = z.F, s = z.s, ox = z.ox, oy = z.oy, I = z.igel, L = z.level, px = x => ox + (x + 0.5) * s, py = y => oy + (y + 0.5) * s;
    const puls = 1 + Math.sin(t * 5) * 0.08, kb = z.bilder.klein, gb = z.bilder.gross, kw = kb.width, gw0 = gb.width * puls;
    if (!z.bg) { z.bg = kiHintergrund(z, F, z.garten, w, h); z.bgK = leinwand(w, h); z.bgK.getContext("2d").drawImage(z.bg, 0, 0); z.gemalt = new Uint8Array(z.kekse.length); }
    // Butterkekse liegen im zweiten Hilfsbild (bgK): nur ein gefressener Keks wird dort übermalt – pro Bild bleibt EIN Kopiervorgang
    const kc = z.bgK.getContext("2d");
    for (let i = 0; i < z.kekse.length; i++) { const k = z.kekse[i] === 1 ? 1 : 0; if (k === z.gemalt[i]) continue; z.gemalt[i] = k;
      const x = i % F.B, y = (i - x) / F.B, cx = px(x), cy = py(y), qx = Math.floor(cx - kw / 2) - 1, qy = Math.floor(cy - kw / 2) - 1, qb = kw + 3;
      kc.drawImage(z.bg, qx, qy, qb, qb, qx, qy, qb, qb); if (k) kc.drawImage(kb, cx - kw / 2, cy - kw / 2); }
    c.drawImage(z.bgK, 0, 0);
    for (let i = 0; i < z.kekse.length; i++) { if (z.kekse[i] !== 2) continue; const x = i % F.B, y = (i - x) / F.B, cx = px(x), cy = py(y);
      lichtfleck(c, cx, cy, s * 0.75 * puls, rgbo(255, 200, 120, 0.28)); c.drawImage(gb, cx - gw0 / 2, cy - gw0 / 2, gw0, gw0); }
    if (z.frucht && z.fruchtBilder && (z.frucht.uhr > 2 || mod(t * 4, 1) < 0.6)) {   // Bonusfrucht: wippt sanft, blinkt kurz vor dem Verschwinden
      const fb = z.fruchtBilder[z.fruchtArt], fx = px(F.start[0]), fy = py(F.start[1]) + Math.sin(t * 3) * s * 0.05;
      lichtfleck(c, fx, fy, s * 0.8, rgbo(255, 240, 180, 0.25)); c.drawImage(fb, fx - fb.width / 2, fy - fb.width / 2); }
    c.save(); c.beginPath(); c.rect(ox, oy - s, F.B * s, (F.H + 1) * s); c.clip();   // Figuren verschwinden sauber im Durchschlupf
    const blass = z.phase === "autsch" ? klemm(z.uhr / 1.6, 0.25, 1) : 1;
    z.wespen.forEach((wp, i) => {
      let [wx, wy] = kiPos(wp); if (wp.zustand === "nest") wx += (i === 3 ? 0.18 : 0) + Math.sin(t * 2 + i) * 0.12;
      let sx = px(wx), sy = py(wy) - s * 0.12 + Math.sin(t * 6 + i * 2) * s * 0.06;
      if (wp.stoss > 0) { const q = Math.sin((1 - wp.stoss) * Math.PI) * s * 0.9; sx += wp.sx * q; sy += wp.sy * q; }
      const weiss = wp.angst && z.kraft < 1.6 && mod(t * 6, 1) < 0.5;
      c.globalAlpha = (wp.zustand === "heim" ? 0.75 : 1) * blass;
      kiWespe(c, sx, sy, s * 0.36, KI_WESPEN[i].farbe, wp.blick, t, i, wp.angst, weiss, wp.zustand === "heim");
    });
    c.globalAlpha = 1;
    const [gx, gy] = kiPos(I), ix = px(gx), iy = py(gy) - s * 0.06 - (z.phase === "geschafft" ? Math.abs(Math.sin(z.uhr * 7)) * s * 0.35 : 0);
    const roll = z.phase === "autsch" ? 1 : z.roll * 0.8, kraft = z.kraft > 0 ? (z.kraft < 1.6 ? (mod(t * 6, 1) < 0.5 ? 1 : 0.35) : 1) : 0;
    if (z.phase === "autsch") { c.save(); c.translate(ix, iy); c.rotate(I.drehung); kiIgel(c, 0, 0, s * 0.46, I.blick, 0, 1, 0, t); c.restore(); }
    else kiIgel(c, ix, iy, s * 0.46, I.blick, I.lauf, roll, kraft, t);
    c.restore();
    // Partikel: Krümel (fallen), Sternchen (Schubs)
    z.teile = z.teile.filter(q => (q.l -= dt) > 0).slice(-160);
    z.teile.forEach(q => { q.x += q.vx * dt; q.y += q.vy * dt; if (!q.art) q.vy += s * 7 * dt; else { q.vx *= 0.92; q.vy *= 0.92; }
      c.globalAlpha = klemm(q.l * 2, 0, 1); c.fillStyle = q.f;
      if (q.art) { sternPfad(c, q.x, q.y, s * 0.09); c.fill(); } else c.fillRect(q.x - s * 0.035, q.y - s * 0.035, s * 0.07, s * 0.07); });
    c.globalAlpha = 1;
    // Glühwürmchen (Abendlicht)
    const ng = klemm(Math.round(14 * p.menge), 4, 18);
    for (let i = 0; i < ng; i++) { const gx2 = (zufall(i, 31) + Math.sin(t * 0.13 * (1 + zufall(i, 32)) + i) * 0.06) * w,
      gy2 = (zufall(i, 33) * 0.9 + 0.05 + Math.sin(t * 0.21 * (1 + zufall(i, 34)) + i * 2) * 0.04) * h, an = Math.pow(Math.max(0, Math.sin(t * (0.8 + zufall(i, 35)) + i * 1.7)), 2);
      if (an > 0.02) { if (an > 0.55) lichtfleck(c, gx2, gy2, s * 0.6, rgbo(200, 255, 120, 0.22 * an)); glimmer(c, gx2, gy2, s * 0.2, rgbo(215, 255, 130, 0.3 + 0.7 * an)); } }
    // schwebende Punkte
    z.texte = z.texte.filter(q => (q.a -= dt * 0.9) > 0);
    c.textAlign = "center"; c.lineJoin = "round";
    z.texte.forEach(q => { q.y -= s * 0.9 * dt; c.globalAlpha = klemm(q.a * 1.6, 0, 1); c.font = `bold ${Math.round(s * 0.42 * q.gr)}px system-ui, sans-serif`;
      c.lineWidth = Math.max(2, s * 0.08); c.strokeStyle = "rgba(40,20,5,0.8)"; c.strokeText(q.txt, q.x, q.y); c.fillStyle = "#ffe9a8"; c.fillText(q.txt, q.x, q.y); });
    c.globalAlpha = 1;
    // HUD dezent: Punkte links, rechts Garten/Level und die Leben als kleine Igel (die Mitte bleibt frei für Spielname und 🎮-Uhr)
    // Gate 2 (30.11.): Schrift an der Feldgröße deckeln, Zeile dicht über dem Feld – sonst wird sie beim schmaleren Feld riesig
    const hy = Math.max(oy * 0.55, oy - s * 0.75), fz = Math.round(klemm(oy * 0.42, 12, s * 0.7));
    c.font = `600 ${fz}px system-ui, sans-serif`; c.fillStyle = "rgba(255,244,220,0.85)";
    c.textAlign = "left"; c.fillText("Punkte " + (ich ? SPIEL.punkte : z.punkte), ox + s * 0.2, hy + fz * 0.35);
    const leben = ich && SPIEL.leben !== null ? Math.max(0, SPIEL.leben) : 3;
    for (let k = 0; k < leben; k++) kiIgel(c, ox + F.B * s - s * (0.5 + k * 0.85), hy, fz * 0.5, 1, 0, 0, 0, 1, true);
    c.textAlign = "right"; c.fillStyle = "rgba(255,244,220,0.6)"; c.fillText(z.garten.name + " · Level " + L, ox + F.B * s - s * (0.5 + Math.max(leben, 1) * 0.85), hy + fz * 0.35);
    // gesammelte Früchte klein unten rechts unter dem Feld (Rand ist schmal: höchstens 60 % davon)
    // Gate 2: die Leiste wird nur neu gemalt, wenn eine Frucht dazukommt – pro Bild bleibt EIN Kopiervorgang
    if (z.fruechte && z.fruechte.length && z.fruchtBilder) { const rand = h - (oy + F.H * s), g2 = Math.round(Math.min(s * 0.7, rand * 0.6));
      if (g2 >= 8) { const schl = z.fruechte.join("") + "/" + g2;
        if (!z.leiste || z.leiste.schl !== schl) { const n = z.fruechte.length, bl = leinwand(Math.ceil(g2 * 1.15 * n), g2), d = bl.getContext("2d");
          z.fruechte.forEach((a, k) => { d.drawImage(z.fruchtBilder[a], bl.width - g2 * 1.15 * (k + 1), 0, g2, g2); }); z.leiste = { schl, bild: bl }; }
        c.drawImage(z.leiste.bild, ox + F.B * s - z.leiste.bild.width, oy + F.H * s + (rand - g2) / 2); } }
    // Titel und Blende
    if (z.phase === "bereit" && z.titel) { const a = klemm(z.uhr * 1.5, 0, 1);
      c.globalAlpha = a; c.textAlign = "center"; c.font = `bold ${Math.round(s * 0.9)}px system-ui, sans-serif`; c.lineWidth = s * 0.12; c.strokeStyle = "rgba(20,12,30,0.7)";
      c.strokeText(z.titel, w / 2, oy + F.H * s * 0.42); c.fillStyle = "#fff1c8"; c.fillText(z.titel, w / 2, oy + F.H * s * 0.42);
      c.font = `600 ${Math.round(s * 0.5)}px system-ui, sans-serif`; c.fillStyle = "#e9f7d8"; c.strokeText(z.garten.name, w / 2, oy + F.H * s * 0.56); c.fillText(z.garten.name, w / 2, oy + F.H * s * 0.56);
      if (ich && L === 1) { c.font = `${Math.round(s * 0.36)}px system-ui, sans-serif`; c.fillStyle = "rgba(255,244,220,0.85)";
        c.fillText("Finger auflegen und ziehen (Joystick), Pfeile oder neben den Igel tippen – er biegt an der nächsten Kreuzung ab", w / 2, oy + F.H * s * 0.66); }
      c.globalAlpha = 1; }
    if (z.phase === "geschafft") { c.textAlign = "center"; c.font = `bold ${Math.round(s * 0.8)}px system-ui, sans-serif`; c.lineWidth = s * 0.12; c.strokeStyle = "rgba(20,12,30,0.7)";
      c.strokeText("Garten geschafft! 🍪", w / 2, oy + F.H * s * 0.45); c.fillStyle = "#fff1c8"; c.fillText("Garten geschafft! 🍪", w / 2, oy + F.H * s * 0.45); }
    const blende = z.phase === "blende" ? 1 - z.uhr / 0.7 : (z.ein > 0 ? z.ein : 0);
    if (z.ein > 0) z.ein = Math.max(0, z.ein - dt / 0.7);
    if (blende > 0) { c.fillStyle = "rgba(6,5,14," + klemm(blende, 0, 1).toFixed(3) + ")"; c.fillRect(0, 0, w, h); }
    c.textAlign = "left";
  }
  function kiLevel(z, L, w, h, p, ich) {   // neuer Garten: Feld, Kekse, Hilfsbild, Figuren; kleine eigene Melodie beim Start
    const g = KI_GAERTEN[(L - 1) % KI_GAERTEN.length], F = kiFeld(g);
    // 30.11.2026 (Gate 2): beim Selbstspielen sitzt das Tastenkreuz rechts unten (≈ 11 % der Breite) – Feld dann schmaler
    const s = Math.min(w * (ich ? 0.76 : 1) / F.B, h * 0.9 / F.H) * 0.98;
    Object.assign(z, { level: L, garten: g, F, s, ox: (w - F.B * s) / 2, oy: h - F.H * s - (h - F.H * s) * 0.3, bg: null, bgK: null, bilder: kiKeksBilder(s),
      kekse: new Uint8Array(F.B * F.H), rest: 0, kraft: 0, kombo: 0, roll: 0, biss: 0, teile: [], texte: [], wunsch: -1, tipp: SPIEL.tipp,
      zeit: 0, titel: "Level " + L, ein: L > 1 ? 1 : 0, fruchtMarke: 0, fruchtArt: (L - 1) % KI_GAERTEN.length,
      fruchtBilder: z.fruchtS === s && z.fruchtBilder ? z.fruchtBilder : KI_FRUECHTE.map((_, a) => kiFruchtBild(a, s)), fruchtS: s });   // nur bei neuer Größe neu malen
    if (L === 1) z.fruechte = [];
    if (z.oy < h * 0.06) z.oy = h * 0.06;
    F.z.forEach((ch, i) => { if (ch === "." || ch === "o") { z.kekse[i] = ch === "o" ? 2 : 1; z.rest++; } });
    z.wegRaus = kiWeite(F, [F.ausgang], (x, y) => kiWespeFrei(F, x, y, true));
    z.wegHeim = kiWeite(F, [F.innen], (x, y) => kiWespeFrei(F, x, y, true));
    z.beet = [[6, 10], [20, 4], [6, 4]][(L - 1) % 3];
    kiAufstellen(z, F, 2.2);
    if (ich && !IM_WORKER && self.SPIELTON) KI_MELODIE.forEach(([hz, ab]) => setTimeout(() => {
      if (selbst("spiel_keksigel")) { try { SPIELTON.note(hz, 0.16, { art: "glocke" }); } catch (e) { /* ohne Ton weiter */ } } }, 450 + ab * 1000));
  }
  function kiAufstellen(z, F, warte) {   // Igel an den Start, Wespen ins Nest (gestaffelt hinaus)
    z.igel = { x: F.start[0], y: F.start[1], r: -1, f: 0, lauf: 0, blick: 1, drehung: 0 };
    const tempo = Math.max(0.45, 1 - 0.1 * (z.level - 1));
    z.wespen = KI_WESPEN.map((k, i) => { const n = F.nest[[1, 0, 2, 1][i] % F.nest.length];
      return { x: n[0], y: n[1], r: -1, f: 0, zustand: "nest", warte: warte * 0.4 + (0.4 + i * 2.2) * tempo, angst: false, blick: i % 2 ? -1 : 1, stoss: 0, sx: 0, sy: 0 }; });
    z.kraft = 0; z.phase = "bereit"; z.uhr = warte; z.wunsch = -1;
    z.taktNr = 0; z.taktUhr = 0; z.rueck = true; z.frucht = null;   // nach jedem Autsch und jedem neuen Garten: Takt von vorn
    if (warte < 2) z.titel = "";
  }
  function kiWespeZug(z, F, wp, i, dt, v, L) {   // eine Wespe bewegen (Charakter je Wespe)
    if (wp.stoss > 0) wp.stoss = Math.max(0, wp.stoss - dt * 2.2);
    if (wp.zustand === "nest") { wp.warte -= dt; if (wp.warte <= 0) { wp.zustand = "raus"; wp.r = -1; wp.f = 0; } return; }
    const I = z.igel, durch = wp.zustand === "raus" || wp.zustand === "heim";
    const wahl = e => {
      const tor = e.zustand === "raus" || e.zustand === "heim";
      const opt = [0, 1, 2, 3].filter(r => kiWespeFrei(F, e.x + KI_R[r][0], e.y + KI_R[r][1], tor));
      if (!opt.length) return -1;
      const idx = r => (e.y + KI_R[r][1]) * F.B + mod(e.x + KI_R[r][0], F.B);
      if (tor) { const d = e.zustand === "raus" ? z.wegRaus : z.wegHeim; let best = -1, bd = 1e9;
        opt.forEach(r => { const q = d[idx(r)]; if (q >= 0 && q < bd) { bd = q; best = r; } }); return best; }
      let frei = opt.filter(r => r !== (e.r + 2) % 4); if (!frei.length) frei = opt;
      const zum = (tx, ty, zuf) => { let best = frei[0], bd = 1e9;
        frei.forEach(r => { const nx = e.x + KI_R[r][0], ny = e.y + KI_R[r][1], d = (nx - tx) * (nx - tx) + (ny - ty) * (ny - ty) + Math.random() * zuf;
          if (d < bd) { bd = d; best = r; } }); return best; };
      if (e.angst) { let best = frei[0], bd = -1;   // fliehen: weg vom Igel, ein wenig zufällig
        frei.forEach(r => { const nx = e.x + KI_R[r][0], ny = e.y + KI_R[r][1], d = (nx - I.x) * (nx - I.x) + (ny - I.y) * (ny - I.y) + Math.random() * 8; if (d > bd) { bd = d; best = r; } }); return best; }
      if (z.rueck && !(i === 0 && z.rest <= 10)) { const [ex, ey] = kiEcke(F, i); return zum(ex, ey, 0.3); }   // Rückzug in die eigene Ecke (Flitzer in Eile nicht)
      const art = KI_WESPEN[i].art;
      if (art === "schneiden") { const ri = I.r >= 0 ? I.r : 0; return zum(klemm(I.x + KI_R[ri][0] * 4, 0, F.B - 1), klemm(I.y + KI_R[ri][1] * 4, 0, F.H - 1), 0.5); }
      if (art === "kreisen") { const [bx, by] = z.beet, nahDran = Math.hypot(I.x - bx, I.y - by) < 6;
        if (nahDran) return zum(I.x, I.y, 0.5); const a = z.zeit * 0.9; return zum(bx + Math.cos(a) * 4, by + Math.sin(a) * 3, 0.5); }
      if (art === "bummeln") return Math.random() < 0.35 ? zum(I.x, I.y, 0.5) : frei[Math.floor(Math.random() * frei.length)];
      return zum(I.x, I.y, 0.3);
    };
    const an = e => {
      if (e.zustand === "raus" && e.x === F.ausgang[0] && e.y === F.ausgang[1]) e.zustand = "jagd";
      else if (e.zustand === "heim" && e.x === F.innen[0] && e.y === F.innen[1]) { e.zustand = "nest"; e.warte = 1.4; e.r = -1; e.f = 0; }
    };
    let tempo = wp.zustand === "heim" ? 9 : wp.zustand === "raus" ? 3.4 : wp.angst ? 3.0 : v;
    if (i === 0 && wp.zustand === "jagd" && !wp.angst && z.rest <= 20) {   // „Eile“ – aber nie schneller als der Igel (Gate 2: Deckel am Igel-Tempo)
      const igelV = Math.min(7.6, 5.6 + 0.25 * (L - 1));
      tempo = Math.max(v, Math.min(0.97 * igelV, v * (z.rest <= 10 ? 1.15 : 1.08))); }
    if (!durch && F.z[wp.y * F.B] === "<" && (wp.x <= 3 || wp.x >= F.B - 4)) tempo *= 0.6;   // im Durchschlupf langsamer
    if (wp.stoss > 0.3) tempo = 0;   // kurz benommen stehen bleiben
    kiSchritt(F, wp, tempo * dt, wahl, an);
    if (wp.zustand === "nest") return;
    if (wp.r >= 0 && KI_R[wp.r][0]) wp.blick = KI_R[wp.r][0];
  }
  function kiDenken(z, F, e) {   // Vorführung: der Igel sucht Kekse, weicht Wespen aus und nutzt Schokokekse
    const opt = [0, 1, 2, 3].filter(r => kiIgelFrei(F, e.x + KI_R[r][0], e.y + KI_R[r][1]));
    if (!opt.length) return -1;
    const jaeger = z.wespen.filter(wp => wp.zustand === "jagd" && (!wp.angst || z.kraft < 1.2))
      .map(wp => kiWeite(F, [[wp.x, wp.y], [mod(wp.x + (wp.r >= 0 ? KI_R[wp.r][0] : 0), F.B), wp.y + (wp.r >= 0 ? KI_R[wp.r][1] : 0)]], (x, y) => kiIgelFrei(F, x, y)));
    const angst = new Uint8Array(F.B * F.H); let angstDa = false;
    if (z.kraft > 1.2) z.wespen.forEach(wp => { if (wp.zustand === "jagd" && wp.angst) { angst[wp.y * F.B + wp.x] = 1; angstDa = true; } });
    const hier = e.y * F.B + e.x; let best = opt[0], bp = -1e9;
    opt.forEach(r => {
      const nx = mod(e.x + KI_R[r][0], F.B), ny = e.y + KI_R[r][1], ni = ny * F.B + nx;
      let p = -kiSuche(F, nx, ny, hier, i => z.kekse[i] > 0);
      let m = 99; jaeger.forEach(d => { if (d[ni] >= 0) m = Math.min(m, d[ni]); });
      p -= m <= 1 ? 400 : m <= 3 ? 120 / m : 12 / m;
      if (angstDa) p += 45 / (kiSuche(F, nx, ny, hier, i => angst[i] === 1) + 1);
      else if (m <= 6) { const db = kiSuche(F, nx, ny, hier, i => z.kekse[i] === 2); if (db < 99) p += 30 / (db + 1); }
      if (z.frucht && m > 4) { const fi = F.start[1] * F.B + F.start[0], df = kiSuche(F, nx, ny, hier, i => i === fi); if (df < 99) p += 25 / (df + 1); }   // Frucht nur ohne Wespe in der Nähe
      if (r === (e.r + 2) % 4) p -= 1.5;
      p += Math.random() * 0.6;
      if (p > bp) { bp = p; best = r; }
    });
    return best;
  }

  // Sicherheitsnetz (24.11.2026, Meldung „hängt beim Klötzchen-Spiel in einer Blink-Schleife“): geht beim Zeichnen etwas schief,
  // beginnt der Retro-Hintergrund von vorn – statt dauerhaft die Ersatzfläche zu zeigen
  ["retro_snake", "retro_kloetzchen", "retro_feuerwerk", "retro_asteroiden",
   "retro_cowboy", "retro_fuchs", "natur_aquarium", "retro_burg", "retro_abwehr", "retro_mauer",
   "ruhe_sternbilder", "ruhe_labyrinth", "ruhe_schwarm", "ruhe_bonsai", "ruhe_planeten",
   "spiel_turm", "spiel_hoehle", "spiel_blasen", "spiel_frucht", "spiel_zahlen",
   "spiel_hockey", "spiel_memory", "spiel_wasser", "spiel_korb", "spiel_maulwurf",
   "spiel_vier", "spiel_ballon", "spiel_elfmeter", "spiel_minen", "spiel_sudoku",
   "spiel_wende", "spiel_golf", "spiel_bowling", "spiel_schiffe", "spiel_helix",
   "spiel_schleuder", "spiel_lichter", "spiel_echo", "spiel_kisten", "spiel_flipper",
   "ruhe_zauberwald", "spiel_lander", "spiel_leuchtbikes", "spiel_keksigel"].forEach(id => {
    const maler = MALER[id];
    MALER[id] = function (c, w, h, t, p, k) {
      try { maler(c, w, h, t, p, k); }
      catch (e) { c.__retro = null; flaeche(c, w, h, "#05061a"); }
    };
  });

  // ================= nur im Browser: Regenbogen (wie die Uhr) =================

  // ================= Liste und Steuerung (wie engine.dart / registrierung.dart) =================
  // 24.11.2026 (Messung am NUC + Wunsch „alles über leicht raus, bis auf die Fotos“): nur noch leichte Hintergründe
  // zur Auswahl. Die Zeichen-Funktionen der übrigen bleiben im Code (MALER), werden aber nicht mehr angeboten;
  // eine alte Auswahl davon zeigt automatisch „Galaxy“ (siehe ABGESCHALTET in startenHier).
  const PAKETE = [
    ["farbe_4f8cff", "Eigene Farbe", "🎨 Farben"],
    ["weltraum_galaxy", "Galaxy", "🌌 Weltraum"],
    ["matrix_original", "Zeichenregen Original", "💻 Technik"], ["matrix_dezent", "Zeichenregen Dezent", "💻 Technik"],
    ["matrix_futur", "Zeichenregen Futuristisch", "💻 Technik"], ["matrix_blau", "Zeichenregen Blau", "💻 Technik"],
    ["cyber_blau", "Blue Cyber", "💻 Technik"],
        ["retro_snake", "Snake", "👾 Retro"], ["retro_kloetzchen", "Klötzchen-Regen", "👾 Retro"],
    ["retro_feuerwerk", "Feuerwerk", "👾 Retro"], ["retro_asteroiden", "Asteroiden", "👾 Retro"],
    ["retro_cowboy", "Cowboy-Ritt", "👾 Retro"],
    ["retro_mauer", "Neon-Mauerbrecher", "👾 Retro"],
    ["ruhe_sternbilder", "Sternbilder", "🌙 Ruhig"], ["ruhe_labyrinth", "Labyrinth", "🌙 Ruhig"], ["ruhe_schwarm", "Vogelschwarm", "🌙 Ruhig"],
    ["ruhe_bonsai", "Bonsai", "🌙 Ruhig"], ["ruhe_planeten", "Planetenbahnen", "🌙 Ruhig"],
    ["spiel_turm", "Turmbau", "🎮 Spiele"], ["spiel_hoehle", "Höhlenflug", "🎮 Spiele"], ["spiel_blasen", "Blasen-Schießer", "🎮 Spiele"],
    ["spiel_frucht", "Fruchtschnitt", "🎮 Spiele"], ["spiel_zahlen", "Zahlen-Schieber", "🎮 Spiele"],
    ["spiel_hockey", "Airhockey", "🎮 Spiele"], ["spiel_memory", "Memory", "🎮 Spiele"], ["spiel_wasser", "Wasser sortieren", "🎮 Spiele"],
    ["spiel_korb", "Korbwurf", "🎮 Spiele"], ["spiel_maulwurf", "Maulwurf hauen", "🎮 Spiele"],     ["retro_fuchs", "Fuchs-Abenteuer", "✨ Detailreich"], ["natur_aquarium", "Aquarium", "✨ Detailreich"],
    ["retro_abwehr", "Sternen-Abwehr", "✨ Detailreich"], ["retro_burg", "Burg bei Nacht", "✨ Detailreich"],
    ["eigene_fotos", "Eigene Fotos", "📷 Familie"],
    ["spiel_vier", "Vier in einer Reihe", "🎮 Spiele"], ["spiel_ballon", "Ballon-Platzen", "🎮 Spiele"], ["spiel_elfmeter", "Elfmeter", "🎮 Spiele"], ["spiel_minen", "Minenräumer", "🎮 Spiele"], ["spiel_sudoku", "Sudoku", "🎮 Spiele"],
    ["spiel_wende", "Wendespiel", "🎮 Spiele"], ["spiel_golf", "Minigolf", "🎮 Spiele"], ["spiel_bowling", "Bowling", "🎮 Spiele"], ["spiel_schiffe", "Schiffe versenken", "🎮 Spiele"], ["spiel_helix", "Spiralturm", "🎮 Spiele"],
    ["spiel_schleuder", "Steinschleuder", "🎮 Spiele"], ["spiel_lichter", "Lichter aus", "🎮 Spiele"], ["spiel_echo", "Farb-Echo", "🎮 Spiele"], ["spiel_kisten", "Kisten schieben", "🎮 Spiele"], ["spiel_flipper", "Flipper", "🎮 Spiele"],
    ["ruhe_zauberwald", "Zauberwald", "🌙 Ruhig"], ["spiel_lander", "Raketen-Lander", "🎮 Spiele"],
    ["spiel_leuchtbikes", "LeuchtBikes", "🎮 Spiele"], ["spiel_keksigel", "Keks-Igel", "🎮 Spiele"],
  ].map(([id, name, gruppe]) => ({ id, name, gruppe }))
   .sort((a, b) => a.name.localeCompare(b.name, "de"));   // 25.11.2026 (Wunsch): alles alphabetisch in einer Liste
  // 25.11.2026: feine Vektor-Szenen – volle Auflösung, nicht „pixelig“, mindestens 24 Bilder/s
  const FEIN = ["retro_asteroiden", "retro_abwehr", "retro_feuerwerk", "retro_kloetzchen", "retro_snake",
                "retro_cowboy", "retro_mauer",
                "ruhe_sternbilder", "ruhe_labyrinth", "ruhe_schwarm", "ruhe_bonsai", "ruhe_planeten",
                "spiel_turm", "spiel_hoehle", "spiel_blasen", "spiel_frucht", "spiel_zahlen",
                "spiel_hockey", "spiel_memory", "spiel_wasser", "spiel_korb", "spiel_maulwurf",
                "spiel_vier", "spiel_ballon", "spiel_elfmeter", "spiel_minen", "spiel_sudoku",
                "spiel_wende", "spiel_golf", "spiel_bowling", "spiel_schiffe", "spiel_helix",
                "spiel_schleuder", "spiel_lichter", "spiel_echo", "spiel_kisten", "spiel_flipper",
                "ruhe_zauberwald", "spiel_lander", "spiel_leuchtbikes", "spiel_keksigel"];
  const ABGESCHALTET = ["retro_duell", "retro_froesche", "retro_handwerker", "retro_kueste", "retro_laeufer", "jahr_winter", "regenbogen", "ambient_fluss", "weltraum_deep", "weltraum_planeten", "weltraum_nebula", "weltraum_nordlicht",
    "natur_unterwasser", "natur_wald", "natur_sonnenuntergang", "jahr_herbst", "fantasy_schloss", "anime_ninja", "anime_drache",
    "dino_jurassic", "dino_silhouetten", "dino_vulkan"];

  // Leistungsstufen wie in der App (einstellung.dart): Bildrate und Menge der Elemente; dazu im Browser die Auflösung
  const STUFEN = [
    { name: "sparsam", fps: 12, menge: 0.45, aufl: 0.5 },   // test003 (17.11.): für den Pi-Bildschirm
    { name: "niedrig", fps: 20, menge: 0.45, aufl: 0.6 },
    { name: "mittel", fps: 30, menge: 0.75, aufl: 0.8 },
    { name: "hoch", fps: 60, menge: 1.0, aufl: 1.0 },
  ];
  const TAGESBEGINN = new Date().setHours(0, 0, 0, 0);
  // test003 (17.11.): dieselbe Datei läuft auch als Worker – dort gibt es kein window/document
  const IM_WORKER = typeof window === "undefined";
  const SKRIPT = (!IM_WORKER && document.currentScript && document.currentScript.src) || "/static/hintergrund.js";
  let ruhig = !IM_WORKER && window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Bedienung hat Vorrang (engine.dart: HintergrundBedienung): bei Berührung 2 s Pause, das Bild bleibt stehen
  let bedienungBis = 0;
  const ARBEITER = [];   // laufende Worker: bekommen die Bedienung gemeldet
  let gemeldet = 0;
  if (!IM_WORKER) ["pointerdown", "touchstart", "wheel", "keydown"].forEach(ev =>
    window.addEventListener(ev, () => {
      const j = performance.now(); bedienungBis = j + 2000;
      if (j - gemeldet > 400) { gemeldet = j; ARBEITER.forEach(a => a.postMessage({ art: "bedienung" })); }
    }, { passive: true, capture: true }));

  function leinwand(w, h) {   // Hilfs-Zeichenfläche – im Fenster wie im Worker
    if (typeof OffscreenCanvas !== "undefined") return new OffscreenCanvas(w, h);
    const c = document.createElement("canvas"); c.width = w; c.height = h; return c;
  }

  // Fenster: Zeichnen in einen eigenen Worker verlegen (Hauptprozess bleibt frei für Tippen und Scrollen).
  // Eine Leinwand lässt sich nur einmal abgeben – darum merkt sie sich ihren Worker und bekommt neue Aufträge.
  function mitArbeiter(canvas, id, o) {
    let a = canvas._hgArbeiter;
    const r = canvas.getBoundingClientRect();
    const auftrag = { art: "start", id, ruhig, dpr: window.devicePixelRatio || 1, breite: r.width, hoehe: r.height,
                      o: Object.assign({}, o, { fotos: (o.fotos || []).map(f => new URL(f, location.href).href) }) };
    if (!a) {
      const off = canvas.transferControlToOffscreen();
      a = new Worker(SKRIPT);
      canvas._hgArbeiter = a; ARBEITER.push(a);
      auftrag.canvas = off;
      a.postMessage(auftrag, [off]);
      let warte = null;
      window.addEventListener("resize", () => { clearTimeout(warte); warte = setTimeout(() => {
        const q = canvas.getBoundingClientRect(); a.postMessage({ art: "groesse", breite: q.width, hoehe: q.height, dpr: window.devicePixelRatio || 1 });
      }, 150); });
      document.addEventListener("visibilitychange", () => a.postMessage({ art: "sichtbar", versteckt: document.hidden ||
        document.documentElement.classList.contains("schoner-an") }));
    } else {
      a.postMessage(auftrag);
    }
    return function stop() { a.postMessage({ art: "stop" }); };
  }

  function starten(canvas, id, o) {
    // 18.11.2026: im Browser (Handy/PC, window.RUHIG) den gewählten Hintergrund als EIN stehendes Bild zeigen
    if (!IM_WORKER && window.RUHIG && !window.HG_BEWEGT) { ruhig = true; }   // Schalter „im Browser bewegt“
    o = Object.assign({ geschwindigkeit: 1, helligkeit: 1, intensitaet: 1, stufe: "mittel", aufloesung: 1, schleier: 0 }, o || {});
    const starr = /^farbe_/.test(id || "");
    if (!IM_WORKER && canvas.style) canvas.style.imageRendering = /^retro_/.test(id || "") && FEIN.indexOf(id) < 0 ? "pixelated" : "";   // 24.11.: Retro scharf
    if (!IM_WORKER && o.aufloesung >= 1 && !starr && !o.ohneWorker && typeof Worker !== "undefined" &&
        (canvas._hgArbeiter || canvas.transferControlToOffscreen)) {
      try { return mitArbeiter(canvas, id, o); } catch (e) { /* zurück zum Zeichnen im Fenster */ }
    }
    return startenHier(canvas, id, o, null);
  }

  // umg (nur im Worker): { groesse(aufl) → [w, h], versteckt() }
  function startenHier(canvas, id, o, umg) {
    if (ABGESCHALTET.indexOf(id) >= 0) { id = "weltraum_galaxy"; }   // 24.11.2026: abgeschaltete (zu schwere) Hintergründe
    const fm = /^farbe_([0-9a-f]{6})(?:_([0-9a-f]{6}))?$/.exec(id || "");   // starre eigene Farbe bzw. Verlauf
    const maler = fm ? function (c, w, h) {
      if (fm[2]) flaeche(c, w, h, linear(c, 0, 0, 0, h, ["#" + fm[1], "#" + fm[2]].map(x => x)));
      else flaeche(c, w, h, "#" + fm[1]);
    } : (MALER[id] || MALER.weltraum_galaxy);   // 25.11.2026: Unbekanntes zeigt Galaxy (abgeschaltete Zeichner entfernt)
    const c = canvas.getContext("2d");
    const bilder = {};
    const k = { fotos: o.fotos || [], bild: (src) => {
      if (!bilder[src]) {
        if (IM_WORKER) {   // Worker: kein Image – Foto als ImageBitmap laden (gleiche Eigenschaften wie ein Bild)
          bilder[src] = { complete: false };
          fetch(src).then(r => r.blob()).then(b => createImageBitmap(b)).then(b => {
            b.complete = true; b.naturalWidth = b.width; b.naturalHeight = b.height; bilder[src] = b;
          }).catch(() => {});
        } else { bilder[src] = new Image(); bilder[src].src = src; }
      }
      return bilder[src];
    } };
    const vorschau = o.aufloesung < 1;                       // Galerie-Kacheln: nicht selbst drosseln
    let stufe = Math.max(0, STUFEN.findIndex(s => s.name === o.stufe)), drossel = 0;
    let laeuft = true, letzt = 0, anfrage = null, bilderImFenster = 0, fensterStart = performance.now(), schonfrist = 1, schwach = 0;
    // 19.11.2026 (Wunsch „nach dem Schoner ruckt der Hintergrund“): Pausen (Schoner, versteckt, Bedienung) werden aus der
    // Zeit herausgerechnet – danach geht es genau dort weiter, wo das Bild stehen geblieben ist (kein Sprung)
    let pauseSumme = 0, pauseAb = null;
    const pauseBeginn = () => { if (pauseAb === null) pauseAb = Date.now(); };
    const wirksam = () => STUFEN[Math.max(0, stufe - drossel)];
    // 25.11.2026: Aquarium (weiche Grafik) in voller Auflösung. Pixel-Szenen (Fuchs, Küste, Burg) in halber Auflösung –
    // sie werden ganzzahlig vergrößert und „pixelig“ hochgezogen, das sieht gleich scharf aus und kostet nur ein Viertel.
    // Dafür mindestens 24 Bilder/s (Wunsch „Burg ruckelt stark“ – bei 12 Bildern/s sah man jeden Schritt des Schwenks).
    const VOLL = id === "natur_aquarium" || FEIN.indexOf(id) >= 0;
    const PIXEL = ["retro_fuchs", "retro_burg"].indexOf(id) >= 0;
    const aufl = () => vorschau || VOLL ? 1 : (PIXEL ? 0.5 : wirksam().aufl);
    // 29.11.2026 (Wunsch „beim Selbstspielen flüssiger“, j): spielt ein Mensch per 🎮, Ziel 60 Bilder/s. Eigene Bremse,
    // unabhängig vom Wächter (der im Schoner wegen 70 % Auflösung nicht läuft): schafft der Rechner zweimal hintereinander
    // weniger als 42 Bilder/s, bleibt es für dieses Spiel fest bei 30. Zuschauen/Schoner ohne Spieler bleibt unverändert.
    const turbo = () => !umg && SPIEL.echt && SPIEL.id === id;
    let turboWar = false, turboBilder = 0, turboAb = 0, turboSchwach = 0, turboBremse = false;
    function turboWaechter(jetzt) {
      const an = turbo();
      if (an !== turboWar) { turboWar = an; turboBilder = 0; turboAb = jetzt; turboSchwach = 0; turboBremse = false; if (!IM_WORKER) window.HG_TURBO_BREMSE = false; }
      if (!an || turboBremse) return;
      turboBilder++;
      if (jetzt - turboAb < 4000) return;
      const fps = turboBilder / ((jetzt - turboAb) / 1000);
      turboBilder = 0; turboAb = jetzt;
      turboSchwach = fps < 42 ? turboSchwach + 1 : 0;
      if (turboSchwach >= 2) { turboBremse = true; if (!IM_WORKER) window.HG_TURBO_BREMSE = true; }
      if (!IM_WORKER) window.HG_TURBO_FPS = Math.round(fps);
    }
    const zielFps = () => turbo() ? (turboBremse ? 30 : 60) :
      (PIXEL || FEIN.indexOf(id) >= 0) ? Math.max(24, wirksam().fps) : wirksam().fps;

    function groesse() {
      if (umg) return umg.groesse(canvas, o.aufloesung * aufl());
      const r = canvas.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 1.5) * o.aufloesung * aufl();
      const bw = Math.max(1, Math.round(r.width * dpr)), bh = Math.max(1, Math.round(r.height * dpr));
      if (canvas.width !== bw || canvas.height !== bh) { canvas.width = bw; canvas.height = bh; }
      return [bw, bh];
    }
    function waechter(jetzt) {   // Pi kommt nicht mit? -> eine Stufe weniger (höchstens zwei), wie in der App
      if (vorschau || fm || ruhig) return;
      if (jetzt - fensterStart < 4000) return;
      const fps = bilderImFenster / ((jetzt - fensterStart) / 1000);
      bilderImFenster = 0; fensterStart = jetzt;
      if (schonfrist > 0) { schonfrist--; return; }
      schwach = fps < zielFps() * 0.7 ? schwach + 1 : 0;
      if (schwach >= 2 && stufe - drossel > 0 && drossel < 2) { drossel++; schwach = 0; schonfrist = 1; if (!IM_WORKER) window.HG_DROSSEL = drossel; }
    }
    function bild(jetzt) {
      if (!laeuft) return;
      anfrage = requestAnimationFrame(bild);
      if (umg ? umg.versteckt() : document.hidden) { fensterStart = jetzt; bilderImFenster = 0; turboAb = jetzt; turboBilder = 0; pauseBeginn(); return; }
      if (!vorschau && jetzt < bedienungBis && letzt && !SPIEL.id) { fensterStart = jetzt; bilderImFenster = 0; pauseBeginn(); return; }   // Bedienung geht vor
      if (jetzt - letzt < 1000 / zielFps() - 2) return;
      letzt = jetzt;
      const [w, h] = groesse();
      if (pauseAb !== null) { pauseSumme += Date.now() - pauseAb; pauseAb = null; }   // Pause vorbei: verpasste Zeit überspringen
      const t = ruhig ? 30 : (Date.now() - TAGESBEGINN - pauseSumme) / 1000 * o.geschwindigkeit;
      const st = wirksam(), p = { menge: st.menge * o.intensitaet, voll: st.name === "hoch", stufe: st.name };
      c.save();
      try { maler(c, w, h, t, p, k); } catch (e) { flaeche(c, w, h, "#1B1F4B"); }
      c.restore();
      // 21.11.2026 (Meldung „eigene Farben stimmen nicht, Schwarz wird nicht angenommen“): Helligkeit und Schleier legten
      // sich auch über die starre eigene Farbe – aus Schwarz wurde Grau. Eigene Farbe = genau die gewählte Farbe.
      if (!fm && o.helligkeit < 1) flaeche(c, w, h, "rgba(0,0,0," + ((1 - o.helligkeit) * 0.85) + ")");
      if (!fm && o.schleier > 0) flaeche(c, w, h, "rgba(246,247,251," + o.schleier + ")");   // Lesbarkeit
      bilderImFenster++; waechter(jetzt); turboWaechter(jetzt);
      if (ruhig || fm) laeuft = false;   // „Bewegung reduzieren“ oder starre Farbe: ein Bild genügt
    }
    anfrage = requestAnimationFrame(bild);
    if (fm && !umg) window.addEventListener("resize", () => { laeuft = true; letzt = 0; anfrage = requestAnimationFrame(bild); });
    return function stop() { laeuft = false; if (anfrage) cancelAnimationFrame(anfrage); };
  }

  // 26.11.2026 (Wunsch „mit verstecktem 🎮 selbst spielen“): Fingereingabe auf die Leinwand → SPIEL. Kurzer Tipp = tipp++,
  // Wischen (> 40 px) = wisch "l"/"r"/"o"/"u", Finger liegt auf = halten; x/y in Zeichenflächen-Pixeln (wie w/h der Szene).
  const SPIELBAR = Object.keys(MALER).filter(k => /^spiel_/.test(k)).concat(["retro_mauer", "retro_asteroiden", "retro_snake", "retro_kloetzchen", "retro_abwehr"]);
  const ANFASSBAR = ["ruhe_sternbilder"];   // 26.11.2026: Szenen, die im Schoner ohne 🎮 auf den Finger reagieren
  // 30.11.2026 (Wunsch Papa „im Schoner immer einen, der das System nicht belastet … und automatisch wechseln“; NUC6 lief
  // auf 90 °C): nur diese Szenen kommen in den automatischen Schoner-Wechsel. Gemessen am PC (Zeichenzeit je Bild unter
  // Schoner-Bedingungen, pw-pruefung/szenen_last/ergebnis.json, Last < 8); am NUC sind alle 3–4× teurer, die Reihenfolge
  // (leichteste zuerst) gilt aber dort genauso. Neue Szenen sind standardmäßig NICHT leicht – erst messen, dann eintragen.
  const LEICHT = ["retro_fuchs", "retro_kloetzchen", "retro_burg", "spiel_leuchtbikes", "retro_snake", "spiel_lander",
    "ruhe_planeten", "cyber_blau", "spiel_flipper", "weltraum_galaxy", "retro_abwehr", "retro_mauer", "spiel_sudoku",
    "spiel_kisten", "spiel_turm", "retro_cowboy", "spiel_vier", "spiel_schleuder", "spiel_schiffe", "spiel_echo",
    "spiel_wasser", "ruhe_schwarm", "natur_aquarium", "ruhe_bonsai", "spiel_maulwurf"];
  function spielen(canvas, id, echt) {
    // 01.12.2026 (Papa: „als ich Turmbau anklickte, war dieser schon beim 4.–5. Abschnitt“): echtes Spiel startet frisch –
    // die Vorführung lief vorher als Szene weiter und ihr Stand (Turmhöhe, Welle …) wurde sonst übernommen.
    if (echt) { try { const c0 = canvas.getContext("2d"); if (c0 && c0.__retro) c0.__retro = {}; } catch (e) { /* Leinwand im Worker */ } }
    Object.assign(SPIEL, { id, echt: !!echt, x: canvas.width / 2, y: canvas.height / 2, tipp: 0, halten: false, wisch: null, spur: [], knopf: {}, feuer: 0, punkte: 0, gameover: 0,
      leben: LEBEN_SPIELE.indexOf(id) >= 0 ? 3 : null });
    const lage = e => { const q = canvas.getBoundingClientRect(); SPIEL.x = (e.clientX - q.left) * canvas.width / q.width; SPIEL.y = (e.clientY - q.top) * canvas.height / q.height; };
    let start = null, spurId = null; spielLein = canvas;   // 30.11.2026: spurId = Finger, dessen Weg in SPIEL.spur steht (Bowling-Drall)
    const spurPunkt = e => { if (e.pointerId !== spurId) return; const sp = SPIEL.spur; sp.push([SPIEL.x, SPIEL.y]);
      if (sp.length > 80) SPIEL.spur = sp.filter((q, i) => i === 0 || i === sp.length - 1 || i % 2 === 0); };   // 29.11.2026: Tipp-Bremse – höchstens alle 120 ms ein Tipp (zwei Finger, Dauertippen)
    // 30.11.2026 (Wunsch Papa „Joystick: egal wo man tippt erscheint ein Kreis, nach unten ziehen = nach unten“): nur bei
    // echtem Spiel mit Pfeil-Tasten. Ziehen wirkt genau wie das Halten der passenden Bildschirm-Pfeiltaste (taste()).
    // Totzone mit Rückkehr (unter 16 px = loslassen, ab 24 px = Richtung), Achsenwechsel erst bei klarem Überwiegen (1,5×),
    // nur der erste Finger steuert, Loslassen nach Joystick-Bewegung zählt weder als Tipp noch als Wisch.
    const STICK = !!echt && TASTEN_ART[id] === "pfeile" && !IM_WORKER && !!canvas.parentElement;
    let stick = null, ringEl = null, knaufEl = null;
    if (STICK) {
      ringEl = document.createElement("div"); ringEl.className = "hg-joystick";
      ringEl.style.cssText = "position:absolute;z-index:20;width:150px;height:150px;margin:-75px 0 0 -75px;border-radius:50%;border:3px solid rgba(255,255,255,.6);" +
        "background:rgba(255,255,255,.10);box-shadow:0 0 18px rgba(0,0,0,.35);pointer-events:none;display:none;";
      knaufEl = document.createElement("div");
      knaufEl.style.cssText = "position:absolute;left:50%;top:50%;width:64px;height:64px;margin:-32px 0 0 -32px;border-radius:50%;background:rgba(255,255,255,.55);border:2px solid rgba(255,255,255,.9);";
      ringEl.appendChild(knaufEl); canvas.parentElement.appendChild(ringEl);
    }
    const stickRichtung = r => { if (!stick || stick.r === r) return; if (stick.r) taste(stick.r, false); stick.r = r; if (r) { taste(r, true); stick.benutzt = true; } };
    const stickZug = e => {
      const dx = e.clientX - stick.x, dy = e.clientY - stick.y, d = Math.hypot(dx, dy), k = Math.min(1, 55 / (d || 1));
      knaufEl.style.transform = "translate(" + (dx * k).toFixed(1) + "px," + (dy * k).toFixed(1) + "px)";
      if (d < 16) { stickRichtung(null); return; }
      if (d < 24 && !stick.r) return;
      const ax = Math.abs(dx), ay = Math.abs(dy), warWaag = stick.r === "l" || stick.r === "r";
      const waag = !stick.r ? ax >= ay : warWaag ? !(ay > ax * 1.5) : ax > ay * 1.5;
      stickRichtung(waag ? (dx > 0 ? "r" : "l") : (dy > 0 ? "u" : "o"));
    };
    const stickLos = () => { if (!stick) return false; const war = stick.benutzt; stickRichtung(null); stick = null; if (ringEl) ringEl.style.display = "none"; return war; };
    const ab = e => {
      if (STICK) { if (stick && e.pointerId === stick.id) stickLos();   // verlorenes Loslassen desselben Fingers: neu anfangen
        if (stick) return;   // zweiter Finger: nichts
        const q = canvas.parentElement.getBoundingClientRect();
        stick = { id: e.pointerId, x: e.clientX, y: e.clientY, r: null, benutzt: false };
        ringEl.style.left = (e.clientX - q.left) + "px"; ringEl.style.top = (e.clientY - q.top) + "px"; knaufEl.style.transform = ""; ringEl.style.display = "block"; }
      const erster = !SPIEL.halten; lage(e); if (erster) { spurId = e.pointerId; SPIEL.spur = [[SPIEL.x, SPIEL.y]]; }
      SPIEL.halten = true; start = [e.clientX, e.clientY]; try { canvas.setPointerCapture(e.pointerId); } catch (x) { /* egal */ } };
    const zug = e => { if (STICK) { if (!stick || e.pointerId !== stick.id) return; stickZug(e); } lage(e); if (SPIEL.halten) spurPunkt(e); };
    const auf = e => {
      if (STICK) { if (!stick || e.pointerId !== stick.id) return; if (stickLos()) { lage(e); SPIEL.halten = false; start = null; return; } }
      lage(e); spurPunkt(e); if (e.pointerId === spurId) spurId = null; SPIEL.halten = false; if (!start) return; const dx = e.clientX - start[0], dy = e.clientY - start[1]; start = null;
      if (Math.hypot(dx, dy) > 40) SPIEL.wisch = Math.abs(dx) > Math.abs(dy) ? (dx > 0 ? "r" : "l") : (dy > 0 ? "u" : "o");
      else antippen(); };
    canvas.addEventListener("pointerdown", ab); canvas.addEventListener("pointermove", zug); canvas.addEventListener("pointerup", auf); canvas.addEventListener("pointercancel", auf);
    if (STICK) canvas.addEventListener("lostpointercapture", auf);
    // 29.11.2026 (Keks-Igel: „Wischen oder Pfeiltasten“): Pfeiltasten wirken wie die Bildschirm-Pfeile (gedrückt halten = halten)
    const PFEIL = { ArrowLeft: "l", ArrowRight: "r", ArrowUp: "o", ArrowDown: "u" };
    const tAb = e => { const n = PFEIL[e.key]; if (!n) return; e.preventDefault(); if (!e.repeat) taste(n, true); };
    const tAuf = e => { const n = PFEIL[e.key]; if (n) taste(n, false); };
    window.addEventListener("keydown", tAb); window.addEventListener("keyup", tAuf);
    const alt = canvas.style.touchAction; canvas.style.touchAction = "none";
    return function stopp() { stickLos(); if (ringEl) ringEl.remove(); if (spielLein === canvas) spielLein = null; canvas.removeEventListener("lostpointercapture", auf);   // gehaltene Joystick-Richtung freigeben
      SPIEL.id = null; SPIEL.echt = false; SPIEL.halten = false; canvas.style.touchAction = alt;
      if (self.SPIELTON) { try { SPIELTON.alleStopp(); } catch (e) { /* egal */ } }   // 29.11.2026: Schub/Puls verklingen lassen
      canvas.removeEventListener("pointerdown", ab); canvas.removeEventListener("pointermove", zug); canvas.removeEventListener("pointerup", auf); canvas.removeEventListener("pointercancel", auf);
      window.removeEventListener("keydown", tAb); window.removeEventListener("keyup", tAuf); };
  }

  if (IM_WORKER) {
    // ---- Worker: bekommt die Leinwand einmal, danach Aufträge (start/stop/größe/bedienung/sichtbar) ----
    if (typeof requestAnimationFrame === "undefined") {   // ältere Browser: Bildtakt per Zeitgeber
      self.requestAnimationFrame = (cb) => setTimeout(() => cb(performance.now()), 16);
      self.cancelAnimationFrame = (n) => clearTimeout(n);
    }
    let leinw = null, stopp = null, mass = { breite: 1, hoehe: 1, dpr: 1 }, versteckt = false;
    const umg = {
      groesse(c, aufl) {
        const dpr = Math.min(mass.dpr, 1.5) * aufl;
        const bw = Math.max(1, Math.round(mass.breite * dpr)), bh = Math.max(1, Math.round(mass.hoehe * dpr));
        if (c.width !== bw || c.height !== bh) { c.width = bw; c.height = bh; }
        return [bw, bh];
      },
      versteckt: () => versteckt,
    };
    self.onmessage = (e) => {
      const d = e.data || {};
      if (d.canvas) leinw = d.canvas;
      if (d.breite) mass = { breite: d.breite, hoehe: d.hoehe, dpr: d.dpr || 1 };
      if (d.art === "start" && leinw) { if (stopp) stopp(); ruhig = !!d.ruhig; stopp = startenHier(leinw, d.id, d.o || {}, umg); }
      else if (d.art === "stop") { if (stopp) stopp(); stopp = null; }
      else if (d.art === "bedienung") bedienungBis = performance.now() + 2000;
      else if (d.art === "sichtbar") versteckt = !!d.versteckt;
    };
  } else {
    window.HG = { PAKETE, starten, spielbar: SPIELBAR, anfassbar: ANFASSBAR, leicht: LEICHT, spielen, taste, antippen, zeiger, tastenArt: id => TASTEN_ART[id] || null,
      stand: () => ({ punkte: SPIEL.punkte, leben: SPIEL.leben, gameover: SPIEL.gameover }),
      neueRunde: () => { SPIEL.punkte = 0; if (SPIEL.leben !== null) SPIEL.leben = 3; }, _maler: MALER };   // _maler: nur für Prüfseiten
  }
})();

// test003 (29.11.2026, Wunsch Papa „bei allen Spielen passende Töne, wenn das Spiel übernommen wird – richtig schöne, nix billo“)
// ZWECK:          Klang-Bibliothek window.SPIELTON für die Spiele im Bildschirmschoner (hintergrund.js) und neue Spiele (z. B. Keks-Igel).
//                 Alle Klänge sind EIGENE, hier per Web Audio API erzeugte Synthese-Klänge – keine Tondateien, keine Nachahmung
//                 bekannter Spiel-Melodien oder -Geräusche.
// KLANGKETTE:     ein AudioContext (erst bei der ersten Nutzer-Geste) → Stimme → [trocken + selbst erzeugter Hall] → Wärme-Filter
//                 → Rumpel-Filter → sanfter Kompressor → Gesamtlautstärke (Einstellung sprache_laut × eigener Faktor) → Lautsprecher.
// REGELN (darf):  Ton nur, wenn (1) jemand selbst spielt (SPIELTON.beginn(id) wurde beim 🎮-Start gerufen – nie im automatischen
//                 Schoner-Spiel), (2) Einstellung spiel_toene an, (3) keine Ruhezeit
//                 (sprache_ruhe_von/-bis, wie bereich_spieltoene.ruhezeit), (4) die Seite sichtbar ist. (04.12.2026: Kopplung an
//                 Modul „Stimme“ entfällt – die Sprache ist ausgebaut; Regeln + Seite in bereich_spieltoene.py)
// LEISTUNG:       höchstens 12 gleichzeitige Stimmen, Mindestabstand je Klang (schnelle Punkte werden gedrosselt), jede Stimme wird
//                 nach dem Ausklingen vom Graphen getrennt; Dauerklänge (schub/summen/puls) laufen nur zwischen start und stopp.
// SCHNITTSTELLE:  SPIELTON.beginn(spielId) · SPIELTON.schluss() · SPIELTON.darf() · SPIELTON.spiele(name, opt) → true/false
//                 SPIELTON.note(hz, dauer, {art:"glocke"|"weich"|"brumm"}) · SPIELTON.start/stell/stopp(name, wert) für Dauerklänge
//                 SPIELTON.namen (alle Einzelklänge) · SPIELTON.schleifen · SPIELTON.einstellen({…}) · SPIELTON._log (Prüfung)
(function () {
  "use strict";
  if (typeof window === "undefined" || window.SPIELTON) { return; }
  const AC = window.AudioContext || window.webkitAudioContext;
  const FAKTOR = 0.6;          // Spiel-Töne etwas leiser als die Sprache
  const MAX_STIMMEN = 12;
  const NACHLAUF_MS = 6000;    // nach dem Spielende darf noch „ende“/„rekord“ erklingen
  const ABSTAND = { punkt: 45, laser: 85, knusper: 50, plopp: 35, tipp: 40, wisch: 60, holz: 40, explosion: 60, bumper: 45,
    klack: 40, saftig: 50, bonk: 50, gluck: 80, treffer: 80, autsch: 250, gross: 200, level: 400, ende: 800, rekord: 1500, start: 800,
    schild: 300, welle: 600, katastrophe: 900 };

  // ---------------------------------------------------------------------------------------------- Einstellungen
  const EINST = { an: true, laut: 85, ruhe_von: "21:00", ruhe_bis: "07:00" };
  function datenLesen() {
    try { const e = document.getElementById("spielTonDaten"); if (e) { Object.assign(EINST, JSON.parse(e.textContent) || {}); } } catch (x) { /* Standard */ }
  }
  datenLesen();
  function uhrJetzt() {
    try { return new Date().toLocaleTimeString("de-DE", { timeZone: "Europe/Berlin", hour: "2-digit", minute: "2-digit", hour12: false }); }
    catch (x) { const d = new Date(); return String(d.getHours()).padStart(2, "0") + ":" + String(d.getMinutes()).padStart(2, "0"); }
  }
  function ruhezeit() {   // genau wie bereich_spieltoene.ruhezeit(): von > bis = über Mitternacht
    const von = EINST.ruhe_von, bis = EINST.ruhe_bis, j = uhrJetzt();
    if (!von || !bis || von === bis) { return false; }
    return von > bis ? (von <= j || j < bis) : (von <= j && j < bis);
  }

  // ---------------------------------------------------------------------------------------------- Zustand
  let ctx = null, K = null, aktiv = null, nachlauf = 0;
  const stimmen = [], letzte = {}, serien = {}, schleifen = {}, log = [];
  function merken(name, gespielt, grund) {
    log.push({ zeit: Date.now(), name: name, gespielt: gespielt, grund: grund || "", spiel: aktiv });
    if (log.length > 300) { log.splice(0, log.length - 300); }
  }
  function darf() {
    if (EINST.an === false) { return false; }
    if (!aktiv && Date.now() > nachlauf) { return false; }
    if (document.hidden) { return false; }
    return !ruhezeit();
  }
  function grundNein() {
    if (EINST.an === false) { return "aus"; }
    if (!aktiv && Date.now() > nachlauf) { return "kein_spieler"; }
    if (document.hidden) { return "versteckt"; }
    return "ruhezeit";
  }

  // ---------------------------------------------------------------------------------------------- Klangkette
  function impuls(c, sek, abfall) {   // eigener Hall: Stereo-Rauschen, das weich und nach hinten dunkler ausklingt
    const n = Math.floor(c.sampleRate * sek), vor = Math.floor(c.sampleRate * 0.012), b = c.createBuffer(2, n, c.sampleRate);
    for (let k = 0; k < 2; k++) {
      const d = b.getChannelData(k); let tp = 0;
      for (let i = vor; i < n; i++) {
        const x = (i - vor) / (n - vor), glatt = 0.25 + 0.7 * x;   // später = dunkler
        tp += (Math.random() * 2 - 1 - tp) * (1 - glatt);
        d[i] = tp * Math.pow(1 - x, abfall) * (i - vor < 400 ? (i - vor) / 400 : 1);
      }
    }
    return b;
  }
  function bauen(c, ziel, lautWert) {
    const ein = c.createGain(), send = c.createGain(), hall = c.createConvolver(), hallZu = c.createGain();
    const waerme = c.createBiquadFilter(), rumpel = c.createBiquadFilter(), komp = c.createDynamicsCompressor(), master = c.createGain();
    hall.buffer = impuls(c, 1.9, 2.8); hallZu.gain.value = 0.34;
    waerme.type = "lowpass"; waerme.frequency.value = 9500; waerme.Q.value = 0.5;
    rumpel.type = "highpass"; rumpel.frequency.value = 32;
    komp.threshold.value = -18; komp.knee.value = 14; komp.ratio.value = 3; komp.attack.value = 0.006; komp.release.value = 0.25;
    master.gain.value = lautWert;
    ein.connect(waerme); send.connect(hall); hall.connect(hallZu); hallZu.connect(waerme);
    waerme.connect(rumpel); rumpel.connect(komp); komp.connect(master); master.connect(ziel);
    const r = c.createBuffer(1, c.sampleRate, c.sampleRate), rd = r.getChannelData(0);
    for (let i = 0; i < rd.length; i++) { rd[i] = Math.random() * 2 - 1; }
    return { c: c, ein: ein, send: send, master: master, rauschen: r, echt: !(c instanceof (window.OfflineAudioContext || Object)) };
  }
  function lautstaerke() { return Math.max(0.1, Math.min(1, (+EINST.laut || 85) / 100)) * FAKTOR * (EINST.faktor || 1); }
  function kette() {
    if (!AC) { return null; }
    if (!ctx) {
      try { ctx = new AC({ latencyHint: "interactive" }); } catch (x) { try { ctx = new AC(); } catch (y) { return null; } }
      K = bauen(ctx, ctx.destination, lautstaerke());
    }
    if (ctx.state === "suspended") { try { ctx.resume(); } catch (x) { /* nächste Geste */ } }
    return K;
  }
  // Chromium startet Ton erst nach einer Geste – bei jeder Berührung aufwecken (nur, wenn es schon einen Kontext gibt)
  document.addEventListener("pointerdown", function () { if (ctx && ctx.state === "suspended") { try { ctx.resume(); } catch (x) { /* egal */ } } }, { capture: true, passive: true });
  document.addEventListener("visibilitychange", function () { if (document.hidden) { alleStopp(); } });

  // Stimme = eigener Gain-Knoten (trocken + Hall-Anteil), wird nach dem Ausklingen getrennt
  function stimme(Kx, t0, hallAnteil, pegel) {
    const v = Kx.c.createGain(); v.gain.value = pegel === undefined ? 1 : pegel;
    v.connect(Kx.ein);
    if (hallAnteil > 0) { const s = Kx.c.createGain(); s.gain.value = hallAnteil; v.connect(s); s.connect(Kx.send); v._send = s; }
    return v;
  }
  function trennen(Kx, v, bis) {
    if (!Kx.echt) { return; }
    setTimeout(function () { try { v.disconnect(); if (v._send) { v._send.disconnect(); } } catch (x) { /* schon weg */ } },
      Math.max(50, (bis - Kx.c.currentTime) * 1000 + 400));
  }

  // ---------------------------------------------------------------------------------------------- Bausteine
  // ton: Oszillator(en) mit ADSR-Hüllkurve, optional Verstimmung (Chorus), Gleiten, Vibrato und Filter-Sweep → Endzeit
  function ton(Kx, ziel, o) {
    const c = Kx.c, t0 = o.t0, a = o.a || 0.005, d = o.d === undefined ? 0.1 : o.d, s = o.s || 0, h = o.h || 0, r = o.r === undefined ? 0.06 : o.r;
    const spitze = o.spitze || 0.3, ende = t0 + a + d + h + r, n = o.stimmen || 1, ve = o.verstimm || 0;
    const g = c.createGain(), dauerhaft = Math.max(0.0001, spitze * s);
    g.gain.setValueAtTime(0.0001, t0);
    g.gain.linearRampToValueAtTime(spitze, t0 + a);
    g.gain.exponentialRampToValueAtTime(s > 0 ? dauerhaft : 0.0001, t0 + a + d);
    if (s > 0) { g.gain.setValueAtTime(dauerhaft, t0 + a + d + h); g.gain.exponentialRampToValueAtTime(0.0001, ende); }
    let aus = g;
    if (o.filter) {
      const f = c.createBiquadFilter(), F = o.filter; f.type = F.typ || "lowpass"; f.Q.value = F.q || 0.8;
      f.frequency.setValueAtTime(F.f, t0);
      if (F.zu) { f.frequency.exponentialRampToValueAtTime(F.zu, t0 + (F.zeit || a + d)); }
      if (F.ende) { f.frequency.exponentialRampToValueAtTime(F.ende, ende); }
      g.connect(f); aus = f;
    }
    aus.connect(ziel);
    for (let i = 0; i < n; i++) {
      const os = c.createOscillator(); os.type = o.typ || "sine";
      os.frequency.setValueAtTime(o.f, t0);
      if (o.gleitZu) { os.frequency.exponentialRampToValueAtTime(o.gleitZu, t0 + (o.gleitZeit || d)); }
      if (n > 1) { os.detune.value = (i / (n - 1) - 0.5) * 2 * ve; }
      if (o.vib) { const l = c.createOscillator(), lg = c.createGain(); l.frequency.value = o.vib.f; lg.gain.value = o.vib.tiefe;
        l.connect(lg); lg.connect(os.detune); l.start(t0); l.stop(ende + 0.05); }
      os.connect(g); os.start(t0); os.stop(ende + 0.05);
    }
    return ende;
  }
  // rausch: gefiltertes Rauschen mit Hüllkurve und Filter-Sweep (Wisch, Plopp-Knack, Knuspern, Grollen)
  function rausch(Kx, ziel, o) {
    const c = Kx.c, t0 = o.t0, a = o.a || 0.003, d = o.d === undefined ? 0.1 : o.d, ende = t0 + a + d + (o.r || 0.02);
    const q = c.createBufferSource(); q.buffer = Kx.rauschen; q.loop = true;
    const f = c.createBiquadFilter(); f.type = o.typ || "bandpass"; f.Q.value = o.q || 1;
    f.frequency.setValueAtTime(o.f || 1000, t0);
    if (o.zu) { f.frequency.exponentialRampToValueAtTime(o.zu, t0 + (o.zeit || a + d)); }
    const g = c.createGain(); g.gain.setValueAtTime(0.0001, t0); g.gain.linearRampToValueAtTime(o.spitze || 0.2, t0 + a);
    g.gain.exponentialRampToValueAtTime(0.0001, t0 + a + d);
    q.connect(f); f.connect(g); g.connect(ziel);
    q.start(t0, Math.random() * 0.8); q.stop(ende + 0.05);
    return ende;
  }
  // Tonleitern: C-Dur-Pentatonik (freundlich, nie schief) und Halbtöne
  const PENTA = [0, 2, 4, 7, 9];
  const halb = (basis, n) => basis * Math.pow(2, n / 12);
  const penta = (stufe, basis) => halb(basis || 523.25, 12 * Math.floor(stufe / 5) + PENTA[((stufe % 5) + 5) % 5]);
  const zuf = (a, b) => a + Math.random() * (b - a);
  function glocke(Kx, v, f, t, laut, lang) {   // helle Glocke: Grundton (Chorus) + unharmonische Obertöne
    const L = laut || 1, D = lang || 1;
    let e = ton(Kx, v, { f: f, t0: t, a: 0.003, d: 0.45 * D, spitze: 0.2 * L, stimmen: 2, verstimm: 4 });
    e = Math.max(e, ton(Kx, v, { f: f * 2, t0: t, a: 0.002, d: 0.2 * D, spitze: 0.06 * L }));
    e = Math.max(e, ton(Kx, v, { f: f * 3.01, t0: t, a: 0.002, d: 0.08 * D, spitze: 0.03 * L }));
    ton(Kx, v, { typ: "triangle", f: f / 2, t0: t, a: 0.004, d: 0.12 * D, spitze: 0.045 * L });
    return e;
  }
  function blech(Kx, v, f, t, dauer, laut) {   // warmes „Blech“: verstimmte Sägezähne hinter einem sich öffnenden Filter
    return ton(Kx, v, { typ: "sawtooth", f: f, t0: t, a: 0.02, d: 0.12, s: 0.6, h: dauer, r: 0.25, spitze: 0.09 * (laut || 1), stimmen: 3, verstimm: 9,
      filter: { typ: "lowpass", f: 500, zu: Math.min(4200, f * 6), zeit: 0.06, ende: 700, q: 1.2 } });
  }
  function weich(Kx, v, f, t, dauer, laut) {   // weiche Fläche (Dreieck + Sinus), langsamer Einsatz
    ton(Kx, v, { typ: "triangle", f: f, t0: t, a: 0.12, d: 0.2, s: 0.7, h: dauer, r: 0.8, spitze: 0.07 * (laut || 1), stimmen: 2, verstimm: 6,
      filter: { typ: "lowpass", f: 900, zu: 2200, zeit: 0.3, ende: 600 } });
    return ton(Kx, v, { f: f / 2, t0: t, a: 0.15, d: 0.2, s: 0.7, h: dauer, r: 0.9, spitze: 0.05 * (laut || 1) });
  }
  function holzKlang(Kx, v, t, hoehe, laut) {   // tiefer Holz-Plopp: Körper + Holz-Moden + kurzer Anschlag
    const f = 210 * (hoehe || 1), L = laut || 1;
    let e = ton(Kx, v, { f: f, gleitZu: f * 0.72, gleitZeit: 0.05, t0: t, a: 0.002, d: 0.2, spitze: 0.42 * L });
    ton(Kx, v, { typ: "triangle", f: f * 2, t0: t, a: 0.001, d: 0.06, spitze: 0.12 * L });
    ton(Kx, v, { f: f * 2.76, t0: t, a: 0.001, d: 0.04, spitze: 0.06 * L });
    e = Math.max(e, rausch(Kx, v, { t0: t, f: 900, q: 2, d: 0.03, spitze: 0.16 * L }));
    return e;
  }
  function ploppKlang(Kx, v, t, hoehe, laut) {
    const f = 720 * (hoehe || 1), L = laut || 1;
    const e = ton(Kx, v, { f: f, gleitZu: f * 0.26, gleitZeit: 0.07, t0: t, a: 0.001, d: 0.09, spitze: 0.38 * L });
    ton(Kx, v, { f: f * 1.5, gleitZu: f * 0.5, gleitZeit: 0.04, t0: t, a: 0.001, d: 0.04, spitze: 0.08 * L });
    rausch(Kx, v, { t0: t, typ: "highpass", f: 3000, d: 0.01, spitze: 0.05 * L });
    return e;
  }
  function explosionKlang(Kx, v, t, gr) {
    if (gr >= 3) {   // groß: tiefes Grollen, lang, mit viel Hall
      let e = rausch(Kx, v, { t0: t, typ: "lowpass", f: 1800, zu: 110, zeit: 1.3, q: 0.7, a: 0.006, d: 1.45, spitze: 0.45 });
      e = Math.max(e, ton(Kx, v, { f: 72, gleitZu: 30, gleitZeit: 0.9, t0: t, a: 0.004, d: 1.1, spitze: 0.42 }));
      rausch(Kx, v, { t0: t, f: 420, q: 1.5, d: 0.09, spitze: 0.3 });
      rausch(Kx, v, { t0: t + 0.09, typ: "lowpass", f: 700, zu: 90, zeit: 0.8, a: 0.05, d: 0.9, spitze: 0.25 });   // Nachgrollen
      return e;
    }
    if (gr === 2) {   // mittel: kräftiger Knall, kürzer
      let e = rausch(Kx, v, { t0: t, typ: "lowpass", f: 2600, zu: 200, zeit: 0.55, a: 0.004, d: 0.6, spitze: 0.38 });
      e = Math.max(e, ton(Kx, v, { f: 115, gleitZu: 45, gleitZeit: 0.4, t0: t, a: 0.003, d: 0.45, spitze: 0.35 }));
      for (let i = 0; i < 4; i++) { rausch(Kx, v, { t0: t + zuf(0.02, 0.2), typ: "highpass", f: zuf(2500, 5000), d: zuf(0.01, 0.025), spitze: 0.1 }); }
      return e;
    }
    let e = rausch(Kx, v, { t0: t, f: 2200, zu: 900, q: 1.2, d: 0.12, spitze: 0.2 });   // klein: helles Knistern
    for (let i = 0; i < 8; i++) { e = Math.max(e, rausch(Kx, v, { t0: t + zuf(0, 0.17), typ: "highpass", f: zuf(3000, 7500), d: zuf(0.006, 0.02), spitze: zuf(0.08, 0.18) })); }
    return e;
  }
  function serie(name, o) {   // Tonhöhe steigt bei schnellen Serien (Punkte hintereinander), sonst von vorn
    if (o && o.stufe !== undefined) { return o.stufe; }
    const j = Date.now(), s = serien[name] || { n: -1, t: 0 };
    s.n = j - s.t < 1400 ? Math.min(s.n + 1, 11) : 0; s.t = j; serien[name] = s;
    return s.n;
  }

  // ---------------------------------------------------------------------------------------------- fertige Klänge
  // Jeder Klang: (K, Startzeit, Optionen, Stimme) → Endzeit. hall = Hall-Anteil der Stimme.
  const KLAENGE = {
    tipp: { hall: 0.1, f(Kx, t, o, v) { const f = 1500 * (o.hoehe || 1);   // kurzer, weicher Holz-Klick
      ton(Kx, v, { typ: "triangle", f: f / 2, t0: t, a: 0.001, d: 0.04, spitze: 0.1 });
      return ton(Kx, v, { f: f, gleitZu: f * 0.55, gleitZeit: 0.05, t0: t, a: 0.002, d: 0.06, spitze: 0.2 }); } },
    punkt: { hall: 0.25, f(Kx, t, o, v) { return glocke(Kx, v, penta(serie("punkt", o) + 2 + (o.hoch || 0), 523.25), t, o.laut); } },
    gross: { hall: 0.5, f(Kx, t, o, v) {   // Power-Up-Glitzer: schneller Glocken-Lauf + schimmerndes Rauschen + Fläche
      let e = 0;
      for (let i = 0; i < 8; i++) { e = Math.max(e, glocke(Kx, v, penta(5 + i, 523.25), t + i * 0.035, 0.7 - i * 0.04, 0.7)); }
      rausch(Kx, v, { t0: t, f: 3000, zu: 9000, zeit: 0.45, q: 2, a: 0.08, d: 0.45, spitze: 0.05 });
      weich(Kx, v, 523.25, t, 0.15, 0.8); weich(Kx, v, 783.99, t + 0.05, 0.1, 0.6);
      return Math.max(e, t + 1.2); } },
    treffer: { hall: 0.25, f(Kx, t, o, v) {   // dumpfer Treffer mit Körper
      ton(Kx, v, { typ: "triangle", f: 320, gleitZu: 160, gleitZeit: 0.08, t0: t, a: 0.001, d: 0.1, spitze: 0.08 });
      rausch(Kx, v, { t0: t, typ: "lowpass", f: 1400, zu: 300, zeit: 0.12, d: 0.12, spitze: 0.25 });
      return ton(Kx, v, { f: 160, gleitZu: 55, gleitZeit: 0.18, t0: t, a: 0.002, d: 0.26, spitze: 0.45 }); } },
    autsch: { hall: 0.3, f(Kx, t, o, v) {   // freundliches „Uiii-uh“ nach unten, mit Wackeln – nicht schrill
      ton(Kx, v, { typ: "triangle", f: 523, gleitZu: 262, gleitZeit: 0.34, t0: t, a: 0.01, d: 0.2, s: 0.5, h: 0.1, r: 0.12, spitze: 0.22,
        vib: { f: 9, tiefe: 30 }, filter: { typ: "lowpass", f: 2400 } });
      ton(Kx, v, { f: 349, gleitZu: 175, gleitZeit: 0.34, t0: t, a: 0.01, d: 0.2, s: 0.4, h: 0.1, r: 0.12, spitze: 0.12 });
      return ton(Kx, v, { f: 130, gleitZu: 60, gleitZeit: 0.15, t0: t, a: 0.002, d: 0.18, spitze: 0.25 }); } },
    level: { hall: 0.4, f(Kx, t, o, v) {   // kurzes, freundliches Fanfaren-Arpeggio C-E-G-C
      const n = [523.25, 659.25, 783.99, 1046.5];
      n.forEach((f, i) => { blech(Kx, v, f, t + i * 0.09, i === 3 ? 0.35 : 0.02, i === 3 ? 1.1 : 0.9); });
      blech(Kx, v, 659.25, t + 0.27, 0.35, 0.6); blech(Kx, v, 783.99, t + 0.27, 0.35, 0.6);
      glocke(Kx, v, 2093, t + 0.29, 0.5);
      return t + 1.2; } },
    ende: { hall: 0.45, f(Kx, t, o, v) {   // sanfter Abschluss: abwärts, endet ruhig auf Dur
      [783.99, 659.25, 587.33, 523.25].forEach((f, i) => {
        ton(Kx, v, { f: f, t0: t + i * 0.16, a: 0.01, d: 0.5, spitze: 0.16, stimmen: 2, verstimm: 5 });
        ton(Kx, v, { typ: "triangle", f: f / 2, t0: t + i * 0.16, a: 0.01, d: 0.3, spitze: 0.05 }); });
      [261.63, 329.63, 392, 523.25].forEach(f => { weich(Kx, v, f, t + 0.55, 0.5, 0.7); });
      return t + 2.4; } },
    rekord: { hall: 0.5, f(Kx, t, o, v) {   // festlich: Lauf nach oben, zwei Akkord-Stöße, großer Schlussakkord, Funkeln
      for (let i = 0; i < 10; i++) { glocke(Kx, v, penta(i, 523.25), t + i * 0.045, 0.6, 0.6); }
      [523.25, 659.25, 783.99].forEach(f => blech(Kx, v, f, t + 0.48, 0.12, 0.8));
      [698.46, 880, 1046.5].forEach(f => blech(Kx, v, f, t + 0.78, 0.08, 0.8));
      [523.25, 659.25, 783.99, 1046.5].forEach(f => blech(Kx, v, f, t + 1.05, 0.6, 0.9));
      weich(Kx, v, 261.63, t + 1.05, 0.6, 1); weich(Kx, v, 392, t + 1.05, 0.6, 0.8);
      for (let i = 0; i < 9; i++) { glocke(Kx, v, penta(10 + Math.floor(Math.random() * 6), 523.25), t + 1.1 + i * 0.09, 0.35, 0.5); }
      rausch(Kx, v, { t0: t + 1.05, f: 4000, zu: 10000, zeit: 0.7, q: 2, a: 0.1, d: 0.8, spitze: 0.04 });
      return t + 2.6; } },
    start: { hall: 0.3, f(Kx, t, o, v) {   // Countdown-Ticks (Holzblock) und ein aufsteigendes „Los!“
      const n = o.ticks === undefined ? 3 : o.ticks, ab = o.abstand || 0.28;
      for (let i = 0; i < n; i++) { const ti = t + i * ab;
        ton(Kx, v, { f: 880, gleitZu: 700, gleitZeit: 0.03, t0: ti, a: 0.001, d: 0.07, spitze: 0.22 });
        rausch(Kx, v, { t0: ti, f: 2500, q: 3, d: 0.02, spitze: 0.1 }); }
      const l = t + n * ab;
      [392, 523.25, 659.25, 783.99].forEach((f, i) => blech(Kx, v, f, l + i * 0.025, 0.25, 0.85));
      glocke(Kx, v, 1046.5, l + 0.08, 0.7);
      rausch(Kx, v, { t0: l, f: 800, zu: 5000, zeit: 0.3, q: 1.5, a: 0.05, d: 0.3, spitze: 0.06 });
      return l + 1.0; } },
    wisch: { hall: 0.15, f(Kx, t, o, v) {   // Luft-Wisch: Rauschen mit wanderndem Bandpass
      const runter = o.richtung === "runter", st = o.staerke || 1;
      rausch(Kx, v, { t0: t, typ: "highpass", f: 6000, a: 0.04, d: 0.1, spitze: 0.03 * st });
      return rausch(Kx, v, { t0: t, f: runter ? 4500 : 500, zu: runter ? 600 : 4500, zeit: 0.17, q: 1.2, a: 0.05, d: 0.14, spitze: 0.22 * st }); } },
    plopp: { hall: 0.2, f(Kx, t, o, v) {   // runder Plopp (Blase, Ballon) – anzahl = kleine Kaskade
      const n = Math.min(6, o.anzahl || 1); let e = 0;
      for (let i = 0; i < n; i++) { e = Math.max(e, ploppKlang(Kx, v, t + i * 0.045, (o.hoehe || 1) * (n > 1 ? zuf(0.85, 1.25) : 1), i ? 0.7 : 1)); }
      return e; } },
    knusper: { hall: 0.08, f(Kx, t, o, v) {   // Keks: mehrere kurze Knack-Impulse + tiefer Biss, vier Varianten
      const V = [[0, 0.03, 0.055, 0.1], [0, 0.02, 0.07, 0.09, 0.13], [0, 0.045, 0.08], [0, 0.025, 0.04, 0.085, 0.11, 0.15]];
      const muster = V[o.variante === undefined ? Math.floor(Math.random() * V.length) : o.variante % V.length]; let e = 0;
      muster.forEach((ab, i) => { e = Math.max(e, rausch(Kx, v, { t0: t + ab + zuf(0, 0.008), f: zuf(1800, 5200), q: zuf(2, 4), d: zuf(0.012, 0.035), spitze: zuf(0.2, 0.35) * (i ? 0.8 : 1) })); });
      rausch(Kx, v, { t0: t, typ: "lowpass", f: 650, d: 0.06, spitze: 0.22 });
      ton(Kx, v, { f: zuf(300, 480), gleitZu: 200, gleitZeit: 0.05, t0: t, a: 0.001, d: 0.05, spitze: 0.1 });
      return e; } },
    holz: { hall: 0.2, f(Kx, t, o, v) { const n = Math.min(8, o.anzahl || 1); let e = 0;   // Holz-Plopp (Turm, Steine, Kegel)
      for (let i = 0; i < n; i++) { e = Math.max(e, holzKlang(Kx, v, t + i * zuf(0.03, 0.06), (o.hoehe || 1) * (n > 1 ? zuf(0.8, 1.3) : 1), i ? 0.6 : 1)); }
      return e; } },
    saftig: { hall: 0.2, f(Kx, t, o, v) {   // Frucht: Plopp + nasser Spritzer + kleine Tropfen
      ploppKlang(Kx, v, t, 0.7, 0.9);
      let e = rausch(Kx, v, { t0: t, typ: "lowpass", f: 4500, zu: 500, zeit: 0.22, q: 2.5, a: 0.004, d: 0.24, spitze: 0.2 });
      for (let i = 0; i < 3; i++) { const f = zuf(1200, 2000); e = Math.max(e, ton(Kx, v, { f: f, gleitZu: f * 1.6, gleitZeit: 0.03, t0: t + zuf(0.04, 0.15), a: 0.001, d: 0.04, spitze: 0.05 })); }
      return e; } },
    bonk: { hall: 0.2, f(Kx, t, o, v) {   // hohler „Bonk“ (Maulwurf)
      rausch(Kx, v, { t0: t, f: 1200, q: 2, d: 0.02, spitze: 0.15 });
      ton(Kx, v, { f: 660, t0: t, a: 0.001, d: 0.05, spitze: 0.1 });
      return ton(Kx, v, { typ: "triangle", f: 330, gleitZu: 220, gleitZeit: 0.12, t0: t, a: 0.002, d: 0.15, spitze: 0.36 }); } },
    explosion: { hall: 0.55, f(Kx, t, o, v) { return explosionKlang(Kx, v, t, o.groesse || 2); } },
    laser: { hall: 0.25, f(Kx, t, o, v) {   // eigener Laser: weicher Sägezahn-Sweep, leicht verschieden
      const k = zuf(0.92, 1.08) * (o.hoehe || 1);
      ton(Kx, v, { f: 2400 * k, gleitZu: 600 * k, gleitZeit: 0.08, t0: t, a: 0.001, d: 0.08, spitze: 0.04 });
      return ton(Kx, v, { typ: "sawtooth", f: 1800 * k, gleitZu: 230 * k, gleitZeit: 0.15, t0: t, a: 0.002, d: 0.16, spitze: 0.12 * (o.laut || 1), stimmen: 2, verstimm: 14,
        filter: { typ: "lowpass", f: 3400, zu: 800, zeit: 0.16, q: 2 } }); } },
    schild: { hall: 0.5, f(Kx, t, o, v) {   // Treffer am Schiff: metallisches Schimmern + Wumms + Absacken
      let e = 0;
      [311, 467, 622, 893].forEach((f, i) => { e = Math.max(e, ton(Kx, v, { f: f, gleitZu: f * 0.94, gleitZeit: 0.8, t0: t, a: 0.002, d: 0.9 - i * 0.15, spitze: 0.08 })); });
      KLAENGE.treffer.f(Kx, t, o, v);
      ton(Kx, v, { typ: "sawtooth", f: 800, gleitZu: 110, gleitZeit: 0.5, t0: t + 0.03, a: 0.01, d: 0.5, spitze: 0.1, filter: { typ: "lowpass", f: 1800, zu: 300, zeit: 0.5 } });
      return Math.max(e, t + 1.1); } },
    // 01.12.2026 (Papa: „muss sich katastrophal anhören – buumm bäähn krabum ächts“): Schiff getroffen
    katastrophe: { hall: 0.7, f(Kx, t, o, v) {
      let e = explosionKlang(Kx, v, t, 3);                                                                  // BUUMM
      ton(Kx, v, { f: 55, gleitZu: 24, gleitZeit: 1.4, t0: t, a: 0.003, d: 1.5, spitze: 0.6 });               // tiefer Wumms
      [233, 247, 349, 370].forEach(function (f, i) {                                                        // BÄÄHN – schiefes Blech
        ton(Kx, v, { typ: "sawtooth", f: f, gleitZu: f * 0.55, gleitZeit: 0.7, t0: t + 0.12, a: 0.01, d: 0.25, s: 0.6, h: 0.3, r: 0.4,
                     spitze: 0.13, stimmen: 2, verstimm: 30 + i * 8, filter: { typ: "lowpass", f: 3000, zu: 600, zeit: 0.8, q: 3 } }); });
      e = Math.max(e, explosionKlang(Kx, v, t + 0.42, 2));                                                  // KRABUM
      explosionKlang(Kx, v, t + 0.58, 2);
      for (let i = 0; i < 14; i++) { rausch(Kx, v, { t0: t + zuf(0.5, 1.6), typ: "highpass", f: zuf(1500, 6000), d: zuf(0.01, 0.05), spitze: zuf(0.06, 0.16) }); }   // Trümmer
      e = Math.max(e, ton(Kx, v, { typ: "sawtooth", f: 190, gleitZu: 70, gleitZeit: 1.3, t0: t + 0.9, a: 0.08, d: 0.3, s: 0.7, h: 0.8, r: 0.4,    // ÄCHTS – Metall ächzt
                                   spitze: 0.09, vib: { f: 7, tiefe: 45 }, filter: { typ: "bandpass", f: 700, zu: 300, zeit: 1.3, q: 4 } }));
      return Math.max(e, t + 2.4); } },
    welle: { hall: 0.5, f(Kx, t, o, v) {   // neue Welle: geheimnisvoll aufsteigendes Motiv
      const n = [220, 261.63, 329.63, 392, 440];
      n.forEach((f, i) => { ton(Kx, v, { typ: "sawtooth", f: f, t0: t + i * 0.12, a: 0.03, d: 0.25, s: 0.4, h: 0.1, r: 0.4, spitze: 0.07, stimmen: 2, verstimm: 10,
        filter: { typ: "lowpass", f: 400 + i * 300, zu: 2400, zeit: 0.2 } }); });
      glocke(Kx, v, 880, t + 0.6, 0.6, 1.4);
      return t + 1.6; } },
    bumper: { hall: 0.3, f(Kx, t, o, v) {   // Flipper-Pilz: heller „Bong“ mit Klick
      const f = 523.25 * (o.hoehe || 1);
      rausch(Kx, v, { t0: t, typ: "highpass", f: 4000, d: 0.012, spitze: 0.08 });
      ton(Kx, v, { typ: "triangle", f: f * 4, t0: t, a: 0.001, d: 0.03, spitze: 0.08 });
      ton(Kx, v, { f: f * 1.5, t0: t, a: 0.001, d: 0.2, spitze: 0.1 });
      return ton(Kx, v, { f: f * 0.9, gleitZu: f, gleitZeit: 0.012, t0: t, a: 0.001, d: 0.35, spitze: 0.28, stimmen: 2, verstimm: 6 }); } },
    klack: { hall: 0.12, f(Kx, t, o, v) {   // mechanischer Klack (Flipperarm, Schläger, Golfschlag)
      rausch(Kx, v, { t0: t, f: 1800 * (o.hoehe || 1), q: 1.5, d: 0.025, spitze: 0.28 });
      ton(Kx, v, { typ: "triangle", f: 900 * (o.hoehe || 1), t0: t, a: 0.001, d: 0.015, spitze: 0.07 });
      return ton(Kx, v, { f: 150, gleitZu: 90, gleitZeit: 0.05, t0: t, a: 0.001, d: 0.06, spitze: 0.24 }); } },
    gluck: { hall: 0.25, f(Kx, t, o, v) {   // Wasser: drei aufsteigende Bläschen
      let e = 0;
      [0, 0.07, 0.15].forEach(ab => { const f = zuf(280, 420) * (o.hoehe || 1);
        e = Math.max(e, ton(Kx, v, { f: f, gleitZu: f * 2.6, gleitZeit: 0.06, t0: t + ab, a: 0.003, d: 0.07, spitze: 0.16, filter: { typ: "lowpass", f: 2200 } })); });
      return e; } },
  };

  // Dauerklänge: start(K, t, opt) → { stell(wert, zeit), stopp(zeit), planen(bis) }
  const SCHLEIFEN = {
    schub: function (Kx, t) {   // satter Schub: Rauschen hinter Tiefpass + tiefer Brumm, schwillt mit dem Schub an, klingt weich aus
      const c = Kx.c, v = stimme(Kx, t, 0.2, 0), q = c.createBufferSource(); q.buffer = Kx.rauschen; q.loop = true;
      const lp = c.createBiquadFilter(); lp.type = "lowpass"; lp.frequency.value = 250; lp.Q.value = 0.7;
      const bp = c.createBiquadFilter(); bp.type = "bandpass"; bp.frequency.value = 900; bp.Q.value = 0.8;
      const gb = c.createGain(); gb.gain.value = 0.25;
      const o1 = c.createOscillator(), o2 = c.createOscillator(), sub = c.createOscillator(), blp = c.createBiquadFilter(), gm = c.createGain(), gs = c.createGain();
      o1.type = o2.type = "sawtooth"; o1.frequency.value = 46; o2.frequency.value = 46.7; sub.frequency.value = 46;
      blp.type = "lowpass"; blp.frequency.value = 170; gm.gain.value = 0.5; gs.gain.value = 0.35;
      q.connect(lp); lp.connect(v); q.connect(bp); bp.connect(gb); gb.connect(v);
      o1.connect(blp); o2.connect(blp); blp.connect(gm); gm.connect(v); sub.connect(gs); gs.connect(v);
      const quellen = [q, o1, o2, sub]; quellen.forEach(s => s.start(t));
      let jetzt = 0;
      return {
        stell(wert, zeit) { wert = Math.max(0, Math.min(1, wert)); const z = zeit === undefined ? c.currentTime : zeit;
          v.gain.setTargetAtTime(wert * 0.32, z, wert > jetzt ? 0.06 : 0.3); lp.frequency.setTargetAtTime(250 + wert * 1150, z, 0.09);
          blp.frequency.setTargetAtTime(170 + wert * 160, z, 0.1); o1.frequency.setTargetAtTime(46 + wert * 6, z, 0.2); jetzt = wert; },
        stopp(zeit) { const z = zeit === undefined ? c.currentTime : zeit; v.gain.cancelScheduledValues(z); v.gain.setTargetAtTime(0, z, 0.25);
          quellen.forEach(s => { try { s.stop(z + 1.6); } catch (x) { /* schon gestoppt */ } }); trennen(Kx, v, z + 1.6); },
      };
    },
    summen: function (Kx, t) {   // dezentes Wespen-Summen: zwei Sägezähne → resonanter Tiefpass → schnelles Tremolo, leichtes Pendeln
      const c = Kx.c, v = stimme(Kx, t, 0.1, 0);
      const o1 = c.createOscillator(), o2 = c.createOscillator(), o3 = c.createOscillator(), lp = c.createBiquadFilter(), trem = c.createGain();
      const lfo = c.createOscillator(), lfoG = c.createGain(), pend = c.createOscillator(), pendG = c.createGain(), g3 = c.createGain();
      o1.type = o2.type = "sawtooth"; o3.type = "square"; o1.frequency.value = 196; o2.frequency.value = 198.6; o3.frequency.value = 98; g3.gain.value = 0.15;
      lp.type = "lowpass"; lp.frequency.value = 760; lp.Q.value = 4;
      trem.gain.value = 0.6; lfo.frequency.value = 23; lfoG.gain.value = 0.4; lfo.connect(lfoG); lfoG.connect(trem.gain);
      pend.frequency.value = 0.6; pendG.gain.value = 5; pend.connect(pendG); pendG.connect(o1.frequency); pendG.connect(o2.frequency);
      o1.connect(lp); o2.connect(lp); o3.connect(g3); g3.connect(lp); lp.connect(trem); trem.connect(v);
      const quellen = [o1, o2, o3, lfo, pend]; quellen.forEach(s => s.start(t));
      v.gain.setTargetAtTime(0.05, t, 0.15);
      return {
        stell(wert, zeit) { wert = Math.max(0, Math.min(1, wert)); const z = zeit === undefined ? c.currentTime : zeit;
          v.gain.setTargetAtTime(0.02 + wert * 0.06, z, 0.15); lp.frequency.setTargetAtTime(600 + wert * 700, z, 0.2);
          o1.frequency.setTargetAtTime(190 + wert * 30, z, 0.3); o2.frequency.setTargetAtTime(192.6 + wert * 30, z, 0.3); },
        stopp(zeit) { const z = zeit === undefined ? c.currentTime : zeit; v.gain.cancelScheduledValues(z); v.gain.setTargetAtTime(0, z, 0.2);
          quellen.forEach(s => { try { s.stop(z + 1.2); } catch (x) { /* schon gestoppt */ } }); trennen(Kx, v, z + 1.2); },
      };
    },
    puls: function (Kx, t) {   // eigener Spannungs-Puls: gedämpfte Pauke + Moll-Dreiklang D-F-A, wird mit wert schneller
      const c = Kx.c, v = stimme(Kx, t, 0.25, 1), FOLGE = [73.42, 87.31, 110, 87.31];
      let naechste = t + 0.05, i = 0, wert = 0, an = true;
      const schlag = (z) => { const f = FOLGE[i % FOLGE.length], akz = i % 4 === 0 ? 1 : 0.7;
        ton(Kx, v, { f: f * 2, gleitZu: f, gleitZeit: 0.06, t0: z, a: 0.002, d: 0.32, spitze: 0.3 * akz });
        ton(Kx, v, { typ: "triangle", f: f * 2, t0: z, a: 0.004, d: 0.16, spitze: 0.06 * akz, filter: { typ: "lowpass", f: 700 } });
        rausch(Kx, v, { t0: z, typ: "lowpass", f: 500, d: 0.03, spitze: 0.08 * akz }); i++; };
      return {
        stell(w) { wert = Math.max(0, Math.min(1, w)); },
        planen(bis) { if (Kx.echt) { naechste = Math.max(naechste, c.currentTime + 0.02); }   // nach einer Pause nichts nachholen
          while (an && naechste < bis) { schlag(naechste); naechste += 0.95 - wert * 0.6; } },
        stopp(zeit) { an = false; trennen(Kx, v, (zeit === undefined ? c.currentTime : zeit) + 0.6); },
      };
    },
  };

  // ---------------------------------------------------------------------------------------------- öffentlich
  function spiele(name, opt) {
    const o = opt || {};
    if (!KLAENGE[name]) { merken(name, false, "unbekannt"); return false; }
    if (!darf()) { merken(name, false, grundNein()); return false; }
    const j = performance.now();
    if (j - (letzte[name] || -1e9) < (ABSTAND[name] || 30)) { merken(name, false, "gedrosselt"); return false; }
    const Kx = kette(); if (!Kx) { merken(name, false, "kein_ton"); return false; }
    const jetzt = Kx.c.currentTime;
    while (stimmen.length && stimmen[0] < jetzt) { stimmen.shift(); }
    if (stimmen.length >= MAX_STIMMEN) { merken(name, false, "voll"); return false; }
    letzte[name] = j;
    try {
      const t = jetzt + 0.01, k = KLAENGE[name], v = stimme(Kx, t, k.hall, o.laut2 || 1);
      const ende = k.f(Kx, t, o, v);
      stimmen.push(ende); stimmen.sort((a, b) => a - b);
      trennen(Kx, v, ende);
      merken(name, true);
      return true;
    } catch (x) { merken(name, false, "fehler"); return false; }
  }
  function note(hz, dauer, opt) {   // einzelner Ton, z. B. für Melodie-Spiele (Farb-Echo) – art: glocke | weich | brumm
    const o = opt || {}, art = o.art || "glocke";
    if (!darf()) { merken("note", false, grundNein()); return false; }
    const Kx = kette(); if (!Kx) { return false; }
    const t = Kx.c.currentTime + 0.01, v = stimme(Kx, t, 0.3, 1), D = Math.max(0.08, +dauer || 0.3);
    let ende;
    if (art === "brumm") { ende = ton(Kx, v, { typ: "sawtooth", f: hz, t0: t, a: 0.02, d: 0.1, s: 0.6, h: D, r: 0.2, spitze: 0.12, stimmen: 2, verstimm: 15, filter: { typ: "lowpass", f: 600 } }); }
    else if (art === "weich") { ende = weich(Kx, v, hz, t, D, 1.4); }
    else { ende = glocke(Kx, v, hz, t, 1, Math.max(0.6, D * 2)); ton(Kx, v, { typ: "triangle", f: hz, t0: t, a: 0.01, d: 0.1, s: 0.5, h: D, r: 0.15, spitze: 0.08 }); }
    trennen(Kx, v, ende); merken("note", true);
    return true;
  }
  let planer = null;
  function planerPruefen() {
    const offen = Object.keys(schleifen).length;
    if (offen && !planer) {
      planer = setInterval(function () {
        if (!darf()) { alleStopp(); return; }
        Object.keys(schleifen).forEach(n => { const s = schleifen[n]; if (s.planen && ctx) { s.planen(ctx.currentTime + 0.3); } });
      }, 90);
    } else if (!offen && planer) { clearInterval(planer); planer = null; }
  }
  function start(name, wert) {
    if (!SCHLEIFEN[name]) { return false; }
    if (schleifen[name]) { if (wert !== undefined) { stell(name, wert); } return true; }
    if (!darf()) {   // Spiele rufen das jedes Bild – höchstens einmal je Sekunde notieren
      if (Date.now() - (letzte["nein_" + name] || 0) > 1000) { letzte["nein_" + name] = Date.now(); merken(name, false, grundNein()); }
      return false; }
    const Kx = kette(); if (!Kx) { return false; }
    try { schleifen[name] = SCHLEIFEN[name](Kx, Kx.c.currentTime + 0.01); } catch (x) { return false; }
    if (wert !== undefined) { schleifen[name].stell(wert); }
    merken(name, true, "start"); planerPruefen();
    return true;
  }
  function stell(name, wert) { const s = schleifen[name]; if (s) { s.stell(wert); } }
  function stopp(name) { const s = schleifen[name]; if (!s) { return; } delete schleifen[name]; try { s.stopp(); } catch (x) { /* egal */ } planerPruefen(); }
  function alleStopp() { Object.keys(schleifen).forEach(stopp); }
  function beginn(spielId) { aktiv = String(spielId || "spiel"); nachlauf = 0; kette(); auffrischen(); }
  function schluss() { aktiv = null; nachlauf = Date.now() + NACHLAUF_MS; alleStopp(); }
  function einstellen(neu) { Object.assign(EINST, neu || {}); if (K) { K.master.gain.setTargetAtTime(lautstaerke(), K.c.currentTime, 0.05); } }
  function auffrischen() {   // Einstellungen frisch vom Server (Kiosk lädt die Seite selten neu)
    if (!window.fetch) { return Promise.resolve(EINST); }
    return fetch("/spieltoene.json", { credentials: "same-origin" }).then(r => r.ok ? r.json() : null)
      .then(d => { if (d) { einstellen(d); } return EINST; }).catch(() => EINST);
  }

  // ---------------------------------------------------------------------------------------------- Hörprobe (nur Prüfung)
  // Rendert eine Liste von Klängen hintereinander in einen OfflineAudioContext → AudioBuffer (Regeln gelten hier nicht).
  // liste: [[name, opt, pause], …] oder ["schleife:schub", {verlauf:[[zeit, wert]…], dauer}]
  function probe(liste) {
    const OAC = window.OfflineAudioContext || window.webkitOfflineAudioContext, rate = 44100;
    let dauer = 0.5; liste.forEach(e => { dauer += (e[2] || 0.4) + (e[1] && e[1].dauer || 2.6); });
    const off = new OAC(2, Math.ceil(rate * dauer), rate), Kx = bauen(off, off.destination, 0.8);
    let t = 0.3;
    liste.forEach(e => {
      const name = e[0], o = e[1] || {};
      if (name.indexOf("schleife:") === 0) {
        const s = SCHLEIFEN[name.slice(9)](Kx, t), D = o.dauer || 3;
        (o.verlauf || [[0, 0.8]]).forEach(p => { s.stell(p[1], t + p[0]); if (s.planen) { s.planen(t + p[0]); } });
        if (s.planen) { s.planen(t + D); }
        s.stopp(t + D); t += D + 0.6 + (e[2] || 0.4);
        return;
      }
      if (name === "note") { const v = stimme(Kx, t, 0.3, 1); glocke(Kx, v, o.hz || 440, t, 1, 1); t += (o.ab || 0.35); return; }
      const v = stimme(Kx, t, KLAENGE[name].hall, 1), ende = KLAENGE[name].f(Kx, t, o, v);
      t = Math.max(t + (o.ab || 0), (o.ab ? t + o.ab : ende)) + (e[2] === undefined ? 0.4 : e[2]);
    });
    return off.startRendering();
  }
  function wav(buf) {   // AudioBuffer → WAV-Datei (16 Bit, Stereo) als Uint8Array
    const n = buf.length, k = buf.numberOfChannels, b = new ArrayBuffer(44 + n * k * 2), d = new DataView(b);
    const s = (o, t) => { for (let i = 0; i < t.length; i++) { d.setUint8(o + i, t.charCodeAt(i)); } };
    s(0, "RIFF"); d.setUint32(4, 36 + n * k * 2, true); s(8, "WAVE"); s(12, "fmt "); d.setUint32(16, 16, true); d.setUint16(20, 1, true);
    d.setUint16(22, k, true); d.setUint32(24, buf.sampleRate, true); d.setUint32(28, buf.sampleRate * k * 2, true); d.setUint16(32, k * 2, true);
    d.setUint16(34, 16, true); s(36, "data"); d.setUint32(40, n * k * 2, true);
    const kan = []; for (let j = 0; j < k; j++) { kan.push(buf.getChannelData(j)); }
    let p = 44; for (let i = 0; i < n; i++) { for (let j = 0; j < k; j++) { d.setInt16(p, Math.max(-1, Math.min(1, kan[j][i])) * 32767, true); p += 2; } }
    return new Uint8Array(b);
  }

  window.SPIELTON = { darf: darf, beginn: beginn, schluss: schluss, spiele: spiele, note: note, start: start, stell: stell, stopp: stopp,
    alleStopp: alleStopp, einstellen: einstellen, auffrischen: auffrischen, namen: Object.keys(KLAENGE), schleifen: Object.keys(SCHLEIFEN),
    aktiv: () => aktiv, _log: log, _probe: probe, _wav: wav, _einst: EINST };
})();

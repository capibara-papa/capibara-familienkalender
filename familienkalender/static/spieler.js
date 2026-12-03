// test003 (Wunsch 16.11.: „wenn ich von den Medien weggehe, hört die Musik auf – schade“): Familien-Spieler.
// ZWECK:          EIN Spieler für Musik, Hörspiele und Radio, der beim Seitenwechsel weiterspielt.
// WIE:            Beim ersten Abspielen wird die (Musik-)Seite zur „Hülle“: sie bleibt unsichtbar stehen und spielt,
//                 der Kalender läuft darüber in einem Rahmen (iframe) weiter. Seiten im Rahmen benutzen den Spieler
//                 der Hülle (window.top.FS). Unten ein Mini-Spieler mit ⏮ ⏯ ⏭ ⏹ und Schlaf-Timer.
// TIMER:          Dauer oder feste Endzeit; letzte 30 s leiser, dann aus. Gemerkt in localStorage („schlafTimerEnde“).
(function () {
  "use strict";
  try { if (window.top !== window && window.top.FS) { window.FS = window.top.FS; return; } } catch (e) { /* fremder Rahmen */ }
  if (window.FS) { return; }

  const a = new Audio();
  a.preload = "auto";
  const z = { art: null, liste: [], nr: -1, sender: null, meldung: "" };
  let ende = 0, letztePos = 0, laut = 0.8, huelleAktiv = false, miniEl = null;
  try { laut = (+localStorage.getItem("spielerLaut") || 80) / 100; } catch (e) { /* egal */ }
  a.volume = laut;
  const posSchl = id => "hoerspielPos_" + id;
  const kopie = x => JSON.parse(JSON.stringify(x));   // Daten aus einem Rahmen sicher übernehmen
  const aktuell = () => (z.art === "mp3" ? z.liste[z.nr] : null);
  // 23.11.2026 (Meldung „im Kiosk bei Musik fest“): Mit dem Seitenwechsel ohne Neuladen (seitenwechsel.js) bleibt die Seite
  // ohnehin stehen – dann KEINE Hülle bauen (der Seitenwechsel räumte den Rahmen weg, Leiste/Menü blieben unsichtbar).
  // Der Spieler wird dafür im Grundgerüst (basis.html) geladen und spielt über alle Seiten weiter.
  const ohneHuelle = () => !!(window.SW && window.SW.aktiv);
  a.addEventListener("playing", () => { if (z.art === "radio" && /^⏳/.test(z.meldung)) { z.meldung = ""; } });

  function mp3Laden() {
    const t = aktuell();
    if (!t) { return Promise.resolve(); }
    a.src = t.datei;
    if (t.art === "hoerspiel") {   // Hörspiel: an der gemerkten Stelle weitermachen
      let pos = 0; try { pos = +localStorage.getItem(posSchl(t.id)) || 0; } catch (e) { /* egal */ }
      if (pos > 5) { a.addEventListener("loadedmetadata", () => { if (pos < a.duration - 5) { a.currentTime = pos; } }, { once: true }); }
    }
    return a.play().catch(() => { /* z. B. Datei fehlt */ });
  }
  function mp3Spielen(liste, nr) {
    const sp = kopie(liste || []).filter(t => !t.fehlt);
    if (!sp.length) { return Promise.resolve(); }
    z.art = "mp3"; z.liste = sp; z.nr = Math.max(0, Math.min(nr || 0, sp.length - 1)); z.sender = null; z.meldung = "";
    const p = mp3Laden(); huelle(); mini(); return p;
  }
  function radioSpielen(s) {
    s = kopie(s);
    z.art = "radio"; z.sender = s; z.liste = []; z.nr = -1; z.meldung = "⏳ " + s.name + " …";
    a.src = s.url; a.volume = laut;
    const p = a.play().then(() => { z.meldung = ""; mini(); })
      .catch(() => { z.meldung = "⚠️ " + s.name + " spielt gerade nicht"; z.art = null; z.sender = null; mini(); });
    huelle(); mini(); return p;
  }
  function weiter(d) {
    if (z.art !== "mp3" || !z.liste.length) { return; }
    z.nr = (z.nr + d + z.liste.length) % z.liste.length; mp3Laden(); mini();
  }
  function pauseWechsel() { if (!z.art) { return; } if (a.paused) { a.play().catch(() => {}); } else { a.pause(); } }
  function stopp() {
    a.pause(); a.removeAttribute("src"); a.load();
    z.art = null; z.sender = null; z.liste = []; z.nr = -1; z.meldung = ""; mini();
  }
  function springen(f) { if (a.duration) { a.currentTime = a.duration * f; } }
  function lautstaerke(v) {
    laut = Math.max(0, Math.min(1, v)); delete a._vol; a.volume = laut;
    try { localStorage.setItem("spielerLaut", String(Math.round(laut * 100))); } catch (e) { /* egal */ }
  }
  a.addEventListener("ended", () => {
    const t = aktuell();
    if (t) { try { localStorage.removeItem(posSchl(t.id)); } catch (e) { /* egal */ } }
    if (z.art === "mp3" && z.nr < z.liste.length - 1) { weiter(1); } else { stopp(); }   // Ordner zu Ende: aufhören
  });
  a.addEventListener("timeupdate", () => {
    const t = aktuell();
    if (t && t.art === "hoerspiel" && Date.now() - letztePos > 4000) {
      letztePos = Date.now(); try { localStorage.setItem(posSchl(t.id), String(Math.floor(a.currentTime))); } catch (e) { /* egal */ }
    }
  });
  ["play", "pause"].forEach(ev => a.addEventListener(ev, () => mini()));

  // ---- Schlaf-Timer (Dauer oder Endzeit) für alles, was spielt
  function setzeEnde(ms) {
    ende = ms || 0;
    if (a._vol !== undefined) { a.volume = a._vol; delete a._vol; }
    try { if (ende) { localStorage.setItem("schlafTimerEnde", String(ende)); } else { localStorage.removeItem("schlafTimerEnde"); } } catch (e) { /* egal */ }
    mini();
  }
  try { const g = +localStorage.getItem("schlafTimerEnde"); if (g > Date.now()) { ende = g; } } catch (e) { /* egal */ }
  setInterval(() => {
    if (ende) {
      const r = Math.max(0, Math.round((ende - Date.now()) / 1000));
      if (r <= 30 && !a.paused) { if (a._vol === undefined) { a._vol = a.volume; } a.volume = a._vol * r / 30; }
      if (r <= 0) { stopp(); setzeEnde(0); z.meldung = "😴 Timer abgelaufen – alles aus."; setTimeout(() => { z.meldung = ""; mini(); }, 8000); }
    }
    mini();
  }, 1000);

  function zustand() {
    const t = aktuell();
    return { art: z.art, laeuft: !!z.art && !a.paused, titel: t ? kopie(t) : null, sender: z.sender ? kopie(z.sender) : null,
             nr: z.nr, anzahl: z.liste.length, zeit: a.currentTime || 0, dauer: isFinite(a.duration) ? a.duration : 0,
             ende: ende, meldung: z.meldung, laut: laut, huelle: huelleAktiv };
  }

  // ---- Hülle: diese Seite bleibt (unsichtbar) stehen und spielt, der Kalender läuft darüber im Rahmen weiter
  function huelle() {
    if (huelleAktiv || window.top !== window || ohneHuelle()) { return; }
    huelleBauen(location.href);
  }
  // 24.11.2026 (Meldung „Musik bricht nach dem Abmelden ab“): beim Abmelden, während Musik läuft, NICHT neu laden, sondern
  // jetzt die Hülle bauen – die abgemeldete Seite (url) erscheint im Rahmen, diese Seite ruht unsichtbar und spielt weiter.
  function huelleJetzt(url) {
    if (window.top !== window) { return false; }
    if (huelleAktiv) { const fr = document.getElementById("fsRahmen"); if (fr) { fr.src = url; return true; } }
    if (window.SW && window.SW.alsGrund) { window.SW.alsGrund(() => huelleBauen(url)); } else { huelleBauen(url); }
    return true;
  }
  function huelleBauen(src) {
    huelleAktiv = true; window.FS_HUELLE = true;
    if (window.SW && window.SW.seiteRuhen) { window.SW.seiteRuhen(); }   // Programme dieser Seite anhalten (sie wechselt nicht mehr)
    const f = document.createElement("iframe");
    f.id = "fsRahmen"; f.src = src; f.title = "Familienkalender";
    f.style.cssText = "position:fixed;inset:0;width:100%;height:100%;border:0;z-index:2147483000;background:#fff;";
    document.body.appendChild(f);
    delete f.__swGen;   // gehört dem Grundgerüst – nie beim Seitenwechsel wegräumen
    // Bedienung im Rahmen zählt für die Ruhe-Uhr dieser Seite (Lebenszeichen, Nacht-Wächter)
    f.addEventListener("load", () => {
      try {
        ["pointerdown", "keydown", "touchstart", "wheel"].forEach(t => f.contentWindow.document.addEventListener(t, () => { if (window.RUHE) { window.RUHE.tipp(); } }, { capture: true, passive: true }));
      } catch (e) { /* egal */ }
    });
    document.documentElement.style.overflow = "hidden";
    Array.prototype.forEach.call(document.body.children, k => { if (k !== f && k.id !== "fsMini") { k.style.visibility = "hidden"; } });
    const hg = document.getElementById("hgCanvas");
    if (hg && hg._stopp) { hg._stopp(); hg._stopp = null; }   // Hintergrund der unsichtbaren Seite anhalten
    f.addEventListener("load", () => {
      try {
        const w = f.contentWindow;
        document.title = w.document.title;
        history.replaceState(null, "", w.location.pathname + w.location.search);   // Adresse folgt dem Rahmen
      } catch (e) { /* egal */ }
      mini();
    });
  }

  // ---- Mini-Spieler (nur in der Hülle, nicht auf der Musik-Seite selbst)
  function mini() {
    if (window.top !== window || !(huelleAktiv || ohneHuelle())) { return; }
    const s = zustand();
    let pfad = "", karte = false;
    try { const w = huelleAktiv ? document.getElementById("fsRahmen").contentWindow : window; pfad = w.location.pathname; karte = !!w.document.getElementById("musikKarte"); } catch (e) { /* egal */ }
    const zeigen = (s.art || s.ende || s.meldung) && pfad !== "/musik" && !karte;   // Musik-Seite oder Musik-Karte sichtbar: kein Mini-Spieler
    if (!miniEl) {
      miniEl = document.createElement("div");
      miniEl.id = "fsMini";
      miniEl.style.cssText = "position:fixed;left:50%;bottom:10px;transform:translateX(-50%);z-index:2147483600;display:none;align-items:center;gap:6px;" +
        "max-width:min(560px,calc(100vw - 20px));padding:5px 8px 5px 5px;border-radius:26px;background:rgb(20,22,40);color:#fff;" +   // 03.12.2026: deckend, kein Weichzeichner (Leistung)
        "box-shadow:0 6px 20px rgba(0,0,0,.35);font:600 14px/1.2 'Segoe UI',Arial,sans-serif;";
      miniEl.innerHTML = "<span data-b style='width:38px;height:38px;flex:0 0 38px;border-radius:50%;background:#4f8cff center/cover;display:flex;align-items:center;justify-content:center;font-size:20px;'></span>" +
        "<span data-t style='flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;cursor:pointer;padding:0 4px;' title='Zur Musik'></span>" +
        ["zurueck:⏮", "play:⏯", "weiter:⏭", "stopp:⏹"].map(x => { const [k, z2] = x.split(":"); return "<button type='button' data-k='" + k + "' style='width:34px;height:34px;margin:0;padding:0;border:none;border-radius:50%;background:rgba(255,255,255,.12);color:#fff;font-size:16px;cursor:pointer;'>" + z2 + "</button>"; }).join("") +
        "<span data-u style='font-weight:700;color:#9cc4ff;white-space:nowrap;padding:0 4px;'></span>";
      document.body.appendChild(miniEl);
      delete miniEl.__swGen;   // gehört dem Grundgerüst, nicht der gerade offenen Seite (sonst beim Seitenwechsel entfernt)
      miniEl.addEventListener("click", (e) => {
        const k = e.target.closest("[data-k]");
        if (k) { ({ zurueck: () => weiter(-1), play: pauseWechsel, weiter: () => weiter(1), stopp: stopp })[k.dataset.k](); return; }
        if (e.target.closest("[data-t]")) {
          if (!huelleAktiv) { if (window.seiteWechseln) { window.seiteWechseln("/musik"); } else { location.href = "/musik"; } return; }
          try { document.getElementById("fsRahmen").contentWindow.location.href = "/musik"; } catch (x) { /* egal */ }
        }
      });
    }
    miniEl.style.display = zeigen ? "flex" : "none";
    if (!zeigen) { return; }
    const t = s.titel, bild = miniEl.querySelector("[data-b]");
    bild.style.backgroundImage = t && t.cover ? "url('" + t.cover + "')" : (s.sender && s.sender.bild ? "url('" + s.sender.bild + "')" : "");
    bild.textContent = (t && t.cover) || (s.sender && s.sender.bild) ? "" : (s.art === "radio" ? "📻" : (t && t.art === "hoerspiel" ? "🎧" : "🎵"));
    miniEl.querySelector("[data-t]").textContent = s.meldung || (t ? t.titel + (t.kuenstler ? " · " + t.kuenstler : "") : (s.sender ? s.sender.name : "Nichts spielt"));
    miniEl.querySelector("[data-k=play]").textContent = s.laeuft ? "⏸" : "▶";
    miniEl.querySelectorAll("[data-k=zurueck],[data-k=weiter]").forEach(b => { b.style.display = s.art === "mp3" && s.anzahl > 1 ? "" : "none"; });
    miniEl.querySelector("[data-k=play]").style.display = s.art ? "" : "none";
    miniEl.querySelector("[data-k=stopp]").style.display = s.art ? "" : "none";
    let u = "";
    if (s.ende) { const r = Math.max(0, Math.round((s.ende - Date.now()) / 1000)); u = "⏲️ " + Math.floor(r / 60) + ":" + String(r % 60).padStart(2, "0"); }
    miniEl.querySelector("[data-u]").textContent = u;
  }

  window.FS = { mp3Spielen, radioSpielen, weiter, pauseWechsel, stopp, springen, lautstaerke, setzeEnde, zustand, huelleJetzt, audio: a };
})();

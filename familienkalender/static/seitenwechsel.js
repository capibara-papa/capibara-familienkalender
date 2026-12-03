// 19.11.2026 (Wunsch „Kiosk flüssig, aus einem Guss“): Seitenwechsel OHNE komplettes Neuladen.
// ZWECK:   Ein Tipp auf einen Menüpunkt (oder location.href = …, location.reload()) lädt nur noch den Inhalt der neuen
//          Seite (<main>) nach und tauscht ihn aus. Leiste, Kopf, Hintergrund, Musik usw. bleiben einfach stehen –
//          nichts blitzt, nichts baut sich neu auf.
// WIE:     Die Navigation-Schnittstelle des Browsers (Chromium/Edge) meldet jeden Seitenwechsel; wir fangen ihn ab,
//          holen die neue Seite per fetch, tauschen <main> und lassen ihre Skripte laufen.
// AUFRÄUMEN: Zeitgeber, Ereignisse und Beobachter, die eine Seite anlegt, gehören dieser Seite („Generation“).
//          Nach dem Wechsel tun die alten nichts mehr und werden entfernt – so sammelt sich nichts an.
// SICHERHEIT: Im Zweifel wird ganz normal neu geladen: bei Fehlern, Formularen (POST), anderen Seiten-Grundlagen
//          (z. B. andere Anmeldung), neuem Tag, nach 6 Stunden oder 300 Wechseln. Ohne die Schnittstelle (z. B. ältere
//          iPhones) bleibt einfach alles wie bisher.
(function () {
  "use strict";
  if (window.SW) { return; }
  var hatNav = "navigation" in window && window.fetch && window.DOMParser;

  // ---------- 1) Zuordnung: wem gehört ein Zeitgeber / ein Ereignis? (0 = Grundgerüst, sonst Seiten-Generation)
  var gen = 0, aktiv = 0, wechsel = 0, ladeZeit = Date.now(), ladeTag = new Date().toDateString();
  var intervalle = [], beobachter = [], ladeWarte = null;

  function huelle(fn, owner, aufAlt) {   // führt fn nur aus, solange die Seite noch die aktuelle ist
    return function () {
      if (owner !== gen) { if (aufAlt) { aufAlt.call(this); } return undefined; }
      var vor = aktiv; aktiv = owner;
      try { return fn.apply(this, arguments); } finally { aktiv = vor; }
    };
  }
  var oSI = window.setInterval, oST = window.setTimeout, oCI = window.clearInterval, oCT = window.clearTimeout, oRAF = window.requestAnimationFrame;
  window.setInterval = function (fn, ms) {
    var owner = aktiv, rest = Array.prototype.slice.call(arguments, 2);
    if (!owner || typeof fn !== "function") { return oSI.apply(window, arguments); }
    var id = null;
    id = oSI.apply(window, [huelle(fn, owner, function () { oCI.call(window, id); }), ms].concat(rest));
    intervalle.push(id);
    return id;
  };
  window.setTimeout = function (fn, ms) {
    var owner = aktiv;
    if (!owner || typeof fn !== "function") { return oST.apply(window, arguments); }
    return oST.apply(window, [huelle(fn, owner), ms].concat(Array.prototype.slice.call(arguments, 2)));
  };
  if (oRAF) {
    window.requestAnimationFrame = function (fn) {
      var owner = aktiv;
      return oRAF.call(window, owner && typeof fn === "function" ? huelle(fn, owner) : fn);
    };
  }
  // Ereignisse: nur die von Seiten angelegten werden „eingepackt“; das Grundgerüst bleibt völlig unverändert
  var oAdd = EventTarget.prototype.addEventListener, oRem = EventTarget.prototype.removeEventListener;
  var paare = new WeakMap();   // Original -> eingepackte Funktion (zum Wieder-Entfernen)
  EventTarget.prototype.addEventListener = function (typ, fn, opt) {
    var owner = aktiv;
    if (!owner || typeof fn !== "function") { return oAdd.call(this, typ, fn, opt); }
    if (ladeWarte && (typ === "DOMContentLoaded" || typ === "load") && (this === document || this === window)) {
      ladeWarte.push(huelle(fn, owner));   // nach dem Tausch gibt es kein „Laden“ mehr – gleich danach ausführen
      return undefined;
    }
    var ziel = this, w = null;
    w = huelle(fn, owner, function () { oRem.call(ziel, typ, w, opt); });
    var m = paare.get(fn); if (!m) { m = []; paare.set(fn, m); }
    m.push({ ziel: this, typ: typ, w: w });
    return oAdd.call(this, typ, w, opt);
  };
  EventTarget.prototype.removeEventListener = function (typ, fn, opt) {
    var m = typeof fn === "function" ? paare.get(fn) : null;
    if (m) {
      for (var i = m.length - 1; i >= 0; i--) {
        if (m[i].ziel === this && m[i].typ === typ) { oRem.call(this, typ, m[i].w, opt); m.splice(i, 1); }
      }
    }
    return oRem.call(this, typ, fn, opt);
  };
  ["MutationObserver", "ResizeObserver", "IntersectionObserver"].forEach(function (name) {
    var Orig = window[name];
    if (!Orig) { return; }
    var Neu = function (cb, opt) {
      var owner = aktiv, o = new Orig(owner && typeof cb === "function" ? huelle(cb, owner) : cb, opt);
      if (owner) { beobachter.push(o); }
      return o;
    };
    Neu.prototype = Orig.prototype;
    window[name] = Neu;
  });
  // Promise-Folgen (z. B. fetch(...).then) einer verlassenen Seite laufen nicht mehr ins Leere
  var oThen = Promise.prototype.then;
  Promise.prototype.then = function (a, b) {
    var owner = aktiv;
    if (!owner) { return oThen.call(this, a, b); }
    return oThen.call(this, typeof a === "function" ? huelle(a, owner) : a, typeof b === "function" ? huelle(b, owner) : b);
  };

  // Elemente, die eine Seite direkt an <body>/<html> hängt (z. B. der Bildschirmschoner der Woche), gehören der Seite
  // und werden beim Wechsel mit entfernt – sonst bliebe z. B. ein „toter“ Schoner liegen (Fehler 19.11.)
  function merken(eltern, knoten) {
    if (aktiv && (eltern === document.body || eltern === document.documentElement) && knoten && knoten.nodeType === 1) { knoten.__swGen = aktiv; }
  }
  var oApp = Node.prototype.appendChild, oIns = Node.prototype.insertBefore;
  Node.prototype.appendChild = function (k) { merken(this, k); return oApp.call(this, k); };
  Node.prototype.insertBefore = function (k, r) { merken(this, k); return oIns.apply(this, arguments); };
  ["append", "prepend"].forEach(function (f) {
    var o = Element.prototype[f];
    if (!o) { return; }
    Element.prototype[f] = function () { var t = this; Array.prototype.forEach.call(arguments, function (k) { merken(t, k); }); return o.apply(this, arguments); };
  });
  var oIAE = Element.prototype.insertAdjacentElement;
  Element.prototype.insertAdjacentElement = function (wo, k) {
    if (wo === "beforeend" || wo === "afterbegin") { merken(this, k); }
    return oIAE.call(this, wo, k);
  };
  function seitenResteWeg() {
    [document.body, document.documentElement].forEach(function (e) {
      Array.prototype.slice.call(e.children).forEach(function (k) { if (k.__swGen && k.__swGen !== gen) { k.remove(); } });
    });
  }

  function seiteBeginn() { gen = Math.max(gen, 1); aktiv = gen; }
  function seiteEnde() { aktiv = 0; }

  // ---------- 2) Seite tauschen
  var VOLL = false;
  function voll(url) { VOLL = true; if (!url || url === location.href) { location.reload(); } else { location.assign(url); } }
  function kennung(doc) { var m = doc.querySelector('meta[name="seiten-basis"]'); return m ? m.content : ""; }

  // Klassen am <html>, die nur für den Übergang beim Neuladen da sind (nach dem Tausch entfernen)
  var UEBERGANG_KLASSEN = ["von-oben", "von-unten", "sanft-ab", "schnell-rein", "leiste-rein", "leiste-einflug", "menue-rein",
                           "kreis-flug", "kopf-tausch", "kopf-halten", "wm-offen", "schoner-an", "schoner-deckel", "schoner-direkt"];
  var UEBERGANG_MERKER = ["vonOben", "sanftAb", "schnellRein", "leisteEinflug", "leisteDa", "kreiseOben", "kreisFlug", "kopfHalten"];

  function aktivAbgleichen(neuDoc, sel) {   // Markierung „aktiv“ in Leiste/Menüs wie in der neuen Seite
    function schl(el) { return (el.getAttribute("href") || "") + "|" + (el.getAttribute("title") || "") + "|" + (el.textContent || "").trim().slice(0, 30); }
    var an = {};
    neuDoc.querySelectorAll(sel).forEach(function (el) { if (el.classList.contains("aktiv")) { an[schl(el)] = 1; } });
    document.querySelectorAll(sel).forEach(function (el) { el.classList.toggle("aktiv", !!an[schl(el)]); });
  }

  function skripteAusfuehren(wurzel) {
    var liste = Array.prototype.slice.call(wurzel.querySelectorAll("script"));
    return liste.reduce(function (kette, alt) {
      return kette.then(function () {
        var typ = (alt.getAttribute("type") || "").trim().toLowerCase();
        if (typ && typ !== "text/javascript" && typ !== "module" && typ !== "application/javascript") { return; }   // z. B. JSON-Daten
        var neu = document.createElement("script");
        Array.prototype.forEach.call(alt.attributes, function (at) { neu.setAttribute(at.name, at.value); });
        if (alt.src) {
          return new Promise(function (fertig) { neu.onload = neu.onerror = function () { fertig(); }; alt.replaceWith(neu); });
        }
        neu.textContent = alt.textContent;
        aktiv = gen;
        try { alt.replaceWith(neu); } finally { aktiv = 0; }
      });
    }, Promise.resolve());
  }

  async function laden(url, art) {
    // 20.11.2026 (Meldung „hängt nach längerer Zeit im Menü“): nie endlos warten – nach 8 s Abbruch, dann lädt der
    // Aufrufer die Seite ganz normal (voll). So bleibt die Bedienung nie an einem hängenden Abruf stecken.
    var abbruch = new AbortController(), uhr = oST.call(window, function () { abbruch.abort(); }, 8000);
    var r;
    try { r = await fetch(url, { credentials: "same-origin", headers: { "X-Seitenwechsel": "1" }, cache: "no-store", signal: abbruch.signal }); }
    finally { oCT.call(window, uhr); }
    var ct = r.headers.get("Content-Type") || "";
    if (!r.ok || ct.indexOf("text/html") < 0) { voll(r.url || url); return; }
    var text = await r.text();
    var doc = new DOMParser().parseFromString(text, "text/html");
    var neuMain = doc.querySelector("main"), altMain = document.querySelector("main");
    if (art === "reload" && neuMain && kennung(doc) !== kennung(document) && kennung(doc).indexOf("gast|") !== 0) {
      neuLadenFaellig = true;   // 19.11.: neue Version o. Ä. – wird versteckt im Bildschirmschoner nachgeholt
      return;
    }
    if (!neuMain || !altMain || kennung(doc) !== kennung(document) || kennung(doc) === "") { voll(r.url || url); return; }
    if (r.url && new URL(r.url).pathname !== new URL(url).pathname) {   // umgeleitet
      if (AUSNAHMEN.test(new URL(r.url).pathname) || /^\/pin/.test(new URL(r.url).pathname)) { voll(r.url); return; }   // z. B. Anmeldung/PIN: normal
      try { history.replaceState(history.state, "", r.url); } catch (e) { /* egal */ }   // z. B. „/“ -> „/woche“
    }

    // Auffrischen ohne Änderung an DIESER Seite (der Live-Kanal meldet auch Änderungen anderer Seiten): nichts tun –
    // sonst baut sich z. B. die Countdown-Reihe unten jedes Mal sichtbar neu auf (Wunsch 19.11.)
    if (art === "reload" && serverStand && serverStand.pfad === location.pathname && serverStand.html === neuMain.innerHTML) {
      letzterTausch = Date.now();
      return;
    }
    // 19.11.2026 (Wunsch): beim Wechsel in ein anderes Menü sanft überblenden (View Transitions – Leiste/Uhr bleiben stehen).
    // Beim stillen Auffrischen ohne Überblendung, aber ebenfalls „eingefroren“: man sieht erst das fertige Bild,
    // nie den Aufbau. Im Turbo-Modus / „Bewegung reduzieren“ nur blenden, wenn nötig.
    var html = document.documentElement;
    var ruhig = html.classList.contains("turbo") || html.classList.contains("schlicht") || (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
    if (document.startViewTransition) {
      // 19.11.2026 (Wunsch „die Kacheln gleitend verändern“): beim Auffrischen gleiten sichtbare Kacheln an ihre neue
      // Größe/Stelle; beim Menüwechsel wird überblendet
      var klasse = ruhig ? "sw-still" : (art === "reload" ? "sw-gleit" : "sw-blend");
      html.classList.add(klasse);
      if (klasse === "sw-gleit") { kachelNamen(document.querySelector("main")); }
      var vt = document.startViewTransition(function () {
        return tauschen(doc, neuMain, url, art).then(function () { if (klasse === "sw-gleit") { kachelNamen(document.querySelector("main")); } });
      });
      vt.finished.finally(function () {
        html.classList.remove(klasse);
        document.querySelectorAll("[data-sw-name]").forEach(function (el) { el.style.viewTransitionName = ""; el.removeAttribute("data-sw-name"); });
      });
      vt.ready.catch(function () {});   // 20.11.: „übersprungen“ (schneller zweiter Wechsel) ist kein Fehler
      try { await vt.updateCallbackDone; } catch (e) { /* Inhalt ist trotzdem getauscht */ }
      return;
    }
    await tauschen(doc, neuMain, url, art);
  }

  var serverStand = null;   // zuletzt vom Server gelieferter Inhalt (zum Vergleichen beim Auffrischen)
  var neuLadenFaellig = false;
  // Kacheln, die man gerade sieht, bekommen einen Namen (Tag + Spalte bzw. Platz in der Reihe) – gleich benannte
  // Kacheln gleiten beim Auffrischen von der alten an die neue Stelle/Größe
  function kachelNamen(wurzel) {
    if (!wurzel) { return; }
    var hoch = window.innerHeight, zaehl = {}, rahmen = new Map();
    // 01.12.2026 (Papa: „beim Neueinlesen unten hinter den Kacheln kurz der Kalender“ – mit Bildfolge nachgestellt): Teile mit
    // eigenem Übergangsnamen werden OHNE den Zuschnitt ihres Scroll-Bereichs gezeichnet. Zellen, die unter der Kachelleiste
    // abgeschnitten liegen, schoben sich so für ~0,5 s vor den Leisten-Hintergrund. Darum gleitet nur, was GANZ in seinem
    // sichtbaren Ausschnitt (nächster Vorfahr mit overflow ≠ visible, sonst das Fenster) liegt.
    function ausschnitt(el) {
      for (var a = el.parentElement; a && a !== document.body; a = a.parentElement) {
        if (rahmen.has(a)) { return rahmen.get(a); }
        var cs = getComputedStyle(a);
        if (cs.overflowY !== "visible" || cs.overflowX !== "visible") { var q = a.getBoundingClientRect(); rahmen.set(a, q); return q; }
      }
      return { top: 0, left: 0, bottom: hoch, right: window.innerWidth };
    }
    function sichtbar(el) {
      var r = el.getBoundingClientRect(); if (!(r.width > 0 && r.bottom > 0 && r.top < hoch)) { return false; }
      var q = ausschnitt(el);
      return r.top >= q.top - 1 && r.bottom <= q.bottom + 1 && r.left >= q.left - 1 && r.right <= q.right + 1 && r.bottom <= hoch;
    }
    var benutzt = {};   // jeder Name nur einmal (doppelte Namen würden das Gleiten abbrechen)
    function setzen(el, n) {
      n = n.replace(/[^a-zA-Z0-9_-]/g, "_");
      if (benutzt[n]) { return; }
      benutzt[n] = 1; el.style.viewTransitionName = n; el.setAttribute("data-sw-name", "1");
    }
    var datum = {};
    wurzel.querySelectorAll(".sk-datum[data-z]").forEach(function (d) { datum[d.dataset.z] = d.dataset.datum; if (sichtbar(d)) { setzen(d, "swd-" + d.dataset.datum); } });
    wurzel.querySelectorAll(".sk-zelle[data-z]").forEach(function (z) {
      var k = (datum[z.dataset.z] || z.dataset.z), i = zaehl[k] = (zaehl[k] || 0) + 1;
      if (sichtbar(z)) { setzen(z, "swz-" + k + "-" + i); }
    });
    wurzel.querySelectorAll(".tag[data-datum]").forEach(function (t) { if (sichtbar(t)) { setzen(t, "swt-" + t.dataset.datum); } });   // Quer-Ansicht
    var reihe = wurzel.querySelector(".unten-reihe");
    if (reihe) { Array.prototype.forEach.call(reihe.children, function (c, i) { if (c.offsetParent && sichtbar(c)) { setzen(c, "swk-" + i); } }); }
  }
  function bereit(wurzel) {   // kurz warten, bis Bilder da und Größen berechnet sind (höchstens 350 ms)
    var bilder = Array.prototype.filter.call(wurzel.querySelectorAll("img"), function (i) { return !i.complete; });
    var warten = Promise.all(bilder.map(function (i) { return new Promise(function (ok) { i.addEventListener("load", ok, { once: true }); i.addEventListener("error", ok, { once: true }); }); }));
    var zeit = new Promise(function (ok) { oST.call(window, ok, 350); });
    // kein requestAnimationFrame: während der Überblendung ist das Zeichnen angehalten – kurze Pause genügt
    return Promise.race([warten, zeit]).then(function () { return new Promise(function (ok) { oST.call(window, ok, 40); }); });
  }

  async function tauschen(doc, neuMain, url, art) {
    var altMain = document.querySelector("main");
    serverStand = { pfad: new URL(url, location.href).pathname, html: neuMain.innerHTML };
    // alte Seite abmelden: ihre Zeitgeber/Ereignisse/Beobachter tun ab jetzt nichts mehr
    gen += 1; wechsel += 1;
    intervalle.forEach(function (id) { oCI.call(window, id); }); intervalle = [];
    beobachter.forEach(function (o) { try { o.disconnect(); } catch (e) { /* egal */ } }); beobachter = [];
    document.querySelectorAll("dialog[open]").forEach(function (d) { try { d.close(); } catch (e) { /* egal */ } });
    // 20.11.: kleine Menüs (Planen, Küche) nach dem Wechsel schließen – sonst klappt der nächste Tipp sie zu statt auf
    document.querySelectorAll(".planen-fenster").forEach(function (f) { f.hidden = true; });
    seitenResteWeg();
    // Übergangs-Klassen der alten Seite VOR dem Start der neuen entfernen (die neue darf sie wieder setzen, z. B. Schoner)
    UEBERGANG_KLASSEN.forEach(function (k) { document.documentElement.classList.remove(k); });
    if (window.hgRuhe) { try { window.hgRuhe(false); } catch (e) { /* egal */ } }   // Hintergrund wieder laufen lassen

    // Teile außerhalb von <main>, die zur Seite gehören
    document.title = doc.title;
    var nb = doc.body.className.split(/\s+/);
    ["ist-woche", "rolle-eltern", "rolle-kind"].forEach(function (k) { document.body.classList.toggle(k, nb.indexOf(k) >= 0); });
    var hA = document.querySelector("header"), hN = doc.querySelector("header");
    if (hA && hN) { ["kopf-gross"].forEach(function (k) { hA.classList.toggle(k, hN.classList.contains(k)); }); }
    var pA = document.getElementById("einstPanel"), pN = doc.getElementById("einstPanel");
    if (pA && pN) { pA.className = pN.className; pA.innerHTML = pN.innerHTML;
      try { document.dispatchEvent(new Event("einstNeu")); } catch (e) { /* egal */ } }   // 20.11.: Fenster-Skripte frisch einrichten
    var einstFest = !!(pN && pN.classList.contains("fest"));   // Einstellungsseite: Fenster fest offen, Inhalt daneben
    document.body.classList.toggle("panel-fest", einstFest);
    var ek = document.getElementById("schieneEinst"); if (ek) { ek.classList.toggle("aktiv", einstFest); }
    aktivAbgleichen(doc, ".schiene .sch-punkt, .schiene .planen-knopf, #spassKreise a, .spass-box, .planen-fenster a, #kuecheFenster a");

    // Beim Auffrischen derselben Seite: Scroll-Stand merken (Fenster und scrollbare Bereiche mit id, z. B. #skPlan)
    var merk = null;
    if (art === "reload") {
      merk = { y: window.scrollY, el: {} };
      altMain.querySelectorAll("[id]").forEach(function (el) { if (el.scrollTop > 0 || el.scrollLeft > 0) { merk.el[el.id] = [el.scrollTop, el.scrollLeft]; } });
    }
    // <main> tauschen und die Skripte der neuen Seite ausführen
    var neu = document.importNode(neuMain, true);
    altMain.replaceWith(neu);
    // 20.11.2026 (Belastungstest: sehr schnelles Tippen): jeder Wechsel hat seine EIGENE Warteliste – überholen sich zwei
    // Wechsel, fand der erste sonst eine leere (null) Liste vor und brach mit einem Fehler ab
    var meineWarte = ladeWarte = [];
    try { await skripteAusfuehren(neu); } finally {
      if (ladeWarte === meineWarte) { ladeWarte = null; }
      meineWarte.forEach(function (f) { try { f.call(document, new Event("DOMContentLoaded")); } catch (e) { console.error(e); } });
    }
    try { UEBERGANG_MERKER.forEach(function (k) { sessionStorage.removeItem(k); }); } catch (e) { /* egal */ }
    if (art !== "reload") { window.scrollTo(0, 0); }
    else if (merk) {
      window.scrollTo(0, merk.y);
      Object.keys(merk.el).forEach(function (id) { var el = document.getElementById(id); if (el) { el.scrollTop = merk.el[id][0]; el.scrollLeft = merk.el[id][1]; } });
    }
    letzterTausch = Date.now();
    document.dispatchEvent(new CustomEvent("seitenwechsel", { detail: { url: url, art: art } }));
    await bereit(neu);   // erst das fertige Bild zeigen (Überblendung wartet darauf)
  }

  // Überblendung: nur die ganze Ansicht weich überblenden – keine einzelnen Teile verschieben oder strecken
  (function () {
    var st = document.createElement("style");
    st.textContent =
      "html.sw-blend body, html.sw-blend body *, html.sw-still body, html.sw-still body * { view-transition-name: none !important; }" +
      // 01.12.2026 (Bildfolge: beim stillen Auffrischen alles kurz zu hell/rosa): ohne Animation lagen altes und neues Bild
      // gleichzeitig voll sichtbar übereinander, und Chromium ADDIERT sie (plus-lighter) – das alte Bild jetzt einfach ausblenden
      "html.sw-still::view-transition-old(root) { animation: none; opacity: 0; } html.sw-still::view-transition-new(root) { animation: none; mix-blend-mode: normal; }" +
      "html.sw-gleit body, html.sw-gleit body *:not([data-sw-name]) { view-transition-name: none !important; }" +
      "html.sw-gleit::view-transition-old(root) { animation: none; opacity: 0; } html.sw-gleit::view-transition-new(root) { animation: none; mix-blend-mode: normal; }" +
      "html.sw-gleit::view-transition-group(*) { animation-duration: .45s; animation-timing-function: cubic-bezier(.25,.8,.3,1); }" +
      "html.sw-gleit::view-transition-old(*), html.sw-gleit::view-transition-new(*) { animation-duration: .3s; }" +
      "html.sw-blend::view-transition-old(root) { animation: swAus .28s ease-in both; }" +
      "html.sw-blend::view-transition-new(root) { animation: swEin .38s ease-out both; }" +
      "@keyframes swAus { to { opacity: 0; } } @keyframes swEin { from { opacity: 0; } }";
    (document.head || document.documentElement).appendChild(st);
  })();

  // ---------- 3) Navigation abfangen
  var AUSNAHMEN = /^\/(login|logout|einrichtung|api\/|static\/|bild\/|emoji\/|kiosk-mess|sicherung\/|diashow\/|rezeptbild\/|hintergrund-bild|kopfbild|gast)/;
  function abfangen(e) {
    if (VOLL || !e.canIntercept || e.hashChange || e.downloadRequest !== null || e.formData) { return false; }
    if (window.FS_HUELLE) { return false; }   // 24.11.2026: Musik-Hülle – die Adresse folgt nur dem Rahmen (replaceState), nie neu laden
    // Anmeldung/Abmeldung wechselt das ganze Grundgerüst: sofort normal laden (ohne Umweg über fetch – sonst ruckelt es)
    if (window.__vollLaden || kennung(document).indexOf("gast|") === 0) { return false; }
    if (window.top !== window && window.top.FS_HUELLE === undefined) { /* in fremdem Rahmen: normal */ }
    var u = new URL(e.destination.url);
    if (u.origin !== location.origin || AUSNAHMEN.test(u.pathname) || /\.(ics|zip|json|jpe?g|png|webp|mp3|pdf|csv)$/i.test(u.pathname)) { return false; }
    if (!document.querySelector('meta[name="seiten-basis"]') || !document.querySelector("main")) { return false; }
    // Sicherheitsventil: neuer Tag, 6 Stunden oder 300 Wechsel -> einmal richtig neu laden
    if (new Date().toDateString() !== ladeTag || Date.now() - ladeZeit > 12 * 3600 * 1000 || wechsel >= 300) { return false; }
    return true;
  }
  if (hatNav) {
    navigation.addEventListener("navigate", function (e) {
      if (!abfangen(e)) { return; }
      var ziel = e.destination.url, art = e.navigationType;
      e.intercept({
        scroll: "manual", focusReset: "manual",
        handler: function () {
          return laden(ziel, art).catch(function (fehler) {   // 25.11.2026: Abbruch (8-s-Grenze/neue Seite) ist kein Fehler – nur still neu laden
            if (!fehler || fehler.name !== "AbortError") { console.error("Seitenwechsel:", fehler); }
            voll(ziel); });
        }
      });
    });
  }

  // ---------- 4) Live-Kanal: sobald irgendwo etwas Sichtbares gespeichert wird, nur den Inhalt auffrischen
  var letzterTausch = Date.now(), letzteBedienung = 0, wartet = null;
  ["pointerdown", "keydown", "wheel", "touchstart", "input"].forEach(function (t) {
    oAdd.call(window, t, function () { letzteBedienung = Date.now(); }, { passive: true, capture: true });
  });
  function beschaeftigt() {   // nicht mitten in der Bedienung austauschen
    var a = document.activeElement;
    return !!document.querySelector("dialog[open]") || (a && /^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName)) ||
           Date.now() - letzteBedienung < 8000 || !!document.querySelector("#tastatur.offen") ||
           document.documentElement.classList.contains("wm-offen") ||
           document.documentElement.classList.contains("schoner-an") ||   // Schoner läuft: erst danach auffrischen
           !!window.FS_HUELLE ||   // 24.11.2026: Seite ist Musik-Hülle (Kalender läuft im Rahmen darüber) – nie austauschen
           !!document.querySelector("#anmeldeSchicht, .anmelde-tasten, .muster-feld") ||   // Anmeldung/Muster offen
           Array.prototype.some.call(document.querySelectorAll(".planen-fenster"), function (f) { return !f.hidden; });
  }
  function auffrischen() {
    wartet = null;
    if (beschaeftigt()) { wartet = oST.call(window, auffrischen, 3000); return; }
    if (Date.now() - letzterTausch < 2500) { return; }   // gerade frisch geladen
    laden(location.href, "reload").catch(function (f) { if (!f || f.name !== "AbortError") { console.error("Auffrischen:", f); } });
  }
  if (hatNav && window.EventSource && document.querySelector('meta[name="seiten-basis"]')) {
    var quelle = new EventSource("/live");
    quelle.addEventListener("geaendert", function () {
      if (!wartet) { wartet = oST.call(window, auffrischen, 600); }   // kurz sammeln (oft kommen mehrere Änderungen)
    });
  }

  // ---------- 5) Neuladen versteckt hinter dem Bildschirmschoner (Wunsch 19.11.: „so, dass man es nicht sieht, 3–4× am Tag“)
  var schonerSeit = 0;
  oSI.call(window, function () {
    var an = document.documentElement.classList.contains("schoner-an");
    if (!an || window.FS_HUELLE) { schonerSeit = 0; return; }   // 24.11.: Musik-Hülle lädt nie neu
    // 30.11.2026 (Papa: „Bowling kann man nicht spielen“): nie mitten im Spiel (oder bei „Wer spielt?“) neu laden –
    // das hat das laufende Spiel weggeworfen. Erst wenn das Spiel vorbei ist, zählt die Schoner-Zeit neu.
    if (window.__spielLaeuft) { schonerSeit = 0; return; }
    if (!schonerSeit) { schonerSeit = Date.now(); return; }
    if (Date.now() - schonerSeit < 15000) { return; }   // erst, wenn der Schoner schon eine Weile läuft
    var faellig = neuLadenFaellig || Date.now() - ladeZeit > 6 * 3600 * 1000 || new Date().toDateString() !== ladeTag;
    if (!faellig || !document.getElementById("schoner")) { return; }
    try { sessionStorage.setItem("schonerDirekt", "1"); } catch (e) { /* egal */ }   // neue Seite zeigt sofort wieder den Schoner
    VOLL = true;
    location.replace(location.pathname === "/" ? "/woche" : location.pathname);
  }, 20000);

  // 24.11.2026 (Musik läuft beim Abmelden weiter): Seite ruhen lassen – ihre Zeitgeber/Ereignisse/Beobachter tun nichts mehr
  // (wie beim Verlassen), die Seite bleibt aber stehen. alsGrund(fn): fn läuft im Namen des Grundgerüsts (wird nie weggeräumt).
  function seiteRuhen() {
    gen += 1;
    intervalle.forEach(function (id) { oCI.call(window, id); }); intervalle = [];
    beobachter.forEach(function (o) { try { o.disconnect(); } catch (e) { /* egal */ } }); beobachter = [];
  }
  function alsGrund(fn) { var vor = aktiv; aktiv = 0; try { return fn(); } finally { aktiv = vor; } }
  window.SW = { voll: voll, seiteRuhen: seiteRuhen, alsGrund: alsGrund, _aktiv: function () { return aktiv; }, _faellig: function () { neuLadenFaellig = true; }, seiteBeginn: seiteBeginn, seiteEnde: seiteEnde, aktiv: !!hatNav, neuLaden: function () { return laden(location.href, "reload"); }, auffrischen: auffrischen,
                stand: function () { return { gen: gen, wechsel: wechsel, intervalle: intervalle.length, beobachter: beobachter.length }; } };
})();

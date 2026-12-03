(function () {
  "use strict";
  var H = 44;
  var MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August",
                "September", "Oktober", "November", "Dezember"];
  var WT = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"];

  function zwei(n) { return (n < 10 ? "0" : "") + n; }
  function isoVon(d) { return d.getFullYear() + "-" + zwei(d.getMonth() + 1) + "-" + zwei(d.getDate()); }
  function el(tag, klasse, text) {
    var e = document.createElement(tag);
    if (klasse) { e.className = klasse; }
    if (text !== undefined) { e.textContent = text; }
    if (tag === "button") { e.type = "button"; }
    return e;
  }
  function melden(inp) { inp.dispatchEvent(new Event("change", {bubbles: true})); }

  var stil = el("style");
  stil.textContent = [
    "button.wa-knopf{background:#fff!important;color:#222!important;border:1px solid #ccd!important;text-align:left;font-weight:normal!important;}",
    "button.wa-knopf.wa-leer{color:#888!important}",
    "button.wa-knopf.wa-fehler{border-color:#d9534f!important;box-shadow:0 0 0 2px #f5c6c4}",
    ".wa-hg{position:fixed;inset:0;background:rgba(0,0,0,.4);z-index:10100;display:flex;align-items:flex-end;justify-content:center}",
    ".wa-blatt{background:#f7f7f9;width:100%;max-width:440px;border-radius:16px 16px 0 0;padding-bottom:16px;box-shadow:0 -6px 24px rgba(0,0,0,.25);animation:waHoch .2s ease-out}",
    "@media (min-width:700px){.wa-hg{align-items:center}.wa-blatt{border-radius:16px}}",
    "@keyframes waHoch{from{transform:translateY(40px);opacity:0}to{transform:none;opacity:1}}",
    ".wa-kopf{display:flex;justify-content:space-between;align-items:center;padding:4px 8px;border-bottom:1px solid #e3e3e8;background:#fff;border-radius:16px 16px 0 0}",
    ".wa-kopf span{font-weight:bold}",
    "button.wa-text{background:none!important;color:#007aff!important;width:auto!important;margin:0!important;padding:12px!important;font-size:1.05rem;font-weight:normal}",
    "button.wa-fett{font-weight:bold!important}",
    ".wa-raeder{position:relative;display:flex;justify-content:center;align-items:center;gap:4px;padding:12px 0}",
    ".wa-raeder::before{content:'';position:absolute;left:24px;right:24px;top:50%;height:44px;margin-top:-22px;background:#e6e6eb;border-radius:10px}",
    ".wa-rad{position:relative;height:220px;width:80px;overflow-y:scroll;scroll-snap-type:y mandatory;scrollbar-width:none;-webkit-mask-image:linear-gradient(transparent,#000 35%,#000 65%,transparent);mask-image:linear-gradient(transparent,#000 35%,#000 65%,transparent)}",
    ".wa-rad::-webkit-scrollbar{display:none}",
    ".wa-rad div{height:44px;line-height:44px;text-align:center;font-size:1.5rem;scroll-snap-align:center;color:#999;cursor:pointer;user-select:none}",
    ".wa-rad div.wa-mitte{color:#000;font-weight:bold}",
    ".wa-rad .wa-luft{height:88px;scroll-snap-align:none;cursor:default}",
    ".wa-doppel{position:relative;font-size:1.5rem;font-weight:bold}",
    ".wa-einheit{position:relative;font-size:1.1rem;color:#555;margin-left:6px}",
    ".wa-nav{display:flex;align-items:center;gap:6px;padding:10px 12px}",
    ".wa-nav select{flex:1;margin:0;padding:8px}",
    ".wa-nav button{width:44px!important;margin:0!important;padding:8px!important;background:#e6e6eb!important;color:#007aff!important;font-size:1.3rem}",
    ".wa-gitter{display:grid;grid-template-columns:repeat(7,1fr);gap:4px;padding:0 12px}",
    ".wa-wt{text-align:center;font-size:.8rem;color:#888;padding:4px 0}",
    ".wa-gitter button{margin:0!important;padding:0!important;height:44px;border-radius:50%!important;background:none!important;color:#222!important;font-weight:normal;font-size:1.05rem}",
    ".wa-gitter button.wa-we{color:#d9534f!important}",
    ".wa-gitter button.wa-heute{color:#007aff!important;font-weight:bold}",
    ".wa-gitter button.wa-gew{background:#007aff!important;color:#fff!important;font-weight:bold}",
    ".wa-gitter button:disabled{color:#ccc!important;cursor:default}",
    ".wa-fuss{display:flex;gap:8px;padding:12px 12px 0}",
    ".wa-fuss button{flex:1;margin:0!important;background:#e6e6eb!important;color:#007aff!important}",
    ".wa-fuss button:disabled{color:#bbb!important}"
  ].join("\n");
  document.head.appendChild(stil);

  function anzeige(inp) {
    var v = inp.value;
    if (inp.dataset.waArt === "time") { return v ? "🕒 " + v + " Uhr" : "🕒 Keine Uhrzeit"; }
    if (!v) { return "📅 Kein Datum"; }
    var d = new Date(v + "T12:00:00");
    return "📅 " + WT[(d.getDay() + 6) % 7] + ", " + v.slice(8, 10) + "." + v.slice(5, 7) + "." + v.slice(0, 4);
  }

  function blatt(titel) {
    var hg = el("div", "wa-hg");
    var b = el("div", "wa-blatt");
    var kopf = el("div", "wa-kopf");
    var abbr = el("button", "wa-text", "Abbrechen");
    var ok = el("button", "wa-text wa-fett", "Fertig");
    kopf.appendChild(abbr);
    kopf.appendChild(el("span", "", titel));
    kopf.appendChild(ok);
    b.appendChild(kopf);
    hg.appendChild(b);
    // test003: ist gerade ein Fenster (dialog) offen, das Blatt dort einhängen – sonst läge es dahinter
    var offen = document.querySelectorAll("dialog[open]");
    (offen.length ? offen[offen.length - 1] : document.body).appendChild(hg);
    function taste(e) { if (e.key === "Escape") { zu(); } }
    function zu() { document.removeEventListener("keydown", taste); hg.remove(); }
    document.addEventListener("keydown", taste);
    hg.addEventListener("click", function (e) { if (e.target === hg) { zu(); } });
    abbr.addEventListener("click", zu);
    return {blatt: b, ok: ok, zu: zu};
  }

  function rad(werte, start) {
    var s = el("div", "wa-rad");
    s.appendChild(el("div", "wa-luft"));
    var zeilen = werte.map(function (w, i) {
      var z = el("div", "", w);
      z.addEventListener("click", function () { s.scrollTo({top: i * H, behavior: "smooth"}); });
      s.appendChild(z);
      return z;
    });
    s.appendChild(el("div", "wa-luft"));
    function index() { return Math.max(0, Math.min(werte.length - 1, Math.round(s.scrollTop / H))); }
    var aus = function () { return false; };  // Schritt 65: zunächst ist nichts ausgegraut
    function markieren() {
      var i = index();
      zeilen.forEach(function (z, k) {
        z.classList.toggle("wa-mitte", k === i);   // Wert in der Mitte hervorheben
        z.classList.toggle("wa-aus", aus(k));      // Schritt 65: vergangene Werte ausgrauen
      });
    }
    s.addEventListener("scroll", markieren, {passive: true});
    schwungAn(s, "y");  // Schritt 77
    return {el: s, index: index,
            start: function () { s.scrollTop = start * H; markieren(); },
            // Schritt 65: legt fest, welche Werte ausgegraut werden
            setAus: function (f) { aus = f; markieren(); }};
  }

  function liste(n) { var a = []; for (var i = 0; i < n; i++) { a.push(zwei(i)); } return a; }

  function zeitWaehler(inp) {
    var v = inp.value;
    var h = v ? parseInt(v.slice(0, 2), 10) : new Date().getHours();
    var m = v ? parseInt(v.slice(3, 5), 10) : 0;
    var b = blatt("Uhrzeit");
    var r = el("div", "wa-raeder");
    var std = rad(liste(24), h);
    var mn = rad(liste(60), m);
    r.appendChild(std.el);
    r.appendChild(el("div", "wa-doppel", ":"));
    r.appendChild(mn.el);
    r.appendChild(el("div", "wa-einheit", "Uhr"));
    b.blatt.appendChild(r);
    if (inp.dataset.waLeer === "1") {
      var f = el("div", "wa-fuss");
      var leer = el("button", "", "Keine Uhrzeit");
      leer.addEventListener("click", function () { inp.value = ""; melden(inp); b.zu(); });
      f.appendChild(leer);
      b.blatt.appendChild(f);
    }
    requestAnimationFrame(function () { std.start(); mn.start(); });
    // Schritt 65: Ist heute gewählt, vergangene Stunden/Minuten ausgrauen
    var grenze = heuteGrenze(inp);
    if (grenze) {
      std.setAus(function (k) { return k * 60 + 59 <= grenze.jetzt; });  // ganze Stunde vorbei
      var minutenAus = function () {
        mn.setAus(function (k) { return std.index() * 60 + k <= grenze.jetzt; });
      };
      minutenAus();
      std.el.addEventListener("scroll", minutenAus, {passive: true});   // bei Stundenwechsel neu prüfen
    }
    b.ok.addEventListener("click", function () {
      var t = std.index() * 60 + mn.index();          // gewählte Zeit in Minuten
      if (grenze && t <= grenze.jetzt) { t = grenze.ziel; }  // vergangen: nächste Viertelstunde
      var neu = zeitText(t);
      inp.value = neu;
      melden(inp);
      // "Bis" mitziehen, wenn es sonst vor oder gleich "Von" läge
      if (inp.name === "von" && inp.form) {
        var bis = inp.form.querySelector('input[name="bis"]');
        if (bis && (!bis.value || bis.value <= neu)) {
          bis.value = zeitText(Math.min(t + 60, 23 * 60 + 59));
          melden(bis);
        }
      }
      b.zu();
    });
  }

  function datumWaehler(inp) {
    var heute = new Date();
    var hIso = isoVon(heute);
    var gewaehlt = inp.value;
    var min = "";
    if (inp.name === "wdh_bis" && inp.form) {
      var dat = inp.form.querySelector('input[name="datum"]');
      if (dat && dat.value) { min = dat.value; }
    }
    var alt = inp.dataset.alt || "";
    if (inp.dataset.abHeute === "1") { min = hIso; }
    var basis = gewaehlt || (min > hIso ? min : hIso);
    var jahr = parseInt(basis.slice(0, 4), 10);
    var monat = parseInt(basis.slice(5, 7), 10) - 1;
    var b = blatt("Datum");
    b.ok.style.visibility = "hidden";
    var nav = el("div", "wa-nav");
    var zur = el("button", "", "‹");
    var vor = el("button", "", "›");
    var mSel = el("select");
    MONATE.forEach(function (n, i) { var o = el("option", "", n); o.value = String(i); mSel.appendChild(o); });
    var jSel = el("select");
    for (var j = Math.max(heute.getFullYear() + 10, jahr); j >= Math.min(1920, jahr); j--) {
      var o = el("option", "", String(j));
      o.value = String(j);
      jSel.appendChild(o);
    }
    nav.appendChild(zur);
    nav.appendChild(mSel);
    nav.appendChild(jSel);
    nav.appendChild(vor);
    var gitter = el("div", "wa-gitter");
    b.blatt.appendChild(nav);
    b.blatt.appendChild(gitter);
    function waehlen(w) { inp.value = w; melden(inp); b.zu(); }
    function zeichnen() {
      if (!jSel.querySelector('option[value="' + jahr + '"]')) {
        var o = el("option", "", String(jahr));
        o.value = String(jahr);
        jSel.appendChild(o);
      }
      mSel.value = String(monat);
      jSel.value = String(jahr);
      gitter.textContent = "";
      WT.forEach(function (n) { gitter.appendChild(el("div", "wa-wt", n)); });
      var erster = (new Date(jahr, monat, 1).getDay() + 6) % 7;
      var anzahl = new Date(jahr, monat + 1, 0).getDate();
      for (var i = 0; i < erster; i++) { gitter.appendChild(el("div")); }
      for (var d = 1; d <= anzahl; d++) {
        (function (d) {
          var iso = jahr + "-" + zwei(monat + 1) + "-" + zwei(d);
          var k = el("button", "", String(d));
          if ((erster + d - 1) % 7 >= 5) { k.classList.add("wa-we"); }
          if (iso === hIso) { k.classList.add("wa-heute"); }
          if (iso === gewaehlt) { k.classList.add("wa-gew"); }
          if (min && iso < min && iso !== alt) { k.disabled = true; }
          k.addEventListener("click", function () { waehlen(iso); });
          gitter.appendChild(k);
        })(d);
      }
    }
    function blaettern(n) {
      monat += n;
      if (monat < 0) { monat = 11; jahr -= 1; }
      if (monat > 11) { monat = 0; jahr += 1; }
      zeichnen();
    }
    zur.addEventListener("click", function () { blaettern(-1); });
    vor.addEventListener("click", function () { blaettern(1); });
    mSel.addEventListener("change", function () { monat = parseInt(mSel.value, 10); zeichnen(); });
    jSel.addEventListener("change", function () { jahr = parseInt(jSel.value, 10); zeichnen(); });
    var f = el("div", "wa-fuss");
    var hb = el("button", "", "Heute");
    if (min && hIso < min) { hb.disabled = true; }
    hb.addEventListener("click", function () { waehlen(hIso); });
    f.appendChild(hb);
    if (inp.dataset.waLeer === "1") {
      var lb = el("button", "", "Kein Datum");
      lb.addEventListener("click", function () { waehlen(""); });
      f.appendChild(lb);
    }
    b.blatt.appendChild(f);
    zeichnen();
  }

  function umbauen(inp) {
    var art = inp.type;
    var wert = inp.value;
    var pflicht = inp.required;
    inp.required = false;
    inp.type = "hidden";
    inp.value = wert;
    inp.dataset.waArt = art;
    inp.dataset.orig = wert;
    inp.dataset.waLeer = (!pflicht && inp.name !== "von" && inp.name !== "bis") ? "1" : "0";
    var k = el("button", "wa-knopf");
    function auffrischen() {
      k.textContent = anzeige(inp);
      k.classList.toggle("wa-leer", !inp.value);
      if (inp.value) { k.classList.remove("wa-fehler"); }
    }
    auffrischen();
    inp.addEventListener("change", auffrischen);
    k.addEventListener("click", function () {
      if (art === "time") { zeitWaehler(inp); } else { datumWaehler(inp); }
    });
    inp.parentNode.insertBefore(k, inp.nextSibling);
    if (pflicht && inp.form) {
      inp.form.addEventListener("submit", function (e) {
        if (!inp.value) { e.preventDefault(); k.classList.add("wa-fehler"); k.click(); }
      });
    }
  }

  function erinnerungenPruefen(form) {
    var dat = form.querySelector('input[name="datum"]');
    var von = form.querySelector('input[name="von"]');
    var gt = form.querySelector('input[name="ganztaegig"]');
    var wdh = form.querySelector('select[name="wiederholung"]');
    var serie = (wdh && wdh.value) || form.querySelectorAll('input[name="wochentage"]:checked').length > 0;
    var unveraendert = dat && dat.dataset.alt && dat.value === dat.dataset.orig &&
      (!von || von.value === von.dataset.orig);
    var start = null;
    if (dat && dat.value && !serie && !unveraendert) {
      var zeit = (gt && gt.checked) ? "08:00" : ((von && von.value) || "00:00");
      start = new Date(dat.value + "T" + zeit + ":00");
    }
    var jetzt = Date.now();
    form.querySelectorAll('select[name="erinnerung1"], select[name="erinnerung2"]').forEach(function (s) {
      Array.prototype.forEach.call(s.options, function (o) {
        if (!o.value) { return; }
        var vorbei = start !== null && start.getTime() - parseInt(o.value, 10) * 60000 < jetzt;
        o.disabled = vorbei;
        o.textContent = o.textContent.replace(" (schon vorbei)", "") + (vorbei ? " (schon vorbei)" : "");
        if (vorbei && o.selected) { s.value = ""; }
      });
    });
  }
  function erinnerungenAlle(w) {
    w.querySelectorAll("form").forEach(function (f) {
      if (f.dataset.waErinn || !f.querySelector('select[name="erinnerung1"]')) { return; }
      f.dataset.waErinn = "1";
      erinnerungenPruefen(f);
      f.addEventListener("change", function () { erinnerungenPruefen(f); });
    });
  }

  var EMOJI = [
    ["😀", "Gesichter", "😀 😃 😄 😁 😆 😅 🤣 😂 🙂 🙃 😉 😊 😇 🥰 😍 🤩 😘 😋 😛 😜 🤪 😝 🤑 🤗 🤭 🤫 🤔 🤐 🤨 😐 😑 😶 😏 😒 🙄 😬 😌 😔 😪 🤤 😴 😷 🤒 🤕 🤢 🤮 🤧 🥵 🥶 🥴 😵 🤯 🤠 🥳 😎 🤓 🧐 😕 😟 🙁 😮 😯 😲 😳 🥺 😦 😧 😨 😰 😥 😢 😭 😱 😖 😣 😞 😓 😩 😫 🥱 😤 😡 😠 🤬 😈 👿 💀 👻 👽 🤖 💩 😺 😸 😹 😻 😼 😽 🙀 😿 😾"],
    ["👪", "Menschen", "👶 🧒 👦 👧 🧑 👱 👨 🧔 👩 🧓 👴 👵 👨‍🦰 👩‍🦰 👨‍🦱 👩‍🦱 👨‍🦳 👩‍🦳 👨‍🦲 👩‍🦲 👮 👷 💂 🕵️ 👩‍⚕️ 👨‍⚕️ 👩‍🎓 👨‍🎓 👩‍🏫 👨‍🏫 👩‍🍳 👨‍🍳 👩‍🔧 👨‍🔧 👩‍💻 👨‍💻 👩‍🚒 👨‍🚒 👩‍🚀 👨‍🚀 🧙 🧚 🧛 🧜 🧝 🦸 🦹 🤴 👸 🎅 🤶 🤰 🙋 🙆 🙅 💁 🙇 🤷 💃 🕺 👫 👭 👬 💑 💏 👪 👨‍👩‍👦 👨‍👩‍👧 👨‍👩‍👧‍👦 👨‍👩‍👦‍👦 👨‍👩‍👧‍👧 👋 👍 👎 👏 🙌 🙏 💪 ✌️ 🤞 🤝 💯"],
    ["🐶", "Tiere", "🐶 🐱 🐭 🐹 🐰 🦊 🐻 🐼 🐨 🐯 🦁 🐮 🐷 🐸 🐵 🙈 🙉 🙊 🐔 🐧 🐦 🐤 🦆 🦅 🦉 🦇 🐺 🐗 🐴 🦄 🐝 🐛 🦋 🐌 🐞 🐜 🐢 🐍 🦎 🦖 🦕 🐙 🦑 🦀 🐡 🐠 🐟 🐬 🐳 🐋 🦈 🐊 🐅 🐆 🦓 🦍 🐘 🦛 🦏 🐪 🦒 🦘 🐃 🐂 🐄 🐎 🐖 🐏 🐑 🐐 🦌 🐕 🐩 🐈 🐓 🦃 🦚 🦜 🦢 🐇 🦝 🦔 🐾"],
    ["🌸", "Natur & Wetter", "🌸 🌺 🌻 🌼 🌷 🌹 🥀 💐 🌱 🌿 ☘️ 🍀 🍁 🍂 🍃 🌲 🌳 🌴 🌵 🌾 🍄 🌰 🌍 🌙 ⭐ 🌟 ✨ ⚡ 🔥 🌈 ☀️ 🌤️ ⛅ 🌧️ ⛈️ 🌩️ ❄️ ☃️ ⛄ 🌊 💧 ☔ 🌪️ 🌫️ 🏔️ ⛰️ 🌋 🏝️ 🏖️ 🏜️ 🌅 🌄 🌌"],
    ["🍕", "Essen & Trinken", "🍏 🍎 🍐 🍊 🍋 🍌 🍉 🍇 🍓 🫐 🍒 🍑 🥭 🍍 🥥 🥝 🍅 🥑 🥦 🥕 🌽 🌶️ 🥒 🥔 🍠 🥐 🥖 🥨 🧀 🥚 🍳 🥞 🧇 🥓 🍗 🍖 🌭 🍔 🍟 🍕 🥪 🌮 🌯 🥗 🍝 🍜 🍲 🍛 🍣 🍱 🥟 🍤 🍦 🍧 🍨 🍩 🍪 🎂 🍰 🧁 🥧 🍫 🍬 🍭 🍮 🍯 🍼 🥛 ☕ 🍵 🧃 🥤 🍺 🍻 🥂 🍷 🍸 🍹 🍾"],
    ["⚽", "Sport & Freizeit", "⚽ 🏀 🏈 ⚾ 🎾 🏐 🏉 🎱 🏓 🏸 🏒 🏑 🥍 🏏 ⛳ 🏹 🎣 🥊 🥋 ⛸️ 🎿 🛷 🏂 🏋️ 🤸 ⛹️ 🤾 🏊 🚴 🚵 🧗 🏇 🧘 🏄 🤽 🚣 🏆 🥇 🥈 🥉 🏅 🎖️ 🎫 🎟️ 🎪 🤹 🎭 🎨 🎬 🎤 🎧 🎼 🎹 🥁 🎷 🎺 🎸 🎻 🎲 ♟️ 🎯 🎳 🎮 🕹️ 🧩 🧸 🪁 🎠 🎡 🎢"],
    ["🚗", "Reisen & Orte", "🚗 🚕 🚙 🚌 🚎 🏎️ 🚓 🚑 🚒 🚐 🚚 🚛 🚜 🛵 🏍️ 🚲 🛴 🛹 🚨 🚃 🚆 🚄 🚅 🚂 🚇 🚊 ✈️ 🛫 🛬 🚁 🚀 🛸 ⛵ 🚤 🛳️ ⛴️ 🚢 ⚓ 🗺️ 🧭 🏕️ ⛺ 🏠 🏡 🏘️ 🏢 🏬 🏥 🏦 🏨 🏫 🏰 🏯 🗼 🗽 ⛪ 🕌 🛕 🕍 ⛩️ 🌉 🗻 🏟️ 🧳 🛂"],
    ["🎉", "Feiern", "🎉 🎊 🎈 🎁 🎀 🎂 🍰 🧁 🥳 🎆 🎇 🧨 ✨ 🎃 🎄 🎅 🤶 🌟 ⭐ 🕯️ 🎍 🎎 🎏 🎐 🎑 🧧 🪔 🐣 🐰 🥚 💒 💍 💐 👰 🤵 🎓 🎒 👶 🍼 🏆 🥂 🍾 💝 💘 🌹"],
    ["📚", "Dinge", "📱 💻 🖥️ ⌨️ 🖨️ 📷 📹 📺 📻 ⏰ ⏳ ⌛ 📅 📆 🗓️ 📌 📍 📎 ✂️ 📝 ✏️ 🖊️ 🖍️ 📚 📖 📒 📓 📕 📗 📘 📙 🔖 🏷️ 💰 💶 💳 🧾 ✉️ 📧 📦 📮 🗑️ 🔑 🗝️ 🔨 🪛 🔧 🧰 🧲 💡 🔦 🧹 🧺 🧻 🧼 🧽 🛁 🚿 🛏️ 🛋️ 🪑 🚪 🪴 💊 💉 🩺 🩹 🦷 👓 🕶️ 👕 👖 👗 👟 👠 🧢 🎩 👑 💄 💎 🔔 🎵"],
    ["❤️", "Symbole", "❤️ 🧡 💛 💚 💙 💜 🤎 🖤 🤍 💔 ❣️ 💕 💞 💓 💗 💖 💘 💝 ✅ ☑️ ✔️ ❌ ❎ ➕ ➖ ❓ ❗ ‼️ ⚠️ 🚫 ⛔ 🔴 🟠 🟡 🟢 🔵 🟣 🟤 ⚫ ⚪ 🟥 🟧 🟨 🟩 🟦 🟪 🔶 🔷 💠 🔆 ♻️ ⚜️ 🔱 ☮️ ☯️ ✝️ ☪️ 🕉️ ✡️ ♈ ♉ ♊ ♋ ♌ ♍ ♎ ♏ ♐ ♑ ♒ ♓ 🔢 💤 💬 💭 🆗 🆕 🆒 🆓 🔝 🔁 🔂 ▶️ ⏸️ ⏹️"]
  ];

  var stil2 = el("style");
  stil2.textContent = [
    ".wa-tabs{display:flex;gap:4px;overflow-x:auto;padding:8px 10px;border-bottom:1px solid #e3e3e8;background:#fff}",
    ".wa-tabs button{width:auto!important;margin:0!important;padding:6px 10px!important;font-size:1.4rem;background:none!important;border-radius:10px!important;flex:0 0 auto}",
    ".wa-tabs button.wa-an{background:#e6e6eb!important}",
    ".wa-titel{padding:8px 12px 0;font-weight:bold;color:#555}",
    ".wa-emojis{display:grid;grid-template-columns:repeat(auto-fill,minmax(48px,1fr));gap:2px;padding:6px 10px;height:300px;overflow-y:auto;align-content:start}",
    ".wa-emojis button{margin:0!important;padding:0!important;height:48px;font-size:1.8rem;background:none!important;border-radius:10px!important;width:100%}",
    ".wa-emojis button:hover{background:#e6e6eb!important}",
    ".wa-eigen{display:flex;gap:8px;padding:8px 12px 0}",
    ".wa-suche{display:block;width:calc(100% - 20px)!important;margin:8px 10px 0!important;font-size:1.05rem}",
    ".wa-eigen input{flex:1;margin:0}",
    ".wa-eigen button{width:auto!important;margin:0!important}",
    "label:has(> input[type=checkbox]){display:flex;align-items:flex-start;gap:8px;margin:8px 0}",
    "label:has(> input[type=checkbox]) > input{margin-top:3px}"
  ].join("\n");
  document.head.appendChild(stil2);

  function zuletzt() {
    try { return JSON.parse(localStorage.getItem("emoji_zuletzt") || "[]"); } catch (e) { return []; }
  }
  function merkeEmoji(x) {
    var l = zuletzt().filter(function (y) { return y !== x; });
    l.unshift(x);
    try { localStorage.setItem("emoji_zuletzt", JSON.stringify(l.slice(0, 24))); } catch (e) {}
  }

  // 30.11.2026 (Papa: „mehr Emojis wie beim iPhone zum Auswählen“): alle ~1.900 Emojis (static/emoji_daten.js, erzeugt von
  // werkzeuge/emoji_liste_bauen.py) mit deutscher Suche – erst beim ersten Öffnen geladen; klappt das nicht: alte Liste
  var datenStatus = 0;   // 0 nie geladen, 1 lädt, 2 fertig (oder fehlgeschlagen)
  function emojiDaten(weiter) {
    if (window.EMOJI_DATEN || datenStatus === 2) { weiter(); return; }
    var sc = document.createElement("script"); sc.src = "/static/emoji_daten.js?v=1";
    var fertig = function () { datenStatus = 2; weiter(); };
    sc.onload = fertig; sc.onerror = fertig; datenStatus = 1; document.head.appendChild(sc);
  }
  function einfach(t) {   // Gate 1: ä/ae → a, ö/oe → o, ü/ue → u, ß → ss (auf beiden Seiten gleich)
    return (t || "").toLowerCase().normalize("NFKD").replace(/[\u0300-\u036f]/g, "").replace(/ß/g, "ss")
      .replace(/ae/g, "a").replace(/oe/g, "o").replace(/ue/g, "u");
  }
  function emojiWaehler(inp) {
    if (datenStatus === 1) { return; }   // lädt gerade (Doppeltipp)
    if (!window.EMOJI_DATEN && datenStatus === 0) { emojiDaten(function () { emojiWaehler(inp); }); return; }
    var D = window.EMOJI_DATEN;
    var b = blatt("Emoji");
    b.ok.style.visibility = "hidden";
    var tabs = el("div", "wa-tabs");
    var titel = el("div", "wa-titel");
    var raster = el("div", "wa-emojis kein-anim");   // kein-anim: sonst würden hunderte bewegte Emoji-Bilder geladen
    schwungAn(raster, "y");  // Schritt 77
    var such = el("input", "wa-suche");
    such.type = "search"; such.placeholder = "🔍 Suchen – z. B. Hund, Kuchen, Herz, Flagge";
    if (D) { b.blatt.appendChild(such); }
    b.blatt.appendChild(tabs);
    b.blatt.appendChild(titel);
    b.blatt.appendChild(raster);
    var gruppen = (D && D.gruppen ? D.gruppen : EMOJI).slice();
    var z = zuletzt();
    if (z.length) { gruppen.unshift(["🕘", "Zuletzt benutzt", z.join(" ")]); }
    function waehlen(x) {
      inp.value = x;
      if (x) { merkeEmoji(x); }
      melden(inp);
      b.zu();
    }
    function fuellen(liste) {   // Gate 1: in einem Schritt (ein Fragment) und EIN Klick-Empfänger am Raster
      var teil = document.createDocumentFragment();
      liste.forEach(function (x) {
        if (!x) { return; }
        var k = el("button", "", x); k.type = "button"; k.dataset.e = x;
        if (D && D.suche[x]) { k.title = D.suche[x].split(" ").slice(0, 3).join(" "); }
        teil.appendChild(k);
      });
      raster.textContent = ""; raster.appendChild(teil);
      raster.scrollTop = 0;
    }
    raster.addEventListener("click", function (ev) { var k = ev.target.closest("button[data-e]"); if (k) { waehlen(k.dataset.e); } });
    var aktuell = 0, suchUhr = null, NAMEN = {};
    if (D) { Object.keys(D.suche).forEach(function (x) { NAMEN[x] = einfach(D.suche[x]); }); }   // einmal vereinfachen
    such.addEventListener("input", function () { clearTimeout(suchUhr); suchUhr = setTimeout(suchen, 150); });   // Gate 1: entprellt
    function suchen() {
      var w = einfach(such.value).split(/\s+/).filter(Boolean);
      if (!w.length) { zeigen(aktuell); return; }
      var treffer = [];
      D.gruppen.forEach(function (g) { g[2].split(" ").forEach(function (x) {
        var t = NAMEN[x] || "";
        if (w.every(function (q) { return t.indexOf(q) >= 0; })) { treffer.push(x); }
      }); });
      Array.prototype.forEach.call(tabs.children, function (t) { t.classList.remove("wa-an"); });
      titel.textContent = treffer.length ? "🔍 " + treffer.length + " gefunden" : "🔍 Nichts gefunden – anderes Wort probieren";
      fuellen(treffer.slice(0, 300));
    }
    function zeigen(i) {
      aktuell = i;
      Array.prototype.forEach.call(tabs.children, function (t, k) { t.classList.toggle("wa-an", k === i); });
      var tab = tabs.children[i];  // Schritt 129: gewählte Kategorie sanft in die Mitte rutschen lassen
      if (tab) {
        var tr = tab.getBoundingClientRect(), br = tabs.getBoundingClientRect();
        tabs.scrollTo({ left: tabs.scrollLeft + (tr.left - br.left) - (tabs.clientWidth - tr.width) / 2, behavior: "smooth" });
      }
      titel.textContent = gruppen[i][1];
      fuellen(gruppen[i][2].split(" "));
    }
    gruppen.forEach(function (g, i) {
      var t = el("button", "", g[0]);
      t.title = g[1];
      t.addEventListener("click", function () { such.value = ""; zeigen(i); });
      tabs.appendChild(t);
    });
    var eigen = el("div", "wa-eigen");
    var feld = el("input");
    feld.placeholder = "Oder selbst eintippen …";
    feld.maxLength = 16;
    var ueb = el("button", "", "Übernehmen");
    ueb.addEventListener("click", function () {
      var v = feld.value.trim();
      if (v) { waehlen(v); }
    });
    eigen.appendChild(feld);
    eigen.appendChild(ueb);
    b.blatt.appendChild(eigen);
    var f = el("div", "wa-fuss");
    var kein = el("button", "", "Kein Emoji");
    kein.addEventListener("click", function () { waehlen(""); });
    f.appendChild(kein);
    b.blatt.appendChild(f);
    zeigen(0);
  }

  function emojiAlle(w) { w.querySelectorAll('input[name="emoji"]').forEach(function (inp) {
    if (inp.dataset.waEmoji) { return; }
    inp.dataset.waEmoji = "1";
    var wert = inp.value;
    inp.type = "hidden";
    inp.value = wert;
    var k = el("button", "wa-knopf");
    function auffrischen() {
      k.textContent = "";
      if (inp.value) {
        var gross = el("span", "", inp.value);
        gross.style.fontSize = "1.6rem";
        gross.style.verticalAlign = "middle";
        k.appendChild(gross);
        k.appendChild(document.createTextNode("  Emoji ändern"));
      } else {
        k.appendChild(document.createTextNode("😀 Emoji aussuchen"));
      }
      k.classList.toggle("wa-leer", !inp.value);
    }
    auffrischen();
    inp.addEventListener("change", auffrischen);
    k.addEventListener("click", function () { emojiWaehler(inp); });
    inp.parentNode.insertBefore(k, inp.nextSibling);
  }); }

  // ===== Schritt 65: vergangene Uhrzeiten von heute =====
  var stil3 = el("style");
  stil3.textContent = ".wa-rad div.wa-aus{color:#d0d0d0!important;text-decoration:line-through}";
  document.head.appendChild(stil3);

  // Minuten seit Mitternacht -> "HH:MM"
  function zeitText(t) { return zwei(Math.floor(t / 60)) + ":" + zwei(t % 60); }
  // "HH:MM" -> Minuten seit Mitternacht
  function minuten(text) { return parseInt(text.slice(0, 2), 10) * 60 + parseInt(text.slice(3, 5), 10); }

  // Liefert {jetzt, ziel}, wenn für dieses Uhrzeit-Feld heute als Datum gilt, sonst null.
  // jetzt = aktuelle Minute, ziel = nächste volle Viertelstunde
  function heuteGrenze(inp) {
    if (!inp.form || (inp.name !== "von" && inp.name !== "bis")) { return null; }
    var dat = inp.form.querySelector('input[name="datum"]');
    var gt = inp.form.querySelector('input[name="ganztaegig"]');
    if (!dat || dat.dataset.abHeute !== "1" || dat.value !== isoVon(new Date()) || (gt && gt.checked)) {
      return null;  // anderer Tag, ganztägig oder kein Termin-Formular
    }
    // Beim Bearbeiten: unveränderter alter Termin bleibt unangetastet
    if (dat.dataset.alt && dat.value === dat.dataset.orig && inp.value === inp.dataset.orig) { return null; }
    var j = new Date();
    var jetzt = j.getHours() * 60 + j.getMinutes();
    return {jetzt: jetzt, ziel: Math.min(Math.ceil((jetzt + 1) / 15) * 15, 23 * 60 + 45)};
  }

  // Wird das Datum auf heute gestellt, rücken vergangene Zeiten automatisch nach vorne
  function zeitenNachruecken(f) {
    var von = f.querySelector('input[name="von"]');
    var bis = f.querySelector('input[name="bis"]');
    if (!von || !von.value) { return; }
    var g = heuteGrenze(von);
    if (!g || minuten(von.value) > g.jetzt) { return; }  // nichts zu tun
    von.value = zeitText(g.ziel);
    melden(von);
    if (bis && (!bis.value || minuten(bis.value) <= g.ziel)) {
      bis.value = zeitText(Math.min(g.ziel + 60, 23 * 60 + 59));
      melden(bis);
    }
  }
  function nachrueckenAlle(w) {
    w.querySelectorAll("form").forEach(function (f) {
      if (f.dataset.waNach || !f.querySelector('input[name="von"]') || !f.querySelector('input[name="datum"]')) { return; }
      f.dataset.waNach = "1";
      f.addEventListener("change", function () { zeitenNachruecken(f); });
    });
  }

  // ===== Schritt 77: Schwung beim Ziehen mit der Maus =====
  var stil4 = el("style");
  stil4.textContent = "[data-schwung]{cursor:grab}" +
    ".schwung-zieht{scroll-snap-type:none!important;cursor:grabbing!important;user-select:none}";
  document.head.appendChild(stil4);

  // achse: "x" = waagerecht, "y" = senkrecht
  function schwungAn(box, achse) {
    var x = achse === "x";
    var gedrueckt = false, bewegt = false, start = 0, startPos = 0, spur = [], lauf = null;
    function pos() { return x ? box.scrollLeft : box.scrollTop; }
    function setze(v) { if (x) { box.scrollLeft = v; } else { box.scrollTop = v; } }
    function anhalten() { if (lauf) { cancelAnimationFrame(lauf); lauf = null; } }

    // Am Ende sanft auf das nächste Element einrasten (falls die Liste einrastet)
    function einrasten() {
      box.classList.remove("schwung-zieht");
      var kinder = Array.prototype.filter.call(box.children, function (k) {
        var s = getComputedStyle(k).scrollSnapAlign;
        return s && s !== "none";
      });
      if (!kinder.length) { return; }
      var groesse = x ? box.clientWidth : box.clientHeight;
      var mitte = pos() + groesse / 2, beste = null, abstand = 1e9;
      kinder.forEach(function (k) {
        var c = x ? k.offsetLeft + k.offsetWidth / 2 : k.offsetTop + k.offsetHeight / 2;
        if (Math.abs(c - mitte) < abstand) { abstand = Math.abs(c - mitte); beste = c; }
      });
      var ziel = beste - groesse / 2;
      box.scrollTo(x ? {left: ziel, behavior: "smooth"} : {top: ziel, behavior: "smooth"});
    }

    box.addEventListener("pointerdown", function (e) {
      if (e.pointerType !== "mouse" || e.button !== 0) { return; }  // Finger: eingebauter Schwung
      anhalten();
      gedrueckt = true; bewegt = false;
      start = x ? e.clientX : e.clientY;
      startPos = pos();
      spur = [{t: performance.now(), p: start}];
    });
    window.addEventListener("pointermove", function (e) {
      if (!gedrueckt) { return; }
      var jetzt = x ? e.clientX : e.clientY;
      var d = jetzt - start;
      if (!bewegt && Math.abs(d) > 6) { bewegt = true; box.classList.add("schwung-zieht"); }
      if (bewegt) {
        setze(startPos - d);
        spur.push({t: performance.now(), p: jetzt});  // letzte Bewegungen merken
        if (spur.length > 5) { spur.shift(); }
        e.preventDefault();
      }
    });
    window.addEventListener("pointerup", function () {
      if (!gedrueckt) { return; }
      gedrueckt = false;
      if (!bewegt) { return; }
      // Tempo der letzten Bewegung (Pixel pro Millisekunde)
      var a = spur[0], z = spur[spur.length - 1];
      var v = (z.t - a.t) > 0 ? (z.p - a.p) / (z.t - a.t) : 0;
      if (performance.now() - z.t > 80) { v = 0; }  // vor dem Loslassen angehalten
      var tempo = -v * 16;  // Pixel pro Bild (ca. 16 ms)
      function schritt() {
        tempo *= 0.94;  // Reibung bremst langsam ab
        setze(pos() + tempo);
        if (Math.abs(tempo) > 0.5) { lauf = requestAnimationFrame(schritt); }
        else { lauf = null; einrasten(); }
      }
      lauf = requestAnimationFrame(schritt);
    });
    // Nach dem Ziehen keinen Klick auf ein Element auslösen
    box.addEventListener("click", function (e) {
      if (bewegt) { e.stopPropagation(); e.preventDefault(); bewegt = false; }
    }, true);
  }

  // Alle Slider, die im HTML mit data-schwung="x" oder "y" markiert sind
  function schwungAlle(w) {
    w.querySelectorAll("[data-schwung]").forEach(function (box) {
      if (box.dataset.waSchwung) { return; }
      box.dataset.waSchwung = "1";
      schwungAn(box, box.getAttribute("data-schwung"));
    });
  }

  // 29.11.2026 (Fehler „Termin über Planen gespeichert – steht nix im Kalender“): waehler.js steht außerhalb von <main>
  // und lief nur beim vollen Laden. Nach dem Seitenwechsel ohne Neuladen blieben Datum/Uhrzeit die eingebauten
  // Browser-Felder (TT.MM.JJJJ) – unvollständig ausgefüllt schickt der Browser dann still nichts ab.
  // Jetzt: alles einmal für die ganze Seite und nach jedem Seitenwechsel für den neuen Inhalt einrichten.
  // 29.11.2026 (Meldung Papa: „Termin wird immer verschoben – keine Warnung“): Der Haken „Ganztägig“ saß unauffällig unter
  // dem Datum und war schnell mit angetippt. Von/Bis standen trotzdem weiter da, gespeichert wurde aber 00:00–23:59.
  // Jetzt in JEDEM Termin-Formular: Haken an → Von/Bis (Knopf + Beschriftung davor) verschwinden sichtbar, Haken aus → wieder da.
  function ganztagKoppeln(w) {
    w.querySelectorAll("form").forEach(function (f) {
      var gt = f.querySelector('input[type="checkbox"][name="ganztaegig"]');
      if (f.dataset.waGanz || !gt || !f.querySelector('input[name="von"]')) { return; }
      f.dataset.waGanz = "1";
      function setzen() {
        ["von", "bis"].forEach(function (n) {
          var inp = f.querySelector('input[name="' + n + '"]');
          if (!inp) { return; }
          var teile = [inp.nextElementSibling, inp.previousElementSibling];
          teile.forEach(function (t) {
            if (!t) { return; }
            var passt = t.classList.contains("wa-knopf") || (t.tagName === "LABEL" && !t.querySelector("input"));
            if (passt) { t.style.display = gt.checked ? "none" : ""; }
          });
        });
      }
      setzen();
      f.addEventListener("change", setzen);
      f.addEventListener("reset", function () { setTimeout(setzen, 0); });
    });
  }

  function einrichten(w) {
    w.querySelectorAll('input[type="time"], input[type="date"]').forEach(umbauen);
    ganztagKoppeln(w);
    erinnerungenAlle(w);
    emojiAlle(w);
    nachrueckenAlle(w);
    schwungAlle(w);
  }
  einrichten(document);
  document.addEventListener("seitenwechsel", function () {
    var m = document.querySelector("main");
    if (m) { einrichten(m); }
  });
})();

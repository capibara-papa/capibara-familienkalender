// 25.11.2026 (Wunsch Papa): Morgengruß am Wandbildschirm – „Der Erste, der morgens den Moni anmacht, soll toll begrüßt
// werden, mit was Lustigem, Individuellem, mit einem Capybara, das lustig tanzt und Guten Morgen sagt.“
// WANN:   beim ersten Tipp des Tages (5–11 Uhr) – der Server (/morgengruss, bereich_wandbildschirm.py) merkt sich den Tag.
// WAS:    selbst gezeichnetes Capybara (Vektorgrafik) mit Orange auf dem Kopf tanzt vor einem Sonnenaufgang,
//         „Guten Morgen!“, Spruch des Tages, nächster Termin. Antippen schließt, sonst nach 15 s von selbst.
// WO:     nur am Wandbildschirm (localhost), nur im obersten Fenster.
(function () {
  "use strict";
  if (window.__morgengruss || window.top !== window) { return; }
  window.__morgengruss = true;
  var WAND = /^(localhost|127\.0\.0\.1)$/.test(location.hostname);   // automatischer Gruß nur am Wandbildschirm

  var KAPI = '' +
    '<svg class="mg-kapi" viewBox="0 -40 220 280" overflow="visible" aria-hidden="true">' +
    '<ellipse cx="110" cy="228" rx="70" ry="9" fill="rgba(0,0,0,.18)" class="mg-schatten"/>' +
    '<g class="mg-koerper">' +
    // Beine
    '<g class="mg-bein mg-bein-l"><rect x="72" y="178" width="26" height="44" rx="12" fill="#8a5a36"/><ellipse cx="85" cy="222" rx="16" ry="7" fill="#5e3b22"/></g>' +
    '<g class="mg-bein mg-bein-r"><rect x="122" y="178" width="26" height="44" rx="12" fill="#8a5a36"/><ellipse cx="135" cy="222" rx="16" ry="7" fill="#5e3b22"/></g>' +
    // Körper + Bauch
    '<ellipse cx="110" cy="150" rx="72" ry="52" fill="#a8744a"/>' +
    '<ellipse cx="110" cy="164" rx="42" ry="32" fill="#c99868"/>' +
    // Arme
    '<g class="mg-arm mg-arm-l"><rect x="36" y="118" width="22" height="58" rx="11" fill="#94633d"/><ellipse cx="47" cy="174" rx="12" ry="8" fill="#5e3b22"/></g>' +
    '<g class="mg-arm mg-arm-r"><rect x="162" y="118" width="22" height="58" rx="11" fill="#94633d"/><ellipse cx="173" cy="174" rx="12" ry="8" fill="#5e3b22"/></g>' +
    // Kopf – typisch Capybara: breit und kastenförmig, lange flache Schnauze, winzige Ohren, kleine Augen weit oben
    '<g class="mg-kopf">' +
    '<ellipse cx="66" cy="44" rx="8" ry="7" fill="#7d5130"/><ellipse cx="154" cy="44" rx="8" ry="7" fill="#7d5130"/>' +
    '<rect x="50" y="40" width="120" height="84" rx="26" fill="#a8744a"/>' +
    '<rect x="58" y="74" width="104" height="54" rx="24" fill="#93633c"/>' +
    '<rect x="78" y="78" width="64" height="16" rx="8" fill="#3a2314"/>' +
    '<ellipse cx="94" cy="86" rx="3.2" ry="2.4" fill="#1d110a"/><ellipse cx="126" cy="86" rx="3.2" ry="2.4" fill="#1d110a"/>' +
    '<path d="M96 110 Q110 119 124 110" stroke="#3a2314" stroke-width="3.2" fill="none" stroke-linecap="round"/>' +
    '<path d="M110 96 L110 108" stroke="#3a2314" stroke-width="2.6" stroke-linecap="round"/>' +
    '<g class="mg-augen"><ellipse cx="80" cy="60" rx="4.2" ry="5" fill="#24150c"/><ellipse cx="140" cy="60" rx="4.2" ry="5" fill="#24150c"/>' +
    '<circle cx="81.4" cy="58.3" r="1.5" fill="#fff"/><circle cx="141.4" cy="58.3" r="1.5" fill="#fff"/></g>' +
    '<ellipse cx="66" cy="96" rx="8" ry="5" fill="#ff8f8f" opacity=".4"/><ellipse cx="154" cy="96" rx="8" ry="5" fill="#ff8f8f" opacity=".4"/>' +
    // Orange mit Blatt
    '<g class="mg-orange"><circle cx="110" cy="26" r="17" fill="#ff9a1f"/><circle cx="104" cy="20" r="5" fill="#ffc06b" opacity=".8"/>' +
    '<path d="M110 9 q8 -10 18 -4 q-8 8 -18 4z" fill="#4caf50"/><rect x="108.5" y="6" width="3" height="6" rx="1.5" fill="#6b4a2a"/></g>' +
    '</g></g></svg>';

  var CSS = '' +
    '#morgengruss{position:fixed;inset:0;z-index:2147483500;display:flex;flex-direction:column;align-items:center;justify-content:center;' +
    'background:radial-gradient(ellipse at 50% 115%,#ffe08a 0%,#ffb36b 28%,#ff8c8c 52%,#8ec5ff 82%,#5aa0f0 100%);overflow:hidden;' +
    'font-family:"Segoe UI",Arial,sans-serif;color:#3a2314;cursor:pointer;opacity:0;transition:opacity .6s}' +
    '#morgengruss.da{opacity:1}' +
    '#morgengruss .mg-sonne{position:absolute;left:50%;bottom:-22vh;width:60vh;height:60vh;margin-left:-30vh;border-radius:50%;' +
    'background:radial-gradient(circle,#fff6c9 0%,#ffd75e 45%,rgba(255,200,80,0) 70%);animation:mgSonne 6s ease-out forwards}' +
    '#morgengruss .mg-strahlen{position:absolute;left:50%;bottom:8vh;width:150vh;height:150vh;margin:0 0 -75vh -75vh;opacity:.25;' +
    'background:repeating-conic-gradient(rgba(255,255,255,.9) 0 6deg,transparent 6deg 18deg);animation:mgDreh 40s linear infinite;border-radius:50%}' +
    '#morgengruss .mg-blase{position:relative;background:#fff;border-radius:28px;padding:18px 34px;box-shadow:0 10px 30px rgba(0,0,0,.18);' +
    'text-align:center;max-width:min(80vw,900px);animation:mgPlopp .7s cubic-bezier(.2,1.6,.4,1) .4s both;margin-bottom:7vh}' +
    '#morgengruss .mg-blase:after{content:"";position:absolute;left:50%;bottom:-18px;margin-left:-18px;border:18px solid transparent;border-bottom:0;border-top-color:#fff}' +
    '#morgengruss h1{margin:0;font-size:clamp(40px,7vw,96px);line-height:1.05;letter-spacing:.5px}' +
    '#morgengruss .mg-spruch{font-size:clamp(20px,2.4vw,34px);margin-top:8px}' +
    '#morgengruss .mg-info{margin-top:10px;font-size:clamp(15px,1.5vw,22px);opacity:.75}' +
    '#morgengruss .mg-kapi{position:relative;overflow:visible;width:min(44vh,480px);height:auto;filter:drop-shadow(0 8px 14px rgba(80,40,0,.25))}' +
    '#morgengruss .mg-koerper{animation:mgHuepf .5s ease-in-out infinite alternate;transform-origin:110px 228px}' +
    '#morgengruss .mg-kopf{animation:mgKopf 1s ease-in-out infinite;transform-origin:110px 112px}' +
    '#morgengruss .mg-orange{animation:mgOrange .5s ease-in-out infinite alternate;transform-origin:110px 42px}' +
    '#morgengruss .mg-arm-l{animation:mgArmL .5s ease-in-out infinite alternate;transform-origin:47px 124px}' +
    '#morgengruss .mg-arm-r{animation:mgArmR .5s ease-in-out infinite alternate;transform-origin:173px 124px}' +
    '#morgengruss .mg-bein-l{animation:mgBeinL .5s ease-in-out infinite alternate;transform-origin:85px 180px}' +
    '#morgengruss .mg-bein-r{animation:mgBeinR .5s ease-in-out infinite alternate;transform-origin:135px 180px}' +
    '#morgengruss .mg-augen{animation:mgBlinzeln 3.2s infinite;transform-origin:110px 68px}' +
    '#morgengruss .mg-schatten{animation:mgSchatten .5s ease-in-out infinite alternate;transform-origin:110px 228px}' +
    '#morgengruss .mg-note{position:absolute;font-size:clamp(28px,4vw,56px);animation:mgNote 3s ease-out infinite;opacity:0}' +
    '#morgengruss .mg-konfetti{position:absolute;top:-4vh;width:12px;height:18px;border-radius:3px;animation:mgFall linear infinite}' +
    '#morgengruss .mg-zu{position:absolute;bottom:3vh;font-size:16px;opacity:.6}' +
    '@keyframes mgSonne{from{transform:translateY(25vh)}to{transform:none}}' +
    '@keyframes mgDreh{to{transform:rotate(360deg)}}' +
    '@keyframes mgPlopp{from{transform:scale(0) rotate(-8deg)}to{transform:none}}' +
    '@keyframes mgHuepf{from{transform:translateY(0) rotate(-4deg)}to{transform:translateY(-26px) rotate(4deg)}}' +
    '@keyframes mgKopf{0%,100%{transform:rotate(-7deg)}50%{transform:rotate(7deg)}}' +
    '@keyframes mgOrange{from{transform:translateY(0) rotate(-10deg)}to{transform:translateY(-9px) rotate(12deg)}}' +
    '@keyframes mgArmL{from{transform:rotate(25deg)}to{transform:rotate(150deg)}}' +
    '@keyframes mgArmR{from{transform:rotate(-150deg)}to{transform:rotate(-25deg)}}' +
    '@keyframes mgBeinL{from{transform:rotate(-14deg)}to{transform:rotate(8deg)}}' +
    '@keyframes mgBeinR{from{transform:rotate(-8deg)}to{transform:rotate(14deg)}}' +
    '@keyframes mgBlinzeln{0%,92%,100%{transform:scaleY(1)}95%{transform:scaleY(.1)}}' +
    '@keyframes mgSchatten{from{transform:scaleX(1)}to{transform:scaleX(.75)}}' +
    '@keyframes mgNote{0%{opacity:0;transform:translateY(0) rotate(0)}15%{opacity:1}100%{opacity:0;transform:translateY(-30vh) rotate(25deg)}}' +
    '@keyframes mgFall{to{transform:translateY(112vh) rotate(720deg)}}';

  function zeigen(d) {
    if (document.getElementById("morgengruss")) { return; }
    var st = document.createElement("style"); st.textContent = CSS; document.head.appendChild(st);
    var k = document.createElement("div"); k.id = "morgengruss";
    var esc = function (t) { return String(t || "").replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); };
    var noten = "", konfetti = "", farben = ["#ff5d8f", "#ffd23f", "#3ec1d3", "#7bd389", "#a685e2", "#ff8c42"];
    ["♪", "♫", "♬", "♪", "♫"].forEach(function (n, i) {
      noten += '<span class="mg-note" style="left:' + (30 + i * 10) + '%;bottom:' + (28 + (i % 2) * 8) + '%;animation-delay:' + (i * 0.6) + 's">' + n + '</span>';
    });
    for (var i = 0; i < 40; i++) {
      konfetti += '<i class="mg-konfetti" style="left:' + (Math.random() * 100).toFixed(1) + '%;background:' + farben[i % farben.length] +
        ';animation-duration:' + (3 + Math.random() * 4).toFixed(1) + 's;animation-delay:' + (Math.random() * 3).toFixed(1) + 's"></i>';
    }
    k.innerHTML = '<div class="mg-strahlen"></div><div class="mg-sonne"></div>' + konfetti +
      '<div class="mg-blase"><h1>Guten Morgen! ☀️</h1><div class="mg-spruch">' + esc(d.spruch) + '</div>' +
      '<div class="mg-info">' + esc(d.tag) + (d.termin ? ' · Als Nächstes: ' + esc(d.termin) : '') + '</div></div>' +
      KAPI + noten + '<div class="mg-zu">Antippen zum Schließen</div>';
    document.body.appendChild(k);
    requestAnimationFrame(function () { k.classList.add("da"); });
    var weg = function () { k.classList.remove("da"); setTimeout(function () { k.remove(); st.remove(); }, 700); };
    k.addEventListener("click", function (e) { e.stopPropagation(); weg(); });
    setTimeout(weg, 120000);   // 27.11.2026: tanzt, bis jemand es wegtippt (spätestens 2 Minuten)
  }
  window.__morgengrussZeigen = zeigen;   // nur für die Prüfung

  // Vorschau (Knopf auf /wandbildschirm): zeigt den Gruß sofort, ohne den Tag zu „verbrauchen“
  window.morgengrussVorschau = function () {
    fetch("/morgengruss?vorschau=1", { method: "POST", credentials: "same-origin" }).then(function (r) { return r.json(); })
      .then(function (d) { if (d && d.zeigen) { zeigen(d); } }).catch(function () {});
  };
  if (!WAND) { return; }
  // erster Tipp des Tages (5–11 Uhr): beim Server nachfragen – der entscheidet und merkt sich den Tag
  var gefragtAm = "";
  document.addEventListener("pointerdown", function () {
    var j = new Date(), tag = j.toDateString();
    if (j.getHours() < 5 || j.getHours() >= 11 || gefragtAm === tag) { return; }
    gefragtAm = tag;
    fetch("/morgengruss", { method: "POST" }).then(function (r) { return r.json(); })
      .then(function (d) { if (d && d.zeigen) { setTimeout(function () { zeigen(d); }, 9000); } }).catch(function () {});   // 27.11.: Monitor braucht 5–8 s zum Aufwachen
  }, { capture: true, passive: true });
})();

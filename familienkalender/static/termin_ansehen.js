// 24.11.2026 (Durchsicht Punkt 6, Schritt 2): EIN Fenster „Termin ansehen“ für Handy und Wandbildschirm.
// Vorher: Wand zeigeTermin() (mit Fahrzeit, Ort, Link, Quelle, Fluginfo, Bearbeiten/Löschen/Umwandeln) und Handy
// terminZeigen() (nur Titel/Zeit/Person/Notiz). Jetzt beide hier – das Handy bekommt alle Angaben.
// Dialog + Gestaltung: templates/termin_fenster.html. Daten: data-Attribute der angetippten Termin-Zeile
// (id, titel, tag, zeit, person, text, fahrzeit, start, ende, ort, link, quelle, serie, ersteller, bearbeitbar, zlVon).
// AUFRUF: TerminAnsehen.einrichten({ istEltern, ichId, eigeneOk, nachAenderung: function (meldung) {} })
//         onclick="zeigeTermin(this)"
(function () {
  var C = { istEltern: false, ichId: "", eigeneOk: false, nachAenderung: null };
  window.TerminAnsehen = { einrichten: function (o) { for (var k in o) { C[k] = o[k]; } } };
  function fertig(meldung) {
    var p = document.getElementById("popup"); if (p && p.open) { p.close(); }
    if (C.nachAenderung) { C.nachAenderung(meldung); } else { location.reload(); }
  }
  // Löschen: bei Serien fragen (Wand: schönes Fenster aus basis.html), sonst einfache Rückfrage
  function loeschenFragen(titel, serie, tag, weiter) {
    if (window.terminLoeschenFragen) { return window.terminLoeschenFragen(titel, serie, tag, weiter); }
    if (confirm("Termin „" + titel + "“ löschen?" + (serie ? "\n(Bei Wiederholungen die ganze Reihe.)" : ""))) { weiter(null); }
  }
  // Schritt 72: Fenster mit allen Angaben eines Termins
  function zeigeTermin(el) {
    var d = el.dataset;
    document.getElementById("popTitel").textContent = d.titel;
    var liste = document.getElementById("popListe");
    liste.textContent = "";
    function zeile(text, klasse) {
      var z = document.createElement("div");
      z.className = klasse || "pop-info";
      z.textContent = text;
      liste.appendChild(z);
    }
    zeile("📅 " + d.tag);
    zeile("🕒 " + d.zeit);
    zeile("👤 " + d.person);
    if (d.fahrzeit) {  // Schritt 88d: Abfahrt und Dauer der Hinfahrt
      var ab = d.zlVon ? ((+d.zlVon - +d.fahrzeit) % 1440 + 1440) % 1440 : null;
      var hhmm = ab === null ? "" : ("0" + Math.floor(ab / 60)).slice(-2) + ":" + ("0" + (ab % 60)).slice(-2);
      zeile((hhmm ? "🚗 Abfahrt " + hhmm + " · " : "🚗 ") + "Hinfahrt " + d.fahrzeit + " Min.");
    }
    // test003 (Wunsch 16.11.): immer alle Angaben – Ort (antippen = Karte), Beschreibung, Link, aus welchem Kalender
    if (d.ort) {
      var o = document.createElement("a"); o.className = "pop-info pop-ort"; o.target = "_blank"; o.rel = "noopener";
      o.href = "https://www.google.com/maps/search/?api=1&query=" + encodeURIComponent(d.ort.replace(/\\,/g, ","));
      o.textContent = "📍 " + d.ort.replace(/\\,/g, ","); o.title = "Auf der Karte zeigen"; liste.appendChild(o);
    }
    if (d.text) { zeile(d.text.replace(/\\n/g, "\n"), "pop-notiz"); }
    else if (!FLUG_RE.test(d.titel || "") && !d.ort && !d.link) { zeile("Kein Text hinterlegt.", "pop-info pop-leer"); }
    if (/^https?:\/\//i.test(d.link || "")) {
      var l = document.createElement("a"); l.className = "pop-info pop-link"; l.target = "_blank"; l.rel = "noopener";
      l.href = d.link; l.textContent = "🔗 Mehr Infos"; liste.appendChild(l);
    }
    if (d.quelle) { zeile("📅 aus: " + d.quelle, "pop-info pop-quelle"); }
    flugAnzeigen(d, liste);   // test003: Flugnummer erkannt -> Fluginfo, Karte, Live-Position
    // Eltern dürfen von hier direkt bearbeiten
    var werkzeug = document.getElementById("popWerkzeug");  // Schritt 205: oben rechts
    werkzeug.textContent = "";
    if ((C.istEltern || (C.eigeneOk && C.ichId && d.ersteller === C.ichId)) && d.bearbeitbar === "1") {
      var a = document.createElement("a");  // ✏️ bearbeiten
      a.href = "/termine/" + d.id + "/bearbeiten?zurueck=woche";  // Schritt 93
      a.className = "pop-rund stift";
      a.title = "Diesen Termin bearbeiten";
      a.textContent = "✏️";
      werkzeug.appendChild(a);
    }
    if (C.istEltern && d.bearbeitbar === "1") {   // 🗑 nur Eltern (Grundregel 3)
      var weg = document.createElement("button");  // 🗑 löschen (mit Rückfrage)
      weg.type = "button";
      weg.className = "pop-rund weg";
      weg.title = "Diesen Termin löschen";
      weg.textContent = "🗑";
      weg.addEventListener("click", function () {
        // test003 (Wunsch 16.11.): bei Serien fragen – nur diesen Termin oder die ganze Serie
        loeschenFragen(d.titel, d.serie === "1", (d.start || "").slice(0, 10), function (nur) {
          weg.disabled = true;
          var fd = new FormData(); if (nur) { fd.append("nur", nur); }
          fetch("/termine/" + d.id + "/loeschen", { method: "POST", credentials: "same-origin", body: fd })
            .then(function () { fertig("🗑 Gelöscht"); })
            .catch(function () { alert("Löschen hat nicht geklappt."); weg.disabled = false; });
        });
      });
      werkzeug.appendChild(weg);
    }
    // test003 (Wunsch): versehentlich als Termin eingetragen? -> in eine Aufgabe umwandeln (Eltern oder wer ihn angelegt hat)
    if (d.bearbeitbar === "1" && (C.istEltern || (C.ichId && d.ersteller === C.ichId))) {
      var um = document.createElement("button");
      um.type = "button";
      um.className = "pop-rund umwandeln";
      um.title = "Doch eine Aufgabe – in Aufgabe umwandeln";
      um.textContent = "📝";
      um.addEventListener("click", function () {
        if (!confirm("„" + d.titel + "“ ist doch eine Aufgabe? Der Termin wird in eine Aufgabe umgewandelt (gleicher Tag, gleiche Uhrzeit, gleiche Personen).")) { return; }
        um.disabled = true;
        var fd = new FormData(); fd.append("zurueck", "woche"); fd.append("leise", "1");   // Blase statt Meldung
        fetch("/termine/" + d.id + "/zu-aufgabe", { method: "POST", body: fd, credentials: "same-origin" })
          .then(function (r) { if (!r.ok) { throw 0; } fertig("📝 Umgewandelt"); })
          .catch(function () { alert("Umwandeln hat nicht geklappt."); um.disabled = false; });
      });
      werkzeug.insertBefore(um, werkzeug.firstChild);
    }
    var popup = document.getElementById("popup");
    if (popup.showModal) { popup.showModal(); } else { popup.setAttribute("open", ""); }
  }

  // ===== test003 (Wunsch 15.11.): Flugnummer im Titel (z. B. „LH 1128 FRA–BCN“) -> Fluginfo wie bei Flightradar =====
  var FLUG_RE = /\b([A-Z]{2}|[A-Z][0-9]|[0-9][A-Z])\s?([0-9]{1,4})\b/;
  var STRECKE_RE = /\b([A-Z]{3})\s*[–—\-→>\/]\s*([A-Z]{3})\b/;
  function flugAnzeigen(d, liste) {
    var t = d.titel || "", m = FLUG_RE.exec(t);
    if (!m) { return; }
    var st = STRECKE_RE.exec(t.slice(m.index));
    var box = document.createElement("div"); box.className = "flug-box"; box.innerHTML = "<small>✈️ Suche Fluginfo …</small>";
    liste.appendChild(box);
    var q = "nr=" + encodeURIComponent(m[1] + m[2]) + (st ? "&von=" + st[1] + "&nach=" + st[2] : "") +
            "&start=" + encodeURIComponent(d.start || "") + "&ende=" + encodeURIComponent(d.ende || "");
    fetch("/flug/info.json?" + q).then(function (r) { return r.json(); }).then(function (f) {
      if (!f.flug) { box.remove(); return; }
      box.textContent = "";
      function el(tag, kl, txt) { var e = document.createElement(tag); if (kl) { e.className = kl; } if (txt) { e.textContent = txt; } box.appendChild(e); return e; }
      el("div", "flug-kopf", "✈️ " + (f.linie ? f.linie + " " : "") + f.flug);
      if (f.von && f.nach) {
        el("div", "flug-route", f.von.stadt + " (" + f.von.iata + ")  →  " + f.nach.stadt + " (" + f.nach.iata + ")");
      }
      var a = d.start ? new Date(d.start) : null, b = d.ende ? new Date(d.ende) : null, jetzt = new Date();
      var dauer = a && b ? Math.round((b - a) / 60000) : null;
      var info = [];
      if (f.km) { info.push("≈ " + f.km.toLocaleString("de-DE") + " km"); }
      if (dauer > 0) { info.push(Math.floor(dauer / 60) + " Std. " + (dauer % 60) + " Min."); }
      if (info.length) { el("div", "flug-klein", info.join(" · ")); }
      var anteil = null, status = "";
      if (a && b && dauer > 0) {
        var vor = Math.round((a - jetzt) / 60000), rest = Math.round((b - jetzt) / 60000);
        if (vor > 0) {
          var tage = Math.round((new Date(a.getFullYear(), a.getMonth(), a.getDate()) - new Date(jetzt.getFullYear(), jetzt.getMonth(), jetzt.getDate())) / 864e5);
          status = vor < 12 * 60 ? "🛫 Start in " + (vor >= 60 ? Math.floor(vor / 60) + " Std. " : "") + (vor % 60) + " Min."
                 : "🛫 Start " + (tage === 0 ? "heute" : tage === 1 ? "morgen" : "in " + tage + " Tagen") + " um " + ("0" + a.getHours()).slice(-2) + ":" + ("0" + a.getMinutes()).slice(-2);
          anteil = 0;
        }
        else if (rest > 0) { anteil = Math.min(1, Math.max(0, (jetzt - a) / (b - a))); status = "✈️ In der Luft (laut Flugplan) – noch " + (rest >= 60 ? Math.floor(rest / 60) + " Std. " : "") + (rest % 60) + " Min."; }
        else { anteil = 1; status = "🛬 Gelandet (laut Flugplan)"; }
      }
      if (anteil !== null) {
        var leiste = el("div", "flug-leiste"); leiste.innerHTML = "<i></i><span>✈️</span>";
        leiste.querySelector("i").style.width = Math.round(anteil * 100) + "%";
        leiste.querySelector("span").style.left = Math.round(anteil * 100) + "%";
      }
      var pos = null;
      if (f.live) {
        pos = [f.live.lat, f.live.lon];
        status = liveText(f.live, f);
      } else if (f.von && f.nach && anteil > 0 && anteil < 1) {
        pos = aufBogen(f.von, f.nach, anteil);
        if (f.live_gesucht) { status += " · live gerade nicht gefunden"; }
      }
      var statusEl = status ? el("div", "flug-status", status) : null;
      var karte = (f.von && f.nach) ? el("div", "flug-karte") : null;
      if (karte) { flugKarte(karte, f, pos, !!f.live); }
      // 03.12.2026: Quelle der Live-Position nennen und verlinken (Bedingung von adsb.fi)
      var quelle = el("small", "flug-quelle"); quelle.style.color = "#778";
      function quelleZeigen(l) {
        quelle.textContent = "";
        if (!l || !l.quelle) { return; }
        quelle.appendChild(document.createTextNode("📡 Live-Position: "));
        var a = document.createElement("a"); a.target = "_blank"; a.rel = "noopener";
        a.href = l.quelle === "adsb.fi" ? "https://adsb.fi/" : "https://opensky-network.org/"; a.textContent = l.quelle;
        quelle.appendChild(a);
      }
      quelleZeigen(f.live);
      // 03.12.2026 (Papa: „Live-Funktion … mit Öffnen einer Karte“): solange das Fenster offen ist und der Flug im
      // Live-Fenster liegt, alle 30 s die Position nachholen und nur Flugzeug + Statuszeile bewegen (Karte bleibt stehen).
      if (f.live_gesucht) {
        var nachfuehren = setInterval(function () {
          var pp = document.getElementById("popup");
          if (!box.isConnected || !pp || !pp.open) { clearInterval(nachfuehren); return; }
          if (document.hidden) { return; }
          fetch("/flug/info.json?" + q).then(function (r) { return r.json(); }).then(function (g) {
            if (!g || !box.isConnected) { return; }
            if (!g.live) {   // Gate 2: kein Live mehr → alten Live-Text nicht stehen lassen
              if (statusEl && statusEl.textContent.indexOf("📡") === 0) { statusEl.textContent = "📡 live gerade nicht gefunden"; }
              quelleZeigen(null);
              return;
            }
            if (!statusEl) { statusEl = document.createElement("div"); statusEl.className = "flug-status"; box.insertBefore(statusEl, karte && karte.isConnected ? karte : quelle); }
            statusEl.textContent = liveText(g.live, g);
            quelleZeigen(g.live);
            if (karte && karte._flugzeug) { karte._flugzeug(g.live); }
          }).catch(function () {});
        }, 30000);
      }
      if (f.daten && !f.daten.fehler) {   // Stufe 2: echte Flugdaten vom eingerichteten Dienst
        var dd = f.daten, z = function (x) {
          if (!x) { return ""; }
          var t = x.ist ? x.ist + " (tatsächlich)" : (x.erwartet && x.erwartet !== x.plan ? x.erwartet + " statt " + x.plan : (x.plan || "?"));
          if (x.verspaetung > 4) { t += " · ⚠️ +" + x.verspaetung + " Min."; }
          if (x.terminal) { t += " · Terminal " + x.terminal; }
          if (x.gate) { t += " · Gate " + x.gate; }
          return t;
        };
        var box2 = el("div", "flug-daten");
        var kopf = document.createElement("b"); kopf.textContent = "Status: " + dd.status + (dd.status === "annulliert" ? " ❌" : "");
        box2.appendChild(kopf);
        [["🛫 Abflug ", dd.ab], ["🛬 Ankunft ", dd.an]].forEach(function (x) { var d2 = document.createElement("div"); d2.textContent = x[0] + z(x[1]); box2.appendChild(d2); });
        var q = document.createElement("small"); q.textContent = "Quelle: " + dd.quelle; q.style.color = "#778"; box2.appendChild(q);
      } else if (f.daten && f.daten.fehler) {
        el("div", "flug-klein", "Flugdaten: " + f.daten.fehler);
      }
      if (f.dienst === "fragen" && C.istEltern) {   // noch nicht entschieden: hier fragen
        var fr = el("div", "flug-frage");
        fr.innerHTML = "<span>Echte Flugdaten (Verspätung, Gate) anzeigen? Dafür einmal einen kostenlosen Zugang einrichten.</span>";
        [["Ja, einrichten", "ja"], ["Nein", "nein"]].forEach(function (x) {
          var b = document.createElement("button"); b.type = "button"; b.textContent = x[0];
          b.onclick = function () { if (window.flugEntscheiden) { flugEntscheiden(x[1]); } fr.remove(); };
          fr.appendChild(b);
        });
      }
    }).catch(function () { box.remove(); });
  }
  function liveText(l, f) {
    var noch = f.nach ? Math.round(kmZwischen(l, f.nach)) : null;
    return l.boden ? "📡 Live: am Boden" : "📡 Live: " + l.hoehe_m.toLocaleString("de-DE") + " m Höhe · " + l.kmh + " km/h" +
           (noch !== null ? " · noch " + noch.toLocaleString("de-DE") + " km bis " + f.nach.stadt : "");
  }
  function kmZwischen(p, q) {
    var r = Math.PI / 180, a = Math.sin((q.lat - p.lat) * r / 2), b = Math.sin((q.lon - p.lon) * r / 2);
    return 6371 * 2 * Math.asin(Math.sqrt(a * a + Math.cos(p.lat * r) * Math.cos(q.lat * r) * b * b));
  }
  function aufBogen(p, q, f) {   // Punkt auf dem Großkreis (kürzester Weg) – so fliegen Flugzeuge ungefähr
    var r = Math.PI / 180, la1 = p.lat * r, lo1 = p.lon * r, la2 = q.lat * r, lo2 = q.lon * r;
    var d = kmZwischen(p, q) / 6371; if (d === 0) { return [p.lat, p.lon]; }
    var A = Math.sin((1 - f) * d) / Math.sin(d), B = Math.sin(f * d) / Math.sin(d);
    var x = A * Math.cos(la1) * Math.cos(lo1) + B * Math.cos(la2) * Math.cos(lo2);
    var y = A * Math.cos(la1) * Math.sin(lo1) + B * Math.cos(la2) * Math.sin(lo2);
    var z = A * Math.sin(la1) + B * Math.sin(la2);
    return [Math.atan2(z, Math.sqrt(x * x + y * y)) / r, Math.atan2(y, x) / r];
  }
  function leafletLaden() {   // Kartenbibliothek erst laden, wenn sie gebraucht wird
    if (window.L) { return Promise.resolve(); }
    if (window._leaflet) { return window._leaflet; }
    window._leaflet = new Promise(function (ok, fehler) {
      var c = document.createElement("link"); c.rel = "stylesheet"; c.href = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"; document.head.appendChild(c);
      var s = document.createElement("script"); s.src = "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"; s.onload = ok; s.onerror = fehler; document.head.appendChild(s);
    });
    return window._leaflet;
  }
  function flugKarte(div, f, pos, live) {
    leafletLaden().then(function () {
      var bogen = []; for (var i = 0; i <= 40; i++) { bogen.push(aufBogen(f.von, f.nach, i / 40)); }
      var k = L.map(div, { zoomControl: false, attributionControl: true, scrollWheelZoom: false });
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 12, attribution: "© OpenStreetMap" }).addTo(k);
      L.polyline(bogen, { color: "#4f8cff", weight: 3, dashArray: "6 6" }).addTo(k);
      [f.von, f.nach].forEach(function (p) { L.circleMarker([p.lat, p.lon], { radius: 5, color: "#234", fillColor: "#fff", fillOpacity: 1 }).addTo(k).bindTooltip(p.iata, { permanent: true, direction: "top", offset: [0, -4] }); });
      function symbol(kurs) {
        return L.divIcon({ className: "flug-icon", html: '<span style="transform:rotate(' + (kurs - 45) + 'deg)">✈️</span>', iconSize: [26, 26] });
      }
      var flugzeug = null;
      if (pos) {
        flugzeug = L.marker(pos, { icon: symbol(live && f.live ? f.live.kurs : 0) }).addTo(k)
          .bindTooltip(live ? "live" : "laut Flugplan", { direction: "bottom" });
      }
      div._flugzeug = function (l) {   // 03.12.2026: neue Live-Position (alle 30 s) – nur das Flugzeug wandert
        if (!flugzeug) { flugzeug = L.marker([l.lat, l.lon], { icon: symbol(l.kurs) }).addTo(k).bindTooltip("live", { direction: "bottom" }); }
        else { flugzeug.setLatLng([l.lat, l.lon]); flugzeug.setIcon(symbol(l.kurs)); flugzeug.setTooltipContent("live"); }
      };
      k.fitBounds(L.latLngBounds(bogen).pad(0.35));
      setTimeout(function () { k.invalidateSize(); }, 50);
    }).catch(function () { div.remove(); });
  }
  window.zeigeTermin = zeigeTermin;
  document.addEventListener("click", function (e) {   // Tipp auf den abgedunkelten Rand schließt
    var p = document.getElementById("popup"); if (p && e.target === p) { p.close(); }
  });
  document.addEventListener("close", function (e) {
    if (e.target && e.target.id === "popup") { var w = document.getElementById("popWerkzeug"); if (w) { w.textContent = ""; } }
  }, true);
})();

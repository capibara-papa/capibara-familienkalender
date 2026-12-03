// 24.11.2026 (Durchsicht Punkt 6, Schritt 3): EIN Aufgaben-Fenster für Handy und Wandbildschirm.
// Vorher: nur die Wand zeigte Notiz, „↩ Zurückstellen“, „✕ nicht rausgestellt“ (Tonne) und ✏️; das Handy nur einen Haken.
// Jetzt baut dieser Baustein jede Aufgaben-Zeile gleich. Wand: Formulare wie bisher (Konfetti, Seite frischt auf).
// Handy: dieselben Formulare, aber per fetch abgeschickt – danach nachAktion() (Liste neu holen, Meldung).
// Dialog: #popup aus templates/termin_fenster.html.
// AUFRUF: AufgabenFenster.einrichten({ istEltern, ichId, angemeldet, modus: "wand"|"handy", nachAktion: function (meldung) {} })
//         AufgabenFenster.zeigen(gruppe, nurId)   – gruppe wie in app.woche(): {pid, name, emoji, datum, aufgaben: [...]}
(function () {
  var C = { istEltern: false, ichId: "", angemeldet: false, modus: "wand", nachAktion: null };
  function zeile(a, g) {
      var z = document.createElement("div");
      z.className = "pop-zeile" + (a.erledigt ? " fertig" : "");
      var text = document.createElement("div");
      text.className = "pop-text";
      var titel = document.createElement("strong");
      titel.textContent = a.titel;
      var tm = /^\u{1F5D1}\uFE0F?\s*(.+) rausstellen$/u.exec(a.titel || "");   // Müll-Aufgabe: Comic-Tonne statt 🗑️
      if (tm && window.TONNEN_BILDER && TONNEN_BILDER[tm[1]]) {
        titel.innerHTML = TONNEN_BILDER[tm[1]] + " "; titel.appendChild(document.createTextNode(tm[1] + " rausstellen"));
      }
      text.appendChild(titel);
      var info = [];
      if (a.uhrzeit) { info.push(a.uhrzeit + " Uhr"); }
      if (a.punkte && window.PUNKTE_AN !== false) { info.push("⭐ " + a.punkte); }   // 29.11.2026: Modul „⭐ Punkte“ aus
      if (a.virtuell) { info.push("🔁 geplant (Wiederholung)"); }
      if (a.erledigt && a.uebersprungen) { info.push("✕ bewusst nicht rausgestellt (" + a.erledigt_am + " Uhr)"); }   // 22.11.
      else if (a.erledigt) { info.push("✅ erledigt um " + a.erledigt_am + " Uhr"); }
      else if (a.ueberfaellig) { info.push("⏳ offen seit " + a.faellig); }
      if (info.length) {
        var s = document.createElement("small");
        s.textContent = info.join(" · ");
        text.appendChild(document.createElement("br"));
        text.appendChild(s);
      }
      if (a.beschreibung) {
        // Schritt 73: Text als gelbe Notiz (Zeilenumbrüche bleiben erhalten)
        var b = document.createElement("div");
        b.className = "pop-notiz";
        b.style.margin = "6px 0 0";
        b.textContent = a.beschreibung;
        text.appendChild(b);
      }
      z.appendChild(text);
      if (a.erledigt) {
        var ok = document.createElement("span");
        ok.style.fontSize = "1.8rem";
        ok.textContent = a.uebersprungen ? "✕" : "✅";   // 22.11.: Tonne bewusst nicht rausgestellt
        if (a.uebersprungen) { ok.className = "pop-nichtraus-zeichen"; ok.title = "Bewusst nicht rausgestellt"; }
        z.appendChild(ok);
        // 21.11.2026 (Wunsch): aus Versehen abgehakt → zurückstellen (Eltern immer, sonst nur die eigene Aufgabe)
        if (C.angemeldet && (C.istEltern || (C.ichId && String(g.pid) === C.ichId))) {
          var rf = document.createElement("form");
          rf.method = "post";
          rf.action = "/aufgaben/" + a.id + "/rueckgaengig";
          var rz = document.createElement("input");
          rz.type = "hidden"; rz.name = "zurueck"; rz.value = "woche";
          rf.appendChild(rz);
          var rk = document.createElement("button");
          rk.className = "pop-zurueck";
          rk.textContent = "↩ Zurückstellen";
          rk.title = a.uebersprungen ? "Doch noch rausstellen? Aufgabe wieder offen machen." :
                                       "Aus Versehen abgehakt? Aufgabe wieder offen machen" + (window.PUNKTE_AN !== false ? " (Punkte werden abgezogen)." : ".");
          rf.appendChild(rk);
          z.appendChild(rf);
        }
      } else if (a.virtuell) {
        var vs = document.createElement("span");
        vs.style.fontSize = "1.4rem";
        vs.textContent = "🔁";
        z.appendChild(vs);
      } else if (!C.angemeldet) {
        var l = document.createElement("a");
        l.href = "/login";
        l.textContent = "🔒 Anmelden";
        l.style.fontWeight = "bold";
        z.appendChild(l);
      } else {
        var f = document.createElement("form");
        f.method = "post";
        f.action = "/aufgaben/" + a.id + "/erledigt";
        var knopf = document.createElement("button");
        knopf.className = "pop-haken";
        knopf.textContent = "✔";
        f.appendChild(knopf);
        z.appendChild(f);
        // 22.11.2026 (Wunsch): Tonne bewusst NICHT rausstellen – ✕ direkt in der Aufgabe (zuständige Person oder Eltern).
        // Die Aufgabe ist dann erledigt (keine Mahnung), gibt aber keine Punkte.
        if (a.muell && (C.istEltern || (C.ichId && String(g.pid) === C.ichId))) {
          var nf = document.createElement("form");
          nf.method = "post";
          nf.action = "/aufgaben/" + a.id + "/nicht-raus";
          var nz = document.createElement("input");
          nz.type = "hidden"; nz.name = "zurueck"; nz.value = "woche";
          nf.appendChild(nz);
          var nk = document.createElement("button");
          nk.className = "pop-nichtraus";
          nk.textContent = "✕";
          nk.title = "Bewusst nicht rausgestellt (keine Punkte, keine Mahnung)";
          nk.setAttribute("aria-label", "Bewusst nicht rausgestellt");
          nf.appendChild(nk);
          z.appendChild(nf);
        }
      }
      if (C.istEltern && !a.erledigt) {
        var ed = document.createElement("a");
        ed.href = "/aufgaben/" + a.id + "/bearbeiten";
        ed.textContent = "✏️";
        ed.title = "Bearbeiten";
        ed.style.fontSize = "1.3rem";
        z.appendChild(ed);
      }
      return z;
  }
  function handyAbschicken(e) {   // Handy: Formular im Hintergrund senden, Fenster schließen, Liste auffrischen
    var f = e.target;
    if (C.modus !== "handy" || !f || !f.closest || !f.closest("#popListe")) { return; }
    e.preventDefault();
    var knopf = f.querySelector("button"); if (knopf) { knopf.disabled = true; }
    var weg = /\/erledigt$/.test(f.action) ? "👍 Erledigt!" : (/\/nicht-raus$/.test(f.action) ? "✕ Bewusst nicht rausgestellt" : "↩ Wieder offen");
    fetch(f.action, { method: "POST", body: new FormData(f), credentials: "same-origin" }).then(function (r) {
      var p = document.getElementById("popup"); if (p && p.open) { p.close(); }
      if (C.nachAktion) { C.nachAktion(r.ok ? weg : "Das hat nicht geklappt."); }
    }).catch(function () { if (C.nachAktion) { C.nachAktion("Das hat nicht geklappt."); } });
  }
  document.addEventListener("submit", handyAbschicken, true);
  window.AufgabenFenster = {
    einrichten: function (o) { for (var k in o) { C[k] = o[k]; } },
    zeigen: function (g, nurId) {
      if (!g) { return; }
      document.getElementById("popTitel").textContent = (g.emoji || "") + " " + (g.name || "") + " · " + (g.datum || "");
      var liste = document.getElementById("popListe"); liste.textContent = "";
      var w = document.getElementById("popWerkzeug"); if (w) { w.textContent = ""; }
      g.aufgaben.forEach(function (a) { if (!nurId || a.id === nurId) { liste.appendChild(zeile(a, g)); } });
      var popup = document.getElementById("popup");
      if (popup.showModal) { popup.showModal(); } else { popup.setAttribute("open", ""); }
    }
  };
})();

// 24.11.2026 (Durchsicht Punkt 6, Schritt 5): EIN Fenster „Essen planen“ für Handy und Wandbildschirm (nur Eltern).
// Vorher: Handy-Fenster (Rezept/Text/leeren/verlegen) und Wand-Fenster (nur ansehen/löschen/verlegen) getrennt.
// AUFRUF: EssenFenster.einrichten({ modus: "wand"|"handy", nachAktion: function (meldung) {} })
//         EssenFenster.oeffnen({ iso: "JJJJ-MM-TT", tag: "Mo, 24.11.", rid: "12" | "", text: "Reste" })
// SPEICHERT: /essen (aktion planen; leer = Tag leeren) und /essen/tag (aktion verlegen).
(function () {
  var C = { modus: "wand", nachAktion: null };
  function $(id) { return document.getElementById(id); }
  function fertig(meldung) {
    var d = $("essenPlan"); if (d && d.open) { d.close(); }
    if (C.nachAktion) { C.nachAktion(meldung); } else { location.reload(); }
  }
  function schicken(url, felder) {
    var fd = new FormData(); Object.keys(felder).forEach(function (k) { fd.append(k, felder[k]); });
    return fetch(url, { method: "POST", body: fd, credentials: "same-origin" });
  }
  function fehler(t) { var f = $("epFehler"); if (f) { f.textContent = t || ""; } }
  var eingerichtet = null;
  function verdrahten() {   // einmal je Fenster (nach einem Seitenwechsel ist es ein neues Fenster)
    var form = $("essenPlanForm"); if (!form || eingerichtet === form) { return form; }
    eingerichtet = form;
    form.addEventListener("submit", function (e) {
      e.preventDefault(); fehler("");
      var rid = form.rezept_id.value, text = form.text.value.trim();
      schicken("/essen", { aktion: "planen", datum: form.datum.value, rezept_id: rid, text: rid ? "" : text })
        .then(function (r) { if (!r.ok) { throw 0; } fertig(rid || text ? "🍽 Gespeichert" : "🗑 Tag geleert"); })
        .catch(function () { fehler("Das hat nicht geklappt."); });
    });
    $("epLeeren").addEventListener("click", function () {
      schicken("/essen", { aktion: "planen", datum: form.datum.value, rezept_id: "", text: "" })
        .then(function (r) { if (!r.ok) { throw 0; } fertig("🗑 Tag geleert"); }).catch(function () { fehler("Das hat nicht geklappt."); });
    });
    $("epVerlegKnopf").addEventListener("click", function () {
      var nach = $("epNach").value; if (!nach || nach === form.datum.value) { return; }
      schicken("/essen/tag", { aktion: "verlegen", von: form.datum.value, nach: nach })
        .then(function (r) { return r.json(); })
        .then(function (j) { if (!j.ok) { fehler(j.fehler || "Verlegen ging nicht."); return; } fertig("📅 Verlegt"); })
        .catch(function () { fehler("Verlegen ging nicht."); });
    });
    $("epRezept").addEventListener("change", function () { ansehenZeigen(); if (form.rezept_id.value) { form.text.value = ""; } });
    // 29.11.2026: 🛒 Zutaten auf die Einkaufsliste (abgewählte bleiben weg, dazu freier Text)
    $("epEinkaufKnopf").addEventListener("click", function () {
      var texte = [].slice.call($("epZutaten").querySelectorAll("input:checked")).map(function (c) { return c.value; });
      ($("epZutatenText").value || "").split(/[,;\n]/).forEach(function (t) { if (t.trim()) { texte.push(t.trim()); } });
      var ok = $("epEinkaufOk");
      if (!texte.length) { ok.style.color = "#d9534f"; ok.textContent = "Nichts ausgewählt."; return; }
      fetch("/essen/einkauf", { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ texte: texte, quelle: $("epEkTitel").dataset.titel || "" }) })
        .then(function (r) { return r.json(); })
        .then(function (j) {
          ok.style.color = j.ok ? "#2e7d32" : "#d9534f";
          ok.textContent = j.ok ? "✅ " + j.anzahl + (j.anzahl === 1 ? " Sache" : " Sachen") + " auf der Einkaufsliste" : (j.fehler || "Das hat nicht geklappt.");
          if (j.ok) { $("epZutatenText").value = ""; }
        })
        .catch(function () { ok.style.color = "#d9534f"; ok.textContent = "Das hat nicht geklappt."; });
    });
    return form;
  }
  function ansehenZeigen() {
    var form = $("essenPlanForm"), a = $("epAnsehen"), rid = form.rezept_id.value;
    a.style.display = rid ? "" : "none";
    a.href = rid ? "/rezept/" + rid + "?tag=" + form.datum.value : "#";
  }
  function zutatenLaden(o) {   // 29.11.2026: Zutaten des Rezepts zum Abhaken (ohne Rezept: nur das Textfeld)
    var box = $("epZutaten"), titel = $("epEkTitel"), ok = $("epEinkaufOk");
    if (!box) { return; }
    box.textContent = ""; ok.textContent = ""; $("epZutatenText").value = "";
    titel.textContent = o.text ? "· " + o.text : ""; titel.dataset.titel = o.text || "";
    $("epEinkauf").style.display = (o.rid || o.text) ? "" : "none";
    if (!o.rid) { return; }
    fetch("/essen/zutaten/" + o.rid + ".json", { credentials: "same-origin" })
      .then(function (r) { return r.json(); })
      .then(function (j) {
        titel.textContent = "· " + j.titel; titel.dataset.titel = j.titel;
        if (!j.zutaten.length) { box.innerHTML = "<small style='color:#777'>Für dieses Rezept sind keine Zutaten eingetragen – unten eintippen.</small>"; return; }
        j.zutaten.forEach(function (z) {
          var l = document.createElement("label"), c = document.createElement("input");
          c.type = "checkbox"; c.checked = true; c.value = z; l.appendChild(c); l.appendChild(document.createTextNode(z)); box.appendChild(l);
        });
      })
      .catch(function () {});
  }
  window.EssenFenster = {
    einrichten: function (o) { for (var k in o) { C[k] = o[k]; } verdrahten(); },
    oeffnen: function (o) {
      var form = verdrahten(); if (!form) { return; }
      form.datum.value = o.iso; form.rezept_id.value = o.rid || ""; form.text.value = o.rid ? "" : (o.text || "");
      if (o.rid && form.rezept_id.value !== String(o.rid)) { form.text.value = o.text || ""; }   // Rezept nicht (mehr) in der Liste
      $("epTag").textContent = o.tag || o.iso;
      var belegt = !!(o.rid || o.text);
      $("epVerlegen").style.display = belegt ? "" : "none";
      $("epLeeren").style.display = belegt ? "" : "none";
      var n = new Date(o.iso + "T12:00:00"); n.setDate(n.getDate() + 1);
      $("epNach").value = n.getFullYear() + "-" + ("0" + (n.getMonth() + 1)).slice(-2) + "-" + ("0" + n.getDate()).slice(-2);   // Vorschlag: Folgetag
      $("epTipp").hidden = C.modus !== "wand" || !belegt;
      fehler(""); ansehenZeigen();
      zutatenLaden(o);
      var d = $("essenPlan"); if (d.showModal) { d.showModal(); } else { d.setAttribute("open", ""); }
    }
  };
})();

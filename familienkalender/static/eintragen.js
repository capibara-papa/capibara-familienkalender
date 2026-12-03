// 24.11.2026 (Durchsicht Punkt 6, Schritt 1): EIN Fenster „Termin / Aufgabe / Geburtstag eintragen“ für Handy und Wandbildschirm.
// ZWECK:   Vorher gab es zwei Fenster (Handy „neuFenster“, Wand „schnell“), die auseinanderliefen. Jetzt: eine Vorlage
//          (templates/eintragen_fenster.html) + dieses Programm. Verbesserungen wirken überall gleich.
// AUFRUF:  Eintragen.einrichten({ modus: "handy"|"wand", nurIch: false, ichId: "3",
//                                 eigeneArt: function (art, form) { return true, wenn selbst erledigt },   // Handy: Essen, Foto
//                                 beiReiter: function (art) {},                                          // Handy: Essen-Felder
//                                 nachSpeichern: function (antwort) {} })                               // Wand: neu laden
//          Eintragen.oeffnen(datum, personId, art)   – datum „JJJJ-MM-TT“ (leer = heute)
// SPEICHERT über /schnell/eintragen (personen = mehrere, ort = Adresse) – wie bisher.
(function () {
  "use strict";
  var E = window.Eintragen = window.Eintragen || {};
  var o = {}, dlg = null, form = null, art = "termin";
  function $(id) { return document.getElementById(id); }
  function zwei(n) { return ("0" + n).slice(-2); }
  function heute() { var j = new Date(); return j.getFullYear() + "-" + zwei(j.getMonth() + 1) + "-" + zwei(j.getDate()); }

  // ---- „Für wen?“: Knöpfe zum Antippen; „Ganze Familie“ und „Frei“ schließen Einzelne aus
  function werHaken() { return Array.prototype.slice.call(dlg.querySelectorAll("#etWer input")); }
  function werAnzeige() {
    dlg.querySelectorAll("#etWer label").forEach(function (l) {
      var nur = l.dataset.nur; l.hidden = !!nur && nur !== art;
      if (nur && nur !== art) { l.querySelector("input").checked = false; }
    });
    if (!werHaken().some(function (c) { return c.checked; })) {   // nichts gewählt: Termin = Familie, Aufgabe = erste Person
      var std = art === "termin" ? dlg.querySelector('#etWer input[value="familie"]') : dlg.querySelector("#etWer label:not([data-nur]) input");
      if (std) { std.checked = true; }
    }
  }
  // ---- Wiederholen: Tag antippen = „jede Woche“; Wochentag des Datums vorwählen
  function tagHaken() { return Array.prototype.slice.call(dlg.querySelectorAll("#etTage input")); }
  function mitTagen() { var w = $("etWdh").value; return w === "woechentlich" || w === "zweiwoechentlich"; }
  function wdhZeigen() {
    var w = $("etWdh").value;
    $("etTage").classList.toggle("aus", !!w && !mitTagen());
    $("etBis").style.display = w ? "" : "none";
  }
  function ganztag() { var z = dlg.querySelector(".et-zeit"); if (z) { z.style.display = (art === "termin" && form.ganztaegig.checked) ? "none" : ""; } }

  // ---- Reiter wechseln: passende Felder zeigen, Texte anpassen
  function zeigen(neu) {
    art = neu; form.art.value = neu;
    dlg.querySelectorAll(".et-reiter button[data-art]").forEach(function (b) { b.classList.toggle("an", b.dataset.art === neu); });
    form.querySelectorAll("[data-fuer]").forEach(function (f) { f.classList.toggle("sichtbar", f.dataset.fuer.split(" ").indexOf(neu) >= 0); });
    $("etTitelText").textContent = neu === "aufgabe" ? "Aufgabe" : "Titel";
    $("etDatumText").textContent = neu === "aufgabe" ? "Fällig am" : (neu === "geburtstag" ? "Geburtstag (Datum)"
      : (neu === "essen" ? "An welchem Tag? (leer = nur Rezept speichern)" : "Datum"));
    ganztag(); werAnzeige();
    $("etFehler").textContent = "";
    if (o.beiReiter) { o.beiReiter(neu); }
  }

  E.einrichten = function (opt) {
    o = opt || {};
    dlg = $("eintragen"); form = $("etForm");
    if (!dlg || !form) { return; }
    art = "termin";
    dlg.querySelectorAll(".et-reiter button[data-art]").forEach(function (b) { b.addEventListener("click", function () { zeigen(b.dataset.art); }); });
    $("etWer").addEventListener("change", function (e) {
      var c = e.target; if (!c.checked) { return; }
      if (c.value === "familie" || c.value === "frei") { werHaken().forEach(function (x) { if (x !== c) { x.checked = false; } }); }
      else { werHaken().forEach(function (x) { if (x.value === "familie" || x.value === "frei") { x.checked = false; } }); }
    });
    form.ganztaegig.addEventListener("change", ganztag);
    $("etWdh").addEventListener("change", function () {
      if (mitTagen() && !tagHaken().some(function (h) { return h.checked; }) && form.datum.value) {
        tagHaken()[(new Date(form.datum.value + "T12:00").getDay() + 6) % 7].checked = true;
      }
      if (!$("etWdh").value) { tagHaken().forEach(function (h) { h.checked = false; }); }
      wdhZeigen();
    });
    $("etTage").addEventListener("change", function () {
      var an = tagHaken().some(function (h) { return h.checked; });
      if (an && !mitTagen()) { $("etWdh").value = "woechentlich"; }
      if (!an && mitTagen()) { $("etWdh").value = ""; }
      wdhZeigen();
    });
    var bild = form.querySelector('input[name="bild"]'), vor = $("etFotoVorschau");
    if (bild && vor) {
      bild.addEventListener("change", function () {
        if (bild.files[0]) { vor.src = URL.createObjectURL(bild.files[0]); vor.style.display = ""; } else { vor.style.display = "none"; }
      });
    }
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      if (o.eigeneArt && o.eigeneArt(art, form)) { return; }   // Handy: Essen und Foto laufen eigene Wege
      var fd = new FormData(form);
      if (art !== "geburtstag" && !fd.getAll("personen").length) { $("etFehler").textContent = "Bitte antippen, für wen."; return; }
      if (art === "geburtstag") { fd.set("titel", form.elements.gname.value); }
      var knopf = $("etSpeichern"); knopf.disabled = true;
      fetch("/schnell/eintragen", { method: "POST", body: fd, credentials: "same-origin" })
        .then(function (r) { return r.json(); })
        .then(function (j) {
          knopf.disabled = false;
          if (!j.ok) { $("etFehler").textContent = j.fehler || "Das hat nicht geklappt."; return; }
          dlg.close();
          if (o.nachSpeichern) { o.nachSpeichern(j); } else { location.reload(); }
        })
        .catch(function () { $("etFehler").textContent = "Das hat nicht geklappt."; knopf.disabled = false; });
    });
    dlg.addEventListener("close", function () { if (o.beimSchliessen) { o.beimSchliessen(); } });
    wdhZeigen();
  };

  // ---- öffnen: Datum (und Person) vorbelegen; heute: nächste volle Stunde, sonst 17 Uhr
  E.oeffnen = function (datum, pid, neueArt) {
    if (!dlg || !document.contains(dlg)) { dlg = $("eintragen"); form = $("etForm"); }
    if (!dlg) { return; }
    form.reset();
    tagHaken().forEach(function (h) { h.checked = false; });
    form.datum.value = datum || heute();
    var jetzt = new Date(), std = form.datum.value === heute() ? Math.min(jetzt.getHours() + 1, 22) : 17;
    form.von.value = zwei(std) + ":00"; form.bis.value = zwei(std + 1) + ":00";
    // Erinnerung so vorwählen, dass sie noch in der Zukunft liegt (heute 13 Uhr + „1 Std. vorher“ wäre um 12:20 schon vorbei)
    var bisBeginn = (new Date(form.datum.value + "T" + form.von.value) - jetzt) / 60000, er = form.erinnerung1;
    if (er) {
      var wahl = ["60", "15", ""].filter(function (w) { return !w || +w < bisBeginn - 1; })[0];
      er.value = wahl; er.dispatchEvent(new Event("change", { bubbles: true }));
    }
    if (o.nurIch) { pid = o.ichId; }   // Kinder tragen nur für sich selbst ein
    werHaken().forEach(function (c) { c.checked = !!pid && c.value === String(pid); });
    var vor = $("etFotoVorschau"); if (vor) { vor.style.display = "none"; vor.removeAttribute("src"); }
    // Datums-/Uhrzeit-Felder mit eigener Anzeige (Schritt 219) über die neuen Werte informieren
    [form.datum, form.von, form.bis].forEach(function (el) {
      el.dispatchEvent(new Event("input", { bubbles: true })); el.dispatchEvent(new Event("change", { bubbles: true }));
    });
    wdhZeigen();
    zeigen(neueArt || art);
    if (dlg.showModal) { dlg.showModal(); } else { dlg.setAttribute("open", ""); }
    if (o.modus === "wand") {   // Wand: erstes Feld gleich bereit (Bildschirm-Tastatur kommt von selbst)
      var erstes = form.querySelector("[data-fuer].sichtbar input:not([type=hidden]):not([type=checkbox])");
      if (erstes) { setTimeout(function () { erstes.focus(); }, 30); }
    }
  };
  E.art = function () { return art; };
})();

// 24.11.2026 (Punkt 6): Rückfrage „Termin löschen“ – bei Serien „nur diesen Termin“ oder „ganze Serie“.
// Gemeinsamer Baustein für Wochenansicht, Terminliste und Handy (vorher nur im Grundgerüst basis.html).
// AUFRUF: terminLoeschenFragen(titel, istSerie, tag "JJJJ-MM-TT", weiter(nur))  – nur = Tag bzw. "" für die ganze Serie
(function () {
  if (window.terminLoeschenFragen) { return; }
  var st = document.createElement("style");
  st.textContent = "dialog.tl-box { border: none; background: #fff; color: #222; border-radius: 16px; padding: 18px; width: min(380px, 92vw); box-sizing: border-box; box-shadow: 0 12px 40px rgba(0,0,0,.35); }\ndialog.tl-box::backdrop { background: rgba(0,0,0,.45); }\n.tl-box h3 { margin: 0 0 6px; font-size: 1.15rem; }\n.tl-box p { margin: 0 0 14px; color: #556; }\n.tl-box button { display: block; width: 100%; margin: 0 0 8px; padding: 12px; font-size: 1rem; }\n.tl-box .tl-eins { background: #ff8a3d; }\n.tl-box .tl-alle { background: #d9534f; }\n.tl-box .tl-nein { background: #e6e6eb; color: #333; margin-bottom: 0; }";
  (document.head || document.documentElement).appendChild(st);
  window.terminLoeschenFragen = function(titel, serie, tag, weiter) {
    var box = document.createElement("dialog"); box.className = "tl-box";
    function zu() { try { box.close(); } catch (e) {} box.remove(); }
    var h = document.createElement("h3"); h.textContent = "🗑 „" + titel + "“ löschen?"; box.appendChild(h);
    var p = document.createElement("p");
    p.textContent = serie ? "Das ist ein wiederkehrender Termin (Serie)." : "Das lässt sich nicht rückgängig machen."; box.appendChild(p);
    function knopf(text, klasse, wert) {
      var k = document.createElement("button"); k.type = "button"; k.className = klasse; k.textContent = text;
      k.addEventListener("click", function () { zu(); if (wert !== null) { weiter(wert); } });
      box.appendChild(k); return k;
    }
    var h0 = new Date(), heute = h0.getFullYear() + "-" + String(h0.getMonth() + 1).padStart(2, "0") + "-" + String(h0.getDate()).padStart(2, "0");
    if (serie && tag && tag < heute) {
      p.textContent = "Das ist ein wiederkehrender Termin (Serie). Dieser Tag liegt in der Vergangenheit und bleibt stehen.";
      tag = "";
    }
    if (serie && tag) {
      var t = new Date(tag + "T12:00:00");
      knopf("Nur diesen Termin (" + t.toLocaleDateString("de-DE", { weekday: "short", day: "2-digit", month: "2-digit" }) + ")", "tl-eins", tag);
      knopf("Ganze Serie löschen", "tl-alle", "");
    } else {
      knopf(serie ? "Ganze Serie löschen" : "Ja, löschen", "tl-alle", "");
    }
    var nein = knopf("Abbrechen", "tl-nein", null);
    box.addEventListener("click", function (e) {   // daneben (auf den dunklen Hintergrund) tippen = abbrechen
      if (e.target !== box) { return; }
      var r = box.getBoundingClientRect();
      if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) { zu(); }
    });
    box.addEventListener("cancel", function () { setTimeout(function () { box.remove(); }, 0); });
    document.body.appendChild(box);
    if (box.showModal) { box.showModal(); } else { box.setAttribute("open", ""); }
    nein.focus();
  };
})();

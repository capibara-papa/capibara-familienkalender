// 22.11.2026 (Papas Wunsch): Termin-Erinnerung „🔔 Zum Beginn“ und „✏️ Eigene Minuten …“ in JEDER
// Erinnerungs-Auswahl (Kalender, Handy, Termin-Liste, Bearbeiten). Gilt für <select name="erinnerung1|erinnerung2">.
// Ergänzt wird erst beim Antippen (funktioniert so auch nach Seitenwechsel ohne Neuladen) und beim Laden.
(function () {
  if (window.__erinWahl) { return; }
  window.__erinWahl = true;
  var NAMEN = /^erinnerung[12]$/;

  function text(min) {
    if (min === 0) { return "🔔 Zum Beginn"; }
    if (min % 1440 === 0) { return (min / 1440) + (min === 1440 ? " Tag" : " Tage") + " vorher"; }
    if (min >= 60 && min % 60 === 0) { return (min / 60) + (min === 60 ? " Stunde" : " Stunden") + " vorher"; }
    return min + " Minuten vorher";
  }

  function eigeneSetzen(sel, min) {
    var o = sel.querySelector("option[data-eigen-wert]");
    var gleich = Array.prototype.find.call(sel.options, function (x) { return x.value === String(min) && !x.hasAttribute("data-eigen-wert"); });
    if (gleich) { if (o) { o.remove(); } sel.value = String(min); return; }
    if (!o) { o = document.createElement("option"); o.setAttribute("data-eigen-wert", "1"); sel.insertBefore(o, sel.querySelector("option[value=eigen]")); }
    o.value = String(min); o.textContent = "✏️ " + text(min); sel.value = o.value;
  }

  function ausbauen(sel) {
    if (!sel || sel.tagName !== "SELECT" || !NAMEN.test(sel.name) || sel.dataset.erinWahl) { return; }
    sel.dataset.erinWahl = "1";
    if (!sel.querySelector("option[value='0']")) {
      var b = document.createElement("option"); b.value = "0"; b.textContent = text(0);
      var keine = sel.querySelector("option[value='']");
      sel.insertBefore(b, keine ? keine.nextSibling : sel.firstChild);
    }
    var e = document.createElement("option"); e.value = "eigen"; e.textContent = "✏️ Eigene Minuten …";
    sel.appendChild(e);
    var feld = document.createElement("input");
    feld.type = "number"; feld.min = "0"; feld.max = "40320"; feld.step = "1"; feld.inputMode = "numeric";
    feld.placeholder = "Minuten vorher, z. B. 25"; feld.className = "erin-eigen";
    feld.style.cssText = "display:none; margin-top:6px; max-width:220px;";
    sel.insertAdjacentElement("afterend", feld);
    var vorher = sel.value;
    sel.addEventListener("focus", function () { vorher = sel.value; });
    sel.addEventListener("change", function () {
      if (sel.value === "eigen") {
        feld.style.display = ""; feld.value = vorher && vorher !== "eigen" ? vorher : "";
        sel.value = vorher && vorher !== "eigen" ? vorher : "";   // bis eine Zahl drinsteht, bleibt die alte Wahl
        setTimeout(function () { feld.focus(); }, 30);
      } else {
        vorher = sel.value;
      }
    });
    feld.addEventListener("input", function () {
      var n = parseInt(feld.value, 10);
      if (isNaN(n) || n < 0 || n > 40320) { return; }
      eigeneSetzen(sel, n); vorher = sel.value;
    });
  }

  function alleAusbauen(wurzel) {
    (wurzel || document).querySelectorAll("select[name=erinnerung1], select[name=erinnerung2]").forEach(ausbauen);
  }
  window.erinnerungWahlAusbauen = alleAusbauen;
  ["focusin", "pointerdown", "mousedown", "touchstart"].forEach(function (art) {
    document.addEventListener(art, function (ev) { if (ev.target && ev.target.tagName === "SELECT") { ausbauen(ev.target); } }, true);
  });
  if (document.readyState === "loading") { document.addEventListener("DOMContentLoaded", function () { alleAusbauen(); }); }
  else { alleAusbauen(); }
})();

// test003: gemeinsame Helfer für die neuen Seiten im alten Kalender.
// fos(): ruft die FamilyOS-Schnittstelle (/api/v1) auf – mit Schutz-Kopfzeile, Fehlertext auf Deutsch.
// hinweis(): kurze Meldung unten (wie die gelben Meldungen des alten Kalenders).
(function () {
  window.fos = async function (art, pfad, daten, leise) {
    const opt = { method: art, credentials: "same-origin", headers: { "X-FamilyOS": "1" } };
    if (daten instanceof FormData) {
      opt.body = daten;
    } else if (daten !== undefined) {
      opt.headers["Content-Type"] = "application/json";
      opt.body = JSON.stringify(daten);
    }
    // 30.11.2026 (Team-Durchsicht): ohne Netz (WLAN weg, Kalender-Rechner startet neu) sichtbar melden statt still abbrechen
    let r;
    try {
      r = await fetch("/api/v1" + pfad, opt);
    } catch (e) {
      const text = "Keine Verbindung – bitte nochmal versuchen";
      if (!leise) hinweis(text, true);
      throw new Error(text);
    }
    let j = null;
    try { j = await r.json(); } catch (e) { /* keine Antwortdaten */ }
    if (!r.ok) {
      const text = (j && j.fehler) || ("Fehler " + r.status);
      if (!leise) hinweis(text, true);
      throw new Error(text);
    }
    return j;
  };

  window.hinweis = function (text, fehler) {
    let box = document.getElementById("neuHinweis");
    if (!box) {
      box = document.createElement("div");
      box.id = "neuHinweis";
      box.style.cssText = "position:fixed;left:50%;bottom:24px;transform:translateX(-50%);z-index:9999;" +
        "padding:12px 20px;border-radius:10px;font-size:1.05rem;box-shadow:0 6px 20px rgba(0,0,0,.25);" +
        "max-width:90vw;transition:opacity .3s";
      document.body.appendChild(box);
    }
    box.textContent = text;
    box.style.background = fehler ? "#d9534f" : "#fff3cd";
    box.style.color = fehler ? "#fff" : "#222";
    box.style.opacity = "1";
    clearTimeout(box._t);
    box._t = setTimeout(function () { box.style.opacity = "0"; }, fehler ? 5000 : 2500);
  };

  // Text sicher in HTML einsetzen
  window.esc = function (s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  };

  // Hilfe-Kasten: ausblendbar, merkt sich das im Browser
  window.hilfeKasten = function (id) {
    const k = document.getElementById(id);
    if (!k) return;
    let aus = false;
    try { aus = localStorage.getItem("hilfe_aus_" + id) === "1"; } catch (e) { /* egal */ }
    const knopf = document.getElementById(id + "_zeigen");
    function setzen() {
      k.style.display = aus ? "none" : "";
      if (knopf) knopf.style.display = aus ? "" : "none";
    }
    k.querySelector(".hilfe-zu").onclick = function () {
      aus = true; try { localStorage.setItem("hilfe_aus_" + id, "1"); } catch (e) { /* egal */ } setzen();
    };
    if (knopf) knopf.onclick = function () {
      aus = false; try { localStorage.removeItem("hilfe_aus_" + id); } catch (e) { /* egal */ } setzen();
    };
    setzen();
  };
})();

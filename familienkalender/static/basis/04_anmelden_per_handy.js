// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  // 23.11.2026: Anmelden per Handy (QR) – Fenster mit QR-Code, fragt alle 2 s nach, ob das Handy bestätigt hat
  window.qrAnmelden = function () {
    var alt = document.getElementById("qrSchicht"); if (alt) { alt.remove(); }
    var s = document.createElement("div"); s.id = "qrSchicht";
    s.innerHTML = '<div class="qr-karte"><h3 style="margin:0 0 6px;">📱 Mit Handy anmelden</h3><div class="qr-bild">⏳</div>' +
      '<p style="margin:6px 0;">Mit dem <b>eigenen</b> Handy scannen und dort bestätigen.</p><small class="qr-rest"></small>' +
      '<p style="margin:10px 0 0;"><button type="button" class="qr-zu" style="width:auto;">Schließen</button></p></div>';
    document.body.appendChild(s);
    var uhr = null, frage = null;
    function zu() { clearInterval(uhr); clearInterval(frage); s.remove(); }
    s.querySelector(".qr-zu").onclick = zu;
    s.addEventListener("click", function (e) { if (e.target === s) { zu(); } });
    fetch("/login/qr/neu", { method: "POST", credentials: "same-origin" }).then(function (r) { return r.json(); }).then(function (j) {
      if (!j.ok) { s.querySelector(".qr-bild").textContent = "⚠️ " + (j.fehler || "Geht gerade nicht."); return; }
      s.querySelector(".qr-bild").innerHTML = j.svg;
      var qs0 = s.querySelector(".qr-bild svg");   // 23.11.: viewBox, damit der Code nie abgeschnitten wird
      if (qs0 && !qs0.getAttribute("viewBox")) { qs0.setAttribute("viewBox", "0 0 " + (parseFloat(qs0.getAttribute("width")) || 260) + " " + (parseFloat(qs0.getAttribute("height")) || 260)); }
      var bis = Date.now() + j.sekunden * 1000;
      uhr = setInterval(function () {
        var r = Math.max(0, Math.round((bis - Date.now()) / 1000));
        s.querySelector(".qr-rest").textContent = r ? "noch " + r + " Sekunden gültig" : "abgelaufen – Fenster schließen und neu öffnen";
      }, 1000);
      frage = setInterval(function () {
        fetch("/login/qr/" + j.token + "/stand", { credentials: "same-origin" }).then(function (r) { return r.json(); }).then(function (x) {
          if (x.fertig) { clearInterval(frage); s.querySelector(".qr-bild").innerHTML = '<div style="font-size:4rem;">✅</div><b>Hallo ' + (x.name || "") + '!</b>';
                          setTimeout(function () { location.href = x.weiter || "/"; }, 700); }
          else if (x.abgelaufen) { clearInterval(frage); }
        }).catch(function () {});
      }, 2000);
    }).catch(function () { s.querySelector(".qr-bild").textContent = "⚠️ Keine Verbindung."; });
  };
  // 23.11.2026: Kartenleser (USB, tippt die Kartennummer sehr schnell + Enter) – nur am Wandbildschirm, nicht in Eingabefeldern
  (function () {
    if (!window.KIOSK || window.__karte) { return; }
    window.__karte = true;
    var puffer = "", start = 0, letzte = 0;
    function zeigen(t, ms) {
      var m = document.getElementById("kartenMeldung");
      if (!m) { m = document.createElement("div"); m.id = "kartenMeldung"; document.body.appendChild(m); }
      m.textContent = t; m.style.display = "block"; clearTimeout(zeigen.t); zeigen.t = setTimeout(function () { m.style.display = "none"; }, ms || 2500);
    }
    // G2b (29.11.2026): Karte nicht erkannt/gesperrt/nicht lesbar → sofort die Gesichter mit PIN-Pad und Hinweis.
    // Stehen die Gesichter schon da (Anmeldeseite ohne gewählte Person), nur den Hinweis einblenden, sonst dorthin wechseln
    // (location.href geht über den Seitenwechsel ohne Neuladen).
    function rueckfall(j) {
      // Wandbildschirm mit rundem Feld (famRund in basis.html): Kreis mit den Gesichtern öffnen, Hinweis am Bogen
      if (window.rundHinweis && window.rundHinweis(j.hinweis)) { return; }
      var h = document.querySelector(".login-karte .karte-hinweis");
      if (h && !document.getElementById("grossesBild")) {
        if (j.hinweis) { h.textContent = j.hinweis; }
        h.hidden = false; h.classList.remove("neu"); void h.offsetWidth; h.classList.add("neu");
        return;
      }
      location.href = "/login?karte=1";
    }
    function anmelden(uid) {
      fetch("/login/karte", { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" },
                              body: JSON.stringify({ uid: uid }) }).then(function (r) { return r.json(); }).then(function (j) {
        if (j.rueckfall === "pin") { rueckfall(j); return; }
        // gesperrt (zu viele falsche Versuche): Restzeit länger zeigen, kein PIN-Pad
        zeigen(j.ok ? "🔓 Hallo " + j.name + "!" : (j.gesperrt ? j.fehler : "⚠️ " + j.fehler), j.gesperrt ? 6000 : 0);
        if (j.ok) { setTimeout(function () { location.href = j.weiter || "/"; }, 600); }
      }).catch(function () { zeigen("⚠️ Keine Verbindung."); });
    }
    // 29.11.2026 (Fehler: Karte bei offener PIN-Tastatur zählte als falsche PIN): Solange eine PIN-Tastatur oder ein
    // Passwortfeld der Anmeldung offen ist, wird JEDE Taste kurz (HALTEN ms) festgehalten. Kommen die Tasten schneller als
    // SCHNELL ms hintereinander (Kartenleser-Tempo, Menschen tippen nie so schnell), ist es eine Karte: die Zeichen kommen nie
    // in die PIN, ihr Enter schickt nichts ab. Sonst (Mensch) werden sie gleich danach nachgereicht. Bildschirm-Tasten
    // (Antippen) laufen nicht über Tastendrücke und bleiben unberührt.
    var SCHNELL = 40, HALTEN = 60, MIN_KARTE = 6;
    var halt = [], haltUhr = null, haltLetzte = 0, kartenEnde = 0, verworfen = "";
    function eingabe(el) { return !!el && (el.isContentEditable || /^(INPUT|TEXTAREA|SELECT)$/.test(el.tagName)); }
    function pinTasten() {
      var alle = Array.prototype.filter.call(document.querySelectorAll(".ziffern-tasten"), function (x) { return x.offsetParent; });
      return alle[alle.length - 1] || null;   // wie die Tastatur-Bedienung in basis.html: die oberste sichtbare
    }
    function schuetzen() {   // muss die Taste festgehalten werden?
      var a = document.activeElement;
      if (a && a.tagName === "INPUT" && a.type === "password") { return true; }
      return !eingabe(a) && !!pinTasten();
    }
    function nachreichen(z) {   // Menschen-Taste nachträglich wirken lassen
      var a = document.activeElement;
      if (!(a && a.tagName === "INPUT" && a.type === "password")) {
        var ev = new KeyboardEvent("keydown", { key: z.key, code: z.code, bubbles: true, cancelable: true });
        ev.__nachgereicht = true;
        ((z.ziel && z.ziel.isConnected) ? z.ziel : document.body).dispatchEvent(ev);   // → Zahlentastatur in basis.html
        a = document.activeElement;   // die Anmeldeseite setzt dabei evtl. den Fokus ins Passwortfeld (22_…)
        if (ev.defaultPrevented && !(a && a.tagName === "INPUT" && a.type === "password")) { return; }
      }
      if (a && a.tagName === "INPUT" && a.type === "password" && !a.readOnly && !a.disabled) {
        try { a.setRangeText(z.key, a.selectionStart, a.selectionEnd, "end"); } catch (x) { a.value += z.key; }
        a.dispatchEvent(new Event("input", { bubbles: true }));
      }
    }
    function freigeben() { clearTimeout(haltUhr); var l = halt; halt = []; l.forEach(nachreichen); }
    function haltAblauf() {
      if (halt.length >= MIN_KARTE) {   // Kartenleser-Tempo, aber (noch) kein Enter: nie in die PIN – kommt das Enter gleich, gilt es noch
        verworfen = halt.map(function (z) { return z.key; }).join(""); halt = []; kartenEnde = performance.now(); return;
      }
      freigeben();
    }
    function pinLeeren() {   // vor der Karten-Anmeldung: was ein Mensch vorher getippt hat, kommt weg
      var a = document.activeElement;
      if (a && a.tagName === "INPUT" && a.type === "password") { a.value = ""; }
      var tasten = pinTasten();
      if (tasten && window.ziffernNeu) { window.ziffernNeu(tasten); }
    }
    document.addEventListener("keydown", function (e) {
      if (e.__nachgereicht || e.ctrlKey || e.altKey || e.metaKey) { return; }
      var t = e.target, jetzt = e.timeStamp || performance.now();
      var zeichen = !!(e.key && e.key.length === 1 && /[0-9A-Za-z]/.test(e.key));
      if (e.isTrusted && schuetzen() && (zeichen || e.key === "Enter")) {
        if (e.key === "Enter") {
          if (halt.length >= MIN_KARTE && jetzt - haltLetzte < HALTEN) {   // Karte erkannt
            e.preventDefault(); e.stopImmediatePropagation();
            var uid = halt.map(function (z) { return z.key; }).join("");
            clearTimeout(haltUhr); halt = []; puffer = ""; verworfen = ""; kartenEnde = performance.now();
            pinLeeren(); anmelden(uid);
            return;
          }
          if (!halt.length && performance.now() - kartenEnde < 400) {   // spätes Enter einer Karte: nie die PIN abschicken
            e.preventDefault(); e.stopImmediatePropagation();
            if (verworfen) { var spaet = verworfen; verworfen = ""; pinLeeren(); anmelden(spaet); }
            return;
          }
          freigeben(); puffer = ""; return;   // Mensch: Ziffern zuerst, dann wirkt sein Enter ganz normal
        }
        e.preventDefault(); e.stopImmediatePropagation();
        if (halt.length && jetzt - haltLetzte > SCHNELL) { freigeben(); }   // Pause dazwischen: das Vorige war ein Mensch
        halt.push({ key: e.key, code: e.code, ziel: t }); haltLetzte = jetzt;
        clearTimeout(haltUhr); haltUhr = setTimeout(haltAblauf, HALTEN);
        return;
      }
      if (eingabe(t)) { puffer = ""; return; }
      if (e.key === "Enter") {
        if (puffer.length >= 6 && jetzt - start < puffer.length * 60 + 250) {
          e.preventDefault();
          anmelden(puffer);
        }
        puffer = ""; return;
      }
      if (zeichen) {
        if (jetzt - letzte > 80) { puffer = ""; start = jetzt; }
        puffer += e.key; letzte = jetzt;
      }
    }, true);
  })();

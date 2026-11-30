// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  // Schritt 177: Bildschirm-Tastatur - ganz leichtes Symbol unten rechts, Tastatur gleitet von unten herein
  (function () {
    if (window.innerWidth < 800) { return; }   // Handys haben ihre eigene Tastatur
    var stil = document.createElement("style");
    stil.textContent =
      "#tstKnopf{position:fixed;right:14px;bottom:26px;z-index:9600;width:46px;height:46px;border:none;border-radius:50%;" +
      "background:rgba(255,255,255,.18);font-size:1.5rem;line-height:46px;padding:0;margin:0;cursor:pointer;opacity:.35;" +
      "transition:opacity .2s,transform .2s;box-shadow:none}" +
      "#tstKnopf:hover,#tstKnopf.an{opacity:.9;transform:scale(1.08)}" +
      "#tstKnopf{display:none!important}" +   /* 23.11.2026 (Wunsch): Tastatur-Knopf weg – sie kommt beim Antippen eines Feldes von selbst */
      "#schonerJetztKnopf{position:fixed;right:14px;bottom:26px;z-index:9600;width:46px;height:46px;border:none;border-radius:50%;" +
      "background:rgba(255,255,255,.18);font-size:1.5rem;line-height:46px;padding:0;margin:0;cursor:pointer;opacity:.35;" +
      "transition:opacity .2s,transform .2s;box-shadow:none}#schonerJetztKnopf:hover{opacity:.9;transform:scale(1.08)}" +
      "#tastatur{position:fixed;left:50%;bottom:0;z-index:9500;width:min(920px,100vw);transform:translate(-50%,105%);" +
      "transition:transform .32s cubic-bezier(.2,.8,.3,1);background:rgba(28,30,40,.96);border-radius:16px 16px 0 0;" +
      "padding:8px 8px 10px;box-shadow:0 -6px 24px rgba(0,0,0,.35);user-select:none;-webkit-user-select:none;touch-action:manipulation}" +
      "#tastatur.offen{transform:translate(-50%,0)}" +
      /* 29.11.2026 (Papa: „nach Abbruch Tastatur seitlich im Kalender“): zugeklappt ist sie NIE sichtbar – egal welche Klassen
         übrig sind; erst nach dem Wegleiten (.32 s) unsichtbar, beim Öffnen sofort sichtbar */
      "#tastatur:not(.offen){visibility:hidden;pointer-events:none;transition:transform .32s cubic-bezier(.2,.8,.3,1),visibility 0s .32s}" +
      "#tastatur.offen{visibility:visible}" +
      /* 24.11.2026 (Wunsch „Notizen: wegen der Tastatur sehe ich nicht, was ich schreibe“): bei Fenstern auf breitem
         Bildschirm rückt das Fenster nach links und die Tastatur steht rechts daneben – beide ganz zu sehen */
      "#tastatur.neben{left:var(--tst-l,auto);right:auto;bottom:auto;top:50%;width:var(--tst-b,760px);border-radius:16px;" +
      "transform:translate(110%,-50%);box-shadow:0 8px 30px rgba(0,0,0,.45)}#tastatur.neben.offen{transform:translate(0,-50%)}" +
      "dialog.tst-links{margin-left:24px!important;margin-right:auto!important;transition:margin .25s}" +
      "#tastatur .reihe{display:flex;gap:6px;margin-bottom:6px;justify-content:center}" +
      "#tastatur button{flex:1 1 0;min-width:0;height:50px;margin:0;padding:0;border:none;border-radius:9px;background:#454a5c;" +
      "color:#fff;font-size:1.25rem;font-weight:normal;cursor:pointer;box-shadow:0 2px 0 rgba(0,0,0,.4)}" +
      "#tastatur button:active{background:#6b7290;transform:translateY(1px)}" +
      "#tastatur button.breit{flex-grow:1.6}#tastatur button.leer{flex-grow:6}" +
      "#tastatur button.sonder{background:#30344a;font-size:1rem}#tastatur button.sonder.an{background:#4f8cff}" +
      /* test003 (17.11.): Nummernblock für PIN-Felder */
      "#tastatur.nummern{width:min(380px,100vw)}#tastatur.nummern button{height:64px;font-size:1.7rem}" +
      "#tastatur.nummern button.sonder{font-size:1.4rem}#tastatur.nummern button.ok{background:#2e7d32}";
    document.head.appendChild(stil);

    // Tastenbelegung (deutsch); "~x" = Sondertaste
    var BUCHSTABEN = [
      ["1","2","3","4","5","6","7","8","9","0","ß","~weg"],
      ["q","w","e","r","t","z","u","i","o","p","ü"],
      ["a","s","d","f","g","h","j","k","l","ö","ä","~enter"],
      ["~shift","y","x","c","v","b","n","m",",",".","-","~shift"],
      ["~zeichen","@","~leer",":","~zu"]
    ];
    var ZEICHEN = [
      ["!","\"","§","$","%","&","/","(",")","=","?","~weg"],
      ["€","#","+","*","'","_",";","<",">","[","]"],
      ["{","}","\\","|","~","^","°","²","³","µ","´","~enter"],
      ["~shift","€","£","¢","¥","…","–","„","“","«","»","~shift"],
      ["~zeichen","@","~leer",":","~zu"]
    ];
    var NUMMERN = [["1","2","3"],["4","5","6"],["7","8","9"],["~weg","0","~enter"],["~zu"]];   // test003: PIN
    var NAMEN = { weg: "⌫", enter: "↵", shift: "⇧", leer: " ", zu: "✕", zeichen: "#+=" };

    var knopf = document.createElement("button");
    knopf.type = "button"; knopf.id = "tstKnopf"; knopf.title = "Bildschirm-Tastatur"; knopf.textContent = "⌨️";
    var tafel = document.createElement("div");
    tafel.id = "tastatur";
    document.body.appendChild(knopf);
    document.body.appendChild(tafel);
    // 23.11.2026 (Wunsch „Termine gehen andere nichts an“): an der Stelle der Tastatur ein Knopf, der sofort den
    // Bildschirmschoner zeigt (und dabei abmeldet – wie der normale Schoner)
    var sk = document.createElement("button");
    sk.type = "button"; sk.id = "schonerJetztKnopf"; sk.title = "Bildschirmschoner jetzt"; sk.setAttribute("aria-label", "Bildschirmschoner jetzt");
    sk.textContent = "🌙";
    sk.addEventListener("click", function (e) {
      e.stopPropagation();
      if (window.schonerJetzt && window.schonerJetzt() !== false) { return; }   // 24.11.: false = nicht auf der Woche
      try { sessionStorage.setItem("schonerDirekt", "1"); } catch (x) {}
      var weiter = function () {
        try { if (window.top === window && window.FS && FS.huelleJetzt && FS.zustand().laeuft) { FS.huelleJetzt("/woche"); return; } } catch (x) {}
        window.location.replace("/woche");
      };
      fetch("/logout", { credentials: "same-origin" }).then(weiter, weiter);
    });
    document.body.appendChild(sk);
    // 24.11.2026 (Sicherheitsnetz „komme aus dem Schoner nicht heraus“): bleibt der Schoner nach dem Power-Knopf trotzdem
    // stehen (sein Programm schläft), wird die Woche frisch geladen. In der Musik-Hülle (oberstes Fenster) nie – sonst wäre die Musik weg.
    document.addEventListener("click", function (e) {
      if (!e.target.closest || !e.target.closest("#schonerAus") || window.FS_HUELLE) { return; }
      setTimeout(function () {
        var sc = document.getElementById("schoner");
        if (!sc || sc.style.display === "none" || window.FS_HUELLE || window.__vollLaden) { return; }
        try { sessionStorage.setItem("vonOben", "1"); } catch (x) {}
        window.__vollLaden = true; window.location.replace("/woche");
      }, 2600);
    }, true);

    var gross = false, zeichen = false, ziel = null, nummern = false;
    function zahlFeld(el) {   // PIN & Co.: inputmode="numeric" bzw. Zahl-/Telefon-Feld
      return !!el && (/^(numeric|decimal|tel)$/.test(el.getAttribute("inputmode") || "") || el.type === "number" || el.type === "tel");
    }

    // in welches Feld wird getippt? (das zuletzt angetippte Text-Feld)
    function istFeld(el) {
      if (!el) { return false; }
      if (el.form && el.form.querySelector(".anmelde-tasten")) { return false; }   // 19.11.: Karte hat ihre eigene Tastatur
      if (el.tagName === "TEXTAREA") { return true; }
      return el.tagName === "INPUT" && /^(text|password|search|email|url|tel|number|)$/.test(el.type || "");
    }
    document.addEventListener("focusin", function (e) { if (istFeld(e.target)) { ziel = e.target; } });
    function feldHolen() {
      if (ziel && document.contains(ziel)) { return ziel; }
      var erstes = Array.prototype.find.call(document.querySelectorAll("main input, main textarea"), function (f) {
        return istFeld(f) && f.offsetParent !== null && !f.disabled && !f.readOnly;
      });
      ziel = erstes || null;
      return ziel;
    }

    // Tasten zeichnen (bei Umschalten neu)
    function zeichnen() {
      tafel.innerHTML = "";
      tafel.classList.toggle("nummern", nummern);
      (nummern ? NUMMERN : zeichen ? ZEICHEN : BUCHSTABEN).forEach(function (reihe) {
        var r = document.createElement("div");
        r.className = "reihe";
        reihe.forEach(function (t) {
          var k = document.createElement("button");
          k.type = "button";
          if (t.charAt(0) === "~" && t.length > 1) {
            var art = t.slice(1);
            k.dataset.art = art;
            k.textContent = NAMEN[art];
            if (nummern && art === "enter") { k.textContent = "OK"; }
            k.className = "sonder" + (nummern && art === "enter" ? " ok" : "") + (art === "leer" ? " leer" : "") +
                          (!nummern && (art === "enter" || art === "weg" || art === "shift") ? " breit" : "") +
                          ((art === "shift" && gross) || (art === "zeichen" && zeichen) ? " an" : "");
          } else {
            k.dataset.z = t;
            k.textContent = gross ? t.toUpperCase() : t;
          }
          r.appendChild(k);
        });
        tafel.appendChild(r);
      });
    }

    // Text an der Schreibmarke einsetzen bzw. löschen
    function einsetzen(feld, text) {
      try {
        var a = feld.selectionStart, e = feld.selectionEnd;
        if (a === null) { throw 0; }
        feld.setRangeText(text, a, e, "end");
      } catch (x) { feld.value += text; }                       // Felder ohne Schreibmarke (z. B. Zahl)
      feld.dispatchEvent(new Event("input", { bubbles: true }));
    }
    function loeschen(feld) {
      try {
        var a = feld.selectionStart, e = feld.selectionEnd;
        if (a === null) { throw 0; }
        if (a === e && a > 0) { a -= 1; }
        feld.setRangeText("", a, e, "end");
      } catch (x) { feld.value = feld.value.slice(0, -1); }
      feld.dispatchEvent(new Event("input", { bubbles: true }));
    }

    // Tippen: pointerdown + preventDefault, damit das Feld den Fokus behält
    tafel.addEventListener("pointerdown", function (e) {
      var k = e.target.closest("button");
      e.preventDefault();
      if (!k) { return; }
      var art = k.dataset.art, feld = feldHolen();
      if (art === "zu") { schliessen(); return; }
      if (art === "shift") { gross = !gross; zeichnen(); return; }
      if (art === "zeichen") { zeichen = !zeichen; gross = false; zeichnen(); return; }
      if (!feld) { return; }
      if (document.activeElement !== feld) { try { feld.focus({ preventScroll: true }); } catch (x) {} }
      if (art === "weg") { loeschen(feld); return; }
      if (art === "enter") {
        if (feld.tagName === "TEXTAREA") { einsetzen(feld, "\n"); return; }
        if (feld.form) { if (feld.form.requestSubmit) { feld.form.requestSubmit(); } else { feld.form.submit(); } }
        return;
      }
      einsetzen(feld, art === "leer" ? " " : (gross ? k.dataset.z.toUpperCase() : k.dataset.z));
      if (gross && !art) { gross = false; zeichnen(); }          // Großschreibung gilt nur für einen Buchstaben
    });

    // Öffnen/Schließen; das Feld wird über die Tastatur geschoben, damit nichts verdeckt ist
    // 18.11.: Fenster (<dialog>) liegen über allem – die Tastatur zieht dann mit ins Fenster, sonst bleibt sie darunter
    function heimat(feld) {
      var dlg = feld && feld.closest ? feld.closest("dialog[open]") : null, heim = dlg || document.body;
      if (tafel.parentNode !== heim) { heim.appendChild(tafel); }
      nebenStellen(dlg);
    }
    // 24.11.2026: Fenster links, Tastatur rechts daneben – nur wenn rechts genug Platz für eine bequeme Tastatur bleibt
    function nebenStellen(dlg) {
      document.querySelectorAll("dialog.tst-links").forEach(function (d) { if (d !== dlg) { d.classList.remove("tst-links"); } });
      var platz = dlg ? window.innerWidth - dlg.getBoundingClientRect().width - 24 - 40 : 0;
      var neben = !!dlg && platz >= 560;
      if (neben) {
        dlg.classList.add("tst-links");
        tafel.style.setProperty("--tst-b", Math.min(nummern ? 380 : 900, platz) + "px");
        tafel.style.setProperty("--tst-l", (24 + dlg.getBoundingClientRect().width + 20) + "px");   // direkt neben dem Fenster
      } else if (dlg) { dlg.classList.remove("tst-links"); }
      tafel.classList.toggle("neben", neben);
    }
    document.addEventListener("close", function (e) {
      if (e.target && e.target.contains && e.target !== document.body && e.target.contains(tafel)) {
        schliessen(); document.body.appendChild(tafel);
      }
    }, true);
    function oeffnen() {
      heimat(feldHolen());
      nummern = zahlFeld(feldHolen());
      zeichnen();
      nebenStellen(feldHolen() && feldHolen().closest ? feldHolen().closest("dialog[open]") : null);
      tafel.classList.add("offen"); knopf.classList.add("an");
      /* Schritt 178: Symbol bleibt unten fest stehen */
      document.body.style.paddingBottom = tafel.classList.contains("neben") ? "" : tafel.offsetHeight + "px";
      var feld = feldHolen();
      if (feld) {
        try { feld.focus({ preventScroll: true }); } catch (x) {}
        setTimeout(function () { feld.scrollIntoView({ behavior: "smooth", block: "center" }); }, 50);
      }
    }
    function schliessen() {
      // 29.11.2026: auch „neben“ weg – sonst blieb sie nur um 110 % verschoben als Streifen mitten im Bild stehen
      tafel.classList.remove("offen", "neben"); knopf.classList.remove("an");
      document.body.style.paddingBottom = "";  /* Schritt 178 */
      document.querySelectorAll("dialog.tst-links").forEach(function (d) { d.classList.remove("tst-links"); });
    }
    // 27.11.2026 (Papa: Notiz angefangen, abgebrochen – Tastatur blieb stehen): ist das Feld weg oder unsichtbar
    // (Fenster zu, entfernt, ausgeblendet), geht die Tastatur mit zu
    function feldNochDa() {
      var f = ziel, dlg = tafel.parentNode;
      if (dlg && dlg.tagName === "DIALOG" && !dlg.open) { return false; }
      return !!f && document.contains(f) && f.getClientRects().length > 0 && !f.disabled;
    }
    function aufraeumen() {
      if (!tafel.classList.contains("offen") || feldNochDa()) { return; }
      schliessen();
      if (tafel.parentNode !== document.body) { document.body.appendChild(tafel); }
    }
    document.addEventListener("pointerup", function (e) {
      if (tafel.contains(e.target)) { return; }
      setTimeout(aufraeumen, 250); setTimeout(aufraeumen, 900);   // nach dem Schließ-Effekt noch einmal
    }, true);
    setInterval(aufraeumen, 1500);   // Sicherheitsnetz (z. B. Fenster schließt sich von selbst)
    document.addEventListener("seitenwechsel", function () { setTimeout(aufraeumen, 0); });   // 29.11.2026: Seitenwechsel ohne Neuladen
    knopf.addEventListener("pointerdown", function (e) { e.preventDefault(); });   // Fokus im Feld lassen
    knopf.addEventListener("click", function () { if (tafel.classList.contains("offen")) { schliessen(); } else { oeffnen(); } });
    // test003 (17.11.): Am Pi-Bildschirm gibt es nur den Touchscreen – Tastatur erscheint von selbst, sobald ein Feld
    // angetippt wird (PIN: Nummernblock). Wechsel zwischen Text- und Zahlfeld stellt die Tastatur passend um.
    // 17.11. (NUC mit echter Tastatur): wer einmal auf der echten Tastatur tippt, bekommt die Bildschirm-Tastatur nicht
    // mehr automatisch (bleibt über ⌨️ erreichbar). Gemerkt im Browser des Kiosks.
    // 18.11. (Wunsch, am Ende nur Touch-Monitor): Tippen auf der echten Tastatur schließt die Bildschirm-Tastatur nur für
    // DIESES Feld – beim nächsten Feld kommt sie wieder (früher wurde das dauerhaft gemerkt). Passwort/PIN: immer.
    var echt = false, echtFeld = null;
    try { localStorage.removeItem("echteTastatur"); } catch (x) {}
    function anmeldeFeld(el) { return !!el && el.tagName === "INPUT" && el.type === "password"; }
    document.addEventListener("keydown", function (e) {
      if (!e.isTrusted || e.key === "Unidentified" || !istFeld(document.activeElement)) { return; }
      echtFeld = document.activeElement;
      if (tafel.classList.contains("offen") && !anmeldeFeld(echtFeld)) { schliessen(); }
    }, true);
    if (window.KIOSK) {
      document.addEventListener("focusin", function (e) {
        if ((e.target === echtFeld && !anmeldeFeld(e.target)) || !istFeld(e.target) || e.target.readOnly || e.target.disabled) { return; }
        echtFeld = null;
        ziel = e.target;
        if (!tafel.classList.contains("offen")) { oeffnen(); return; }
        heimat(e.target);
        var n = zahlFeld(e.target);
        if (n !== nummern) { nummern = n; zeichen = false; gross = false; zeichnen(); document.body.style.paddingBottom = tafel.offsetHeight + "px"; }
      });
      var auto = function () {   // Feld mit autofocus (Passwort, PIN) – auch wenn der Fokus erst nach dem Laden kommt
        var f = document.activeElement;
        if ((!echt || anmeldeFeld(f)) && istFeld(f) && !tafel.classList.contains("offen")) { ziel = f; oeffnen(); }
      };
      auto(); setTimeout(auto, 400);
    }
  })();

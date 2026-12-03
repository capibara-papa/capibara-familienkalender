// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  // Schritt 226: Text Buchstabe für Buchstabe eintippen. Der noch fehlende Rest steht unsichtbar daneben,
  //             dadurch bleibt alles an seinem Platz und nichts wackelt. Im Turbo-Modus: sofort fertig.
  function schreibmaschine(el, verzoegerung) {
    if (!el || document.documentElement.classList.contains("turbo")) { return; }
    var text = el.dataset.volltext || el.textContent.trim();
    el.dataset.volltext = text;
    clearTimeout(el.__tipp);
    el.textContent = "";
    var fertig = document.createElement("span"), rest = document.createElement("span");
    fertig.className = "tipp-fertig";
    rest.style.color = "transparent";
    rest.textContent = text;
    el.appendChild(fertig); el.appendChild(rest);
    var i = 0;
    function taste() {
      i++;
      fertig.textContent = text.slice(0, i); rest.textContent = text.slice(i);
      if (i >= text.length) { el.__tipp = setTimeout(function () { fertig.classList.add("aus"); }, 1200); return; }
      // etwas unregelmäßig wie echtes Tippen, nach einem Leerzeichen kurz länger
      el.__tipp = setTimeout(taste, (text[i - 1] === " " ? 160 : 60) + Math.random() * 70);
    }
    el.__tipp = setTimeout(taste, verzoegerung || 0);
  }
  // Anmeldeseite direkt geöffnet (nicht als Karte): Gruß ebenfalls eintippen
  document.addEventListener("DOMContentLoaded", function () {
    if (location.pathname === "/login") { schreibmaschine(document.querySelector("main h2"), 250); }
  });
  // Schritt 226: Menüpunkt der Seite, auf der man schon ist, nochmal antippen -> zurück zum Kalender
  //             (läuft vor den anderen Klick-Behandlungen, darum "true" = Fangphase)
  document.addEventListener("click", function (e) {
    var a = e.target.closest ? e.target.closest(".schiene a.sch-punkt") : null;
    if (!a || e.ctrlKey || e.metaKey || e.shiftKey) { return; }
    var pfad = new URL(a.href, location.href).pathname, hier = location.pathname;
    if (pfad === "/" || pfad === "/logout" || hier === "/woche") { return; }
    if (hier === pfad || hier.indexOf(pfad + "/") === 0) {
      e.preventDefault(); e.stopImmediatePropagation();
      try { sessionStorage.setItem("schnellRein", "1"); } catch (x) {}
      var m = document.querySelector("main");
      if (!m || !m.animate || document.documentElement.classList.contains("turbo")) { location.href = "/woche"; return; }
      m.animate([{ opacity: 1 }, { opacity: 0 }], { duration: 150, easing: "ease-in", fill: "forwards" })
        .onfinish = function () { location.href = "/woche"; };
    }
  }, true);
  window.addEventListener("pageswap", function (e) {   // Schritt 227
    try { if (e.viewTransition && sessionStorage.getItem("schnellRein")) { e.viewTransition.skipTransition(); } } catch (x) {}
  });
  // Schritt 216: Turbo umschalten (Eltern) und Seite neu laden
  // 03.12.2026 (Papa: „konnte den Turbo nicht aktivieren“): sofort sichtbar umschalten, bis zum Neuladen gesperrt,
  // Wunsch-Zustand mitschicken – ein zweiter Tipp während des Ladens schaltet nicht mehr zurück.
  var turboLaeuft = false;
  function turboUmschalten(knopf) {
    if (turboLaeuft) { return; }
    turboLaeuft = true;
    var an = !document.documentElement.classList.contains("turbo");
    document.querySelectorAll(".turbo-zeile, .wm-schalter-turbo").forEach(function (k) { k.classList.toggle("an", an); });
    var f = new FormData(); f.append("an", an ? "1" : "0");
    fetch("/turbo", { method: "POST", credentials: "same-origin", body: f, headers: { "X-Turbo": "1" } })
      .then(function () { location.reload(); }).catch(function () { location.reload(); });
  }
  window.turboUmschalten = turboUmschalten;

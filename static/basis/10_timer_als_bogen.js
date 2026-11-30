// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  // Schritt 133: Timer als Bogen im weißen Rand des Kalender-Bildes (läuft zur 12 hin ab)
  window.zeichneKopfRing = function (rest, gesamt, farbe) {  // Schritt 133/134
    return true;  // Schritt 148: kein Countdown-Ring mehr um das Bild (Zeit läuft unsichtbar weiter)
    var img = document.querySelector('header img[src^="/kopfbild"]');
    if (!img) { return false; }  // kein Bild: normale Time Timer verwenden
    var rund = img.style.borderRadius === "50%", form = rund ? "rund" : "eckig";
    var ring = document.getElementById("kopfRing");
    if (!ring || ring.dataset.form !== form) {  // Ring einmal anlegen (oder bei Formwechsel neu)
      if (ring) { ring.remove(); }
      ring = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      ring.id = "kopfRing";
      ring.dataset.form = form;
      ring.setAttribute("viewBox", "0 0 100 100");
      ring.setAttribute("aria-hidden", "true");
      var f = rund ? '<circle cx="50" cy="50" r="48" pathLength="100"' : '<rect x="2" y="2" width="96" height="96" rx="12" pathLength="100"';
      var dreh = rund ? ' transform="matrix(-1 0 0 1 100 0) rotate(-90 50 50)"' : ' transform="matrix(-1 0 0 1 100 0)"';
      ring.innerHTML = f + ' fill="none" stroke="#fff" stroke-width="5"/>' + f + ' class="bogen" fill="none" stroke-width="5"' + dreh + '/>';
      img.parentNode.insertBefore(ring, img.nextSibling);
      ring.dataset.p = "-1";
    }
    ring.style.cssText = "position:absolute; left:" + img.style.left + "; top:" + img.style.top + "; width:" + img.style.width +
                         "; height:" + img.style.height + "; z-index:2; pointer-events:none; overflow:visible;";
    var bogen = ring.querySelector(".bogen"), p = Math.max(0, Math.min(1, rest / gesamt)) * 100, alt = parseFloat(ring.dataset.p);
    bogen.style.stroke = farbe;
    // Abnehmen: 1 Sekunde gleichmäßig gleiten; Auffüllen (Bedienung): sofort voll
    bogen.style.transition = (p < alt) ? "stroke-dasharray 1s linear" : "none";
    bogen.style.strokeDasharray = p.toFixed(2) + " 100";
    ring.dataset.p = String(p);
    return true;
  };
  // Schritt 118: Time Timer zeichnen - roter Ausschnitt = verbleibende Zeit, läuft zur 12 hin ab
  window.zeichneTimeTimer = function (el, rest, gesamt) {
    if (!el) { return; }
    rest = Math.max(0, rest);
    var w = Math.min(1, rest / gesamt) * 360, r = 15, rot = "";
    if (w >= 359.9) { rot = '<circle cx="18" cy="18" r="15" fill="#e53935"/>'; }
    else if (w > 0) {
      var b = -w * Math.PI / 180, x = 18 + r * Math.sin(b), y = 18 - r * Math.cos(b);
      rot = '<path d="M18 18 L18 3 A15 15 0 ' + (w > 180 ? 1 : 0) + ' 0 ' + x.toFixed(2) + ' ' + y.toFixed(2) + ' Z" fill="#e53935"/>';
    }
    var striche = "";
    for (var i = 0; i < 12; i++) { striche += '<line x1="18" y1="2" x2="18" y2="' + (i % 3 ? 4 : 5.5) + '" stroke="#555" stroke-width="1" transform="rotate(' + (i * 30) + ' 18 18)"/>'; }
    el.innerHTML = '<svg width="38" height="38" viewBox="0 0 36 36"><circle cx="18" cy="18" r="17" fill="#fff"/>' + rot + striche +
                   '<circle cx="18" cy="18" r="2.6" fill="#666"/></svg>';
    var m = Math.floor(rest / 60), s = rest % 60;
    el.title = (el.dataset.text || "Noch") + " " + m + ":" + (s < 10 ? "0" : "") + s;
    el.classList.toggle("knapp", rest <= Math.min(30, gesamt / 4));  // kurz vor Schluss pulsieren
  };

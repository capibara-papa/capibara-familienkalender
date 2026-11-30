// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  // Schritt 146/147: Nach der Anmeldung liegt das Foto schon oben links. Während sich die Leiste
  // neu aufbaut, liegt eine ruhige Kopie genau dort; danach übernimmt das echte Bild.
  (function () {
    // Schritt 147: Lage des Kopfbildes aus dem Aufbau der Leiste (Animationen werden ignoriert)
    function kopfLage(img) {
      var kopf = document.querySelector("header"), x = 0, y = 0, e = img;
      while (e && e !== kopf) { x += e.offsetLeft; y += e.offsetTop; e = e.offsetParent; }
      var h = kopf.getBoundingClientRect();   // die Leiste selbst bewegt sich nicht, nur ihr Inhalt
      if (e !== kopf) { var r = img.getBoundingClientRect(); return { left: r.left, top: r.top, width: r.width, height: r.height }; }
      return { left: h.left + x, top: h.top + y, width: img.offsetWidth, height: img.offsetHeight };
    }
    var h = null;
    try { h = JSON.parse(sessionStorage.getItem("kopfHalten") || "null"); sessionStorage.removeItem("kopfHalten"); } catch (e) {}
    var html = document.documentElement, img = document.querySelector('header img[src^="/kopfbild"]');
    if (!h || !img) { html.classList.remove("kopf-halten"); return; }
    var z = kopfLage(img);
    var k = document.createElement("img");
    k.src = h.src; k.alt = "";
    k.style.cssText = "position:fixed; z-index:9999; pointer-events:none; object-fit:cover; box-sizing:border-box; margin:0;" +
      "left:" + z.left + "px; top:" + z.top + "px; width:" + z.width + "px; height:" + z.height + "px; border:" + h.b +
      " solid #fff; border-radius:" + h.r + ";";
    document.body.appendChild(k);
    // sobald die Leiste fertig aufgebaut ist, echtes Bild zeigen und Kopie entfernen
    setTimeout(function () {
      html.classList.remove("kopf-halten");
      requestAnimationFrame(function () { k.remove(); });
    }, 2300);
  })();

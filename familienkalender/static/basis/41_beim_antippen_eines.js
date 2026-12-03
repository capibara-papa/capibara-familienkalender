// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  (function () {
    // 1) Beim Antippen eines Kreises: Position und Größe merken
    document.querySelectorAll('.kreise a.kreis-box[href^="/login?p="]').forEach(function (a) {
      a.addEventListener("click", function () {
        var r = a.querySelector(".kreis").getBoundingClientRect();
        try { sessionStorage.setItem("kreisFlug", JSON.stringify({ x: r.left, y: r.top, w: r.width, h: r.height })); } catch (e) {}
      });
    });
    // 2) Auf der Anmeldeseite: vom gemerkten Platz zum großen Bild fliegen und wachsen
    var start = null;
    try { start = JSON.parse(sessionStorage.getItem("kreisFlug") || "null"); sessionStorage.removeItem("kreisFlug"); } catch (e) {}
    var ziel = document.getElementById("grossesBild");
    function zeigen() { document.documentElement.classList.remove("kreis-flug"); }
    if (!start || !ziel) { zeigen(); return; }
    var z = ziel.getBoundingClientRect();
    var flieger = ziel.cloneNode(true);
    flieger.removeAttribute("id");
    flieger.style.cssText += ";position:fixed;left:" + z.left + "px;top:" + z.top + "px;margin:0;z-index:250;" +
      "transform-origin:0 0;visibility:visible;" +
      "transform:translate(" + (start.x - z.left) + "px," + (start.y - z.top) + "px) scale(" + (start.w / z.width) + ");";
    document.body.appendChild(flieger);
    requestAnimationFrame(function () { requestAnimationFrame(function () {
      flieger.style.transition = "transform .7s cubic-bezier(.3,1.25,.5,1)";
      flieger.style.transform = "none";
    }); });
    setTimeout(function () { zeigen(); flieger.remove(); }, 750);
  })();

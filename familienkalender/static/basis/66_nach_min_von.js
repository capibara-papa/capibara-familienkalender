// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  (function () {
    var k = document.getElementById("aufsHandyKnopf"), f = document.getElementById("aufsHandyFenster");
    if (!k || !f || k.__an) { return; }
    k.__an = true;
    var zu = null;
    k.addEventListener("click", function () {
      document.getElementById("aufsHandyQr").textContent = "⏳"; document.getElementById("aufsHandyUrl").textContent = "";
      if (f.showModal) { f.showModal(); } else { f.setAttribute("open", ""); }
      fetch("/aufs-handy.json?pfad=" + encodeURIComponent(location.pathname)).then(function (r) { return r.json(); }).then(function (d) {
        document.getElementById("aufsHandyQr").innerHTML = d.svg;
        var s = document.querySelector("#aufsHandyQr svg");
        if (s && !s.getAttribute("viewBox") && s.getAttribute("width")) { s.setAttribute("viewBox", "0 0 " + parseFloat(s.getAttribute("width")) + " " + parseFloat(s.getAttribute("height"))); }
        document.getElementById("aufsHandyUrl").textContent = d.url;
      }).catch(function () { document.getElementById("aufsHandyQr").textContent = "⚠️ Gerade nicht möglich."; });
      clearTimeout(zu); zu = setTimeout(function () { if (f.open) { f.close(); } }, 90000);   // nach 1,5 Min. von selbst zu
    });
  })();

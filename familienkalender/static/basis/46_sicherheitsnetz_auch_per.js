// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  (function () {
    var fenster = document.getElementById("fremdLink");
    function zeigen(url) {
      var qr = document.getElementById("fremdLinkQr");
      qr.innerHTML = "";
      document.getElementById("fremdLinkText").textContent = url.length > 90 ? url.slice(0, 90) + "…" : url;
      function malen() { try { new QRCode(qr, { text: url, width: 180, height: 180, correctLevel: QRCode.CorrectLevel.M }); } catch (e) { /* egal */ } }
      if (window.QRCode) { malen(); }
      else {
        var sk = document.getElementById("qrBibliothek");
        if (!sk) { sk = document.createElement("script"); sk.id = "qrBibliothek"; sk.src = "/static/qrcode.min.js"; document.head.appendChild(sk); }
        sk.addEventListener("load", malen);
      }
      if (!fenster.open) { fenster.showModal(); }
    }
    window.fremdLinkZeigen = zeigen;
    document.addEventListener("click", function (e) {
      var a = e.target.closest && e.target.closest("a[href]");
      if (!a) { return; }
      var u; try { u = new URL(a.href, location.href); } catch (x) { return; }
      if (!/^https?:$/.test(u.protocol) || u.origin === location.origin) { return; }
      e.preventDefault(); e.stopPropagation();
      zeigen(u.href);
    }, true);
    if ("navigation" in window) {   // Sicherheitsnetz: auch per Skript nie auf eine fremde Seite wechseln
      navigation.addEventListener("navigate", function (e) {
        var u; try { u = new URL(e.destination.url); } catch (x) { return; }
        if (/^https?:$/.test(u.protocol) && u.origin !== location.origin && e.cancelable) { e.preventDefault(); zeigen(u.href); }
      });
    }
    window.open = function (url) { if (url) { zeigen(new URL(url, location.href).href); } return null; };   // kein neues Fenster
  })();

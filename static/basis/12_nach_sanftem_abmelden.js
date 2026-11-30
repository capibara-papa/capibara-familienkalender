// Aus templates/basis.html ausgelagert (Neuordnung 7c, 26.11.2026) – läuft beim vollen Laden an derselben Stelle wie früher.
  // Schritt 209: nach sanftem Abmelden - Leiste nicht einfliegen, Kreise nicht rutschen lassen, Inhalt nur ruhig verschieben
  try {
    if (sessionStorage.getItem("sanftAb")) {
      sessionStorage.removeItem("sanftAb");
      sessionStorage.removeItem("leisteEinflug");
      sessionStorage.removeItem("vonOben");
      sessionStorage.setItem("kreiseOben", "1");
      document.documentElement.classList.remove("leiste-einflug");
      document.documentElement.classList.add("sanft-ab");
    }
  } catch (e) {}

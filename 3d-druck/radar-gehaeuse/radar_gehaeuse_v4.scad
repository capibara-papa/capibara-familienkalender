// Radar-Gehäuse Version 4 (01.12.2026) = v3 + USB-Buchse der Verlängerung INNEN (Papa: „fest verbaut, nicht aus Versehen abziehbar“)
// Buchse: Maße aus dem Produktfoto geschätzt (Körper ~17 breit, ~38 lang bis Rillenende, Rillen ~8, Kabel ~4).
// Zugentlastung: Querrippe mit 9-mm-Schlitz – die Stufe des Buchsenkörpers (17 → 8) schlägt dort an.
// EINBAU: Radar, Adapter und Buchse zusammenstecken, als Einheit von oben einlegen; Lücke zwischen Buchse und Rippe
//         mit Heißkleber füllen (dann kann die Buchse keinen Millimeter vom Stecker weg).
// --- ab hier v3-Beschreibung ---
// Warum: v2 passte (mit Heißkleber), Papa: „könnte fast halb so klein/dünner sein, Anordnung ist gut“.
// v2 außen 31 × 94 × 22 mm  →  v3 außen 26 × 83 × 15 mm (ohne Laschen).
//
// Aufbau wie v2: flache Box, Boden = Montagefläche (Klebeband ODER Schrauben durch die Laschen).
//   Radar liegt vorne zwischen den Seitenwänden auf 4 hohen Auflagen DIREKT UNTER DEM DECKEL (0,3 mm Luft;
//   Papa-Wunsch 01.12.), Stifte/Kabel zeigen nach unten (≈ 10 mm Platz). Stiftleiste zum Adapter (nach hinten).
//   Adapter liegt hinten auf zwei Leisten, USB-A-Stecker schaut durch die U-Nut aus der Stirnwand.
//   Fixieren: Heißkleber (deshalb kaum Spiel und keine Halte-Stifte im Deckel).
//   Extra-Teil „winkel“: 90°-Winkel für die Monitor-Oberkante.
//
// Höhe: Wanne 16 mm, mit Deckel 17,6 mm. Heißkleber sparsam auf die Rippe, nicht großflächig auf den 0,8-mm-Boden (PLA wird ab ~60 °C weich).
// Teile: teil = "unten" | "deckel" | "winkel" | "alle". PLA/PETG, KEIN Metall-/Kohlefaser-Filament. Keine Stützen.

teil = "alle";

// ---------- Platinen ----------
radar_x   = 22.8;   // = Innenbreite: Radar (21–22) liegt direkt zwischen den Wänden
radar_y   = 16.2;   // Tasche längs (Platine 15–16)
radar_d   = 3.0;    // inkl. Lötstellen
luft_oben = 0.3;    // 01.12. Papa: Platine fast ohne Spiel direkt unter dem Deckel (Stifte für die Kabel zeigen nach unten)
wiege_h   = 14.4 - radar_d - luft_oben;   // Auflage-Höhe = innen_h − Platine − Luft (≈ 10 mm Platz für Stifte/Kabel darunter)
kabel_l   = 15.0;   // Platz zwischen Radar und Adapter
adapter_b = 15.4;   // Kanal (Platine 14–15)
adapter_l = 48.0;   // Adapter innen (inkl. Dupont-Stecker); der USB-Stecker steht außen
adapter_h = 8.0;
leiste_h  = 4.8;    // Adapter-Auflage → USB-Verlängerungs-Buchse bleibt über der Montagefläche
usb_nut   = 13.5;
stecker_oben = 10.9;
buchse_l  = 42;     // Fach für die Buchse hinter dem Adapter (Metallrand bis Rillenende ~38 + Kabelbogen)
buchse_b  = 18.4;   // Führung (Körper ~17)
rippe_y   = 30.5;   // Querrippe ab Adapter-Ende (Körper ~29 lang ab Metallrand)
rippe_schlitz = 9;  // Rillen (~8) gehen durch, der 17-mm-Körper nicht
kabel_schlitz = 5;  // Kabel ~4
achse = leiste_h + 0.8;   // Steckermitte über dem Innenboden

// ---------- Gehäuse ----------
wand = 1.6; boden = 1.6;
innen_b = radar_x;
innen_l = 0.4 + radar_y + kabel_l + adapter_l + buchse_l;   // 121,6
innen_h = 14.4;   // wie v2 ≈ 11 mm Platz unter dem Radar
deckel_d = 1.6; fenster_d = 1.0;
lippe_h = 3; lippe_d = 1.2; spiel = 0.1; nase = 0.4;
lasche_b = 10; lasche_d = 3; lasche_l = 14;
$fn = 40;

aussen_b = innen_b + 2*wand;    // 26
aussen_l = innen_l + 2*wand;    // 83,2
aussen_h = boden + innen_h;     // 15
xm = aussen_b/2;
ty0 = wand;                     // Radar-Tasche beginnt direkt an der Frontwand (Platine kann nicht vor die hinteren Stützen rutschen)
lasche_y = [6, aussen_l - 6 - lasche_l];
loch_x = [-lasche_b/2, aussen_b + lasche_b/2];

module rbox(b, l, h, r=2) { hull() for (x=[r, b-r], y=[r, l-r]) translate([x, y, 0]) cylinder(r=r, h=h); }
module langloch(d, l, h) { hull() for (y=[-(l-d)/2, (l-d)/2]) translate([0, y, 0]) cylinder(d=d, h=h); }

module lasche() {   // Seitenlasche mit Langloch 3,4 × 6 und Senkung für 3-mm-Senkkopfschraube
  difference() {
    translate([-lasche_b, 0, 0]) rbox(lasche_b + 2, lasche_l, lasche_d, 3);
    translate([-lasche_b/2, lasche_l/2, -1]) langloch(3.4, 6, lasche_d + 2);
    translate([-lasche_b/2, lasche_l/2, lasche_d - 1.6]) hull() for (y=[-1.3, 1.3]) translate([0, y, 0]) cylinder(d1=3.4, d2=6.6, h=1.61);
  }
}

module wanne() {
  difference() {
    union() {
      rbox(aussen_b, aussen_l, aussen_h);
      for (y = lasche_y) { translate([0, y, 0]) lasche(); translate([aussen_b, y + lasche_l, 0]) rotate([0, 0, 180]) lasche(); }
    }
    translate([wand, wand, boden]) cube([innen_b, innen_l, innen_h + 1]);
    // Kabel-Schlitz in der Stirnwand (von oben offen, endet 2,5 unter der Achse)
    translate([xm - kabel_schlitz/2, aussen_l - wand - 1, boden + achse - 2.5]) cube([kabel_schlitz, wand + 2, innen_h + 1]);
    // Mulde unter der Buchse (Restboden 0,8) → Buchsen bis 12 mm Dicke passen
    translate([xm - buchse_b/2, aussen_l - wand - buchse_l, boden - 0.8]) cube([buchse_b, rippe_y + 0.01, 1]);   // nur bis zur Rippe (keine Brücke)
    // Griffmulde vorne oben
    translate([xm - 5, -1, aussen_h - 1.5]) cube([10, wand + 1.5, 2]);
    // Rillen für die Rastnasen (lange Seiten)
    for (x=[wand - 0.6, wand + innen_b - 0.01], y=[aussen_l*0.32, aussen_l*0.8]) translate([x, y - 6, aussen_h - 1.5 - 0.8]) cube([0.61, 12, 1.6]);
  }
  // Radar: 4 Eck-Stützen + 2 Anschläge hinten (Mitte bleibt frei für die Kabel)
  // schmale Eck-Stützen 3,5 (quer) × 1,5 (längs) – Stifte an jeder Kante bleiben frei
  for (cx=[0, 1], cy=[0, 1]) translate([cx ? wand + innen_b - 3.5 : wand - 0.01, ty0 + (cy ? radar_y - 1.5 : -0.41), boden - 0.01]) cube([3.51, cy ? 1.6 : 1.91, wiege_h + 0.01]);   // 3,5 × 1,5; hinten 0,1 in den Anschlag hinein
  // Anschläge hinten, fest an der Wand (Lippe ist dort ausgespart); reichen bis 0,5 unter den Deckel
  for (cx=[0, 1]) translate([cx ? wand + innen_b - 4.5 : wand - 0.01, ty0 + radar_y, boden - 0.01]) cube([4.51, 1.5, innen_h - 0.5 + 0.01]);
  // Adapter-Leisten: Auflage 2,5 breit + seitliche Führung 3 mm darüber
  for (s=[-1, 1]) translate([0, aussen_l - wand - buchse_l - adapter_l, boden]) {
    translate([s > 0 ? xm + adapter_b/2 : xm - adapter_b/2 - 1.5, 0, 0]) cube([1.5, adapter_l, leiste_h + 3]);
    // Auflage endet 5 mm vor der Stirnwand: dort hängt der USB-Stecker unter die Platine
    translate([s > 0 ? xm + adapter_b/2 - 2.5 : xm - adapter_b/2, 0, 0]) cube([2.5, adapter_l - 5, leiste_h]);
  }
  // Buchsen-Fach: seitliche Führungen + Querrippe mit Schlitz (Zugentlastung)
  yb = aussen_l - wand - buchse_l;
  for (s=[-1, 1]) translate([s > 0 ? xm + buchse_b/2 : xm - buchse_b/2 - 1.5, yb + 8, boden - 0.01]) cube([1.5, rippe_y - 8, 8]);
  difference() {
    translate([wand - 0.01, yb + rippe_y, boden - 0.01]) cube([innen_b + 0.02, 2, 10.8]);   // endet 0,6 mm unter der Deckel-Lippe
    translate([xm - rippe_schlitz/2, yb + rippe_y - 1, boden + achse - rippe_schlitz/2]) cube([rippe_schlitz, 4, 20]);
  }
}

module deckel() {
  difference() {
    rbox(aussen_b, aussen_l, deckel_d);
    // Fenster über dem Radar: innen auf 1,0 mm gedünnt
    translate([wand + 2, ty0 + 2, fenster_d]) cube([radar_x - 4, radar_y - 4, deckel_d]);
  }
  translate([0, 0, deckel_d - 0.01]) {
    difference() {   // Reib-Lippe; hinten über Adapter und Stecker ausgespart
      translate([wand + spiel, wand + spiel, 0]) cube([innen_b - 2*spiel, innen_l - 2*spiel, lippe_h]);
      translate([wand + spiel + lippe_d, wand + spiel + lippe_d, -1]) cube([innen_b - 2*spiel - 2*lippe_d, innen_l - 2*spiel - 2*lippe_d, lippe_h + 2]);
      translate([xm - adapter_b/2 - 0.5, aussen_l - wand - lippe_d - 1, -1]) cube([adapter_b + 1, lippe_d + 2, lippe_h + 2]);
      // über dem Radar ausgespart (Platine reicht bis an die Seitenwände und sitzt oben)
      translate([0, wand - 1, -1]) cube([aussen_b, 0.4 + radar_y + 1.5 + 1.5, lippe_h + 2]);
    }
    for (x=[wand + spiel, wand + innen_b - spiel], y=[aussen_l*0.32, aussen_l*0.8])   // 4 Rastnasen
      translate([x, y - 4, 1.5]) rotate([-90, 0, 0]) cylinder(r=nase + 0.1, h=8, $fn=16);
    // Zunge schließt den Kabel-Schlitz bis kurz über das Kabel (Kabel ~4 → Oberkante Achse + 2,2)
    translate([xm - kabel_schlitz/2 + spiel, aussen_l - wand + spiel/2, 0]) cube([kabel_schlitz - 2*spiel, wand - spiel, innen_h - achse - 2.2]);
  }
}

module winkel() {   // 90°-Winkel für die Monitor-Oberkante; Box auf die GLATTE Unterseite schrauben
  w = aussen_b + 2*lasche_b; fuss = 30; d = 3;
  difference() {
    union() {
      translate([-lasche_b, 0, 0]) rbox(w, aussen_l, d, 3);
      translate([-lasche_b, 0, 0]) cube([d, aussen_l, fuss]);
      for (y=[0, aussen_l/2 - 1.5, aussen_l - 3]) translate([-lasche_b, y + 3, 0]) rotate([90, 0, 0])
        linear_extrude(3) polygon([[0, 0], [14, 0], [0, 14]]);
    }
    for (x=loch_x, y=lasche_y) translate([x, y + lasche_l/2, -1]) cylinder(d=2.6, h=d + 2);
  }
}

if (teil == "unten") wanne();
else if (teil == "deckel") deckel();
else if (teil == "winkel") winkel();
else { wanne(); translate([aussen_b + 30, 0, 0]) deckel(); translate([2*aussen_b + 70, 0, 0]) winkel(); }

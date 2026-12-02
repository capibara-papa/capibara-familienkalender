# 📡 Radar-Gehäuse zum Selberdrucken

> 🤖 **Offen und ehrlich:** Den Bauplan (OpenSCAD), die Druckdateien und diese Anleitung hat Claude (KI von Anthropic)
> in meinem Auftrag und nach meinen Anweisungen gebaut. Die Idee, die Wünsche und die Entscheidungen kamen von mir.
> **Lizenz:** EUPL-1.2 wie das ganze Projekt, siehe [`LIZENZEN.md`](../../LIZENZEN.md).

Ein kleines, flaches Gehäuse für das Radar **HLK-LD2410C** mit USB-Adapter **CP2102** – und die USB-Verlängerung
steckt **innen**, damit niemand das Radar aus Versehen abzieht.

| Wanne | Deckel | Monitor-Winkel (optional) |
|---|---|---|
| <img src="radar_gehaeuse_v4_unten_vorschau.png" width="220"> | <img src="radar_gehaeuse_v4_deckel_vorschau.png" width="220"> | <img src="radar_gehaeuse_v4_winkel_vorschau.png" width="220"> |

## 🖨 Welche Datei drucke ich?
| Datei | Inhalt |
|---|---|
| **`radar_gehaeuse_v4_unten_deckel.3mf`** | Wanne + Deckel auf einer Platte – jedes Teil lässt sich einzeln verschieben |
| `radar_gehaeuse_v4_alle.3mf` | dasselbe plus 90°-Winkel für die Monitor-Oberkante |
| `*.stl` | jedes Teil einzeln |
| `radar_gehaeuse_v4.scad` | Bauplan für OpenSCAD – alle Maße oben als Zahlen, leicht anpassbar |

- **Material:** PLA oder PETG. **Kein** Metall- oder Kohlefaser-Filament – das schluckt die Radarwellen!
- **Stützen:** keine nötig.
- **Maße:** außen ca. 26 × 125 × 17,6 mm (mit Deckel).

## 🔧 Einbau
1. Radar, USB-Adapter und die Buchse der USB-Verlängerung zusammenstecken.
2. Als Einheit von oben einlegen: Das Radar sitzt vorne direkt unter dem Deckel, die Stifte zeigen nach unten.
3. Die Buchse liegt hinten hinter einer Querrippe – sie kann nicht nach außen gezogen werden.
4. Die Lücke zwischen Buchse und Rippe mit etwas **Heißkleber** füllen. Sparsam: PLA wird ab ca. 60 °C weich.
5. Deckel aufdrücken (rastet ein). Befestigen mit Klebeband auf dem Boden oder mit dem Winkel am Monitor.

## ⚠️ Ehrlich gesagt
- Die Version davor (größer, Stecker außen) ist gedruckt und läuft bei uns. **Diese Version 4 ist frisch** –
  am Rechner auf Passung geprüft, der erste echte Druck steht noch aus.
- Die Maße der USB-Buchse sind von einem Produktfoto geschätzt. Passt deine nicht? In der `.scad`-Datei
  `buchse_l`, `buchse_b` und `rippe_y` anpassen.

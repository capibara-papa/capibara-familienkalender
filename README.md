# Capibara Familienkalender 📅

<p align="center">
  <img src="github_bilder/capibara_titel.png" alt="Das Capibara mit Brille hält einen Kalender mit Uhr" width="260"><br>
  <sub>🎨 Maskottchen: mit ChatGPT (KI von OpenAI) erstellt · ausgesucht von meiner Frau</sub>
</p>

**Ich kann nicht programmieren. Trotzdem hängt bei uns in der Küche ein Familienkalender, den es so nirgends zu kaufen gibt.**
Gebaut hat ihn eine KI. Ich habe gesagt, was ich will, und so lange „nee, anders“ gesagt, bis es gepasst hat.

> 🤖 **Offen und ehrlich:** Jede Zeile Code, alle Tests und die Doku hat Claude (KI von Anthropic) geschrieben –
> in meinem Auftrag und nach meinen Anweisungen. Ich habe die Ideen geliefert, alles an der Wand ausprobiert und jede
> wichtige Entscheidung selbst getroffen. Die Capibara-Bilder kommen von einer zweiten KI, ChatGPT.
> Sogar diesen Text hat Claude in meinem Namen geschrieben. Ich habe nur genickt (und zweimal gemeckert).
> **Code von Claude · Bilder von ChatGPT · Ideen, Wünsche und Entscheidungen von mir.**

> 🚧 **Stand:** Der Code ist da. Die Installationsanleitung habe ich aber noch nicht auf einem frischen Rechner
> durchgespielt – wer es ausprobiert, schreibt gern ein Issue, wenn es irgendwo hakt.


🚀 **Neu:** 🤫 Ruhe beim Essen – Monitor-Knopf hält den Bewegungsmelder still, und die Sprachausgabe ist raus → [alle Updates ganz unten](#-updates--was-ist-neu)

---

## Hallo, ich bin ein Papa 👋

Zwei Schulkinder, ein Sportverein, Elternbriefe, Geburtstage, Müllabfuhr, und keiner weiß, wer wann wo sein muss.
Ich wollte einen Kalender an der Wand, den **alle** verstehen: die Kinder, meine Frau und ich auch um 6:45 Uhr ohne Kaffee.
Alles, was ich gefunden habe, wollte ein Abo, eine Cloud oder meine Daten. Also habe ich mir einen bauen lassen.

Herausgekommen ist das hier: ein Kalender **fürs eigene Heimnetz**. Ein Touch-Bildschirm an der Wand, dazu Handy und
Browser. **Keine Cloud. Kein Abo. Keine Werbung.** Alles läuft auf einem kleinen Rechner im Haus.

---

## 📅 Zuerst mal das Wichtigste: der Kalender

<img src="github_bilder/capi_1.png" align="right" width="150" alt="Capibara mit dem Schild Familienkalender">

Das Herzstück ist die **Wochenansicht an der Wand**: eine Spalte pro Person. Gemeinsame Termine, Ferien und Feiertage
stehen direkt bei jedem mit drin – wer mag, schaltet dafür eine eigene Spalte „Familie“ dazu. Ein Blick reicht, und man weiß, wer heute zum Training muss und wer den Turnbeutel vergessen wird.

<p align="center"><img src="github_bilder/woche_gesamt.jpg" width="900" alt="Der ganze Wandbildschirm: Wochenansicht mit vier Spalten, Countdowns und Kacheln unten"><br>
<sub>So sieht der ganze Wandbildschirm aus – mit einer erfundenen Beispiel-Familie (Mama, Papa, Lena, Max). Ohne eigenes Foto sitzt ein Capibara im Namensschild.</sub></p>

- **Deine Kalender kommen mit (iCal):** Google, Outlook, iCloud, Schul- und Vereinskalender – einfach den iCal-Link
  (endet auf `.ics`) einfügen, der Rest läuft von allein. Für WEB.DE und GMX geht es per Datei-Upload.
  Für jeden Anbieter gibt es eine Schritt-für-Schritt-Hilfe direkt auf der Seite.
- **Und wieder raus:** Abo-Links, damit jeder die Familientermine auch im eigenen Handy-Kalender sieht.
- **Serien, Ferien und Feiertage** sind schon drin. Niemand muss mehr Sommerferien abtippen.
- **„Jetzt losfahren!“** – der Kalender kennt die Fahrzeit und schubst rechtzeitig.
- **Wer hat was geändert?** Ein kleiner Hinweis oben zeigt, wenn jemand einen Termin eingetragen oder verschoben hat.
- Datum wie es sich gehört: **TT.MM.JJJJ, 24 Stunden, deutsch.**

Termine eintragen geht an der Wand, am Handy oder am PC. Anmelden per **PIN, Muster, Karte oder QR-Code vom Handy**.

<p align="center"><img src="github_bilder/schoner.jpg" width="640" alt="Bildschirmschoner mit Vogelschwarm im Abendrot, unten rechts die nächsten Termine und die Uhr"><br>
<sub>Der Bildschirmschoner: ein Starenschwarm im Abendrot, unten rechts die nächsten Termine und die Uhr (Beispiel-Termine).</sub></p>

### 📷 Terminkarte abfotografieren

Der Zettel vom Arzt, von der Krankengymnastik oder vom Friseur landet sonst in der Hosentasche – und in der
Waschmaschine. Jetzt: **mit dem Handy fotografieren, fertig.** Der Kalender liest Datum und Uhrzeit selbst heraus
(auch „24. November“, „8.30 Uhr“ oder „14h30“), zeigt alle gefundenen Termine zum Prüfen an, und ein Tipp trägt sie ein –
mit Titel, Person, Dauer und Erinnerung. Termine in der Vergangenheit werden gar nicht erst angehakt. Das klappt auch
mit **PDF-Elternbriefen** und gespeicherten E-Mails. Die Texterkennung läuft **auf dem Rechner zu Hause** – das Foto
geht nicht ins Internet.

<p align="center"><img src="github_bilder/termin_scan.jpg" width="640" alt="Beispiel-Terminkarte links, rechts drei erkannte Termine auf dem Handy"><br>
<sub>Beispiel-Terminkarte → drei Termine erkannt. Echt gescannt, die Praxis ist erfunden.</sub></p>

### 🔀 Anmelden mit hüpfenden Zahlen

Kinder sind schlau: Sie schauen nicht auf die Zahlen, sie schauen auf den Finger. „Oben links, Mitte, unten rechts“ –
und schon kennen sie Papas PIN. Darum **springen die Ziffern bei jeder Anmeldung an eine andere Stelle**, und nach
jedem Fehlversuch gleich noch einmal. Wer zuschaut, sieht nur ein Fingermuster, das beim nächsten Mal nicht mehr passt.
Fettfinger-Spuren auf dem Touch-Bildschirm verraten auch nichts mehr. Wer es lieber ordentlich mag, schaltet auf
„1 2 3 · normal angeordnet“ zurück.

<p align="center"><img src="github_bilder/pin_gemischt.jpg" width="560" alt="Zweimal dieselbe PIN-Tastatur, die Ziffern stehen jedes Mal woanders"></p>

### 🪪 Oder ganz ohne PIN: die RFID-Karte

Noch schneller geht es mit einer **RFID-Karte oder einem Schlüsselanhänger**: an den kleinen Leser am Wandbildschirm
halten – piep – angemeldet. Das lieben die Kinder. Der Leser kostet ein paar Euro, kommt per USB dran und meldet sich
wie eine Tastatur, also ohne Treiber. Neue Karten lernt man in den Einstellungen mit einem Tipp an („➕ Karte anlernen“).
Gespeichert wird **nicht die Kartennummer, sondern nur eine Prüfsumme** davon. Eine verlorene Karte sperrt man mit
einem Tipp. Und falls eine Karte mal nicht erkannt wird, geht es direkt mit Gesicht und PIN weiter. Die Karte
funktioniert bewusst nur am Wandbildschirm, nicht am Handy.


### 📱 Oder mit dem Handy: QR-Code scannen

Wer sein Handy sowieso in der Hand hat, tippt am Wandbildschirm auf „📱 Mit Handy anmelden“. Dann erscheint ein
**QR-Code**. Den scannt man mit dem **eigenen** Handy (dort ist man ja schon angemeldet), tippt auf „✅ Ja, das bin
ich“ – und der Wandbildschirm meldet einen an. Keine PIN, die jemand mitlesen könnte. Der Code gilt nur
**2 Minuten** und nur einmal. Und den QR-Code gibt es nur am Wandbildschirm selbst, damit niemand von einem anderen
Gerät aus eine Anmeldung anstoßen kann.

<p align="center"><img src="github_bilder/qr_handy.jpg" width="560" alt="Links der QR-Code am Wandbildschirm, rechts das Handy mit „Ja, das bin ich“ und „Erledigt“"></p>

---

## 🧩 Die Module – alles an, alles aus

<img src="github_bilder/capi_7.png" align="right" width="140" alt="Capibara mit Schulranzen und Fußball">

Jede Familie tickt anders. Darum ist (fast) alles ein **Modul**, das man mit einem Schalter an- oder ausmacht.
Was aus ist, verschwindet komplett: aus Menüs, Leisten und der Wand. Jede Seite hat eine eigene **Hilfe-Box**,
die man wegklicken kann.

| Modul | Was es macht |
|---|---|
| ✅ **Aufgaben & Punkte** | Zimmer aufräumen, Spülmaschine, Hausaufgaben – abhaken gibt Punkte (und Konfetti). |
| ⭐ **Punkte** | Punkte für Aufgaben, Routinen und den Lernplan. Dazu Erfolge und ein gemeinsames Team-Ziel. |
| 🎁 **Belohnungen** | Punkte gegen Belohnungen eintauschen. Mit Podest, damit der Ehrgeiz nicht einschläft. |
| 🎒 **Rucksack** | Packliste, Hausaufgaben (auf Wunsch direkt aus WebUntis), Packregeln und Elternbrief-Scan. |
| 🍽 **Essen & Einkaufen** | Essensplan, Rezepte und eine gemeinsame Einkaufsliste. Das Essen steht auch im Kalender. |
| 💬 **Nachrichten** | Kurznachrichten in der Familie – „Bin gleich da“ ohne WhatsApp. |
| ⏳ **Countdowns** | Wie lange noch bis Geburtstag, Ferien, Urlaub? Als Kacheln unter dem Kalender. |
| 😊 **Stimmung des Tages** | Jeder tippt einmal am Tag, wie es ihm geht. Kleines Bläschen am Gesicht. |
| 🎵 **Musik** | MP3s, Hörspiele und Radio – direkt an der Wand. Mit Schlaf-Timer: nach einer Weile oder zu einer festen Uhrzeit ist Ruhe. |
| 🎵 **Spiel-Töne** | Selbst erzeugte Klänge beim Spielen – mit Lautstärke und Ruhezeit. Keine Tondateien, keine Cloud. |
| 🖼 **Fotos & Bildschirmschoner** | Eure Fotos, das Bild des Tages oder ruhige Szenen, wenn gerade keiner hinschaut. |
| 🕐 **Nächster Termin im Schoner** | Auch im Schoner steht klein, was als Nächstes ansteht („in 25 Min.“). |
| 👨‍👩‍👧‍👦 **Spalte „Familie“** | Auf Wunsch eine eigene Spalte für gemeinsame Termine, Ferien und Feiertage. Aus: Das steht dann direkt bei jeder Person (so nutzen wir es gerade). |
| ✅ **Karte „Erledigt“** | Die Liste der heute erledigten Aufgaben. Für das gute Gefühl. |
| 🔔 **Änderungs-Hinweis** | Zeigt, wer was im Kalender geändert hat. |
| 🎮 **Spiele** | Kommen ganz unten. Erst die Pflicht, dann das Vergnügen. 😉 |

Dazu ein paar Dinge, die einfach da sind: **Geburtstage, Müllabfuhr, Flüge mit Live-Status, Routinen, Lernplan**,
eine **Nacht-Uhr**, Erinnerungen aufs Handy über **ntfy** und die Anbindung an **Home Assistant**
(bei uns: PV-Anlage, Lichter, Bewegungsmelder).

<img src="github_bilder/capi_6.png" align="right" width="130" alt="Schlafendes Capibara im Sternenmantel">

### 🖥 Der Wandbildschirm
- Geht nachts in den **Nachtmodus** und schaltet den Monitor von selbst ab.
- Der Bildschirmschoner nimmt automatisch nur Szenen, die **den Rechner kaum belasten** (gemessen, nicht geraten).
  Gut für die Stromrechnung und den Lüfter.
- Ein **Hitze-Wächter** passt auf, dass der kleine Rechner nicht ins Schwitzen kommt.
- Kein Foto von dir hochgeladen? Dann sitzt eben ein **Capibara** in deinem Namensschild. 🦦

### 🔐 Sicherheit & Betrieb
- **Rollen für Eltern und Kinder.** Kinder dürfen abhaken, aber nicht die Einstellungen umbauen.
- **Anmeldesperre** nach zu vielen falschen PINs, Schutz gegen untergeschobene Formulare.
- **Familienfotos** sieht nur die Wand oder wer angemeldet ist.
- **Nächtliche Sicherung** auf USB-Stick, Wiederherstellung mit Probelauf.
- **Über 330 automatische Tests.** Jede Änderung lief durch zwei Prüfer-Agenten, bevor sie an die Wand durfte.

---

## 🏠 Mein Aufbau zu Hause

<img src="github_bilder/capi_3.png" align="right" width="140" alt="Capibara kuschelt mit einem Kalender">

Damit du weißt, worauf das alles wirklich läuft – hier ist mein Setup, Stück für Stück.
Nichts davon ist Pflicht: Der Kalender läuft auch auf einem alten Laptop im Browser.
Die 📸-Zeilen sind Platzhalter für Fotos, die ich noch mache.

| Teil | Was ich benutze | Wofür | Muss das sein? |
|---|---|---|---|
| 🖥 **Rechner** | Intel NUC6i5SYB (Core i5-6260U, 2 Kerne), 32 GB RAM, 500-GB-NVMe | Läuft rund um die Uhr, klein und leise | Nein – ein kleiner PC mit 4 GB RAM sollte reichen |
| 👆 **Touch-Monitor** | 27 Zoll, 1920×1080, Touch-Steuerung von ILITEK (per USB) | Der Wandbildschirm in der Küche | Nein – ohne Touch geht’s per Maus/Handy |
| 🪪 **Kartenleser** | USB-RFID-Leser „SYC ID&IC“ (für ID- und IC-Karten), meldet sich am Rechner wie eine Tastatur | Kinder halten ihre Karte/ihren Anhänger dran = angemeldet. Die Nummer wird nur verschlüsselt (als Prüfsumme) gespeichert | Nein – PIN, Muster und QR-Code gehen immer |
| 📡 **Radar** | HLK-LD2410C (24 GHz) an USB-Adapter CP2102, im selbst gedruckten Gehäuse | Merkt, ob jemand vor dem Bildschirm steht oder sitzt – weckt ihn und schaltet ihn ab | Nein – geht auch mit einem Home-Assistant-Melder oder ganz ohne |
| 💾 **USB-Stick** | 64 GB, Name „FAMILIESICH“ | Jede Nacht landet eine Sicherung darauf | Sehr empfohlen |
| 🏡 **Home Assistant** | Raspberry Pi 5 | PV-Anlage, Lichter, Bewegungsmelder auf dem Wandbildschirm | Nein |
| 📱 **ntfy** | App auf den Handys | Erinnerungen und „Jetzt losfahren!“ aufs Handy | Nein |
| 🖨 **3D-Drucker** | Bambu Lab P1S | Gehäuse für das Radar (ohne Metall-Filament!) | Nein 😉 |

📸 *Foto: der Wandbildschirm in der Küche* · 📸 *Foto: Radar im Gehäuse* · 📸 *Foto: Kartenleser mit Anhängern* · 📸 *Foto: der NUC hinter dem Monitor*

### So hängt das Radar dran
```
LD2410C            USB-Adapter CP2102
  VCC  ──────────────  5V
  GND  ──────────────  GND
  TX   ──────────────  RX     (über Kreuz!)
  RX   ──────────────  TX
```
Das Radar misst nur die **Entfernung** (bis ca. 6 m, in Zonen zu 0,75 m) – nicht links oder rechts – und sieht durch
dünne Wände. Im Kalender gibt es ein **Live-Radarbild zum Ausrichten** und eine Einstellung, **bis zu welcher Entfernung**
es reagieren soll.

🖨 **Gehäuse zum Selberdrucken:** Druckdateien (3MF/STL), OpenSCAD-Bauplan und Einbau-Anleitung liegen in
[`3d-druck/radar-gehaeuse/`](3d-druck/radar-gehaeuse/).

---

## 🐧 Betriebssystem & Software

| Was | Version bei mir |
|---|---|
| Betriebssystem | **Debian GNU/Linux 13 „trixie“** (ohne Desktop), Kernel 6.12 |
| Programmiersprache | **Python 3.13** in einer eigenen virtuellen Umgebung (`venv`) |
| Web-Gerüst | **Flask 3.1**, Flask-Login, Werkzeug |
| Webserver | **gunicorn** (2 Prozesse × 16 Threads – die Threads braucht der Live-Kanal) |
| Kalender-Import | `icalendar` + `recurring-ical-events` |
| Bilder | Pillow |
| Datenbank | **SQLite** – eine Datei, kein Datenbank-Server |
| Wandbildschirm | **Chromium** im Kiosk-Modus, gestartet von **cage** (ein Mini-Fenstersystem nur für ein Programm, Wayland) |
| Oberfläche | Jinja-Vorlagen + **reines JavaScript** (keine Frameworks, kein Build-Schritt) |

---

## 🧱 So ist es aufgebaut

**Was liegt wo?** 📁
- [`familienkalender/`](familienkalender/) – das komplette Programm: Code, Vorlagen, Bilder der Oberfläche, Tests und
  die Dienst-Dateien für den Rechner (`betrieb/`)
- [`3d-druck/`](3d-druck/) – Gehäuse zum Selberdrucken
- [`github_bilder/`](github_bilder/) – die Bilder für diese Seite
- [`LICENSE`](LICENSE) und [`LIZENZEN.md`](LIZENZEN.md) – die Lizenz und alle Fremd-Bausteine

```mermaid
flowchart LR
  subgraph NUC["🖥 Rechner zu Hause (Debian)"]
    K["Chromium-Kiosk<br/>(cage)"] -->|localhost:8000| G["gunicorn + Flask<br/>der Kalender"]
    G --- DB[("SQLite<br/>familie.db")]
    R["📡 radar_dienst.py"] -->|Stand im RAM| G
    T["⏰ Zeitpläne (systemd)<br/>iCal-Abgleich · Erinnerungen<br/>Sicherung · Wächter"] --> G
    T --> DB
  end
  H["📱 Handy / PC<br/>im Heimnetz"] -->|:8000| G
  G -->|ntfy| P["📲 Handy-Nachrichten"]
  G <-->|API| HA["🏡 Home Assistant"]
  I["📅 Google / Outlook /<br/>Schule (iCal)"] --> T
  T -->|nachts| U["💾 USB-Stick"]
```

- **Ein Programm, eine Datenbank.** Der Kalender ist eine Flask-App. Alles liegt in einer SQLite-Datei.
- **Module = Bereiche.** Jeder Bereich hat eine eigene Datei (`bereich_*.py`) und eigene Vorlagen. Ein zentrales Verzeichnis
  (`module_liste.py`) weiß, welche Module es gibt und was beim Ausschalten verschwindet.
- **Seitenwechsel ohne Neuladen.** Die Wand lädt Seiten im Hintergrund nach. Ein Live-Kanal (`/live`) meldet Änderungen
  sofort, statt alle paar Sekunden alles neu zu laden – wichtig für den kleinen Rechner.
- **Kleine Helfer als eigene Dienste** (systemd): iCal-Abgleich alle 30 Minuten, Erinnerungen jede Minute, nächtliche Sicherung,
  ein Wächter, der den Kalender bei Problemen neu startet, ein Einfrier-Wächter für die Wand, der Radar-Leser.
- **Sicherheit:** Rollen (Eltern/Kind), Anmeldesperre, Schutz gegen untergeschobene Formulare (Herkunftsprüfung + SameSite-Cookies),
  Familienfotos nur für die Wand und Angemeldete, Geheimnisse nie im Code (eigene Datei mit Rechten 600).
- **Tests:** über 340 automatische Tests (pytest) laufen gegen eine Wegwerf-Kopie – nie gegen die echten Daten.

---

## 🛠 Installation – ich nehm dich an die Hand

<img src="github_bilder/capi_8.png" align="right" width="140" alt="Capibara-Familie mit Kalender">

> ⏱ Plan etwa einen Nachmittag ein. Du brauchst keine Programmier-Kenntnisse, aber du tippst ein paar Befehle ab.
> Alles, was in `grauen Kästen` steht, kopierst du genau so in das schwarze Fenster (Terminal).
> Wo `DEINNAME` steht, setzt du deinen Benutzernamen ein.

### Schritt 1 – Rechner vorbereiten
1. Lade **Debian 13** („netinst“) von [debian.org](https://www.debian.org/download) und schreib es mit
   [balenaEtcher](https://etcher.balena.io/) auf einen USB-Stick.
2. Rechner vom Stick starten, Debian installieren. Bei der **Software-Auswahl** nur
   „SSH-Server“ und „Standard-Systemwerkzeuge“ anhaken – **keinen** Desktop.
3. Einen Benutzer anlegen (z. B. `familie`). Merk dir das Passwort.

### Schritt 2 – Programme installieren
Am Rechner anmelden (oder vom PC aus mit `ssh DEINNAME@rechner`), dann:
```bash
sudo apt update
sudo apt install -y git python3-venv sqlite3 cage chromium fonts-noto-color-emoji
```

### Schritt 3 – Den Kalender holen
```bash
mkdir -p ~/familie && cd ~/familie
git clone https://github.com/capibara-papa/capibara-familienkalender quelle
ln -s quelle/familienkalender app      # der Kalender selbst liegt im Ordner familienkalender/
python3 -m venv venv
venv/bin/pip install -r app/requirements.txt
```

### Schritt 4 – Zum ersten Mal starten
```bash
cd ~/familie/app
../venv/bin/gunicorn -w 2 --threads 16 -b 0.0.0.0:8000 wsgi_test003:app
```
Jetzt am Handy oder PC im Browser `http://<IP-des-Rechners>:8000` öffnen. Du landest bei der **Einrichtung**:
Familie anlegen, Personen, PINs, Farben. Fertig? Mit `Strg + C` im Terminal wieder stoppen.

### Schritt 5 – Als Dienst, damit er immer läuft
```bash
mkdir -p ~/.config/systemd/user
cp ~/familie/app/betrieb/user-dienste/familie.service ~/.config/systemd/user/
# in der Datei den Platzhalter /home/BENUTZER durch deinen Ordner ersetzen:
sed -i "s#/home/BENUTZER#$HOME#g" ~/.config/systemd/user/familie.service
systemctl --user daemon-reload
systemctl --user enable --now familie
sudo loginctl enable-linger $USER     # läuft auch, wenn niemand angemeldet ist
```

### Schritt 6 – Der Wandbildschirm (Kiosk)
```bash
sudo cp ~/familie/app/betrieb/system-dienste/familie-kiosk.service /etc/systemd/system/
sudo sed -i "s#BENUTZER#$USER#g" /etc/systemd/system/familie-kiosk.service
sudo systemctl daemon-reload && sudo systemctl enable --now familie-kiosk
```
Der Monitor zeigt jetzt den Kalender in Vollbild. Touch-Monitore per USB funktionieren meist sofort.

### Schritt 7 – Extras (alles freiwillig)
| Extra | So geht’s |
|---|---|
| 📅 Eigene Kalender | Im Kalender: Einstellungen → Kalender → iCal-Link einfügen. Abgleich-Dienst: `familie-sync.timer` wie in Schritt 6 einrichten |
| 💾 Nächtliche Sicherung | USB-Stick „FAMILIESICH“ nennen, `betrieb/udev/90-familie-usb.rules` nach `/etc/udev/rules.d/`, Sicherungs-Dienste aus `betrieb/system-dienste/` einschalten |
| 🪪 Kartenleser | Einfach einstecken (er meldet sich wie eine Tastatur). Im Kalender: Einstellungen → Anmeldung → „➕ Karte anlernen“ |
| 📡 Radar | `betrieb/udev/91-familie-radar.rules` nach `/etc/udev/rules.d/` (Benutzername anpassen), `sudo udevadm control --reload && sudo udevadm trigger`, dann `familie-radar.service` wie in Schritt 5. Im Kalender: Wandbildschirm → Bewegungsmelder → 📡 Radar |
| 🎮 Spiele-Controller | Mit USB-Kabel sofort. Kabellos: `sudo apt install bluez`, dann im Kalender System & Wartung → 🎮 Controller → „🔗 Koppeln“ (am Pad Share + PS halten, bis es blinkt) |
| 📲 Handy-Nachrichten | ntfy-App installieren, im Kalender unter Benachrichtigungen verbinden (mit QR-Code) |
| 🏡 Home Assistant | Langlebigen Zugangs-Token in HA erstellen und in eine Konfigurationsdatei mit Rechten 600 eintragen (Anleitung folgt – das wird vor der Veröffentlichung noch einfacher) |

### Auf eine neue Version aktualisieren
```bash
cd ~/familie/app && git pull && systemctl --user restart familie
```
Vorher am besten eine Sicherung machen (Einstellungen → Sicherung → „Jetzt sichern“).

> 🆘 Hängst du irgendwo fest? Schreib ein Issue – ganz normal, auf Deutsch. Genau so ist das ganze Projekt entstanden.

---

## 🛠 Wie das entstanden ist

<img src="github_bilder/capi_4.png" align="right" width="140" alt="Capibara schaut über einen Kalender">

Ich stehe vor der Wand und sage Sätze wie: *„Die Gefühls-Emojis verdecken das Bild zu sehr, bitte unten auf 5 Uhr
anheften.“* Die KI macht daraus einen Plan. Ein skeptischer **Prüfer-Agent** schaut drüber, dann wird gebaut und
getestet, ein **zweiter Prüfer** kontrolliert. Erst dann geht es an die Wand. Alles, was ins System eingreift
(Löschen, Netzwerk, Passwörter), passiert nur mit meinem „j“.

Ein paar Geschichten aus der Bauzeit:
- Mein Sohn hat versehentlich den Strom abgeschaltet. Das Prüfer-Team hat alle 13 Datenbanken kontrolliert: alles heil.
  Der Sohn auch.
- Beim Spielen lief der Rechner auf 90 °C. Schuld war eine Lüfterkurve im BIOS, die erst bei 78 °C anspringen wollte.
  Jetzt läuft er gemütlich um die 51 °C.
- Ich wollte ein bekanntes Arcade-Spiel 1:1 nachbauen lassen. Die KI hat abgelehnt: Name, Figuren und Grafik
  gehören jemand anderem. Herausgekommen ist der **Keks-Igel** – gleiche Spielidee, eigene Welt.

**Technik:** Python/Flask, Jinja, reines JavaScript (keine Frameworks), SQLite. Läuft als Benutzerdienst unter Linux,
die Wand ist Chromium im Kiosk-Modus. Rund 20.000 Zeilen Python und 25.000 Zeilen Vorlagen und JavaScript.

---

## 🤝 Mach mit!

<img src="github_bilder/capi_2.png" align="right" width="140" alt="Capibara mit Sonnenbrille und Daumen hoch">

Du hast eine Idee, einen Fehler gefunden oder willst ein Modul bauen? **Sehr gern!**
Du musst dafür kein Profi sein – ich bin ja auch keiner. Schreib ein Issue in normaler Sprache, so wie ich es mit der
KI mache. Pull Requests sind willkommen, gerne mit KI gebaut, solange es ehrlich dabeisteht.

Was ich mir wünsche:
- Eine **Installationsanleitung für Nicht-Techniker** (in Arbeit).
- **Englische Oberfläche** – bisher ist alles auf Deutsch.
- Mehr **Kalender-Anbieter** und neue **Module**.

---

## 🎮 Zum Schluss: die Spiele

<img src="github_bilder/capi_5.png" align="right" width="130" alt="Capibara mit Krone">

Die Kinder wissen genau, dass sie da sind: Im Bildschirmschoner auf 🎮 tippen, Spiel aussuchen, sagen wer spielt, los.
Fünf Minuten, dann ist Schluss – mit Bestenliste für die ganze Familie. Drei Lieblinge:

- **🦔 Keks-Igel** – ein Igel futtert sich durch ein Heckenlabyrinth voller Butterkekse. Früchte geben Extrapunkte.
- **🏍 LeuchtBikes** – zwei Leuchtspuren, wer zuerst die Wand küsst, hat verloren.
- **🧪 Wasser sortieren** – Farben in die richtigen Röhrchen. Klingt einfach. Ist es nicht.

**Ganz ehrlich:** Vieles davon kennst du. Labyrinth-Futtern, Lichtspuren, Mauer-Abräumen, Flipper, Schlange – das sind
Spielideen, die seit Jahrzehnten jeder nachbaut, und eine Spielidee gehört niemandem. **Code, Grafik, Figuren und Namen
sind hier komplett eigen**: Jedes Spiel wird im Programm selbst gezeichnet – kein fremdes Bild, keine fremde Figur,
kein fremder Name. Wenn dich ein Spiel an früher erinnert: genau das war der Plan.

---

## 🚀 Updates – was ist neu?

### 04.12.2026 – Psst! 🤫🔇
- 🤫 **Endlich Ruhe beim Essen!** Monitor per ⏻ aus – und er BLEIBT aus! Bisher hat der Bewegungsmelder ihn beim Abendbrot immer wieder aufgeweckt. Jetzt gilt: Knopf = Ruhe, Bewegung weckt nicht mehr, nur ein Fingertipp – und nach spätestens 3 Stunden ist alles wieder wie gewohnt. 🍽️😌
- 🔇 **Die Wand hat ausgeredet!** Die komplette Sprachausgabe fliegt raus – keine Ansagen, keine Sprech-Figur, kein Stimmen-Labor mehr. Papas Urteil: „nervt mittlerweile – LÖSCHEN“. Gesagt, getan! 💨
- 🪶 **Federleicht:** Der Kalender-Rechner hat jetzt **1,5 GB mehr Luft** im Arbeitsspeicher und **über 4 GB** weniger auf der Platte. Weniger Ballast = mehr Tempo.
- 🎵 **Die Spiel-Töne bleiben!** Punkte-Pling, Rekord-Fanfare & Co. haben jetzt ihre eigene kleine Seite: an/aus, Lautstärke, Ruhezeit – fertig.

### 03.12.2026 – Umzug in die Küche 🍳📺
- ❄️ **Neu: „Ganz ruhig“ – der Kalender als Kühlschrank-Kumpel!** 30 Sekunden niemand tippt? Zack, alle Endlos-Animationen und der Hintergrund halten an – das Bild sieht genauso schön aus, der Rechner chillt. Ein Tipp, und alles tanzt wieder. Schoner und Spiele laufen ungebremst. Ab Werk an!
- ⚡ **Turbo-Schalter reagiert sofort!** Ein Tipp – er springt um und bleibt so, auch wenn man vor Ungeduld nochmal draufhaut. 😄
- 🛠️ **Einrichtung fragt jetzt gleich:** Wie viel Leistung? Bewegungsmelder an oder aus? Fertig eingestellt ab Minute eins.
- 🕡 **Spielfenster – Feierabend für die Spiele!** Die Eltern legen fest, bis wann gespielt werden darf (z. B. 18:30) und ab wann es morgens wieder losgeht. Danach: kein 🎮, keine Spiel-Szenen im Bildschirmschoner – und ein laufendes Spiel endet binnen 30 Sekunden. Plus der Rettungsknopf **„⛔ Heute keine Spiele mehr“**. Familienfrieden per Klick!
- ✈️ **Mamas Flieger LIVE auf der Karte!** Flug-Termin antippen – das Flugzeug fliegt über die Karte und rückt alle 30 Sekunden weiter, mit Höhe, Tempo und Restkilometern. Neue Quelle [adsb.fi](https://adsb.fi/) findet das Flugzeug sogar, wenn die Lufthansa mit Geheim-Rufzeichen wie „DLH5CH“ funkt. Radar-Feeling in der Küche!
- 🧱 **Aufgeräumt bis in die Ecken:** Die ganze untere Kachelreihe ist jetzt einheitlich eckig, die Tageskästen satt und deckend auf tiefschwarzem Grund. Klare Kante!
- 🌑 **Schluss mit Milchglas!** Alle Hinweise im Bildschirmschoner – „Als Nächstes“, Aufgaben-Band, Radio-Laufband, Musik-Leiste – sind jetzt satt schwarz statt weichgezeichnet. Sieht klarer aus und die Grafik muss das Foto darunter nicht mehr dauernd verwischen. Kühler Kopf für den Rechner!
- 🖼️ **Schoner-Fotos ganz entspannt:** Die Fotos stehen jetzt ruhig (Bewegung lässt sich wieder einschalten) und werden nie größer gezogen, als sie sind – gestochen scharf statt pixelig.
- 🛡️ **Bildschirm bleibt wach, wenn der Melder schläft!** Ist der Bewegungsmelder nicht angeschlossen oder die Batterie leer, schaltet er die Wand nicht mehr aus – sobald er wieder funkt, läuft alles automatisch. Plus Warnhinweis in den Einstellungen. Ausgefuchst!

### 02.12.2026 – Akku-Sparwunder 💤🎮
- 💤 **Der Controller schläft von selbst ein!** 5 Minuten keine Taste, kein Stick – zack, Verbindung getrennt, Controller aus, Akku gerettet. PS-Taste drücken, weiter geht’s. Einstellbar: 5, 10, 15 Minuten oder nie.
- 🎚️ **Tastentest verbessert:** L2 und R2 zeigen jetzt sichtbar, wie fest du drückst.

### 01.12.2026 – butterweich & kabellos 🧈🎮
- 🔋 **Controller-Akku immer im Blick!** In der Spielleiste und unter System & Wartung → Controller steht jetzt der Ladestand – grün, gelb, und rot mit 🪫 unter 20 %. Nie wieder mitten im Bosskampf überrascht!
- 🎮 **Steuerkreuz im Cockpit!** Die Pfeiltasten sitzen jetzt unten in der Spielleiste – nichts verdeckt mehr Uhr oder Aus-Knopf. Und die Stimme spricht ab sofort ganz dezent: nur Ton, keine Einblendung mehr.
- 🏍️ **LeuchtBikes im Neon-Gitter-Look!** Pechschwarze Arena mit glühendem Raster, Lichtwände mit Schattenkante und weißem Kern, lange Leucht-Maschinen mit Radringen – und beim Crash ein Lichtring. Science-Fiction pur, mitten im Wohnzimmer!
- ⏱️ **Fair Play mit Extra-Zeit!** Wer sich mit Sternen Spielzeit dazukauft, landet in einer eigenen Bestenliste „mit Extra-Zeit“ – die normale Rangliste bleibt blitzsauber. Zwei Wettbewerbe, doppelter Ehrgeiz!
- 🛩️ **Sternen-Abwehr – das Upgrade des Jahres!** Ein nagelneuer Silberpfeil-Jäger mit Glaskanzel, blauen Triebwerksflammen und Kurvenlage (Wunsch vom Junior – und WIE cool der ist!). Dazu **drei Extra-Waffen** als leuchtende Kapseln: Doppel-Laser, Fächer und Blitzfeuer!
- 👾 **BOSS-ALARM!** Jede dritte Welle rückt das gigantische Mutterschiff an – mit Lebensbalken, Dreier-Salven und immer mehr Wut. Wer es knackt: **500 Punkte** und eine Extra-Waffe obendrauf!
- 🔥 **Selber ballern!** Neue FEUER-Taste – und am PS4-Controller X, R1 oder R2: schneller, öfter, ganz nach eigenem Takt.
- 💥 **Treffer = KATASTROPHE!** BUUMM – BÄÄHN – KRABUM – ÄCHTS! Der Bildschirm bebt, alles glüht rot, Trümmer prasseln. Kinoreif? **NÖ – besser!**
- 📊 **Die Spielleiste – Profi-Feeling für ALLE Spiele!** Links stehen jetzt Foto und Name, die ablaufende Zeit, Leben, Punkte, der **Live-Rang** („🏆 Platz 1 von 4“) und das eigene Sterne-Konto. Die Spielfläche rückt elegant daneben – nichts wird verdeckt!
- 🏗️ **Turmbau mit Stockwerken:** Jede Ebene trägt ihre Nummer, oben rechts prangt groß „EBENE 12“. Wie hoch kommst DU?
- 🆕 **Frischer Start garantiert:** Wer ein Spiel übernimmt, beginnt bei null – kein halbfertiger Turm mehr von der Vorführung.
- ✈️ **Mehrtägiger Dienst endet mit der Landung:** Am letzten Tag zeigt der Kalender jetzt „00:00–07:05“ statt „ganztägig“. Präzise wie ein Flugplan!
- 🌙 **Termine über Mitternacht – endlich glasklar!** Nachtflug 21:55 bis 07:05? Heute steht „21:55–24:00“, morgen „00:00–07:05“. Jeder Tag zeigt genau seinen Teil – an der Wand und am Handy. Perfekt für Schichtdienst und Langstrecke!
- 🔇 **Leise raus:** Wer den Schoner mit ⏻ verlässt, bekommt keinen Spruch mehr hinterher – der Lob-Spruch kommt nur noch beim echten Spielende.
- 🖨 **Radar-Gehäuse zum Selberdrucken!** Druckdatei, Bauplan und Anleitung jetzt direkt hier im Projekt – Ordner
  `3d-druck/radar-gehaeuse/`. Klein, flach, und die USB-Buchse sitzt INNEN: Abziehen aus Versehen? Unmöglich! Zu viel Liebe zum Detail? **NÖ!**
- 🔢 **Sudoku mit Röntgenblick!** Eine Zahl antippen – und ALLE gleichen Zahlen leuchten golden auf. Wo fehlt die 9 noch? Sieht man sofort! Und ist eine Zahl komplett, verschwindet sie aus der Leiste – Platz da für den Endspurt! Dazu der Fehlerzähler: ✅ 0 Fehler – wer schafft das perfekte Sudoku? Und mit 🔄 Neu starten gibt’s jederzeit ein frisches Rätsel.
- 👋 **Termine wegtippen!** Der „Als Nächstes“-Kasten im Bildschirmschoner gleitet auf einen Tipp elegant nach rechts raus – und kommt erst beim nächsten Termin zurück. Ruhe beim Zocken!
- 🔄 **Wasser sortieren mit Neustart-Knopf!** Verrannt? Ein Tipp unten rechts – frische Gläser, neues Glück. Nie wieder festhängen!
- 🧈 **Kein Zucken mehr – nie wieder!** Wenn der Kalender sich neue Termine holt, merkt man das jetzt nur noch daran,
  dass sie plötzlich da sind. Wir haben es Bild für Bild nachgemessen: vorher Zappeln, jetzt glatt wie Butter.
- 🎮 **PS4-Controller jetzt kabellos!** Share + PS drücken, „🔗 Koppeln“ tippen – fertig. Beide Sticks, Steuerkreuz,
  L2/R2 – der neue Tastentest zeigt jede Bewegung live. Und im Spielmenü leuchten die Controller-Spiele **blau**:
  Keks-Igel, LeuchtBikes, Snake, Klötzchen, Bowling & Co. Zu viel Komfort? **NÖ!**
- ⏱ **Länger zocken mit den eigenen Sternen!** Kurz vor Spielende erscheint „⭐ 1 → ⏱ +5 Min“ – ja, EIN Stern für fünf Minuten Extra-Zocken! Bezahlt wird mit
  den selbst erarbeiteten Punkten, das Familien-Team-Ziel bleibt unangetastet. Mit Tageslimit, damit noch Zeit für
  Hausaufgaben bleibt. Fair? **Total!**
- 👾 **Spiele à la carte:** Neue Seite „Spiele“ – alle auf einmal aus (Hausaufgaben-Modus!) oder jedes der 33 Spiele
  einzeln an- und abhaken. Controller-taugliche Spiele sind gleich blau markiert.
- 📚 **Lernplan zum Selbst-Planen:** Jedes Lern-Häppchen bekommt Tag, Uhrzeit, Dauer (10–60 Min.) und einen Zettel
  „was lernen“ – z. B. „Vokabeln S. 45–47“. Eigene Tests eintragen geht jetzt auch ohne WebUntis. Und Schummeln
  mit Extra-Häppchen für Punkte? Geht nicht. 😎
- 🍽 **Lange Essensnamen laufen** wie eine Leuchtreklame durch („Pfannkuchen mit Apfelmus und Zimt“ passt jetzt).
- 🌈 **Essensplan in Farbe:** jeder Wochentag hat seinen eigenen Pastellton, heute leuchtet grün.
- 🧭 **Menü bleibt, wo es hingehört:** Es klappt nicht mehr zu, wenn man eine PIN eingeben muss – und lange Wörter
  wie „Wieder-herstellung“ werden sauber getrennt statt abgeschnitten.
- 👋 **Der Capibara sagt jetzt einfach „Hallo Papa!“** – kurz, freundlich, ohne Vortrag. (Die frechen Sprüche gibt’s
  auf Wunsch per Schalter zurück.)

### 30.11.2026 – der Emoji-Urknall 🎉🤩🔥
- 😀 **Heute richtig viele & tolle Emojis eingepflegt!** Die Emoji-Auswahl ist jetzt wie beim iPhone:
  **1.898 Emojis** in 8 Kategorien – Smileys, Tiere, Essen, Aktivitäten, Reisen, Objekte, Symbole und **alle Flaggen** 🇩🇪🇦🇹🇨🇭.
  Mit **Suche auf Deutsch**: „Hund“ 🐶, „Kuchen“ 🎂, „Glück“ 🍀 – und „Kaese“ findet trotzdem den 🧀. Etwas zu viel? **NÖ!**
- 🎮 **Endlich PS4-Controller-Unterstützung dabei!** Mit Kabel sofort, kabellos per Bluetooth mit einem einzigen Knopf
  „🔗 Koppeln“. Steuerkreuz, Stick, ✕ – alle Spiele hören aufs Pad. Mit Tastentest, damit man sieht, welcher Knopf leuchtet.
  Am Anfang aus, ein Schalter unter *System & Wartung* – und los.
- 🎳 **Bowling wie in echt:** schräg werfen, am Ende abknicken = **Kurve mit Drall**, gelbe Vorschau-Linie, echte Rinne 😱.
  Mit Controller: L1/R1 halten + ✕ = Hakenwurf. Und überall fliegen Emojis: 💥✨ an den Pins, 🎳🔥⭐🤩 beim Strike.
- 🧹 Nebenbei: Die Wand lädt sich nie mehr mitten im Spiel neu – wer zockt, wird nicht gestört.

---

## 📜 Lizenz

<img src="github_bilder/capi_10.png" align="right" width="120" alt="Capibara mit Regenbogen-Kalender">

**EUPL-1.2** (Europäische Union Public Licence). Es gibt sie in einer amtlichen deutschen Fassung, sie ist auf
europäisches Recht zugeschnitten und schließt die Haftung so weit aus, wie das bei uns erlaubt ist.
Du darfst alles nutzen, ändern und weitergeben. Wer es verbessert und weitergibt, muss seine Verbesserungen
ebenfalls offenlegen – so bleibt das Projekt für alle offen.

**Alles Eigene steht unter dieser einen Lizenz:** Code, Tests, Doku, die Capibara-Bilder (erstellt mit ChatGPT)
und die 3D-Druckdateien. Ein paar fertige Fremd-Bausteine (z. B. für QR-Codes und Animationen) behalten ihre eigene,
freie Lizenz (MIT, Apache-2.0, BSD, Unicode), die mit der EUPL verträglich ist. Den Lizenztext legen wir jeweils mit bei.
Die komplette Liste steht in [`LIZENZEN.md`](LIZENZEN.md).

---
---

# 🇬🇧 English

<p align="center"><img src="github_bilder/capi_9.png" alt="Capybara with glasses" width="180"></p>

**I can’t code. Still, there’s a family calendar on our kitchen wall that you can’t buy anywhere.**
An AI built it. I told it what I wanted and kept saying “nope, different” until it was right.

> 🤖 **Full honesty:** Every line of code, all tests and the docs were written by Claude (an AI by Anthropic) –
> on my behalf and following my instructions. I brought the ideas, tested everything on the wall and made every
> important decision. The capybara pictures come from a second AI, ChatGPT. Claude even wrote this text for me.
> **Code by Claude · Pictures by ChatGPT · Ideas, wishes and decisions by me.**

**What it is:** a self-hosted family wall calendar for your home network. Touch screen on the wall, plus phone and browser.
No cloud, no subscription, no ads.

**The calendar first:** week view with one column per person (shared events show up for everyone; an extra “family” column is optional). Bring your own calendars via
**iCal** (Google, Outlook, iCloud, school and club calendars); share them back out as subscription links. Recurring
events, school and public holidays, “leave now!” travel reminders, and a small note whenever someone changes something.

**Modules you can switch on and off:** chores & points, rewards, school bag (packing list, homework, letter scan),
meals & shopping, family messages, countdowns, mood of the day, music & radio with a sleep timer, a talking wall (local voices), photos &
screensaver, and more. Plus Home Assistant integration, phone notifications via ntfy, nightly backups and 330+ tests.

**Snap the appointment card:** photograph a doctor’s or physio appointment slip (or a PDF letter from school) – the
calendar reads date and time on the computer at home, you check and add them with one tap. Nothing goes to the internet.

**RFID card:** hold a card or key fob to a cheap USB reader at the wall screen and you’re signed in. Only a hash of the
card number is stored; lost cards can be blocked.

**Signing in with jumping numbers:** the PIN pad shuffles its digits every time (and after every wrong try), so kids
watching your finger learn nothing.

**And finally, the games:** 33 mini-games in the screensaver, five minutes at a time, with a family high-score
list. Classic game ideas you’ll recognise – but the code, art, characters and names are all our own.
Favourites: **Cookie Hedgehog**, **Light Bikes** and **Water Sort**.

**Join in:** ideas, bug reports and modules are welcome – you don’t have to be a pro (I’m not either). Plain-language
issues are perfect. AI-assisted pull requests are welcome, as long as you say so.

**License:** EUPL-1.2 for everything made for this project (code, tests, docs, capybara pictures, 3D files). A few bundled third-party libraries keep their own free licenses (MIT, Apache-2.0, BSD, Unicode) – see [`LIZENZEN.md`](LIZENZEN.md). The UI is currently German only.

> 🚧 **Status:** the code is here, but the install guide hasn’t been tested on a fresh machine yet – please open an issue if something doesn’t work.

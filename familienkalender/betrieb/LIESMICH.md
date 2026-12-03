# Betriebs-Dateien

Hier liegen die Dienst-Dateien, mit denen der Kalender auf einem Linux-Rechner (getestet: Debian 13) dauerhaft läuft.
Überall, wo `BENUTZER` steht, setzt du deinen eigenen Benutzernamen ein (die Installationsanleitung im README zeigt,
wie das mit einem `sed`-Befehl geht).

| Ordner | Kommt nach | Was |
|---|---|---|
| `user-dienste/` | `~/.config/systemd/user/` | Der Kalender selbst (`familie.service`), Wächter, Kiosk-Wache, Flug-Prüfung, Code-Sicherung, Ausmeldung, Aufräumen, Radar |
| `system-dienste/` | `/etc/systemd/system/` | Wandbildschirm (Kiosk), Erinnerungen (jede Minute), Kalender-Abgleich, nächtliche Sicherung, USB-Abgleich, Sicherungs-Erinnerung |
| `skripte/` | `~/familie/` | Sicherung, Code-Sicherung, Wiederherstellen, USB nachtragen, Warten auf den Kalender |
| `udev/` | `/etc/udev/rules.d/` | `90-familie-usb.rules`: startet den USB-Abgleich, sobald der Stick „FAMILIESICH“ steckt. `91-familie-radar.rules`: Zugriff auf den Radar-Adapter (CP2102) |

Benutzer-Dienste einschalten (Beispiel):

```
cp betrieb/user-dienste/familie-aufraeumen.* ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now familie-aufraeumen.timer
```

System-Dienste brauchen `sudo` und danach `sudo systemctl daemon-reload`.

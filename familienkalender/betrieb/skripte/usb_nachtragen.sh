#!/bin/bash
# 19.11.2026: beim Start des NUC die neueste Sicherung auf den USB-Stick „FAMILIESICH“ nachtragen
# (beim Herunterfahren kann der Stick nicht mehr eingebunden werden – die Sicherung von dort kommt so trotzdem drauf).
Z=/home/BENUTZER/familie/sicherungen
U=/mnt/familie-usb/familie-sicherung
sleep 20                                            # System erst ganz hochkommen lassen
[ -e /dev/disk/by-label/FAMILIESICH ] || { echo "Kein USB-Stick – nichts zu tun."; exit 0; }
NEU=$(ls -1t "$Z"/familie_*.tar.gz 2>/dev/null | head -1)
[ -n "$NEU" ] || exit 0
mkdir -p "$U" 2>/dev/null || { echo "WARNUNG: USB-Stick nicht beschreibbar."; exit 0; }
if [ -e "$U/$(basename "$NEU")" ]; then echo "Neueste Sicherung ist schon auf dem Stick."; exit 0; fi
cp "$NEU" "$U/" && sync && echo "Nachgetragen auf USB-Stick: $(basename "$NEU")"
ls -1t "$U"/familie_*.tar.gz | tail -n +15 | xargs -r rm --
exit 0

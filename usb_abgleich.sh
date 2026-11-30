#!/bin/bash
# ZWECK:     Überträgt die Sicherungen vom Kalender-Rechner (NUC) auf den Sicherungs-USB-Stick (Bezeichnung FAMILIESICH).
#            Die Sicherungen selbst liegen immer auf dem NUC (~/familie/sicherungen, jede Nacht 03:30, 14 bleiben).
#            Kopiert wird nur, was auf dem Stick noch fehlt; auf dem Stick bleiben die 14 neuesten.
# AUFRUF:    automatisch beim Einstecken (Systemdienst familie-usb-abgleich.service, ausgelöst per udev)
#            oder über den Knopf „Jetzt auf den USB-Stick übertragen“ auf der Seite „Sicherung“.
# ERGEBNIS:  ~/familie/daten/usb_abgleich.txt (laeuft | fertig <neu> <gesamt> | kein-stick | fehler),
#            Verlauf in ~/familie/daten/usb_abgleich.log. Rückgabe 0 = ok, 3 = kein Stick, 1 = Fehler.
set -u
BASIS=$HOME/familie
QUELLE=$BASIS/sicherungen
USB=/mnt/familie-usb
ZIEL=$USB/familie-sicherung
STATUS=$BASIS/daten/usb_abgleich.txt
LOG=$BASIS/daten/usb_abgleich.log
BEHALTEN=14

melde() {
  echo "$(date '+%d.%m.%Y %H:%M:%S') $*" >> "$LOG"
  tail -n 200 "$LOG" > "$LOG.tmp" 2>/dev/null && mv "$LOG.tmp" "$LOG"
}

if [ ! -e /dev/disk/by-label/FAMILIESICH ]; then
  echo "kein-stick" > "$STATUS"
  echo "Kein Sicherungs-Stick eingesteckt."
  exit 3
fi
echo "laeuft" > "$STATUS"
for i in 1 2 3 4 5 6; do ls "$USB" >/dev/null 2>&1 && break; sleep 2; done   # automatisches Einhängen abwarten
if ! mkdir -p "$ZIEL" 2>/dev/null; then
  echo "fehler" > "$STATUS"; melde "Stick nicht beschreibbar"; echo "Der Stick ist nicht beschreibbar."; exit 1
fi

NEU=0
for f in "$QUELLE"/familie_*.tar.gz; do
  [ -e "$f" ] || continue
  b=$(basename "$f")
  [ -s "$ZIEL/$b" ] && continue
  if cp "$f" "$ZIEL/$b.tmp" && mv "$ZIEL/$b.tmp" "$ZIEL/$b"; then
    NEU=$((NEU + 1))
  else
    rm -f "$ZIEL/$b.tmp"
    echo "fehler" > "$STATUS"; melde "Kopieren von $b fehlgeschlagen (Stick voll?)"; echo "Das Kopieren ist fehlgeschlagen."; exit 1
  fi
done
sync
ls -1t "$ZIEL"/familie_*.tar.gz 2>/dev/null | tail -n +$((BEHALTEN + 1)) | xargs -r rm --
GESAMT=$(ls -1 "$ZIEL"/familie_*.tar.gz 2>/dev/null | wc -l)
echo "fertig $NEU $GESAMT" > "$STATUS"
melde "USB-Abgleich: $NEU neu übertragen, $GESAMT auf dem Stick"
echo "$NEU neue Sicherung(en) übertragen – auf dem Stick liegen jetzt $GESAMT."
exit 0

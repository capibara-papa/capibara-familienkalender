#!/bin/bash
set -e
BASIS=${FAMILIE_BASIS:-/home/BENUTZER/familie}
ZIEL=$BASIS/sicherungen
mkdir -p "$ZIEL"
STEMPEL=$(date +%Y-%m-%d_%H%M%S)
TMP=$(mktemp -d)
sqlite3 "$BASIS/daten/familie.db" ".backup '$TMP/familie.db'"
# 30.11.2026 (Prüfbericht Betrieb): nur eine heile Datenbank sichern – sonst laut abbrechen (Wächter/Journal sehen es)
PRUEF=$(sqlite3 "$TMP/familie.db" "PRAGMA integrity_check;" 2>&1 || true)
if [ "$PRUEF" != "ok" ]; then echo "FEHLER: Datenbank-Pruefung: $PRUEF – keine Sicherung angelegt"; rm -rf "$TMP"; exit 1; fi
cp "$BASIS/daten/geheim.key" "$TMP/geheim.key" 2>/dev/null || true
cp -p "$BASIS/daten/flug_zugang.json" "$TMP/flug_zugang.json" 2>/dev/null || true   # Phase E5: Flug-Zugangsschluessel
cp -p "$BASIS/daten/webuntis.json" "$TMP/webuntis.json" 2>/dev/null || true         # 30.11.2026: WebUntis-Zugang
mkdir -p "$TMP/fotos"
cp -a "$BASIS/fotos/." "$TMP/fotos/" 2>/dev/null || true
tar -czf "$ZIEL/familie_$STEMPEL.tar.gz" -C "$TMP" .
chmod 600 "$ZIEL/familie_$STEMPEL.tar.gz"
rm -rf "$TMP"
# 30.11.2026: Neustarts legen auch Sicherungen an – deshalb nur löschen, was ALT (> 14 Tage) UND nicht unter den 14 neuesten ist
ls -1t "$ZIEL"/familie_*.tar.gz | tail -n +15 | while read -r f; do [ -n "$(find "$f" -mtime +14)" ] && rm -- "$f"; done || true
echo "Sicherung erstellt: familie_$STEMPEL.tar.gz"

USB=/mnt/familie-usb
if [ "${FAMILIE_USB:-1}" = 1 ] && [ -e /dev/disk/by-label/FAMILIESICH ]; then   # FAMILIE_USB=0: Probe ohne Stick
  if ls "$USB" > /dev/null 2>&1 && mkdir -p "$USB/familie-sicherung" 2> /dev/null; then
    if cp "$ZIEL/familie_$STEMPEL.tar.gz" "$USB/familie-sicherung/"; then
      sync
      ls -1t "$USB"/familie-sicherung/familie_*.tar.gz | tail -n +15 | while read -r f; do [ -n "$(find "$f" -mtime +14)" ] && rm -- "$f"; done || true
      echo "Kopie auf USB-Stick gelegt."
    else
      echo "WARNUNG: Kopieren auf den USB-Stick ist fehlgeschlagen."
    fi
  else
    echo "WARNUNG: USB-Stick erkannt, aber nicht beschreibbar."
  fi
else
  echo "Hinweis: kein vorbereiteter USB-Stick gefunden."
fi

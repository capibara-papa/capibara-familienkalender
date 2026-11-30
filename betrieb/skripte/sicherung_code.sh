#!/bin/bash
# ZWECK:          Sichert den PROGRAMMCODE des Familienkalenders auf den USB-Stick.
# VERANTWORTUNG:  Nur Code und Einrichtung – niemals Datenbank, Schlüssel, Fotos.
#                 Getrennt von der Datensicherung (sicherung.sh), die unverändert bleibt:
#                   Daten: /mnt/familie-usb/familie-sicherung/   Code: /mnt/familie-usb/familie-code/
# ZUSAMMENSPIEL:  Aufgerufen vom Benutzer-Zeitgeber familie-code-sicherung.timer (04:00)
#                 oder von Hand. Liest ~/familie, /etc/systemd/system, /usr/local/sbin.
# GRUNDREGELN:    Sicherungsstand vor jeder größeren Änderung (Projektregel).
#
# Aufruf:  sicherung_code.sh          -> nur sichern, wenn sich etwas geändert hat
#          sicherung_code.sh --immer  -> auf jeden Fall sichern
#
# Für Tests lassen sich alle Pfade über Umgebungsvariablen umbiegen (CS_BASIS, CS_USB, …).
set -euo pipefail

BASIS=${CS_BASIS:-/home/BENUTZER/familie}
USB=${CS_USB:-/mnt/familie-usb}
USB_DEV=${CS_USB_DEV:-/dev/disk/by-label/FAMILIESICH}
SYSTEMD_DIR=${CS_SYSTEMD_DIR:-/etc/systemd/system}
SBIN_DIR=${CS_SBIN_DIR:-/usr/local/sbin}
ZIEL=$USB/familie-code
BEHALTEN=${CS_BEHALTEN:-30}

# Gemeinsame Ausschlussliste (identisch im Abholskript auf dem PC)
AUSSCHLUSS=(--ignore-case --exclude='__pycache__' --exclude='*.pyc'
            --exclude='*.db' --exclude='*.db-*' --exclude='*.key' --exclude='*.tar.gz'
            --exclude='*.jpg' --exclude='*.jpeg' --exclude='*.png' --exclude='*.webp')
VERBOTEN_MUSTER='\.(db|db-[a-z]+|key|jpe?g|png|webp|tar\.gz)$'

# Prüft, ob der vorbereitete Stick da und beschreibbar ist – sonst nichts tun.
if [ ! -e "$USB_DEV" ]; then
  echo "Hinweis: kein vorbereiteter USB-Stick gefunden, Codesicherung übersprungen."
  exit 0
fi
if ! mkdir -p "$ZIEL" 2>/dev/null; then
  echo "WARNUNG: USB-Stick erkannt, aber nicht beschreibbar."
  exit 1
fi

TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
mkdir -p "$TMP/familie" "$TMP/system/systemd" "$TMP/system/sbin"

# 1) Programmcode: feste Positivliste statt "alles außer" – neue Datenordner rutschen nie hinein.
cd "$BASIS"
shopt -s nullglob
LISTE=()
for x in app alt p[0-9]* *.py *.sh *.txt *.html *.b64; do [ -e "$x" ] && LISTE+=("$x"); done
shopt -u nullglob
tar -cf - "${AUSSCHLUSS[@]}" "${LISTE[@]}" | tar -xf - -C "$TMP/familie"

# 2) Abhängigkeiten, damit venv/ nicht gesichert werden muss.
if [ -x "$BASIS/venv/bin/pip" ]; then
  "$BASIS/venv/bin/pip" freeze > "$TMP/familie/requirements.txt"
else
  echo "Hinweis: venv nicht gefunden, requirements.txt fehlt in dieser Sicherung."
fi

# 3) Einrichtung des Systems (alles lesbar, keine Geheimnisse).
cp -a "$SYSTEMD_DIR"/familie*.service "$SYSTEMD_DIR"/familie*.timer "$TMP/system/systemd/" 2>/dev/null || true
cp -a "$HOME"/.config/systemd/user/familie* "$TMP/system/systemd/" 2>/dev/null || true
cp -a "$SBIN_DIR"/familie-* "$TMP/system/sbin/" 2>/dev/null || true
grep -E 'FAMILIESICH' /etc/fstab > "$TMP/system/fstab-zeile.txt" 2>/dev/null || true
sudo -n -l 2>/dev/null | grep NOPASSWD > "$TMP/system/sudo-rechte.txt" || true
apt-mark showmanual > "$TMP/system/apt-pakete.txt" 2>/dev/null || true

# 4) Sicherheitsprüfung: nichts Privates im Paket – sonst Abbruch ohne Sicherung.
VERBOTEN=$(cd "$TMP" && find . -type f | grep -iE "$VERBOTEN_MUSTER" | head -5 || true)
if [ -n "$VERBOTEN" ]; then
  echo "ABBRUCH: Private Dateien im Paket gefunden, nichts gesichert:"
  echo "$VERBOTEN"
  exit 1
fi

# 5) Nur sichern, wenn sich etwas geändert hat (Prüfsumme über Inhalte und Pfade).
PRUEFSUMME=$(cd "$TMP" && find . -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum | cut -c1-16)
if [ "${1:-}" != "--immer" ] && compgen -G "$ZIEL/code_*_${PRUEFSUMME}.tar.gz" > /dev/null; then
  echo "Programmcode unverändert, keine neue Codesicherung nötig."
  exit 0
fi

# 6) Erst Zwischendatei schreiben und prüfen, dann umbenennen (Schutz bei Stromausfall, exFAT).
STEMPEL=$(date +%Y-%m-%d_%H%M%S)
DATEI="$ZIEL/code_${STEMPEL}_${PRUEFSUMME}.tar.gz"
tar -czf "$DATEI.teil" -C "$TMP" .
tar -tzf "$DATEI.teil" > /dev/null
mv "$DATEI.teil" "$DATEI"
sync

# 7) Nur eigene Codesicherungen aufräumen – die Datensicherung bleibt unberührt.
ls -1t "$ZIEL"/code_*.tar.gz | tail -n +$((BEHALTEN + 1)) | xargs -r rm --
echo "Codesicherung erstellt: $(basename "$DATEI") ($(du -h "$DATEI" | cut -f1), $(tar -tzf "$DATEI" | grep -vc '/$') Dateien)"

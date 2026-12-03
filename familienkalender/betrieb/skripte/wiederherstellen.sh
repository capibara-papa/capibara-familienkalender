#!/bin/bash
# Familienkalender: Sicherung wiederherstellen
#
# Aufruf:
#   ./wiederherstellen.sh          -> zeigt alle Sicherungen (Pi und USB) zur Auswahl
#   ./wiederherstellen.sh DATEI    -> stellt genau diese Sicherung wieder her
#
# Ablauf: Sicherung pruefen -> Rueckfrage -> Dienste stoppen ->
#         Sicherheitskopie des aktuellen Stands -> Daten einspielen -> Dienste starten
set -euo pipefail

# 30.11.2026 (Prüfbericht Betrieb): Der Kalender läuft seit dem NUC-Umzug als BENUTZER-Dienst (systemctl --user).
# FAMILIE_BASIS / FAMILIE_DIENSTE=0 erlauben eine gefahrlose Probe an einer Kopie (Dienste bleiben dann unberührt).
BASIS=${FAMILIE_BASIS:-/home/BENUTZER/familie}
DIENSTE=${FAMILIE_DIENSTE:-1}
USER_DIENSTE="familie-waechter.timer familie-kioskwache.timer familie.service"
DATEN=$BASIS/daten
FOTOS=$BASIS/fotos
LOKAL=$BASIS/sicherungen
USB=/mnt/familie-usb
USB_DEV=/dev/disk/by-label/FAMILIESICH
NUTZER=BENUTZER

if [ "$(id -un)" != "$NUTZER" ]; then
  echo "Bitte als $NUTZER starten (ohne sudo davor)."
  exit 1
fi

USB_SELBST_EINGEHAENGT=0
DIENSTE_GESTOPPT=0
TMP=""

aufraeumen() {
  if [ "$DIENSTE_GESTOPPT" = 1 ]; then
    echo "Abbruch: starte die Dienste wieder ..."
    [ "$DIENSTE" = 1 ] && systemctl --user start $USER_DIENSTE || true
  fi
  if [ -n "$TMP" ]; then rm -rf "$TMP"; fi
  if [ "$USB_SELBST_EINGEHAENGT" = 1 ]; then sudo umount "$USB" 2>/dev/null || true; fi
}
trap aufraeumen EXIT

# USB-Stick nur lesend einhaengen, falls angesteckt und noch nicht eingehaengt
if [ -e "$USB_DEV" ] && ! mountpoint -q "$USB"; then
  sudo mkdir -p "$USB"
  if sudo mount -o ro "$USB_DEV" "$USB" 2>/dev/null; then
    USB_SELBST_EINGEHAENGT=1
  fi
fi

# --- Sicherung auswaehlen ---------------------------------------------------
if [ $# -ge 1 ]; then
  DATEI=$1
else
  LISTE=()
  while IFS= read -r f; do LISTE+=("$f"); done < <(
    ls -1t "$LOKAL"/familie_*.tar.gz \
           "$LOKAL"/vor_wiederherstellung_*.tar.gz \
           "$USB"/familie-sicherung/familie_*.tar.gz 2>/dev/null || true
  )
  if [ ${#LISTE[@]} -eq 0 ]; then
    echo "Keine Sicherungen gefunden."
    exit 1
  fi
  echo "Vorhandene Sicherungen (neueste zuerst):"
  i=1
  for f in "${LISTE[@]}"; do
    case "$f" in "$USB"/*) ORT="USB";; *) ORT="Pi ";; esac
    printf "%3d) [%s] %s  (%s)\n" "$i" "$ORT" "$(basename "$f")" "$(du -h "$f" | cut -f1)"
    i=$((i + 1))
  done
  read -rp "Nummer der Sicherung (nur Enter = abbrechen): " NR
  if ! [[ "$NR" =~ ^[0-9]+$ ]] || [ "$NR" -lt 1 ] || [ "$NR" -gt ${#LISTE[@]} ]; then
    echo "Abgebrochen, nichts geaendert."
    exit 0
  fi
  DATEI=${LISTE[$((NR - 1))]}
fi

if [ ! -f "$DATEI" ]; then
  echo "Datei nicht gefunden: $DATEI"
  exit 1
fi

# --- Sicherung pruefen ------------------------------------------------------
TMP=$(mktemp -d)
echo "Pruefe $(basename "$DATEI") ..."
if ! tar -xzf "$DATEI" -C "$TMP"; then
  echo "FEHLER: Das Archiv ist beschaedigt. Nichts geaendert."
  exit 1
fi
if [ ! -f "$TMP/familie.db" ]; then
  echo "FEHLER: familie.db fehlt in der Sicherung. Nichts geaendert."
  exit 1
fi
PRUEF=$(sqlite3 "$TMP/familie.db" "PRAGMA integrity_check;" 2>&1 || true)
if [ "$PRUEF" != "ok" ]; then
  echo "FEHLER: Datenbank in der Sicherung ist fehlerhaft: $PRUEF"
  exit 1
fi
ANZ_FOTOS=$(find "$TMP/fotos" -type f 2>/dev/null | wc -l)
if [ -f "$TMP/geheim.key" ]; then SCHL="ja"; else SCHL="nein"; fi
echo "Sicherung ist in Ordnung: Datenbank ok, $ANZ_FOTOS Fotos, Schluessel: $SCHL"

# --- Rueckfrage -------------------------------------------------------------
echo
echo "ACHTUNG: Der aktuelle Stand (Kalender, Aufgaben, Konten, Fotos) wird ersetzt."
echo "Vorher wird automatisch eine Sicherheitskopie des aktuellen Stands angelegt."
read -rp "Wirklich wiederherstellen? (j/n) " OK
if [ "$OK" != "j" ] && [ "$OK" != "J" ]; then
  echo "Abgebrochen, nichts geaendert."
  exit 0
fi

# --- Dienste stoppen --------------------------------------------------------
echo "Stoppe Kalender und Abgleich ..."
DIENSTE_GESTOPPT=1
if [ "$DIENSTE" = 1 ]; then systemctl --user stop $USER_DIENSTE; fi

# --- Sicherheitskopie des aktuellen Stands ----------------------------------
STEMPEL=$(date +%Y-%m-%d_%H%M%S)
VORHER="$LOKAL/vor_wiederherstellung_$STEMPEL.tar.gz"
mkdir -p "$LOKAL"
SICH=$(mktemp -d)
if [ -f "$DATEN/familie.db" ]; then
  sqlite3 "$DATEN/familie.db" ".backup '$SICH/familie.db'"
fi
cp "$DATEN/geheim.key" "$SICH/geheim.key" 2>/dev/null || true
cp -p "$DATEN/flug_zugang.json" "$SICH/flug_zugang.json" 2>/dev/null || true
cp -p "$DATEN/webuntis.json" "$SICH/webuntis.json" 2>/dev/null || true
mkdir -p "$SICH/fotos"
cp -a "$FOTOS/." "$SICH/fotos/" 2>/dev/null || true
tar -czf "$VORHER" -C "$SICH" .
chmod 600 "$VORHER"
rm -rf "$SICH"
echo "Sicherheitskopie angelegt: $(basename "$VORHER")"

# --- Daten einspielen -------------------------------------------------------
echo "Spiele Sicherung ein ..."
mkdir -p "$DATEN" "$FOTOS"
# alte Zwischendateien von SQLite entfernen, sonst koennten sie die neue DB ueberschreiben
rm -f "$DATEN/familie.db-wal" "$DATEN/familie.db-shm" "$DATEN/familie.db-journal"
cp "$TMP/familie.db" "$DATEN/familie.db.neu"
chmod 600 "$DATEN/familie.db.neu"
mv -f "$DATEN/familie.db.neu" "$DATEN/familie.db"
if [ -f "$TMP/geheim.key" ]; then
  cp "$TMP/geheim.key" "$DATEN/geheim.key"
fi
# Phase E5: Flug-Zugangsschluessel (nur fuer den Besitzer lesbar)
if [ -f "$TMP/flug_zugang.json" ]; then
  install -m 600 "$TMP/flug_zugang.json" "$DATEN/flug_zugang.json"
fi
# 30.11.2026: WebUntis-Zugang (nur fuer den Besitzer lesbar)
if [ -f "$TMP/webuntis.json" ]; then
  install -m 600 "$TMP/webuntis.json" "$DATEN/webuntis.json"
fi
if [ -d "$TMP/fotos" ]; then
  find "$FOTOS" -mindepth 1 -delete
  cp -a "$TMP/fotos/." "$FOTOS/"
fi

# --- Dienste starten --------------------------------------------------------
echo "Starte Kalender und Abgleich ..."
if [ "$DIENSTE" = 1 ]; then systemctl --user start $USER_DIENSTE; fi
DIENSTE_GESTOPPT=0
sleep 4
echo
if [ "$DIENSTE" != 1 ]; then
  echo "FERTIG (Probe ohne Dienste): $(basename "$DATEI") wurde in $BASIS eingespielt."
elif systemctl --user is-active --quiet familie.service; then
  echo "FERTIG: $(basename "$DATEI") wurde wiederhergestellt, der Kalender laeuft."
else
  echo "WARNUNG: Der Kalender-Dienst laeuft nicht. Details:"
  echo "  journalctl --user -u familie.service -n 30 --no-pager"
fi
echo "Falls du zurueck zum Stand davor willst:"
echo "  ~/familie/wiederherstellen.sh $VORHER"

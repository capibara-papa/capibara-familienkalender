#!/bin/bash
# Monitor am Kalender-Rechner an- oder ausschalten (für den Nachtmodus).
# Aufruf: monitor.sh an | aus
# Probiert nacheinander die üblichen Wege; der erste, der klappt, gewinnt und wird ausgegeben.
# 17.11.2026: zuerst wlr-randr – der Kiosk läuft mit cage (Wayland), sowohl auf dem NUC als auch zuletzt auf dem Pi.
Z="$1"
export DISPLAY=:0
export XDG_RUNTIME_DIR="/run/user/$(id -u)"
export WAYLAND_DISPLAY="${WAYLAND_DISPLAY:-wayland-0}"
AUSGANG=$(wlr-randr 2>/dev/null | awk '/^[^ ]/ {print $1; exit}')
if [ "$Z" = "aus" ]; then
  [ -n "$AUSGANG" ] && wlr-randr --output "$AUSGANG" --off 2>/dev/null && echo "wlr-randr" && exit 0   # Kiosk (cage)
  xset dpms force off 2>/dev/null && echo "xset" && exit 0                          # X11-Kiosk
  xrandr --output HDMI-1 --off 2>/dev/null && echo "xrandr" && exit 0
  cec-ctl --to 0 --standby >/dev/null 2>&1 && echo "cec" && exit 0                    # Fernseher über HDMI-CEC
  vcgencmd display_power 0 >/dev/null 2>&1 && echo "vcgencmd" && exit 0
else
  MODUS=$(cat "$HOME/familie/daten/monitor_modus" 2>/dev/null)   # 23.11.2026: gewählte Auflösung beibehalten
  [ -n "$AUSGANG" ] && [ -n "$MODUS" ] && wlr-randr --output "$AUSGANG" --on --mode "${MODUS}Hz" 2>/dev/null && echo "wlr-randr" && exit 0
  [ -n "$AUSGANG" ] && wlr-randr --output "$AUSGANG" --on 2>/dev/null && echo "wlr-randr" && exit 0
  xset dpms force on 2>/dev/null && xset s reset 2>/dev/null && echo "xset" && exit 0
  xrandr --output HDMI-1 --auto 2>/dev/null && echo "xrandr" && exit 0
  cec-ctl --to 0 --image-view-on >/dev/null 2>&1 && echo "cec" && exit 0
  vcgencmd display_power 1 >/dev/null 2>&1 && echo "vcgencmd" && exit 0
fi
echo "keiner"
exit 1

#!/usr/bin/env bash
set -euo pipefail
VNC_PORT="${VNC_PORT:-5901}"
NOVNC_PORT="${NOVNC_PORT:-6080}"

mkdir -p "$XDG_RUNTIME_DIR" "$HOME/.vnc" /output
chmod 700 "$XDG_RUNTIME_DIR" "$HOME/.vnc"

if [[ ! -s /run/secrets/vnc-password ]]; then
  echo 'Missing /run/secrets/vnc-password' >&2
  exit 1
fi
x11vnc -storepasswd "$(cat /run/secrets/vnc-password)" "$HOME/.vnc/passwd" >/dev/null 2>&1
chmod 600 "$HOME/.vnc/passwd"

Xvfb "$DISPLAY" -screen 0 1600x1200x24 +extension GLX +render -noreset -nolisten tcp \
  > /output/xvfb.log 2>&1 &
xvfb_pid=$!
for attempt in $(seq 1 100); do
  if xdpyinfo -display "$DISPLAY" >/dev/null 2>&1; then break; fi
  kill -0 "$xvfb_pid"
  sleep 0.1
done
xdpyinfo -display "$DISPLAY" >/dev/null
xset -display "$DISPLAY" s off -dpms >/dev/null 2>&1 || true

openbox --sm-disable > /output/openbox.log 2>&1 &
wm_pid=$!
x11vnc -display "$DISPLAY" -localhost -rfbport "$VNC_PORT" \
  -rfbauth "$HOME/.vnc/passwd" -forever -shared -noxdamage -repeat -xkb \
  > /output/vnc.log 2>&1 &
vnc_pid=$!
websockify --web=/usr/share/novnc "127.0.0.1:$NOVNC_PORT" "127.0.0.1:$VNC_PORT" \
  > /output/novnc.log 2>&1 &
web_pid=$!

if [[ -f /config/autostart ]]; then
  /usr/local/bin/harmony-start > /output/emulator.log 2>&1 &
fi
wait -n "$xvfb_pid" "$wm_pid" "$vnc_pid" "$web_pid"

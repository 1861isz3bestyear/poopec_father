#!/bin/sh
set -eu
cd "$(dirname "$0")"
project=$(pwd -P)
uv_bin=$(command -v uv || true)
[ -n "$uv_bin" ] || uv_bin="$HOME/.local/bin/uv"
"$uv_bin" sync --locked
unitdir="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
mkdir -p "$unitdir"
for kind in collect trade; do
cat > "$unitdir/poopec-father-$kind@.service" <<EOF
[Unit]
Description=Poopec Father $kind %i
After=network-online.target
[Service]
WorkingDirectory="$project"
ExecStart="$project/.venv/bin/botfather" $kind %i
Restart=always
RestartSec=5
UMask=0077
[Install]
WantedBy=default.target
EOF
done
cat > "$unitdir/poopec-father-report@.service" <<EOF
[Service]
Type=oneshot
WorkingDirectory="$project"
ExecStart="$project/.venv/bin/botfather" accounts %i
UMask=0077
EOF
cat > "$unitdir/poopec-father-report@.timer" <<EOF
[Timer]
OnCalendar=*-*-* *:*:00
Persistent=true
[Install]
WantedBy=timers.target
EOF
systemctl --user daemon-reload
# Stop the old trading processes before testing the deployed checkout.
systemctl --user stop 'poopec-father-trade@*.service'
"$project/.venv/bin/botfather" smoke
for src in father/oscillators/*.py; do
  name=$(basename "$src" .py)
  case "$name" in _*) continue;; esac
  unit="poopec-father-collect@$name.service"
  systemctl --user enable "$unit"
  systemctl --user restart "$unit"
done
for src in father/strategies/*.py; do
  name=$(basename "$src" .py)
  case "$name" in _*) continue;; esac
  [ -f "$name.env" ] || continue
  systemctl --user start "poopec-father-report@$name.service"
  systemctl --user enable --now "poopec-father-report@$name.timer"
  unit="poopec-father-trade@$name.service"
  systemctl --user enable "$unit"
  systemctl --user restart "$unit"
done

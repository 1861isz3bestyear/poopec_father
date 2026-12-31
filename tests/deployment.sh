#!/usr/bin/env bash
# Exercise the release scripts against a local Git remote and fake VPS services.
set -euo pipefail
project=$(pwd -P)
fixture=$(mktemp -d)
trap 'rm -rf "$fixture"' EXIT
export HOME="$fixture/home" XDG_CONFIG_HOME="$fixture/config" DEPLOY_LOG="$fixture/events"
export PATH="$fixture/bin:$PATH"
mkdir -p "$HOME" "$fixture/bin"
git init -q -b main "$fixture/origin"
cd "$fixture/origin"
mkdir -p deploy father/strategies father/oscillators
cp "$project/install.sh" .
cp "$project/deploy/vps.sh" deploy/
touch father/strategies/example.py father/oscillators/example.py
git add .
git -c user.name=CI -c user.email=ci@example.invalid commit -qm initial
initial=$(git rev-parse HEAD)
git clone -q . "$HOME/poopec_father"
touch revision-marker
git add revision-marker
git -c user.name=CI -c user.email=ci@example.invalid commit -qm release
release=$(git rev-parse HEAD)

cat > "$fixture/bin/systemctl" <<'STUB'
#!/bin/sh
echo "$*" >> "$DEPLOY_LOG"
STUB
cat > "$fixture/bin/uv" <<'STUB'
#!/bin/sh
set -eu
[ "$*" = "sync --locked" ]
mkdir -p .venv/bin
cp "$BOT_STUB" .venv/bin/botfather
STUB
export BOT_STUB="$fixture/bin/botfather"
cat > "$BOT_STUB" <<'STUB'
#!/bin/sh
[ "$*" = smoke ] || exit 2
echo smoke >> "$DEPLOY_LOG"
exit "${SMOKE_STATUS:-0}"
STUB
chmod +x "$fixture/bin/"*
cd "$HOME/poopec_father"
touch example.env
bash deploy/vps.sh "$initial"
test "$(git rev-parse HEAD)" = "$initial"
test ! -e .venv

if SMOKE_STATUS=1 bash deploy/vps.sh "$release"; then
    echo 'Failed smoke check unexpectedly allowed deployment' >&2
    exit 1
fi
test "$(git rev-parse HEAD)" = "$release"
grep -Fxq -- '--user stop poopec-father-trade@*.service' "$DEPLOY_LOG"
grep -Fxq smoke "$DEPLOY_LOG"
if grep -Eq -- '--user (start|enable|restart) ' "$DEPLOY_LOG"; then
    echo 'Service activation occurred despite smoke failure' >&2
    exit 1
fi

: > "$DEPLOY_LOG"
bash deploy/vps.sh "$release"
grep -Fxq smoke "$DEPLOY_LOG"
grep -Fxq -- '--user restart poopec-father-trade@example.service' "$DEPLOY_LOG"
grep -Fxq -- '--user restart poopec-father-collect@example.service' "$DEPLOY_LOG"
grep -Fxq -- '--user enable --now poopec-father-report@example.timer' "$DEPLOY_LOG"
test -s "$XDG_CONFIG_HOME/systemd/user/poopec-father-trade@.service"

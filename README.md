# Poopec Father

BTCUSDT trading on three dedicated Bybit unified accounts. Strategy plugins supply the side and an optional entry check. Every strategy uses the same executor derived from poopec_prequel, with a durable pending intent before submission, deterministic order links, one-way 1× positions, quantity and price rounding, attached SL/TP, fill reconciliation and protection. Weekday entry checks use UTC for Prequel and Poopec 2. Poopec 3 also applies its New York session. Reconciliation runs continuously.

## Install and operate

On a Debian 13 VPS, log in over SSH as the deployment user and prepare its systemd user session and checkout:

    sudo apt-get update
    sudo apt-get install -y ca-certificates curl git util-linux
    sudo loginctl enable-linger "$(id -un)"
    systemctl --user show-environment >/dev/null
    installer=$(mktemp)
    curl -LsSf https://astral.sh/uv/install.sh -o "$installer" && sh "$installer"
    rm -f "$installer"
    export PATH="$HOME/.local/bin:$PATH"
    git clone --branch main https://github.com/1861isz3bestyear/poopec_father.git "$HOME/poopec_father"
    cd "$HOME/poopec_father"

For a private repository, configure read access for this user before cloning. uv installs the project's pinned Python version during sync.

    uv sync --locked
    uv run --locked python -m pytest -q
    uv run --locked botfather modules
    uv run --locked botfather clock

Copy account.env.example to prequel.env, poopec_2.env and poopec_3.env. Use a distinct dedicated BTCUSDT account per file and restrict permissions with chmod 600. Demo is the default. Set BYBIT_ENVIRONMENT=mainnet explicitly for a mainnet account. Set trade sizing and protection in a private <strategy>.json copied from config.json. The shared defaults are a 1000 USDT notional cap, 1.3% SL and 1.8% TP. Account identity and risk configuration are bound to the execution journal on first run.

    uv run --locked botfather accounts
    uv run --locked botfather accounts prequel
    ./install.sh

The installer starts oscillator collection and starts trading for every strategy with a populated env file. Account enrollment requires a flat BTCUSDT position. User services require an active user systemd instance (enable lingering for unattended operation). Set up VPS NTP using timedatectl or run botfather clock --enable-ntp with the necessary system permission. Bybit signing also calibrates independently to the public exchange time every five minutes. The clock command reports round-trip latency and Bybit minus VPS time in milliseconds.

## Signals and persistence

- Prequel uses Bybit linear BTCUSDT top-50 bid share of resting notional. Above 60 is long, below 40 is short. Both boundaries are neutral. A WebSocket collector rebuilds depth from snapshots and deltas, recording each update with exchange and receipt times. Books older than ten seconds cannot open a trade.
- Poopec 2 needs the five-minute OKX 25-observation margin-loan z-score outside ±1.5 (negative long), a retest of either extreme of the preceding five elapsed hours, and Wilder RSI(14) strictly inside (35,65). It preloads up to 1000 spot bars and the OKX ratio history, and checks continuity. Deribit BTC exposure ranks the two largest qualifying actual strikes per side using the GEX calculation. Hourly levels must be available. The planned rounded TP must clear the nearest directional strike by at least $100 on the entry side. A failed check blocks submission and leaves TP untouched.
- Poopec 3 follows the predecessor's New York opening profile and two-bar failed-auction setup. The calculation loads 48 hours of closed hourly bars, the overnight minute profile, and the required aggregate-trade history before issuing a signal.
- Independent workers also persist Prequel's hourly Bitget growth momentum and optional retest. They do not vote on entries. Candle workers run on source boundaries. Missing Poopec 2 data is retried during the slot. Workers restart independently after failures.

The default persistent directory is ~/.local/state/poopec_father. observations.sqlite retains oscillator values in WAL mode. Per-account SQLite files hold execution and performance history. Back up this directory and monitor free disk space, particularly for full-frequency depth observations.

## Account reporting

The install creates a one-minute systemd sampling timer per configured account. The accounts command also takes a current sample. Each line is a separate account's JSON. Performance starts at enrollment, using opening USDT equity and subsequent unified-account USDT transfers. The output shows cash contributions, wallet balance, equity, net P&L, flow-adjusted return and drawdown, flat-to-flat win rate, and the USDT difference versus investing the same capital in BTC spot. Spot conversion uses the most recent closed one-minute candle. Daily Sharpe uses completed UTC days, a zero risk-free rate and 365-day annualization. Insufficient history produces null. Sampled drawdown can miss intraminute lows. Use dedicated one-way, USDT-funded accounts without other positions or activity. Historical deposits before enrollment are represented by opening equity.

## Add a module and deploy

Add father/oscillators/<name>.py with a run() function. It owns its source cadence, history preload and freshness validation, and calls father.store.publish(source, unix_event_seconds, json_value) when an observation arrives. Add father/strategies/<name>.py with direction(now) returning +1, 0 or -1. An optional confirm(reference_price, planned_target) returns a boolean. Strategy modules read the latest observations and check freshness. All order placement, recovery and protection stay in the shared executor.

Commit the module and its pytest coverage. The CLI discovers modules by filename. On the VPS, git pull --ff-only and ./install.sh install and restart discovered workers. A new strategy starts when its matching local env file exists.

GitHub Actions runs the locked Python suite and deployment fixture in Debian 13 containers before deploying main. For automatic deployment, set repository variables VPS_HOST, VPS_USER and optionally VPS_PORT, and secrets VPS_SSH_KEY and VPS_KNOWN_HOSTS. Authorize the matching SSH public key for VPS_USER and populate VPS_KNOWN_HOSTS with the independently verified server host key (use [host]:port for a custom port). The VPS deployment script checks the tested revision, fast-forwards the existing checkout and invokes the installer. Exchange keys remain in the private VPS env files.

## VPS startup smoke tests

After updating the checkout and syncing dependencies, the installer stops the old trading services and runs `uv run --locked botfather smoke` on the VPS. It checks every discovered strategy with a corresponding .env file, including empty files. All configured accounts must pass before the installer starts trading services. A failure exits deployment with a nonzero status and leaves those services stopped. Correct the account settings and rerun ./install.sh. An installation with no strategy env files runs collectors only.

The probes authenticate with each file's credentials on its selected Bybit environment, verify a writable key with derivatives Order and Position permissions, and read the unified wallet, BTCUSDT instrument, ticker, position and open orders. The fleet check also detects duplicate accounts. Each trade process repeats its own account check on startup, including systemd restarts and manual launches. To diagnose one account, run `uv run --locked botfather smoke prequel` on the VPS. Smoke tests use read-only API calls.

"""BTC perpetual adaptation of the two failed auctions in the transcript."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from math import floor, isfinite
from zoneinfo import ZoneInfo

from requests import RequestException

from poopec_2.option_levels import levels

NY = ZoneInfo("America/New_York")
STEP = 300_000
BASE = "https://fapi.binance.com/fapi/v1/"


@dataclass(frozen=True)
class Observation:
    sample: datetime
    reason: str
    direction: str | None = None
    net_gex: float | None = None

    def side(self, now):
        if self.sample <= now < self.sample + timedelta(minutes=5) and in_session(now):
            return self.direction
        return None


def in_session(now):
    local = now.astimezone(NY)
    return local.weekday() < 5 and 570 <= local.hour * 60 + local.minute < 660


def request(session, endpoint, **params):
    response = session.get(BASE + endpoint, params={"symbol": "BTCUSDT", **params}, timeout=10)
    response.raise_for_status()
    return response.json()


def candles(session, interval, step, end, count):
    rows = request(session, "klines", interval=interval, limit=count, endTime=end-1)
    if [r[0] for r in rows] != list(range(end-count*step, end, step)):
        raise ValueError("Incomplete BTCUSDT candle history")
    return rows


def context(session, opening):
    # Compare successive 24h ranges using closed hourly bars.
    hour = opening // 3600000 * 3600000
    rows = candles(session, "1h", 3600000, hour, 48)
    ranges = [(max(float(r[2]) for r in day), min(float(r[3]) for r in day))
              for day in (rows[:24], rows[24:])]
    (h0, l0), (h1, l1) = ranges
    sign = 1 if h1 > h0 and l1 > l0 else -1 if h1 < h0 and l1 < l0 else 0
    if not sign:
        return None
    # Overnight profile from midnight NY to the open, using minute-volume bins.
    minutes = candles(session, "1m", 60000, opening, 570)
    highs = [float(r[2]) for r in minutes]
    lows = [float(r[3]) for r in minutes]
    peak = highs.index(max(highs)) if sign == 1 else lows.index(min(lows))
    if peak == 0:
        return None
    anchor = min(lows[:peak]) if sign == 1 else max(highs[:peak])
    extreme = highs[peak] if sign == 1 else lows[peak]
    span = abs(extreme-anchor)
    width = max(0.1, (max(highs)-min(lows))/100)
    bins = defaultdict(float)
    for row in minutes:
        price = sum(map(float, row[2:5])) / 3
        bins[floor(price/width)] += float(row[5])
    lo = hi = max(bins, key=bins.get)
    amount = bins[lo]
    target = sum(bins.values()) * .70
    while amount < target:
        if bins.get(lo-1, 0) >= bins.get(hi+1, 0) and lo > min(bins) or hi >= max(bins):
            lo -= 1
            amount += bins.get(lo, 0)
        else:
            hi += 1
            amount += bins.get(hi, 0)
    near = extreme-sign*.705*span
    far = extreme-sign*.886*span
    if span <= 0 or (near >= lo*width if sign == 1 else near <= (hi+1)*width):
        return None
    if (min(lows[peak:]) < far if sign == 1 else max(highs[peak:]) > far):
        return None
    return sign, near, far


def optional_gamma(session):
    try:
        _, exposure = levels(session)
        gross, net = exposure["gross_gex"], exposure["net_gex"]
        if isfinite(gross) and gross > 0 and isfinite(net):
            return net
    except (RequestException, OSError, ValueError, TypeError, LookupError, ArithmeticError):
        pass
    return None


def tape(session, start, end):
    params = {"startTime": start, "endTime": end-1}
    trades = []
    while True:
        page = request(session, "aggTrades", limit=1000, **params)
        for t in page:
            if t["T"] >= end:
                return trades
            if t["T"] < start or (trades and t["a"] != trades[-1]["a"] + 1):
                raise ValueError("Gap in BTCUSDT aggregate trades")
            trades.append(t)
        if len(page) < 1000:
            return trades
        params = {"fromId": trades[-1]["a"]+1}


def failure(trades, sign):
    if not trades:
        return None
    prices = [sign*float(t["p"]) for t in trades]
    opening, closing, low, high = prices[0], prices[-1], min(prices), max(prices)
    if not low < opening < closing or high <= low:
        return None
    width = max(.1, (high-low)/12)
    volume, delta = defaultdict(float), defaultdict(float)
    for price, t in zip(prices, trades):
        bucket = floor((price-low)/width)
        size = float(t["q"])
        volume[bucket] += size
        delta[bucket] += sign * (-size if t["m"] else size)
    poc = max(volume, key=volume.get)
    if low+(poc+1)*width > opening or poc > 3 or delta[poc] >= 0:
        return None
    return low


def snapshot(session, history=None, now=None):
    now = now or datetime.now(UTC)
    sample = now.replace(minute=now.minute//5*5, second=0, microsecond=0)
    local = sample.astimezone(NY)
    opening = int(local.replace(hour=9, minute=30).timestamp()*1000)
    end = int(sample.timestamp()*1000)
    if not in_session(now) or end-opening < 2*STEP:
        return Observation(sample, "outside entry window")
    if history is None or history.get("opening") != opening:
        setup = context(session, opening)
        gamma = optional_gamma(session) if setup is not None else None
        if history is not None:
            history.update(opening=opening, setup=setup, gamma=gamma)
    else:
        setup = history["setup"]
        gamma = history["gamma"]
    if setup is None:
        return Observation(sample, "no aligned structure and value zone")
    sign, near, far = setup
    bars = candles(session, "5m", STEP, end, (end-opening)//STEP)
    extremes = [float(b[3]) if sign == 1 else -float(b[2]) for b in bars]
    if min(extremes) < sign*far or extremes[-2] > sign*near:
        return Observation(sample, "outside zone or swing invalidated", net_gex=gamma)
    trades = tape(session, end-2*STEP, end)
    groups = [[t for t in trades if t["T"]//STEP == bucket] for bucket in (end//STEP-2, end//STEP-1)]
    for group, bar in zip(groups, bars[-2:]):
        if not group or abs(sum(float(t["q"]) for t in group)-float(bar[5])) > 0.00001:
            raise ValueError("Incomplete five-minute footprint")
    first, second = [failure(group, sign) for group in groups]
    if first is None or second is None or second <= first:
        return Observation(sample, "awaiting two failed auctions", net_gex=gamma)
    return Observation(sample, "second failed auction", "Buy" if sign == 1 else "Sell", gamma)

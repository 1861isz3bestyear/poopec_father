"""Since-enrollment performance of dedicated USDT-funded BTC accounts."""
import math
import sqlite3
import statistics
from contextlib import closing
from datetime import UTC, datetime
from decimal import Decimal
import requests
from father.clock import epoch_seconds
from father.store import ROOT

DAY = 86400_000

def spot(stamp):
    candle = stamp // 60000 * 60000 - 60000
    r = requests.get("https://api.bybit.com/v5/market/kline",params={
        "category":"spot","symbol":"BTCUSDT","interval":"1","start":candle,"end":candle+59999,"limit":1},timeout=10)
    r.raise_for_status()
    payload = r.json()
    rows = payload["result"]["list"]
    if payload["retCode"] or not rows or int(rows[0][0]) != candle:
        raise ValueError("Missing historical BTCUSDT spot price")
    return float(rows[0][4])

def transactions(client,start,end):
    while start <= end:
        stop = min(end,start+7*DAY-1)
        params = dict(accountType="UNIFIED",currency="USDT",startTime=start,endTime=stop,limit=50)
        while True:
            result = client._request("GET","/v5/account/transaction-log",params)
            yield from result["list"]
            if not result.get("nextPageCursor"):
                break
            params["cursor"] = result["nextPageCursor"]
        start = stop+1

def performance(samples, ledger):
    first, initial, initial_spot = samples[0]
    capital = initial
    units = initial/initial_spot
    nav = peak = 1.
    worst = dd = 0.
    previous = initial
    closes = {}
    credits = debits = 0.
    size = Decimal(0)
    trade_pnl = 0.
    wins = trades = 0
    events = iter(ledger)
    event = next(events,None)
    for stamp,equity,price in samples:
        flow = 0.
        while event and event[0] <= stamp:
            _,typ,change,btc,side,qty = event
            if typ in {"TRANSFER_IN","TRANSFER_OUT","DEPOSIT","WITHDRAWAL"}:
                flow += change
                units += change/btc
                capital += change
                credits += max(0,change)
                debits += max(0,-change)
            elif typ in {"TRADE","SETTLEMENT","FUNDING"}:
                trade_pnl += change
                if typ == "TRADE":
                    size += Decimal(qty) * (1 if side == "Buy" else -1)
                    if size == 0:
                        trades += 1
                        wins += trade_pnl > 0
                        trade_pnl = 0.
            event = next(events,None)
        if previous > 0:
            nav *= (equity-flow)/previous
        peak = max(peak,nav)
        dd = 1-nav/peak
        worst = max(worst,dd)
        closes[stamp//DAY] = nav
        previous = equity
    days = sorted(closes)[:-1]
    returns = [closes[b]/closes[a]-1 for a,b in zip(days,days[1:]) if b==a+1 and closes[a]>0]
    volatility = statistics.stdev(returns) if len(returns)>1 else 0
    return dict(tracking_since=datetime.fromtimestamp(first/1000,UTC).isoformat(),
                opening_equity=initial,deposits_since_start=credits,withdrawals_since_start=debits,
                net_capital=capital,pnl=equity-capital,return_pct=100*(nav-1),
                btc_hold_value=units*price,pnl_vs_btc_hold=equity-units*price,
                drawdown_pct=dd*100,max_drawdown_pct=worst*100,
                wins=wins,closed_positions=trades,win_rate_pct=100*wins/trades if trades else None,
                daily_returns=len(returns),sharpe=math.sqrt(365)*statistics.mean(returns)/volatility if volatility else None)

def report(name,client):
    ROOT.mkdir(mode=0o700,parents=True,exist_ok=True)
    identity = client.base_url + "/" + str(client._request("GET","/v5/user/query-api")["userID"])
    with closing(sqlite3.connect(ROOT / f"{name}-performance.sqlite",timeout=30)) as db, db:
        db.execute("create table if not exists owner(id text primary key)")
        db.execute("create table if not exists samples(stamp integer primary key,equity real,price real)")
        db.execute("create table if not exists ledger(id text primary key,stamp integer,typ text,change real,btc real,side text,qty text)")
        db.execute("begin immediate")
        owner = db.execute("select id from owner").fetchone()
        if owner and owner[0] != identity:
            raise ValueError("Account identity differs from performance journal")
        db.execute("insert or ignore into owner values (?)",(identity,))
        start,last = db.execute("select min(stamp),max(stamp) from samples").fetchone()
        if start is None and client.position("BTCUSDT"):
            raise ValueError("Enroll while flat to establish position P&L baseline")
        now = int(epoch_seconds()*1000)
        wallet = client._request("GET","/v5/account/wallet-balance",{"accountType":"UNIFIED","coin":"USDT"})["list"][0]
        coin = next(c for c in wallet["coin"] if c["coin"]=="USDT")
        if start is not None:
            # Overlap covers delayed publication. Stable transaction IDs make retries idempotent.
            for row in transactions(client,max(start+1,last-DAY),now):
                typ = row["type"]
                stamp = int(row["transactionTime"])
                if db.execute("select 1 from ledger where id=?",(row["id"],)).fetchone():
                    continue
                price = spot(stamp) if typ in {"TRANSFER_IN","TRANSFER_OUT","DEPOSIT","WITHDRAWAL"} else None
                db.execute("insert into ledger values (?,?,?,?,?,?,?)",(row["id"],stamp,typ,float(row["change"]),price,row.get("side"),row.get("qty") or "0"))
        db.execute("insert or replace into samples values (?,?,?)",(now,float(coin["equity"]),spot(now)))
        metrics = performance(db.execute("select * from samples order by stamp").fetchall(),
                              db.execute("select stamp,typ,change,btc,side,qty from ledger order by stamp,rowid"))
        return dict(account=name,balance=float(coin["walletBalance"]),equity=float(coin["equity"]), **metrics)

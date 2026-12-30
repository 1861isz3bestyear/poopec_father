"""Estimate Bybit time at the request midpoint and advance it monotonically."""
import time
import requests

_anchor = None

def measure():
    global _anchor
    start = time.monotonic()
    response = requests.get("https://api.bybit.com/v5/market/time", timeout=5)
    end = time.monotonic()
    response.raise_for_status()
    payload = response.json()
    if payload["retCode"] or end - start > 2:
        raise ValueError("Unusable Bybit clock sample")
    server = int(payload["result"]["timeNano"]) / 1e9
    _anchor = (server, (start + end) / 2)
    return {"bybit_minus_vps_ms": round((server + (end-start)/2 - time.time())*1000),
            "round_trip_ms": round((end-start)*1000)}

def epoch_seconds():
    if _anchor is None or time.monotonic() - _anchor[1] > 300:
        measure()
    return _anchor[0] + time.monotonic() - _anchor[1]

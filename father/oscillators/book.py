"""Persist every Bybit top-50 book update before consuming the next one."""
import json
from websockets.sync.client import connect
from father.store import publish

def run():
    topic = "orderbook.50.BTCUSDT"
    with connect("wss://stream.bybit.com/v5/public/linear") as ws:
        ws.send(json.dumps({"op":"subscribe","args":[topic]}))
        bids, asks = {}, {}
        ready = False
        while True:
            msg = json.loads(ws.recv(timeout=30))
            if msg.get("success") is False:
                raise RuntimeError("Bybit subscription rejected")
            if msg.get("topic") != topic:
                continue
            data = msg["data"]
            if msg["type"] == "snapshot":
                bids.clear()
                asks.clear()
                ready = True
            if not ready:
                raise ValueError("Missing depth snapshot")
            for side, updates in ((bids, data["b"]), (asks, data["a"])):
                for price, size in updates:
                    if float(size):
                        side[float(price)] = float(size)
                    else:
                        side.pop(float(price), None)
            if not bids or not asks or max(bids) >= min(asks):
                raise ValueError("Invalid book")
            bid = sum(p*q for p,q in bids.items())
            ask = sum(p*q for p,q in asks.items())
            publish("book", msg["ts"]/1000, 100*bid/(bid+ask))

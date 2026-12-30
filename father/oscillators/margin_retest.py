import time
from dataclasses import asdict
import requests
from father.store import publish
from poopec_2.signals import snapshot

def run():
    history = []
    with requests.Session() as session:
        while True:
            signals = snapshot(session, history=history)
            values = asdict(signals)
            event = values.pop("sample").timestamp()
            publish("margin_retest", event, values)
            complete = None not in (signals.loan_z, signals.price_rsi, signals.retest)
            time.sleep(max(.1, event + 300 - time.time()) if complete else 3)

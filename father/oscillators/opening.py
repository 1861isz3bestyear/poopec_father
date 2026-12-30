import time
from dataclasses import asdict
import requests
from father.store import publish
from poopec_3.orderflow import snapshot

def run():
    history = {}
    with requests.Session() as session:
        while True:
            values = asdict(snapshot(session, history))
            event = values.pop("sample").timestamp()
            publish("opening", event, values)
            time.sleep(max(.1, event+300-time.time()))

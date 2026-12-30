import time
from father.store import publish
from poopec_prequel.bitget import fetch_growth, growth_momentum

def run():
    previous = None
    while True:
        points = fetch_growth("BTC", period="24h")
        for point, rate in zip(points, growth_momentum(points, period="24h"), strict=True):
            if previous is None or point.timestamp > previous:
                publish("hourly_growth", point.timestamp.timestamp(), {"growth":point.growth,"rate":rate})
                previous = point.timestamp
        time.sleep(30)

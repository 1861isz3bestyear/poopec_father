import time
from datetime import UTC, datetime
import requests
from father.store import publish
from poopec_prequel.bybit_retest import load_retest_votes
from poopec_prequel.tunnel import RetestMode, RetestSettings

def run():
    settings = RetestSettings(lookback=5, interval="5m", mode=RetestMode.EITHER)
    with requests.Session() as session:
        while True:
            now = datetime.now(UTC)
            votes = load_retest_votes(session, now, now, settings=settings)
            for vote in votes:
                publish("prequel_retest",vote.available.timestamp(),vote.direction)
            time.sleep(max(1,300-time.time()%300))

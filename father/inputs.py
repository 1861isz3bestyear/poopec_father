from datetime import UTC, datetime
from decimal import Decimal
import time
from father.store import latest
from poopec_2.signals import Signals
from poopec_3.orderflow import Observation

def margin():
    event, value = latest("margin_retest")
    return Signals(datetime.fromtimestamp(event,UTC), **(value or {"loan_z":None,"retest":None}))

def opening():
    event, value = latest("opening")
    return Observation(datetime.fromtimestamp(event,UTC), **(value or {"reason":"waiting for history"}))

class Options:
    def current(self):
        hour, value = latest("options")
        if hour != int(time.time()//3600)*3600 or not value or not value["strikes"]:
            return ()
        return tuple(map(Decimal,value["strikes"]))

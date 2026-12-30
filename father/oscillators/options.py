import time
import requests
from father.store import publish
from poopec_2.option_levels import levels

def run():
    with requests.Session() as session:
        while True:
            hour = int(time.time()//3600)*3600
            strikes, exposure = levels(session)
            publish("options", hour, {"strikes":list(map(str,strikes)), **exposure})
            time.sleep(max(.1, hour+3600-time.time()))

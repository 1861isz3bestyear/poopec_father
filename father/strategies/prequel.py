from father.store import latest

def direction(now):
    event, value = latest("book")
    if value is None or not 0 <= now.timestamp()-event <= 10:
        return 0
    return 1 if value > 60 else -1 if value < 40 else 0

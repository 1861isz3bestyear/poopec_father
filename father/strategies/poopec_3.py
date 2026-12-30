from father.inputs import opening

def direction(now):
    return {"Buy":1, "Sell":-1}.get(opening().side(now), 0)

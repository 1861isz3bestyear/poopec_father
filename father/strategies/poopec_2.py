from father.inputs import Options, margin
from poopec_2.option_levels import option_levels_confirm

def direction(now):
    return {"Buy":1, "Sell":-1}.get(margin().side(now), 0)

def confirm(price, target):
    strikes = Options().current()
    return bool(strikes) and option_levels_confirm(price, strikes, target)

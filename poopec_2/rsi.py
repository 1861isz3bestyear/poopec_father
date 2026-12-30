import math

STEP = 300_000


def readings(points, period):
    previous = None
    for stamp, close in points:
        value = None
        if previous is None or stamp != previous + STEP:
            count = 0
            gain = loss = 0.0
        else:
            change = close - previous_close
            up, down = max(change, 0), max(-change, 0)
            count += 1
            if count <= period:
                gain += up
                loss += down
                if count == period:
                    gain /= period
                    loss /= period
            else:
                gain += (up - gain) / period
                loss += (down - loss) / period
            if count >= period:
                value = 100 * gain / (gain + loss) if gain + loss else 50.0
        previous, previous_close = stamp, close
        yield stamp, close, value

"""A new combination can borrow only directions witnessed in the local records."""

from itertools import product

from learner import decide, exact
from study import calendars

PATTERNS = ("AHBHCHXHYHZH", "BHAHXHCHXHBH", "ABCXYZHABXHH", "AHBHCHHHHHHA")


def estimate(past, current):
    samples = {}
    for mask, hold, offered, _ in past:
        samples.setdefault(mask, set()).add(offered-hold)
    if not samples:
        return None
    if current in samples:
        raw = samples[current]
        return next(iter(raw)) if len(raw) == 1 else None

    # Each directed comparison has identical values at the other two ports.
    up, down = 0, 0
    for left, right in product(samples, repeat=2):
        bit = left ^ right
        if bit.bit_count() != 1 or min(samples[left]) >= max(samples[right]):
            continue
        if right & bit:
            up |= bit
        else:
            down |= bit
    towards_one, towards_zero = up & ~down, down & ~up

    def precedes(x, y):
        return not ((y & ~x & ~towards_one) or (x & ~y & ~towards_zero))

    low = min(min(s) for s in samples.values())
    high = max(max(s) for s in samples.values())
    for mask, values in samples.items():
        if precedes(mask, current):
            low = max(low, max(values))
        if precedes(current, mask):
            high = min(high, min(values))
    return low if low == high else None


def direction(past, current):
    return decide(past, estimate(past, current))


SECOND = dict(exact=exact, direction=direction)


def grid():
    for order, pair, mode, c in product(calendars(PATTERNS)+["7"*16], (3, 5, 6),
                                        ("bind", "carry"), (6, 2, 3)):
        yield [pair, mode, c, 14, 3, order]

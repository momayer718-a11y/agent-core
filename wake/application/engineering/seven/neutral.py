"""One-change invariances learned from other or equal preparation times."""

from itertools import combinations

from direction import SECOND
from learner import decide


def estimate(past, current, different=True):
    observations = [(m, sent-hold) for m, hold, sent, _ in past]
    seen = {d for m, d in observations if m == current}
    if seen:
        return seen.pop() if len(seen) == 1 else None
    blocked = set()
    flat = {}
    for (a, x), (b, y) in combinations(observations, 2):
        port = a ^ b
        if port.bit_count() != 1:
            continue
        if x != y:
            blocked.add(port)
        else:
            flat.setdefault(port, set()).add(x)
    guesses = set()
    for m, d in observations:
        port = current ^ m
        if port not in blocked and any((v != d) == different for v in flat.get(port, ())):
            guesses.add(d)
    return guesses.pop() if len(guesses) == 1 else None


def neutral(past, current):
    return decide(past, estimate(past, current))


def same_level(past, current):
    return decide(past, estimate(past, current, False))


ALL = dict(SECOND, neutral=neutral, same=same_level)

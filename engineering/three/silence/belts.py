"""Discrete transport and online observations. No evaluator inputs to policies."""
from itertools import product

GEARS = range(1, 9)
RULES = ('stop', 'all', 'retry', 'model12', 'model13', 'table12', 'table13')


def ordinary(speed):
    x = tick = 0
    times = []
    for gate in (12, 13):
        while x < gate:
            tick += 1
            x += speed
        times.append(tick)
    return tuple(times)


def dispatch(speed, send):
    if not send:
        return None
    x = 0
    for _ in range(4):
        x += speed
        if x >= 20:
            return True
    return False


def training():
    tables = [{}, {}]
    for speed in (8, 5, 3, 2):
        readings = ordinary(speed)
        receipt = dispatch(speed, True)
        for table, reading in zip(tables, readings):
            table.setdefault(reading, set()).add(receipt)
    return tables


def certified(i, reading):
    possible = [g for g in GEARS if ordinary(g)[i] == reading]
    return bool(possible) and all(dispatch(g, True) for g in possible)


def policy(name, tables):
    if name in ('stop', 'all', 'retry'):
        return lambda readings, previous: (
            name == 'all' or (name == 'retry' and previous is True))
    i = int(name.endswith('13'))
    if name.startswith('model'):
        allowed = {t for t in range(1, 14) if certified(i, t)}
    else:
        allowed = {t for t, outcomes in tables[i].items() if outcomes == {True}}
    return lambda readings, previous: readings[i] in allowed


def trace(path, decide):
    previous = True  # retry starts armed
    for v, w in path:
        readings = ordinary(v)
        send = decide(readings, previous)
        previous = dispatch(w, send)
        yield readings, send, previous


def census(split, decide):
    pairs = list(product(GEARS, repeat=2)) if split else [(v, v) for v in GEARS]
    recovered = failed = missed = silent = unsafe = 0
    for path in product(pairs, repeat=3):
        bad = False
        for (_, w), (_, send, receipt) in zip(path, trace(path, decide)):
            # Counterfactual for scoring only, never sent back to the controller.
            if not send:
                assert receipt is None
                silent += 1
                missed += int(w >= 5)
            elif receipt:
                recovered += 1
            else:
                assert receipt is False
                failed += 1
                bad = True
        unsafe += bad
    return recovered, failed, missed, silent, unsafe

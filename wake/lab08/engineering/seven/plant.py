"""Two independent orders sharing travel conditions, press and collector."""

from itertools import combinations, permutations, product
from typing import NamedTuple


ORDERS = tuple(permutations(range(4)))
WIRES = tuple(combinations(range(4), 2))


class Case(NamedTuple):
    wire: tuple
    first: int
    prefix: int
    tempo: int
    order: tuple


class Arrival(NamedTuple):
    start_p: int
    start_f: int
    ready_p: int
    ready_f: int
    meters: tuple


def require(test, message):
    if not test:
        raise ArithmeticError(message)


def expand(held):
    ordinary = (0, 8, 24, -8, -24) if held else (0, 6, 24)
    for args in product(WIRES, (0, 1), ordinary, range(2 if held else 1), ORDERS):
        yield Case(*args)


def line(c, held):
    shapes = ((1, 2, 5, 9), (1, 5, 6, 9)) if held else ((1, 2, 3, 6), (1, 4, 5, 6))
    step = (201, 257)[c.tempo] if held else 144
    scale, add = ((2, 3), (6, 1))[c.tempo] if held else (2, 0)
    listing = ORDERS if c.prefix >= 0 else ORDERS[::-1]
    values = [(10,) * 4] * 12
    for order in listing[:abs(c.prefix)]:
        values.append(tuple(2 * shapes[0][k] for k in order))
    for i in range(5):
        values.append(tuple(scale * shapes[i % 2][k] + add for k in c.order))
    return journeys(c.wire, values, step)


def journeys(wire, values, step):
    items = []
    for i, x in enumerate(values):
        clock = 16 + step * i
        other = clock - (6 if i < 3 else 0)
        u = sum(x[k] for k in wire)
        v = sum(x) - u
        items.append(Arrival(other, clock, other + u, clock + max(u, v), x))
    return tuple(items)


def operate(a, wait):
    """Tape holds F wait, P/F queue at the press, P/F queue at collection."""
    p, f = a.ready_p, a.ready_f + wait
    require(wait in (0, 1) and p <= f, "order")
    start_p = p + int(p == f)
    done_p = start_p + 2
    start_f = max(done_p, f)
    done_f = start_f + 2
    return (wait, start_p - p, start_f - f, 0, max(0, done_p + 3 - done_f))


def clocks(a, event):
    w, p, f, late_p, late_f = event
    dp, df = a.ready_p + p + 2, a.ready_f + w + f + 2
    return ((dp, df), (dp + late_p + 3, df + late_f + 3))


def favorable(a):
    done, exit_at = clocks(a, operate(a, 0))
    base, out = clocks(a, operate(a, 1))
    return int(not (done[1] < base[1] and done[0] <= base[0]
                    and exit_at[0] <= out[0] and exit_at[1] <= out[1]))


def simulate(items, reader, inspect=False, outside=False):
    tape, edits = [], []
    last = 0
    for j, a in enumerate(items):
        require(last <= min(a.start_p, a.start_f), "uncleared work")
        w = reader.choose(a.meters)
        if outside and reader.habit:
            w = favorable(a)
        if inspect and j >= len(items) - 5:
            facts = reader.inspect(a.meters)
            require(facts[5] == w, "decision check")
            edits.append(facts)
        event = operate(a, w)
        tape.append(event)
        (dp, df), receipts = clocks(a, event)
        reader.receive(a.meters, w, df - (a.ready_f + w))
        last = max(receipts)
    return tuple(tape), edits

"""Deterministic event model for the five flows. No scores enter the rules."""

from collections import namedtuple
from itertools import product


Case = namedtuple("Case", "b c d e h")
START, STOP = 6, 18
PARTIES = "ABCDE"
LIMIT = (3, 1, 3, 3, 3)
ARMS = "KLMXDIR"


def cases(length):
    """Lexicographic schedules. The development and transfer sets are disjoint."""
    alphabet = ["".join(w) for w in product("01", repeat=length)]
    if length == 2:
        tail = alphabet
    elif length == 3:
        tail = alphabet[1:-1]
    else:
        raise ValueError(length)
    for b, c, d, e, h in product(alphabet, tail, tail, tail, range(20)):
        yield Case(b, c, d, e, h)


def arrivals(case, n, normal=False):
    t = 16*n + 4
    i = n % len(case.b)
    return (t - int(not normal and n % 20 == case.h),
            t + 3*int(n >= START and case.b[i] == "1"),
            t + 1 + int(case.c[i]), t + 2 + int(case.d[i]), t + 3 + int(case.e[i]))


def shortened(prior, now):
    if len(prior) < 4:
        return False
    a, b, c, d = prior[-4:]
    return now-d < sorted((b-a, c-b, d-c))[1]


def upstream(orders, mode, borrowed=None):
    """Two bits per round. The high bit stores A's wait, the low bit a tie."""
    wait = 0
    history = []
    out = []
    for n, (at, bt, *_) in enumerate(orders):
        short = shortened(history, at)
        history.append(at)
        if mode == "I" or (mode == "D" and n >= START):
            wait = 0
        tie = int(at + wait == bt)
        out.append(2*wait + tie)
        elapsed = 2 + 2*tie
        if mode == "M" and short:
            continue
        if mode == "X" and n >= START and short:
            elapsed = 2 + 2*(borrowed[n] & 1)
        if elapsed == 4:
            wait = 1
        elif short and wait and mode not in ("K", "R"):
            wait = 0
    return out


def crossing(enter, incoming, wait):
    """Return this job's first finish and two-bit record, wait then queue."""
    send = enter + wait
    queue = int(send == incoming)
    return send + queue + 1, 2*wait + queue


def cascade(orders, head):
    waits = [0, 0, 0]
    record = bytearray()
    for row, a in zip(orders, head, strict=True):
        ready = row[0] + (a >> 1) + 2*(a & 1) + 1
        code = a
        for i in range(3):
            ready, state = crossing(row[i+2], ready, waits[i])
            code = 4*code + state
            waits[i] = state & 1
        record.append(code)
    return bytes(record)


def opposite(case):
    return case._replace(b="".join("1" if b == "0" else "0" for b in case.b))


def experiment(case):
    orders = [arrivals(case, n) for n in range(STOP)]
    normal = [arrivals(case, n, True) for n in range(STOP)]
    other = opposite(case)
    borrowed = upstream([arrivals(other, n) for n in range(STOP)], "K")
    traces = {}
    for arm in ARMS:
        schedule = normal if arm == "R" else orders
        head = upstream(schedule, arm, borrowed)
        traces[arm] = cascade(schedule, head)
    return orders, traces


def decode(code):
    return code >> 6, (code >> 4) & 3, (code >> 2) & 3, code & 3


def durations(code):
    a, c, d, e = decode(code)
    return (2 + (a >> 1) + 2*(a & 1), 1 + (a & 1),
            *(2 + (x >> 1) + (x & 1) for x in (c, d, e)))


def waits(code):
    a, c, d, e = decode(code)
    return a >> 1, 0, c >> 1, d >> 1, e >> 1


# Lookup tables contain only physical consequences of an already made choice.
TIME = tuple(durations(x) for x in range(256))
WAIT = tuple(waits(x) for x in range(256))


def jobs(orders, trace):
    """Expand into [arrival, wait, send, finish, known] per party and round."""
    for row, code in zip(orders, trace, strict=True):
        yield [[at, w, at + w, at + duration, at + duration]
               for at, w, duration in zip(row, WAIT[code], TIME[code], strict=True)]

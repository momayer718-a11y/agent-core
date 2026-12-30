"""Deterministic four-stream yard. No score or phase is passed to a chooser."""

from collections import namedtuple
from functools import cache, lru_cache
from itertools import product


Key = namedtuple("Key", "b c d s h")
Schedule = namedtuple("Schedule", "cue prep gaps short dates")
ROUTES = ("C0", "C1", "D1")
PREP = {3: "001", 4: "0011"}


def designs(length):
    main = ["".join(row) for row in product("01", repeat=length)]
    sides = [w for w in main if w.count("1") in (0, 1, length)]
    for args in product(main, sides, sides, range(length), range(5)):
        yield Key(*args)


def tag(key):
    return "_".join(map(str, key))


def schedule(key, regular=False):
    b, c, d, shift, h = key
    length = len(b)
    word = PREP[length]
    ready, cue, prep, dates = [], [], [], []
    for n in range(6+15*length):
        pos = n % length
        lead = int(not regular and n % 5 == h)
        ready.append(16*n+6-lead)
        u = int(word[pos])
        v = int(word[(pos+shift) % length])
        cue.append(u + 2*v)
        prep.append(2+u+v)
        dates.append((lead, int(n >= 6 and b[pos] == "1"), int(c[pos]), int(d[pos])))
    gaps = [None] + [y-x for x, y in zip(ready, ready[1:])]
    short = [n >= 4 and g < sorted(gaps[n-3:n])[1] for n, g in enumerate(gaps)]
    return Schedule(cue, prep, gaps, short, dates)


def tick(route, day, state):
    """state bits are A, C and D's active waits. Return a seven-bit receipt."""
    lead, late, c, d = day
    a_wait, c_wait, d_wait = state >> 2, (state >> 1) & 1, state & 1
    tie = int(a_wait-lead == 3*late)
    a = a_wait-lead + 2*tie
    cq = int(a == c+c_wait)
    left = c+c_wait+cq
    dq = int(left == d+d_wait)
    right = d+d_wait+dq
    incoming = left if route[0] == "C" else right
    echo = int(a + int(route[1]) == incoming)
    return (64*a_wait + 32*tie + 16*echo + 8*c_wait + 4*cq + 2*d_wait + dq)


def cost(route, code):
    """Add measured preparation time to A separately."""
    return (4+int(route[1])+(code >> 6)+2*((code >> 5) & 1)+((code >> 4) & 1),
            1+((code >> 5) & 1),
            3+((code >> 3) & 1)+((code >> 2) & 1), 2+((code >> 1) & 1)+(code & 1))


def phase(route, day):
    return tuple(tick(route, day, index) for index in range(8))


phase = cache(phase)
COST = {route: [cost(route, code) for code in range(128)] for route in ROUTES}
TAIL = tuple(((x >> 1) & 2)+(x & 1) for x in range(128))
BEFORE = tuple(((x >> 2) & 2)+((x >> 1) & 1) for x in range(128))


def strategies(calendar, route, mode, switch=None):
    """I always immediate, K default, N current gap, P permanent after switch."""
    known = False
    memory = 0
    out = bytearray()
    for i, day in enumerate(calendar.dates):
        keep = mode == "K" or (mode == "N" and calendar.short[i])
        if mode == "P":
            keep = switch is None or i < switch
        code = phase(route, day)[memory + 4*int(known and keep)]
        out.append(code)
        known |= bool(code & 32)
        memory = TAIL[code]
    return bytes(out)


def fit(history):
    """Choose all inclusion-minimal projections with the smallest training error."""
    histograms = []
    errors = []
    for mask in range(4):
        counts = [[0, 0] for _ in range(4)]
        for event in history:
            counts[(event >> 1) & mask][event & 1] += 1
        histograms.append(counts)
        errors.append(sum(min(pair) for pair in counts))
    low = min(errors)
    best = [m for m in range(4) if errors[m] == low and
            not any(k != m and k & m == k and errors[k] == low for k in range(4))]
    code = sum(1 << m for m in best)
    predictions = []
    for cue in range(4):
        approve = all(histograms[m][cue & m][0] == 0 and
                      histograms[m][cue & m][1] >= 2 for m in best)
        unseen = sum(histograms[3][cue]) == 0
        predictions.append((code << 3) | (int(unseen) << 7) | int(approve))
    return predictions


fit = lru_cache(maxsize=32768)(fit)


def advice(history, cue):
    """Bit 0 is the action proposal. Bits 1 and 2 are diagnostic alternatives."""
    result = fit(history)[cue]
    if history:
        if result != fit(history[::-1])[cue]:
            raise ValueError("reordering changed a vote")
        rotated = tuple((v & ~1) | (history[i-1] & 1) for i, v in enumerate(history))
        result |= (fit(history[:-1])[cue] & 1) << 1
        result |= (fit(rotated)[cue] & 1) << 2
    return result


advice = lru_cache(maxsize=65536)(advice)


def clear(receipts, i):
    return not receipts[i] & 32


def learned(calendar, route, accept=clear, shadow=False):
    """At each decision only completed receipts are consumed. Delay is two jobs."""
    known = False
    history = ()
    tail = 0
    receipts = bytearray()
    choices = bytearray()
    first = None
    for n, day in enumerate(calendar.dates):
        j = n-3
        if j >= 0 and calendar.short[j] and receipts[j] & 64:
            item = 2*calendar.cue[j]+int(accept(receipts, j))
            history = (*history[-5:], item)
        vote = advice(history, calendar.cue[n])
        choices.append(vote)
        release = known and not calendar.short[n] and bool(vote & 1)
        if release and first is None:
            first = n
        w = known and (shadow or not release)
        code = phase(route, day)[tail + 4*int(w)]
        receipts.append(code)
        known |= bool(code & 32)
        tail = TAIL[code]
    return bytes(receipts), bytes(choices), first

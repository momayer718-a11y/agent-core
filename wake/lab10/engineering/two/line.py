"""Deterministic plant and offline explanations for the synthetic line."""

from collections import deque
from itertools import product

from delay import routes

# Opaque experiment keys. Values are never given to the learners.
# Each tuple is tie priority, monitored source, display lag.
PANELS = {
    "p0": ("B", "A", 1), "p1": ("A", "B", 0),
    "p2": ("B", "B", 0), "p3": ("A", "A", 1),
    "p4": ("A", "A", 0), "p5": ("B", "B", 1),
    "p6": ("A", "B", 1), "p7": ("B", "A", 0),
}

ACTIVE = {".": "", "A": "A", "B": "B", "X": "AB"}


def line(word, first, unlogged=None):
    """Enqueue before service. Ages and unfinished jobs are for auditing only."""
    waiting = deque()
    finished = []
    ages = []
    for t, batch in enumerate(word):
        if unlogged == t:
            waiting.append(("H", t))
        for item in ("AB" if first == "A" else "BA"):
            if item in ACTIVE[batch]:
                waiting.append((item, t))
        if waiting:
            item, birth = waiting.popleft()
            finished.append(item)
            ages.append(t - birth)
        else:
            finished.append(".")
            ages.append(None)
    total = sum(len(ACTIVE[v]) for v in word) + int(unlogged is not None)
    if total != len(waiting) + sum(c != "." for c in finished):
        raise ValueError("unbalanced service")
    return "".join(finished), ages, "".join(c for c, _ in waiting)


def show(work, source, lag):
    """Read a single station without extending the observation horizon."""
    flags = "".join("1" if source in ACTIVE.get(x, "") else "0" for x in work)
    return ("0" * lag + flags)[:len(work)]


def fixed(word, bits):
    rows = [{"active": list(ACTIVE[c]), "output": y == "1"}
            for c, y in zip(word, bits, strict=True)]
    return {row["resource"] + str(row["lag"]) for row in routes(rows, len(rows) - 1)}


def balances(word, bits, every):
    """No service priority is supplied. At empty points both balances must be zero."""
    possibilities = set()
    for source, lag in product("AB", (0, 1)):
        if "1" in bits[:lag]:
            continue
        backlog = remaining = 0
        for t, bit in enumerate(bits[lag:]):
            batch = ACTIVE[word[t]]
            backlog += len(batch)
            if not backlog and bit == "1":
                break
            backlog = max(0, backlog - 1)
            remaining += (source in batch) - int(bit)
            if (every or not backlog) and not 0 <= remaining <= backlog:
                break
        else:
            possibilities.add(source + str(lag))
    return possibilities


def with_order(word, bits, first):
    """Replay knowing the priority but not detector identity or sensor lag."""
    service = line(word, first)[0]
    return {s + str(d) for s, d in product("AB", (0, 1)) if show(service, s, d) == bits}


def encode(options):
    return "|".join(sorted(options)) or "-"


def development():
    for seq in product(".ABX", repeat=5):
        word = "".join(seq)
        if set("".join(ACTIVE[c] for c in seq)) != {"A", "B"}:
            continue
        for panel, (first, source, lag) in PANELS.items():
            done, ages, tail = line(word, first)
            signals = show(done, source, lag)
            direct = show(word, source, lag)
            pending = int(lag == 1 and done[-1] == source)
            quiet = balances(word, signals, False)
            prefix = balances(word, signals, True)
            exact = with_order(word, signals, first)
            yield dict(word=word, panel=panel, first=first, source=source, lag=lag,
                       done=done, wait="".join("." if a is None else str(a) for a in ages),
                       tail=tail or "-", pending=pending,
                       output=signals, parallel=direct, parallel_fixed=encode(fixed(word, direct)),
                       fixed=encode(fixed(word, signals)), drain=encode(quiet),
                       prefix=encode(prefix), known=encode(exact))


def separation(work):
    a, b = show(work, "A", 1), show(work, "B", 0)
    first = next((t for t in range(len(a)) if a[t] != b[t]), -1)
    return a, b, first


def shifts():
    for pulses in product("01", repeat=12):
        previous = ("0",) + pulses[:-1]
        word = "".join(".ABX"[int(a) + 2 * int(b)] for a, b in zip(pulses, previous))
        row = {"pulses": "".join(pulses), "word": word, "direct": separation(word)[2]}
        for priority in "AB":
            event, ages, tail = line(word, priority)
            out_a, out_b, split = separation(event)
            varying = "".join(s for s in "AB" if
                              len({age for v, age in zip(event, ages) if v == s}) > 1)
            row.update({priority + "_done": event, priority + "_lateA": out_a,
                        priority + "_nowB": out_b, priority + "_split": split,
                        priority + "_variable": varying or "-", priority + "_tail": tail or "-"})
        yield row

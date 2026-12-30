"""Host-only job physics and interventions. Ticks begin at zero."""

from collections import deque
from itertools import product

GATES = ("X", "Y", "join", "first", "twin")
RETURNS = ("slide", "cart")
NAMES = ("xy", "yx")  # physical press names in public a, b order
CONDITIONS = ("n", "d", "g", "e")


def old_words():
    for chars in product(".fh", repeat=5):
        if chars.count("h") <= 2:
            yield "".join(chars)


def development():
    for chars in product(".huv", repeat=6):
        yield "".join(chars)


def build(word, cut=None):
    """Run three physically separate work queues. A cut stops exactly one."""
    waiting = {q: deque() for q in "XYZ"}
    done = {q: [None] * len(word) for q in waiting}
    for t in range(2 * len(word)):
        if t < len(word) and word[t] != ".":
            for q, slow in (("X", "hu"), ("Y", "hv"), ("Z", "hu")):
                waiting[q].append([t, 2 if word[t] in slow else 1])
        for q, jobs in waiting.items():
            if q != cut and jobs:
                jobs[0][1] -= 1
                if not jobs[0][1]:
                    start, _ = jobs.popleft()
                    done[q][start] = t
    if any(jobs for q, jobs in waiting.items() if q != cut):
        raise ValueError("unprocessed work")
    return done


def dispatch(gate, lines):
    if gate in ("X", "Y", "twin"):
        return lines["Z" if gate == "twin" else gate]
    times = []
    for x, y in zip(lines["X"], lines["Y"], strict=True):
        available = [t for t in (x, y) if t is not None]
        if gate == "join":
            times.append(max(available) if len(available) == 2 else None)
        elif gate == "first":
            times.append(min(available, default=None))
        else:
            raise ValueError("unknown gate")
    return times


def encode(dates):
    return "".join("-" if t is None else format(t, "x") for t in dates)


def book(words):
    for number, word in enumerate(words):
        ordinary, x_off, y_off = (build(word, cut) for cut in (None, "X", "Y"))
        for gate_id, gate in enumerate(GATES):
            actual = dispatch(gate, ordinary)
            left = dispatch(gate, x_off)
            right = dispatch(gate, y_off)
            causes = "".join(str(int(a != b) + 2 * int(a != c))
                             for a, b, c in zip(actual, left, right, strict=True))
            yield dict(case=5*number+gate_id, word=word, gate=gate,
                       x=encode(ordinary["X"]), y=encode(ordinary["Y"]),
                       outside=encode(actual), cut_x=encode(left), cut_y=encode(right),
                       cause=causes)


def calendar(dates, ticks, kind=None):
    counts = [0] * ticks
    for d in dates:
        if d == "-":
            continue
        t = int(d, 16)
        if kind == "slide":
            t += 1
        elif kind == "cart":
            t += 2 - t % 3
        if t < ticks:
            counts[t] += 1
    return "".join(map(str, counts))


def old_records():
    for kind in RETURNS:
        for word in old_words():
            lines = build(word)
            yield dict(site=kind, requests="".join(str(int(c != ".")) for c in word) + "00000",
                       output=calendar(encode(dispatch("X", lines)), 10),
                       a=calendar(encode(lines["X"]), 10, kind),
                       b=calendar(encode(lines["Y"]), 10, kind))


def reports(case, kind, names, mode):
    """One request digit, one outside digit and three return-report digits per tick."""
    n = len(case["word"])
    outside = calendar(case["outside"], n)
    routes = {q: calendar(case[q], n, kind) for q in "xy"}
    stream = ""
    for t, request in enumerate(case["word"]):
        stream += str(int(request != ".")) + outside[t]
        event = t - 2 if mode == "d" else t
        if event < 0 or (mode == "g" and event == 2):
            stream += "---"
        else:
            stream += str(event)
            for q in names:
                extra = q == "x" and event == 2 and mode == "e"
                stream += str(int(routes[q][event]) + int(extra))
    return stream


def streams(cases, kind, transfer):
    index = 0
    for case in cases:
        modes = CONDITIONS if transfer and case["gate"] in ("X", "Y") else ("n",)
        for mode in modes:
            for names in NAMES:
                yield dict(run=index, case=case["case"], names=names, mode=mode,
                           wire=reports(case, kind, names, mode))
                index += 1

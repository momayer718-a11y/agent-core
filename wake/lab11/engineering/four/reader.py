"""Learn a deadline table, then handle either the dispatch or the collection side."""

import json
import sys


def learn(history):
    answers, delays, weights = {}, {}, set()
    for trace in history:
        for row in trace:
            answers.setdefault(row["q"], set()).add(row["answer"])
            times = set(row["sent"].values())
            if len(times) != 1 or None in times or row["pickup"] is None:
                raise ValueError("Training lacks a shared clock example")
            duration = times.pop() - row["start"]
            delays.setdefault(duration, set()).add(row["pickup"]-row["start"])
    if len(delays) != 2 or any(len(v) != 1 for v in delays.values()):
        raise ValueError("Ambiguous timing calibration")
    internal = sorted(delays)
    external = [next(iter(delays[k])) for k in internal]
    if len(set(external)) != 2:
        raise ValueError("Unrecoverable times")
    n = len(answers)
    for trace in history:
        weights.add(sum(row["pickup"] - row["start"] == external[1] for row in trace[:n]))
    return dict(table=[next(iter(answers[i])) if len(answers[i]) == 1 else None for i in range(n)],
                inner=internal, outer=external, weights=sorted(weights), shifts=len(history))


def color(bits):
    # Four slots, two late. Opposite pairs receive the same color.
    return next(j for j in (1, 2, 3) if bits[0] == bits[j])


def dispatch(old, outgoing):
    # Only local completion times and ordinary movement counts are visible.
    vectors = {}
    for lane in ("A", "B"):
        vectors[lane] = [old["inner"].index(tick-start)
                         for start, tick, _, _ in outgoing[lane]]
    a, b = vectors["A"], vectors["B"]
    point = next((q for q in range(len(a)) if a[q] and not b[q]), None)
    fold = None
    if len(a) == 4 and color(a) != color(b):
        fold = color(a)
    latest = max(("A", "B"), key=lambda k: max(x[1] for x in outgoing[k]))
    busy = max(("A", "B"), key=lambda k: sum(x[3] for x in outgoing[k]))
    return dict(point=point, folded=fold, latest=latest, busy=busy)


def receive(old, method, symbol, pickups):
    # One method, one symbol, and only the receipts received to date.
    bits = []
    for row in pickups:
        if row is None:
            bits.append(None)
        else:
            start, tick, seen = row
            if tick-start not in old["outer"]:
                return [None, 0, 0]
            bits.append(old["outer"].index(tick-start))
    unknown = bits.count(None)
    ones = bits.count(1)
    possible = [w for w in old["weights"] if ones <= w <= ones+unknown]
    if method == "checked" and (unknown or not possible):
        return [None, 0, 0]
    if method == "fill" and unknown:
        allowed = {w-ones for w in possible}
        if allowed == {0} or allowed == {unknown}:
            guess = int(allowed == {unknown})
            bits = [guess if x is None else x for x in bits]
    late = sum(1 << i for i, x in enumerate(bits) if x == 1)
    fast = sum(1 << i for i, x in enumerate(bits) if x == 0)
    if method == "public":
        return [None, late, fast]
    if symbol is None:
        return [None, 0, 0]
    if method == "folded":
        if unknown or not possible:
            return [None, 0, 0]
        selected = "A" if color(bits) == symbol else "B"
    elif method in ("point", "checked", "fill"):
        if bits[symbol] is None:
            return [None, 0, 0]
        selected = "A" if bits[symbol] == 1 else "B"
    elif method in ("latest", "busy"):
        selected = symbol
    else:
        raise ValueError("Unknown method")
    return [selected, late, fast]


def worker():
    function = {"send": dispatch, "read": receive}[sys.argv[1]]
    for line in sys.stdin:
        print(json.dumps(function(*json.loads(line)), separators=(",", ":")), flush=True)


if __name__ == "__main__":
    worker()

"""Validate the natural continuation and one-job labels with clock queues."""

from collections import Counter
import csv
from io import StringIO
from math import lcm
from pathlib import Path

from audit_tail import at, lower_bound, mask
from clockcheck import clock, offsets, require, words


def advance(state, row, short, omit=False):
    waits = state[:1]+(0,)+state[1:]
    code, costs, _ = clock(row, waits)
    new_a = state[0]
    if not (short and omit):
        if costs[0] > new_a+2:
            new_a = 1
        elif short:
            new_a = 0
    return (new_a, *(int(costs[i] > 2+waits[i]) for i in (2, 3, 4))), costs, code


def program(key, until):
    arrivals = [offsets(key, n) for n in range(until)]
    times = [x[0]+16*i for i, x in enumerate(arrivals)]
    gaps = [y-x for x, y in zip(times, times[1:])]
    return [(row, i >= 4 and gaps[i-1] < sorted(gaps[i-4:i-1])[1])
            for i, row in enumerate(arrivals)]


def trace(daily, masked):
    state = (0, 0, 0, 0)
    record, data = bytearray(), []
    for n, (row, short) in enumerate(daily[:18]):
        after, costs, code = advance(state, row, short, masked and n >= 6)
        record.append(code)
        data.append((state, costs))
        state = after
    return state, data, record.hex()


def future(days, state):
    # Detect each single controller at period boundaries and locate its first
    # repeating decision inside the previous block. No joint table is used.
    seen, path = {}, []
    while state not in seen:
        require(len(seen) < 16, "future did not repeat")
        seen[state] = len(path)
        for row, short in days:
            after, costs, _ = advance(state, row, short)
            path.append((state, costs))
            state = after
    start = seen[state]
    period = len(path)-start
    while start and path[start-1][0] == path[start-1+period][0]:
        start -= 1
    return start, period, path


def compare(left, right, history):
    prefix = max(left[0], right[0])
    period = lcm(left[1], right[1])
    if left is right and history[0] == history[1]:
        return [prefix, period, 0, 0, 0]+[0]*10
    past = [0]*5
    loop = [0]*5
    active = impact = same = 0
    charged = [0]*3
    for n in range(18+prefix+period):
        if n < 18:
            x, y = history[0][n], history[1][n]
        else:
            x, y = at(left, n-18), at(right, n-18)
        if n < 18+prefix:
            delta = past
            if x[0][0] != y[0][0]:
                same = n+1
        else:
            delta = loop
            active |= mask(a != b for a, b in zip(x[0][1:], y[0][1:]))
            impact |= mask(a != b for a, b in zip(x[1][2:], y[1][2:]))
            if x[0][0] != y[0][0]:
                active |= 8
                same = -1
            impact |= 16*(x[1][0] != y[1][0]) + 8*(x[1][1] != y[1][1])
            for i in range(3):
                charged[i] += y[0][i+1]-x[0][i+1]
        for i in range(5):
            delta[i] += y[1][i]-x[1][i]
    require(loop[2:] == [2*w for w in charged], "work conservation")
    return [prefix, period, same, active, impact, *past, *loop]


def target(key, days, hist):
    h = key[-1]
    # Only the next A choice is changed. Its other inputs are kept intact.
    state = hist[h+1][0]
    costs = [advance((a, *state[1:]), *days[h+1])[1][:2] for a in (0, 1)]
    label = int(costs[1][0] < costs[0][0])
    require(costs[label][1] <= costs[1-label][1], "B target")
    times = [16*i+row[0] for i, (row, _) in enumerate(days)]
    views = [tuple((times[i]-times[j], hist[j][0][0], hist[j][1][0]) for j in range(i))
             for i in (h, h+1)]
    return label, views, costs


def audit_targets(source, exposures):
    examples = csv.DictReader(StringIO(source["targets.csv"].decode("ascii")))
    for row, ((b, h), (decision, _, prices)) in zip(examples, exposures.items(), strict=True):
        require(list(map(int, row.values())) == [int(b), h, decision, *prices[1], *prices[0]]
                and row["b"] == b, "one-round target")
    table = csv.DictReader(StringIO(source["prediction.csv"].decode("ascii")))
    seen = set()
    for row in table:
        s, t = row["scope"], row["when"]
        seen.add((s, t))
        items = [(view[int(t == "after")], act, b+"_"+str(h))
                 for (b, h), (act, view, prices) in exposures.items()
                 if s == "all" or (len(set(b)) == 1) == (s == "constant")]
        out = lower_bound(items, 0)
        hold = sum(x[1] for x in items)
        require(list(row.values())[2:] == [str(len(items)), str(hold), str(len(items)-hold),
                *[str(out[k]) for k in ("groups", "repeated", "conflicts", "minimum")],
                *(out["first"] or ["", ""])], "next choice")
    require(len(seen) == 6, "target scopes")


def independent_free(source, length):
    counts = Counter()
    exposures = {}
    for b in words(length)[0]:
        old = csv.DictReader(StringIO(source["cases_"+b+".csv"].decode("ascii")))
        new = csv.DictReader(StringIO(source["free_"+b+".csv"].decode("ascii")))
        for main, extra in zip(old, new, strict=True):
            h = int(main["h"])
            key = b, main["c"], main["d"], main["e"], h
            require(list(extra.values())[:5] == list(map(str, key)), "future order")
            days = program(key, 18+lcm(20, len(b)))
            x, a, masked = trace(days, True)
            y, z, local = trace(days, False)
            require([masked, local] == [main["K"], main["L"]], (key, "masked prefix"))
            one = future(days[18:], x)
            two = one if x == y else future(days[18:], y)
            proof = compare(one, two, (a, z))
            require(list(map(int, list(extra.values())[5:])) == proof, (key, "cycle", proof))
            if 6 <= h <= 16:
                result = target(key, days, a)
                require(exposures.setdefault((b, h), result) == result, "target independence")
            counts["n"] += 1
            counts["persistent"] += proof[2] < 0
            counts["dearer"] += sum(proof[-5:]) > 0
    audit_targets(source, exposures)
    require(counts["n"] == {2: 5120, 3: 34560}[length], "natural cases")
    return dict(counts)


if __name__ == "__main__":
    dev = {p.name[4:]: p.read_bytes() for p in Path(".").glob("dev_*")}
    print("Independent natural cases", independent_free(dev, 2))

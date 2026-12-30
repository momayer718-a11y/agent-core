"""Independent finite-calendar and inverse-delay audit. Standard library only."""

from collections import Counter
import csv
from functools import cache
from heapq import heapreplace
from io import StringIO
from itertools import product
import json


ARMS = ("dev", "ticks", "joint", "sweep")
FIELDS = "world distance gap wait rush drive neighbor lead link report".split()


def require(ok, detail):
    if not ok:
        raise ArithmeticError(detail)


def records(data, name):
    return csv.DictReader(StringIO(data[name + ".csv"]))


def expected_keys(arm):
    origins = ("direct", "bypass")
    drives = ("normal", "pause")
    if arm == "dev":
        schedules = product((56, 60, 64), (6, 12, 16), (0, 1))
        faces = ("sync", "pace", "early", "late", "queue")
    elif arm == "sweep":
        schedules = [(72, w, int(w > 0)) for w in (0, 20, 21, 22, 23)]
        drives = "run s68 s69 s71 s72 s73 s75 s76 s77 s79".split()
        origins += ("reserve",)
        faces = ("early", "sync", "late")
    else:
        schedules = [(68, 0, 0), (68, 18, 1), (68, 28, 1)]
        faces = ("early.single early.echo early.aligned early.solo sync.single "
                 "sync.echo sync.solo late.single late.echo late.aligned late.solo").split()
    for time, drive, face, base, lead, link, report in product(
            schedules, drives, faces, (("belt", 5), ("belt", 9), ("lift", 4), ("lift", 7)),
            "ab", origins, ("live", "lag", "hole")):
        yield tuple(map(str, (*base, *time, drive, face, lead, link, report)))


def observed(report, t):
    if report == "hole" and (t - 1) % 4 == 0:
        return None
    return t + (4 if report == "lag" else 0)


def dispatches(arm, gap, wait, rush, neighbor, end):
    base = set(range(-48, end + 1, 4))
    pressure = set(range(gap + wait, gap + wait + 8)) if rush else set()
    normal = base - {gap}
    kind, _, repeat = neighbor.partition(".")
    if kind == "pace":
        extra = base
    elif kind == "queue":
        extra = base | {gap + 2}
    else:
        offset = {"early": -4, "sync": 0, "late": 4}[kind]
        extra = base - {gap + offset}
    if arm in ("ticks", "joint") and repeat != "single":
        normal.discard(80)
        if repeat == "aligned":
            extra.discard(80)
        elif repeat == "echo":
            extra.discard(80 + offset)
    return normal | pressure, extra | pressure


@cache
def route(world, distance, moves, requests, capacity, end):
    # Book the next available instant for each cart. Unlike the live rig,
    # this audit uses appointment times and a heap, never remaining distances.
    arrivals = Counter()
    ready = [-48] * capacity
    picks = set()
    dates = range(-48, end + 1 + 20)
    if world == "lift":
        dates = [t for t in dates if t in moves]
    next_date = {}
    for i in range(len(dates) - distance):
        next_date[dates[i]] = dates[i + distance]
    for t in sorted(requests):
        if ready[0] > t:
            continue
        before = t
        while before not in next_date:
            before -= 1
        due = next_date[before]
        picks.add(t)
        arrivals[due] += 1
        heapreplace(ready, due + 1)
    return frozenset(picks), arrivals


@cache
def physical(arm, world, d, g, w, busy, drive, neighbor, lead, link):
    end = 95 if arm == "dev" else 119
    request, extra = dispatches(arm, g, w, busy, neighbor, end)
    strokes = {k for k in range(-48, end + 21) if k % 4 in (0, 1, 3)}
    if drive == "pause":
        strokes.discard(g + 1)
        if arm == "dev":
            strokes.discard(g + 5)
    elif drive.startswith("s"):
        strokes.discard(int(drive[1:]))
    moves = frozenset(strokes)
    orders = {"a": extra, "b": extra, "x": request}
    orders[lead] = request
    target = lead if link == "direct" else "x"

    def book(lane, blocked):
        jobs = orders[lane] - ({48} if blocked == lane else set())
        seats = 4 if lane == "x" and link == "reserve" else 3
        return route(world, d, moves, frozenset(jobs), seats, end)

    test = "".join(str(int(48 in book(target, act)[0])) for act in "-ab")
    causes = "".join(code for code, y in zip("ab", test[1:]) if y != test[0]) or "-"
    chosen = book(target, "-")[0]
    a, b = book("a", "-")[1], book("b", "-")[1]
    series = tuple(f"{int(t in request)}{int(t in chosen)}{int(t in strokes)}{a[t]}{b[t]}"
                   for t in range(end + 1))
    return test, causes, series


@cache
def agenda(y, turns, rule):
    # Project each departure forward independently. Marks beyond the horizon
    # need no exact due date. The counts are differences of cumulative flows.
    n = len(y)
    distance = int(rule[1:])
    slots = [0] * (n + 1)
    for i, sent in enumerate(y):
        if sent == "0":
            continue
        if rule[0] == "t":
            due = min(n, i + distance)
        else:
            budget = distance
            due = n
            for future in range(i + 1, n):
                budget -= int(turns[future])
                if budget == 0:
                    due = future
                    break
        slots[due] += 1
    full = []
    load = 0
    for t, sent in enumerate(y):
        load += int(sent) - slots[t]
        full.append(load >= 3)
    return tuple(slots[:n]), tuple(full)


def old_rules(old, mixed):
    y = "".join(row[1] for row in old)
    u = "".join(row[2] for row in old)
    good = []
    for kind in ("tm" if mixed else "t"):
        scale = len(y) if kind == "t" else u.count("1")
        for d in range(1, scale // 4 + 1):
            candidate = kind + str(d)
            arrivals, full = agenda(y, u, candidate)
            start = d if kind == "t" else [i for i, v in enumerate(u) if v == "1"][d]
            if all(str(arrivals[t]) == r[3] == r[4] for t, r in enumerate(old) if t >= start):
                good.append(candidate)
                require(not any(full[t] and y[t + 1] == "1" for t in range(47)), "old load")
    return tuple(good)


def choice(x, y):
    return "-" if x == y else "a" if x > y else "b"


def reconstruct(series, rules, report, sweep):
    y = "".join(s[1] for s in series)
    motor = "".join(s[2] for s in series)
    n = len(series)
    # For each surviving old rule, compute the first delivered contradiction
    # for each meter, separately including or ignoring observed zeros.
    readings = [(t, t if t < 48 else observed(report, t)) for t in range(n)]
    usable = [(t, s) for t, s in readings if s is not None and s < n]
    active = [0] * n
    contradicted = [0] * n
    retire = [[0] * (n + 1) for _ in range(4)]
    for i, rule in enumerate(rules):
        returns, full = agenda(y, motor, rule)
        bit = 2 ** i
        for t in range(47, n):
            if full[t]:
                active[t] += bit
            if t > 47 and full[t - 1] and y[t] == "1":
                contradicted[t] |= bit
        for k in (0, 1):
            misses = [(s, series[t][3 + k]) for t, s in usable
                      if t >= 48 and int(series[t][3 + k]) != returns[t]]
            retire[k][min((s for s, _ in misses), default=n)] += bit
            retire[k + 2][min((s for s, v in misses if v != "0"), default=n)] += bit
    ranks = {i: int(rule[1:]) * (3 if rule[0] == "t" else 4)
             for i, rule in enumerate(rules)}
    result = []
    masks = [2 ** len(rules) - 1] * 4
    excluded = 0
    points = {s: t for t, s in usable}
    latest = [-1, -1]
    amounts = [0, 0]
    for t in range(n):
        if t in points:
            e = points[t]
            for k in (0, 1):
                amount = int(series[e][3 + k])
                if amount:
                    latest[k] = e
                    amounts[k] += amount
        if t < 47:
            continue
        for k in range(4):
            masks[k] -= retire[k][t]
        a, b, pa, pb = masks
        union = a | b
        full = active[t]
        best = min((v for i, v in ranks.items() if union & 2 ** i), default=-1)
        keep = sum(2 ** i for i, r in ranks.items() if r == best)

        def label(x, z):
            if (x == 0) == (z == 0):
                return "-"
            letter = "a" if x else "b"
            return letter.upper() if ((x | z) & full) == (x | z) else letter

        calls = (label(a, b) + label(a & keep, b & keep) + label(pa, pb)
                 + choice(*latest) + choice(*amounts))
        rec = ".".join(map(str, (1, a, b, pa, pb, full, calls)))
        if sweep:
            excluded |= contradicted[t]
            reduced = union & ~excluded
            gate = int(calls[0] in "AB")
            agree = int(union > 0 and union == (full & union))
            viable = int(reduced > 0 and reduced == (full & reduced))
            fit = label(a & reduced, b & reduced).lower()
            rec += f"|{excluded}|{gate}{agree}{viable}{fit}"
        result.append(rec)
    return result


def inventory(data, arm):
    cases = list(records(data, arm + "_cases"))
    expected = set(expected_keys(arm))
    actual = {tuple(c[k] for k in FIELDS) for c in cases}
    require(actual == expected and len(expected) == len(cases), arm + " calendar")
    flows = [tuple(r["request_output_stroke_a_b"].split("/"))
             for r in records(data, arm + "_flows")]
    notes = [r["record"] for r in records(data, arm + "_notes")]
    tapes = [[notes[int(i)] for i in r["notes"].split("/")]
             for r in records(data, arm + "_tapes")]
    book = json.loads(data[arm + "_book.json"])
    old = tuple(book["old"].split("/"))
    require(len(old) == 48 and book["slots"] == 3, "old record")
    require({row[1] for row in old if row[0] == "1"} == {"1"}, "constant reply")
    rules = old_rules(old, arm in ("joint", "sweep"))
    require(list(rules) == book["rules"], "training fit")
    end = 95 if arm == "dev" else 119
    require(book["last"] == end, "horizon")
    checks = {}
    for i, c in enumerate(cases):
        require(i == int(c["id"]), "row order")
        test, effect, series = physical(arm, c["world"], int(c["distance"]), int(c["gap"]),
                                        int(c["wait"]), int(c["rush"]), c["drive"],
                                        c["neighbor"], c["lead"], c["link"])
        fi, ti = int(c["flow"]), int(c["tape"])
        require(test == c["test"] and effect == c["effect"], (arm, i, "effect"))
        require(series == old + flows[fi], (arm, i, "dispatch and release"))
        key = fi, c["report"]
        if key not in checks:
            audit = reconstruct(series, rules, c["report"], arm == "sweep")
            require(audit == tapes[ti] and audit[0] == book["initial"], (arm, i, "decision"))
            checks[key] = ti
        require(checks[key] == ti, "nondeterministic history")
    require(set(checks.values()) == set(range(len(tapes))), "unused tapes")
    require({i for i, _ in checks} == set(range(len(flows))), "unused flows")
    raw_arrivals = list(records(data, arm + "_arrival"))
    require(len(raw_arrivals) == 3 * (end - 47), "arrival table")
    for r in raw_arrivals:
        s = observed(r["report"], int(r["occur"]))
        state = "missing" if s is None else "late" if s > end else "received"
        require(r["seen"] == (str(s) if s is not None else "") and r["state"] == state,
                "availability")
    route.cache_clear()
    agenda.cache_clear()
    physical.cache_clear()
    return cases, flows, tapes, rules

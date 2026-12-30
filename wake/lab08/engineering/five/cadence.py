"""Separate a one-record lag, misplaced durations and confirmation."""

from collections import Counter, defaultdict
from itertools import product
from typing import NamedTuple

from localrule import next_wait
from measure import grade, METRICS, SUM, table
from starter import actions, compact, perturb, require, serve


class Episode(NamedTuple):
    length: int
    fixed: str
    order: str
    tail_shift: int
    pause: int


RULES = ("now", "erase", "always", "onlyA", "onlyB", "one", "three", "wrong",
         "lag", "confirm", "confirm3", "rollW", "rollC", "repair")


def grid(held):
    lengths = range(13, 25) if held else range(1, 13)
    exceptions = (0, 4, 5, 6) if held else (0,)
    for values in product(lengths, "AB", ("A", "B", "AB", "BA"), range(-2, 3), exceptions):
        yield Episode(*values)


def calendar(c):
    shifts = [2, -2] + [0] * c.length + [c.tail_shift] * 8
    if c.pause:
        shifts[c.pause + 1] = 2
    for i, x in enumerate(shifts):
        a = 3 + 12 * i
        yield (a, a + x) if c.fixed == "A" else (a + x, a)


def confirm(history, now, span):
    best, consecutive, due = None, 0, 0
    for a, s, f in history:
        require(f <= now, "premature observation")
        cost = f - s
        if a == s:
            if best is not None and cost > best + 1:
                consecutive += 1
            else:
                consecutive = 0
            due = span if consecutive >= 2 else 0
        else:
            consecutive = 0
            due = 0 if cost > best else max(due - 1, 0)
        best = cost if best is None else min(cost, best)
    return int(due > 0)


def decide(label, past, now):
    if label in ("confirm", "confirm3"):
        return confirm(past, now, 1 if label == "confirm" else 3)
    if label == "lag":
        past = past[:-1]
    if label == "wrong":
        past = perturb(past, True, None)
    if label == "erase":
        past = ()
    return next_wait(past, now, 1 if label == "one" else 3)


def trial(c, method, pinned=None, change=None):
    a, b = [], []
    for i, requests in enumerate(calendar(c)):
        waits = []
        for s, past in enumerate((a, b)):
            now = requests[s]
            require(not past or past[-1][2] <= now, "uncleared work")
            if pinned is not None:
                wait = pinned[i][s]
            elif method in ("now", "always", "onlyA", "onlyB"):
                wait = int(i > 0 and method in ("always", "only" + "AB"[s]))
            else:
                key = method
                if method == "repair":
                    key = "three" if change == (now, s, i) else "wrong"
                wait = decide(key, tuple(past), now)
            require(wait in (0, 1) and (i or not wait), "first action")
            waits.append(wait)
        left, right = serve(1, c.order, i, requests, waits)
        a.append(left)
        b.append(right)
    return tuple(a), tuple(b)


def family(c):
    logs = {k: trial(c, k) for k in RULES[:-3]}
    for key, origin in (("rollW", "wrong"), ("rollC", "confirm")):
        path = actions(logs[origin])
        logs[key] = trial(c, key, pinned=path[:1] + path[-1:] + path[1:-1])
        require(tuple(map(sum, zip(*path))) == tuple(map(sum, zip(*actions(logs[key])))),
                "budget")
    choices = []
    for side, history in enumerate(logs["wrong"]):
        for i, (now, sub, _) in enumerate(history):
            if decide("three", history[:i], now) != sub - now:
                choices.append((now, side, i))
                break
    switch = min(choices, default=None)
    logs["repair"] = trial(c, "repair", change=switch)
    return logs, switch


def compare(c, index, logs, switch):
    w = actions(logs["wrong"])
    x = actions(logs["confirm"])
    lag = actions(logs["lag"])
    stage = slice(2, c.length + 2)
    k = next((i for i, (a, b) in enumerate(zip(w, x)) if a != b), "")
    out = [index, int(w[stage] == x[stage]), int(w == x),
           int(w[stage] == lag[stage]), int(w == lag), k]
    if switch is None:
        return (*out, "", "", "", "", "")
    now, s, pos = switch
    p = logs["wrong"]
    q = logs["repair"]
    require(all(h[:pos] == j[:pos] for h, j in zip(p, q)), "changed past in repair")
    require(p[s][pos][1] != q[s][pos][1], "no repaired action")
    impact = [q[j][pos][2] - p[j][pos][2] for j in (s, 1 - s)]
    full = sum(v[2] - u[2] for h, j in zip(p, q) for u, v in zip(h, j))
    return (*out, "AB"[s], now, *impact, full)


def breaks(index, base_index, slot, plain, disturbed):
    j = slot + 1
    for key in ("three", "wrong", "lag", "confirm", "confirm3"):
        real, other = plain[key], disturbed[key]
        a, b = actions(real), actions(other)
        require(a[:j + 1] == b[:j + 1], "anticipating a gap")
        same_elapsed = all(left[j][2] - left[j][1] == right[j][2] - right[j][1]
                           for left, right in zip(real, other))
        changed = next((i for i in range(j + 1, len(a)) if a[i] != b[i]), "")
        yield (index, base_index, key, slot, sum(a[j]), int(same_elapsed),
               int(changed != ""), changed)


def build(held=False):
    tag = "check" if held else "cycle"
    cases = list(grid(held))
    require(len(cases) == len(set(cases)) == (1920 if held else 480), "grid")
    sites, results, tests, contrasts = [], [], [], []
    schedules, lines = {}, {}
    cells = defaultdict(Counter)
    for i, c in enumerate(cases):
        timeline = "/".join(f"{a}.{b}" for a, b in calendar(c))
        sites.append((i, *c, schedules.setdefault(timeline, len(schedules))))
        logs, switch = family(c)
        if c.pause == 0:
            earlier, base = i, logs
        else:
            contrasts.extend(breaks(i, earlier, c.pause, base, logs))
        tests.append(compare(c, i, logs, switch))
        for policy in RULES:
            trace = lines.setdefault(compact(logs[policy]), len(lines))
            values = grade(logs["now"], logs[policy])
            results.append((i, policy, trace, *values))
            stats = dict(zip(METRICS, values))
            stats.update(n=1, jobs=2 * (c.length + 10))
            totals = {k: stats[k] for k in SUM}
            group = "fixed" if len(c.order) == 1 else "turns"
            for variant in ("all", group):
                for field in ("all", "length", "tail_shift"):
                    level = "*" if field == "all" else str(getattr(c, field))
                    cells[c.pause, variant, policy, field, level].update(totals)
    keys = ["pause", "group", "policy", "factor", "level"]
    out = {
        "cases": table(["id", *Episode._fields, "calendar"], sites),
        "arrivals": table(["calendar", "arrivalA_arrivalB"], enumerate(schedules)),
        "traces": table(["trace", "outsideA_queueA_outsideB_queueB"], enumerate(lines)),
        "runs": table(["id", "policy", "trace", *METRICS], results),
        "summary": table([*keys, *SUM], ((*k, *(v[f] for f in SUM))
                                         for k, v in sorted(cells.items()))),
        "match": table(("id confirm_pressure confirm_all lag_pressure lag_all first_difference "
                        "edited_side edited_tick own_delta other_delta full_delta").split(), tests),
    }
    if held:
        out["break"] = table(("id base policy position waits equal_elapsed action_changed "
                              "first_change").split(), contrasts)
    return {tag + "_" + name + ".csv": text for name, text in out.items()}

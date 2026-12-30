"""Independent composition counts and local histories for the hidden change."""

from collections import Counter
from itertools import product
from math import comb

from audit_site import (agree, allocate, assess, csv_output, csv_rows, ensure,
                        first_change, jobs_for, wait_from_last)


NAMES = ("now always onlyA onlyB erase one three keep double old flat rise "
         "fall wrong rotate splice informed").split()


def counts(n):
    # With k tests there are k+1 wait runs. For maximum R, run i may
    # contain 0 through R-i waits. Count bounded compositions by convolution.
    totals = Counter()
    for k in range(n + 1):
        previous = 0
        m = n - k
        for bound in range(k, n + 1):
            ways = [1] + [0] * m
            for i in range(k + 1):
                length = bound - i + 1
                updated, subtotal = [], 0
                for pos, v in enumerate(ways):
                    subtotal += v
                    if pos >= length:
                        subtotal -= ways[pos - length]
                    updated.append(subtotal)
                ways = updated
            if ways[m] != previous:
                totals[k, bound] = ways[m] - previous
            previous = ways[m]
        ensure(previous == comb(n, k), "incomplete probe count")
    return totals


def choice(method, row, scale, replacement):
    if method in ("one", "three", "keep", "erase", "now"):
        return wait_from_last(method, row)
    values = [end - s for _, s, _, end in row]
    if method == "wrong":
        values = values[-1:] + values[:-1]
    if method == "splice" and replacement is not None and len(row) >= replacement:
        i = replacement - 1
        values[i] = min(values[:i])
    evidence = []
    for i, (arrived, s, *_rest) in enumerate(row):
        floor = min(values[:i], default=values[i])
        if arrived == s and values[i] >= floor + 2:
            evidence.append(i)
        elif arrived == s or values[i] > floor:
            evidence.clear()
    if not evidence:
        return 0
    tries = len(evidence)
    elapsed = len(values) - evidence[-1] - 1
    if method == "double":
        gap = 1 << (tries - 1)
    elif method == "flat":
        gap = scale // 2 + int(scale % 2 == 1 and tries % 2 == 0)
    elif method == "rise":
        gap = min(tries - 1, scale)
    else:
        gap = (4 if method == "old" else scale) - tries + 1
    return int(elapsed < gap)


def rerun(method, work, focal, scale, turn, main):
    previous = {k: [] for k in "AB"}
    priority = "A" if focal == "B" else "B"
    edit = first_change(main) if main else None
    free = 0
    for i, request in enumerate(work):
        launch = {}
        for k in "AB":
            if method in ("always", "onlyA", "onlyB"):
                wait = int(i >= 3 and method in ("always", "only" + k))
            elif method == "informed":
                wait = int(0 < i - 2 < turn and k == focal)
            elif method == "rotate":
                j = (len(work) - 1 if i == 3 else i - 1) if i >= 3 else i
                wait = main[k][j][1] - main[k][j][0]
            else:
                replace = edit[1] if edit and k == edit[0] else None
                wait = choice(method, previous[k], scale, replace)
            launch[k] = request[k] + wait
        start, free = allocate(launch, priority, 1, free)
        for k in "AB":
            previous[k].append((request[k], launch[k], start[k], start[k] + 1))
    return previous


def total(row):
    return sum(f - a for a, _, _, f in row)


def verify_transition(data, held):
    n, scale = (35, 7) if held else (14, 4)
    label = "long" if held else "short"
    get = lambda name: csv_rows(data[f"{label}_{name}.csv"])
    hist = {(int(r["tests"]), int(r["worst"])): int(r["words"]) for r in get("words")}
    ensure(hist == counts(n) and sum(hist.values()) == 2 ** n, "composition counts")
    ensure(min(x[1] for x in hist) == scale and hist[scale, scale] == 1, "attained bound")
    traces = get("traces")
    runs = iter(get("runs"))
    sites = product("AB", [-2, 2], range(1, n + 2))
    summaries = {key: Counter() for key in NAMES}
    same = {key: set() for key in NAMES}
    saved = {}
    for i, ((focal, delta, turn), case) in enumerate(zip(sites, get("cases"), strict=True)):
        other = "B" if focal == "A" else "A"
        work = jobs_for((1, focal, other, 2, turn, n + 1 - turn, delta))
        clock = "/".join(str(p["A"]) + "." + str(p["B"]) for p in work)
        agree(case, dict(id=i, focal=focal, shift=delta, change=turn, n=n,
                         scale=scale, arrivals=clock), "hidden site")
        paths = {}
        for mode in NAMES:
            paths[mode] = rerun(mode, work, focal, scale, turn, paths.get("fall"))
        for mode in NAMES:
            r = next(runs)
            ensure(r["policy"] == mode and int(r["id"]) == i, "retry row order")
            history = paths[mode]
            trace = traces[int(r["trace"])]["outsideA_queueA_outsideB_queueB"]
            ensure(len(trace.split("/")) == len(work), "truncated trace")
            for j, step in enumerate(trace.split("/")):
                for side, code in zip("AB", [step[:2], step[2:]]):
                    a, sub, start, done = history[side][j]
                    ensure((sub - a, start - sub) == tuple(map(int, code)), "retry log")
                    ensure(j >= 3 or sub == a, "different lead-in")
            stats = assess(history, paths["now"])
            cost = {k: total(history[k]) - total(paths["informed"][k]) for k in "AB"}
            tests = [t for t, (a, sub, _, _) in enumerate(history[focal][3:], 1) if a == sub]
            prior = len([t for t in tests if t < turn])
            late = n + 1 - turn - (len(tests) - prior)
            detect = min((t for t in tests if t >= turn), default="")
            stats.update(early_tests=prior, late_waits=late, first_free_test=detect,
                         extra_self=cost[focal], extra_other=cost[other], higher_cost=max(cost.values()))
            agree(r, stats, (mode, i))
            if mode not in ("always", "onlyA", "onlyB"):
                ensure(all(job[0] == job[1] for job in history[other]), "nonconstant other")
                ensure((cost[focal], cost[other]) == (prior + late, prior), "wrong regret")
            if mode == "rotate":
                for k in "AB":
                    ensure(sum(s - a for a, s, _, _ in history[k]) ==
                           sum(s - a for a, s, _, _ in paths["fall"][k]), "wait budget")
            group = summaries[mode]
            group.update({k: v for k, v in stats.items() if type(v) is int})
            group["max_extra"] = max(group["max_extra"], max(cost.values()))
            group["unseen"] += int(turn <= n and detect == "")
            group["n_cases"] += 1
            if turn == n + 1:
                same[mode].add(prior)
            if mode in ("fall", "rise", "flat", "double", "keep", "three", "old"):
                saved[focal, delta, turn, mode] = history[focal], detect, cost[focal]
    ensure(next(runs, None) is None, "extra outcomes")
    for s in get("summary"):
        mode = s["policy"]
        group = summaries.pop(mode)
        steady = "/".join(str(x) for x in sorted(same[mode]))
        ensure(steady == s["steady_tests"], "wrong sustained test count")
        agree(s, {k: group[k] for k in s if k not in ("policy", "steady_tests")}, mode)
    ensure(not summaries, "missing retry summary")

    rows = []
    for (side, delta, t, mode), (history, detect, excess) in saved.items():
        steady = saved[side, delta, n + 1, mode][0]
        until = detect or n + 1
        # Same arrivals, own submissions and returns up to the successful probe.
        ensure(history[:until + 2] == steady[:until + 2], "premature distinction")
        if detect:
            j = detect + 2
            ensure(history[j][:2] == steady[j][:2] and
                   history[j][3] + 2 == steady[j][3], "wrong revealing completion")
        if t <= n:
            rows.append((side, delta, t, mode, until - 1, detect, excess))
    return csv_output(["focal", "shift", "change", "policy", "same_through",
                       "revealing_test", "extra_self"], rows)

"""One matched memory intervention per upstream. No selection by outcome."""

from collections import Counter, defaultdict
from heapq import heappop, heappush

from first import compact, pretty
from ledger import bill, costs_update, flags, fresh_costs, limits, low, outcome
from peak import Peak
from rig import expand, inputs, make_job, mask, note, pins, require, run, waiting


MODES = ("omit", "swap", "rotate", "reverse", "clear")


def alter(notes, mode):
    """Transform returned associations only, preserving physical receipts."""
    records = list(notes)
    if mode == "clear":
        return []
    if mode == "omit":
        return records[:-1]
    if mode == "reverse":
        return records[::-1]
    positions = [t[0] for t in records]
    if mode == "swap":
        if len(positions) > 1:
            positions[-2:] = positions[-2:][::-1]
    elif mode == "rotate":
        positions = positions[-1:] + positions[:-1]
    else:
        raise ValueError("unknown intervention")
    return [(x, *entry[1:]) for x, entry in zip(positions, records, strict=True)]


def resume(rig, factual, cut, mode):
    if cut is None:
        return factual
    drive = Peak(rig.m, rig.w, rig.r+rig.d)
    delivered = inputs(rig, factual, cut)
    require(any(n[3] > rig.r+rig.d for _, n in delivered), "latch evidence")
    drive.engaged = True
    for entry in alter((n for _, n in delivered), mode):
        drive.receive(*entry)
    rows = factual[:cut]
    waiting_for = []
    for i, row in enumerate(rows):
        if 64*i + row.known > 64*cut:
            heappush(waiting_for, (64*i+row.known, i))
    for i in range(cut, rig.count()):
        while waiting_for and waiting_for[0][0] <= 64*i:
            _, j = heappop(waiting_for)
            drive.receive(*note(rig.m, rows[j]))
        x = factual[i].pattern
        job = make_job(rig, i, x, drive.choose(pins(rig.m, x)))
        rows.append(job)
        heappush(waiting_for, (64*i+job.known, i))
    return rows


def read_peaks(rig, rows, cut, latch):
    drive = Peak(rig.m, rig.w, rig.r+rig.d)
    queue = []
    markers = {}
    categories = defaultdict(int)
    labels = {"latch": latch, "cut": cut, "last": rig.count()-1}
    for i, row in enumerate(rows):
        while queue and queue[0][0] <= 64*i:
            _, j = heappop(queue)
            drive.receive(*note(rig.m, rows[j]))
        pos = pins(rig.m, row.pattern)
        verdict = drive.verdict(pos) if drive.engaged else "before"
        categories[verdict] |= 1 << i
        require((rig.w if verdict not in ("before", "yes") else 0) == row.wait, "decision replay")
        for name, at in labels.items():
            if i == at:
                high = max(map(abs, drive.strain))
                leaders = mask(abs(y) == high and high > 0 for y in drive.strain)
                markers[name] = [at, leaders, drive.strain.copy()]
        heappush(queue, (64*i+row.known, i))
    return markers, categories


def summarize_branch(rig, routes, old, factual, f, cut, changed, tallies, costs):
    cf = flags(rig, old, changed)
    different = f["actual"] ^ cf["actual"]
    if cut is not None:
        require(changed[:cut] == factual[:cut], "changed the past")
    first = 1 << cut if cut is not None else 0
    previous = {"old": f["old"], "changed": first}
    for route in routes:
        base, _ = outcome(rig, old, factual, f, route)
        test, _ = outcome(rig, old, changed, cf, route)
        rows = bill(factual, changed, previous, route, limits(rig, route))
        counters = dict(cases=1, cut=int(cut is not None), cut_changed=int(bool(first & different)),
                        later_changed=int(bool(different & ~first)), any_changed=int(bool(different)),
                        changed_jobs=different.bit_count(), wrong_jobs=test["mistake_jobs"],
                        wrong=test["wrong"], primary=test["primary"], harm_vs_old=test["harmful"],
                        primary_lost=int(base["primary"] and not test["primary"]),
                        primary_added=int(test["primary"] and not base["primary"]),
                        harm_vs_real=int(any(p.slower for p in rows)),
                        gain_vs_real=int(any(p.faster for p in rows)))
        for group in ("all", rig.kind(), rig.tape, "lag_" + str(rig.lag)):
            tallies[group].update(counters)
        costs_update(costs, rows)


def forks(label, grid, routes, size):
    data = []
    counts = {mode: defaultdict(Counter) for mode in MODES}
    costs = {mode: fresh_costs() for mode in MODES}
    stages = defaultdict(Counter)
    for index, rig in enumerate(grid):
        old, factual = run(rig), run(rig, Peak)
        f = flags(rig, old, factual)
        latch = low(f["old"])
        cut = low(f["changed"] & f["first_pattern"])
        where, votes = read_peaks(rig, factual, cut, latch)
        record = dict(index=index, markers=where, votes=votes, action={})
        seen = [] if cut is None else [j for j, _ in inputs(rig, factual, cut)]
        record["delivered"] = seen
        stats = Counter(upstream=1, cut=int(cut is not None), latch=int(latch is not None))
        for marker, (_, bits, _) in where.items():
            stats[marker+"_unique"] += bits.bit_count() == 1
            stats[marker+"_empty"] += bits == 0
            stats[marker+"_multiple"] += bits.bit_count() > 1
        for state, value in votes.items():
            stats[state+"_jobs"] += value.bit_count()
        for group in ("all", rig.kind(), rig.tape, "lag_" + str(rig.lag)):
            stages[group].update(stats)
        for mode in MODES:
            other = resume(rig, factual, cut, mode)
            bits = waiting(other)
            require(expand(rig, bits) == other, "branch clocks")
            record["action"][mode] = bits
            summarize_branch(rig, routes, old, factual, f, cut, other, counts[mode], costs[mode])
        data.append(compact(record))
    require(len(data) == size, "upstream size")
    return {label+"_forks.jsonl": "".join(data),
            label+"_forks.json": pretty(dict(upstream=stages, counts=counts, relative_costs=costs))}

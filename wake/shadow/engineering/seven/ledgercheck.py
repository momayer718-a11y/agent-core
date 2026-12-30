"""Reference replay by exhaustive truth tables, projections and job categories.

Uses only the frozen ledger files. No import of the plant, learner, scoring
implementation or column-set module.
"""

from collections import Counter, defaultdict
from functools import lru_cache
from itertools import combinations, product
from pathlib import Path
import csv
import json

HERE = Path(__file__).resolve().parent
BASIC = ("keep", "lift", "ever", "raw", "exact", "one")
EDITS = ("", "_drop", "_swap", "_reverse")


def ensure(ok, context):
    if not ok:
        raise ValueError(context)


def rows(name):
    with (HERE/name).open(encoding="utf-8") as stream:
        yield from csv.DictReader(stream)


def two_input_tables(d):
    n = 1 << d
    differences = [sum(1 << x for x in range(n) if not x & (1 << bit)) for bit in range(d)]
    # Compare the two halves of each column's repeated blocks.
    return [w for w in range(0, 1 << n, 2)
            if sum(bool((w ^ (w >> (1 << i))) & select)
                   for i, select in enumerate(differences)) <= 2]


def other_tables():
    tables = set()
    for subset in combinations(range(4), 3):
        values = [[bool(x & (1 << k)) for k in subset] for x in range(16)]
        def encode(f):
            return sum(1 << x for x, v in enumerate(values) if f(v))
        for counts in ({3}, {1, 2, 3}, {1, 3}, {2, 3}):
            tables.add(encode(lambda v: sum(v) in counts))
        for veto in range(3):
            tables.add(encode(lambda v: sum(v) and not v[veto]))
    return sorted(tables)


@lru_cache(maxsize=16)
def projections(d):
    return tuple(sum(1 << k for k in group) for size in range(d+1)
                 for group in combinations(range(d), size))


@lru_cache(maxsize=8192)
def consistent(d, fast, slow, bounded):
    chosen = []
    for cols in projections(d):
        if bounded and cols.bit_count() > 2:
            continue
        if not bounded and any(sub & cols == sub for sub, _, _ in chosen):
            continue
        low = {x & cols for x in fast}
        high = {x & cols for x in slow}
        if low.isdisjoint(high):
            chosen.append((cols, low, high))
    return chosen


def opinion(d, arm, x, fast, slow):
    if arm == "exact":
        return "S" if x in slow else "F" if x in fast else "U"
    rules = consistent(d, fast, slow, arm == "B")
    if not rules:
        return "C"
    if arm == "one":
        rules = rules[:1]
    lows = highs = 0
    for cols, low, high in rules:
        lows += x & cols in low
        highs += x & cols in high
    if lows == len(rules):
        return "F"
    if highs == len(rules):
        return "S"
    return "D" if lows and highs else "U"


def as_tuple(number, size):
    return tuple((number >> j) & 1 for j in range(size))


def interventions(actions, stopped):
    if 1 not in actions:
        return ()
    i = actions.index(1)
    return i, max(j for j in range(i) if stopped[j]), max(j for j in range(1, i) if not stopped[j])


def replay(d, xs, truth, arm, target=(), forced=()):
    label, _, change = arm.partition("_")
    actions, reasons, fees, seen = [], [], [], []
    low, high = frozenset(), frozenset()
    for j, (x, stopped) in enumerate(zip(xs, truth, strict=True)):
        if change and target and j == target[0]:
            _, a, b = target
            if change == "reverse":
                seen = seen[:1]+list(reversed(seen[1:]))
            if change == "drop":
                seen = [(i, v, z) for i, v, z in seen if i != a]
            if change == "swap":
                seen = [(i, v, 1-z if i in (a, b) else z) for i, v, z in seen]
            low = frozenset(v for _, v, z in seen if not z)
            high = frozenset(v for _, v, z in seen if z)
        mark = "-"
        if label == "lift":
            use = 1
        elif label == "keep":
            use = 0
        elif label == "ever":
            use = int(bool(high))
        elif label == "raw":
            use = x % 2
        else:
            mark = opinion(d, label, x, low, high)
            use = int(mark == "S")
        if forced and forced[j]:
            use = 0
        actions.append(use)
        reasons.append(mark)
        fees.append("4" if use else "6" if stopped else "3")
        if not use:
            seen.append((j, x, stopped))
            if stopped:
                high = high.union((x,))
            else:
                low = low.union((x,))
    return tuple(actions), "".join(reasons), "".join(fees)


def stats(xs, q, acts, marks):
    n = len(xs)
    period = (n-2)//2
    first = acts.index(1) if 1 in acts else n
    hits = {i for i in range(n) if acts[i] and q[i]}
    errors = {i for i in range(n) if acts[i] and not q[i]}
    misses = {i for i in range(n) if not acts[i] and q[i]}
    good, bad = len(hits), len(errors)
    fresh = {i for i in range(2, n) if xs.index(xs[i]) == i}
    gap = {i for i, reason in enumerate(marks) if reason not in "SF-"}
    twice = sum(i+period in errors for i in errors if 2 <= i < 2+period)
    reuse = sum(i+period in hits and any(not q[j] and not acts[j] for j in range(i+1, i+period))
                for i in hits if 2 <= i < 2+period)
    alone = {j for j in range(1, n-1) if acts[j-1:j+2] == (0, 1, 0)}
    p = dict(scenes=1, jobs=n, opportunities=sum(q), none=int(not any(q)),
             used=sum(acts), active=int(any(acts)), hit=good, wrong=bad, skipped=len(misses),
             error=int(bool(bad)), repeated_wrong=twice, trapped=int(bool(twice)),
             new=len(fresh), novel_hit=len(fresh & hits), novel_wrong=len(fresh & errors),
             transfer=int(bool(fresh & hits)), new_unknown=len(fresh & gap),
             seen_unknown=len(gap-fresh-{0, 1}), initial_unknown=len(gap & {0, 1}),
             before_skip=sum(j < first for j in misses), first_good=int(first in hits),
             first_bad=int(first in errors), later_good=len(hits-{first}), later_bad=len(errors-{first}),
             later_skip=sum(j > first for j in misses), single=len(alone),
             isolated_good=sum(q[j-1:j+2] == (0, 1, 0) for j in alone),
             returned=sum(a > b for a, b in zip(acts, acts[1:])),
             reused=reuse, recurrence=int(bool(reuse)), end=acts[-1], no_next_clue=int(n-1 in misses))
    for mark in "FSUDC":
        p["view_"+mark] = marks.count(mark)

    # Four independently priced cells in order: moving/held, moving/separate,
    # stopped/held, stopped/separate. Times include both assembly dependencies.
    times = ((3, 4, 6, 4), (3, 5, 6, 3), (5, 7, 8, 6))
    buckets = (n-sum(q)-bad, bad, len(misses), good)
    better, worse = True, False
    for side, (cost, limit) in enumerate(zip(times, (4, 4, 6))):
        bill = sum(t*k for t, k in zip(cost, buckets))
        save = cost[0]*(n-sum(q))+cost[2]*sum(q)-bill
        peak = max(t for t, k in zip(cost, buckets) if k) - cost[2 if any(q) else 0]
        late = sum(k for t, k in zip(cost, buckets) if t > limit)-sum(q)
        loss = bad*(cost[1]-cost[0])
        for key, value in zip(("saving", "peak", "late", "lost", "total"),
                              (save, peak, late, loss, bill)):
            p[key+str(side)] = value
        better &= save > 0 and max(peak, late) <= 0
        worse |= min(save, -peak, -late) < 0
    p.update(joint=int(better), clean=int(not bad), worse=int(worse),
             safe_joint=int(better and not bad), safe_transfer=int(bool(fresh & hits) and not bad))
    return p


def verify_block(name, totals, d, wires, learners, expected):
    period = 2**d
    keys = set(product(wires, range(period), range(1, period, 2)))
    ensure(len(keys) == expected, "incorrect number of cases")
    groups = defaultdict(Counter)
    for row in rows(name):
        width, wire, offset, stride = [int(row.pop(k)) for k in ("width", "wire", "offset", "stride")]
        keys.remove((wire, offset, stride))
        ensure(width == d, "width")
        phase = offset
        digits = []
        for _ in range(period):
            digits.append(phase)
            phase = (phase+stride) % period
        xs = [0, 0]+digits*2
        q = tuple(int(bool(wire & (1 << x))) for x in xs)
        ensure([int(x, 16) for x in row.pop("inputs")] == xs, "input tape")
        ensure(as_tuple(int(row.pop("stopped"), 16), len(q)) == q, "belt tape")
        ensure(q[:2] == (0, 0), "habit did not beat the alternative at the start")
        targets, originals = {}, {}
        for arm in BASIC+tuple(b+e for b in learners for e in EDITS):
            group, _, edit = arm.partition("_")
            at = targets.get(group, ())
            acts, view, fees = replay(d, xs, q, arm, at)
            code = int(row.pop(arm), 16)
            ensure(0 <= code < (1 << len(xs)) and as_tuple(code, len(xs)) == acts,
                   (name, wire, offset, stride, arm, "actions"))
            p = stats(xs, q, acts, view)
            if arm in learners:
                originals[arm] = acts
                targets[arm] = interventions(acts, q)
                ensure(row.pop(arm+"_view") == view and row.pop(arm+"_receipts") == fees,
                       (name, wire, offset, stride, arm, "receipts"))
                ensure(row.pop(arm+"_edit") == ".".join(map(str, targets[arm])), "edit index")
            if edit and at:
                p.update(edited=1, immediate=int(acts[at[0]] == 0),
                         any_change=int(acts != originals[group]))
            groups[arm].update(p)
        ensure(not row, "unexpected columns")
    ensure(not keys, "missing cases")
    ensure({name: dict(c) for name, c in groups.items()} == totals, "totals")
    print(name, expected, "scenes", expected*len(groups), "arm traces checked", flush=True)


def check_dev():
    verify_block("dev.csv", json.loads((HERE/"dev_totals.json").read_text()),
                 3, two_input_tables(3), ("M",), 608)


def certificates(filename, name, wires):
    # List possible circuits from scratch. For a decisive old receipt,
    # find an opposing circuit with exactly one mismatch in the old records.
    counts = Counter()
    pool = set(wires)
    active = [{w for w in pool if (w >> v) & 1} for v in range(16)]
    for row in rows(filename):
        xs = [int(x, 16) for x in row["inputs"]]
        q = as_tuple(int(row["stopped"], 16), len(xs))
        moves = as_tuple(int(row[name], 16), len(xs))
        reasons = row[name+"_view"]
        viable = pool
        history, mistakes = [], 0
        for j, (action, x, stopped) in enumerate(zip(moves, xs, q, strict=True)):
            possibilities = {int(w in active[x]) for w in viable}
            state = {frozenset(): "conflict", frozenset([0]): "stay",
                     frozenset([1]): "can", frozenset([0, 1]): "open"}[frozenset(possibilities)]
            counts[state] += 1
            counts["early_use"] += int(action and possibilities != {1})
            counts["passed"] += int(not action and possibilities == {1})
            counts["second_skip"] += int(j >= 18 and stopped > action)
            counts["second_error"] += int(j >= 18 and action > stopped)
            if name == "B":
                expected = {"conflict": "C", "stay": "F", "can": "S"}
                if j:
                    ensure(reasons[j] in expected.get(state, "DU"), ("frontier", row["wire"], j))
                ensure(action == (possibilities == {1}), "inference vs decision")
            if action > stopped:
                counts["wrong_"+state] += 1
                mistakes += 1
            if action and stopped and xs.index(x) == j and possibilities == {1}:
                counts["novel_certified_correct"] += 1
                counts["several"] += int(len(viable) >= 2)
                causes = set()
                for w in pool-active[x]:
                    different = [i for i in history if (w in active[xs[i]]) != q[i]]
                    if len(different) == 1:
                        causes.add(different[0])
                counts["depends"] += int(bool(causes))
                disagreement = any(reasons[k] == "D" for k in causes)
                counts["disagreement"] += int(disagreement)
                counts["one_and_again"] += int(disagreement and j < 18 and moves[j+16]
                                                and moves[j-1:j+2] == q[j-1:j+2] == (0, 1, 0))
            if not action:
                history.append(j)
                viable = {w for w in viable if (w in active[x]) == stopped}
        counts["inconsistent"] += int(not viable)
        counts["hidden"] += int(bool(mistakes and viable))
        counts["exposed"] += int(mistakes and not viable)
        counts["unique"] += int(len(viable) == 1)
        counts["several_left"] += int(len(viable) > 1)
    return dict(counts)


def check_held():
    totals = json.loads((HERE/"totals.json").read_text())
    evidence = json.loads((HERE/"evidence.json").read_text())
    ensure(set(totals) == set(evidence) == {"held", "outside"}, "test groups")
    wires = two_input_tables(4)
    for group, tables, n in (("held", wires, 4480), ("outside", other_tables(), 3584)):
        name = group+".csv"
        verify_block(name, totals[group], 4, tables, ("M", "B"), n)
        checks = {base: certificates(name, base, wires) for base in ("M", "B")}
        ensure(checks == evidence[group], (group, "independent certificates"))
        print(group, "compatible worlds and leave-one-out checks agree", flush=True)


if __name__ == "__main__":
    check_dev()
    check_held()

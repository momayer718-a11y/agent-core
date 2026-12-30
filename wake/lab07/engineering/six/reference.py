"""Independent ledger checker. No imports from the field or engineering code."""

from collections import Counter, defaultdict
from functools import lru_cache
from itertools import product
import json
from pathlib import Path


def demand(condition, why):
    if not condition:
        raise AssertionError(why)


def load(name):
    return json.loads(Path(name + ".json").read_text())


def records(name):
    with Path(name + ".jsonl").open(encoding="utf-8") as file:
        for line in file:
            yield json.loads(line)


def scenes(held):
    if not held:
        for a, shift, advance, s in product(["heat", "plain"], [0, 1, -3, 4], range(5), range(2)):
            yield (12, 24, 3, 5, 2, 6, 0, a, shift, advance, s)
        return
    for a in ("heat", "plain", "light"):
        for w in range(4, 6):
            for d in (2, 3):
                for p in (6, 14, 15):
                    for late in (0, 28-4, 28+3):
                        for shift in (0, 1, -3, 1+w):
                            for x in (0, 1, w-2, w-1, w, w+1):
                                for s in range(2):
                                    yield (16, 28, w, 2*d+3, d, p, late, a, shift, x, s)


def listing(key, shift=None, early=None):
    n, period, w, c, d, p, lag, plant, offset, lead, side = key
    return (n, period, w, c, d, p, lag, plant,
            offset if shift is None else shift, lead if early is None else early, side)


def original(key):
    n, side = key[0], key[10]
    waits = [0, 0]
    waits[side] = (1 << n) - 4
    return tuple(waits)


def unmask(key, mask):
    n, w = key[0], key[2]
    demand(len(mask) == 2 and all(type(v) is int and 0 <= v < 2**n for v in mask), "mask bounds")
    return [[int(v)*w for v in format(value, "0" + str(n) + "b")[::-1]] for value in mask]


@lru_cache(maxsize=3000)
def clocks(key, mask):
    """Replay submissions by absolute event sets instead of paired batch steps."""
    n, period, w, c, d, p, lag, plant, delta, lead, side = key
    arrivals = [list(range(period, (n+1)*period, period)) for _ in range(2)]
    arrivals[side][p] -= lead
    for j in range(4, n):
        arrivals[1-side][j] += delta
    waits = unmask(key, mask)
    sends = [[a+b for a,b in zip(ts, hs)] for ts,hs in zip(arrivals, waits)]
    streams = [[], []]
    for s in range(2):
        opposite = set(sends[1-s])
        for i, t in enumerate(sends[s]):
            preparation = d
            if t in opposite:
                preparation += c
            if plant == "heat" and t-1 in opposite:
                preparation -= 1
            if s == side and i == 1:
                preparation += 1
            receipt = 0
            if (s, i) == (side, p):
                receipt = lag
                if plant == "light" and lead > 0:
                    preparation -= 1
            end = t + preparation + 2
            streams[s].append([arrivals[s][i], waits[s][i], t, end, end+receipt])
            demand(preparation >= 1, "invalid preparation")
    for i in range(n-1):
        demand(max(x[i][3] for x in streams) <= min(x[i+1][0] for x in streams), "spillover")
    return streams


def delivered(rows, i, replace=None):
    """Build visible rows from arrivals and deliveries up to the i-th arrival."""
    now = rows[i][0]
    memory = []
    for j in range(i):
        a, hold, sent, end, receipt = rows[j]
        item = [now-a, hold, None, None, None]
        if sent <= now:
            item[2] = sent-a
        if replace is not None and replace[0] == j:
            if replace[1] is None:
                memory.append(item)
                continue
            end, receipt = replace[1]
        if receipt <= now:
            item[3:] = [end-a, receipt-a]
        memory.append(item)
    return memory


def first_difference(a, b):
    for i in range(len(a)):
        u, v = delivered(a, i), delivered(b, i)
        if u != v:
            differences = [(j, k) for j in range(i) for k in range(5) if u[j][k] != v[j][k]]
            j, k = min(differences)
            return [i, j, k, u[j][k], v[j][k]]
    return None


def decide(w, memory, rule):
    if len(memory) <= 1:
        return 0
    first, second = memory[0][3], memory[1][3]
    if second <= first:
        return 0
    if len(memory) == 2:
        return w
    initial = memory[2][3]
    if initial >= first or rule == "keep":
        return w if initial < first else 0
    intervals = [a[0]-b[0] for a, b in zip(memory, memory[1:])]
    usual = intervals[0]
    for idx, gap in enumerate(intervals[2:], 3):
        if gap >= usual:
            continue
        if rule == "calendar":
            return 0
        spent = memory[idx][3]
        if spent is None or spent == initial:
            return w
        if rule == "speed":
            return w if spent > initial else 0
        same_phase = usual == gap+w
        if spent > initial:
            return w if same_phase else 0
        if same_phase:
            return 0
        if rule == "relaxed" and gap+w > usual+1:
            return 0
        return w
    return w


def verify_actions(key, rows, rule, mode, counts):
    n, w, p, side = key[0], key[2], key[5], key[10]
    replacement = None
    if mode == "hide":
        replacement = (p, None)
    if mode == "swap":
        other = listing(key, shift=1-key[8])
        replacement = (p, clocks(other, original(other))[side][p][3:])
    for s, stream in enumerate(rows):
        for i, row in enumerate(stream):
            data = delivered(stream, i, replacement if s == side else None)
            demand(row[1] == decide(w, data, rule), (key, rule, mode, s, i))
        counts["local_decisions"] += len(stream)


def ledger(rows, promise):
    work = [row[3]-row[0] for row in rows]
    return [sum(work), max(work), sum(u > promise for u in work), sum(r[1] for r in rows),
            max(r[3] for r in rows), max(r[4] for r in rows)]


def comparison(key, base, trial):
    promise = sum((key[2], key[4], 2))
    results = []
    for s in (key[10], 1-key[10]):
        prev, current = base[s], trial[s]
        delta = [a-b for a,b in zip(ledger(prev, promise), ledger(current, promise))]
        saved, lost = 0, 0
        hits = [0]*4
        for i, (a, b) in enumerate(zip(prev, current, strict=True)):
            clock = a[3] - b[3]
            amount = clock - (a[0]-b[0])
            if amount > 0:
                hits[0] |= 1 << i
                saved += amount
            elif amount < 0:
                hits[1] |= 1 << i
                lost -= amount
            if clock:
                hits[2 if clock > 0 else 3] |= 1 << i
        demand(delta[0] == saved-lost, "expense")
        results.append(delta+[saved, lost]+hits)
    return results


def stats(delta):
    x, y = delta
    slow = bool(x[9] | y[9])
    c = Counter(cases=1, no_slower=int(not slow), any_slower=int(slow),
                unchanged=int(not (x[8] | x[9] | y[8] | y[9])),
                holder_gain_safe=int(x[0] > 0 and not slow),
                transferred=int(x[0] > 0 and y[9] != 0), strict_both_safe=int(min(x[0], y[0]) > 0 and not slow))
    c["some_faster"] = int(bool(x[8] | y[8]))
    c["loss_on_metrics"] = int(any(a < 0 for row in delta for a in row[:3]))
    c["worse_tail"] = int(x[1] < 0 or y[1] < 0)
    c["extra_late"] = int(x[2] < 0 or y[2] < 0)
    c["strict_both"] = int(not c["loss_on_metrics"] and x[0] > 0 and y[0] > 0)
    c["net"] = x[0] + y[0]
    c["net_up_but_slower"] = int(c["net"] > 0 and slow)
    for tag, row in zip(("holder_", "peer_"), delta):
        c[tag+"total_saved"] = row[0]
        c[tag+"saved_on_faster"] = row[6]
        c[tag+"lost_on_slower"] = row[7]
        for col, value in zip(("faster_jobs", "slower_jobs", "earlier_finishes", "later_finishes"), row[8:]):
            c[tag+col] = bin(value).count("1")
        c[tag+"hurt"] = int(any(a < 0 for a in row[:3]))
        c[tag+"any_slower"] = int(row[9] > 0)
    return c


def pair_ledger(key):
    sibling = listing(key, shift=1)
    s = key[10]
    a = clocks(key, original(key))
    b = clocks(sibling, original(sibling))
    first = first_difference(a[s], b[s])
    same = a[s] == b[s]
    if key[9] == 0:
        why = "no_early"
    elif key[5] == key[0]-1:
        why = "no_next"
    elif same:
        why = "same_history"
    else:
        why = "distinct" if first is not None else "late"
    losses = []
    for k, r in ((key, a), (sibling, b)):
        absent = listing(k, early=0)
        losses.append([v[7] for v in comparison(k, clocks(absent, original(k)), r)])
    return dict(key=list(key), first=first, peer_first=first_difference(a[1-s], b[1-s]),
                cause=why, physical_equal=same, losses=losses,
                free=all(y == [0, 0] for y in losses))


def ledger_count(pair):
    c = Counter(pairs=1)
    c[pair["cause"]] += 1
    found = pair["first"]
    c["physically_distinct"] += not pair["physical_equal"]
    c["seen"] += found is not None
    c["one_receipt_pending"] += found is not None and (found[3] is None or found[4] is None)
    c["seen_no_loss"] += found is not None and pair["free"]
    c["seen_with_loss"] += found is not None and not pair["free"]
    c["any_natural_loss"] += not pair["free"]
    return c


def alternatives(key, actual, counts):
    base_mask = original(key)
    n, w, p, side = key[0], key[2], key[5], key[10]
    base = clocks(key, base_mask)
    verify_actions(key, base, "keep", "actual", counts)
    demand(actual["rows"] == base, "physical rows")
    demand(actual["stats"] == [ledger(base[s], w+key[4]+2) for s in (side, 1-side)], "stats")
    inverse = list(base_mask)
    inverse[side] -= 8
    changed = clocks(key, tuple(inverse))
    formation = [changed[s][3][3]-base[s][3][3] for s in (side, 1-side)]
    demand(actual["formation"] == formation and min(formation) > 0, "original habit")
    mask = list(base_mask)
    mask[side] = sum(2**i for i in range(2, p+1))
    demand(actual["stop"] == mask, "full stop")
    absent = listing(key, early=0)
    original_calendar = clocks(absent, original(absent))
    natural = comparison(key, original_calendar, base)
    release = comparison(key, base, clocks(key, tuple(mask)))
    demand(natural == actual["natural"] and release == actual["release"], "physical controls")
    counts["cases"] += 1
    counts["jobs"] += 2*n
    return stats(natural), stats(release)


def action_ledger(key, rules, table, counts, totals, changed):
    endpoints = {}
    original_rows = clocks(key, original(key))
    p, side = key[5], key[10]
    for rule in rules:
        for mode in ("actual", "hide", "swap"):
            if mode == "swap" and key[8] not in (0, 1):
                continue
            tag = rule + "_" + mode
            x, y, stop, delta = table[tag]
            rows = clocks(key, (x, y))
            verify_actions(key, rows, rule, mode, counts)
            demand(all(a[:p+1] == b[:p+1] for a,b in zip(original_rows, rows)), "trial before event")
            demand(all(r[1] == 0 for r in rows[1-side]), "peer changed")
            earlier = [j for j in range(2, key[0]) if rows[side][j][1] == 0]
            demand(earlier == ([] if stop is None else list(range(stop, key[0]))), "first release")
            demand(stop is None or stop < key[0], "outside horizon")
            demand(comparison(key, original_rows, rows) == delta, "policy delta")
            values = stats(delta)
            values["stopped"] += stop is not None
            values["protected"] += key[8] == 0 and stop is None
            values["false_stop"] += key[8] == 0 and stop is not None
            values["unchanged_behavior"] += stop is None
            values["unresolved_no_next"] += key[0] == p+1
            totals[tag].update(values)
            if mode != "actual":
                base = table[rule+"_actual"]
                c = changed[tag]
                c["cases"] += 1
                c["different_actions"] += base[2] != stop
                c["different_holder_total"] += base[3][0][0] != delta[0][0]
                c["different_peer_total"] += base[3][1][0] != delta[1][0]
                c["lost_release"] += base[2] is not None and stop is None
                c["added_release"] += base[2] is None and stop is not None
            endpoints[tag] = (stop, delta)
            counts["action_arms"] += 1
    demand(set(table) == set(endpoints), "arm set")
    return endpoints


def pair_actions(pair, left, right, entries, summary):
    for tag, (off_left, delta_l) in left.items():
        off_right, delta_r = right[tag]
        t = None if tag.endswith("_hide") or pair["first"] is None else pair["first"][0]
        fork = next((i for i in range(pair["key"][0])
                     if ((off_left is not None and i >= off_left) !=
                         (off_right is not None and i >= off_right))), None)
        safe = all(v[9] == 0 for v in delta_l+delta_r)
        ready = (off_left is None and off_right is not None and t is not None and t <= off_right
                 and safe and delta_r[0][0] > 0)
        hit = ready and pair["free"]
        demand(entries[tag] == [t, fork, off_left, off_right, int(ready), int(hit)], "pair action")
        c = summary[tag]
        c["pairs"] += 1
        c["fork"] += fork is not None
        c["fork_without_evidence"] += fork is not None and (t is None or t > fork)
        c["kept_both"] += off_left is None and off_right is None
        c["stopped_both"] += off_left is not None and off_right is not None
        c["wrong_left"] += off_left is not None
        c["right_released"] += off_right is not None
        c["opposite_only"] += off_left is not None and off_right is None
        c["safe_after_evidence"] += ready
        c["hit"] += hit
        c["hit_strict_both"] += hit and delta_r[1][0] > 0
        c["would_pay_naturally"] += ready and not pair["free"]
        c["missed_free_split"] += t is not None and pair["free"] and not hit
    demand(set(left) == set(right) == set(entries), "pair arms")


def read_group(label, held):
    for plant in (("heat", "plain", "light") if held else ("heat", "plain")):
        yield from records(label + "_" + plant)


def inspect(held=False):
    base = "field" if held else "dev"
    checks = {"checked": ("calendar", "cautious", "relaxed")} if held else {
        "trial": ("calendar", "speed"), "step": ("cautious", "relaxed")}
    counts = Counter()
    summaries = defaultdict(Counter)
    visibility = Counter()
    totals = {k: defaultdict(Counter) for k in checks}
    changed = {k: defaultdict(Counter) for k in checks}
    pair_counts = {k: defaultdict(Counter) for k in checks}
    endpoints = {k: {} for k in checks}
    previous = None
    inputs = [scenes(held), read_group(base, held)] + [read_group(k, held) for k in checks]
    for key, old, *copies in zip(*inputs, strict=True):
        demand(tuple(old["scene"]) == key, "base key")
        natural, release = alternatives(key, old, counts)
        summaries["natural"].update(natural)
        summaries["release"].update(release)
        if key[-1] == 1:
            demand(previous["rows"][::-1] == old["rows"], "mirror")
        previous = old
        for (k, rules), arm in zip(checks.items(), copies, strict=True):
            demand(tuple(arm["scene"]) == key, "action key")
            values = action_ledger(key, rules, arm["arms"], counts, totals[k], changed[k])
            if key[8] in (0, 1):
                endpoints[k][key] = values
    base_notes = load(base)
    demand(dict(summaries) == base_notes["cases"]["all"], "calendar ledger")
    grid = (k for k in scenes(held) if k[8] == 0)
    inputs = [grid, records(base + "_pairs")] + [records(k + "_pairs") for k in checks]
    for key, actual, *entries in zip(*inputs, strict=True):
        pair = pair_ledger(key)
        demand(pair == actual, "local difference")
        visibility.update(ledger_count(pair))
        for k, row in zip(checks, entries, strict=True):
            demand(tuple(row["key"]) == key, "paired controls")
            peer = listing(key, shift=1)
            pair_actions(pair, endpoints[k][key], endpoints[k][peer], row["checks"], pair_counts[k])
    demand(visibility == base_notes["pairs"]["all"], "pair denominator")
    result = dict(totals=counts, visibility=visibility, controls={})
    for label in checks:
        report = load(label)
        demand(dict(changed[label]) == report["altered"], "interventions")
        for tag in totals[label]:
            demand(totals[label][tag] == report["totals"][tag]["all"], (label, tag, "outcomes"))
            demand(pair_counts[label][tag] == report["pairs"][tag]["all"], (label, tag, "pairs"))
            if tag.endswith("_actual"):
                result["controls"][label + "_" + tag] = dict(
                    stops=totals[label][tag]["stopped"], errors=totals[label][tag]["false_stop"],
                    paired=pair_counts[label][tag]["hit"])
    clocks.cache_clear()
    return result


if __name__ == "__main__":
    print(json.dumps(inspect(), indent=2, sort_keys=True))

"""Handoff of work in progress. Each state has its own reachable history."""

from collections import Counter, defaultdict
from itertools import combinations, product
from pathlib import Path

from cold import samples
from observe import group
from service import INPUTS, LAYOUTS, Futures, Plant, csv, digits

FILES = ("repeated", "warm_pairs", "warm_counts", "quiet", "reset")


def recurring(p, truth):
    version, logs, _ = samples(p)
    groups = group(logs)["trace"]
    rows = [("left", "right", "period", "failure_tick", "transient", "cycle")]
    for c, d in combinations(LAYOUTS, 2):
        if groups[version[c]] != groups[version[d]] or truth.kind[p.start[c]] == truth.kind[p.start[d]]:
            continue
        for pattern in product(INPUTS, repeat=4):
            seen = {}
            i, j = p.start[c], p.start[d]
            t = 0
            while (i, j, t % 4) not in seen:
                seen[i, j, t % 4] = t
                request = pattern[t % 4]
                if p.report[i][request] != p.report[j][request]:
                    rows.append((digits(c), digits(d), digits(pattern), t + 1, -1, -1))
                    break
                i, j = p.advance[i][request], p.advance[j][request]
                t += 1
            else:
                begin = seen[i, j, t % 4]
                rows.append((digits(c), digits(d), digits(pattern), -1, begin, t - begin))
    return csv(rows)


def layout_pairs(p, truth):
    for c in LAYOUTS:
        for d in LAYOUTS:
            if c <= d and truth.kind[p.start[c]] == truth.kind[p.start[d]]:
                yield c, d


def layer(c, d):
    return ("within" if c == d else "across", "min2" if min(c + d) >= 2 else "has1")


def idle_steps(p, truth, i, j):
    # Future equivalence is closed under another common idle input.
    for t in range(37):
        if truth.kind[i] == truth.kind[j]:
            return t
        i, j = p.advance[i][0], p.advance[j][0]
    return -1


def records():
    p = Plant()
    truth = Futures(p)
    weights = {c: p.reachable(c) for c in LAYOUTS}
    recurring_rows = recurring(p, truth)
    individual = [("left", "right", "stock", "left_load", "right_load", "idle_needed",
                   "length", "witness", "out_left", "out_right")]
    summary = [("left", "right", "scope", "type", "pairs", "immediate", "after_3",
                "after_36", "unresolved", "maximum")]
    policy = [("scope", "type", "idle", "pairs", "safe", "unsafe", "frozen_safe", "frozen_unsafe")]
    reset = [("from", "to", "nonempty", "different", "first_1", "first_2", "first_3", "first_4")]
    totals = defaultdict(Counter)
    for c, d in layout_pairs(p, truth):
        scope, label = layer(c, d)
        histogram = Counter()
        for i, j in product(weights[c], weights[d]):
            q = p.stock[i]
            if (c == d and i >= j) or not 0 < q < sum(c) or p.stock[j] != q:
                continue
            wait = idle_steps(p, truth, i, j)
            trial = truth.witness(i, j)
            a, b = p.run(i, trial)[1], p.run(j, trial)[1]
            if trial:
                assert a[:-1] == b[:-1] and a[-1] != b[-1] and wait != 0
            else:
                assert wait == 0
            histogram[wait] += 1
            individual.append((digits(c), digits(d), q, digits(p.states[i][1]), digits(p.states[j][1]),
                               wait, len(trial), digits(trial) or "-", digits(a) or "-", digits(b) or "-"))
        totals[scope, label].update(histogram)
        totals[scope, "all"].update(histogram)
        n = histogram.total()
        summary.append((digits(c), digits(d), scope, label, n, histogram[0],
                        sum(histogram[t] for t in range(4)), n - histogram[-1], histogram[-1],
                        max(histogram, default=-1)))
        if c == d:
            continue
        for origin, target in ((c, d), (d, c)):
            first = Counter()
            for i in weights[origin]:
                if p.stock[i]:
                    end, stream = p.run(i, [1] * 36)
                    blank, other = p.run(p.start[target], [1] * 36)
                    assert p.stock[end] == p.stock[blank] == 0 and sum(stream) == p.stock[i]
                    first[next((k for k, values in enumerate(zip(stream, other), 1)
                                if values[0] != values[1]), -1)] += 1
            reset.append((digits(origin), digits(target), first.total(), first.total() - first[-1],
                          *(first[k] for k in range(1, 5))))
    for key, histogram in sorted(totals.items()):
        n, success = histogram.total(), 0
        for t in range(37):
            success += histogram[t]
            policy.append((*key, t, n, success, n - success, histogram[0], n - histogram[0]))
    return recurring_rows, csv(individual), csv(summary), csv(policy), csv(reset)


if __name__ == "__main__":
    for name, content in zip(FILES, records(), strict=True):
        print(name, content.count("\n") - 1, len(content))
        if len(content) >= 4000000:
            raise ValueError("split the large table without dropping cases")
        Path(name + ".csv").write_text(content, encoding="utf-8")

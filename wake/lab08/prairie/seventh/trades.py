"""Reassign all edges of three or four dates, holding the other dates fixed."""
from functools import lru_cache
from itertools import combinations, permutations
from math import factorial

from calendar_test import check_round, circle, connected, start, step, table


def partitions(rows):
    """Unordered partitions, canonicalized by the partners of vertex zero."""
    n, k = len(rows[0]), len(rows)
    adj = [sum(1 << j for j in col) for col in zip(*rows)]
    all_people = (1 << n) - 1
    mate = [0] * n

    def perfect(free):
        if not free:
            yield tuple(mate)
            return
        bit = free & -free
        a = bit.bit_length() - 1
        choices = adj[a] & free
        while choices:
            pick = choices & -choices
            choices -= pick
            b = pick.bit_length() - 1
            mate[a], mate[b] = b, a
            yield from perfect(free - bit - pick)

    def parts(degree):
        if degree == 1:
            assert all(v.bit_count() == 1 for v in adj)
            yield (tuple(v.bit_length() - 1 for v in adj),)
            return
        first = adj[0] & -adj[0]
        mate[0] = first.bit_length() - 1
        mate[mate[0]] = 0
        for row in perfect(all_people - 1 - first):
            # Save endpoints before nested enumeration reuses mate.
            for i, j in enumerate(row):
                adj[i] -= 1 << j
            for other in parts(degree - 1):
                yield (row,) + other
            for i, j in enumerate(row):
                adj[i] += 1 << j
            mate[:] = row

    yield from parts(k)


def trace(plan):
    n = len(plan) + 1
    x = start(n, n - 1, n // 2 - 1)
    d = 1
    values = []
    for row in plan:
        x, d = step(x, row, d)
        values.append(d)
    return tuple(values)


def encode(plan):
    return "-".join("".join(format(j, "x") if j < 16 else "gh"[j - 16]
                            for j in row) for row in plan)


def label(indices):
    return ".".join(map(str, indices))


def batch(n, k):
    ordered = circle(n)
    check_round(ordered)
    ref = trace(ordered)
    summary = []
    records = {}
    joins = lru_cache(maxsize=8192)(connected)
    for dates in combinations(range(n - 1), k):
        touched = sorted({j for t in dates for j in (t - 1, t) if 0 <= j < n - 2})
        original = tuple(ordered[j] for j in dates)
        plan = list(ordered)
        # Count, any day above, end above, end tied, max end, max end ties.
        tally = [[0, 0, 0, 0, -1, 0] for _ in range(2)]
        base_seen = sets = 0
        for part in partitions(original):
            sets += 1
            for i in range(n):
                assert sorted(row[i] for row in part) == sorted(row[i] for row in original)
            assert all(row[row[i]] == i for row in part for i in range(n))
            for perm in permutations(part):
                for day, row in zip(dates, perm):
                    plan[day] = row
                c = int(all(joins(plan[j], plan[j + 1]) for j in touched))
                d = trace(plan)
                if perm == original:
                    assert c and d == ref
                    base_seen += 1
                stats = tally[c]
                stats[0] += 1
                over = False
                for i, (value, baseline) in enumerate(zip(d, ref)):
                    if value > baseline:
                        over = True
                    key = c, i
                    if key not in records or value > records[key][0]:
                        records[key] = value, dates, tuple(plan)
                stats[1] += over
                stats[2] += d[-1] > ref[-1]
                stats[3] += d[-1] == ref[-1]
                if d[-1] > stats[4]:
                    stats[4], stats[5] = d[-1], 1
                elif d[-1] == stats[4]:
                    stats[5] += 1
        assert base_seen == 1 and sum(t[0] for t in tally) == sets * factorial(k)
        for c, stats in enumerate(tally):
            if not stats[0]:
                stats[4] = ""
            summary.append([n, k, label(dates), sets, c, *stats, ref[-1], n - 1])
    peaks = []
    for (c, i), (value, dates, plan) in sorted(records.items()):
        check_round(plan)
        assert all(connected(a, b) for a, b in zip(plan, plan[1:])) == c
        assert trace(plan)[i] == value
        peaks.append([n, k, c, i + 1, value, ref[i], label(dates), encode(plan)])
    return summary, peaks


def batches():
    for n in (8, 10, 12, 14, 16, 18):
        for k in ((3, 4) if n <= 12 else (3,)):
            yield n, k


def tables(progress=None):
    summary, peaks = [], []
    for n, k in batches():
        a, b = batch(n, k)
        summary.extend(a)
        peaks.extend(b)
        if progress:
            progress(n, k, a, b)
    return {
        "trades.csv": table("n k dates sets connected count any_over end_over end_equal "
                            "best best_ties baseline power", summary),
        "peaks.csv": table("n k connected day best baseline dates witness", peaks),
    }

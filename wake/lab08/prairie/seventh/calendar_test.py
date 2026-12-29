"""Exact paired averaging. All data functions return text and never write files."""
import csv
from collections import Counter
from functools import cache
from io import StringIO
from math import factorial
from random import Random


def table(header, rows):
    buf = StringIO()
    out = csv.writer(buf, lineterminator="\n")
    out.writerow(header.split())
    out.writerows(rows)
    return buf.getvalue()


def paired(n, edges):
    mates = [None] * n
    for i, j in edges:
        assert i != j and mates[i] is None and mates[j] is None
        mates[i] = j
        mates[j] = i
    assert None not in mates
    return tuple(mates)


def circle(n):
    q = n - 1
    return tuple(paired(n, [(q, t)] + [((t - j) % q, (t + j) % q)
                                      for j in range(1, n // 2)])
                 for t in range(q))


def check_round(days):
    n = len(days) + 1
    for row in days:
        assert len(row) == n
        assert all(i != j and row[j] == i for i, j in enumerate(row))
    for i, col in enumerate(zip(*days)):
        assert set(col) == set(range(n)) - {i}


def start(n, a, b):
    return tuple((i == a) - (i == b) for i in range(n))


def step(x, row, mass):
    # The denominator doubles after each meeting.
    y = tuple(z + x[j] for z, j in zip(x, row))
    d = sum(z for z in y if z > 0)
    assert sum(y) == 0 and d <= 2 * mass
    return y, d


def run(x, days):
    d = sum(z for z in x if z > 0)
    for row in days:
        x, d = step(x, row, d)
    return x, d


def connected(p, q):
    seen = {0}
    todo = [0]
    while todo:
        i = todo.pop()
        for j in (p[i], q[i]):
            if j not in seen:
                seen.add(j)
                todo.append(j)
    return len(seen) == len(p)


def pairings(pool):
    if not pool:
        yield ()
        return
    for k in range(1, len(pool)):
        for more in pairings(pool[1:k] + pool[k + 1:]):
            yield ((pool[0], pool[k]),) + more


def code(days):
    # Only for n <= 8. Each digit gives the partner of its column.
    return "-".join("".join(map(str, row)) for row in days)


def exhaustive(n):
    # Each perfect matching covers n/2 edges. No edge can recur.
    choices = []
    for edges in pairings(tuple(range(n))):
        mask = sum(1 << (i * n + j) for i, j in edges)
        choices.append((mask, paired(n, edges)))
    full = sum(1 << (i * n + j) for i in range(n) for j in range(i + 1, n))
    first, matching = choices[0]
    assert matching == tuple(i ^ 1 for i in range(n))
    hist = Counter()
    best = {}
    days = [matching]

    @cache
    def available(used):
        return tuple((mask, row) for mask, row in choices if not mask & used)

    @cache
    def joins(p, q):
        return connected(p, q)

    def extend(used, x, d, spans):
        if used == full:
            assert len(days) == n - 1
            hist[int(spans), d] += 1
            if spans not in best or d > best[spans][0]:
                best[spans] = d, tuple(days)
            return
        for mask, row in available(used):
            y, newd = step(x, row, d)
            more = spans and joins(days[-1], row)
            days.append(row)
            extend(used | mask, y, newd, more)
            days.pop()

    x, d = step(start(n, 0, 2), matching, 1)
    extend(first, x, d, True)
    # Count unordered sets also, by prescribing person 0's next partner.
    def sets(left, j):
        if j == n:
            assert not left
            return 1
        return sum(sets(left - edges, j + 1) for edges in by_partner[j]
                   if edges <= left)

    by_partner = {j: [] for j in range(2, n)}
    for _, row in choices:
        if row[0] != 1:
            by_partner[row[0]].append(frozenset((i, k) for i, k in enumerate(row) if i < k))
    rest = {(i, j) for i in range(n) for j in range(i + 1, n) if j != matching[i]}
    unordered = sets(rest, 2)
    assert unordered * factorial(n - 2) == sum(hist.values())
    rows = [[n, c, d, n - 1, count] for (c, d), count in sorted(hist.items())]
    summaries = []
    for group in ("all", "connected", "disconnected"):
        classes = [c for c in best if group == "all" or c == (group == "connected")]
        count = sum(k for (c, d), k in hist.items() if c in classes)
        if not count:
            summaries.append([n, group, unordered, 0, "", n - 1, 0, ""])
            continue
        d, witness = max(best[c] for c in classes)
        ties = sum(hist[c, d] for c in classes)
        check_round(witness)
        assert run(start(n, 0, 2), witness)[1] == d
        summaries.append([n, group, unordered, count, d, n - 1, ties, code(witness)])
    return rows, summaries


def controls(n):
    days = circle(n)
    check_round(days)
    a, b = n - 1, n // 2 - 1
    neutral = (0,) * n
    x, _ = step(start(n, a, b), days[0], 1)
    assert x != neutral
    clear = tuple(0 for z in x)
    assert run(neutral, days) == run(start(n, a, 0), days) == run(clear, days[1:]) == (neutral, 0)
    y, d = run(start(n, a, b), days)
    assert run(start(n, b, a), days) == (tuple(-z for z in y), d)
    return [n, d, n - 1, 0, 0, 0, 1]


def orders(n):
    days = circle(n)
    a, b = n - 1, n // 2 - 1
    rows = []
    for r in range(-1, 256):
        dates = list(range(n - 1))
        seed = ""
        if r >= 0:
            seed = 700000 + 1000 * n + r
            Random(seed).shuffle(dates)
        plan = tuple(days[t] for t in dates)
        check_round(plan)
        _, d = run(start(n, a, b), plan)
        meet = dates.index(b) + 1
        assert meet > 1 or d == 0
        rows.append([n, r, seed, meet, int(meet == 1), int(d == 0), d, n - 1])
    return rows


def tables():
    counts, biggest, samples = [], [], []
    for n in (4, 6, 8):
        a, b = exhaustive(n)
        counts.extend(a)
        biggest.extend(b)
    for n in (8, 16, 32, 64, 128, 256):
        samples.extend(orders(n))
    return {
        "census.csv": table("n connected numerator power count", counts),
        "maxima.csv": table("n group sets_all count numerator power ties witness", biggest),
        "orders.csv": table("n r seed meet_day direct zero numerator power", samples),
        "controls.csv": table("n ordered_num power neutral direct cleared opposite_ok",
                              (controls(n) for n in (4, 6, 8, 16, 32, 64, 128, 256))),
    }

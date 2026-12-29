"""Alternative finite checks for the census, local trades, and passing times."""
from collections import Counter
from functools import cache, lru_cache
from itertools import combinations, permutations
from random import Random


def census(n):
    # Recover matching sets first by assigning partners to person 0 in order.
    first = tuple(zip(range(0, n, 2), range(1, n, 2)))
    groups = [[] for _ in range(n)]
    for p in permutations(range(n)):
        if p[::2] != tuple(sorted(p[::2])) or any(a > b for a, b in zip(p[::2], p[1::2])):
            continue
        row = tuple(zip(p[::2], p[1::2]))
        if set(first).isdisjoint(row):
            groups[row[0][1]].append(row)

    def complete(day, used):
        if day == n:
            yield ()
            return
        for row in groups[day]:
            if used.isdisjoint(row):
                for rest in complete(day + 1, used.union(row)):
                    yield (row,) + rest

    @cache
    def links(a, b):
        cells = [0] * n
        for j, (u, v) in enumerate(a):
            cells[u] = cells[v] = j
        edges = tuple((cells[u], cells[v]) for u, v in b)
        # A loopless degree-two graph on 3 or 4 vertices is disconnected
        # precisely when an edge occurs twice. With 2 vertices it is connected.
        return edges, n <= 6 or len({frozenset(e) for e in edges}) == len(edges)

    @cache
    def compressed(x, edges):
        return tuple(x[i] + x[j] for i, j in edges)

    counts = Counter()
    for fill in complete(2, set(first)):
        for tail in permutations(fill):
            x = (1, -1) + (0,) * (n // 2 - 2)
            prev = first
            spans = True
            for day in tail:
                edges, ok = links(prev, day)
                spans &= ok
                x = compressed(x, edges)
                prev = day
            counts[n, int(spans), sum(map(abs, x)), n - 1] += 1
    return counts


def first_batch(rows):
    counts = Counter()
    for n in (4, 6, 8):
        counts.update(census(n))
    assert counts == {tuple(map(int, list(row.values())[:-1])): int(row["count"])
                      for row in rows["census.csv"]}
    assert sum(counts.values()) == 299570
    records = rows["orders.csv"]
    sizes = (8, 16, 32, 64, 128, 256)
    assert [(int(r["n"]), int(r["r"])) for r in records] == [
        (n, j) for n in sizes for j in range(-1, 256)]
    for r in records:
        n, idx = int(r["n"]), int(r["r"])
        q, b = n - 1, n // 2 - 1
        dates = list(range(q))
        if idx != -1:
            seed = 700000 + 1000 * n + idx
            assert seed == int(r["seed"])
            Random(seed).shuffle(dates)
        # Reflect the circle at t and replace the fixed point by the outside pair.
        x = [0] * n
        x[-1], x[b] = 1, -1
        for t in dates:
            y = [x[j] + x[(2 * t - j) % q] for j in range(q)]
            y[t] = x[-1] + x[t]
            y.append(y[t])
            x = y
        v = sum(map(abs, x)) // 2
        assert [dates.index(b) + 1, int(dates[0] == b), int(v == 0), v, q] == list(
            map(int, list(r.values())[3:]))
    regular, *trial = [int(r["numerator"]) for r in records if r["n"] == "128"]
    assert 100 * regular >= 99 << 127
    assert len(trial) == 256 and max(trial) <= 1 << 87 and trial.count(0) == 2
    assert sum(r["direct"] == "1" for r in records if r["n"] == "128") == 2


def circle_edges(n):
    q = n - 1
    return [tuple([(t, q)] + [(u, (2 * t - u) % q) for u in range(q) if u < (2 * t - u) % q])
            for t in range(q)]


def colorings(edges, n, k):
    # Assign colors to edges in lexicographic order. At each vertex a color
    # can only be used once. Fix edges incident to 0, then permute all colors.
    free = [(1 << k) - 1] * n
    colors = [[] for _ in range(k)]
    edges = sorted(edges)
    for i in range(k):
        a, b = edges[i]
        assert a == 0
        free[b] ^= 1 << i
        colors[i].append((a, b))
    free[0] = 0
    todo = edges[k:]

    def extend(i):
        if i == len(todo):
            yield tuple(tuple(t) for t in colors)
            return
        a, b = todo[i]
        bits = free[a] & free[b]
        while bits:
            e = bits & -bits
            bits -= e
            free[a] ^= e
            free[b] ^= e
            c = colors[e.bit_length() - 1]
            c.append((a, b))
            yield from extend(i + 1)
            c.pop()
            free[a] ^= e
            free[b] ^= e

    yield from extend(0)


def spans(a, b, n):
    groups = [0] * n
    for i, (u, v) in enumerate(a):
        groups[u] = groups[v] = i
    for u, v in b:
        x, y = groups[u], groups[v]
        if x != y:
            groups = [y if z == x else z for z in groups]
    return len(set(groups)) == 1


def local_trades(rows):
    joins = lru_cache(maxsize=16000)(spans)

    def scores(plan, n):
        x = [0] * n
        x[n - 1], x[n // 2 - 1] = 1, -1
        seq = []
        for row in plan:
            for i, j in row:
                x[i] = x[j] = x[i] + x[j]
            seq.append(sum(map(abs, x)) // 2)
        return seq, int(all(joins(a, b, n) for a, b in zip(plan, plan[1:])))

    records = iter(rows["trades.csv"])
    peaks = {}
    for n in (8, 10, 12, 14, 16, 18):
        original = circle_edges(n)
        ref, connected = scores(original, n)
        assert connected
        for k in ((3, 4) if n <= 12 else (3,)):
            for dates in combinations(range(n - 1), k):
                pool = {e for j in dates for e in original[j]}
                stats = [Counter(), Counter()]
                higher = [0, 0]
                sets = 0
                for setting in colorings(pool, n, k):
                    sets += 1
                    for order in permutations(setting):
                        cal = original.copy()
                        for day, row in zip(dates, order):
                            cal[day] = row
                        vals, c = scores(cal, n)
                        stats[c][vals[-1]] += 1
                        higher[c] += any(u > v for u, v in zip(vals, ref))
                        key = n, k, c
                        peaks[key] = list(map(max, peaks[key], vals)) if key in peaks else vals
                for c, hist in enumerate(stats):
                    count = sum(hist.values())
                    end = sum(v for u, v in hist.items() if u > ref[-1])
                    expect = [n, k, ".".join(map(str, dates)), sets, c, count, higher[c],
                              end, hist[ref[-1]], max(hist, default=""),
                              hist[max(hist)] if hist else 0, ref[-1], n - 1]
                    assert list(next(records).values()) == list(map(str, expect))
                    assert not end and not (c and higher[c])
    assert next(records, None) is None
    for row in rows["peaks.csv"]:
        n, k, c, day, best = map(int, list(row.values())[:5])
        assert peaks[n, k, c][day - 1] == best
        cal = []
        for word in row["witness"].split("-"):
            mate = tuple(int(j, 18) for j in word)
            assert all(i != j and mate[j] == i for i, j in enumerate(mate))
            cal.append(tuple((i, j) for i, j in enumerate(mate) if i < j))
        assert len({e for pairs in cal for e in pairs}) == n * (n - 1) // 2
        d, ok = scores(cal, n)
        assert ok == c and d[day - 1] == best
    assert [sum(int(r[col]) for r in rows["trades.csv"])
            for col in ("count", "any_over", "end_over", "end_equal")] == [326682, 2976, 0, 2320]


def survival(s, m):
    # Killed walk to b from a. Sum binomial weights modulo m, subtract
    # the mirror paths starting at -a. Recurrence and both boundaries agree.
    col = [0] * m
    w = 1
    for j in range(s + 1):
        col[j % m] += w
        w = w * (s - j) // (j + 1)
    a = m // 2
    return sum(col[((s + b - a) // 2) % m] - col[((s + b + a) // 2) % m]
               for b in range(1, m) if (s + b - a) % 2 == 0)


def time_checks(rows):
    for r in rows["duration.csv"]:
        n, day = int(r["n"]), int(r["half_day"])
        m = n // 2
        prev = survival(day - 2, m)
        now = survival(day - 1, m)
        assert 2 * prev > 1 << (day - 2) and 2 * now <= 1 << (day - 1)
        assert (prev * 10 ** 12) >> (day - 2) == int(r["previous_scaled"])
        assert (now * 10 ** 12) >> (day - 1) == int(r["half_scaled"])
        assert 2 * survival(n - 2, m) == int(r["d_num"])
        assert (day + n - 2) // (n - 1) == int(r["half_round"]) <= 4 * n
    # Compose both ten-person full-round matrices. Reversing a sequence
    # of symmetric averaging matrices transposes the product.
    repeats = iter(rows["repeat.csv"])
    for name, index in (("circle", 0), ("ten", -1)):
        witness = rows["ten_bounds.csv"][index]["witness"]
        mat = [[int(i == j) for j in range(10)] for i in range(10)]
        for word in witness.split("-"):
            mat = [[a + b for a, b in zip(mat[i], mat[j])] for i, j in enumerate(map(int, word))]
        rev = tuple(zip(*mat))
        for mode in ("same", "alternate"):
            x = [1, 0, -1] + [0] * 7
            for r in range(1, 21):
                operator = rev if mode == "alternate" and r % 2 == 0 else mat
                x = [sum(a * b for a, b in zip(row, x)) for row in operator]
                expect = [name, mode, r, sum(map(abs, x)) // 2, max(map(abs, x)), 9 * r, 1]
                assert list(next(repeats).values()) == list(map(str, expect))
    assert next(repeats, None) is None
    assert [int(r["d_num"]) for r in rows["repeat.csv"] if r["round"] == "2"] == [
        8362, 10336, 3780, 12200]

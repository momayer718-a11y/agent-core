"""Check the three selected mechanisms on assembled rows of switches."""
from fractions import Fraction
from join import rows, go, rev

U, V = 'AABABB', 'ABAABB'


def prior_test(table, words):
    left = right = set(range(len(table)))
    step = 0
    while True:
        step += 1
        x = {go(table, a, words[0])[0] for a in left}
        y = {go(table, b, words[1])[0] for b in right}
        if x.isdisjoint(y):
            return step, x, y
        if (x, y) == (left, right):
            return 0, x, y
        left, right = x, y


def preparation(table):
    # Reverse breadth-first search on subsets. Every successful preparation
    # must leave each possible start distinguishable. In this rule the whole
    # eligible set also has disjoint images, checked here rather than assumed.
    universe = frozenset(range(len(table)))
    u, v = ([go(table, a, w)[0] for a in range(len(table))] for w in (U, V))
    target = frozenset(a for a in universe if u[a] != v[a])
    assert not {u[a] for a in target} & {v[a] for a in target}
    layer = {target}
    visited = {target}
    depth = 0
    while layer:
        if universe in layer:
            return depth
        candidates = {frozenset(x for x in universe if table[x][i][0] in goal)
                      for goal in layer for i in (0, 1)}
        # Inverse images preserve inclusion. A superset reached at the same
        # or a smaller depth subsumes every prefix available to a subset.
        layer = {s for s in candidates if not any(s <= t for t in visited)
                 and not any(s < t for t in candidates)}
        visited.update(layer)
        depth += 1
    return -1


def population(n, table):
    N = 1 << n
    for x in range(N):
        # A clears the leftmost set bit, or sets the entire empty row.
        # B clears a full row, otherwise leaves it intact.
        a = x ^ (1 << (x.bit_length() - 1)) if x else N - 1
        b = x if x != N - 1 else 0
        assert table[x] == [(a, int(not x)), (b, int(x != N - 1))], (n, x)
    h, x, y = prior_test(table, (U, V))
    if n % 3 == 2:
        assert h == (n + 4) // 3
        assert all(a.bit_count() % 3 == 0 for a in x)
        assert all(b.bit_count() % 3 == 1 for b in y)
        assert not {go(table, a, 'A' * (n + 1))[1] for a in x} & {
            go(table, b, 'A' * (n + 1))[1] for b in y}
    else:
        assert h == 0 and 0 in x & y
    print('2011', n, N, h, len(x), len(y), len(x & y), flush=True)


def counter(n, table):
    M = (1 << n) - 1
    differ = 0
    latest = 0
    for x in range(M + 1):
        r = rev(x, n)
        a = rev(max(0, r - 1), n)
        assert table[x] == [(a, int(r == 0)), (x or M, int(r > 0))], (n, x)
        u, v = (rev(go(table, x, w)[0], n) for w in (U, V))
        if r <= 2:
            assert u == M - 1 and v == (M if r == 2 else M - 2)
        else:
            assert u == v
        if u != v:
            differ += 1
            latest = max(latest, min(u, v) + 1)
    assert differ == 3 and latest == M
    bfs = preparation(table) if n <= 8 else '-'
    if n <= 8:
        assert bfs == M - 2
    # Check full long traces on the extremal pair without expanding a pair graph.
    p, q = rev(M - 1, n), rev(M, n)
    x, a = go(table, p, 'A' * M)
    y, b = go(table, q, 'A' * M)
    assert a[:-1] == b[:-1] and a[-1] != b[-1] and x == y == 0
    i, a = go(table, p, 'AB' * M)
    j, b = go(table, q, 'AB' * M)
    assert (i, j) == (p, q) and a != b
    print('0312', n, M + 1, differ, latest, bfs, flush=True)


def merge(n, table):
    N = len(table)
    H = N // 2
    pool = set(range(N))
    cost = calls = 0
    # Values here have the low bit at the left. Run the actual boundary machine.
    low = [[rev(table[rev(x, n)][side][0], n) for x in range(N)] for side in (0, 1)]
    def advance(values, count):
        for _ in range(count):
            values = {low[0][a] for a in values}
        return values
    while len(pool) > 1:
        before = len(pool)
        a, b = sorted(pool)[:2]
        while a != b:
            d = min((a - b) % N, (b - a) % N)
            for k in range(N):
                i, j = sorted(((a - k) % N, (b - k) % N))
                if d <= H // 2 and i >= H and j - i == d:
                    break
                if d > H // 2 and (i, j) == (2 * d - 1 - H, H + d - 1):
                    break
            else:
                raise AssertionError((n, a, b))
            pool = {low[1][x] for x in advance(pool, k)}
            a, b = low[1][i], low[1][j]
            cost += k + 1
            calls += 1
            assert a in pool and b in pool
            assert a == b or min((a - b) % N, (b - a) % N) == 2 * d
        assert len(pool) < before
    k = next(iter(pool))
    assert advance(pool, k) == {0}
    return cost + k, calls


def rates(n, table):
    N = 1 << n
    m, H = n - 1, N // 2
    D = H - 1
    value = [[(rev(y, n), side) for y, side in table[rev(r, n)]] for r in range(N)]
    for r, row in enumerate(value):
        assert row[0] == ((r - 1) % N, int(r == 0)), (n, r, 'A')
        assert row[1] == ((r + H, 1) if r < H else (2 * (r - H) + 1, 0)), (n, r, 'B')
    # Binary jumps for A built from the actual transitions.
    powers = [[a[0] for a, b in value]]
    for _ in range(n):
        powers.append([powers[-1][x] for x in powers[-1]])
    def shift(x, count):
        for i, f in enumerate(powers):
            if count & (1 << i):
                x = f[x]
        return x
    fractions = set()
    for y in range(H):
        start = H + y
        if y != H - 1:
            t = H - y
            x = shift(0, t)
            x = shift(value[x][1][0], N + 1 - t)
            assert x == start
        r = start
        high = low = left = 0
        while high < m or r < H:
            if r >= H:
                high += 1
            else:
                low += 1
            r, b = value[r][1]
            r, a = value[r][0]
            left += 2 - a - b
            if high == 1 and r >= H:
                assert r < N - 1 and (r - H - 1) % D == 2 * (y - 1) % D
            assert low <= 2 * m
        if y == H - 1:
            continue
        assert r == start
        w = ((y - 1) % D).bit_count()
        assert low == m - w + (w == m - 1)
        rate = Fraction(left, 2 * (high + low))
        assert rate == Fraction(2 * m + low, 2 * (m + low))
        fractions.add(rate)
    assert len(fractions) == n - 2
    length, calls = merge(n, table) if n <= 8 else ('-', '-')
    print('2213', n, N, H - 1, len(fractions), length, calls, flush=True)
    if n == 6:
        for word, target, repeat in ((U, 45, 8), (V, 59, 7)):
            states = set(range(N))
            sizes = []
            for _ in range(15):
                states = {go(table, x, word)[0] for x in states}
                sizes.append(len(states))
            assert states == {target}
            end, out = go(table, target, 'BA' * repeat)
            assert end == target
            counts = [(out * 4)[i:i + 28].count('B') for i in range(len(out))]
            assert min(counts) >= 5 if word == U else set(counts) == {4}
            print('trace', word, *sizes, target, out, min(counts), max(counts))


def main():
    for code, test in [('2011', population), ('0312', counter), ('2213', rates)]:
        for n, table in rows(tuple(map(int, code)), 14):
            if n >= (3 if code == '2213' else 2):
                test(n, table)


if __name__ == '__main__':
    main()

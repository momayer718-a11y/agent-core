"""Checks on original cell labels, using predecessor lists, not the generator."""
from collections import Counter, deque
from itertools import permutations, product
from math import factorial
from pathlib import Path


def predecessors(n, other):
    # enumerate *all* permutations then select by the two forced arrows
    for p in permutations(range(n)):
        if p[0] == other and p[other] == 0:
            yield tuple(p.index(i) for i in range(n))


def distances(pred):
    dist = {0: 0}
    i = pred[0]
    while i:
        dist[i] = len(dist)
        i = pred[i]
    return dist


def inverse_record(a, b):
    f = tuple(a[i] for i in b)
    h = tuple(b[i] for i in a)
    df, dh = distances(f), distances(h)
    p, q = len(df), len(dh)
    # Meet at any cell lying on both cycles, either order.
    skew = [0]
    for i in (df.keys() & dh.keys()) - {0}:
        skew.extend((df[i] - dh[i],))
    s = min(p - max(skew), q + min(skew))
    seen = {0}
    queue = deque([(0, 1)])
    while queue:
        i, t = queue.popleft()
        for x in (f[i], h[i]):
            if x == 0:
                return (p, q, s, t)
            if x not in seen:
                seen.add(x)
                queue.append((x, t + 1))
    raise AssertionError


def play(g, a, b, turns, actions, active):
    """Inputs are inverse permutations. Turns 2/3 mean a single process."""
    grid = [g] * len(a)
    switches = ((a, b), (b, a), (a,), (b,))
    out = []
    for t, w in zip(turns, actions, strict=True):
        if w != 2:
            grid[0] = w
        if active and t < 2 and grid[0] != g:
            grid[0] = g
        for perm in switches[t]:
            grid = [grid[i] for i in perm]
        out.append(grid[0])
    return out


def direct(n, a, b, key):
    count = 0
    for g in range(2):
        observed = [n + 1] * 4
        for turns in product((0, 1), repeat=n):
            changes = sum(i != j for i, j in zip(turns, turns[1:]))
            for writes in product(range(3), repeat=n):
                run = play(g, a, b, turns, writes, False)
                corrected = play(g, a, b, turns, writes, True)
                count += 2
                assert corrected == [g] * n
                if 1 - g in run:
                    stop = run.index(1 - g) + 1
                    for i in (turns[0] if not changes else 3,
                              2 if changes <= 1 else 3, 3):
                        observed[i] = min(observed[i], stop)
                if writes == (2,) * n:
                    assert run == corrected
        assert tuple(observed) == key
        for single in (2, 3):
            for writes in product(range(3), repeat=n):
                turns = [single] * n
                x = play(g, a, b, turns, writes, False)
                y = play(g, a, b, turns, writes, True)
                count += 2
                assert x == y
                if writes == (1 - g,) + (2,) * (n - 1):
                    assert x[:2] == [g, 1 - g]
                if writes == (2,) * n:
                    assert x == [g] * n
    return count


def check_pairs():
    tested = 0
    lines = iter(Path("pairs.txt").read_text().splitlines())
    for n in range(3, 9):
        assert next(lines) == f"n={n}"
        right = list(predecessors(n, 2))
        assert len(right) == factorial(n - 2)
        hist = Counter()
        for a in predecessors(n, 1):
            line = next(lines)
            assert len(line) == len(right) * 4
            for j, b in enumerate(right):
                record = inverse_record(a, b)
                assert record == tuple(map(int, line[4*j:4*j+4]))
                hist[record] += 1
                if n <= 5:
                    tested += direct(n, a, b, record)
        assert hist.total() == factorial(n - 2)**2
        full = Counter({k: v for k, v in hist.items() if k[:2] == (n, n)})
        print("n, total, fixed pass, <=1 switch pass, any pass, gap among fixed:",
              n, hist.total(), full.total(), sum(c for k, c in full.items() if k[2] == n),
              sum(c for k, c in full.items() if k[3] == n),
              sum(c for k, c in full.items() if k[2] != k[3]))
    assert next(lines, None) is None
    print("direct trajectories, n <= 5:", tested)


if __name__ == "__main__":
    check_pairs()

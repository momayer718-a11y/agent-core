"""Integer row reduction on the cycle space of each recurrent or transient SCC."""
from math import gcd, comb
from pathlib import Path
import sys
sys.setrecursionlimit(5000)


def graphs(t):
    n = len(t)
    groups = [{} for _ in range(n+1)]
    for x in range(1, (1 << n)-1):
        links = groups[x.bit_count()][x] = []
        for i in range(n):
            left, right = (x >> i) & 1, (x >> ((i+1) % n)) & 1
            if left == right:
                continue
            y = x ^ (1 << i) ^ (1 << ((i+1) % n))
            d = left - right
            if t[i] == ('+' if left else '-'):
                links.append((y, i, d))
            if (x >> ((i-1) % n)) & 1 == left and (x >> ((i+2) % n)) & 1 == right:
                links.append((y, n+i, d))
    return groups


def components(g):
    # Tarjan
    idx, low, stack, active, parts = {}, {}, [], set(), []

    def visit(x):
        low[x] = idx[x] = len(idx)
        stack.append(x)
        active.add(x)
        for y, *_ in g[x]:
            if y not in idx:
                visit(y)
                low[x] = min(low[x], low[y])
            elif y in active:
                low[x] = min(low[x], idx[y])
        if idx[x] == low[x]:
            part = set()
            while x in active:
                y = stack.pop()
                active.remove(y)
                part.add(y)
            if len(part) > 1:
                parts.append(part)
    for v in g:
        if v not in idx:
            visit(v)
    return parts


def cycles(n, g, part):
    root = min(part)
    dist, todo = {root: [0]*(2*n+2)}, [root]
    for x in todo:
        for y, k, d in g[x]:
            if y not in part:
                continue
            row = dist[x].copy()
            row[k] += 1
            if k == n:
                row[-2] += d  # signed B current at 0
            if k % n == 0:
                row[-1] += d
            if y not in dist:
                dist[y] = row
                todo.append(y)
            else:
                yield [u-v for u, v in zip(row, dist[y])]
    assert len(dist) == len(part)


def ambiguity(rows):
    # Does a combination cancel all log columns but keep a nonzero last entry?
    pivots = {}
    for r in rows:
        for j, a in enumerate(r):
            if not a:
                continue
            if j == len(r)-1:
                return 1
            if j not in pivots:
                pivots[j] = r[j:]
                break
            base = pivots[j]
            h = gcd(a, base[0])
            u, v = base[0]//h, a//h
            for k, b in enumerate(base, j):
                r[k] = r[k]*u - v*b
    return 0


def check(t, g):
    n = len(t)
    flags = [0]*6
    for part in components(g):
        rows = list(cycles(n, g, part))
        if not any(r[-1] for r in rows):
            continue
        flags[0] = 1
        for mask in range(5):
            if flags[mask+1]:
                continue
            if mask == 4:
                sub = [r.copy() for r in rows]
            else:
                sub = []
                for r in rows:
                    a, b = r[:n], r[n:2*n]
                    sub.append((a if mask & 1 else [sum(a)]) +
                               (b if mask & 2 else [sum(b)]) + [r[-1]])
            flags[mask+1] = ambiguity(sub)
    w, both, a, b, full, plus = flags
    assert not plus and full <= min(a, b) and max(a, b) <= both <= w
    return flags


def save(path, lo, hi):
    with Path(path).open('x') as f:
        print('terrain copies particles states winding totals A B AB ABcut', file=f)
        for n in range(lo, hi+1):
            for bits in range(1, (1 << n)-1):
                t = format(bits, f'0{n}b').translate(str.maketrans('01', '+-'))
                rot = {t[i:]+t[:i] for i in range(n)}
                if t != min(rot):
                    continue
                for k, g in enumerate(graphs(t)):
                    if g:
                        assert len(g) == comb(n, k)
                        print(t, len(rot), k, len(g), *check(t, g), file=f)


if __name__ == '__main__':
    save('first.txt', 4, 9)

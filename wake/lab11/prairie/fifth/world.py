"""Generate the registered finite graphs. Outputs are create-only."""
from collections import deque
from itertools import product
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
HEADER = 'grade k period still any c0 cp cm cb main weak'


def rings(n):
    for letters in product('+-', repeat=n):
        word = ''.join(letters)
        rotations = {word[i:] + word[:i] for i in range(n)}
        if word == min(rotations) and len(rotations) > 1:
            yield word, len(rotations)


def heights(word):
    # Longest descending path. Nonuniform orientations form a DAG.
    h = [0] * len(word)
    for _ in word:
        for i, c in enumerate(word):
            j = (i+1) % len(word)
            a, b = (i, j) if c == '+' else (j, i)
            h[a] = max(h[a], h[b]+1)
    return h


def catalog(n):
    # Bit i corresponds to cell i. Precompute all possible swaps.
    buckets = [[] for _ in range(n+1)]
    for x in range(1, 2**n - 1):
        buckets[x.bit_count()].append(x)
    for k in range(1, n):
        xs = buckets[k]
        number = {x: t for t, x in enumerate(xs)}
        pairs = [(x & ((x >> 1) | ((x & 1) << (n-1)))).bit_count() for x in xs]
        choices = []
        for u, x in enumerate(xs):
            row = []
            for i in range(n):
                j = (i+1) % n
                d = ((x >> i) & 1) - ((x >> j) & 1)
                if not d:
                    continue
                v = number[x ^ (1 << i) ^ (1 << j)]
                loose = ((x >> ((i-1) % n)) & 1) - ((x >> ((i+2) % n)) & 1)
                b = loose == d
                assert b == (pairs[v] == pairs[u]-1)
                row.append((i, d, v, b))
            choices.append(row)
        yield k, xs, choices


def make(word, h, xs, choices):
    n = len(word)
    altitude = [sum(h[i] for i in range(n) if (x >> i) & 1) for x in xs]
    g = []
    for u, row in enumerate(choices):
        adj = []
        for i, d, v, b in row:
            w = d if i == 0 else 0
            a = (word[i] == '+') == (d == 1)
            assert a == (altitude[u] > altitude[v])
            if a:
                adj.append((v, w, 1 << i))
            if b:
                adj.append((v, w, 1 << (i+n)))
        g.append(adj)
    return g


def parts(g, nodes):
    # Kosaraju. Edges must stay inside nodes.
    rev = {u: [] for u in nodes}
    for u in nodes:
        for v, *_ in g[u]:
            rev[v].append(u)
    seen, order = set(), []
    for start in nodes:
        if start in seen:
            continue
        stack = [start]
        while stack:
            u = stack.pop()
            if u < 0:
                order.append(~u)
            elif u not in seen:
                seen.add(u)
                stack.append(~u)
                stack.extend(v for v, *_ in g[u] if v not in seen)
    for start in reversed(order):
        if start in seen:
            seen.remove(start)
            block = {start}
            stack = [start]
            while stack:
                for v in rev[stack.pop()]:
                    if v in seen:
                        seen.remove(v)
                        block.add(v)
                        stack.append(v)
            yield block


def potential(inner, sign):
    # Shortest paths from a zero-cost source, or a negative cycle.
    q = deque(inner)
    queued = set(inner)
    p = dict.fromkeys(inner, 0)
    depth = p.copy()
    while q:
        u = q.popleft()
        queued.remove(u)
        for v, w, label in inner[u]:
            new = p[u] + sign*w
            if new < p[v]:
                p[v] = new
                depth[v] = depth[u]+1
                if depth[v] >= len(inner):
                    return None
                if v not in queued:
                    q.append(v)
                    queued.add(v)
    return p


def covers(block, edges, complete):
    # Labels absent from the original graph at a vertex can idle there.
    missing = -1
    for u in block:
        required = sum(t for v, w, t in complete[u])
        for v, w, t in edges[u]:
            if v in block:
                required &= ~t
        missing &= required
        if not missing:
            return True
    return False


def weak_ok(g, components, sign):
    for block, inner, dp, dm in components:
        if not covers(block, inner, g):
            continue
        p = dp if sign == 1 else dm
        if p is None:
            return False
        zero = {u: [(v, w, t) for v, w, t in inner[u] if p[u]+sign*w == p[v]]
                for u in block}
        if any(covers(z, zero, g) for z in parts(zero, block)):
            return False
    return True


def classify(g):
    closed = [0]*4
    possible = 0
    components = []
    still = sum(not row for row in g)
    for block in parts(g, range(len(g))):
        if len(block) == 1:
            if not g[next(iter(block))]:
                closed[0] += 1
            continue
        inner = {u: [e for e in g[u] if e[0] in block] for u in block}
        dp, dm = potential(inner, 1), potential(inner, -1)
        mask = int(dm is None) + 2*int(dp is None)
        possible |= mask
        if all(len(inner[u]) == len(g[u]) for u in block):
            closed[mask] += 1
        components.append((block, inner, dp, dm))
    assert sum(closed)
    z, f, r, both = closed
    main = (int(bool(f))-int(bool(r))) if not (z or both) else 0
    weak = main if main and weak_ok(g, components, main) else 0
    return still, possible, *closed, main, weak


def initial(start, end):
    yield HEADER
    for n in range(start, end+1):
        layouts = list(catalog(n))
        for word, period in rings(n):
            h = heights(word)
            for k, xs, choices in layouts:
                result = classify(make(word, h, xs, choices))
                yield ' '.join(map(str, (word, k, period, *result)))


def save(name, lines):
    with (ROOT / name).open('x') as file:
        for line in lines:
            print(line, file=file)


if __name__ == '__main__':
    if sys.argv[1:] != ['first']:
        sys.exit('world.py first')
    save('first.txt', initial(4, 11))

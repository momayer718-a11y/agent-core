"""Refine the fairness assumption without changing the two processes."""
import sys
import world as W

HEADER = 'grade k A B AB halo unsplit'


def formula(word, k):
    ok = []
    n = len(word)
    for downhill in '+-':
        bad = [c != downhill for c in word]
        runs = sum(b and not bad[i-1] for i, b in enumerate(bad))
        ok.append(not any(b and bad[i-2] for i, b in enumerate(bad))
                  and runs < min(k, n-k))
    return ok[0]+2*ok[1], ok[0]-ok[1]


def cases():
    for name in ('first.txt', 'next.txt'):
        with (W.ROOT/name).open() as f:
            assert next(f).split() == W.HEADER.split()
            for line in f:
                w, *items = line.split()
                k, p, s, m, z, a, b, both, o, t = map(int, items)
                assert (m, o) == formula(w, k), line
                if o:
                    yield w, k, o


def zero_parts(g, sign):
    for block in W.parts(g, range(len(g))):
        if len(block) == 1:
            continue
        inner = {u: [e for e in g[u] if e[0] in block] for u in block}
        p = W.potential(inner, sign)
        assert p is not None
        zero = {u: [(v, w, t) for v, w, t in inner[u] if p[u]+sign*w == p[v]]
                for u in block}
        for z in W.parts(zero, block):
            if len(z) > 1 and W.covers(z, zero, g):
                yield z, {u: [e for e in zero[u] if e[0] in z] for u in z}


def counter(g, zeros, xs, n, mode, radius=0):
    # Search for a zero-winding fair recurrent subgraph.
    stack = zeros.copy()
    while stack:
        z, edges = stack.pop()
        need, served = {}, set()
        for u in z:
            inside = {t for v, w, t in edges[u]}
            x = xs[u]
            for v, w, t in g[u]:
                j = t.bit_length()-1
                if ('A' if j < n else 'B') not in mode:
                    continue
                i = j % n
                if radius:
                    start = (i-radius) % n
                    width = min(n, 2*radius+2)
                    obs = ((x | x << n) >> start) & ((1 << width)-1)
                else:
                    obs = 0 if mode == 'AB*' else (x >> i) & 1
                key = t, obs
                need.setdefault(key, []).append(u)
                if t in inside:
                    served.add(key)
        remove = {u for key in need.keys()-served for u in need[key]}
        if not remove:
            return z, edges
        keep = z-remove
        if len(keep) < 2:
            continue
        sub = {u: [e for e in edges[u] if e[0] in keep] for u in keep}
        for q in W.parts(sub, keep):
            if len(q) > 1 and W.covers(q, sub, g):
                stack.append((q, {u: [e for e in sub[u] if e[0] in q] for u in q}))
    return None


def table():
    yield HEADER
    last = 0
    for word, k, sign in cases():
        n = len(word)
        if last != n:
            layouts = list(W.catalog(n))
            last = n
        _, xs, choices = layouts[k-1]
        g = W.make(word, W.heights(word), xs, choices)
        zs = list(zero_parts(g, sign))
        results = [int(counter(g, zs, xs, n, mode) is None) for mode in ('A','B','AB')]
        radius = 0
        if not results[2]:
            for radius in range(1, n//2+1):
                if counter(g, zs, xs, n, 'AB', radius) is None:
                    break
            else:
                raise AssertionError(word)
        unsplit = int(counter(g, zs, xs, n, 'AB*') is None) if results[2] else 0
        yield ' '.join(map(str, (word, k, *results, radius, unsplit)))


if __name__ == '__main__':
    if sys.argv[1:] != ['local']:
        sys.exit('local.py local')
    W.save('local.txt', table())

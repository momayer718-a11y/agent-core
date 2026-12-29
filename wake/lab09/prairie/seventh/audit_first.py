"""Second enumeration for item 1, without the research implementation."""
from collections import Counter
from fractions import Fraction
from itertools import combinations, product
from math import factorial, prod


def all_pairs(free):
    if len(free) == 0:
        yield ()
        return
    a = min(free)
    for b in sorted(free-{a}):
        for tail in all_pairs(free-{a, b}):
            yield ((a, b),) + tail


def connect(m, e):
    if e in m:
        return m
    a, b = e
    keep, loose = [], []
    for u, v in m:
        if u in e:
            loose.append(v)
        elif v in e:
            loose.append(u)
        else:
            keep.append((u, v))
    assert len(loose) == 2
    keep += [e, tuple(sorted(loose))]
    return tuple(sorted(keep))


def relabel(m, f):
    return tuple(sorted(tuple(sorted((f[a], f[b]))) for a, b in m))


def blocks(n, boards):
    perm = [[(r + i*s) % n for i in range(n)] for s in (-1, 1) for r in range(n)]
    index, classes = {}, []
    for m in boards:
        if m not in index:
            g = {relabel(m, f) for f in perm}
            index.update((x, len(classes)) for x in g)
            classes.append(sorted(g))
    return index, classes


def neighbors(m):
    for x, y in combinations(m, 2):
        a, b = x
        c, d = y
        other = set(m) - {x, y}
        for u, v in [(c, d), (d, c)]:
            yield tuple(sorted(other | {(a, u), tuple(sorted((b, v)))}))


def classify(m, q):
    # Contract every pair of m into a vertex. Union the vertices joined by q.
    cells = [0]*(2*len(m))
    for i, (a, b) in enumerate(m):
        cells[a] = cells[b] = 1 << i
    for a, b in q:
        x, y = cells[a], cells[b]
        if x != y:
            c = x | y
            for i in range(len(cells)):
                if cells[i] & c:
                    cells[i] = c
    return ''.join(sorted(str(k.bit_count()) for k in set(cells)))


def relabelings(k):
    return prod((2*int(i))**n * factorial(n) for i, n in Counter(k).items())


def independent_rows(classes, laws):
    # Each bicolored component of half-length d admits 2d relabelings
    # preserving the two colors. Exchange components of the same size.
    counts = [z['counts'] for z in laws]
    n = 2*len(classes[0][0])
    den = laws[0]['den']
    cache = {}
    result = [[[0]*len(classes) for _ in classes] for _ in laws]
    for i, g in enumerate(classes):
        # For each destination pair q write down the two indices in g[0].
        who = [0]*n
        for k, (a, b) in enumerate(g[0]):
            who[a] = who[b] = k
        def cycle(q):
            group = list(range(n//2))
            for u, v in q:
                a, b = group[who[u]], group[who[v]]
                if a != b:
                    for h, r in enumerate(group):
                        if r == b:
                            group[h] = a
            key = tuple(group)
            if key not in cache:
                code = ''.join(map(str, sorted(Counter(group).values())))
                cache[key] = tuple(ct.get(code, 0)*relabelings(code) for ct in counts)
            return cache[key]
        for j in range(i+1):
            z = classes[j]
            entries = [cycle(q) for q in z]
            for r, values in zip(result, zip(*entries), strict=True):
                score = sum(values)
                r[i][j] = score
                back, rem = divmod(score*len(g), len(z))
                assert not rem
                r[j][i] = back
    for r in result:
        assert all(sum(row) == den for row in r)
    return result


def execute(m):
    # Two first touches then complete the left and right portions in blocks.
    # Once chosen, touches on disjoint ports commute.
    left, right = [[(a, a+1) for a in range(k, k+3)] for k in [0, 6]]
    def rest(e, u, old):
        if u in (2, 3):
            t = [e[0], e[2]]
            return t if u == 2 else t[::-1]
        f, g = e[1], e[2-u//2]
        return [f, g] if e[u//2] in old else [g, f]
    after = [connect(m, e) for e in left]
    ends = []
    for u, v in product(range(6), repeat=2):
        l = rest(left, u, m)
        for k in range(3):
            r = rest(right, v, after[k])
            q = after[u//2]
            for e in [right[v//2], *l, *r, (4, 5), (10, 11)]:
                q = connect(q, e)
            rank = 2*(int(l[0] == left[1]) + int(r[0] == right[1]))
            ends.append((q, rank))
    return ends


def verify(d):
    boards = list(all_pairs(set(range(12))))
    ids, classes = blocks(12, boards)
    names = {m: j for j, m in enumerate(boards)}
    masses = [Counter(), Counter()]
    local, separate, levels = {}, {}, {}
    for m in boards:
        same, control, rank = [], [], []
        choices = execute(m)
        keys = {q: classify(m, q) for q, _ in choices}
        for h, (q, level) in enumerate(choices):
            if h % 3 == h // 36:
                same.append(names[q])
                rank.append(level)
                masses[0][keys[q]] += 3
            control.append(names[q])
            masses[1][keys[q]] += 1
        local[m] = same
        separate[m] = control
        levels[m] = rank
    for mass, law in zip(masses, d['laws'], strict=True):
        assert mass == law['counts']
        assert {k: relabelings(k)*mass[k] for k in law['volume']} == law['kernel']
    weights, joint = Counter(), Counter()
    control_changes = 0
    for m in boards:
        for q in neighbors(m):
            if q >= m:
                continue
            weights[tuple(sorted((ids[m], ids[q])))] += 1
            control_changes += sum(a != b for a, b in zip(separate[m], separate[q]))
            for u, v, r, t in zip(local[m], local[q], levels[m], levels[q]):
                joint[min(r, t), max(r, t), u != v] += 1
    assert control_changes == d['paired']['control_diff']
    assert [[*k, v] for k, v in sorted(joint.items())] == d['paired']['rank_counts']
    laws = d['laws']
    rows = independent_rows(classes, laws)
    total = [0, 0]
    for i, j, w, x, y in d['records']:
        assert weights.pop((i, j)) == w
        for k, (table, v) in enumerate(zip(rows, (x, y))):
            assert sum(abs(u-z) for u, z in zip(table[i], table[j])) == 2*v
            total[k] += w*v
    assert not weights
    assert [str(Fraction(1, 2)+Fraction(v, 2*155214*factorial(12)*108)) for v in total] == d['accuracy']

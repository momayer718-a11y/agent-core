"""Independent loop counting, target convolution and bottom-up reader."""
from collections import Counter
from fractions import Fraction
from itertools import combinations, permutations, product
from math import factorial

PERMS = list(permutations(range(7)))
ID = PERMS[0]


def loops(p):
    pool = set(p)
    ans = []
    while pool:
        i = min(pool)
        cycle = set()
        while i in pool:
            pool.remove(i)
            cycle.add(i)
            i = p[i]
        ans.append(cycle)
    return ans


def code(p):
    return ''.join(map(str, sorted(map(len, loops(p)))))


def signature(p, q):
    # One component for every cycle of the two overlaid bijections.
    return code(tuple(q[p.index(i)] for i in range(7)))


def all_orders():
    counts = Counter()
    for short in combinations(range(13), 6):
        long = sorted(set(range(13))-set(short))
        times = short[:3]+tuple(long[:4])
        order = tuple(sorted(range(7), key=times.__getitem__))
        counts[order] += 1
    return counts


def counts_from_loops(data):
    times = all_orders()
    assert sorted(times.items()) == [(tuple(v), w) for v, w in data['prefix_counts']]
    # Every cycle contributes exactly one hit at the last port that it visits.
    # Precompute who hits last for each possible cycle.
    table = []
    for w, n in times.items():
        last = {}
        for l in range(1, 8):
            for z in combinations(range(7), l):
                last[frozenset(z)] = int(max(z, key=w.index) >= 3)
        table.append((last, n))
    a, b = [(1, 2, 0), (1, 0, 2)]
    image = {(i, j): u+tuple(k+3 for k in v)+(6,)
             for i, u in enumerate((a, b)) for j, v in enumerate((a, b))}
    assert image == {tuple(k): tuple(q) for k, q in data['outputs']}
    mass = Counter()
    moments = Counter()
    for p in PERMS:
        parts = [frozenset(g) for g in loops(p)]
        labels = {k: signature(p, q) for k, q in image.items()}
        for last, n in table:
            r = sum(last[t] for t in parts)
            bits = ((3-len(parts)+r) % 2, (4-r) % 2)
            mass[labels[bits]] += n
            moments[bits] += n
    assert mass == data['changes']
    assert moments == {tuple(k): v for k, v in data['finals']}
    assert sum(mass.values()) == 5040*1716


def backward(values, k):
    # For each candidate terminal outcome, add its mass to every visible
    # subset. Delete one observed edge at a time to value the previous moves.
    leaves = {}
    for lines, a, b in values:
        for z in combinations(lines, k):
            if z not in leaves:
                leaves[z] = [0, 0]
            leaves[z][0] += a
            leaves[z][1] += b
    v = {z: max(pair) for z, pair in leaves.items()}
    for n in range(k, 0, -1):
        parent = {}
        for z, score in v.items():
            for i, e in enumerate(z):
                key = z[:i]+z[i+1:]
                if key not in parent:
                    parent[key] = [0]*14
                parent[key][e//7] += score
                parent[key][7+e % 7] += score
        v = {key: max(r) for key, r in parent.items()}
    r = parent[()]
    return v[()], [i for i, u in enumerate(r) if u == v[()]]


def check_series(data):
    kinds = {p: code(p) for p in PERMS}
    volume = Counter(kinds.values())
    support = [p for p in PERMS if len(kinds[p]) % 2]
    reps = {kinds[p]: p for p in support}
    assert set(reps) == set(data['changes'])
    den = 1716*factorial(7)**2
    step = {k: m*5040//volume[k] for k, m in data['changes'].items()}
    assert all(step[k]*volume[k] == 5040*v for k, v in data['changes'].items())
    assert step == data['walk']['raw']
    # P(next=y) = sum_x P(x) P(x->y), target by target.
    terms = {k: [(kinds[p], step[signature(p, y)]) for p in support] for k, y in reps.items()}
    dist = {k: int(k == kinds[ID]) for k in reps}
    known = {row['round']: row for row in data['series']}
    swap = (1, 0, 2, 3, 4, 5, 6)
    for t in range(7):
        if t in known:
            case = known[t]
            D = den**t
            assert sum(dist[k]*volume[k] for k in dist) == D
            assert all(Fraction(dist[k]*volume[k], D) == Fraction(v, case['denominator'])
                       for k, v in zip(data['walk']['types'], case['by_type'], strict=True))
            err = sum(max(Fraction(dist[k], D)-Fraction(1, 2520), 0)*volume[k] for k in dist)
            assert err == Fraction(case['error'])
            values = [(tuple(7*i+j for i, j in enumerate(p)), dist.get(kinds[p], 0),
                       dist.get(signature(swap, p), 0)) for p in PERMS]
            for k in (1, 3, 5):
                num, actions = backward(values, k)
                obj = case['readers'][str(k)]
                assert Fraction(num, 2*D) == Fraction(obj['accuracy'])
                assert actions == obj['first']
            assert case['readers']['6']['accuracy'] == '1'
        dist = {k: sum(dist[x]*v for x, v in items) for k, items in terms.items()}


def check_replay(d):
    from audit_first import connect
    # Evaluate all four suffix choices as unordered pairs.
    for bits, expected in d['outputs']:
        board = tuple((i, 7+i) for i in range(7))
        for off, flag in zip((0, 3), bits):
            c, e, f = (off, off+8), (off+1, off+7), (off+1, off+9)
            for edge in ((c, f, e) if flag else (c, e, f)):
                board = connect(board, edge)
        assert [b-7 for a, b in board] == expected
    for example in d['examples']:
        board = tuple((i, 7+x) for i, x in enumerate(example['start']))
        bits = [0, 0]
        for side, x, y, miss, running, p, sign in example['events']:
            e = (x, y+7)
            assert miss == (e not in board)
            if x == y:
                bits[side] ^= miss
            board = connect(board, e)
            assert bits == running and [j-7 for i, j in board] == p
            assert sign == (7-len(loops(p))) % 2


def verify(d):
    check_replay(d)
    counts_from_loops(d)
    check_series(d)

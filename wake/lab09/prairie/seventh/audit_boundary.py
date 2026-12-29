"""Item 4 independently via alternating components and switch multiplicities."""
from collections import Counter
from fractions import Fraction
from itertools import combinations
from math import factorial
from audit_first import all_pairs, relabelings
from audit_turn import all_orders


def mates(m):
    x = [0]*14
    for a, b in m:
        x[a], x[b] = b, a
    return x


def loop_sets(p):
    # Partition the seven reference edges by alternating connectivity.
    components = []
    used = set()
    for start in range(0, 14, 2):
        i = start
        if i//2 in used:
            continue
        cycle = set()
        while i//2 not in cycle:
            cycle.add(i//2)
            i = p[i ^ 1]
        used.update(cycle)
        components.append(frozenset(cycle))
    return tuple(components)


def label(p, q):
    remain = 16383
    lengths = []
    while remain:
        i = (remain & -remain).bit_length()-1
        size = 0
        while (remain >> i) & 1:
            remain ^= (1 << i) | (1 << q[i])
            i = p[q[i]]
            size += 1
        lengths.append(size)
    return ''.join(map(str, sorted(lengths)))


def suffix(a, b):
    p = []
    for bit, off in [(a, 0), (b, 6)]:
        dest = (1, 0, 2) if bit else (1, 2, 0)
        p += [(off+2*i, off+2*j+1) for i, j in enumerate(dest)]
    return mates(p+[(12, 13)])


def bits(parts, schedules):
    ans = Counter()
    for w, n in schedules.items():
        r = sum(max(g, key=w.index) >= 3 for g in parts)
        ans[((3-len(parts)+r) % 2, (4-r) % 2)] += n
    return ans


def switch_neighbors(k):
    # Pick two reference edges. Two cycles always join. In one cycle,
    # one reconnection splits it and the other leaves the length unchanged.
    parts = list(map(int, k))
    out = Counter()
    for i, r in enumerate(parts):
        rest = parts[:i]+parts[i+1:]
        for a, b in combinations(range(r), 2):
            out[k] += 1
            out[''.join(map(str, sorted(rest+[b-a, r-b+a])))] += 1
        for j in range(i+1, len(parts)):
            s = parts[j]
            rem = rest.copy()
            rem.remove(s)
            out[''.join(map(str, sorted(rem+[r+s])))] += 2*r*s
    assert sum(out.values()) == 42
    return out


def verify(data):
    schedules = all_orders()
    destinations = {(a, b): suffix(a, b) for a in (0, 1) for b in (0, 1)}
    cache, mass, flags = {}, Counter(), Counter()
    boards = []
    by_type, volume = {}, Counter()
    for m in all_pairs(set(range(14))):
        p = mates(m)
        parts = loop_sets(p)
        k = ''.join(map(str, sorted(map(len, parts))))
        boards.append((p, k))
        by_type.setdefault(k, p)
        volume[k] += 1
        if parts not in cache:
            cache[parts] = bits(parts, schedules)
        for (a, b), n in cache[parts].items():
            flags[str(2*a+b)] += n
            mass[label(p, destinations[a, b])] += n
    assert len(cache) == 877 and mass == data['changes'] and flags == data['flags']
    w = data['walk']
    assert volume == w['volume']
    joint = Counter()
    for k in by_type:
        for j, n in switch_neighbors(k).items():
            v, r = divmod(n*volume[k], 42)
            assert not r
            joint[k, j] = v
    assert [[a, b, n] for (a, b), n in sorted(joint.items())] == w['joint']
    # Forward from a single source in each class to all target classes.
    den = factorial(14)*1716
    step = {k: mass[k]*relabelings(k) for k in by_type}
    trans = {}
    for k, p in by_type.items():
        z = Counter()
        for q, h in boards:
            z[h] += step[label(p, q)]
        assert sum(z.values()) == den
        trans[k] = z
    dist = {k: int(k == '1111111') for k in by_type}
    cases = {r['round']: r for r in data['series']}
    for t in range(7):
        if t in cases:
            row = cases[t]
            point = {k: Fraction(n, den**t*volume[k]) for k, n in dist.items()}
            assert sum(dist.values()) == den**t
            assert all(point[k] == Fraction(v, row['denominator'])
                       for k, v in zip(w['types'], row['entries'], strict=True))
            score = sum(n*max(point[a], point[b]) for (a, b), n in joint.items())/2
            assert score == Fraction(row['accuracy'])
        dist = {k: sum(n*trans[source][k] for source, n in dist.items()) for k in by_type}

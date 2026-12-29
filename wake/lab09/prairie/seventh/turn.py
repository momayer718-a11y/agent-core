"""Item 3. Parity feedback on changing bipartite partitions."""
from collections import Counter
from fractions import Fraction
from itertools import combinations, permutations, product
from math import factorial, gcd, prod
from time import process_time
import json
import sys
from queries import query
from wiring import play, through

N = 7
PERMS = list(permutations(range(N)))
ID = PERMS[0]
ALT = (1, 0, 2, 3, 4, 5, 6)
SIZE = (3, 4)
OFFSET = (0, 3)
TAIL = ((0, 1), (1, 0), (1, 2))
TIMES = (0, 1, 2, 3, 6)


def parity(p):
    return sum(a > b for a, b in combinations(p, 2)) % 2


def inverse(p):
    return tuple(p.index(i) for i in range(len(p)))


def compose(p, q):
    return tuple(p[j] for j in q)


def kind(p):
    seen, parts = set(), []
    for i in range(len(p)):
        if i not in seen:
            j, k = i, 0
            while j not in seen:
                seen.add(j)
                j = p[j]
                k += 1
            parts.append(k)
    return ''.join(map(str, sorted(parts)))


def centralizer(code):
    return prod(int(k)**m * factorial(m) for k, m in Counter(code).items())


def wiring(p):
    b = inverse(p)
    return tuple(x for i, j in zip(p, b) for x in (2*i+1, 2*j))


def orientation():
    # Generate the whole dihedral group by a one-step turn and a flip.
    turn = (6, 0, 1, 2, 3, 4, 5)
    neg = (0, 6, 5, 4, 3, 2, 1)
    for p in PERMS:
        a = compose(inverse(p), turn)
        b = compose(turn, compose(neg, compose(p, neg)))
        assert parity(p) == parity(a) == parity(b)
        for sign, delta, dest in ((1, 1, a), (-1, 0, b)):
            src = wiring(p)
            out = wiring(dest)
            assert all(out[(sign*i+delta) % 14] == (sign*j+delta) % 14
                       for i, j in enumerate(src))


def weaves():
    for left in combinations(range(13), 6):
        yield tuple(int(i not in left) for i in range(13))


def prefix(w):
    used = [0, 0]
    order = []
    for a in w:
        if used[a] < SIZE[a]:
            order.append(OFFSET[a]+used[a])
            used[a] += 1
    return tuple(order)


def program(a, bit):
    r = OFFSET[a]
    s = [(r+i, r+i) for i in range(SIZE[a])]
    return s + [(r+TAIL[j][0], r+TAIL[j][1]) for j in (0, 1+bit, 2-bit)]


def script(w, bits):
    streams = [iter(program(a, b)) for a, b in enumerate(bits)]
    return [next(streams[a]) for a in w]


def word(p, seq):
    state = list(p)
    for i, j in seq:
        h = state.index(j)
        state[h], state[i] = state[i], state[h]
    return tuple(state)


def frozen():
    expected = {}
    for bits in product(range(2), repeat=2):
        seq = program(0, bits[0])+program(1, bits[1])
        expected[bits] = word(ID, seq)
        assert parity(expected[bits]) == sum(bits) % 2
    hist = Counter()
    for w in weaves():
        for bits, dest in expected.items():
            seq = [(2*i, 2*j+1) for i, j in script(w, bits)]
            assert len(set(seq)) == 13 and len({i for e in seq for i in e}) == 14
            assert play(wiring(ID), seq) == wiring(dest)
            hist[through(14, seq)] += 1
    assert hist == {0: 6864}
    return expected, sorted(hist.items())


def prefix_bits(p, order):
    x = list(p)
    bits = [0, 0]
    for i in order:
        j = x.index(i)
        if i != j:
            bits[int(i >= 3)] ^= 1
            x[i], x[j] = i, x[i]
    assert tuple(x) == ID
    return tuple(bits)


def example(p, w):
    x = p
    bits = [0, 0]
    visit = [0, 0]
    rows = []
    for a in w:
        i = visit[a]
        u, v = program(a, bits[a])[i]
        miss = x[u] != v
        if i < SIZE[a]:
            bits[a] ^= miss
        visit[a] += 1
        x = word(x, [(u, v)])
        rows.append([a, u, v, int(miss), bits.copy(), x, parity(x)])
    return dict(start=p, events=rows)


def one_round(expected):
    schedules = Counter(prefix(w) for w in weaves())
    assert len(schedules) == 35 and sum(schedules.values()) == 1716
    mass, final, signs = Counter(), Counter(), Counter()
    for p in PERMS:
        inverse_p = inverse(p)
        s = parity(p)
        signs[s] += 1
        codes = {bits: kind(compose(inverse_p, q)) for bits, q in expected.items()}
        for order, count in schedules.items():
            bits = prefix_bits(p, order)
            assert parity(expected[bits]) == s
            mass[codes[bits]] += count
            final[bits] += count
    assert signs == {0: 2520, 1: 2520}
    assert sum(mass.values()) == 1716*5040
    return mass, sorted(schedules.items()), sorted(final.items())


def class_walk(mass):
    # z = X^{-1}Y is conjugate to p^{-1}q by the random black assignment.
    reps = {kind(p): p for p in PERMS if parity(p) == 0}
    keys = sorted(reps)
    volume = Counter(kind(p) for p in PERMS if parity(p) == 0)
    full = {k: mass[k]*centralizer(k) for k in keys}
    den = 1716*5040**2
    assert set(mass) <= set(keys)
    assert sum(full[k]*volume[k] for k in keys) == den
    divisor = gcd(*full.values())
    weight = {k: full[k]//divisor for k in keys}
    den //= divisor
    steps = [(z, weight[kind(z)]) for z in PERMS if parity(z) == 0]
    matrix = []
    for k in keys:
        law = Counter()
        for z, w in steps:
            law[kind(compose(reps[k], z))] += w
        assert sum(law.values()) == den
        matrix.append([law[j] for j in keys])
    return dict(types=keys, volume=volume, divisor=divisor, den=den, raw=full, matrix=matrix)


def series(walk):
    kinds, mat, vol, den = (walk[k] for k in ('types', 'matrix', 'volume', 'den'))
    start = kind(ID)
    v = [int(k == start) for k in kinds]
    results = []
    orders = [(p, kind(p), kind(compose(ALT, p))) for p in PERMS]
    for t in range(max(TIMES)+1):
        assert sum(v) == den**t
        if t in TIMES:
            point = {}
            for k, n in zip(kinds, v):
                point[k], rem = divmod(n, vol[k])
                assert not rem
            states = [(p, point.get(k, 0), point.get(h, 0)) for p, k, h in orders]
            distance = sum(abs(Fraction(n, den**t)-Fraction(vol[k], 2520))
                           for k, n in zip(kinds, v))/2
            readers = query(states, den**t, distance)
            results.append(dict(round=t, denominator=den**t, by_type=v, error=str(distance),
                                readers=readers))
        v = [sum(x*y for x, y in zip(v, col)) for col in zip(*mat)]
    return results


def run():
    orientation()
    expected, checks = frozen()
    mass, schedules, finals = one_round(expected)
    walk = class_walk(mass)
    results = series(walk)
    w = (0, 1)*6+(1,)
    return dict(boards=len(PERMS), pairs=len(PERMS)*21//2, fixed_rank=checks,
                prefix_counts=schedules, outputs=sorted(expected.items()), finals=finals,
                examples=[example(x, w) for x in [ID, ALT]], changes=mass, walk=walk,
                series=results)


if __name__ == '__main__':
    start = process_time()
    print(json.dumps(run(), separators=(',', ':')))
    print('CPU', process_time()-start, file=sys.stderr)

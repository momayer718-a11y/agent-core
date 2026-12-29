"""Unreduced polynomials via one level at a time. Coefficients low first."""
from collections import defaultdict, Counter
from fractions import Fraction as F
from itertools import product, combinations
from math import gcd, prod
from trees import add


def branch(t):
    # The leaf draws x/(x+1). Add a node with h copies, then its incident edge.
    p, q = (0, 1), (1, 1)
    for h in reversed(t):
        p = add((0,)+q, tuple(h*u for u in p))
        q = add(q, p)
    return p, q


def delete_minor(cols, i):
    a, b, c = cols[:i]+cols[i+1:]
    return (-1)**i * sum(a[j]*(b[(j+1)%3]*c[(j+2)%3]-b[(j+2)%3]*c[(j+1)%3])
                        for j in range(3))


def relation(quad):
    # Numerators all have leading coefficient 1 and zero constant.
    ps = [branch(t)[0] for t in quad]
    columns = [(p[4], p[2], p[1]) for p in ps]
    v = [delete_minor(columns, i) for i in range(4)]
    if 0 in v:
        raise ArithmeticError(('exception', quad, v))
    div = gcd(*v) * (1 if v[0] > 0 else -1)
    weights = tuple(z//div for z in v)
    assert all(sum(z*p[i] for z, p in zip(weights, ps)) == 0 for i in range(5))
    return weights


def size(t):
    return sum(prod(t[:j]) for j in range(4))


def dc(t):
    p, q = branch(t)
    return F(sum(p), sum(q))


def summary(quad):
    weights = relation(quad)
    sides = []
    for sign in (1, -1):
        bank = [(t, abs(w)) for t, w in zip(quad, weights) if sign*w > 0]
        n = 1+sum(size(t)*count for t, count in bank)
        sides.append((n, max(dc(t) for t, _ in bank)))
    (n, a), (nb, b) = sides
    assert n == nb
    return n, max(a,b)/min(a,b), quad, weights, a, b


def render(record):
    n, ratio, quad, weights, a, b = record
    return ','.join(map(str, [n, ratio, a, b, (a+b)/2,
                              *(i for t in quad for i in t), *weights]))


def census():
    groups = defaultdict(list)
    for t in product(range(1, 33), repeat=3):
        groups[branch(t)[1]].append(t)
    histogram = Counter(map(len, groups.values()))
    hist = ['size,groups']+[f'{s},{histogram[s]}' for s in sorted(histogram)]
    records = [summary(quad) for g in groups.values() for quad in combinations(g, 4)]
    records.sort(key=lambda r: (r[0], -r[1], r[2]))
    rows = ['n,ratio,A,B,threshold,k1,l1,m1,k2,l2,m2,k3,l3,m3,k4,l4,m4,w1,w2,w3,w4']
    rows.extend(map(render, records))
    return records, '\n'.join(hist)+'\n', '\n'.join(rows)+'\n'


if __name__ == '__main__':
    from pathlib import Path
    records, hist, rows = census()
    Path('groups.csv').write_text(hist)
    Path('unit.csv').write_text(rows)
    print(len(records), sum(r[1]>1 and min(r[-2:])>F(2,3) for r in records))
    print(max(records, key=lambda r:r[1], default=None))

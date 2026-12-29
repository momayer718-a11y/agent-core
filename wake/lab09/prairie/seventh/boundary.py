"""Item 4. Drop the persistent coloring or drop the feedback."""
from collections import Counter
from fractions import Fraction
from itertools import product
from math import factorial, gcd, prod
from time import process_time
import json
import sys
from turn import ID, PERMS, TIMES, kind, parity, prefix, program, weaves, word, wiring
from wiring import close, edges, overlay, pairings, trace

M = 7
N = 14
BITS = list(product(range(2), repeat=2))


def painted():
    q = {b: word(ID, program(0, b[0])+program(1, b[1])) for b in BITS}
    blank = q[0, 0]
    constant = Counter()
    for p in PERMS:
        relative = tuple(p.index(i) for i in blank)
        constant[kind(relative)] += 1
    assert all(v*prod(int(k)**m*factorial(m) for k, m in Counter(t).items()) == 5040
               for t, v in constant.items())
    assert sum(constant.values()) == 5040
    neg = []
    for b in BITS:
        for a in range(2):
            c = list(b)
            c[a] ^= 1
            u, v = parity(q[b]), parity(q[tuple(c)])
            assert u+v == 1
            neg.append([b, a, u, v])
    return q, dict(blank=blank, mass=constant, flip=neg)


def bits_after(p, order):
    row = list(p)
    val = 0
    for i in order:
        a, b = 2*i, 2*i+1
        x, y = row[a], row[b]
        if x != b:
            row[a], row[b], row[x], row[y] = b, a, y, x
            val ^= 2 if i < 3 else 1
    return val


def count(boards, q):
    mult = Counter(prefix(w) for w in weaves())
    end = [wiring(q[b]) for b in BITS]
    mass, flags = Counter(), Counter()
    for p in boards:
        f = [0, 0, 0, 0]
        for order, w in mult.items():
            f[bits_after(p, order)] += w
        for j, v in enumerate(f):
            if v:
                mass[overlay(p, end[j])] += v
                flags[str(j)] += v
    assert sum(mass.values()) == len(boards)*1716
    return mass, flags


def walk(boards, mass):
    x = boards[0]
    y = close(x, 0, 2)
    stamp = [overlay(x, p) for p in boards]
    rep = {k: p for k, p in zip(stamp, boards)}
    names = sorted(rep)
    volume = Counter(stamp)
    raw = {k: mass[k]*prod((2*int(r))**s*factorial(s) for r, s in Counter(k).items())
           for k in names}
    den = factorial(N)*1716
    assert sum(volume[k]*v for k, v in raw.items()) == den
    divisor = gcd(*raw.values())
    den //= divisor
    point = {k: v//divisor for k, v in raw.items()}
    matrix = []
    # Fix a target z. Sum incoming probabilities by source class relative to x.
    for k in names:
        z = rep[k]
        row = Counter()
        for label, p in zip(stamp, boards):
            row[label] += point[overlay(p, z)]
        assert sum(row.values()) == den
        matrix.append([row[u] for u in names])
    joint = Counter((label, overlay(y, p)) for label, p in zip(stamp, boards))
    shared = Fraction(sum(k.count('1')*v for k, v in mass.items()), sum(mass.values()))
    inside = shared/M
    outside = (1-inside)/(N-2)
    return dict(types=names, volume=volume, point=point, divisor=divisor,
                den=den, matrix=matrix, joint=[[*k, v] for k, v in sorted(joint.items())],
                inside=str(inside), outside=str(outside), example_pair=[edges(x), edges(y)])


def steps(w):
    keys = w['types']
    v = [int(k == '1'*M) for k in keys]
    results = []
    for t in range(max(TIMES)+1):
        if t in TIMES:
            weights = dict(zip(keys, v))
            D = w['den']**t
            assert sum(w['volume'][k]*z for k, z in weights.items()) == D
            diff = sum(c*max(0, weights[i]-weights[j]) for i, j, c in w['joint'])
            tv = Fraction(diff, D)
            assert tv <= (1-Fraction(w['outside']))**t
            results.append(dict(round=t, denominator=D, entries=v, tv=str(tv),
                                accuracy=str((1+tv)/2)))
        v = [sum(x*y for x, y in zip(row, v)) for row in w['matrix']]
    return results


def run():
    q, controls = painted()
    boards = list(pairings(N))
    assert len(boards) == 135135
    mass, flags = count(boards, q)
    w = walk(boards, mass)
    return dict(boards=len(boards), pairs=len(boards)*21, controls=controls,
                changes=mass, flags=flags, walk=w, series=steps(w))


if __name__ == '__main__':
    start = process_time()
    print(json.dumps(run(), separators=(',', ':')))
    print('CPU', process_time()-start, file=sys.stderr)

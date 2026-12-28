"""Fixed private cursors. The only scheduling choice left is A or B."""
from itertools import product
import sys
import world as W
from local import cases

HEADER = 'grade k da db states closed zero trapped example'
DUAL = 'm a b flow still halo1 halo2 halo3'


def graph(g, p, sign, n, da, db):
    size = n*n
    rows = []
    for u, neighbors in enumerate(g):
        targets = [(u*size, False)] * (2*n)
        for v, w, tag in neighbors:
            cost = sign*w+p[u]-p[v]
            assert cost >= 0
            targets[tag.bit_length()-1] = (v*size, cost > 0)
        for i in range(n):
            a, pa = targets[i]
            a += (i+da) % n * n
            for j in range(n):
                b, pb = targets[n+j]
                rows.append(((a+j, pa), (b+i*n+(j+db) % n, pb)))
    return rows


def scan(g, p, sign, n, da, db):
    rows = graph(g, p, sign, n, da, db)
    sinks = zero = trapped = 0
    sample = -1
    for z in W.parts(rows, range(len(rows))):
        if any(v not in z for u in z for v, _ in rows[u]):
            continue
        sinks += 1
        if not any(cost for u in z for v, cost in rows[u]):
            zero += 1
            trapped += len(z)
            sample = min(z) if sample < 0 else min(sample, min(z))
    assert sinks
    return len(rows), sinks, zero, trapped, sample


def table():
    yield HEADER
    last = 0
    for w, k, sign in cases():
        n = len(w)
        if n > 9 and (w, k) != ('+++-'*3, 6):
            continue
        if last != n:
            layouts = list(W.catalog(n))
            last = n
        _, xs, choices = layouts[k-1]
        g = W.make(w, W.heights(w), xs, choices)
        p = W.potential(dict(enumerate(g)), sign)
        assert p is not None
        for da, db in product((1,-1), repeat=2):
            yield ' '.join(map(str, (w, k, da, db, *scan(g, p, sign, n, da, db))))


def programs(m):
    # Cursors start at A4, B3. Both advance clockwise.
    n = 4*m
    flowing = ('A'*n + 'B'*n)*2
    stuck = ('AA' + 'BBB' + 'AAAABBBB'*(m-1) + 'AAB')*2
    return flowing, stuck


def execute(m, order):
    n = 4*m
    x = list(map(int, '0101'*m))
    tapes = {'A': [], 'B': []}
    flux = [0]*n
    need, done = set(), set()
    for who in order:
        i = ((4 if who=='A' else 3)+len(tapes[who])) % n
        tapes[who].append(i)
        take = False
        for j in range(n):
            a, b, c, d = [x[t % n] for t in range(j-1,j+3)]
            if b == c:
                continue
            for role in 'AB':
                if not ((b-c == (-1 if j%4==3 else 1)) if role=='A' else a-d == b-c):
                    continue
                for r in (1,2,3):
                    key = (r, role, j, tuple(x[t%n] for t in range(j-r,j+2+r)))
                    need.add(key)
                    if (role, j) == (who, i):
                        done.add(key)
                        take = True
        if take:
            j = (i+1) % n
            flux[i] += x[i]-x[j]
            x[i], x[j] = x[j], x[i]
    assert x == [0,1,0,1]*m and min(flux)==max(flux)
    return tapes, flux[0], [int(not any(key[0]==r for key in need-done)) for r in (1,2,3)]


def examples():
    yield DUAL
    for m in range(2,33):
        (a, flow, _), (b, still, halo) = [execute(m, order) for order in programs(m)]
        assert a == b
        yield ' '.join(map(str, (m, len(a['A']), len(a['B']), flow, still, *halo)))


if __name__ == '__main__':
    if sys.argv[1:] != ['scans']:
        sys.exit('scans.py scans')
    W.save('scans.txt', table())
    W.save('pairs.txt', examples())

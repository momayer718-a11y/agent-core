"""Independent coordinates for launch and positive Bernstein tests for the two drives."""
from fractions import Fraction as F
from functools import lru_cache
from math import comb, isqrt
from decimal import Decimal as D, localcontext
from itertools import product

A = F(81, 100)
K = F(19, 20)
Z = F(0)
I = F(1)
EDGE = F(3, 8)
LATE = int('41839985191875951014207010107258124446740893907996'
           '55879149157147317253242462692209911029813349106836')
SHORT = 418399851918759510142070088224814776
LONG = 418399851918759510142070101072581244


def force(x):
    r = x % 1
    return K*(-r if r < EDGE else 1-r if r > 1-EDGE else 3*r-F(3, 2))


def hit(s, gap, on=True, direction=1):
    """Use eta v even for a free B. Momentum plus scaled drag distance is constant."""
    x = Z
    v = K*s*direction
    for n in range(1, 9):
        y = x+v/K
        coast = v*F('.9')
        if direction*y >= gap:
            touch = v-F('.095')*(direction*gap-x)
            u = coast*coast/(3*touch)
            y = direction*gap+(touch/3-u)/(1-A)
            return n, direction*y, direction*u
        x, v = y, coast+(3*force(y) if on else 0)
    return None


def walk(start, length, on=True, direction=1):
    if start is None:
        return
    _, x, p = start
    for _ in range(length):
        f = direction*force(direction*x) if on else Z
        if f < 0:
            return
        h = x+p+f
        yield x, p, h-x
        x, p = h, (h-x)*A


def verdict(start, points):
    if not start:
        return 'miss'
    if len(points) < 32:
        return 'split'
    if min(t[1] for t in points[24:32]) < F(1, 2):
        return 'slow'
    return 'pass' if all(abs(t[2]-1) <= F('.05') for t in points[24:32]) else 'off'


def launch_rows(data, locks):
    assert len(data) == 1536
    approved = []
    for k, r in enumerate(data):
        i, j = k//48+1, k % 48+1
        s, g = F(i, 8), F(j, 16)
        assert r[:2] == [str(i), str(j)]
        h = hit(s, g)
        path = list(walk(h, 32))
        assert hit(s, g, direction=-1) == h
        assert list(walk(h, 32, direction=-1)) == path
        quiet, dark = hit(Z, g), hit(s, g, False)
        key = verdict(h, path)
        assert quiet is None and key == r[2]
        assert r[3] == str(len(path)+1 if key == 'split' else 0)
        assert r[4] == str(h[0] if h else 0)
        assert r[10:13] == ['miss', verdict(dark, list(walk(dark, 32, False))), key]
        assert r[13] == ('1' if key == 'pass' else '')
        vals = list(h[1:]) if h else []
        if len(path) == 32:
            tail = [t[2] for t in path[24:]]
            vals += [min(t[1] for t in path[24:]), min(tail), max(tail)]
        assert r[5:10] == [f'{float(v):.10f}' for v in vals]+['']*(5-len(vals))
        if key == 'pass':
            x, p, w = path[-1]
            x += w
            e, y = x-round(x)+F('.2'), A*(w-1)
            energy = y*y-F('.76')*e*y+F('.7695')*e*e
            assert energy < F('.00008')
            approved.append([str(i), str(j), *(f'{float(x):.12f}' for x in (e, y, energy))])
    assert approved == locks and len(locks) == 221
    assert min(int(a[0]) for a in locks) == 13


def unconstrained(s, n):
    x, v = Z, s
    for _ in range(n-1):
        x += v
        v = F('.9')*v+3*force(x)/K
    return x, v


def split_partition(l, h, n):
    # In launch speed, insert the inverse images of all field corners.
    edges = [l, h]
    for j in range(1, n):
        more = set(edges)
        for left, right in zip(edges, edges[1:]):
            a = sum(unconstrained(left, j))
            b = sum(unconstrained(right, j))
            lo, hi = sorted((a, b))
            for m in range(lo//1-1, hi//1+2):
                for t in (m-EDGE, m+EDGE):
                    if lo < t < hi:
                        more.add(left+(t-a)*(right-left)/(b-a))
        edges = sorted(more)
    return edges


def cuts(data):
    out = []
    for j, count in enumerate((1, 2, 4, 5, 12, 28, 83, 295), 1):
        nodes = split_partition(Z, F('.4184'), j)
        assert len(nodes) == count+1
        for l, h in zip(nodes, nodes[1:]):
            x, p = unconstrained(l, j)
            y, u = unconstrained(h, j)
            xs = {l, h}
            for a, b in ((p-2, u-2), (x-3, y-3), (x+p, y+u), (x+p-3, y+u-3)):
                if a*b < 0:
                    xs.add(l+a*(h-l)/(a-b))
            xs = sorted(xs)
            for t, v in zip(xs, xs[1:]):
                m, w = unconstrained((t+v)/2, j)
                if w < 2 or m > 3 or m+w < 0:
                    continue
                bounds = []
                endpoints = []
                for s in (t, v):
                    m, w = unconstrained(s, j)
                    endpoints.append((m, w))
                    contact = K*w-F('.095')*min(3-m, w)
                    bounds.append(A*(K*w)**2/(3*contact))
                out.append([str(i) for i in (j, count, t, v, *[r[0] for r in endpoints],
                                              *[r[1] for r in endpoints], max(bounds))])
    assert out == data and len(data) == 35
    strong = [r for r in data if F(r[-1]) > F('.575010')]
    assert len(strong) == 1 and strong[0][0] == '7'
    for s in map(F, strong[0][2:4]):
        x, t = unconstrained(s, 7)
        assert x == F('1924.74769')*s-F('802.73895')
        assert t == F('20519.112141')*s-F('8582.830155')
        assert max(sum(unconstrained(s, j)) for j in range(1, 7)) < 3
        assert x > F('2.54') and t >= 2
        assert hit(s, F(3))[1] < F('3.621')


def launch_theorems():
    def energy(x, v):
        return v*v-F('.76')*x*v+F('.7695')*x*x

    for x, v in [(I, Z), (Z, I), (I, I)]:
        assert energy(x+v-K*x, A*(v-K*x)) == A*energy(x, v)
    assert F('.019') < F('.6251')*F('.175')**2
    assert F('.019')*A**24 < F('.000121')
    nodes = split_partition(F('.41842'), F('.41845'), 7)
    assert len(nodes) == 5
    states = [unconstrained(t, 7) for t in nodes]
    assert all(max(sum(unconstrained(s, j)) for j in range(1, 7)) < F('2.875') for s in nodes)
    assert min(map(sum, states)) > 3
    for x, t, g in product(*[(min(z), max(z)) for z in zip(*states)], [F('2.875'), F(3)]):
        after = (K*t-F('.095')*(g-x))/3
        p = A*(K*t)**2/(9*after)
        pos = g+(after-p)/(1-A)
        assert energy(pos-F('3.8'), p-A) < F('.012985')
    n = 10**144
    r = isqrt(46189*n*n)
    for L in (F('1.52')+F(r, 100*n), F('1.52')+F(r+1, 100*n)):
        assert A-7*L/120-F(1, 4**31) > F('.5959')
        for numerator, unit in [(LONG, 10**36), (LATE, 10**100)]:
            for i in (0, 1):
                cycle, x, p = hit(F(numerator+i, unit), F(3))
                assert cycle == 7
                D0 = p-A-L*(4-x-F(13, 30))
                assert D0 < 0 if not i else D0 > 0
    for i in (0, 1):
        h = hit(F(SHORT+i, 10**36), F(3))
        rows = list(walk(h, 40))
        assert len(rows) == 33 and h[0] == 7
        assert all(F('.375') < -x % 1 < F('.5') and p > F('.5') and w < 1
                   for x, p, w in rows[:32])
        assert all(w > K for x, p, w in rows[:31])
        assert rows[31][-1] < K if not i else rows[31][-1] > K
    late = list(walk(hit(F(LATE, 10**100), F(3)), 160))
    assert len(late) == 147 and late[-1][-1] < K
    assert all(p >= F('.5') and K <= w <= 2-K for _, p, w in late[:146])
    return late


QMIN = F('0.9869162813660015632515181')
QMAX = QMIN+F(1, 10**25)
assert QMIN**16 < A < QMAX**16


def combine(*terms):
    result = {}
    for weight, shift, terms_in in terms:
        for n, v in terms_in.items():
            result[n+shift] = result.get(n+shift, Z)+weight*v
    return result


def arc(p, m):
    factor = F(1600, 19*m)
    return combine((factor, 0, p), (-factor, m, p))


def scaled(e, y, d, live):
    # Work directly with r^16 times each quantity to avoid Laurent division.
    c = {16: I}
    v = {0: A*(1+y-K*e)}
    left, right = {**v, 16: -d/2}, {**v, 16: d}
    b0 = {16: (1-K)*e+y}
    left_move, right_move = arc(left, 15), arc(right, 18)
    g = combine((1, 0, right_move), (-1, 0, left_move))
    b = combine((1, 0, b0), (1, 0, left_move), (-1, 0, arc(v, 16)))
    impulse = combine((1-A, 0, c), (-K, 0, b if live else b0))
    l = combine((1, 15, left), (F(3, 2), 0, impulse))
    r = combine((1, 18, right))
    return c, b, g, l, r


def travel(m, z):
    return F(1600, 19*m)*(1-z**m)


def slack(terms, l, r):
    _, _, g, a, b = terms
    return combine((travel(15, l), 0, a), (-travel(18, r), 0, b), (-1, 0, g))


@lru_cache(None)
def basis(j, n):
    # Bernstein coefficients of r^n on r=1-0.0131*t, degree elevated to 34.
    return sum(F(comb(n, k)*comb(j, k), comb(34, k))*F('-.0131')**k
               for k in range(min(n, j)+1))


def positive(terms):
    assert max(terms) <= 34
    for j in range(35):
        assert sum(b*basis(j, i) for i, b in terms.items()) > 0


def bernstein():
    count = 0
    for e, y in product([F('-.013'), F('.013')], [F('-.012'), F('.012')]):
        for d in (F('.13'), F('.168')):
            c, b, g, u, v = scaled(e, y, d, True)
            positive(combine((1, 0, b), (F('.175'), 0, c)))
            positive(combine((-1, 0, b), (F('.2'), 0, c)))
            positive(combine((-1, 0, g), (F('.24'), 0, c)))
            positive(combine((1, 0, v), (F('-.87'), 0, c)))
            positive(combine((1, 0, u), (-1, 0, v)))
            count += 5
        for live in (True, False):
            strengths = (F('.15'), F('.168')) if live else (F('.13'), F('.15'))
            for d, l, r in product(strengths, (QMIN, QMAX), (QMIN, QMAX)):
                s = slack(scaled(e, y, d, live), l, r)
                positive({i: (i-16)*b for i, b in s.items()})
                count += 1
    return count


def margin(d, r, left, right, live):
    def value(x, y):
        s = slack(scaled(x, y, d, live), left, right)
        return sum(c*r**(j-16) for j, c in s.items())

    base = value(Z, Z)
    a, b = value(I, Z)-base, value(Z, I)-base
    # Inverse of the two-dimensional energy matrix.
    spread = (a*a+F('.76')*a*b+F('.7695')*b*b)/6251
    if base*base < spread:
        flag = 'mixed'
    else:
        assert base*base > spread
        flag = 'all' if base > 0 else 'none'
    return flag, float(base)-float(spread)**0.5, float(base)+float(spread)**0.5


def response(timing):
    lower = F('0.167054084293475300')
    assert margin(lower, QMIN, QMAX, QMIN, True)[0] == 'all'
    assert margin(lower+F(1, 10**18), QMAX, QMIN, QMAX, True)[0] == 'mixed'
    lo = margin(F('.15'), QMIN, QMAX, QMIN, True)[1]
    assert 0.03344238 < lo < 0.03344239
    assert len(timing) == 13
    with localcontext() as ctx:
        ctx.prec = 54
        for d, phi, key, a, b in timing:
            exponent = (1-D(phi)/100000)/8
            z = F(D('.9')**exponent)
            for r, l, q in [(z-F(1, 10**45), QMAX, QMIN), (z+F(1, 10**45), QMIN, QMAX)]:
                result, m, n = margin(F(int(d), 100), r, l, q, False)
                assert result == key
                assert abs(m-float(a)) < 6e-13 and abs(n-float(b)) < 6e-13
    # Bounds for recovery and isolated counterexamples.
    assert F('.81')*F('.87')*QMIN**18 > F('.5')
    assert F('.987')*A*QMIN**38+F('.13')*QMIN**54 > F('.5')
    assert (F('.01')*F('.9')**24+F('5.14')*F('.002')*A**21) < F('.001')
    h = hit(F('.41842'), F(3))
    x, p, w = list(walk(h, 32))[-1]
    e, y = x+w-F('35.8'), A*(w-1)
    assert h[0] == 7
    for xx, yy, d, approx in [(e, y, F('.18'), -0.01339962),
                               (F('.00647'), F('.01104'), F('.168'), -0.00183948)]:
        assert F('.7695')*xx**2-F('.76')*xx*yy+yy**2 < F('.0001')
        s = slack(scaled(xx, yy, d, True), QMIN, QMAX)
        v = sum(c*QMAX**(j-16) for j, c in s.items())
        assert v < 0 and abs(float(v)-approx) < 1e-8

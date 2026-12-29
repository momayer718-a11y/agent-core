"""Exact launch bounds. Run as a script to create lock.csv and cut.csv."""
import csv
from fractions import Fraction as F
from time import process_time

from launch import A, K, R, catch, pulse, phase

ONE, ZERO = F(1), F(0)
S = F('0.4184')
Z = F(13, 30)
STOP = F('0.5959')
CERT = F('0.019')


def energy(e, y):
    return (y-F('0.38')*e)**2 + F('0.6251')*e*e


def grid():
    for i in range(1, 33):
        for j in range(1, 49):
            hit = catch(F(i, 8), F(j, 16))
            if not hit:
                continue
            _, x, p = hit
            for _ in range(32):
                f = pulse(x)
                if f < 0:
                    break
                w = p+f
                x, p = x+w, A*w
            else:
                e, y = phase(x)+F(1, 5), p-A
                yield i, j, e, y, energy(e, y)


def lerp(a, b, v):
    return tuple(x+(y-x)*v for x, y in zip(a, b))


def legs(lo, hi, n):
    """Endpoints of affine histories (s, x_0,...,x_(n-1), free stride)."""
    initial = [(lo, ZERO, lo), (hi, ZERO, hi)]
    parts = [initial]
    for _ in range(1, n):
        more = []
        for a, b in parts:
            x, y = a[-2]+a[-1], b[-2]+b[-1]
            cuts = [ZERO, ONE]
            low, high = sorted((x, y))
            for m in range(low//1, high//1+1):
                for z in (m+R, m+1-R):
                    if low < z < high:
                        cuts.append((z-x)/(y-x))
            points = []
            for v in sorted(cuts):
                h = lerp(a, b, v)
                x = h[-2]+h[-1]
                t = F(9, 10)*h[-1] + 3*pulse(x)/K
                points.append((*h[:-1], x, t))
            more.extend(zip(points, points[1:]))
        parts = more
    return parts


def sliced(a, b):
    """Clip t>=2 and x<=3, x+t>=0. Split at x+t=3."""
    l, r = ZERO, ONE
    for f in (lambda x, t: t-2, lambda x, t: 3-x, lambda x, t: x+t):
        c, d = f(*a[-2:]), f(*b[-2:])
        if max(c, d) < 0:
            return
        if min(c, d) < 0:
            h = c/(c-d)
            if c < 0:
                l = max(l, h)
            else:
                r = min(r, h)
    if l > r:
        return
    points = [lerp(a, b, l), lerp(a, b, r)]
    x, y = sum(a[-2:])-3, sum(b[-2:])-3
    if x != y and l < x/(x-y) < r:
        points.insert(1, lerp(a, b, x/(x-y)))
    yield from zip(points, points[1:])


def meet(x, t, g):
    r = 1-(g-x)/(10*t)
    assert F(9, 10) <= r <= 1
    return g+F(5, 3)*t*(r-A/r), F(19, 60)*t*A/r


def bound(pt):
    x, t = pt[-2:]
    return meet(x, t, min(F(3), x+t))[1]


def cuts():
    for n in range(1, 9):
        pieces = legs(ZERO, S, n)
        for a, b in pieces:
            for l, r in sliced(a, b):
                yield n, len(pieces), l, r, max(bound(l), bound(r))


def patch():
    parts = legs(F('0.41842'), F('0.41845'), 7)
    pts = [z for pair in parts for z in pair]
    assert max(max(h[1:-1]) for h in pts) < F(23, 8)
    assert min(sum(h[-2:]) for h in pts) > 3
    xs = [h[-2] for h in pts]
    ts = [h[-1] for h in pts]
    gl = F(23, 8)
    # X increases in x,t,g. Pre-velocity p decreases only in x.
    xl = meet(min(xs), min(ts), gl)[0]
    xr = meet(max(xs), max(ts), F(3))[0]
    pl = meet(max(xs), min(ts), gl)[1]
    pr = meet(min(xs), max(ts), F(3))[1]
    top = max(energy(x-F(19, 5), p-A)
              for x in (xl, xr) for p in (pl, pr))
    assert top < CERT
    return len(parts), xl, xr, pl, pr, top


def bracket(test, digits):
    unit = 10**digits
    lo, hi = int(F('0.41839985')*unit), int(S*unit)
    assert not test(F(lo, unit)) and test(F(hi, unit))
    while hi-lo > 1:
        m = (lo+hi)//2
        if test(F(m, unit)):
            hi = m
        else:
            lo = m
    return lo, hi


def first(s):
    n, x, p = catch(s, F(3))
    assert n == 7
    return 4-x, p


def side(s):
    # D = p-A + (1.52 + sqrt(46189)/100)*(Z-z).
    z, p = first(s)
    assert z < Z and p < A
    a = (A-p)/(Z-z)-F('1.52')
    return a <= 0 or a*a <= F(46189, 10000)


def outer(s, length):
    z, p = first(s)
    for _ in range(length):
        w = p+3*K*(F(1, 2)-z)
        yield z, p, w
        z, p = z+1-w, A*w


def tape(s, limit):
    """Exact trajectory to the first separating pulse."""
    n, x, p = catch(s, F(3))
    triples = []
    for j in range(1, limit+1):
        k = pulse(x)
        if k < 0:
            return j, triples
        w = p+k
        triples.append((x, p, w))
        x, p = x+w, A*w
    return 0, triples


def thresholds():
    unit = 10**36
    a, b = bracket(lambda s: list(outer(s, 32))[-1][2] >= K, 36)
    c, d = bracket(side, 36)
    assert b < c
    for m in (a, b):
        for j, (z, p, w) in enumerate(outer(F(m, unit), 32), start=1):
            assert R < z < F(1, 2) and p > F(1, 2)
            assert w < 1 and (j == 32 or w > K)
    # Rational, tiny perturbation of the infinite-time boundary.
    e, _ = bracket(side, 100)
    split, path = tape(F(e, 10**100), 220)
    assert split and all(p > F(1, 2) and K <= w <= 2-K
                         for _, p, w in path[:128])
    return a, b, c, d, e, split


def write(name, header, rows):
    with open(name, 'w', encoding='utf-8', newline='') as out:
        csv.writer(out, lineterminator='\n').writerows([header, *rows])


if __name__ == '__main__':
    start = process_time()
    data = list(grid())
    assert len(data) == 221
    worst = max(data, key=lambda d: d[4])
    assert worst[4] < F(1, 12500)
    print('worst', worst[:2], float(worst[4]))
    pieces = list(cuts())
    hot = [d for d in pieces if d[-1] >= STOP]
    assert len(hot) == 1
    n, _, l, r, _ = hot[0]
    assert n == 7 and r[0] == S and l[-1] == 2
    assert 0 < r[-2]-l[-2] < r[-1]-l[-1]
    assert l[-2] > F('2.54') and meet(r[-2], r[-1], F(3))[0] < F('3.621')
    assert max(max(h[1:-1]) for h in (l, r)) < 3
    print('cuts', len(pieces), 'max other', float(max(d[-1] for d in pieces if d not in hot)))
    print('patch', *map(float, patch()))
    print('boundaries', *thresholds())
    write('lock.csv', ('s8', 'g16', 'e33', 'y33', 'E33'),
          ((i, j, *(f'{float(v):.12f}' for v in row)) for i, j, *row in data))
    write('cut.csv', ('cycle', 'pieces', 's_left', 's_right', 'x_left', 'x_right',
                      'stride_left', 'stride_right', 'upper_u'),
          ((n, count, l[0], r[0], l[-2], r[-2], l[-1], r[-1], cap)
           for n, count, l, r, cap in pieces))
    print('CPU', process_time()-start)

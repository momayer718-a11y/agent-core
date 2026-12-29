"""Verify the cover as disjoint strips, then audit its impact brackets.

The root audit uses an algebraic minimum, independent of the search grid.
The return-map enclosure itself is shared with guard.
"""
from collections import defaultdict, Counter
from functools import lru_cache

import guard as model

UNIT = 10**25
QLOW = 9869162813660015632515181
SCALE = 10**14
assert 100*QLOW**16 < 81*UNIT**16 < 100*(QLOW+1)**16
N = model.N
M = UNIT*N
M8, M14, M22 = M**8, M**14, M**22


@lru_cache(None)
def bounds(i):
    # 209 times the gap-change primitives J8,J22. Denominator M^22.
    r = M-i*(UNIT-QLOW)
    s = r+i
    jb = 2200*(M8-s**8)*M14, 2200*(M8-r**8)*M14
    jc = 800*(M22-s**22), 800*(M22-r**22)
    return jb, jc, (r**14, s**14)


def signs(g, b, c, i):
    jb, jc, rt = bounds(i)
    p = sorted(c*n for n in jc)
    q = sorted(-b*n for n in jb)
    v = sorted(c*n-b*M14 for n in rt)
    return 209*M22*g+p[0]+q[0], 209*M22*g+p[1]+q[1], *v


def positive_min(g, b, c):
    # At an interior minimum, r^14=b/c and the only fractional
    # term in 209*gap is 1400*b*(b/c)^(4/7).
    assert c < b < 0
    t = 209*g+800*c-2200*b
    return t > 0 and t**7*c**4 > (-1400*b)**7*b**4


def no_earlier(g, b, c, i):
    if i == 0:
        return True
    val, _, _, der = signs(g, b, c, i)
    if c >= 0:
        return val > 0
    if b <= c:
        return True
    if der <= 0:
        return val > 0
    return positive_min(g, b, c)


def certain(g, b, c, i):
    if not i:
        return g == 0 and b >= c
    _, val, der, _ = signs(g, b, c, i)
    if val <= 0:
        return True
    return c < b < 0 and der >= 0 and not positive_min(g, b, c)


class Checked(model.Times):
    def __init__(self):
        super().__init__()
        self.counts = Counter()

    def hits(self, g, b, c):
        span, optional = super().hits(g, b, c)
        low = max(0, g.lo), b.hi, c.lo
        high = max(0, g.hi), b.lo, c.hi
        if span is None:
            assert optional and no_earlier(*low, N)
            self.counts['none'] += 1
        else:
            i, j = span
            assert 0 <= i <= j <= N
            assert no_earlier(*low, i)
            if not optional:
                assert certain(*high, j)
            elif j < N:
                # A first inward crossing beyond j requires a nonpositive
                # derivative there. Even the lower curve is already rising.
                assert c.lo < 0 and signs(*low, j)[2] > 0
            self.counts['both' if optional else 'hit'] += 1
        return span, optional


def tiling(data, left, right, low, high):
    events = defaultdict(list)
    for a, b, c, d in data:
        assert left <= a < b <= right and low <= c < d <= high
        events[a].append((c, d, 1))
        events[b].append((c, d, -1))
    live = Counter()
    assert min(events) == left and max(events) == right
    for x in sorted(events):
        for a, b, j in events[x]:
            live[a, b] += j
            assert live[a, b] >= 0
            if not live[a, b]:
                del live[a, b]
        if x == right:
            assert not live
            continue
        end = low
        for a, b in sorted(live):
            assert live[a, b] == 1 and a == end
            end = b
        assert end == high


def polygon(k, x, p):
    # Exact integer inequalities, with positions and velocities scaled by 10^14.
    z = 200*SCALE//10000
    if k == 0:
        return (-50*z <= x <= 350*z
                and max(25500*z+20*x, 23000*z+43*x) <= 100*p
                <= min(31500*z+65*x, 34000*z+45*x))
    if k == 1:
        return (240*z <= x <= 450*z and 24000*z+48*x <= 100*p
                <= min(33000*z+50*x, 51000*z, 51800*z-65*(x-380*z)))
    return (340*z <= x <= 460*z and max(27000*z, 27000*z+117*(x-360*z))
            <= 100*p <= 47600*z)


def contained(x, v):
    corners = []
    for a in (-1, 1):
        for b in (-1, 1):
            xx = x.mid+a*x.x+b*x.v
            vv = v.mid+a*v.x+b*v.v
            for dx in (-x.err, x.err):
                for dv in (-v.err, v.err):
                    for scale in (199, 201):
                        corners.append(((xx+dx)*scale, (vv+dv)*scale))
    # Multiplying both sides by 200 preserves all comparisons.
    for k in range(3):
        if all(polygon(k, a, b) for a, b in corners):
            return True
    return False


def inspect(rows):
    assert len(rows) == 3318 and model.B == SCALE
    t = Checked()
    sets = defaultdict(list)
    for reg, dep, left, right, bottom, top, label in rows:
        j, a, b = int(reg), int(left), int(right)
        c, d = (int(bottom), int(top)) if j != 5 else (0, 1)
        assert 0 <= j <= 5 and 0 <= int(dep) <= 24
        sets[j].append((a, b, c, d))
        x = model.Form((a+b)//2, (b-a+1)//2)
        if j == 5:
            assert label == 'enter' and model.arrival(t, x) == 7
            continue
        v = model.Form((c+d)//2, 0, (d-c+1)//2)
        if label == 'out':
            assert j == 0 and all(any(u.hi < 0 for u in p) for p in model.tube(x, v))
            continue
        assert label == 'in'
        result = model.propagate(t, model.fast(x, v, 20 if j < 2 else 19))
        assert result
        for xx, yy, u, w, _, joined in result:
            assert joined and xx is yy and u is w and contained(xx, u)
    corners = [(7, 460, 240, 520), (7, 60, 248, 366), (235, 353, 191, 305),
               (120, 280, 320, 390), (150, 310, 290, 330)]
    for j, box in enumerate(corners):
        tiling(sets[j], *(n*SCALE//10000 for n in box))
    tiling(sets[5], 2875*SCALE//1000, 3*SCALE, 0, 1)
    return dict(t.counts)

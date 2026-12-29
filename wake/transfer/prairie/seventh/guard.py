"""Enclose the BC return map after a cold start. Integers represent 10^-14.
No external data or floating point is used to prove separation.
"""
from bisect import bisect_right
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from time import process_time

from threshold import write

B = 10**14
N = 16384
q = 98691628136600
assert 100*q**16 < 81*B**16 < 100*(q+1)**16
DAMAGE = 15*B//100


def up(a, b):
    return -(-a//b)


def power(a, b, m):
    return a**m*B//b**m


def drag(m):
    return 19*m*B//1600


class Times:
    """Grid in the attenuation r. Store outward bounds at each node."""
    def __init__(self):
        self.tables = {k: [] for k in (8, 14, 22, -7, 7, -14, 'p',
                                        'j', 'm', 'a', 'c')}
        self.neg = []
        for i in range(N+1):
            lo, hi = B-up(i*(B-q), N), B-i*(B-q-1)//N
            for m in (8, 14, 22):
                self.tables[m].append((power(lo, B, m), power(hi, B, m)+1))
            self.neg.append(-self.tables[14][-1][0])
            if i:
                assert -self.neg[-2] > self.tables[14][-1][1]
            for m, k in [(8, 'a'), (22, 'c')]:
                u, v = self.tables[m][-1]
                self.tables[k].append(((B-v)*B//drag(m), up((B-u)*B, drag(m))))
            # alpha=q/r, the attenuation left in the period.
            a, b = q*B//hi, up((q+1)*B, lo)
            for m, key in [(7, 7), (14, 'p')]:
                self.tables[key].append((power(a, B, m), power(b, B, m)+1))
                self.tables[-m].append((power(B, b, m), power(B, a, m)+1))
            def dist(m):
                return ((B-power(b, B, m)-1)*B//drag(m),
                        up((B-power(a, B, m))*B, drag(m)))
            l, r = dist(8), dist(22)
            z = dist(15)
            # Both differences increase with remaining time.
            self.tables['j'].append((l[0]-r[1], l[1]-r[0]))
            self.tables['m'].append(((l[0]+r[0])//2-z[1],
                                     up(l[1]+r[1], 2)-z[0]))

    def span(self, name, lo, hi):
        t = self.tables[name]
        if name in ('a', 'c', 'p', 7):
            return t[lo][0], t[hi][1]
        return t[hi][0], t[lo][1]

    def root(self, gap, b, c, lower):
        """First possible / guaranteed impact, or N+1. Gap is nonnegative.
        The curve in z=J8 has derivative c*r^14-b, with r decreasing.
        """
        assert gap >= 0
        if gap == 0 and b >= c and (b > c or b >= 0):
            return 0
        def value(i):
            x = self.tables['a'][i]
            y = self.tables['c'][i]
            # Lower bound uses the high endpoint when its coefficient is negative.
            iy = int((c < 0) == lower)
            ix = int((b > 0) == lower)
            return gap*B+c*y[iy]-b*x[ix]
        end = N
        if c < 0 and b < 0:
            if b <= c:
                return N+1
            end = max(0, bisect_right(self.neg, -(up(b*B, c)))-1)
        if value(end) > 0:
            if not lower or end == N:
                return N+1
            # The minimum lies at most two grid cells later.
            diff = min(0, c*self.tables[14][end][1]-b*B)
            length = self.tables['a'][min(end+2, N)][1]-self.tables['a'][end][0]
            if value(end)*B+diff*length > 0:
                return N+1
            return end
        l, h = 0, end
        while h-l > 1:
            m = (l+h)//2
            if value(m) > 0:
                l = m
            else:
                h = m
        return l if lower else h

    def hits(self, g, b, c):
        gl = max(0, g.lo)
        t = self.root(gl, b.hi, c.lo, True)
        if t > N:
            return None, True
        r = self.root(max(0, g.hi), b.lo, c.hi, False)
        cap = N
        if c.lo < b.hi < 0:
            cap = min(N, max(0, bisect_right(self.neg, -up(b.hi*B, c.lo))-1)+2)
        assert t <= min(cap, r)
        return (t, min(cap, r)), r > N


class Form:
    """Constant + two coefficients in [-1,1] parameters + independent error."""
    __slots__ = 'mid', 'x', 'v', 'err', 'lo', 'hi'

    def __init__(self, mid, x=0, v=0, err=0):
        self.mid, self.x, self.v, self.err = mid, x, v, err
        d = abs(x)+abs(v)+err
        self.lo, self.hi = mid-d, mid+d

    def __add__(self, o):
        return Form(self.mid+o.mid, self.x+o.x, self.v+o.v, self.err+o.err)

    def __sub__(self, o):
        return Form(self.mid-o.mid, self.x-o.x, self.v-o.v, self.err+o.err)

    def scale(self, k, d=1):
        return Form(self.mid*k//d, self.x*k//d, self.v*k//d,
                    up(self.err*abs(k), d)+3)

    def interval(self, ends):
        a, b = ends
        assert a <= b
        u = self.scale(a+b, 2*B)
        spread = up((b-a)*max(abs(self.lo), abs(self.hi)), 2*B)
        return Form(u.mid, u.x, u.v, u.err+spread)

    def radius(self):
        return max(abs(self.lo), abs(self.hi))


def init(x, y, b, c):
    return x, y, b, c, y-x, False


def together(x, v):
    return x, x, v, v, Form(0), True


@lru_cache(None)
def free_matrix(m):
    a, b, c, d = F(1), F(0), F(0), F(1)
    for _ in range(m):
        a, b, c, d = (-2*a+F(20, 19)*c, -2*b+F(20, 19)*d,
                      F(-513, 200)*a+F(9, 10)*c, F(-513, 200)*b+F(9, 10)*d)
    lo = power(q, B, 22*m)
    hi = power(q+1, B, 22*m)+1
    cc = ((B-hi)*B//drag(22), up((B-lo)*B, drag(22)))
    return *((int(v*B)-1, int(v*B)+1) for v in (a, b, c, d)), cc, (lo, hi)


def free_test():
    # First period verified separately. With C going right, the free gap
    # has no interior minimum. Check both extremes of x/u thereafter.
    for j in range(1, 22):
        a, b, _, _, cc, _ = free_matrix(j)
        for r in (F(0), F(2)):
            p = Form(int(B*r)).interval(a)+Form(B).interval(b)
            assert p.radius()*7 < 37*B
            if j > 1:
                assert int(B*r)+cc[0] > p.hi


def fast(x, v, m):
    assert 0 < v.lo and 0 <= x.lo and x.hi <= 2*v.lo and v.hi <= 7*B//100
    a, b, c, d, cc, cv = free_matrix(m)
    return init(x.interval(a)+v.interval(b), x+v.interval(cc),
                x.interval(c)+v.interval(d), v.interval(cv))


def collide(table, x, y, b, c, v0, duration):
    """Impact inside one interval. Express endpoints using the two free endpoints."""
    i, j = duration
    def times(u, key):
        return u.interval(table.span(key, i, j))

    left, right = times(b, 8), times(c, 22)
    m = (left+right).scale(1, 2)
    start = (x.scale(-2)+y+v0.scale(20, 19)+c.interval(table.tables['c'][N])).scale(1, 2)
    end_b = b.scale(9, 10)
    end_c = c.interval(table.tables[22][N])
    if m.lo <= 0:
        v = (end_b+times(end_c, -14)).scale(1, 2)
        w = (times(end_b, 'p')+end_c).scale(1, 2)
        yield (start+times(right, 'j').scale(1, 2), start-times(left, 'j').scale(1, 2),
               v, w, times(m, 'j').scale(-1), False)
    if m.hi >= 0:
        v = (times(end_b, 7)+times(end_c, -7)).scale(1, 2)
        pos = start-times(left-right, 'j').scale(1, 4)-times(m, 'm')
        yield together(pos, v)


def step(table, state, damage):
    x, y, v, w, g, tight = state
    b, c = v-x.scale(57, 20), w-Form(damage)
    assert not (tight and damage)
    assert x.radius()*8 < 3*B
    # A common upper bound on speed also bounds motion between events.
    assert max(x.radius(), y.radius())+up(106*max(b.radius(), c.radius()), 100) < B
    if tight and x.hi <= 0 and (b+c).lo >= 0:
        s = v-x.scale(57, 40)
        jl = ((B-power(q+1, B, 15)-1)*B//drag(15),
              up((B-power(q, B, 15))*B, drag(15)))
        mx = B-up(57*jl[1], 40), B-57*jl[0]//40
        yield together(x.interval(mx)+v.interval(jl), s.interval((power(q, B, 15), power(q+1, B, 15)+1)))
        return
    times, may_miss = table.hits(g, b, c)
    if may_miss:
        yield init(x.scale(-2)+v.scale(20, 19), y+c.interval(table.tables['c'][N]),
                   b.scale(9, 10), c.interval(table.tables[22][N]))
    if times:
        yield from collide(table, x, y, b, c, v, times)


def tube(x, v):
    """Three overlapping polygons, all inequalities nonnegative."""
    def milli(t):
        return Form(t*B//1000)
    def c(i):
        return Form(i*B//10000)
    return [
        [x+milli(5), milli(35)-x, v-c(255)-x.scale(20, 100), v-c(230)-x.scale(43, 100),
         c(315)+x.scale(65, 100)-v, c(340)+x.scale(45, 100)-v],
        [x-milli(24), milli(45)-x, v-c(240)-x.scale(48, 100),
         c(330)+x.scale(50, 100)-v, c(510)-v, c(518)-(x-milli(38)).scale(65, 100)-v],
        [x-milli(34), milli(46)-x, v-c(270), v-c(270)-(x-milli(36)).scale(117, 100),
         c(476)-v],
    ]


def inside(x, v):
    return any(all(t.lo >= 0 for t in region) for region in tube(x, v))


def scaled_inside(x, v):
    # The whole line segment of rescalings must be in one convex polygon.
    low = tube(x.scale(199, 200), v.scale(199, 200))
    high = tube(x.scale(201, 200), v.scale(201, 200))
    return any(all(t.lo >= 0 for t in a+b) for a, b in zip(low, high))


def propagate(table, s, howmany=4):
    states = [s]
    for j in range(howmany):
        states = [q for t in states for q in step(table, t, DAMAGE if not j else 0)]
        assert states
    return states


def classify(table, x, v, periods, cropped):
    if cropped and all(any(t.hi < 0 for t in region) for region in tube(x, v)):
        return 'out'
    n = 0
    for xx, _, vv, _, _, joined in propagate(table, fast(x, v, periods)):
        n += 1
        if not joined:
            return 'apart'
        if not scaled_inside(xx, vv):
            return 'edge'
    assert n
    return 'in'


# Rectangles have units of 0.0001. Only the first is clipped to the polygons.
REGIONS = [(20, 7, 460, 240, 520), (20, 7, 60, 248, 366),
           (19, 235, 353, 191, 305), (19, 120, 280, 320, 390),
           (19, 150, 310, 290, 330)]


def cover(table, index, output, limit=24):
    periods, *corners = REGIONS[index]
    todo = [(*(n*B//10000 for n in corners), 0)]
    count = Counter()
    unresolved = []
    while todo:
        l, h, a, b, depth = todo.pop()
        x = Form((l+h)//2, up(h-l, 2))
        v = Form((a+b)//2, 0, up(b-a, 2))
        if h-l > B//500 or b-a > B//1000:
            kind = 'big'
        else:
            try:
                kind = classify(table, x, v, periods, index == 0)
            except AssertionError:
                kind = 'wide'
        if kind in ('out', 'in'):
            output.append((index, depth, l, h, a, b, kind))
            count[(depth, kind)] += 1
            continue
        if depth >= limit:
            count[(depth, kind)] += 1
            unresolved.append((l, h, a, b, kind))
        elif h-l > 2*(b-a):
            m = (l+h)//2
            todo.extend([(l, m, a, b, depth+1), (m, h, a, b, depth+1)])
        else:
            m = (a+b)//2
            todo.extend([(l, h, a, m, depth+1), (l, h, m, b, depth+1)])
        assert sum(count.values()) < 20000
    return count, unresolved


def sixth(g):
    x = Form(0)
    y = g
    v = Form(0)
    for i in range(1, 6):
        *_, dist, weight = free_matrix(24*i)
        y = y-Form(DAMAGE).interval(dist)
        v = v-Form(DAMAGE).interval(weight)
    return init(x, y, x, v)


def advance(table, state, length):
    x, _, v, _, _, joined = state
    assert joined and v.lo > 0
    check = x.scale(3)+v.interval(table.tables['c'][N])-v.scale(20, 19)
    if check.hi >= 0:
        yield fast(x, v, length)
    if check.lo <= 0:
        found = False
        for a, _, u, _, _, hit in step(table, state, 0):
            if hit:
                assert a.lo*100 > 3*u.hi
                yield fast(a, u, length-1)
                found = True
        assert found


def fits(x, v, indices):
    for j in indices:
        _, l, h, a, b = REGIONS[j]
        if (x.lo*10000 >= l*B and x.hi*10000 <= h*B and
                v.lo*10000 >= a*B and v.hi*10000 <= b*B):
            return True
    return False


def extension(table, s):
    x, _, v, _, _, joined = s
    if not joined or v.lo <= 0:
        return False
    if inside(x, v):
        return True
    endgap = x.scale(3)+v.interval(table.tables['c'][N])-v.scale(20, 19)
    if endgap.hi >= 0:
        # In this branch the actual x >= sigma*v, sigma>0.0299.
        if not (x.hi*10000 <= 60*B and v.lo*10000 >= 248*B and v.hi*10000 <= 366*B):
            return False
    if endgap.lo > 0:
        return True
    if x.hi >= 0 and not (v.lo*10000 >= 245*B and v.hi*10000 <= 334*B):
        return False
    if x.lo <= 0:
        # Immediate shared impulse. Over-extend through any tiny positive x.
        jl = ((B-power(q+1, B, 15)-1)*B//drag(15),
              up((B-power(q, B, 15))*B, drag(15)))
        mx = B-up(57*jl[1], 40), B-57*jl[0]//40
        y = x.interval(mx)+v.interval(jl)
        w = (v-x.scale(57, 40)).interval((power(q, B, 15), power(q+1, B, 15)+1))
        if not fits(y, w, [2, 3, 4]):
            return False
    return True


def arrival(table, g):
    state = sixth(g)
    x, y, v, w, *_ = state
    assert y.lo > 0 and (y+(w-Form(DAMAGE)).interval(table.tables['c'][N])).hi < 0
    for s in propagate(table, state, 3):
        for ready in advance(table, s, 21):
            for zz in propagate(table, ready):
                if not extension(table, zz):
                    return 0
    return 7


def starts(t, output, limit=18):
    todo = [(2875*B//1000, 3*B, 0)]
    stats = Counter()
    unresolved = []
    while todo:
        a, b, d = todo.pop()
        if d < 6:
            k = 0
        else:
            try:
                k = arrival(t, Form((a+b)//2, up(b-a, 2)))
            except AssertionError:
                k = -1
        if k > 0:
            output.append((5, d, a, b, '', '', 'enter'))
            stats[(d, k)] += 1
        elif d >= limit:
            unresolved.append((a/B,b/B,k))
        else:
            m = (a+b)//2
            todo += [(a, m, d+1), (m, b, d+1)]
        assert len(unresolved)+sum(stats.values()) < 5000
    return stats, unresolved


def gate_bounds():
    """Implications used when there is one extra period after the section."""
    a = F(q, B)
    b = F(q+1, B)
    def dist(m, z):
        return F(1600, 19*m)*(1-z**m)
    jb = F(20, 19)
    assert F('.0299') < (jb-dist(22, a))/3 < (jb-dist(22, b))/3 < F('.03')
    assert F('.0299')*F('.0248') > F('.0007')
    # If x<=0 in polygon 1, immediate joint kick. Check all four corners.
    for x in (F('-.005'), F(0)):
        for v in (F('.0255')+x/5, F('.0315')+F('.65')*x):
            w = v-F('1.425')*x
            assert F('.0235') < x+w*dist(15, b) <= x+w*dist(15, a) < F('.0353')
            assert F('.0191') < w*a**15 <= w*b**15 < F('.0305')
    # If 0<x<=sigma*v, the C trajectory and the free B trajectory bound
    # the common endpoint. Bound velocity via geometric mean and convexity.
    vl, vh = F('.0245'), F('.0334')
    assert F('.0315')/(1-F('.65')*F('.03')) < vh
    assert F('.0235') < vl*dist(22, b) and vh*jb < F('.0353')
    assert vl*vl*F('.9')*(1-F('2.85')*F('.03'))*a**22 > F('.0191')**2
    for t in (a**7, F(1)):
        assert (F('.9')*t+b**22/t)*vh/2 < F('.0305')


HEADER = ('domain', 'depth', 'left', 'right', 'low', 'high', 'result')


def certificate():
    gate_bounds()
    free_test()
    t = Times()
    leaves = []
    primary = propagate(t, sixth(Form(3*B)))
    assert primary and all(s[-1] and inside(s[0], s[2]) for s in primary)
    for j in range(5):
        counts, bad = cover(t, j, leaves)
        assert not bad and sum(F(n, 2**d) for (d, _), n in counts.items()) == 1
    counts, bad = starts(t, leaves)
    assert not bad and sum(F(n, 2**d) for (d, _), n in counts.items()) == 1
    return leaves


if __name__ == '__main__':
    start = process_time()
    leaves = certificate()
    write('cover.csv', HEADER, leaves)
    print(Counter((p[0], p[-1]) for p in leaves), len(leaves))
    print('CPU', process_time()-start)

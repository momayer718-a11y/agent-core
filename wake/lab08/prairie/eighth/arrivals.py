"""Independent one-day orders. Exact hits, survival probabilities and clipped means."""
from fractions import Fraction as Q
from math import comb

from census import table
from turnover import decimal


CAPS = tuple(2**i for i in range(1, 11))


def settings():
    for count in (1, 2):
        for r in (Q(1, 3), Q(2, 5), Q(4, 9), Q(7, 15), Q(1, 2)):
            if r < Q(1, 2):
                assert r*r < Q(2, 9) < (1-r)**2
            yield count, str(r), 1-(1-r)**count
    # At r = 1-1/sqrt(3), a pair misses with probability exactly 1/3.
    yield 2, 'critical', Q(2, 3)


def forward(q):
    # Counts of positive paths after t days. The denominator is b**t.
    a, b = q.numerator, q.denominator
    probs = [0, 1]
    result = {}
    for t in range(1, max(CAPS)+1):
        later = [0]*(t+2)
        for k in range(len(probs)-1, 0, -3):
            later[k+1] += a*probs[k]
            if k > 2:
                later[k-2] += (b-a)*probs[k]
        probs = later
        if t in CAPS:
            result[t] = Q(sum(probs), b**t)
    return result


def ballot(q, t):
    a, b = q.numerator, q.denominator
    numerator = sum(comb(t+1, j)*(t+1-3*j)*a**(t-j)*(b-a)**j
                    for j in range(t//3+1))
    return Q(numerator, (t+1)*b**t)


def shooting(q):
    # g_i and h_i multiplied by a**(i-1), starting with i=1.
    a, b = q.numerator, q.denominator
    c = (b-a)*a*a
    g, h = [0, 0, 1], [0, 0, 0]
    scale = 1
    for i in range(1, max(CAPS)+1):
        scale *= a
        g.append(b*g[-1]-c*g[-3])
        h.append(b*h[-1]-c*h[-3]+scale)
        if i in CAPS:
            yield i, Q(scale, g[-1]), Q(h[-1]-a*a*h[-3], g[-1]-a*a*g[-3])


def climb(q):
    # An independent decomposition at each first upward crossing.
    p = 1-q
    r1 = r2 = v1 = v2 = Q(0)
    crossed, boats = Q(1), Q(0)
    for i in range(1, max(CAPS)+1):
        z = 1-p*r2*r1
        r = q/z
        v = (q+p*(v2+r2*v1))/z
        boats += crossed*v
        crossed *= r
        if i in CAPS:
            extra = (v1+r1*v)/(1-r1*r)
            yield i, crossed, boats+crossed*extra
        r2, r1, v2, v1 = r1, r, v1, v


def brute(q, cap):
    # Enumerate all binary success/failure words up to the cap, using the
    # actual odd water levels. Used only at small horizons.
    a, b = q.numerator, q.denominator
    total = 0
    for word in range(1 << cap):
        x = 1
        for t in range(cap):
            if not x:
                break
            assert x <= 2*cap-1
            x = x+2 if word >> t & 1 else max(0, x-4)
        if x:
            total += a**word.bit_count()*(b-a)**(cap-word.bit_count())
    return Q(total, b**cap)


def arrivals():
    rows = []
    for count, r, q in settings():
        permanent = max(Q(0), 1-2*(1-q)/q)
        if count == 1:
            assert not permanent
        if count == 2 and r == '4/9':
            assert permanent == Q(3, 28)
        tail = forward(q)
        prev_hit = prev_tail = Q(1)
        prev_f = Q(0)
        for pair, other in zip(shooting(q), climb(q), strict=True):
            assert pair == other
            m, hit, f = pair
            assert permanent < hit < prev_hit and hit <= tail[m] <= prev_tail
            assert (hit == tail[m]) == (m == 2)
            assert tail[m] == ballot(q, m)
            if m <= 16:
                assert tail[m] == brute(q, m)
            assert f > prev_f
            prev_hit, prev_tail, prev_f = hit, tail[m], f
            rows.append((count, r, q, m, permanent, 0, decimal(hit), decimal(tail[m]),
                         decimal(f), str(hit) if m <= 8 else '', str(f) if m <= 8 else ''))
    assert len(rows) == 110
    return ('jobs,arc,q,M,infinite_survival,clipped_survival,hit_M_plus_1,'
            'alive_after_M,clipped_boats,hit_exact_small,boats_exact_small\n' + table(rows))


if __name__ == '__main__':
    print(arrivals(), end='')

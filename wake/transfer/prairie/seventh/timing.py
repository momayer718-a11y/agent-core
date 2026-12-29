"""Phase tests for blind replay. All categories decided by rational bounds."""
from fractions import Fraction as F
from itertools import product
from math import factorial, sqrt
from time import process_time

from opening import E0, K, RBOX, distance, formulas, isolate, write

D0 = F('.13'), F('.15')


def unobserved(e, y, d):
    gap, b, u, v = formulas(e, y, d)
    original = (1-K)*e+y
    return gap, u+F(3, 2)*K*(b-original), v


def signs():
    qs = isolate()
    for e, y, d, q, r in product(*RBOX, D0, qs, qs):
        gap, u, v = unobserved(e, y, d)
        slack = u*distance(15, q)-v*distance(18, r)-gap
        yield slack.deriv().lower()


def phase_bounds(phi):
    """r = exp(-(1-phi)*atanh(1/19)/4)."""
    t = F(1, 19)
    p = sum(t**j/j for j in range(1, 24, 2))
    rem = t**25/(25*(1-t*t))
    lo, hi = p*(1-phi)/4, (p+rem)*(1-phi)/4

    def series(x, degree):
        return sum((-x)**j/factorial(j) for j in range(degree+1))

    unit = 10**25
    low = F(int(series(hi, 11)*unit), unit)
    high = F(int(series(lo, 12)*unit)+1, unit)
    assert F('.9869') < low < high <= 1
    return low, high


def enclosure(phi, d):
    q, qq = isolate()
    l, h = phase_bounds(phi)
    out = []
    for r, jl, jr in [(l, distance(15, qq), distance(18, q)),
                       (h, distance(15, q), distance(18, qq))]:
        def val(e, y):
            g, u, v = unobserved(F(e), F(y), d)
            return u.value(r)*jl-v.value(r)*jr-g.value(r)

        b = val(0, 0)
        x = val(1, 0)-b
        y = val(0, 1)-b
        rad2 = E0*((x+F('.38')*y)**2/F('.6251')+y*y)
        if b*b > rad2:
            flag = 'all' if b > 0 else 'none'
        elif b*b < rad2:
            flag = 'mixed'
        else:
            raise ArithmeticError('tangent')
        out.append((flag, float(b)-sqrt(float(rad2)), float(b)+sqrt(float(rad2))))
    assert out[0][0] == out[1][0]
    return out[0][0], out[0][1], out[1][2]


def phases():
    for d, points in [(13, [0, 16302, 16303]),
                      (14, [0, 8315, 8316, 41383, 41384]),
                      (15, [0, 32918, 32919, 58742, 58743])]:
        for p in points:
            answer = enclosure(F(p, 100000), F(d, 100))
            yield d, p, *answer


if __name__ == '__main__':
    start = process_time()
    slopes = list(signs())
    assert min(slopes) > 0
    print('slope', len(slopes), float(min(slopes)))
    data = list(phases())
    for record in data:
        print(*record)
    write('timing.csv', ('d100', 'phi100000', 'within_two', 'min_slack', 'max_slack'),
          ((d, p, k, f'{a:.12f}', f'{b:.12f}') for d, p, k, a, b in data))
    print('CPU', process_time()-start)

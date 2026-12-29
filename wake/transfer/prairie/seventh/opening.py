"""Gap experiment. Laurent polynomials in r=exp(-lambda*h/16).
Run as a script to write checks.csv. All signs use exact rationals.
"""
from fractions import Fraction as F
from itertools import product
from math import comb
from time import process_time

from threshold import A, K, write

E0 = F('0.0001')
DD = (F('0.13'), F('0.168'))
SLOPE_D = (F('0.15'), DD[1])
QLO = F('0.9869')
RBOX = (F('-0.013'), F('0.013')), (F('-0.012'), F('0.012'))


def isolate():
    unit = 10**40
    lo, hi = int(QLO*unit), unit
    while hi-lo > 1:
        mid = (lo+hi)//2
        if F(mid, unit)**16 <= A:
            lo = mid
        else:
            hi = mid
    q, r = F(lo, unit), F(hi, unit)
    assert QLO < q and q**16 < A < r**16
    return q, r


def distance(m, q):
    return 16*(1-q**m)/(m*(1-A))


class Poly(dict):
    """Sparse Laurent series with finite support."""
    def __add__(self, b):
        out = Poly(self)
        for k, v in (b if isinstance(b, Poly) else {0: b}).items():
            out[k] = out.get(k, 0)+v
        return out

    __radd__ = __add__

    def __mul__(self, b):
        out = Poly()
        for j, u in self.items():
            for k, v in (b if isinstance(b, Poly) else {0: b}).items():
                out[j+k] = out.get(j+k, 0)+u*v
        return out

    __rmul__ = __mul__

    def __neg__(self):
        return self*(-1)

    def __sub__(self, b):
        return self+(-b)

    def __rsub__(self, b):
        return (-self)+b

    def deriv(self):
        return Poly({k-1: k*v for k, v in self.items() if k})

    def lower(self):
        # Multiply by a positive power of r, then Horner in u=1-r.
        # Nonnegative lower bound implies a sign, not the same magnitude.
        shift = max(0, -min(self))
        co = [F(0)]*(1+max(self)+shift)
        for k, v in self.items():
            for j in range(k+shift+1):
                co[j] += (-1)**j * comb(k+shift, j) * v
        bounds = []
        for j in range(32):
            l, h = j*(1-QLO)/32, (j+1)*(1-QLO)/32
            y = F(0)
            for c in reversed(co):
                y = c + y*(l if y > 0 else h)
            bounds.append(y)
        return min(bounds)

    def value(self, x):
        return sum(b*x**j for j, b in self.items())


def formulas(e, y, d):
    """Gap, field error at B, scaled left/right speeds after the next pulse."""
    w = 1+y-K*e
    p = w*A*Poly({-16: 1})

    def coast(m):
        return F(16, m)/(1-A)*Poly({0: 1, m: -1})

    left = e+w-1+(p-d/2)*coast(15)-p*coast(16)
    right = e+w-1+(p+d)*coast(18)-p*coast(16)
    v = (p-d/2)*Poly({15: 1})+F(3, 2)*(1-A-K*left)
    u = (p+d)*Poly({18: 1})
    return right-left, left, v, u


def checks():
    ql, qh = isolate()
    for e, y, d in product(*RBOX, DD):
        gap, left, v, u = formulas(e, y, d)
        for label, poly in (
                ('above_fold', left+F('.175')), ('below_zero', F('.2')-left),
                ('max_gap', F('.24')-gap), ('right_speed', u-F('.87')),
                ('overtake', v-u)):
            yield label, e, y, d, '', '', poly.lower()
    for e, y, d, il, ir in product(*RBOX, SLOPE_D, range(2), range(2)):
        gap, _, v, u = formulas(e, y, d)
        jl = distance(15, (ql, qh)[il])
        jr = distance(18, (ql, qh)[ir])
        slack = jl*v-jr*u-gap
        yield 'slope', e, y, d, il, ir, slack.deriv().lower()


def instant(e, y, d):
    """Slack polynomial in q for a shock immediately after a pulse."""
    w = 1+y-K*e
    u, v = w-d/2, w+d
    jl = F(16, 15)/(1-A)*Poly({0: 1, 15: -1})
    jr = F(16, 18)/(1-A)*Poly({0: 1, 18: -1})
    fx = 1-A-K*(e+u*jl-1)
    return (u*Poly({15: 1})+F(3, 2)*fx)*jl-v*Poly({18: 1})*jr+u*jl-v*jr


def interval(poly):
    ql, qh = isolate()
    pairs = [sorted((v*ql**i, v*qh**i)) for i, v in poly.items()]
    return tuple(map(sum, zip(*pairs)))


def support(d):
    """Strict sign of the minimum slack over the ellipse."""
    b = instant(F(0), F(0), d)
    u = instant(F(1), F(0), d)-b
    v = instant(F(0), F(1), d)-b
    z = u+F('.38')*v
    test = b*b-E0*(z*z*F(10000, 6251)+v*v)
    assert interval(b)[0] > 0
    l, r = interval(test)
    return 1 if l > 0 else -1 if r < 0 else 0


def limits():
    unit = 10**18
    lo, hi = 15*unit//100, 168*unit//1000
    assert support(F(lo, unit)) == 1 and support(F(hi, unit)) == -1
    while hi-lo > 1:
        m = (lo+hi)//2
        k = support(F(m, unit))
        assert k
        if k == 1:
            lo = m
        else:
            hi = m
    return lo, hi


def recovery():
    # Bounds for the center of mass norm during and after one separation.
    a1, a2 = F('.285'), F('.00772')
    c = F(19, 2400)
    assert a2*a2 > K*c*c
    r2 = A*F('.01')+(a1+F('1.9')*a2)*F('.24')
    assert r2 < F('.081')
    assert r2*F('.9')**10 < F('.029')
    assert r2*F('.9')**22 < F('.01')
    return r2


if __name__ == '__main__':
    start = process_time()
    data = list(checks())
    for name in sorted({r[0] for r in data}):
        print(name, float(min(r[-1] for r in data if r[0] == name)))
    assert all(r[-1] > 0 for r in data)
    print('threshold x 10^18', limits(), 'radius at n+2', float(recovery()))
    write('checks.csv', ('check', 'e', 'y', 'd', 'left_q', 'right_q', 'lower'),
          ((*r[:-1], f'{float(r[-1]):.12f}') for r in data))
    print('CPU', process_time()-start)

"""Construct continuous-domain proofs. Replaces bounds.csv when run directly."""
import csv
from fractions import Fraction as Q
from positive import X, Y, certify

H = Q(1, 4)
B = (58, 71, 72, -62, -63, -76)


def scaled(d, s, f, regime):
    # Each reported lobe has been multiplied by Z, common across d.
    k = s+2*f
    u, m = 1+H*k, 4+2*s-f
    w = k*u*m
    z = k*w*w
    if regime == 'locked':  # 3sd >= 1
        # z contains k but not s. Use an extra common multiplier 12s below.
        fast = (w*w-H*z)/2
        slow12 = 6*s*fast+z-3*H*s*z
        return 12*s*z, ((slow12, slow12), (12*s*fast, 12*s*fast))
    if regime == 'short':   # kd <= 1
        t = (d+H)*k*m
        y = t
        lag = (f-s)*(d+H)*k
        nf = d*z-(d+H)**2*k*k*w*(k*m)/2
    else:                   # kd >= 1 and 3sd <= 1
        assert regime == 'partial'
        t = u*m
        y = d*w
        lag = (1-3*s*d)*k*u/2
        nf = (w*w-H*z)/2
    pf = (k*k*(1-H*k)*t*t+4*k*s*t*lag+(4*s*s-2*k*s)*lag*lag)/2
    mid = k*((4-2*f+s)*lag*lag/4+(k*H*t-lag)**2)
    side = 3*k*s*(y+lag)**2/4
    ns, ps = nf/2+d*z/2-mid-side, pf/2-mid+side
    return 12*s*z, ((12*s*ns, 12*s*ps), (12*s*nf, 12*s*pf))


def interval(a, b, t=X):
    return a+(b-a)*t


def box(kind, rho):
    u, v = ((1-rho)/5, (1+rho)/5)
    if kind == 'SF':
        return interval(u, v), interval(3*u, 3*v, Y)
    if kind in ('S', 'F'):
        b = interval(u, v) * (2 if kind == 'F' else Q(2, 3))
        return b, b
    assert kind in ('SS', 'FF')
    mult = 3 if kind == 'FF' else 1
    s = mult*interval(u, v)
    return s, interval(s, mult*v, Y)


def two_strokes():
    for label, d, rho, neg, pos in [
        ('fixed', Q('.64'), Q('.10'), Q('.203'), Q('.209')),
        ('lower', Q('.44'), Q('.2416'), Q('.258035')*Q('.69')**2, Q('.258035')*Q('.69')**2)
    ]:
        for kind in ('S', 'F', 'SS', 'FF', 'SF'):
            s, f = box(kind, rho)
            regime = 'locked' if kind == 'FF' and label == 'fixed' else 'short'
            z, lobes = scaled(d, s, f, regime)
            if kind == 'SF':
                yield label, kind, 'fast', lobes[1][1]-pos*z
            else:
                for i, (n, p) in enumerate(lobes[:len(kind)]):
                    yield label, kind, str(i+1), neg*z-p


def b_boxes():
    for kind in ('S', 'F', 'SS'):
        yield kind, *box(kind, Q('.05')), ['short']*6
    # Rectangles in (s,k) may extend outside the physical triangle.
    s = interval(Q('.19'), Q('.21'))
    limits = [Q('1.33'), Q(100, 72), Q(100, 71), Q('1.47')]
    for i, (a, b) in enumerate(zip(limits, limits[1:])):
        k = interval(a, b, Y)
        yield 'SF'+str(i), s, (k-s)/2, [
            'short' if abs(d)*b <= 100 else 'partial' for d in B]
    s = interval(Q('.57'), Q(100, 174))
    for i, (a, b) in enumerate([(Q('1.71'), Q(100, 58)), (Q(100, 58), Q('1.89'))]):
        k = interval(a, b, Y)
        yield 'FF'+str(i), s, (k-s)/2, [['short', 'partial'][i]]+['locked']*5
    s = interval(Q(100, 174), Q('.63'))
    yield 'FF2', s, interval(s, Q('.63'), Y), ['locked']*6


def eight_cycles():
    for kind, s, f, regimes in b_boxes():
        rows = []
        for v, regime in zip(B, regimes):
            z, lobes = scaled(Q(abs(v), 100), s, f, regime)
            rows.append(lobes)
        for i in range(min(2, len(kind))):
            x = 0
            peaks = []
            for v, row in zip(B, rows):
                n, p = row[i]
                if v > 0:
                    x += p-n
                    peaks.append(x)
                else:
                    peaks.append(x+n)
                    x += n-p
            if kind.startswith('SF'):
                if i == 1:
                    yield 'B', kind, 'last8', peaks[-1]+7*x-Q('.30')*z
            else:
                for index, peak in enumerate(peaks, 1):
                    for j in ([0, 7] if x.c else [0]):
                        yield 'B', kind, f'{i+1}-{index}-{j+1}', Q('.30')*z-peak-j*x


def obstruction():
    # Point witnesses, comparison as a polynomial of d on each subinterval.
    rho = Q('.2417')
    a, b = (1-rho)/5, (1+rho)/5
    g = Q('.615')
    cut = 1/(3*a+2*g)
    turn = Q('.605')
    for i, (left, right, positive, negative, rp, rn, j) in enumerate([
        (H, cut, (a, 3*a), (3*a, g), 'short', 'short', 1),
        (cut, turn, (b, 3*b), (3*a, g), 'partial', 'partial', 1),
        (turn, Q('.75'), (b, 3*b), (Q(4, 9),)*2, 'partial', 'short', 0),
        (Q('.75'), Q(1), (b, 3*b), (Q(4, 9),)*2, 'partial', 'locked', 0)
    ]):
        d = interval(left, right)
        zp, p = scaled(d, *positive, rp)
        zn, n = scaled(d, *negative, rn)
        for member in range(2):
            yield 'upper', str(i+1), str(member+1), n[j][1]*zp-p[member][1]*zn


def evidence():
    for stage in (two_strokes, obstruction, eight_cycles):
        for label, case, test, poly in stage():
            try:
                yield [label, case, test, *certify(poly)]
            except AssertionError:
                print('unresolved', label, case, test)
                raise


if __name__ == '__main__':
    data = list(evidence())
    with open('bounds.csv', 'w', newline='') as fp:
        out = csv.writer(fp, lineterminator='\n')
        out.writerow(['proof', 'case', 'test', 'deg_x', 'deg_y', 'leaves', 'depth', 'least_scaled'])
        out.writerows(data)
    print(len(data), 'tests,', sum(r[5] for r in data), 'leaves')

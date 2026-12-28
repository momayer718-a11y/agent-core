"""Audit the continuous claims without the symbolic polynomial generator.

For each claim, sample the *scaled polynomial* at a unisolvent rational grid.
Use the lab integrals, solve for Bernstein coefficients, and split by the
binomial formula. All branches below are fixed on the stated physical sets.
"""
from fractions import Fraction as Q
from math import comb
from integral import H, integrate

N = 9
GRID = [Q(i, N) for i in range(N+1)]


def inverse():
    # Invert the evaluation matrix for degree N on GRID.
    mat = [[comb(N, i)*x**i*(1-x)**(N-i) for i in range(N+1)]
           + [Q(i == j) for i in range(N+1)] for j, x in enumerate(GRID)]
    for j in range(N+1):
        pivot = mat[j][j]
        mat[j] = [a/pivot for a in mat[j]]
        for i in range(N+1):
            if i != j:
                mat[i] = [a-mat[i][j]*b for a, b in zip(mat[i], mat[j])]
    return [r[N+1:] for r in mat]


def transpose(m):
    return list(zip(*m))


def multiply(a, b):
    cols = transpose(b)
    return [[sum(x*y for x, y in zip(row, col)) for col in cols] for row in a]


def check(values):
    v = inverse()
    left = [[Q(comb(i, j), 2**i) if j <= i else Q(0) for j in range(N+1)]
            for i in range(N+1)]
    right = [r[::-1] for r in left[::-1]]
    leaves = 0
    names = values[0][0].keys()
    assert all(z.keys() == names for row in values for z in row)
    for name in names:
        samples = [[z[name] for z in row] for row in values]
        initial = multiply(v, multiply(samples, transpose(v)))
        todo = [(initial, 0)]
        while todo:
            net, level = todo.pop()
            if min(map(min, net)) > 0:
                leaves += 1
            else:
                assert level < 30, name
                for m in (left, right):
                    todo.append((multiply(m, transpose(net)), level+1))
    return len(names), leaves


def scale(a, b):
    k = a+2*b
    return 12*a*k*(k*(1+k/4)*(4+2*a-b))**2


def checks(x, y):
    out = {}
    # Triangles parametrized in the opposite order to the generation code.
    def load(tag, rho):
        l, u = (1-rho)/5, (1+rho)/5
        if tag == 'SF':
            return l+x*(u-l), 3*(l+y*(u-l))
        if tag[0] == 'F':
            l, u = 3*l, 3*u
        b = l+x*(u-l)
        if len(tag) == 1:
            return 2*b/3, 2*b/3
        return l+y*(b-l), b

    for fixed in [True, False]:
        d = Q(16, 25) if fixed else Q(11, 25)
        line = Q(245700927, 2000000000)
        for tag in ('S', 'SS', 'F', 'FF', 'SF'):
            a, b = load(tag, Q(1, 10) if fixed else Q(151, 625))
            lock = fixed and tag == 'FF'
            assert 3*a*d >= 1 if lock else (a+2*b)*d <= 1
            areas = integrate(d, a, b, 'locked' if lock else 'short')
            for i, (_, p) in enumerate(areas[:len(tag)]):
                if tag == 'SF' and not i:
                    continue
                if tag == 'SF':
                    diff = p-(Q('.209') if fixed else line)
                else:
                    diff = (Q('.203') if fixed else line)-p
                out[fixed, tag, i] = scale(a, b)*diff

    # Check the whole d interval. Single F with f=2/3 after the second cut.
    lo, hi = Q(7583, 50000), Q(12417, 50000)
    edges = [H, 1/(3*lo+Q('1.23')), Q(121, 200), Q(3, 4), Q(1)]
    for j, (l, u) in enumerate(zip(edges, edges[1:])):
        d = l+x*(u-l)
        p = lo if j == 0 else hi
        mix = integrate(d, p, 3*p, 'partial' if j else 'short')
        if j < 2:
            ref = integrate(d, 3*lo, Q('.615'), 'partial' if j else 'short')[1][1]
        else:
            ref = (d+H)**2/4 if j == 2 else Q(1, 4)
        for i, (_, peak) in enumerate(mix):
            out['upper', j, i] = ref-peak

    def record(tag, a, b, modes):
        word = [58, 71, 72, -62, -63, -76]
        rows = [integrate(Q(abs(v), 100), a, b, m) for v, m in zip(word, modes)]
        for i in range(min(2, len(tag))):
            if tag.startswith('SF') and i == 0:
                continue
            shift = Q(0)
            for cycle in range(1, 9):
                for j, (v, row) in enumerate(zip(word, rows)):
                    n, p = row[i]
                    shift += p-n if v > 0 else n-p
                    peak = shift if v > 0 else shift+p
                    if tag.startswith('SF'):
                        if cycle == 8 and j == 5:
                            out[tag, i] = (peak-Q('.30'))*scale(a, b)
                    elif cycle in (1, 8):
                        out[tag, i, cycle, j] = (Q('.30')-peak)*scale(a, b)

    for tag in ('S', 'F', 'SS'):
        record(tag, *load(tag, Q('.05')), ['short']*6)
    edges = [Q('1.33'), Q(25, 18), Q(100, 71), Q('1.47')]
    for j, (l, u) in enumerate(zip(edges, edges[1:])):
        a = (19+2*x)/100
        b = (l+y*(u-l)-a)/2
        record('SF'+str(j), a, b, ['short']+['short']*(2-j)+['partial']*j+
               ['short', 'short', 'partial'])
    for j in range(3):
        cut = Q(50, 87)
        if j == 2:
            b = cut+(Q('.63')-cut)*x
            a = cut+(b-cut)*y
        else:
            a = Q('.57')+(cut-Q('.57'))*x
            k = (3*a+(3*cut-3*a)*y if j == 0 else 3*cut+(Q('1.89')-3*cut)*y)
            b = (k-a)/2
        record('FF'+str(j), a, b, [['short', 'partial', 'locked'][j]]+['locked']*5)
    return out


def audit():
    return check([[checks(x, y) for y in GRID] for x in GRID])


if __name__ == '__main__':
    print(audit())

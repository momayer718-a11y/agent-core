"""Compute branch polynomials before cancellation and DC currents."""
from fractions import Fraction as F
from trees import add, mul


def scale(k, p):
    return tuple(k*v for v in p)


def branch(a, b, k):
    # a to a node with k leaves of conductance b.
    # The node sees x + k*b*x/(x+b).
    x = (0, 1)
    w = (b, 1)
    u = add(mul(x, w), scale(k*b, x))
    return scale(a, u), add(scale(a, w), u)


def leaf_bank(conductances):
    p, q = (0,), (1,)
    for c, count in conductances:
        p, q = add(mul(p, (c, 1)), mul(q, (0, count*c))), mul(q, (c, 1))
    return p, q


def dc(L, g):
    load = g + (L-1)*F(L*g, L+g)
    a = (L+1)*load/(L+1+load)
    b = max(F(c*g, c+g) for c in (1, L*(L+1)))
    return a, b


def table():
    rows = ['L,n,identical,A1,B1,ratio,threshold,AL,BL,A2L,B2L']
    for L in range(2, 65):
        q = L*(L+1)
        r = q-1
        p, v = branch(L+1, L, L-1)
        h, w = leaf_bank([(1, r*L-1), (q, 1)])
        equal = mul(scale(r, p), w) == mul(h, v)
        a, b = dc(L, 1)
        row = [L, 1+r*L, int(equal), a, b, a/b, (a+b)/2,
               *dc(L, L), *dc(L, 2*L)]
        rows.append(','.join(map(str, row)))
    return '\n'.join(rows)+'\n'


if __name__ == '__main__':
    from pathlib import Path
    Path('weighted.csv').write_text(table())

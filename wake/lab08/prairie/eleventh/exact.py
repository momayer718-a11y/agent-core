"""Integer equations with several right-hand sides."""
from fractions import Fraction


def solve(A,B):
    n,d = len(A),len(B[0])
    z = [list(row)+list(rhs) for row,rhs in zip(A,B,strict=True)]
    assert all(len(row)==n+d for row in z)
    old = 1
    for k in range(n):
        if not z[k][k]:
            i = next(i for i in range(k+1,n) if z[i][k])
            z[k],z[i] = z[i],z[k]
        pivot = z[k][k]
        for i in range(k+1,n):
            for j in range(k+1,n+d):
                v = z[i][j]*pivot-z[k][j]*z[i][k]
                q,r = divmod(v,old)
                assert not r
                z[i][j] = q
            z[i][k] = 0
        old = pivot
    x = [[Fraction(0)]*d for _ in range(n)]
    for i in reversed(range(n)):
        for c in range(d):
            x[i][c] = (Fraction(z[i][n+c])-
                      sum(z[i][j]*x[j][c] for j in range(i+1,n) if z[i][j]))/z[i][i]
    for row,rhs in zip(A,B):
        for c,b in enumerate(rhs):
            assert sum(a*y[c] for a,y in zip(row,x) if a)==b
    return x


def ratio(x):
    return f'{x.numerator:_}/{x.denominator:_}'

"""A second route to the minimal horizon, by two forbidden start residues."""
from fractions import Fraction
from math import inf
from audit import read


def horizon(a,b):
    if a==b:
        return 'inf'
    a,b = sorted((a,b))
    # First denominator with a fraction in the closed interval.
    for q in range(2,min(a.denominator,b.denominator)+1):
        p = (a.numerator*q+a.denominator-1)//a.denominator
        if p*b.denominator<=q*b.numerator:
            break
    assert a<=Fraction(p,q)<=b
    s = next(i for i in range(1,q) if i*p%q==1)

    def length(residue,speed):
        if speed==0:
            return inf
        v = residue
        while v*speed<1:
            v += q
        assert v>q
        return v

    left = length(s,p-q*a)
    right = length(q-s,q*b-p)
    return max(min(left+q-s-1,right+q-1),min(left+q-1,right+s-1))


def audit_horizon():
    rows = read('returns.csv')
    for n,i,j,a,b,t in rows:
        assert str(horizon(Fraction(a),Fraction(b)))==t,(n,i,j,a,b,t)
    print('Two forbidden start residues:',len(rows),'return pairs')


if __name__=='__main__':
    audit_horizon()

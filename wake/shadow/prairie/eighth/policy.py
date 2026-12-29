"""State index is twice truth plus orientation. Values are unnormalized."""
from functools import cache
from math import gcd
from fractions import Fraction

def solve(p,c,q=0,mode='best',capture=None):
    kernel = [[(p if (i^j)&2 else 4-p)*(q if (i^j)&1 else 4-q)
               for j in range(4)] for i in range(4)]

    def branches(w):
        for y in range(2):
            yield tuple(sum(a*b for a,b in zip(w,col)) *
                        (1 if (j>>1)^(j&1)^y else 3)
                        for j,col in enumerate(zip(*kernel)))

    def tail(w,n):
        if not n or not sum(w):
            return 0,0
        loss = count = 0
        for v in branches(w):
            k = gcd(*v)
            a,b,_ = decision(tuple(x//k for x in v),n)
            loss += k*a
            count += k*b
        return loss,count

    @cache
    def decision(w,n):
        scale = 64**(n-1)
        total = sum(w)*scale
        risk = 8*min(sum(w[:2]),sum(w[2:]))*scale
        a,b = tail(w,n-1)
        skip = risk+a,b
        u,v = tail(w[:2]+(0,0),n-1)
        r,s = tail((0,0)+w[2:],n-1)
        read = c*total+u+r,total+v+s
        yes = dict(best=read[0]<skip[0],now=c*total<risk,
                   never=False,always=True)[mode]
        return (*(read if yes else skip),yes)

    loss,count = tail((1,1,1,1),8)
    first = decision((3,1,1,3),8)[2]
    if capture is not None:
        capture(decision,branches)
    decision.cache_clear()
    den = 4*64**8
    return Fraction(loss,den),Fraction(count,den),int(first)

def grid():
    yield 'p,c,mode,loss,reads,first'
    for p in range(3):
        for c in range(1,9):
            for mode in ('best','now','never','always'):
                a,b,d = solve(p,c,mode=mode)
                if mode == 'best':
                    low = a
                if a < low:
                    raise ValueError('baseline wins')
                yield f'{p},{c},{mode},{a},{b},{d}'

if __name__ == '__main__':
    print(*grid(),sep='\n')

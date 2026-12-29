"""Mechanical words seen at the two external doors after fixed returns."""
from fractions import Fraction
from functools import lru_cache
from itertools import product
from math import isqrt
import csv
import sys


def ports(n):
    return [j for j in range(1,n+1) if j!=n//2+1]


def arms(n,j0,j1,d):
    t = n//2+1
    assert j0!=t and j1!=t
    u,v = j0,n+1-j1
    return u-d*(u>t),v-d*(v>t)


def slope(n,j0,j1,d):
    u,v = arms(n,j0,j1,d)
    return Fraction(u,u+v)


@lru_cache(8192)
def language(r,d):
    # First phase zero. Slide d-bit windows through one period.
    p,q = r.numerator,r.denominator
    value = 0
    mask = (1<<d)-1
    terms = set()
    for i in range(q+d-1):
        value = ((value<<1) | (((i+1)*p)//q-(i*p)//q))&mask
        if i+1>=d:
            terms.add(value)
    return frozenset(terms)


@lru_cache(8192)
def minimum(a,b):
    if a==b:
        return 'inf'
    lo,hi = 0,a.denominator+b.denominator-1
    while hi>lo+1:
        m = (lo+hi)//2
        if language(a,m).isdisjoint(language(b,m)):
            hi = m
        else:
            lo = m
    return hi


def design(n):
    m = n//2
    if m==1:
        return 1,1
    b = isqrt(m)
    d = b if m<b*(b+1) else b+1
    u = d*b if m<d*(b+1)-1 else m
    v = u+d
    return u,n+1-v


def warm(n,j0,j1,d):
    # Number of transitions needed to enter the invariant phase interval.
    M = n+1-d
    u,v = arms(n,j0,j1,d)
    reduced = lambda j:j-d*int(j>n//2+1)
    worst = 0
    for a0,last in product(range(M),range(2)):
        a,y = a0,last
        seen = set()
        while not 0<=a+(1-y)*(u+v-M)<u+v:
            assert (a,y) not in seen
            seen.add((a,y))
            y,a = divmod(a+reduced(j1 if y else j0),M)
        worst = max(worst,len(seen))
    expected = (max(0,M-u-v)+min(u,v)-1)//min(u,v)
    assert worst==expected
    return worst


def records():
    large = [['n','j0','j1','line_rate','detached_rate','minimum']]
    summary = [['n','pairs','blind','best','j0','j1','best_distinct','best_single',
                'design_j0','design_j1','design_length','warm_line','warm_detached']]
    for n in range(3,64,2):
        wires = {}
        for i,j in product(ports(n),repeat=2):
            a,b = (slope(n,i,j,d) for d in (0,1))
            k = minimum(a,b)
            large.append([n,i,j,a,b,k])
            wires[i,j] = k
        shortest = min((t,i,j) for (i,j),t in wires.items() if t!='inf')
        different = min((t for (i,j),t in wires.items() if i!=j and t!='inf'),default='inf')
        single = min(t for (i,j),t in wires.items() if i==j)
        i,j = design(n)
        summary.append([n,len(wires),sum(t=='inf' for t in wires.values()),*shortest,
                        different,single,i,j,wires[i,j],warm(n,i,j,0),warm(n,i,j,1)])
    return large,summary


if __name__=='__main__':
    csv.writer(sys.stdout,lineterminator='\n').writerows(records()[int(sys.argv[1])])

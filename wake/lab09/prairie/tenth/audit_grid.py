"""Check an entire triangular sign table, independently of any common-path search."""
from bisect import bisect_left
from itertools import accumulate, cycle, islice
from math import isqrt
import csv
from pathlib import Path


def routes(r,M):
    # Independent reconstruction from the written parameters.
    h = (M-1)//(r*r)+1
    D = 4*r
    length = isqrt(h//D)
    if length**2*D<h:
        length += 1
    delta = (h-1)//length+1
    a,b = [],[]
    for i in range(2*D):
        if i<D:
            a.append(r*h)
            b.append(M-(r+1)*h)
        else:
            a.append(M//2+1)
            b.append(M//2-1+h+(delta+2*D-i-1)//D)
    return a,b


def scan(M,seq,T):
    # All cells (x,y) with x+y<T are determined by a word of length T.
    # Each cell asks whether a>=u and b>=v give the same answer.
    # Bucket v by u. Sweep the cut a and recover the feasible interval of b.
    n = M-1
    m = n//2
    left,right = seq
    def sums(l):
        return list(accumulate(islice(cycle(l),T),initial=0))
    p = sums(left)
    q = sums([M-j for j in right])
    w = sums([j-(j>M//2) for j in left])
    z = sums([M-j-(j<M//2) for j in right])
    high,low = [n]*(M+1),[0]*(M+1)
    for y in range(T):
        # Exclude regions where both inequalities always agree, even off the path.
        f,g = M-m+q[y],n-m+z[y]
        lo = min(bisect_left(p,f-M+1),bisect_left(w,g-n+1))
        hi = min(T-y,max(bisect_left(p,f),bisect_left(w,g)))
        for x in range(lo,hi):
            u = max(0,min(M,f-p[x]))
            v = g-w[x]
            low[u] = max(low[u],v)
            high[u] = min(high[u],v)
    for i in range(M-1,-1,-1):
        high[i] = min(high[i],high[i+1])
    lower = 0
    for a in range(M):
        lower = max(lower,low[a])
        if lower<high[a+1]:
            return a,lower
    return None


def witness(M,seq,a,b,length,exact):
    assert 0<=a<M and 0<=b<M-1
    j = M//2-1
    wire = list(map(cycle,seq))
    for i in range(length+int(exact)):
        y,a = divmod(a+j,M)
        z,b = divmod(b+j-(j>M//2),M-1)
        assert (y==z)==(i<length)
        j = next(wire[y])


def check(M,seq,record):
    longest = int(record['common_length'])
    exact = record['status']=='exact'
    witness(M,seq,int(record['line']),int(record['short']),longest,exact)
    pair = scan(M,seq,longest)
    assert pair is not None
    witness(M,seq,*pair,longest,exact)
    if exact:
        assert scan(M,seq,longest+1) is None


def audit():
    with Path(__file__).with_name('grid.csv').open() as f:
        data = list(csv.DictReader(f))
    assert len(data)==9
    for row in data:
        M = int(row['n'])+1
        check(M,routes(int(row['r']),M),row)
    print('Triangular sign checks:',len(data))


if __name__=='__main__':
    audit()

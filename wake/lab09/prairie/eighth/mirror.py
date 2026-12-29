"""Short-range circulation with no preferred side. Wall slots indexed by color edges."""
from collections import Counter
from functools import cache
from fractions import Fraction
from itertools import combinations, product
from math import comb, gcd
import csv
import sys


def bits(m):
    return list(product((0,1),repeat=m))


def complement(w):
    return tuple(1-v for v in w)


def renormalize(row):
    d = gcd(*row) or 1
    return tuple(v//d for v in row)


def rank(rows):
    basis = {}
    for row in rows:
        for j in range(len(row)):
            if row[j]:
                if j not in basis:
                    basis[j] = renormalize(row)
                    break
                b = basis[j]
                row = renormalize([b[j]*u-row[j]*v for u,v in zip(row,b)])
    return len(basis)


def constraints(r):
    ext = bits(2*r)
    columns = {w:j for j,w in enumerate(ext)}
    units = {w:tuple(int(w==z) for z in ext) for w in ext}
    rows = []
    for w in ext:
        rows.append([a+b for a,b in zip(units[w],units[w[::-1]])])
        rows.append([a-b for a,b in zip(units[w],units[complement(w)])])
    size = len(ext)
    initial = size-rank(rows)
    m = 2*r+1

    def weight(z):
        return columns[z[:r]+z[r+2:]], z[r+1]-z[r]

    def potential(v):
        p = [0]*size
        w = (0,)*m+v
        for i in range(m):
            j,sign = weight(w[i:i+m+1])
            p[j] += sign
        return p

    for z in bits(m+1):
        row = [a-b for a,b in zip(potential(z[:-1]),potential(z[1:]))]
        j,sign = weight(z)
        row[j] += sign
        rows.append(row)
    free = size-rank(rows)
    if r==3:
        f = [drive(w[:r]+(0,1)+w[r:])[r] for w in ext]
        assert any(f)
        assert all(sum(a*b for a,b in zip(row,f))==0 for row in rows)
    return [r,size,initial,free]


def dimensions():
    yield ['r','raw','after_symmetry','after_balance']
    for r in range(4):
        yield constraints(r)


def drive(w):
    # Position j here denotes the left slot of a pair, i.e. cell j+1.
    n = len(w)
    h = [0]*n
    z = w+w
    for j in range(n):
        amount = (z[j+1]-z[j])*(z[j+3]-z[j+2])*(w[j-1]-z[j+4])
        h[j] += amount
        h[(j+2)%n] -= amount
    return h


def kernel(n,k,on):
    table = {}
    for ones in combinations(range(n),k):
        x = sum(1<<i for i in ones)
        w = tuple((x>>i)&1 for i in range(n))
        h = drive(w) if on else [0]*n
        assert sum(h)==0 and max(map(abs,h))<=2
        row = []
        for j,delta in enumerate(h):
            i = (j+1)%n
            if w[j]!=w[i]:
                row.append((i,x^(1<<j)^(1<<i),4+delta))
            else:
                assert not delta
        row.append((-1,x,16*n-sum(t for _,_,t in row)))
        table[x] = row
    return table


@cache
def orbit(n,seq):
    start = next((j for j in seq if j>=0),0)
    return min(tuple((sign*(i-start))%n if i>=0 else -1 for i in seq) for sign in (-1,1))


def records(n,k,on):
    table = kernel(n,k,on)
    counts = [Counter() for _ in range(4)]
    for row in table.values():
        counts[0][()] += 1
        for i,y,a in row:
            counts[1][i,] += a
            for j,z,b in table[y]:
                counts[2][i,j] += a*b
                for l,_,c in table[z]:
                    counts[3][i,j,l] += a*b*c
    for t,raw in enumerate(counts):
        norm = comb(n,k)*(16*n)**t
        assert sum(raw.values())==norm
        collapsed = Counter()
        for s,v in raw.items():
            assert raw[orbit(n,s)] == v
            collapsed[orbit(n,s)] += v
        yield collapsed


def census():
    summary = [['n','k','drive','ticks','histories','different','accuracy','best_word','excess_mass']]
    triples = [['n','k','drive','word','mass_k','mass_complement','denominator']]
    for n in range(8,15,2):
        for k in range(2,n//2,2):
            for on in (0,1):
                for t,(a,b) in enumerate(zip(records(n,k,on),records(n,n-k,on))):
                    norm = comb(n,k)*(16*n)**t
                    assert a.keys()==b.keys()
                    diff = {s:a[s]-b[s] for s in sorted(a) if a[s]!=b[s]}
                    total = sum(abs(v) for v in diff.values())
                    show = lambda s:' '.join(map(str,s))
                    best = max(diff,key=diff.get) if diff else ()
                    accuracy = Fraction(1,2)+Fraction(total,4*norm)
                    summary.append([n,k,on,t,len(a),len(diff),str(accuracy),show(best),
                                    str(Fraction(diff.get(best,0),norm))])
                    if t==3:
                        triples.extend([n,k,on,show(s),a[s],b[s],norm] for s in sorted(a))
    return summary, triples


if __name__=='__main__':
    writer = csv.writer(sys.stdout,lineterminator='\n')
    j = int(sys.argv[1])
    writer.writerows(dimensions() if j==0 else census()[j-1])

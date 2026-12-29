"""Independent finite-ring rank bounds and centered three-symbol counts."""
from collections import Counter
from fractions import Fraction
from itertools import combinations, product
from math import comb
from audit import read


def rank_bound(r):
    # Eliminate symmetries before testing balance on length 4r+3 cycles.
    labels, forms = {}, {}
    for word in map(''.join,product('01',repeat=2*r)):
        if word in labels:
            continue
        other = word.translate(str.maketrans('01','10'))
        if word[::-1] in (word,other):
            labels[word] = labels[other] = (0,0)
        else:
            col = len(forms)
            forms[word] = col
            labels[word] = labels[other] = (col,1)
            labels[word[::-1]] = labels[other[::-1]] = (col,-1)
    columns = len(forms)
    span = {}
    if columns:
        n = 4*r+3
        for ring in map(''.join,product('01',repeat=n)):
            z = ring+ring
            if any(z[j:j+n] < ring for j in range(1,n)):
                continue
            row = [0]*columns
            for i in range(n):
                key = z[i:i+r]+z[i+r+2:i+2*r+2]
                j,s = labels[key]
                row[j] += s*(int(z[i+r+1])-int(z[i+r]))
            # Nonzero minors modulo a prime certify lower bounds on rational rank.
            for j in range(columns):
                if row[j]%101:
                    if j not in span:
                        span[j] = [v*pow(row[j],-1,101)%101 for v in row]
                        break
                    row = [(v-row[j]*b)%101 for v,b in zip(row,span[j])]
    return [r,4**r,columns,columns-len(span)]


def rates(w, on):
    z = w*3
    n = len(w)
    vals = []
    for i in range(n,2*n):
        s = z[i]-z[i-1]
        a = (z[i+2]-z[i+1])*(z[i-2]-z[i+3])
        b = (z[i-2]-z[i-3])*(z[i-4]-z[i+1])
        vals.append(4*s*s+on*s*(a-b))
    return vals+[16*n-sum(vals)]


def change(w,i):
    if i<0:
        return w
    v = list(w)
    v[i-1],v[i] = v[i],v[i-1]
    return tuple(v)


def centered(n,k,on):
    words = {tuple(int(i in ones) for i in range(n)) for ones in combinations(range(n),k)}
    table = {w:rates(w,on) for w in words}
    counts = Counter()
    for w,row in table.items():
        opposite = rates(tuple(1-v for v in w),on)
        assert rates(w[::-1],on)==[row[0]]+row[1:n][::-1]+[row[-1]]
        assert sum(opposite)==16*n
        for j in range(-1,n):
            if not row[j]:
                continue
            after = table[change(w,j)]
            assert after[j]==opposite[j]
            for i in (-1,0):
                if i==-1 and j>0 or not opposite[i]:
                    continue
                mult = opposite[i]*row[j]
                for l in range(-1,n):
                    if (i==j==-1 and l>0) or not after[l]:
                        continue
                    seq = (i,j,l)
                    flipped = tuple((-v)%n if v!=-1 else -1 for v in seq)
                    counts[min(seq,flipped)] += mult*after[l]*(1 if i==j==l==-1 else n)
    assert sum(counts.values()) == comb(n,k)*(16*n)**3
    return counts


def audit_mirror():
    dims = [rank_bound(r) for r in range(4)]
    assert dims == [list(map(int,row)) for row in read('dimension.csv')[1:]]
    assert [row[-1] for row in dims] == [0,0,0,1]
    rows = []
    for n in (8,10,12,14):
        for k in range(2,n//2,2):
            den = comb(n,k)*(16*n)**3
            for on in (0,1):
                a,b = (centered(n,s,on) for s in (k,n-k))
                assert a.keys()==b.keys()
                for word in sorted(a):
                    rev = word[::-1]
                    first = next((v for v in rev if v>=0),0)
                    key = min(tuple((v-first)*sign%n if v>=0 else -1 for v in rev) for sign in (1,-1))
                    assert b[key]==a[word]
                    rows.append([str(n),str(k),str(on),' '.join(map(str,word)),
                                 str(a[word]),str(b[word]),str(den)])
                if k==2 or not on:
                    assert a==b
                else:
                    excess = 256*n*(comb(n-7,k-3)-comb(n-7,k-4))
                    assert a[-1,0,4]-b[-1,0,4] == excess > 0
                correct = Fraction(sum(max(a[w],b[w]) for w in a),2*den)
                assert any(row[:4]==list(map(str,(n,k,on,3))) and row[6]==str(correct)
                           for row in read('mirror.csv')[1:])
    assert rows==read('triples.csv')[1:]
    print('Finite cycle bounds, incoming/outgoing paths and reflections:',len(rows),'orbits')


if __name__=='__main__':
    audit_mirror()

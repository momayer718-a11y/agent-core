"""Find cycles in the full shutter dynamics without the counter model."""
from fractions import Fraction
from itertools import product
from audit import read


def transitions(n,detached):
    mid = n//2
    table = {}
    for start in range(n):
        if start==mid:
            continue
        outputs = []
        for initial in range(1<<n):
            v = start
            x = initial
            while 0<=v<n:
                arrow = (x>>v)&1
                x ^= 1<<v
                v += 2*arrow-1
                if detached and v==mid:
                    v += 2*arrow-1
            outputs.append((x<<1)+int(v==n))
        table[start+1] = outputs
    return table


def cycle_words(edges):
    marks = bytearray(2*len(edges[0]))
    periods = set()
    for start in range(len(marks)):
        if marks[start]:
            continue
        path = []
        z = start
        while not marks[z]:
            marks[z] = 1
            path.append(z)
            z = edges[z%2][z//2]
        if marks[z]==1:
            word = tuple(i%2 for i in path[path.index(z):])
            for k in range(1,len(word)+1):
                if len(word)%k==0 and word[:k]*(len(word)//k)==word:
                    word = word[:k]
                    break
            periods.add(min(word[i:]+word[:i] for i in range(len(word))))
        for w in path:
            marks[w] = 2
    assert len(periods)==1
    return periods.pop()


def distinguish(a,b):
    largest = 0
    for i,j in product(range(len(a)),range(len(b))):
        t = 0
        while a[(i+t)%len(a)]==b[(j+t)%len(b)]:
            t += 1
            if t==len(a)*len(b):
                return 'inf'
        largest = max(largest,t)
    return str(largest+1)


def audit_returns():
    rows = read('returns.csv')
    small = {(int(n),int(i),int(j)):(a,b,t) for n,i,j,a,b,t in rows if int(n)<=13}
    checked = 0
    for n in range(3,14,2):
        lines = [transitions(n,d) for d in (0,1)]
        for i,j in product(lines[0],repeat=2):
            a,b = [cycle_words((world[i],world[j])) for world in lines]
            record = str(Fraction(sum(a),len(a))),str(Fraction(sum(b),len(b))),distinguish(a,b)
            assert record==small[n,i,j],(n,i,j)
            checked += 1
    assert checked==len(small)
    print('All shutters and last-door states, cyclic comparison:',checked)


def audit_bounds():
    # Check the blind criterion, phase discrepancy and bracket for the construction.
    for sn,si,sj,sa,sb,st in read('returns.csv'):
        n,i,j = map(int,(sn,si,sj))
        u,v = i,n+1-j
        m = n//2
        blind = max(u,v)<=m or (min(u,v)>m+1 and u==v)
        assert (st=='inf')==blind
        diff = abs(Fraction(sa)-Fraction(sb))
        assert diff<=Fraction(1,2*n)
        if not blind:
            assert ((int(st)+1)**2//4)*diff>=1
    for row in read('loops.csv'):
        n,all_pairs,blind,best = map(int,row[:4])
        m = n//2
        assert all_pairs==4*m*m and blind==m*m+m
        i,j,size,warm1,warm2 = map(int,row[8:])
        assert (best+1)**2>=8*n and (size<=10 or (size-10)**2<=8*n)
        assert max(warm1,warm2)<=1
        if n>3:
            u,v = i,n+1-j
            p = -(-u//(v-u))
            assert Fraction(u,u+v)<=Fraction(p,2*p+1)
            assert Fraction(u,u+v-1)>=Fraction(p+1,2*p+3)
            assert size<=4*p+3
            assert i<=m and j<=m
    print('Return-wire bounds and constructions passed')


if __name__=='__main__':
    audit_returns()
    audit_bounds()

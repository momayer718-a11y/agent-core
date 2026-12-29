"""Independent enumerator. Discover by depth first, following 1 branches first."""
from collections import Counter
from functools import cache
from math import factorial
from pathlib import Path
import csv


def read(name):
    with Path(__file__).with_name(name).open() as f:
        return list(csv.reader(f))[1:]


def nets(n):
    # Rows are filled in the order that unresolved pointers are encountered.
    g = [[-1,-1] for _ in range(n)]
    def visit(stack,seen):
        if not stack:
            if seen==n:
                yield tuple(map(tuple,g))
            return
        i,t = stack[-1]
        rest = stack[:-1]
        options = [*range(seen),n,n+1]
        if seen<n:
            options.append(seen)
        for v in options:
            if v==i or (t==0 and v==g[i][1]):
                continue
            g[i][t] = v
            if v<n and v==seen:
                yield from visit(rest+[(v,0),(v,1)],seen+1)
            else:
                yield from visit(rest,seen)
    yield from visit([(0,0),(0,1)],1)


def code(g):
    n = len(g)
    alphabet = '0123456789'[:n]+'LR'
    order = [0]
    for v in order:
        for u in g[v]:
            if u<n and u not in order:
                order.append(u)
    assert len(order)==n
    return ''.join(alphabet[order.index(u) if u<n else u] for v in order for u in g[v])


def classification(g):
    n = len(g)
    reach = [{i,*row} for i,row in enumerate(g)]
    for i in range(n):
        for s in reach:
            if i in s:
                s.update(reach[i])
    if len(reach[0])!=n+2:
        return 'missing'
    if any(max(s)<n for s in reach):
        return 'trap'
    return 'legal'


@cache
def columns(n):
    return [[sum(1<<x for x in range(1<<n) if (x>>i)&1==v)
             for v in (0,1)] for i in range(n)]


def truth(g,s):
    n = len(g)
    masks = columns(n)
    stack = [(s,0,(1<<(1<<n))-1)]
    answers = 0
    while stack:
        i,flips,worlds = stack.pop()
        if i==n+1:
            answers |= worlds
        elif i!=n:
            for v in (0,1):
                section = worlds & masks[i][v^((flips>>i)&1)]
                if section:
                    stack.append((g[i][v],flips^(1<<i),section))
    return answers


def bead(g,x,s,locked=False):
    # Use explicit per-room lists of visit counts to obtain final positions.
    seen = [0]*len(g)
    v = s
    while v<len(g):
        if locked and seen[v]:
            return -1,None,None
        port = (((x>>v)&1)+seen[v])%2
        seen[v] += 1
        v = g[v][port]
    final = sum(((((x>>i)&1)+a)%2)<<i for i,a in enumerate(seen))
    return v-len(g),final,sum(seen)


def decode(s):
    n = len(s)//2
    alphabet = '0123456789'[:n]+'LR'
    return [tuple(alphabet.index(v) for v in s[i:i+2]) for i in range(0,len(s),2)]


def count_only(n,f):
    return all(len({f[x] for x in range(1<<n) if x.bit_count()==k})==1 for k in range(n+1))


def check_winner(g):
    n = len(g)
    xx = range(1<<n)
    answers = [[bead(g,x,i)[0] for x in xx] for i in range(n)]
    final = [bead(g,x,0)[1] for x in xx]
    restored = sum(x==y for x,y in enumerate(final))
    fixed = [bead(g,x,0,True)[0] for x in xx]
    repeated = sum(answers[0][x]==answers[0][z] for x,z in enumerate(final))
    isline = all(i in g[v] for i,row in enumerate(g) for v in row if v<n)
    return list(map(str,[n,code(g),int(isline),repeated,
                         int(count_only(n,list(map(int.bit_count,final)))),restored,
                         sum(count_only(n,row) for row in answers),
                         sum(a==b for a,b in zip(fixed,answers[0])),fixed.count(-1),
                         ' '.join(''.join(map(str,v)) for v in answers),
                         ' '.join(map(str,final)),' '.join(str(bead(g,x,0)[2]) for x in xx)]))


def audit_small():
    winners = []
    for n in (2,3,4,5):
        hist = Counter()
        kinds = Counter()
        seen,allports = Counter(),Counter()
        symmetric = {}
        for flags in range(1<<(n+1)):
            sig = sum(((flags>>x.bit_count())&1)<<x for x in range(1<<n))
            symmetric[sig] = flags
        mask = (1<<(1<<n))-1
        cuts = {(k,d):sum((int(x.bit_count()>=k)^d)<<x for x in range(1<<n))
                for k in range(1,n+1) for d in (0,1)}
        table = {s:key for key,s in cuts.items()}
        desired = cuts[n//2+1,0]
        for g in nets(n):
            kind = classification(g)
            kinds[kind] += 1
            if kind!='legal':
                continue
            f = truth(g,0)
            hist[(mask^desired^f).bit_count()] += 1
            if f in symmetric:
                assert f in table
                seen[table[f]] += 1
                if all(truth(g,s) in symmetric for s in range(1,n)):
                    allports[table[f]] += 1
            if n%2 and f==desired:
                winners.append(code(g))
        a,b,c = [kinds[x] for x in ('missing','trap','legal')]
        if n%2:
            total = (n*(n+1))**n
            d = factorial(n-1)
            ok = hist[1<<n]
            row = [n,total,total-(a+b+c)*d,a*d,b*d,c*d,ok*d,d,c,ok]
            assert list(map(str,row)) in read('census.csv')
            assert [int(r[2]) for r in read('score.csv') if int(r[0])==n]==[hist[i] for i in range(1+(1<<n))]
        for k,d in cuts:
            row = [n,k,d,c,seen[k,d],allports[k,d],0]
            assert list(map(str,row)) in read('thresholds.csv')
    assert sorted(winners)==sorted(row[1] for row in read('winners.csv'))
    for row in read('winners.csv'):
        assert check_winner(decode(row[1]))==row
    print('Depth-first wiring, closure, simultaneous truth tables and detailed winners passed')


def audit_built():
    for row in read('constructed.csv'):
        n,k,rev,d = map(int,row[:4])
        g = decode(row[4])
        assert not any(0 in a for a in g) if d else any(0 in a for a in g)
        xx = range(1<<n)
        cols = [[bead(g,x,i)[0] for x in xx] for i in range(n)]
        assert all(v==(int(x.bit_count()>=k)^rev) for x,v in enumerate(cols[0]))
        assert sum(count_only(n,col) for col in cols)==int(row[7])
        if 2*k==n+1:
            assert int(row[8])==1<<n
            for x in xx:
                y,z,t = bead(g,x,0)
                assert cols[0][z]!=y
    print('120 constructions and all entrance responses passed')


if __name__=='__main__':
    audit_small()
    audit_built()

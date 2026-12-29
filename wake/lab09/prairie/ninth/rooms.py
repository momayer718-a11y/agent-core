"""Rooted networks of two-way toggle switches with two external doors."""
from collections import Counter
import csv
from math import factorial
import sys


def rooted(n):
    # Name new rooms in order of first discovery scanning pairs in queue order.
    def extend(rows,known,doors):
        i = len(rows)
        if i==n:
            yield rows,doors
        elif i<known:
            for a in (*range(known+(known<n)), n,n+1):
                if a==i:
                    continue
                k = known+(a==known and known<n)
                for b in (*range(k+(k<n)),n,n+1):
                    if b==i or a==b:
                        continue
                    mask = doors | (1 if n in (a,b) else 0) | (2 if n+1 in (a,b) else 0)
                    yield from extend(rows+((a,b),),k+(b==k and k<n),mask)
    yield from extend((),1,0)


def drains(g):
    n = len(g)
    ok = (1<<n)|(1<<(n+1))
    while True:
        old = ok
        for i,(a,b) in enumerate(g):
            if (ok>>a | ok>>b)&1:
                ok |= 1<<i
        if ok==old:
            return ok==(1<<(n+2))-1


def run(g,x,i=0):
    n = len(g)
    steps = 0
    while i<n:
        j = g[i][x>>i&1]
        x ^= 1<<i
        i = j
        steps += 1
    return i-n,x,steps


def fixed(g,x,i=0):
    n = len(g)
    seen = 0
    while i<n:
        if seen>>i&1:
            return -1
        seen |= 1<<i
        i = g[i][x>>i&1]
    return i-n


def encode(g):
    n = len(g)
    code = '0123456789'[:n]+'LR'
    return ''.join(code[i] for row in g for i in row)


def decode(s):
    n = len(s)//2
    code = '0123456789'[:n]+'LR'
    return tuple((code.index(a),code.index(b)) for a,b in zip(s[::2],s[1::2]))


def line(n):
    # Canonical breadth-first order, center first.
    m = n//2
    order = [m]+[i for d in range(1,m+1) for i in (m-d,m+d)]
    return tuple((order.index(i-1) if i else n,order.index(i+1) if i+1<n else n+1)
                 for i in order)


def symmetric(outputs):
    values = {}
    for x,y in enumerate(outputs):
        if values.setdefault(x.bit_count(),y)!=y:
            return False
    return True


def details(g):
    n = len(g)
    states = range(1<<n)
    yes = [int(2*x.bit_count()>n) for x in states]
    end = [run(g,x) for x in states]
    truth = [[run(g,x,i)[0] for x in states] for i in range(n)]
    assert truth[0]==yes
    frozen = [fixed(g,x) for x in states]
    repeat = [run(g,y)[0] for _,y,_ in end]
    return [n,encode(g),int(g==line(n)),sum(a==b for a,b in zip(yes,repeat)),
            int(symmetric([y.bit_count() for _,y,_ in end])),
            sum(x==end[x][1] for x in states),sum(map(symmetric,truth)),
            sum(a==b for a,b in zip(yes,frozen)),frozen.count(-1),
            ' '.join(''.join(map(str,row)) for row in truth),
            ' '.join(str(y) for _,y,_ in end),' '.join(str(t) for _,_,t in end)]


def census():
    totals = [['n','labelled','unreached','missing_door','trap','legal','winners',
               'orbit_size','legal_orbits','winning_orbits']]
    found = [['n','network','line','repeat_same','count_only_after','restored',
              'count_only_ports','fixed_correct','fixed_loop','answers_by_port','after','visits']]
    hist = [['n','correct','orbits']]
    for n in (3,5):
        states = range(1<<n)
        wanted = [int(x.bit_count()*2>n) for x in states]
        counts = Counter()
        missing = trap = 0
        accepted = []
        for g,doors in rooted(n):
            if doors!=3:
                missing += 1
                continue
            if not drains(g):
                trap += 1
                continue
            score = sum(run(g,x)[0]==wanted[x] for x in states)
            counts[score] += 1
            if score==len(states):
                accepted.append(details(g))
        mult = factorial(n-1)
        total = (n*(n+1))**n
        legal = sum(counts.values())
        totals.append([n,total,total-mult*(missing+trap+legal),mult*missing,mult*trap,
                       mult*legal,mult*len(accepted),mult,legal,len(accepted)])
        found.extend(sorted(accepted))
        hist.extend([n,s,counts[s]] for s in range(len(states)+1))
    return totals,found,hist


if __name__=='__main__':
    csv.writer(sys.stdout,lineterminator='\n').writerows(census()[int(sys.argv[1])])

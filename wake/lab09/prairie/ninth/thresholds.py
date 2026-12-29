"""Truth tables and predicted wiring families."""
from collections import Counter
from itertools import product
from math import factorial
import csv
import sys

from rooms import rooted, drains, run, encode, symmetric


def canonical(g,start=0):
    order = [start]
    n = len(g)
    for i in order:
        for v in g[i]:
            if v<n and v not in order:
                order.append(v)
    assert len(order)==n
    return tuple(tuple(order.index(v) if v<n else v for v in g[i]) for i in order)


def reverse(g):
    n = len(g)
    return tuple(tuple(v if v<n else 2*n+1-v for v in row) for row in g)


def make(n,k,detached=False):
    q = n+1-k
    assert 1<=k<=n and (not detached or 1<k<n)
    order = list(range(n))
    s = q-1
    if detached:
        order.remove(s)
    path = [n]+order+[n+1]
    g = [None]*n
    for i,v in enumerate(order):
        g[v] = path[i],path[i+2]
    if detached:
        g[s] = s-1,s+1
    return canonical(g,s)


def extreme(n,k):
    assert k==1 or k==n
    for other in product(*(list(range(i))+[n+1] for i in range(n))):
        g = tuple((i+1,other[i]) for i in range(n))
        if k==n:
            g = reverse(tuple(row[::-1] for row in g))
        yield canonical(g)


def family(n,k):
    if k in (1,n):
        yield from extreme(n,k)
    else:
        for detached in (False,True):
            yield make(n,k,detached)


def signatures(g):
    n = len(g)
    return [[run(g,x,i)[0] for x in range(1<<n)] for i in range(n)]


def small():
    yield ['n','k','reverse','legal','symmetric_root','symmetric_everywhere','other_symmetric_root']
    for n in range(2,6):
        states = range(1<<n)
        thresholds = {tuple(int(x.bit_count()>=k)^rev for x in states):(k,rev)
                      for k in range(1,n+1) for rev in (0,1)}
        legal = 0
        found = {key:set() for key in thresholds.values()}
        every = Counter()
        others = []
        for g,doors in rooted(n):
            if doors!=3 or not drains(g):
                continue
            legal += 1
            truth = tuple(run(g,x)[0] for x in states)
            if not symmetric(truth):
                continue
            if truth not in thresholds:
                others.append(encode(g))
                continue
            key = thresholds[truth]
            found[key].add(encode(g))
            every[key] += int(all(map(symmetric,signatures(g))))
        for (k,rev),actual in found.items():
            predicted = {encode(reverse(g) if rev else g) for g in family(n,k)}
            assert actual==predicted,(n,k,rev,sorted(actual^predicted)[:1])
            assert len(actual)==(factorial(n) if k in (1,n) else 2)
            assert every[k,rev]==1
            yield [n,k,rev,legal,len(actual),every[k,rev],len(others)]
        assert not others,others[:1]


def constructed():
    yield ['n','k','reverse','detached','network','initial_states','correct',
           'symmetric_ports','alternating_8']
    for n in range(6,11):
        for k,rev,d in product(range(2,n),(0,1),(0,1)):
            g = make(n,k,d)
            if rev:
                g = reverse(g)
            ports = signatures(g)
            correct = sum(y==(int(x.bit_count()>=k)^rev) for x,y in enumerate(ports[0]))
            all_ports = sum(map(symmetric,ports))
            alt = ''
            if 2*k==n+1:
                alt = 0
                for x in range(1<<n):
                    z = x
                    seq = []
                    for _ in range(8):
                        y,z,_ = run(g,z)
                        seq.append(y)
                    alt += all(a!=b for a,b in zip(seq,seq[1:]))
            assert correct==1<<n and all_ports==(1 if d else n) and alt in ('',1<<n)
            yield [n,k,rev,d,encode(g),1<<n,correct,all_ports,alt]


if __name__=='__main__':
    csv.writer(sys.stdout,lineterminator='\n').writerows((small,constructed)[int(sys.argv[1])]())

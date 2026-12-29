"""Stationary laws for rows with multiple fully active classes."""
import csv
from fractions import Fraction
from itertools import combinations
from rings import classify


def weights(group, edges, rule):
    incoming = {x:0 for x in group}
    for x in group:
        for y in edges[x]:
            incoming[y] += 1
    if all(incoming[x] == len(edges[x]) for x in group):
        w = dict.fromkeys(group,1)
    else:
        # Ratio of expansion rates of one-runs and zero-runs.
        up = sum((rule >> k) & 1 for k in (1,4))
        down = sum(1-((rule >> k) & 1) for k in (3,6))
        top = max(x.bit_count() for x in group)
        w = {x:up**x.bit_count() * down**(top-x.bit_count()) for x in group}
    assert min(w.values()) > 0
    residual = {x:len(edges[x])*w[x] for x in group}
    for x in group:
        for y in edges[x]:
            residual[y] -= w[x]
    assert not any(residual.values())
    return w


def profile(n, w):
    # Ordered edge i,i+1. Values listed as 00,01,10,11.
    total = sum(w.values())
    hist = [[0]*4 for _ in range(n)]
    for x, weight in w.items():
        for i in range(n):
            hist[i][2*((x>>i)&1)+((x>>((i+1)%n))&1)] += weight
    return tuple(tuple(Fraction(z,total) for z in h) for h in hist)


def fair(prof):
    return all(2*(h[2]+h[3]) == 1 for h in prof)


def multi(table):
    for row in table[1:]:
        if len(row[4].split()) > 1:
            n,r = map(int,row[:2])
            _,_,a,e = classify(n,r,3)
            yield n,r,sorted(a,key=min),e


def tables(table):
    laws = [['n','rule','minimum','size','uniform','fair','ordered_pairs_by_position']]
    pairs = [['n','rule','min_a','min_b','registered','supplemented']]
    for n,r,groups,e in multi(table):
        profiles = {}
        for g in groups:
            w = weights(g,e,r)
            p = profiles[min(g)] = profile(n,w)
            laws.append([n,r,min(g),len(g),int(len(set(w.values())) == 1),
                         int(fair(p)), ' '.join(':'.join(map(str,h)) for h in p)])
        for a,b in combinations(groups,2):
            i,j = min(a),min(b)
            p,q = profiles[i], profiles[j]
            result = ('strong' if p == q else 'weak') if fair(p) and fair(q) else 'fail'
            primary = 'pending' if max(map(len,groups)) > 256 else result
            pairs.append([n,r,i,j,primary,result])
    return laws, pairs


if __name__ == '__main__':
    import sys
    with open('second.csv') as f:
        data = tables(list(csv.reader(f)))
    csv.writer(sys.stdout,lineterminator='\n').writerows(data[int(sys.argv[1])])

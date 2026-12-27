"""Hold fixed every type formed by <=3 edges. Exhaust the remaining labelled assignments."""
from collections import Counter
from itertools import permutations
import sys

from . import moments as m, graphs as g, oracle as o, readout as rr, world as w, verify
from .surface import dump,require


def candidates(b):
    old=g.source(b)[2]
    start=g.canonical(old)
    census=m.counts(old)
    choices={}
    for z in g.same_degrees(g.degree(old)):
        if g.triangles(z)!=g.triangles(old):
            continue
        key=g.canonical(z)
        if key==start or m.counts(key)!=census:
            continue
        choices.setdefault(key,z)
    for z in choices.values():
        require(g.degree(z)==g.degree(old) and m.counts(z)==census and
                not verify.iso(set(map(frozenset,z)),set(map(frozenset,old))),'invalid control')
    return [choices[k] for k in sorted(choices)]


def power(hist,j):
    return sum(count*level**j for level,count in hist.items())


def instal(code,d):
    auto=m.COUNT//o.space()['classes'][code]
    return {int(val):n*auto for val,(n,mask) in d.items()}


def distance(left,right):
    if left==right:
        return 0
    for j in range(1,1+max(max(left),max(right))):
        if power(left,j)!=power(right,j):
            return j
    raise ValueError('different distributions with identical full moments')


def stable_tests():
    cases=[(b,z) for b in g.BLOCKS for z in candidates(b)]
    out=[dict(b=b,graph=z,order={},variation={},other_peaks={}) for b,z in cases]
    for code,n in sorted(o.space()['classes'].items()):
        variants=[(q,o.reach(q)) for q in sorted(o.orbit(o.shape(code)))]
        require(len(variants)==n,'different wiring count')
        for row,(b,z) in zip(out,cases,strict=True):
            job=o.pack(z)
            left=instal(code,o.column(g.source(b)[2])[code])
            right=Counter(o.points(d,covered,job) for d,covered in variants)
            right={s:k*(m.COUNT//n) for s,k in right.items()}
            first=distance(left,right)
            require(first not in (1,2,3),'lower moments not matched')
            tv=sum(abs(left.get(i,0)-right.get(i,0)) for i in set(left)|set(right))//2
            row['order'][code]=first
            row['variation'][code]=tv
            row['other_peaks'][code]=max(right)
    return out


def independent(graph,code):
    net=o.shape(code)
    weight=[[0]*8 for _ in g.N]
    for i,j in net:
        weight[i][j]=weight[j][i]=2
    for i,j in g.P:
        if not weight[i][j]:
            z=int(any(weight[i][k]==2==weight[k][j] for k in g.N))
            weight[i][j]=weight[j][i]=z
    out=Counter()
    for p in permutations(g.N):
        out[sum(weight[p[i]][p[j]] for i,j in graph)]+=1
    return dict(sorted(out.items()))


def witnesses(rows):
    for row in rows:
        before=g.source(row['b'])[2]
        order=row['order']
        # Keep rare coarsest readouts, and a maximally separating example from the same two worlds.
        typical=max(order,key=lambda k:row['variation'][k])
        hard=min(order,key=lambda k:(row['variation'][k],k))
        deepest=max(order,key=lambda k:order[k])
        row['examples']={}
        for code in sorted({typical,hard,deepest}|{k for k,v in order.items() if not v}):
            left,right=[independent(z,code) for z in (before,row['graph'])]
            tv=sum(abs(left.get(i,0)-right.get(i,0)) for i in set(left)|set(right))//2
            require(order[code]==distance(left,right) and tv==row['variation'][code] and
                    left==instal(code,o.column(before)[code]),'permutation verification failed')
            row['examples'][code]=[left,right]
    return rows


def analyze():
    rows=witnesses(stable_tests())
    hist=Counter(v for row in rows for v in row['order'].values())
    print('worlds',len(rows),'first differing moment, zero iff equal',sorted(hist.items()))
    return rows


if __name__=='__main__':
    rows=analyze()
    rr.write_files({'doubles.json':dump(rows)+'\n'},'--write' in sys.argv)

"""Run from this directory. Standard output is canonical JSON Lines."""
from itertools import permutations
from math import sumprod
from operator import itemgetter
from random import Random
import json

V = range(7)
D = 7200  # twice lcm(1..6)^2
pairs = [(i,j) for i in V for j in V if i != j]
orders = []
for p in permutations(V):
    inv = list(map(p.index,V))
    orders.append((p,itemgetter(*(7*i+j for i in inv for j in inv))))

def graph(edges):
    return [sorted(b if a==i else a for a,b in edges if i in (a,b)) for i in V]

def worlds(seed):
    r = Random(seed)
    code = [r.randrange(7) for _ in range(5)]
    left = set(V)
    tree = []
    while code:
        leaf = min(left-set(code))
        left.remove(leaf)
        tree.append(tuple(sorted((leaf,code.pop(0)))))
    tree.append(tuple(sorted(left)))
    extra = r.choice([(i,j) for i,j in pairs if i<j and (i,j) not in tree])
    key = list(V)
    r.shuffle(key)
    for edges in (tree,tree+[extra]):
        yield graph(edges),tuple(key)

def sample(g,key,stream,c):
    r = Random(stream)
    a = [0]*49
    for _ in range(840):
        x = y = r.randrange(7)
        for _ in range(1+r.randrange(2) if c==2 else c+1):
            y = r.choice(g[y])
        a[7*key[x]+key[y]] += 1
    return a

def kernels(g):
    one = [D//len(g[i]) if j in g[i] else 0 for i in V for j in V]
    two = [sum(one[7*k+j] for k in g[i])//len(g[i]) for i in V for j in V]
    return one,two,[(x+y)//2 for x,y in zip(one,two)]

def rename(g,p):
    return graph([(p[i],p[j]) for i in V for j in g[i] if i<j])

def hops(g):
    dist = [[0 if i==j else 1 if j in g[i] else 99 for j in V] for i in V]
    for k in V:
        for i,j in pairs:
            dist[i][j] = min(dist[i][j],dist[i][k]+dist[k][j])
    return [{k for k in g[i] if dist[k][j]+1==dist[i][j]} for i,j in pairs]

def score(g,target):
    return sum(min(opts,default=-1) in good for opts,good in zip(hops(g),target))

def weights(a):
    n = [sum(a[i:i+7]) for i in range(0,49,7)]
    return tuple(-2*D*x*n[k//7] for k,x in enumerate(a))+tuple(x*x for x in n)

def run(seed,b,g,key):
    true = rename(g,key)
    target = hops(true)
    counts = [sample(g,key,100*seed+10*b+c,c) for c in range(3)]
    w0,w1,w2 = map(weights,counts)
    mats = kernels(g)
    exact = {tuple(m):[] for m in kernels(true)}
    best = []
    for c,m in enumerate(mats):
        norms = [sum(v*v for v in m[i:i+7]) for i in range(0,49,7)]
        low = [float('inf')]*3
        winners = [None]*3
        for p,move in orders:
            q = move(m)
            if q in exact:
                exact[q].append((c,p))
            rows = [0]*7
            for i,j in enumerate(p):
                rows[j] = norms[i]
            z = q+tuple(rows)
            for k,val in enumerate((sumprod(z,w0),sumprod(z,w1),sumprod(z,w2))):
                if val < low[k]:
                    low[k], winners[k] = val,p
        best.append(list(zip(low,[c]*3,winners)))
    for c,a in enumerate(counts):
        loss,h,p = min(row[c] for row in best)
        fits = exact[tuple(kernels(true)[c])]
        alternatives = {tuple(map(tuple,rename(g,t))) for _,t in fits}
        common = [set(x) for x in target]
        for alt in alternatives:
            for opts,other in zip(common,hops(alt)):
                opts.intersection_update(other)
        naive = graph([(i,j) for i,j in pairs if i<j and a[7*i+j]+a[7*j+i]])
        yield dict(seed=seed,b=b,c=c,old=g,key=key,counts=a,clock=h,guess=p,
                   sse=loss+D*D*sum(x*x for x in a),hits=score(rename(g,p),target),
                   copy=score(g,target),direct=score(naive,target),
                   known=score(rename(g,best[c][c][2]),target),
                   fits=len(fits),clocks=sorted({d for d,_ in fits}),
                   graphs=len(alternatives),conflicts=[list(pair) for pair,s in zip(pairs,common) if not s])

def batch():
    for seed in range(42000,42064):
        for b,(g,key) in enumerate(worlds(seed)):
            yield from run(seed,b,g,key)

if __name__=='__main__':
    for row in batch():
        print(json.dumps(row,separators=(',',':')),flush=True)

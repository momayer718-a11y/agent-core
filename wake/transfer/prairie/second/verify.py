"""Read-only replay and separate row-bound search. Run with python3.14 -B."""
import json
from pathlib import Path
from fractions import Fraction as F
from collections import deque
import routes

V = range(7)
D = 7200

def matrix(g,c):
    out = []
    for row in g:
        a = [F(0)]*7
        for j in row:
            if c != 1:
                a[j] += F(1,len(row))
            if c != 0:
                for k in g[j]:
                    a[k] += F(1,len(row)*len(g[j]))
        scaled = [v*D/(2 if c==2 else 1) for v in a]
        assert all(v.denominator==1 for v in scaled) and sum(scaled)==D
        out.append(list(map(int,scaled)))
    return out

def relabel(g,p):
    return tuple(tuple(sorted(p[x] for x in g[p.index(i)])) for i in V)

def paths(g):
    ans = {}
    for j in V:
        q = deque([j])
        d = {j:0}
        while q:
            u = q.popleft()
            for v in g[u]:
                if v not in d:
                    d[v] = d[u]+1
                    q.append(v)
        for i in V:
            if i!=j:
                ans[i,j] = {v for v in g[i] if d.get(v,100)<d.get(i,100)}
    return ans

def search(m,a,cap):
    # Independently sorting destinations per row relaxes the common permutation.
    ns = list(map(sum,a))
    obs = [[D*v for v in row] for row in a]
    bound = [[sum((x*ns[u]-y)**2 for x,y in zip(sorted(row),sorted(obs[u])))
              for u in V] for row in m]
    def visit(p,used,loss,lb):
        i = len(p)
        if i==7:
            yield loss,p
            return
        for u in V:
            if u in used or lb+bound[i][u]>cap:
                continue
            new = loss+(m[i][i]*ns[u]-obs[u][u])**2
            for j,v in enumerate(p):
                new += (m[i][j]*ns[u]-obs[u][v])**2+(m[j][i]*ns[v]-obs[v][u])**2
            if new<=cap:
                yield from visit(p+(u,),used|{u},new,lb+bound[i][u])
    yield from visit((),set(),0,0)

def audit(r):
    g,c = r['old'],r['c']
    truth = relabel(g,r['key'])
    a = [r['counts'][7*i:7*i+7] for i in V]
    assert sum(map(sum,a))==840
    ms = [matrix(g,h) for h in V[:3]]
    win = min((s,h,p) for h,m in enumerate(ms) for s,p in search(m,a,r['sse']))
    assert win==(r['sse'],r['clock'],tuple(r['guess']))
    exact = matrix(truth,c)
    fits = [(h,p) for h,m in enumerate(ms) for _,p in search(m,exact,0)]
    alts = {relabel(g,p) for _,p in fits}
    assert (len(fits),len(alts),sorted({h for h,p in fits}))==(r['fits'],r['graphs'],r['clocks'])
    options = [paths(t) for t in alts]
    good = paths(truth)
    assert [list(k) for k in sorted(good) if not set.intersection(*(o[k] for o in options))]==r['conflicts']
    direct = [[j for j in V if i!=j and a[i][j]+a[j][i]] for i in V]
    for name,t in [('hits',relabel(g,r['guess'])),('copy',g),('direct',direct)]:
        assert sum(min(s,default=-1) in good[k] for k,s in paths(t).items())==r[name]

if __name__=='__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    rows = [json.loads(s) for s in Path(__file__).with_name('cases.jsonl').read_text().splitlines()]
    assert len(rows)==384
    for r,expected in zip(rows,routes.batch(),strict=True):
        assert r==json.loads(json.dumps(expected))
        audit(r)
    print('Verified',len(rows))

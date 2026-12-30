from itertools import permutations, combinations, product
from collections import Counter
import json

def edge(e,p):
    return tuple(sorted(p[i] for i in e))

def move(g,p):
    return frozenset(edge(e,p) for e in g)

def connected(g,n):
    s={0}
    for _ in range(n):
        for i,j in g:
            if i in s or j in s:
                s.update((i,j))
    return len(s)==n

def graphs(n):
    ps=list(permutations(range(n)))
    seen=set()
    for m in range(n-1,n*(n-1)//2+1):
        for es in combinations(combinations(range(n),2),m):
            g=frozenset(es)
            if g not in seen and connected(g,n):
                seen.update(move(g,p) for p in ps)
                yield g

def worlds(a,b,n,k):
    m=len(a)+k
    if m!=len(b)+k:
        return []
    out=[]
    for p in permutations(range(n)):
        u=move(a,p)|b
        # With one gap, disconnected union can be joined only with a spare edge.
        if len(u)<=m and (connected(u,n) or len(u)<m):
            out.append(p)
    return out

def decide(ps,x,y):
    hits=sum(edge(x,p)==y for p in ps)
    state='conflict' if not ps else 'no' if not hits else 'yes' if hits==len(ps) else 'open'
    return state,tuple(len({p[i] for p in ps}) for i in x)

def rows(g,k):
    for lost in combinations(sorted(g),k):
        yield g.difference(lost)

def run(n,k,audit=None):
    c=Counter(dict.fromkeys('yes no open conflict both wrong swap first_wrong'.split(),0))
    truth=tuple(range(1,n))+(0,)
    for g in graphs(n):
        h=move(g,truth)
        base=worlds(g,h,n,0)
        c['graphs']+=1
        for a,b in product(rows(g,k),rows(h,k)):
            ps=worlds(a,b,n,k)
            back=worlds(b,a,n,k)
            c['records']+=1
            c['rows_A']+=len(a)
            c['rows_B']+=len(b)
            c['maps']+=len(ps)
            if audit:
                check=audit(a,b,n,k)
            for x,y in product(sorted(a),sorted(b)):
                state,sizes=decide(ps,x,y)
                if audit:
                    assert check(x,y)==(state,sizes)
                actual=edge(x,truth)==y
                c['queries']+=1
                c[state]+=1
                c['both']+=state=='yes' and min(sizes)>1
                c['wrong']+=state in ('yes','no') and (state=='yes')!=actual
                c['swap']+=state!=decide(back,y,x)[0]
                c['first_wrong']+=bool(ps) and (edge(x,ps[0])==y)!=actual
                if k:
                    old=decide(base,x,y)[0]
                    c[old+'_'+state]+=1
    return dict(c)

def save(n,k):
    data=run(n,k)
    print(data)
    with open('r%d%d.json'%(k,n),'x') as f:
        json.dump(data,f,sort_keys=True,indent=2)
        f.write('\n')

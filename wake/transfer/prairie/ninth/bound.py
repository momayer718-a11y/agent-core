"""Cycle sums, maximum walk scores and direct observations in each component."""
from collections import Counter
import csv
from fractions import Fraction as F
from functools import lru_cache
from shapes import catalog
from pulse import csv_text, DIGITS


def components(n, edges, absent=None):
    adj = {i:set() for i in range(n) if i!=absent}
    for i,j in edges:
        if absent not in (i,j):
            adj[i].add(j)
            adj[j].add(i)
    rest = set(adj)
    while rest:
        group = {min(rest)}
        for _ in range(n):
            group |= {y for i in group for y in adj[i]}
        nodes = tuple(sorted(group))
        yield nodes, tuple(tuple(sorted(nodes.index(j) for j in adj[i])) for i in nodes)
        rest -= group


@lru_cache(None)
def cycles(adj):
    """All simple cycles once, including a last step back to the start."""
    out = []
    def grow(s):
        for j in adj[s[-1]]:
            if j==s[0] and len(s)>=3 and s[1]<s[-1]:
                out.append(s+(j,))
            elif j>s[0] and j not in s:
                grow(s+(j,))
    for i in range(len(adj)):
        grow((i,))
    return tuple(out)


def winding(c, z):
    value = sum((z[i]-z[j]+1)%3-1 for i,j in zip(c,c[1:]))
    assert value%3==0
    return value//3


def rate(adj,z):
    return max((F(abs(winding(c,z)),len(c)-1) for c in cycles(adj)),default=F(0))


def stride(adj,z):
    return tuple(2 if a==1 else int(a==0 and any(z[i]==1 for i in adj[j]))
                 for j,a in enumerate(z))


def steps(adj,initial):
    """Cumulative threshold crossings via paths, without updating node states."""
    weights = [[(i,(initial[i]-initial[j]+1)%3-1) for i in nbr]
               for j,nbr in enumerate(adj)]
    best = [0]*len(adj)
    need = [(1-a)%3 for a in initial]
    while True:
        active = [j for j,b in enumerate(best) if b>=need[j]]
        yield tuple(active)
        for j in active:
            need[j] += 3
        best = [max([old]+[best[i]+w for i,w in choices])
                for old,choices in zip(best,weights)]


@lru_cache(50000)
def inspect(adj,z):
    freq = rate(adj,z)
    states = []
    seen = {}
    paths = steps(adj,z)
    for t in range(129):
        assert next(paths)==tuple(j for j,a in enumerate(z) if a==1)
        if z in seen:
            u = seen[z]
            p = t-u
            counts = [sum(a[i]==1 for a in states[u:]) for i in range(len(z))]
            assert all(F(k,p)==freq for k in counts)
            return (u,p,freq)
        seen[z] = t
        states.append(z)
        z = stride(adj,z)
    return (-1,0,freq)


def check_case(adj, old, new, route, v, p, initial, missed):
    x,y = route
    circuit = x+tuple(reversed(y))[1:]
    a,b = winding(circuit,initial),winding(circuit,missed)
    assert a-b==1
    assert (a,b)==((1,0) if len(x)>len(y) else (0,-1))
    for w,phi in ((a,old),(b,new)):
        signed = [(phi[j]-phi[i])%p for i,j in zip(circuit,circuit[1:])]
        assert set(signed)<={0,1,p-1}
        assert w*p==signed.count(1)-signed.count(p-1)
    assert v in x[1:-1] and v not in y
    assert all(j in adj[i] for i,j in zip(circuit,circuit[1:]))
    return a,b


def census(starts,events,routes):
    graphs = catalog()
    begin = {(r['id'],r['seed']):(int(r['period']),tuple(map(DIGITS.index,r['phase'])))
             for r in csv.DictReader(starts.splitlines()) if r['phase']!='-'}
    chosen = {}
    for i,row in enumerate(csv.DictReader(routes.splitlines())):
        chosen.setdefault((row['id'],row['seed'],int(row['v'])),[]).append((i,row))
    out = [['event','P','miss_u','miss_p','miss_rate','clear_u','clear_p','clear_rate']]
    lost = [['event','component','u','p','rate','old_cycle']]
    proof = [['case','old_winding','new_winding']]
    previous = None
    for num,r in enumerate(csv.DictReader(events.splitlines())):
        g,seed,v = r['id'],r['seed'],int(r['v'])
        if previous!=g:
            n,key,edges = graphs[int(g)]
            (_,adj), = components(n,edges)
            banks = [tuple(components(n,edges,j)) for j in range(n)]
            previous = g
        p,phi = begin[g,seed]
        old = tuple((t-phi[v])%p for t in phi)
        initial = tuple(1 if t==0 else 2 if t==p-1 else 0 for t in old)
        z = tuple(a if j!=v else 0 for j,a in enumerate(initial))
        clear = tuple(int(a==1) for a in z)
        miss = inspect(adj,z)
        wipe = inspect(adj,clear)
        assert miss[:2]==(int(r['transient']),int(r['period']))
        assert wipe[:2]==(int(r['erased_start']),int(r['erased_period']))
        assert wipe[2]==0
        out.append((num,p,*miss,*wipe))
        for nodes,matrix in banks[v]:
            part = tuple(z[i] for i in nodes)
            obs = inspect(matrix,part)
            loop = any(len(c)-1 == abs(sum(
                1 if (old[nodes[j]]-old[nodes[i]])%p==1 else
                -1 if (old[nodes[j]]-old[nodes[i]])%p==p-1 else 0
                for i,j in zip(c,c[1:]))) for c in cycles(matrix))
            assert (obs[2]==F(1,p) if loop else obs[2]<F(1,p))
            lost.append((num,''.join(DIGITS[i] for i in nodes),*obs,int(loop)))
        for i,row in chosen.get((g,seed,v),[]):
            new,x,y = [tuple(map(DIGITS.index,row[k])) for k in ('new_phase','old','new')]
            a,b = check_case(adj,old,new,(x,y),v,p,initial,z)
            proof.append((i,a,b))
    proof[1:] = sorted(proof[1:])
    return csv_text(out),csv_text(lost),csv_text(proof)


if __name__ == '__main__':
    from pathlib import Path
    data = census(*(Path(fname+'.csv').read_text() for fname in ('starts','events','routes')))
    for name,content in zip(('rates','removed','windings'),data):
        print(name,len(content),content.count('\n')-1)
        if len(content)<3900000:
            Path(name+'.csv').write_text(content)
    a,b,c = [list(csv.DictReader(text.splitlines())) for text in data]
    print('miss vs old', Counter((F(r['miss_rate'])>F(1,int(r['P'])),
                                  F(r['miss_rate'])==F(1,int(r['P'])), r['miss_rate']=='0') for r in a))
    print('removed',Counter((r['old_cycle'],r['rate']=='0') for r in b))
    print('max steps',max(int(r['u'])+int(r['p']) for r in b),'cut',sum(r['p']=='0' for r in b))
    print('windings',Counter((r['old_winding'],r['new_winding']) for r in c))

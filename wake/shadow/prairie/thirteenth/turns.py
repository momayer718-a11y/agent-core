"""Shortest identifying records by integer flow and local bipartite trees."""
from collections import Counter
from itertools import product

from blind import Observer
from panel import edges, row, word_string
from walks import EXTRA, NAMES, population


def modes(n,buttons):
    # Equal first and last events need no endpoint correction.
    yield -1,-1
    distinct = {}
    for s,t in product(range(len(buttons)),repeat=2):
        if s!=t:
            tag = (buttons[s][1],buttons[t][0])
            distinct.setdefault(tag,(s,t))
    yield from distinct.values()


def network(n,buttons,s,t):
    # O(v)=v, I(v)=n+v. Supply is outflow minus inflow.
    arcs = [(a,n+b,0) for a,b in buttons]+[(n+i,i,1) for i in range(n)]
    supply = [-1]*n+[1]*n
    for a,b in buttons:
        supply[b] += 1
        supply[n+a] -= 1
    if s>=0:
        supply[n+buttons[s][1]] += 1
        supply[buttons[t][0]] -= 1
    return arcs,supply


def minimum(arcs,b):
    # Route positive supplies to deficits along shortest residual paths.
    size = len(b)
    source,sink = size,size+1
    total = sum(v for v in b if v>0)
    upper = total+1
    links = [(a,z,c,upper) for a,z,c in arcs]
    links.extend((source,i,0,v) for i,v in enumerate(b) if v>0)
    links.extend((i,sink,0,-v) for i,v in enumerate(b) if v<0)
    flow = [0]*len(links)
    remaining = total
    while remaining:
        d = [float('inf')]*(size+2)
        d[source] = 0
        parent = [None]*(size+2)
        for _ in range(size+1):
            changed = False
            for k,(i,j,c,cap) in enumerate(links):
                if flow[k]<cap and d[j]>d[i]+c:
                    d[j] = d[i]+c
                    parent[j] = (i,k,1)
                    changed = True
                if flow[k]>0 and d[i]>d[j]-c:
                    d[i] = d[j]-c
                    parent[i] = (j,k,-1)
                    changed = True
            if not changed:
                break
        if parent[sink] is None:
            raise ValueError('no augmenting path')
        p = sink
        part = remaining
        path = []
        while p!=source:
            p,k,sign = parent[p]
            path.append((k,sign))
            part = min(part,links[k][3]-flow[k] if sign>0 else flow[k])
        for k,sign in path:
            flow[k] += sign*part
        remaining -= part

    # Return a dual certificate with the same value as this integral flow.
    value = flow[:len(arcs)]
    d = [0]*size
    for _ in range(size-1):
        for amount,(i,j,c) in zip(value,arcs,strict=True):
            d[j] = min(d[j],d[i]+c)
            if amount:
                d[i] = min(d[i],d[j]-c)
    price = [-v for v in d]
    balance = [0]*size
    cost = 0
    for f,(i,j,c) in zip(value,arcs,strict=True):
        if f<0 or price[i]-price[j]>c:
            raise ValueError('infeasible certificate')
        balance[i] += f
        balance[j] -= f
        cost += f*c
    if balance!=b or cost!=sum(p*v for p,v in zip(price,b)):
        raise ValueError('flow and potential disagree')
    return cost,value,price


def trim(degrees,total):
    base = degrees.copy()
    excess = sum(base.values())-total
    spare = []
    if excess<0:
        raise ValueError('too few turns')
    for k in base:
        r = min(excess,base[k]-1)
        spare.extend([k]*r)
        base[k] -= r
        excess -= r
    if excess:
        raise ValueError('degree sum')
    return base,spare


def turns(left,right):
    # Positive margins on a complete bipartite graph. Reserve surplus edges,
    # peel leaves until a single edge is left, then restore the surplus.
    count = len(left)+len(right)-1
    l,ls = trim(left,count)
    r,rs = trim(right,count)
    while len(l)+len(r)>2:
        if 1 in l.values():
            a = next(k for k,v in l.items() if v==1)
            b = next(k for k,v in r.items() if v>1)
            del l[a]
            r[b] -= 1
        else:
            a = next(k for k,v in l.items() if v>1)
            b = next(k for k,v in r.items() if v==1)
            l[a] -= 1
            del r[b]
        yield a,b
    yield next(iter(l)),next(iter(r))
    yield from zip(ls,rs,strict=True)


def euler(size,arcs,start):
    out = [[] for i in range(size)]
    for a,b in arcs:
        out[a].append(b)
    stack = [start]
    reverse = []
    while stack:
        seq = out[stack[-1]]
        if seq:
            stack.append(seq.pop())
        else:
            reverse.append(stack.pop())
    walk = reverse[::-1]
    if Counter(zip(walk,walk[1:]))!=Counter(arcs):
        raise ValueError('trail incomplete')
    return walk


def record(n,buttons,s,t,cost,value):
    joins = []
    for x in range(n):
        left = {e:1+value[e]+int(s==e) for e,(a,b) in enumerate(buttons) if b==x}
        right = {e:1+value[e]+int(t==e) for e,(a,b) in enumerate(buttons) if a==x}
        joins.extend(turns(left,right))
    seq = euler(len(buttons),joins,max(s,0))
    if seq[-1]!=max(t,0) or len(seq)!=2*len(buttons)-n+1+cost:
        raise ValueError('wrong endpoints or length')
    names = NAMES[:len(buttons)]
    log = ''.join(names[k] for k in seq)
    obs = Observer(names)
    for ch in log:
        obs.accept(ch)
    if not obs.ready or obs.groups!=n:
        raise ValueError('inconclusive')
    return log


def periodic(buttons):
    # Both readings start at the same physical position, with different
    # dictionaries. Every event occurs once in each period.
    route = euler(6,buttons,0)
    first = list(zip(route,route[1:]))
    offset = next(i for i in range(1,len(first)) if first[i][0]==0)
    second = first[offset:]+first[:offset]
    letters = NAMES[:len(buttons)]
    obs = Observer(letters)
    for ch in letters+letters:
        obs.accept(ch)
    if obs.ready or (0,1) in buttons or first.index((1,0))==second.index((1,0)):
        raise ValueError('periodic ambiguity')
    return row(letters,word_string(first),word_string(second),offset,
               letters[first.index((1,0))],letters[second.index((1,0))],obs.groups)


def vector(values):
    return '.'.join(map(str,values))


def experiment(data,verbose=False):
    bounds = ['j,first,last,extra,flow,potential']
    records = ['j,n,code,m,floor,shortest,closed,first,last,short_log,closed_log']
    repeat = ['period,edges_a,edges_b,shift,first_a,first_b,groups']
    for j,(n,code) in enumerate(population(data)):
        buttons = edges(n,code)
        m = len(buttons)
        best = None
        for s,t in modes(n,buttons):
            extra,flow,price = minimum(*network(n,buttons,s,t))
            bounds.append(row(j,s,t,extra,vector(flow),vector(price)))
            if s<0:
                closed = record(n,buttons,s,t,extra,flow)
            if best is None or extra<best[0]:
                best = (extra,s,t,flow)
        extra,s,t,flow = best
        shortest = record(n,buttons,s,t,extra,flow)
        records.append(row(j,n,code,m,2*m-n+1,len(shortest),len(closed),s,t,shortest,closed))
        if code==EXTRA:
            repeat.append(periodic(buttons))
        if verbose and (j+1)%40==0:
            print('Certified bounds',j+1,flush=True)
    return dict(bounds=bounds,shortest=records,periodic=repeat)


if __name__=='__main__':
    from pathlib import Path
    data = {s:Path(s+'.csv').read_text().splitlines() for s in ('panels','gaps')}
    print(*experiment(data)['shortest'],sep='\n')

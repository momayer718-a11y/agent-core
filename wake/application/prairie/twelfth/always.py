"""One fixed directed comparator after every stroke. No phase switch."""
from itertools import combinations
from collections import deque
import json
import bare
import mill

WORD = 'RDLU'


def seats(s,canonical):
    h,w = len(s),s[0]
    if sum(s)>28:
        yield canonical
        return
    for u in range(h*w):
        for v in (u-w,u-1,u+1,u+w):
            if 0<=v<h*w and (u//w==v//w or u%w==v%w):
                yield u,v


def views(s):
    h,w = len(s),s[0]
    plate = bare.Plate(h,w)
    start = tuple(y*w+x for y,x in mill.layout(s))
    pos = start
    layers = []
    for letter in WORD:
        pos = plate.move(pos,letter)
        layers.append({u:i for i,u in enumerate(pos)})
    if sorted(pos)!=list(start):
        raise ValueError('occupancy')
    return start,layers


def bits(x):
    return sum(1<<i for i in x)


def classify(edges,goal):
    # Return distances to a permanent goal and one bad path when present.
    if edges[goal]!=goal:
        return {},None
    rev = {x:[] for x in edges}
    for x,y in edges.items():
        rev[y].append(x)
    todo = deque([goal])
    dist = {goal:0}
    while todo:
        x = todo.popleft()
        for y in rev[x]:
            if y not in dist:
                todo.append(y)
                dist[y] = dist[x]+1
    failed = next((x for x in edges if x not in dist),None)
    path = None
    if failed is not None:
        seen = {}
        x = failed
        while x not in seen:
            seen[x] = len(seen)
            x = edges[x]
        path = (failed,seen[x],len(seen)-seen[x])
    return dist,path


def gate(x,ports):
    for a,b in ports:
        if x & b and not x & a:
            x ^= a | b
    return x


def run(shape,sizes,idx):
    from math import gcd
    n = sum(sizes)
    p,left,right = mill.lanes(shape)
    cells,phases = views(shape)
    canonical = tuple(cells[i] for i in mill.port(shape,left,right))
    g = bits(left)
    single = {g:None}
    for i in sorted(left):
        for j in sorted(right):
            single[g^(1<<i)^(1<<j)] = (i,j)
    if n<=12:
        all_masks = [bits(x) for x in combinations(range(n),len(left))]
    else:
        all_masks = []
    rotation = {x:bits(p[i] for i in range(n) if (x>>i)&1)
                for x in (all_masks or single)}
    entries = []
    for u,v in seats(shape,canonical):
        contacts,once,changes = 0,0,0
        ports = []
        c = g
        for step,layer in enumerate(phases):
            if u in layer and v in layer:
                contacts |= 1<<step
                lo,hi = layer[u],layer[v]
                if lo in left and hi in right and gcd(*sizes)==1:
                    once |= 1<<step
                comp = 1<<lo,1<<hi
                ports.append(comp)
                y = gate(c,[comp])
                if y!=c:
                    changes |= 1<<step
                c = y
        if c!=g:
            state = 'break'
            witness = bits(p[i] for i in range(n) if (c>>i)&1)
            wrong = None
            worst = None
        else:
            edges = {x:rotation[gate(x,ports)] for x in single}
            dist,path = classify(edges,g)
            wrong = len(edges)-len(dist)
            if wrong:
                state = 'trap'
                x,start,period = path
                witness = [*single[x],start,period]
                worst = None
            else:
                state = 'pass'
                worst = max(dist.values())
                witness = list(single[next(k for k in single if dist[k]==worst)])
        result = [contacts,once,changes,state,wrong,worst,witness]
        if all_masks:
            whole = {x:rotation[gate(x,ports)] for x in all_masks}
            dist,_ = classify(whole,g)
            result.append([len(dist),max(dist.values(),default=None)])
        entries.append(result)
    return dict(n=n,index=idx,shape=shape,canonical=canonical,rows=entries)


def survey():
    for n,i,s,sizes in mill.profiles():
        yield run(s,sizes,i)


if __name__=='__main__':
    for r in survey():
        print(json.dumps(r,separators=(',',':')),flush=True)

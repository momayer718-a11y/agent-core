"""Return groups of almost-full plates, with only one blocked cell."""
from collections import deque
from itertools import combinations
from math import factorial, prod
import json
from bare import Plate, ACTIONS, LIMIT, lengths


def mul(x,y):
    return tuple(map(y.__getitem__, x))


def inv(p):
    g = list(p)
    for i,v in enumerate(p):
        g[v] = i
    return tuple(g)


def odd(p):
    return (len(p)-len(lengths(p))) % 2


def chain(generators,n):
    # At level i store one representative per nontrivial destination of i,
    # all earlier positions fixed. Identities are implicit.
    levels = [{} for _ in range(n)]
    todo = [(p,0) for p in sorted(generators)]
    while todo:
        p, start = todo.pop()
        for i in range(start,n):
            if p[i] == i:
                continue
            if p[i] in levels[i]:
                p = mul(p,levels[i][p[i]][1])
            else:
                levels[i][p[i]] = (p,inv(p))
                # A representative at level j can be multiplied on the
                # right by any representative fixing the points before j.
                for j,level in enumerate(levels):
                    for q,_ in level.values():
                        if j >= i:
                            todo.append((mul(p,q),i))
                        if j <= i and q != p:
                            todo.append((mul(q,p),j))
                break
    return [len(level)+1 for level in levels]


def graph(plate,b):
    nodes = list(combinations(plate.free,b))
    if len(nodes)>LIMIT:
        raise RuntimeError('unresolved')
    free = set(plate.free)
    edges, rev = {}, {s:[] for s in nodes}
    for v in nodes:
        pieces = tuple(sorted(free.difference(v)))
        adj = []
        for z in ACTIONS:
            new = plate.move(pieces,z)
            dst = tuple(sorted(free.difference(new)))
            order = {x:i for i,x in enumerate(sorted(new))}
            adj.append((dst,tuple(order[x] for x in new)))
            rev[dst].append(v)
        edges[v] = adj
    return nodes,edges,rev


def component(src,edges,rev,n):
    # Paths that lead back to src, then the part also reachable from src.
    back, stack = {src}, [src]
    while stack:
        for y in rev[stack.pop()]:
            if y not in back:
                back.add(y)
                stack.append(y)
    identity = tuple(range(n))
    travel, todo = {src:identity}, deque([src])
    gens = set()
    while todo:
        x = todo.popleft()
        for dest, move in edges[x]:
            if dest not in back:
                continue
            p = mul(travel[x],move)
            if dest in travel:
                g = mul(p,inv(travel[dest]))
                if g != identity:
                    gens.add(g)
            else:
                travel[dest] = p
                todo.append(dest)
    return travel, gens


def survey():
    sizes = [(h,w) for h in range(2,7) for w in range(2,7) if h*w<=16]
    for h,w in sorted(sizes,key=lambda v:(v[0]*v[1],v)):
        for b in (1,2):
            n = h*w-b-1
            if n<3:
                continue
            indexes, catalog, data = {}, [], []
            for block in range(h*w):
                plate = Plate(h,w,(block,))
                nodes,edges,rev = graph(plate,b)
                ids = {}
                for v in nodes:
                    if v in ids:
                        continue
                    visits, generators = component(v,edges,rev,n)
                    levels = chain(generators,n)
                    size = prod(levels)
                    sign = any(map(odd,generators))
                    full = size == factorial(n)
                    even = full or (not sign and 2*size == factorial(n))
                    rec = (size, levels[0] == n, sign, even, full, tuple(levels))
                    if rec not in indexes:
                        indexes[rec] = len(catalog)
                        catalog.append(rec)
                    for node in visits:
                        ids[node] = indexes[rec]
                data.append([ids[v] for v in nodes])
            yield dict(h=h,w=w,b=b,n=n,catalog=catalog,data=data)


if __name__ == '__main__':
    for item in survey():
        print(json.dumps(item,separators=(',',':')),flush=True)

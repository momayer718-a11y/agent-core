"""Three return words, a sparse connected set of swaps, and a pair compiler."""
from bare import ACTIONS, LIMIT, Plate, lengths
from collections import Counter, deque
from functools import lru_cache
from types import MappingProxyType
from itertools import combinations
from math import lcm
import json

X = 'LURDRULDRD'
Y = 'LURDLDR'
Z = 'URDLDR'


def short(m):
    # Exploratory screen only. Stop a path on its first shape return.
    plate = Plate(3,m,[1])
    src = tuple(range(3,3*m))
    q = deque([(src,'')])
    seen, d = {src}, {}
    while q:
        x,w = q.popleft()
        if len(w)==10:
            continue
        for a in ACTIONS:
            if w and (a in 'LR')==(w[-1] in 'LR'):
                continue
            y = plate.move(x,a)
            if y in seen:
                continue
            if len(seen)>=LIMIT:
                raise RuntimeError('unresolved')
            seen.add(y)
            if min(y)>=3:
                d[w+a] = tuple(v-3 for v in y)
            else:
                q.append((y,w+a))
    return {w:lengths(p) for w,p in d.items()}


def shortest():
    plate = Plate(3,3,[1])
    src = tuple(range(3,9))
    seen, q, found = {src}, deque([(src,'')]), []
    while q:
        x,w = q.popleft()
        for a in ACTIONS:
            y = plate.move(x,a)
            if y in seen:
                continue
            if len(seen)>=LIMIT:
                raise RuntimeError('unresolved')
            seen.add(y)
            q.append((y,w+a))
            if min(y)>=3:
                pair = [j for j,v in enumerate(y) if v!=src[j]]
                if len(pair)==2:
                    found.append([pair,w+a])
    if len(found)!=15:
        raise ArithmeticError('missing pair')
    return dict(visited=len(seen),swaps=sorted(found))


@lru_cache(maxsize=1)
def route(m):
    # Indices in the occupied part. In the plate add three to get the cell.
    if m<3:
        raise ValueError('width')
    last = 3*m-4
    p, q, r = 2*m-4, last, m-3
    yord, zord = 2*m-3, lcm(2*m-5,3)
    edge = {}
    def offer(i,j,k,e,t):
        forward = Y*k + X*e + Z*t
        back = Z*((-t)%zord) + X*((-e)%6) + Y*((-k)%yord)
        edge[tuple(sorted((i,j)))] = back + X*3 + forward

    # Fix p. Follow q along Y, obtaining all bottom and middle cells
    # except their left ends and p.
    for k,v in enumerate([q,*range(p-1,m-3,-1),*range(2*m-2,q)]):
        offer(p,v,k,0,0)
    # q reaches M1 in m-2 steps. X^2 sends M1 to M0 and X^4 to B0.
    offer(p,r,m-2,2,0)
    offer(p,2*m-3,m-2,4,0)
    # With M0 fixed, send p round Z to each top location.
    for v in range(m-3):
        offer(r,v,m-2,2,m-2+v)
    return MappingProxyType(edge)


def path(m,i,j):
    n = 3*m-3
    if not 0<=i<n or not 0<=j<n or i==j:
        raise ValueError('two distinct occupied indices required')
    p, r = 2*m-4, m-3
    def up(a):
        if a==p:
            return [a]
        return [a,r,p] if a<r else [a,p]
    a,b = up(i),up(j)
    while len(a)>1 and len(b)>1 and a[-2]==b[-2]:
        a.pop()
        b.pop()
    vertices = a + b[-2::-1] if len(b)>1 else a
    edges = [tuple(sorted(z)) for z in zip(vertices,vertices[1:])]
    return edges + edges[-2::-1] if len(edges)>1 else edges


def command(m,i,j):
    words = route(m)
    return ''.join(words[u] for u in path(m,i,j))


def trial(m):
    n = 3*m-3
    src = tuple(range(3,3*m))
    plate = Plate(3,m,[1])
    def run(w):
        out = plate.operate(src,w)
        if tuple(sorted(out))!=src:
            raise ValueError('holes')
        return tuple(v-3 for v in out)
    def target(i,j):
        x = list(range(n))
        x[i],x[j] = j,i
        return tuple(x)

    words = route(m)
    effects = {}
    if len(words)!=n-1:
        raise ValueError('edges')
    for pair,w in words.items():
        effects[pair] = run(w)
        if effects[pair]!=target(*pair):
            raise ValueError('edge')
    hist, worst = Counter(), [-1]
    for i,j in combinations(range(n),2):
        x, cost = tuple(range(n)), 0
        for u in path(m,i,j):
            x = tuple(map(effects[u].__getitem__,x))
            cost += len(words[u])
        if x!=target(i,j):
            raise ValueError('endpoint')
        hist[cost] += 1
        if cost>worst[0]:
            worst = [cost,i,j]
    cost,i,j = worst
    if run(command(m,i,j))!=target(i,j) or cost>250*m-105:
        raise ValueError('longest')
    return dict(width=m,xyz=[run(w) for w in (X,Y,Z)],edges=len(words),
                pairs=sum(hist.values()),costs=sorted(hist.items()),longest=worst)


def survey():
    for m in range(3,11):
        yield dict(width=m,screen=short(m))
    yield shortest()
    for m in range(3,33):
        yield trial(m)


if __name__=='__main__':
    import sys
    if len(sys.argv)==1:
        for v in survey():
            print(json.dumps(v,separators=(',',':')),flush=True)
    elif len(sys.argv)==4:
        print(command(*map(int,sys.argv[1:])))
    else:
        raise SystemExit('usage: strip.py [width index index]')

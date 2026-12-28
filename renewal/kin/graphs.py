"""All prior objects stop here. The experiment only receives abstract incidences."""
from functools import lru_cache
from itertools import combinations, permutations, product
from pathlib import Path
import random
import re

from .surface import require

HERE = Path(__file__).resolve().parent
OLD = HERE.parent/'breath'/'live'
VERSION = 'kin-v1'
N = tuple(range(8))
P = tuple(combinations(N,2))
BLOCKS = tuple(range(1,9))
SEEDS = (1,2,3)
TRIPLES = tuple(tuple(combinations(t,2)) for t in combinations(N,3))
PRIORITY = '1-A 1-B 5-AA 5-BB 5-AB 5-BA 5-A0 5-B0 5-0A 5-0B 5-00 5-00r'.split()


def shuffle(tag, items):
    out = list(items)
    random.Random(VERSION+':'+tag).shuffle(out)
    return out


def sort2(a,b):
    return (a,b) if a < b else (b,a)


def edges(items):
    return tuple(sorted(sort2(a,b) for a,b in items))


def display(graph, names):
    return sorted(''.join(sorted((names[i],names[j]))) for i,j in graph)


def parse(tokens, names):
    return edges((names.index(a),names.index(b)) for a,b in tokens)


def degree(g):
    return tuple(sum(i in pair for pair in g) for i in N)


def triangles(g):
    lookup = set(g)
    return sum(all(p in lookup for p in t) for t in TRIPLES)


def rename(g, perm):
    return edges((perm[i],perm[j]) for i,j in g)


@lru_cache(4096)
def canonical(g):
    """Same value iff the simple graphs are isomorphic, with no name carried over."""
    if not g:
        return ()
    deg = degree(g)
    groups = [[i for i in N if deg[i]==k] for k in sorted(set(deg))]
    slots = sum(groups,[])
    return min(rename(g,dict(zip(slots,sum(items,())))) for items in
               product(*(permutations([j for j in N if sorted(deg)[j]==deg[group[0]]])
                         for group in groups)))


def read_old(b):
    masks = {}
    for path in sorted(OLD.glob(f'{b:02}-[15]-*.md')):
        body = path.read_text()
        parts = re.findall(r'^ *(\d+) [.#]{10}    ([.X]{10})$', body, re.M)
        require([int(i) for i,_ in parts]==list(range(14)),'not a full observation')
        mask = frozenset(j for j,x in enumerate(''.join(row for _,row in parts)) if x=='X')
        for tag in re.search(r'路线 (.*?)。',body)[1].split('、'):
            name = path.stem[3:5]+tag
            require(name not in masks,'duplicate role')
            masks[name] = (path.stem,mask)
    visits,sets = [],[]
    for role in PRIORITY:
        key,v = masks[role]
        if v not in sets:
            visits.append(key)
            sets.append(v)
        if len(sets)==8:
            break
    require(len(set(visits))==8,'insufficient distinct actions')
    distances = tuple(len(sets[i]^sets[j]) for i,j in P)
    return visits, distances, tuple(e for e,d in zip(P,distances) if d<=60)


@lru_cache(None)
def source(b):
    return read_old(b)


def same_degrees(deg, start=0):
    """Every labelled simple graph with these margins, once, by its upper triangle."""
    if not any(deg):
        yield ()
        return
    if start>=7 or any(x<0 or x>7-start for x in deg[start:]):
        return
    allowed = [j for j in range(start+1,8) if deg[j]]
    for row in combinations(allowed,deg[start]):
        rest = list(deg)
        rest[start]=0
        for j in row:
            rest[j]-=1
        for sub in same_degrees(tuple(rest),start+1):
            yield tuple((start,j) for j in row)+sub


def cuts(g):
    for x in combinations(g,2):
        (i,j),(k,l) = x
        if len({i,j,k,l})<4:
            continue
        for u,v in ((k,l),(l,k)):
            y = edges([(i,u),(j,v)])
            if not set(y)&set(g):
                yield x,y


def without(g,x):
    return tuple(p for p in g if p not in x)


@lru_cache(None)
def pool(b):
    g = source(b)[2]
    alternatives = [h for h in same_degrees(degree(g)) if triangles(h)!=triangles(g)]
    possible = {}
    for x,y in cuts(g):
        tips = set(sum(x,()))
        eligible = []
        t0 = triangles(without(g,x))
        for h in alternatives:
            if any(set(e)<=tips and (e in g)!=(e in h) for e in P):
                continue
            if triangles(without(h,x))!=t0:
                eligible.append(h)
        if eligible:
            possible.setdefault(x,{})[y]=sorted(eligible)
    return possible


@lru_cache(None)
def draw(b,r):
    options = pool(b)
    require(len(options)>=len(SEEDS), 'too few distinct cuts')
    x = shuffle(f'{b}:cut',sorted(options))[r-1]
    y = shuffle(f'{b}:{r}:alt',sorted(options[x]))[0]
    chosen = shuffle(f'{b}:{r}:rewire',options[x][y])[0]
    g = source(b)[2]
    require(degree(g)==degree(chosen) and triangles(g)!=triangles(chosen)
            and triangles(without(g,x))!=triangles(without(chosen,x)), 'invalid contrast')
    return g,chosen,x,y


def banks(x,y):
    """Bipartition of the 4-cycle makes exactly the two feasible reconnections."""
    a = min(sum(x,()))
    other = set(sum(x,()))-{a}
    right = {i for pair in x+y if a in pair for i in pair if i!=a}
    return sorted({a}|(other-right)),sorted(right)


@lru_cache(None)
def broad(b):
    """Maximal named edge replacement under the exact same margins and triangle witness."""
    g = source(b)[2]
    choices = [h for h in same_degrees(degree(g)) if triangles(h)!=triangles(g)]
    limit = max(len(set(g)-set(h)) for h in choices)
    return sorted(h for h in choices if len(set(g)-set(h))==limit)


def far(b,r):
    choices = broad(b)
    return shuffle(f'{b}:broad',choices)[(r-1)%len(choices)]

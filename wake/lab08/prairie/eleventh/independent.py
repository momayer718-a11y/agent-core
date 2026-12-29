"""Separate physical model. Cars are stored as a sorted list of positions."""
from csv import DictReader
from functools import cache
from itertools import combinations, permutations
from pathlib import Path

SITES = (0,1,2,3)
EDGES = {pair:2**i for i,pair in enumerate(combinations(SITES,2))}
DEMAND = tuple(10*a+b for a,b in permutations(SITES,2))
HEAVY = tuple(j for j in DEMAND if j not in (1,10))
STAMP = {j:EDGES[tuple(sorted(divmod(j,10)))] for j in DEMAND}
LAST = STAMP[21]


def read(file):
    with Path(file+'.csv').open(encoding='utf8') as handle:
        yield from DictReader(handle)


def parse(stock):
    return tuple(z for z,n in enumerate(map(int,stock.split())) for _ in range(n))


def numbers(text):
    return tuple(map(int,text.split()))


def graph_closure(mask):
    # Reachability by local exploration, including all the secondary pairs.
    adj = [[] for _ in range(4)]
    for (a,b),edge in EDGES.items():
        if mask & edge:
            adj[a].append(b)
            adj[b].append(a)
    links = 0
    for x in SITES:
        found = [x]
        for i in found:
            for j in adj[i]:
                if j not in found:
                    found.append(j)
        for y in found:
            if x<y:
                links += EDGES[x,y]
    return links


ACCESS = tuple(graph_closure(g) for g in range(64))


@cache
def move(cars,job):
    u,v = divmod(job,10)
    if u not in cars:
        return cars,0
    fleet = list(cars)
    fleet.remove(u)
    fleet.append(v)
    return tuple(sorted(fleet)),STAMP[job]


def put(cars,x):
    return tuple(sorted(cars+(x,)))


def without(cars,x):
    z = list(cars)
    z.remove(x)
    return tuple(z)


def available(cars,g):
    return int(0 in cars and 1 in destinations(g,0))


@cache
def destinations(g,u):
    return frozenset(b for b in SITES if b!=u and ACCESS[g] & STAMP[10*u+b])


def union(window):
    g = 0
    for x in window:
        g |= x
    return g


def window_check(cars,word,history=()):
    used = []
    for job in word:
        cars,track = move(cars,job)
        used.append(track)
    last = (history+tuple(used))[-3:]
    g = union(last)
    return (available(cars,g),g,tuple(used),cars,last.count(LAST))

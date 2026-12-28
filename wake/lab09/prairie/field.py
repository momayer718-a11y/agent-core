"""Synthetic dynamics and discovery. Python 3.14, standard library."""
from random import Random
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parent
V = range(12)
SEEDS = range(9001, 9065)


def graph(edges):
    g = [set() for _ in V]
    for a, b in edges:
        g[a].add(b)
        g[b].add(a)
    return g


def distances(edges, start):
    g = graph(edges)
    d = {start: 0}
    queue = [start]
    for a in queue:
        for b in g[a] - d.keys():
            d[b] = d[a] + 1
            queue.append(b)
    return d


def walk(x, edges, tape):
    edges = set(map(tuple, edges))
    for i, u, v in tape:
        g = graph(edges)
        x = ''.join('1' if (votes := sum(1 if x[j]=='1' else -1 for j in g[k])) > 0
                    else '0' if votes < 0 else x[k] for k in V)
        old = sorted(j for j in g[i] if x[j] != x[i])
        near = set().union(*(g[j] for j in g[i])) - g[i] - {i}
        new = sorted(j for j in near if x[j] == x[i])
        if old and new:
            a, b = old[int(u*len(old))], new[int(v*len(new))]
            edges.remove(tuple(sorted((i, a))))
            edges.add(tuple(sorted((i, b))))
        yield [x, [list(e) for e in sorted(edges)]]


def tape(seed, label, n=4):
    r = Random(100*seed + label)
    return [(r.randrange(12), r.random(), r.random()) for _ in range(n)]


def history(seed):
    r = Random(seed)
    edges = [[i,j] for i in V for j in V if i < j and min(j-i,12+i-j)<=2
             and r.random() < .6]
    x = ''.join(r.choice('01') for _ in V)
    return [[x,edges], *walk(x,edges,tape(seed,0,8))]


def trials(seed, state, label, sources):
    x, edges = state
    t = tape(seed, label)
    for cut in [-1, *range(len(edges))]:
        remaining = [e for k,e in enumerate(edges) if k != cut]
        base = list(walk(x,remaining,t))
        result = {}
        for i in sources:
            y = x[:i] + str(1-int(x[i])) + x[i+1:]
            test = list(walk(y,remaining,t))
            result[i] = [''.join(str(int(a[0][j]!=b[0][j])) for a,b in zip(base,test))
                         for j in V]
        yield result


def forecast(edges, i, j, area):
    indexed = [(k,e) for k,e in enumerate(edges) if set(e)<=area]
    d = distances([e for _,e in indexed], i)
    must, bridges = [], []
    if j in d:
        for k,e in indexed:
            new = distances([f for l,f in indexed if k!=l], i)
            if j not in new:
                bridges.append(k)
            if new.get(j,99)>d[j]:
                must.append(k)
    return sorted(must,key=lambda k:-max(d[a] for a in edges[k])), bridges


def discover(seed):
    h = history(seed)
    edges = h[-1][1]
    runs = [list(trials(seed,h[-1],s,V)) for s in (1,2)]
    targets, areas = [], []
    for i in V:
        area = {i}
        for j in V:
            a,b = (run[0][i][j] for run in runs)
            if i!=j and a==b and a!='0000':
                area.add(j)
        areas.append(sorted(area))
        for j in sorted(area-{i}):
            full,bridge = forecast(edges,i,j,set(V))
            restricted,_ = forecast(edges,i,j,area)
            targets.append([i,j,runs[0][0][i][j],restricted,full,bridge])
    hits = [sum(run[k+1][i][j]!=a for i,j,a,*_ in targets for run in runs)
            for k in range(len(edges))]
    return dict(seed=seed,history=h,areas=areas,targets=targets,hits=hits,
                lookup=[k for k,n in enumerate(hits) if targets and n>=len(targets)],
                discovery=[list(run[0].values()) for run in runs])


def encode(rows):
    return ''.join(json.dumps(row,separators=(',',':'))+'\n' for row in rows)


if __name__ == '__main__':
    with (ROOT/'predictions.jsonl').open('x') as f:
        f.write(encode(map(discover,SEEDS)))

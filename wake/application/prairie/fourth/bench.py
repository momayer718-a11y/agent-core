"""Run from this directory. Print the census to stdout."""
import json
from itertools import product


def graph(n, rule):
    edges = {}
    legal = set()
    for x in range(1 << n):
        def bit(i):
            return x >> (i % n) & 1
        moves = []
        good = True
        for i in range(n):
            a, b, c = bit(i-1), bit(i), bit(i+1)
            if b != (a == c == 0):
                good = False
            if b != (rule >> (4*a+2*b+c) & 1):
                moves.append(x ^ (1 << i))
        edges[x] = moves
        if good:
            legal.add(x)
    return edges, legal


def inspect(g, legal):
    deg = dict.fromkeys(g, 0)
    stops = {x for x in g if not g[x]}
    for row in g.values():
        for y in row:
            deg[y] += 1
    todo = [x for x in g if not deg[x]]
    paths = {x: [x] for x in g}
    for x in todo:
        for y in g[x]:
            if len(paths[y]) <= len(paths[x]):
                paths[y] = paths[x] + [y]
            deg[y] -= 1
            if not deg[y]:
                todo.append(y)
    path = max(paths.values(), key=len) if len(todo) == len(g) else []
    return [sum(map(len, g.values())), len(stops-legal), len(legal-stops),
            len(path)-1], path


def first():
    for rule in range(256):
        rows, paths = zip(*(inspect(*graph(n, rule)) for n in range(3, 10)))
        out = dict(rule=rule, rows=rows)
        if all(not (bad or active) and depth >= 0 for _, bad, active, depth in rows):
            out['paths'] = paths
        print(json.dumps(out))


def second():
    for n in range(3, 8):
        base = {k: graph(n,v)[0] for k,v in zip('ABC',(5,13,69))}
        legal = graph(n,5)[1]
        for names in product('ABC', repeat=n):
            full, pair = {}, {}
            for x in range(1 << n):
                mask = sum(1 << i for i,r in enumerate(names)
                           if x ^ (1 << i) in base[r][x])
                full[x], pair[x] = [], []
                m = mask
                while m:
                    full[x].append(x ^ m)
                    if m.bit_count() <= 2:
                        pair[x].append(x ^ m)
                    m = (m-1) & mask
            prediction = all((names[i-1] == 'B') != (names[i] == 'C')
                             for i in range(n))
            print(json.dumps([''.join(names),prediction,
                              inspect(pair,legal)[0],inspect(full,legal)[0]]))


if __name__ == '__main__':
    import sys
    {'first':first,'second':second}[sys.argv[1]]()

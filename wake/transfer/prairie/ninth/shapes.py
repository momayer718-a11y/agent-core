"""Homeomorphism types of subcubic graphs, with chain lengths as edge colors."""
from itertools import combinations_with_replacement, permutations


def cores(k):
    possible = list(combinations_with_replacement(range(k), 2))
    perm = list(permutations(range(k)))
    for entries in combinations_with_replacement(possible, 3*k//2):
        points = sum(entries, ())
        if any(points.count(i) != 3 for i in range(k)):
            continue
        reached = {0}
        for _ in range(k):
            for a,b in entries:
                if a in reached or b in reached:
                    reached.update((a,b))
        if len(reached) < k:
            continue
        sym = []
        for p in perm:
            image = tuple(sorted(tuple(sorted((p[i],p[j]))) for i,j in entries))
            if image < entries:
                break
            if image == entries:
                sym.append(p)
        else:
            yield entries, sym


def lengths(entries, left, word=()):
    if len(word) == len(entries):
        if left == 0:
            yield word
        return
    i,j = entries[len(word)]
    lo = 4 if i == j else 1
    if word and word[-1][:2] == (i,j):
        lo = max(lo, word[-1][-1])
    for size in range(lo, left-(len(entries)-len(word))+2):
        yield from lengths(entries, left-size, word+((i,j,size),))


def expand(k, word):
    counter = k
    edges = []
    for a,b,size in word:
        chain = (a, *range(counter, counter+size-1), b)
        counter += size-1
        edges.extend(tuple(sorted(pair)) for pair in zip(chain, chain[1:]))
    return tuple(sorted(edges))


def valid(edges):
    if len(edges) != len(set(edges)):
        return False
    adj = [set() for _ in range(1+max(max(e) for e in edges))]
    for u,v in edges:
        adj[u].add(v)
        adj[v].add(u)
    return not any(adj[u] & adj[v] for u,v in edges)


def catalog():
    graphs = {}
    for n in range(6,12):
        cycle = tuple(sorted([(0,n-1)]+[(i,i+1) for i in range(n-1)]))
        graphs[n, f'C{n:02d}'] = cycle
    for k in (2,4):
        for entries,sym in cores(k):
            for n in range(6,12):
                for word in lengths(entries, n+k//2):
                    if any(tuple(sorted((min(p[i],p[j]),max(p[i],p[j]),s)
                                        for i,j,s in word)) < word for p in sym):
                        continue
                    edges = expand(k, word)
                    if valid(edges):
                        label = '-'.join(f'{a}{b}{s:02d}' for a,b,s in word)
                        assert (n,label) not in graphs
                        graphs[n,label] = edges
    return sorted((n,key,e) for (n,key),e in graphs.items())

"""Second graph inventory. Grow by paths and pendant rings rather than suppressing chains."""
from collections import Counter
from itertools import combinations


def parse(n,label):
    if label.startswith('C'):
        assert int(label[1:])==n
        return {(i,(i+1)%n) for i in range(n)}
    segments = [(int(s[0]),int(s[1]),int(s[2:])) for s in label.split('-')]
    index = max(b for a,b,h in segments)+1
    edges = set()
    for a,b,h in segments:
        last = a
        for _ in range(h-1):
            edges.add((last,index))
            last = index
            index += 1
        edges.add((last,b))
    assert index==n
    return edges


def neighbors(n,edges):
    links = [set() for i in range(n)]
    for a,b in edges:
        assert a!=b and b not in links[a]
        links[a].add(b)
        links[b].add(a)
    return tuple(frozenset(ns) for ns in links)


def label(adj):
    # Invariant partition refinement with exhaustive branching on remaining ties.
    def refine(parts):
        while True:
            finer = []
            for cell in parts:
                buckets = {}
                for v in cell:
                    key = tuple(len(h & adj[v]) for h in parts)
                    buckets.setdefault(key,set()).add(v)
                finer.extend(buckets[k] for k in sorted(buckets))
            if len(finer)==len(parts):
                break
            parts = finer
        for i,cell in enumerate(parts):
            if len(cell)>1:
                return min(refine(parts[:i]+[{u},cell-{u}]+parts[i+1:]) for u in cell)
        order = [next(iter(c)) for c in parts]
        return tuple(sum(1<<k for k,b in enumerate(order) if b in adj[a]) for a in order)
    return refine([set(range(len(adj)))])


def expand(n,edges):
    free = [j for j,ns in enumerate(neighbors(n,edges)) if len(ns)==2]
    for a,b in combinations(free,2):
        for extra in range(12-n):
            seq = [a,*range(n,n+extra),b]
            candidate = edges+list(zip(seq,seq[1:]))
            if extra==0 and any({u,v}=={a,b} for u,v in edges):
                continue
            adj = neighbors(n+extra,candidate)
            if all(not (adj[u] & adj[v]) for u,v in candidate):
                yield n+extra,candidate
    for a in free:
        for ring in range(4,12-n):
            for bridge in range(1,13-n-ring):
                stop = n+ring+bridge-2
                chain = [a,*range(n,stop+1),n+bridge-1]
                yield stop+1, edges+list(zip(chain,chain[1:]))


def inventory():
    items = [(n,[(i,(i+1)%n) for i in range(n)]) for n in range(4,12)]
    seen = set()
    for round_no in range(3):
        following = []
        for n,edges in items:
            adj = neighbors(n,edges)
            assert n<=11 and len(edges)==n+round_no
            assert all(2<=len(nei)<=3 for nei in adj)
            key = label(adj)
            if key in seen:
                continue
            seen.add(key)
            if round_no<2:
                following.extend(expand(n,edges))
        items = following
    return {key for key in seen if len(key)>=6}


def confirm(rows):
    pending = inventory()
    assert len(pending)==len(rows)==229
    graphs = []
    for i,row in enumerate(rows):
        n = int(row['n'])
        edges = parse(n,row['shape'])
        adj = neighbors(n,edges)
        assert int(row['id'])==i and int(row['edges'])==len(edges)
        pending.remove(label(adj))
        graphs.append(adj)
    assert not pending
    return graphs


if __name__=='__main__':
    print(Counter(len(k) for k in inventory()))

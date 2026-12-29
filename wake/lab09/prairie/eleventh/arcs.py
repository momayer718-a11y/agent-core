"""Collapse unobserved stretches to capacities. Traverse every boundary state."""
from functools import lru_cache
from itertools import combinations, product
import csv
import sys


LIMIT = 100_000


def gaps(n,S):
    return tuple(b-a for a,b in zip(S,S[1:]+(n,),strict=True))


def canonical(d):
    return min(d[i:]+d[:i] for i in range(len(d)))


def reachable(graph):
    seen = {0}
    stack = [0]
    while stack:
        for j in graph[stack.pop()]:
            if j not in seen:
                stack.append(j)
                seen.add(j)
    return len(seen)


def sector(d,states):
    index = {z:i for i,z in enumerate(states)}
    graph = []
    reverse = [[] for _ in states]
    for i,q in enumerate(states):
        out = {}
        for a,x in enumerate(q):
            if x and q[a-1]<d[a-1]:
                z = list(q)
                z[a] -= 1
                z[a-1] += 1
                v = index[tuple(z)]
                out[a] = v
                reverse[v].append(i)
        assert out
        graph.append(out)
    assert reachable(reverse)==reachable([r.values() for r in graph])==len(states)
    # Travel through all states. At this point each arc has visited its own extrema.
    start = states[0]
    smallest = sum(x-min(col) for x,col in zip(start,zip(*states)))
    largest = sum(x+a-max(col) for x,a,col in zip(start,d,zip(*states)))
    return graph,smallest,largest


def joint(left,right):
    # Explicit depth first search on all pairs, stopping on the first cycle.
    nr = len(right)
    if len(left)*nr>LIMIT:
        return '?'
    def successors(vertex):
        a,b = divmod(vertex,nr)
        row = right[b]
        for event,u in left[a].items():
            if event in row:
                yield u*nr+row[event]
    depth = [0]*(len(left)*nr)
    for start in range(len(depth)):
        if depth[start]:
            continue
        depth[start] = -1
        stack = [[start,successors(start),1]]
        while stack:
            u,nexts,height = stack[-1]
            v = next(nexts,None)
            if v is None:
                depth[u] = height
                stack.pop()
                if stack:
                    stack[-1][2] = max(stack[-1][2],height+1)
            elif depth[v]<0:
                return 'inf'
            elif depth[v]>0:
                stack[-1][2] = max(height,1+depth[v])
            else:
                depth[v] = -1
                stack.append([v,successors(v),1])
    return max(depth)


@lru_cache(None)
def analyze(d):
    n = sum(d)
    by_total = [[] for _ in range(n+1)]
    for q in product(*(range(c+1) for c in d)):
        by_total[sum(q)].append(q)
    graphs = {k:sector(d,by_total[k]) for k in range(1,n)}
    result = []
    for k,l in combinations(range(1,n),2):
        left,low_k,high_k = graphs[k]
        right,low_l,high_l = graphs[l]
        result.append((k,l,len(left)*len(right),low_k,high_k,low_l,high_l,
                       joint(left,right)))
    return result


def tables():
    data = [['n','sensors','K','L','pairs','min_K','max_K','min_L','max_L','guarantee']]
    summary = [['n','r','layouts','all_catalogues_different','cases','same_catalogue',
                'common_forever','finite','cut','max_finite','max_pairs']]
    for n in range(3,11):
        for r in range(1,n+1):
            t = [n,r,0,0,0,0,0,0,0,0,0]
            for extra in combinations(range(1,n),r-1):
                S = (0,*extra)
                t[2] += 1
                distinguish = True
                for row in analyze(canonical(gaps(n,S))):
                    k,l,size,_,hi,lo,_,g = row
                    data.append([n,''.join(map(str,S)),*row])
                    same = hi>=l and lo<=k
                    t[4] += 1
                    t[5] += int(same)
                    if same:
                        distinguish = False
                    t[10] = max(t[10],size)
                    if g=='inf':
                        t[6] += 1
                    elif g=='?':
                        t[8] += 1
                    else:
                        t[7] += 1
                        t[9] = max(t[9],g)
                t[3] += int(distinguish)
            summary.append(t)
    assert len(data)-1==29692
    return data,summary


if __name__=='__main__':
    csv.writer(sys.stdout,lineterminator='\n').writerows(tables()[int(sys.argv[1])])

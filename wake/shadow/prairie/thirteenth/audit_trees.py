"""Generate unlabelled directed trees by leaf extension, not a series recurrence."""
from csv import DictReader

from audit_panels import check, ints


def marks(n,arcs):
    adj = [[] for _ in range(n)]
    for a,b in arcs:
        adj[a].append((1,b))
        adj[b].append((-1,a))

    def rooted(x,avoid=-1):
        branches = []
        free = True
        for side,y in adj[x]:
            if y==avoid:
                continue
            sig,ok = rooted(y,x)
            branches.append((side,sig))
            free &= ok
        return tuple(sorted(branches)),free and len(set(branches))==len(branches)

    vertices = [rooted(i) for i in range(n)]
    signature = min(tag for tag,_ in vertices)
    rigid = len(set(tag for tag,_ in vertices))==n
    points = {tag for tag,ok in vertices if ok}
    pairs = set()
    for i,j in arcs:
        a,first = rooted(i,j)
        b,second = rooted(j,i)
        if first and second:
            pairs.add((a,b))
    return signature,rigid,len(points),len(pairs)


def inventory(limit):
    trees = [()]
    for n in range(1,limit+1):
        if n>1:
            new = {}
            for base in trees:
                for i in range(n-1):
                    for edge in [(i,n-1),(n-1,i)]:
                        arcs = base+(edge,)
                        key = marks(n,arcs)[0]
                        new.setdefault(key,arcs)
            trees = list(new.values())
        counts = [marks(n,a) for a in trees]
        yield n,sum(t[2] for t in counts),sum(t[3] for t in counts),sum(t[1] for t in counts)


def verify(data):
    catalogue = list(DictReader(data['trees']))
    pool = []
    for r,counts in zip(catalogue,inventory(len(catalogue)),strict=True):
        n,points,arcs,types = counts
        pool.extend([n]*types)
        check(ints(r,'size rooted edge_marked unrooted total_vertices')==
              (n,points,arcs,types,sum(pool)),'tree inventory')
    # For each number k choose k different shapes with least total size.
    best = [0]+[sum(pool)+1]*len(pool)
    for i,weight in enumerate(pool):
        for j in range(i+1,0,-1):
            best[j] = min(best[j],best[j-1]+weight)
    for n,r in zip(range(3,4097),DictReader(data['optimal']),strict=True):
        k = int(r['components'])
        check(best[k]<=n<best[k+1],'not a tight saving')
        check(ints(r,'n min_removed max_kept last_size used_at_last extra')==
              (n,n-k,n*(n-1)-n+k,pool[k-1],pool[:k].count(pool[k-1]),n-best[k]),
              'forest construction')
        if n<=6:
            successful = [int(b['removed']) for b in DictReader(data['budget'])
                          if int(b['n'])==n and int(b['full'])]
            check(min(successful)==n-k,'different finite optimum')
    print('Tree shapes and 4,094 optimum counts checked.',flush=True)

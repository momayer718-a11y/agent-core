"""Other checks via cut segments, labeled predecessors and backward lifetimes."""
from collections import Counter
from csv import DictReader
from itertools import product


def check(ok, message):
    if not ok:
        raise ValueError(message)


def csvline(*items):
    return ','.join(map(str,items))


def cut(n, base):
    """End codes below m stop at D, the next m stop at R, -1 is an endless segment.

    The extra terminal is added even for a graph without a reader. In that case
    remap the original drain from n to n+1 before calling this function.
    """
    m = 1<<n
    targets = [[(-1,0)]*m for _ in range(n)]
    targets += [[(m+s,0) for s in range(m)], [(s,0) for s in range(m)]]
    # Fill by backwards distance, so no path simulation is required.
    todo = {}
    for j in range(n):
        bit = 1 << (n-1-j)
        for s in range(m):
            t = base[2*j+int(bool(s&bit))]
            todo.setdefault((t,s^bit),[]).append((j,s))
    steps = [(j,s) for j in (n,n+1) for s in range(m)]
    for t,y in steps:
        code,length = targets[t][y]
        for j,s in todo.get((t,y),()):
            targets[j][s] = code,length+1
            steps.append((j,s))
    return targets


def routes(n,tap,links,parts,cached=False):
    m = 1<<n
    f = [[],[]]
    reads = [[],[]]
    longest = 0
    selected = 0 if tap<0 else (1 << (n-1-tap))
    for i in (0,1):
        for tag,dist in parts[i]:
            observed = 0
            k = 0
            used = 0
            while tag>=m:
                s = tag-m
                if used >> s & 1:
                    tag = -1
                    break
                used |= 1<<s
                choice = int(bool(s & selected))
                observed |= 1<<choice
                if not k or not cached:
                    feed = links[2*n+choice]
                tag,length = parts[feed][s]
                dist += length+1
                k += 1
            f[i].append(tag)
            reads[i].append((k,observed==3))
            if dist>longest:
                longest=dist
    return f,reads,longest


def history(f):
    size = len(f[0])
    attained = {0}
    fronts = [0]
    blocked = False
    for u in fronts:
        for g in f:
            if g[u]<0:
                blocked = True
            elif g[u] not in attained:
                attained.add(g[u])
                fronts.append(g[u])
    labels = [0]*size
    for u in attained:
        for i in (0,1):
            if f[i][u]>=0:
                labels[f[i][u]] |= i+1
    return attained,blocked,labels


def local_bit(n,labels):
    first = labels.index(1)
    second = labels.index(2)
    candidates = first ^ second
    for s,x in enumerate(labels):
        if x:
            candidates &= ~(s ^ (first if x==1 else second))
    return int(candidates!=0)


def structure(n, tap, links):
    if tap<0:
        return -1,-1
    # Treat R as a boundary, starting at each of its destinations.
    can = [1<<i for i in range(n+2)]
    for _ in range(n):
        can = [can[i] | can[links[2*i]] | can[links[2*i+1]] for i in range(n)] + can[n:]
    seen = can[links[-1]] | can[links[-2]]
    return (seen >> tap) & 1, (seen >> n) & 1


def first(data):
    summary = [data['census'][0]]
    minima = [data['minima'][0]]
    for n,r in product((2,3),(0,1)):
        counts = Counter()
        witness = {}
        best = None
        m = n+1+r
        for base in product(range(m),repeat=2*n):
            partial = cut(n,base if r else tuple(j if j<n else n+1 for j in base))
            for ports in (product(range(m),repeat=2) if r else [()]):
                links = base+ports
                for tap in (range(n) if r else [-1]):
                    f,_,longest = routes(n,tap,links,partial)
                    key = structure(n,tap,links)
                    if -1 in f[0] or -1 in f[1]:
                        key += (0,-1,-1,-1,-1,-1)
                    else:
                        sources,_,labels = history(f)
                        last = 3 not in labels
                        local = local_bit(n,labels) if last else 0
                        if last:
                            candidate = (longest,tap,links)
                            if best is None or candidate<best:
                                best = candidate
                        # For each arrival count of ones, collect distinct endpoints.
                        by_ones = [{0}]
                        ordered = whole = 0
                        for length in range(1,(1<<n)+2):
                            nxt = [set() for _ in range(length+1)]
                            for j,layer in enumerate(by_ones):
                                for s in layer:
                                    nxt[j].add(f[0][s])
                                    nxt[j+1].add(f[1][s])
                            by_ones = nxt
                            if length==2:
                                immediate = int(len(nxt[1])>1)
                            if length<=n and len(set.union(*nxt))==1<<length:
                                whole = length
                            if any(len(layer)>1 for layer in nxt):
                                ordered = 1
                            if length>=n and ordered:
                                break
                        key += (1,immediate,ordered,int(last),local,whole)
                    counts[key] += 1
                    if key not in witness or (tap,links)<witness[key]:
                        witness[key] = tap,links
        for key in sorted(counts):
            t,edges = witness[key]
            summary.append(csvline(n,r,*key,counts[key],t,''.join(map(str,edges))))
        val,t,edges = best or ('','',())
        minima.append(csvline(n,r,sum(v for k,v in counts.items() if k[-3]==1),
                              val,t,''.join(map(str,edges))))
        print('Cut-segment classification:', n,r,sum(counts.values()),flush=True)
    check(summary==data['census'] and minima==data['minima'],'initial classifications')


def backwards_delay(f):
    # Maximum length of a path ending at each state, infinite if fed by a cycle.
    n = len(f[0])
    degree = [0]*n
    height = [0]*n
    for layer in f:
        for v in layer:
            degree[v]+=1
    queue = [i for i in range(n) if not degree[i]]
    for u in queue:
        for layer in f:
            v = layer[u]
            height[v] = max(height[v],height[u]+1)
            degree[v]-=1
            if not degree[v]:
                queue.append(v)
    for i in range(n):
        if degree[i]:
            height[i]=n
    longest = max((min(height[u],height[v]) for u in range(n) for v in range(n)
                   if f[0][u]==f[1][v]), default=-1)
    return -1 if longest==n else longest+1


def suffix(n,f,sources):
    prev = dict.fromkeys(sources,0)
    for k in range(1,n+1):
        now = {}
        for s,old in prev.items():
            for j,layer in enumerate(f):
                code = 2*old+j
                if now.setdefault(layer[s],code)!=code:
                    return k-1
        prev = now
    return n


def all_rows(data):
    second = Counter()
    third = Counter()
    examples = {}
    cases = {}
    for row, trace in zip(DictReader(data['retention']),DictReader(data['revisit']),strict=True):
        n,tap,code = int(row['n']),int(row['tap']),row['links']
        links = tuple(map(int,code))
        pieces = cut(n,links[:2*n])
        f,reads,_ = routes(n,tap,links,pieces)
        sources,blocked,labels = history(f)
        check(not blocked and 3 not in labels and min(map(min,f))>=0,'retention')
        seen = [parts[u] for u in sources for parts in reads]
        least,most = min(seen)[0],max(seen)[0]
        clear = int(labels.count(1)==labels.count(2)==1)
        robust = int(not set(f[0]).intersection(f[1]))
        metrics = (*structure(n,tap,links),least,most,local_bit(n,labels),
                   clear,robust,suffix(n,f,sources))
        check(list(row.values())[3:]==list(map(str,metrics)),'retention details')
        second[n,*metrics]+=1
        examples.setdefault((n,*metrics),(tap,code))
        g,_,_ = routes(n,tap,links,pieces,True)
        _,hangs,kinds = history(g)
        status = 'hang' if min(map(min,g))<0 else ('lose' if 3 in kinds else 'keep')
        outcomes = (backwards_delay(f),most,int(any(x[1] for x in seen)),status,int(hangs))
        check(list(trace.values())==list(map(str,(n,tap,code,*outcomes))),'warmup and cache')
        third[n,*outcomes]+=1
        cases.setdefault((n,*outcomes),(tap,code))
    for k,counter,firsts in [('strata',second,examples),('effects',third,cases)]:
        lines = [csvline(*key,counter[key],*firsts[key]) for key in sorted(counter)]
        check(lines==data[k][1:],'grouped results '+k)
    print('All',sum(second.values()),'retention and revisit rows agree.',flush=True)

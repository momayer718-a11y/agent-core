"""Parallel sets of wirings in integer bits. Single process and no sampling."""
from collections import Counter
from itertools import product
from pulse import pattern, transition


def columns(n):
    # Put four switch wires, the observed index and the reader outlets in a bit index.
    base = n+2
    dimensions = [base]*4 + [n,base,base]
    count = n*base**6
    all_graphs = (1 << count)-1
    selectors = []
    width = count
    for size in dimensions:
        width //= size
        low = ((1 << width)-1)*(all_graphs // ((1 << (width*size))-1))
        selectors.append([low << (j*width) for j in range(size)])
    return all_graphs, selectors


def unpack(n, block, k):
    a = []
    for r in (n+2,n+2,n,n+2,n+2,n+2,n+2):
        k,v = divmod(k,r)
        a.append(v)
    if k:
        raise ValueError('bad bit index')
    tail = a[::-1]
    return tail[4], block+tuple(tail[:4]+tail[5:])


def template(n):
    whole, col = columns(n)
    bases = n+2
    states = 1 << n
    gate = n*states
    sink = gate+states
    moving = {}
    for u in (n-2,n-1):
        for s in range(states):
            which = 2*(u-(n-2))+(s>>u & 1)
            moving[u*states+s] = [(j*states + (s ^ (1 << u)),mask)
                                  for j,mask in enumerate(col[which])]
    for s in range(states):
        reads_one = sum(col[4][i] for i in range(n) if (s>>i)&1)
        moving[gate+s] = [(j*states+s, (col[5][j] & (whole ^ reads_one)) |
                           (col[6][j] & reads_one)) for j in range(bases)]
    return whole,moving,sink,states


def direct(n, block, template):
    whole,moving,sink,size = template
    edges = [None]*sink
    for i in range(n-2):
        for s in range(size):
            dest = block[2*i + (s>>i & 1)]
            edges[i*size+s] = [(dest*size + (s ^ (1 << i)),None)]
    for j,row in moving.items():
        edges[j] = row
    # Start both commands in state zero. Every new endpoint can start either next command.
    seen = [[0]*(sink+size) for _ in range(2)]
    batch = {(0,0):whole, (1,size):whole}
    alive = whole
    while batch and alive:
        later = {}
        for (x,u), bits in batch.items():
            bits &= alive & ~seen[x][u]
            if not bits:
                continue
            seen[x][u] |= bits
            if u>=sink:
                alive &= ~(bits & seen[1-x][u])
                for key in ((0,u-sink),(1,u-sink+size)):
                    later[key] = later.get(key,0) | bits
            else:
                for v, selector in edges[u]:
                    take = bits if selector is None else bits & selector
                    if take:
                        key = x,v
                        later[key] = later.get(key,0) | take
        batch = later
    # A nonterminating route can survive the first test. Prove termination separately.
    survivors = alive.bit_count()
    if not alive:
        return survivors, 0
    parents = [[] for _ in range(sink+size)]
    for u,row in enumerate(edges):
        for v,selector in row:
            parents[v].append((u,selector))
    finishes = [0]*sink
    batch = {sink+s:alive for s in range(size)}
    while batch:
        later = {}
        for v,bits in batch.items():
            for u,selector in parents[v]:
                take = bits if selector is None else bits & selector
                if take:
                    # Each deterministic state hits the exit at one exact distance.
                    finishes[u] |= take
                    later[u] = later.get(u,0) | take
        batch = later
    for mask in finishes[:2*size]:
        alive &= mask
        if not alive:
            break
    return survivors, alive


def inspect(n,tap,links):
    maps = [[],[]]
    visits = {}
    for x,s in product(range(2),range(1 << n)):
        end,steps = transition(n,tap,links,s,x)
        if end is None:
            raise ValueError('nonterminating survivor')
        maps[x].append(end)
        u,t,h = x,s,0
        for _ in range(steps):
            if u==n:
                h += 1
                u = links[2*u + (t>>tap & 1)]
            else:
                u,t = links[2*u + (t>>u & 1)], t ^ (1<<u)
        if u!=n+1 or t!=end:
            raise ValueError('replay')
        visits[x,s] = h
    reachable = {0}
    while True:
        images = [{f[s] for s in reachable} for f in maps]
        enlarged = reachable | images[0] | images[1]
        if enlarged==reachable:
            break
        reachable = enlarged
    if not images[0].isdisjoint(images[1]):
        raise ValueError('false positive')
    local = any(len({(s >> j & 1) ^ x for x in range(2) for s in images[x]})==1
                for j in range(n))
    clear = len(images[0])==len(images[1])==1
    robust = set(maps[0]).isdisjoint(maps[1])
    depth = 1
    for k in range(2,n+1):
        images = [{f[s] for s in group} for f in maps for group in images]
        if len(set.union(*images))==sum(map(len,images)):
            depth = k
    counts = [h for (_,s),h in visits.items() if s in reachable]
    return (*pattern(n,tap,links), min(counts), max(counts),
            int(local),int(clear),int(robust),depth)


def per_size(n,verbose=False):
    prepared = template(n)
    blocks = (n+2)**(2*n-4)
    tested = blocks * prepared[0].bit_length()
    no_collision = 0
    wins = {}
    for j, block in enumerate(product(range(n+2),repeat=2*n-4)):
        uncut,mask = direct(n,block,prepared)
        no_collision += uncut
        while mask:
            low = mask & -mask
            tap,links = unpack(n,block,low.bit_length()-1)
            wins[tap,links] = inspect(n,tap,links)
            mask -= low
        if verbose and (j+1)%108==0:
            print('switches',n,'blocks',j+1,'of',blocks,'accepted',len(wins),flush=True)
    return (n,tested,tested-no_collision,no_collision-len(wins),len(wins)),wins


def experiment(verbose=False):
    key = 'to_bit,returns,min_reads,max_reads,local,clear,robust,depth'
    counts = ['n,tested,collision,no_collision_but_stuck,last']
    results = ['n,tap,links,'+key]
    groups = ['n,'+key+',count,tap,links']
    for n in (3,4):
        row,wins = per_size(n,verbose)
        counts.append(','.join(map(str,row)))
        first = {}
        for (tap,links),values in sorted(wins.items()):
            code = ''.join(map(str,links))
            results.append(','.join(map(str,(n,tap,code,*values))))
            first.setdefault(values,(tap,code))
        freq = Counter(wins.values())
        for values in sorted(freq):
            groups.append(','.join(map(str,(n,*values,freq[values],*first[values]))))
    return {'stages':counts,'retention':results,'strata':groups}


if __name__ == '__main__':
    from pathlib import Path
    for stem, rows in experiment(True).items():
        Path(stem+'.csv').write_text('\n'.join(rows)+'\n')

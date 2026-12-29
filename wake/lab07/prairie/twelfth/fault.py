"""Exact normal and post-deflection graphs. No chosen target in normal transitions."""
from collections import deque
from plate import ABC, ORDERS, compact, rows, decide, read, table
from brush import Device, HEADER, ready, key, pieces

MAX_NODES = 200000


def panels():
    g = 0
    for s in ready():
        for d in range(1,1+int(s['R'])):
            g += 1
            yield g,key(s),d
    assert g==189


def streams(name):
    from plate import HERE
    i = 1
    while (HERE/f'{name}{i}.tsv').exists():
        yield from read(name+str(i))
        i += 1
    assert i>1


def flip(r,c):
    return ''.join(c if i==r else r if i==c else i for i in ABC)


def clock(last,n,r):
    return r,1+n if r==last else 1


def routes(last,n,d):
    return ABC.replace(last,'') if n==d else ABC


def split(g):
    # Two-pass component decomposition, iterative for long paths.
    back = {v:[] for v in g}
    for v,out in g.items():
        for x in out.values():
            back[x].append(v)
    done = set()
    order = []
    for v in g:
        if v in done:
            continue
        todo = [(v,iter(g[v].values()))]
        done.add(v)
        while todo:
            v,edges = todo[-1]
            for x in edges:
                if x not in done:
                    done.add(x)
                    todo.append((x,iter(g[x].values())))
                    break
            else:
                order.append(v)
                todo.pop()
    found = set()
    for v in reversed(order):
        if v in found:
            continue
        found.add(v)
        block = [v]
        for x in block:
            for y in back[x]:
                if y not in found:
                    found.add(y)
                    block.append(y)
        if len(block)>1 or v in g[v].values():
            yield frozenset(block)


def short(g,start,target,allowed):
    todo = [start]
    paths = {start:''}
    for x in todo:
        if x==target:
            return paths[x]
        for r,y in g[x].items():
            if y in allowed and y not in paths:
                paths[y] = paths[x]+r
                todo.append(y)
    raise AssertionError('unreachable inside component')


def example_loop(g,start,block,fair):
    run = ''
    pos = start
    if fair:
        for a in ABC:
            site = min(x for x in block if g[x].get(a) in block)
            run += short(g,pos,site,block)+a
            pos = g[site][a]
    else:
        a = next(r for r in g[pos] if g[pos][r] in block)
        run,pos = a,g[pos][a]
    return run+short(g,pos,start,block)


class Bound(Exception):
    pass


class Graph:
    def __init__(self,k,d):
        self.k,self.d = k,d
        self.nodes,self.ids,self.g,self.lookup = [],{},[],{}
        self.add(k.start(),'-',0)

    def add(self,h,last,n):
        s = h,last,n
        if s not in self.ids:
            if len(self.nodes)==MAX_NODES:
                raise Bound
            self.ids[s] = len(self.nodes)
            self.nodes.append(s)
        return self.ids[s]

    def state(self,x):
        h,r,n = self.nodes[x]
        return compact(h),r,n,rows(h)

    def next_node(self,x,r,c):
        h,last,n = self.nodes[x]
        z = h,r,c
        if z not in self.lookup:
            self.lookup[z] = self.k.produce(h,r,c)
        return self.add(self.lookup[z],*clock(last,n,r))

    def close(self):
        for x in range(len(self.g),len(self.nodes)):
            self.open(x)
        while len(self.g)<len(self.nodes):
            self.open(len(self.g))

    def open(self,x):
        h,last,n = self.nodes[x]
        out = {}
        for r in routes(last,n,self.d):
            c = decide(h,r)
            out[r] = None if c=='-' else self.next_node(x,r,c)
        self.g.append(out)

    def explore(self):
        self.close()
        self.clean = len(self.nodes)
        good = dict(enumerate(self.g))
        self.origins = {0:''}
        self.cyclic = {v for block in split(good) for v in block}
        for x,out in good.items():
            assert self.state(x)[3]==ABC
            for r,y in out.items():
                assert y is not None
                self.origins.setdefault(y,self.origins[x]+r)
        assert len(self.origins)==self.clean
        self.shocks = []
        for x,out in good.items():
            for r,y in out.items():
                for c in ABC.replace(r,''):
                    z = self.next_node(x,r,c)
                    self.shocks.append((x,r,c,y,z))
        self.close()
        self.invariant()
        assert all(self.fixed[x]==ABC for x in good)

    def invariant(self):
        # Greatest closed sets of states with the same complete permutation.
        label = [rows(h) for h,last,n in self.nodes]
        self.fixed = {x:p for x,p in enumerate(label) if p in ORDERS}
        back = [[] for _ in label]
        erase = deque()
        for x,p in self.fixed.items():
            for y in self.g[x].values():
                if self.fixed.get(y)!=p:
                    erase.append(x)
                else:
                    back[y].append(x)
        while erase:
            x = erase.popleft()
            if self.fixed.pop(x,None) is not None:
                erase.extend(back[x])
        self.transient = {x:{r:y for r,y in edges.items() if y is not None and y not in self.fixed}
                          for x,edges in enumerate(self.g) if x not in self.fixed}
        self.endless = {}
        self.fair = set()
        for block in split(self.transient):
            labels = {a for x in block for a,y in self.g[x].items() if y in block}
            if len(labels)==3:
                self.fair.update(block)
            for x in block:
                self.endless[x] = block
        self.ranks = {x:0 for x in self.fixed}

    def rank(self,start):
        # Max additional beads before a fixed set or tie, for acyclic continuations.
        todo = [start]
        while todo:
            x = todo[-1]
            if x in self.ranks:
                todo.pop()
                continue
            missing = [y for y in self.g[x].values() if y is not None and y not in self.ranks]
            if missing:
                todo.append(missing[0])
            else:
                self.ranks[x] = 1+max(self.ranks.get(y,0) for y in self.g[x].values())
        return self.ranks[start]

    def outcomes(self,z):
        paths = {z:''}
        queue = [z]
        target = {}
        loops = [None,None]
        for x in queue:
            word = paths[x]
            if x in self.fixed:
                target.setdefault(self.fixed[x],word or '.')
                continue
            if x in self.endless:
                if loops[0] is None:
                    loops[0] = word+'|'+example_loop(self.g,x,self.endless[x],False)
                if x in self.fair and loops[1] is None:
                    loops[1] = word+'|'+example_loop(self.g,x,self.endless[x],True)
            for r,y in self.g[x].items():
                if y is None:
                    target.setdefault('tie',word+r)
                elif y not in paths:
                    paths[y] = word+r
                    queue.append(y)
        rank = '-' if loops[0] else self.rank(z)
        return target,loops,rank


def cases(g,k,d):
    graph = Graph(k,d)
    try:
        graph.explore()
    except Bound:
        return (g,*k,d,'cut',len(graph.nodes),*('-'*10)),[],[],[]
    original = [(g,x,*graph.state(x),word or '.',int(x in graph.cyclic))
                for x,word in graph.origins.items()]
    paths,after,hits = {},[],[]
    for x,r,c,y,z in graph.shocks:
        if z not in paths:
            target,loops,rank = paths[z] = graph.outcomes(z)
            after.append((g,z,*graph.state(z),graph.fixed.get(z,'-'),
                          *(target.get(t,'-') for t in (*ORDERS,'tie')),
                          *(s or '-' for s in loops),rank))
        target,loops,rank = paths[z]
        mirror = flip(r,c)
        stable = set(target)-{'tie'}
        hits.append((g,x,r,c,y,z,int(x==0),int(x in graph.cyclic),
                     int(ABC in stable),int(mirror in stable),int(bool(stable-{ABC,mirror})),
                     int('tie' in target),int(len(target.get('tie','--'))==1),
                     int(loops[0] is not None),int(loops[1] is not None),
                     int(set(target)=={mirror} and not loops[0]),
                     int(graph.fixed.get(z)==mirror)))
    info = (g,*k,d,'ok',len(graph.nodes),sum(map(len,graph.g)),graph.clean,len(graph.cyclic),
            len(graph.fixed),len(graph.endless),len(graph.fair),len(hits),len(after),
            sum(e[-2] for e in hits),sum(e[-1] for e in hits))
    return info,original,after,hits


def tables():
    summary,before,after,hits = [],[],[],[]
    for g,k,d in panels():
        counts,x,y,z = cases(g,k,d)
        summary.append(counts)
        before.extend(x)
        after.extend(y)
        hits.extend(z)
    out = {'graphs.tsv':table('g '+HEADER+' D status nodes arcs initial recurrent stable unresolved fair '
                              'forced distinct must instant',summary)}
    out.update(pieces('before','g x h last run rows word recurrent',before))
    out.update(pieces('after','g z h last run rows fixed to012 to021 to102 to120 to201 to210 tie loop fair rank',after))
    out.update(pieces('faults','g x r c y z fresh recurrent old swap other tie nextTie loop fair must instant',hits))
    return out

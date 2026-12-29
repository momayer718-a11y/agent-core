"""Charge redirection experiments. Only the comparison harness sees the reference."""
from collections import namedtuple
from functools import cache
from itertools import permutations
from channels import Trace, loop, table
from cargo import (Bed, Block, LOSS, NAMES, ORDER, ZERO, available, choose,
                   coating, dawn, label, mixing, profile, rows, service, verdict)

HEADER = "n t source C"
NMAX, EMAX = 200000,2000000
SHUFFLES = list(permutations(range(5)))
Case = namedtuple('Case','key bed m t mode u w')


def chosen():
    selected = [row for row in rows('exam') if set(row['bits'])=={'7'}]
    keep = {r['n'] for r in selected}
    blocks = {row['n']:row for row in rows('grid') if row['n'] in keep}
    for item in selected:
        n,t,source,c = item['n'],int(item['t']),item['source'],int(item['C'])
        row = blocks[n]
        m = row['m']
        b = Block(int(n),int(row['H']),int(row['q']),ORDER.index(row['chain']),
                  LOSS.index(tuple(map(int,row['wear']))),m,int(row['k']))
        bed,h,mode = Bed(b),dawn(b)[1],(source,c)
        u,w = bed.walk(h,t),bed.walk(h,t,mode)
        assert u.moves[0]==w.moves[0]==m and u.states[:2]==w.states[:2]
        assert verdict(profile(w,m))=='Y' and len(loop(w))==len(item['bits'])
        yield Case((b.n,t,*mode),bed,m,t,mode,u,w)


def nextday(w,j):
    return j+1 if j+1<len(w.states) else w.start


def mask(h):
    return tuple(int(x>0) for x in h)


def menu(h,t):
    a,b,c,d,e = h
    return (10*(a+c) if a*c else None,10*(b+d)+1 if b*d else None,10*(e+t)+5 if e else None)


def closed(bed,h,t):
    # Closing the low outlet leaves a single fixed potential. All edge
    # gradients vanish, including on internally connected days.
    seen,moves = {},[]
    while h not in seen:
        seen[h] = len(moves)
        moves.append(choose(h,t))
        h = bed.settle(h,moves[-1],ZERO)
    return Trace(tuple(seen),''.join(moves),seen[h])


def prefix(c):
    key,bed,m,t,mode,u,w = c
    plug = closed(bed,w.states[0],t)
    assert plug==u
    flows = [mixing(mask(h),*mode).water for h in u.states]
    assert not flows[0] and flows[1] and all(bool(v)==service(h) for v,h in zip(flows,u.states))
    absent = bed.walk(w.states[0],t,mode,ban=m)
    assert not any(map(service,absent.states))
    controls = (*key,len(plug.states),plug.start,sum(bool(v) for v in flows),sum(flows),
                len(absent.states),absent.start)
    first = nextday(w,1)
    records = []
    for j,h in enumerate(w.states):
        rest = bed.walk(h,t)
        p = profile(rest,m)
        records.append((*key,j,label(h),int(j==first),int(j>=w.start),rest.start,*p,verdict(p)))
    return controls,records


def fixed(c,order):
    key,bed,m,t,mode,u,w = c
    h,j = w.states[0],0
    seen,moves = {},[]
    never = [True]*7
    while (j,h) not in seen:
        if len(seen)==NMAX:
            return (*key,label(order),NMAX,'-',*('-'*7),'cut')
        seen[j,h] = len(moves)
        real = w.states[j]
        leg = choose(h,t)
        moves.append(leg)
        ink = coating(real,mode)
        push = tuple(ink[k] for k in order)
        assert sum(ink)==sum(push)
        target = bed.settle(h,leg,push)
        ref = w.states[nextday(w,j)]
        gain = sum(target)-sum(bed.settle(h,leg))
        expected = sum(ref)-sum(bed.settle(real,w.moves[j]))
        for q,same in enumerate((ink==push,all(not v or h[k] for k,v in enumerate(push)),
                                 expected==gain,sum(target)==sum(ref),mask(target)==mask(ref),
                                 leg==w.moves[j],target==ref)):
            never[q] &= bool(same)
        h,j = target,nextday(w,j)
    trace = Trace(tuple(x for k,x in seen),''.join(moves),seen[j,h])
    if never[0]:
        assert trace==w and never[6]
    return (*key,label(order),len(seen),trace.start,*map(int,never),verdict(profile(trace,m)))


@cache
def options(ink):
    return tuple(sorted(set(permutations(ink))))


def on_wet(ink,h):
    return all(not x or y for x,y in zip(ink,h))


def single(c,kind,j):
    key,bed,m,t,mode,u,w = c
    h = w.states[j]
    ref = w.states[nextday(w,j)]
    paint = coating(h,mode)
    metric = [0]*6
    records,found = [],{}
    for varied in options(paint):
        if varied==paint:
            continue
        metric[0] += 1
        if not on_wet(varied,h):
            continue
        metric[1] += 1
        y = bed.settle(h,w.moves[j],varied)
        if y==ref:
            continue
        metric[2] += 1
        if sum(y)!=sum(ref):
            continue
        metric[3] += 1
        if mask(y)!=mask(ref):
            continue
        metric[4] += 1
        found.setdefault(y,[]).append(varied)
    for y,ways in sorted(found.items()):
        assert sum(y)==sum(ref) and mask(y)==mask(ref)
        same = int(choose(y,t)==choose(ref,t))
        prices = int(menu(y,t)==menu(ref,t))
        assert prices<=same
        trace = bed.walk(y,t,mode)
        p = profile(trace,m)
        records.append((*key,kind,j,label(h),label(paint),label(ref),label(y),
                        ','.join(map(label,ways)),same,prices,trace.start,*p,verdict(p)))
    metric[5] = len(found)
    return (*key,kind,j,*metric),records


def enumerate_graph(c):
    key,bed,m,t,mode,u,w = c
    nodes = [(0,w.states[0])]
    number = {nodes[0]:0}
    arcs = []
    total = 0
    for j,h in nodes:
        k = nextday(w,j)
        leg = choose(h,t)
        original = w.states[j]
        required = sum(w.states[k])
        same_base = sum(bed.settle(h,leg))==sum(bed.settle(original,w.moves[j]))
        outgoing = {}
        for ink in options(coating(original,mode)):
            if not on_wet(ink,h):
                continue
            y = bed.settle(h,leg,ink)
            if sum(y)!=required:
                continue
            # With equal next totals, matching net gains is equivalent to
            # matching both no-deposition next totals.
            level = 1+int(same_base)*(1+int(mask(y)==mask(w.states[k])))
            vertex = k,y
            if vertex not in number:
                if len(number)==NMAX:
                    return nodes,arcs,total,'points'
                number[vertex] = len(nodes)
                nodes.append(vertex)
            target = number[vertex]
            if target not in outgoing:
                if total==EMAX:
                    return nodes,arcs,total,'edges'
                outgoing[target] = level,ink
                total += 1
        arcs.append(outgoing)
    return nodes,arcs,total,''


def access(graph,start):
    # Returns a parent tree, in increasing distance from the seed set.
    prev = {a:None for a in start}
    todo = list(prev)
    for a in todo:
        for y in graph[a]:
            if y not in prev:
                todo.append(y)
                prev[y] = a
    return prev


def reverse(graph):
    rev = {a:[] for a in graph}
    for a,items in graph.items():
        for b in items:
            rev[b].append(a)
    return rev


def looping(graph):
    # Iterative finishing order, then components on the reversed graph.
    seen,finish = set(),[]
    for root in graph:
        if root in seen:
            continue
        seen.add(root)
        work = [(root,iter(graph[root]))]
        while work:
            a,out = work[-1]
            for b in out:
                if b not in seen:
                    work.append((b,iter(graph[b])))
                    seen.add(b)
                    break
            else:
                work.pop()
                finish.append(a)
    rev = reverse(graph)
    owner = {}
    cycles = set()
    for root in reversed(finish):
        if root in owner:
            continue
        friends = [root]
        owner[root] = root
        for a in friends:
            for b in rev[a]:
                if b not in owner:
                    owner[b] = root
                    friends.append(b)
        if len(friends)>1 or root in graph[root]:
            cycles.update(friends)
    assert len(owner)==len(graph)
    return cycles


def history(prev,a):
    path = []
    while a is not None:
        path.append(a)
        a = prev[a]
    return path[::-1]


def witness(key,level,kind,a,prev,g,nodes,arcs):
    back = access(g,[a])
    end = next(p for p in back if a in g[p])
    leading = history(prev,a)
    path = leading[:-1]+history(back,end)+[a]
    join = len(leading)-1
    assert path[join]==path[-1]
    stock = ','.join(label(nodes[p][1]) for p in path[:-1])
    allocation = ','.join(label(arcs[p][q][1]) for p,q in zip(path,path[1:]))
    return (*key,level,kind,join,stock,allocation)


def daily(c):
    key,bed,m,t,mode,u,w = c
    nodes,arcs,num,cut = enumerate_graph(c)
    counts,proofs = [],[]
    for level in range(1,4):
        if cut:
            counts.append((*key,level,cut,len(nodes),num,*('-'*9)))
            continue
        edges = [[k for k,(v,ink) in out.items() if v>=level] for out in arcs]
        prev = access(edges,[0])
        graph = {k:edges[k] for k in prev}
        cyc = looping(graph)
        live = set(access(reverse(graph),sorted(cyc)))
        off = {k for k in graph if nodes[k][1]!=w.states[nodes[k][0]]}
        gaps = {k for k in cyc if not service(nodes[k][1])}
        dry = {k for k in cyc if not available(nodes[k][1],m)}
        skip = {k for k in graph if choose(nodes[k][1],t)!=m}
        avoid = {k:[j for j in out if j in skip] for k,out in graph.items() if k in skip}
        unused = looping(avoid)
        assert len(live-off)==len(w.states) and len(cyc-off)==len(loop(w))
        counts.append((*key,level,'ok',len(graph),sum(map(len,graph.values())),
                       len(live),len(cyc),len(off),len(off&live),len(off&cyc),len(gaps),
                       len(dry),len(unused),int(bool(gaps or dry or unused))))
        for kind,hits in (('other',off&cyc),('gaps',gaps),('dry',dry),('unused',unused)):
            if hits:
                proofs.append(witness(key,level,kind,min(hits),prev,avoid if kind=='unused' else graph,nodes,arcs))
    return counts,proofs


def tables():
    ports,prefixes,static,sizes,changes,graphs,paths = [],[],[],[],[],[],[]
    for c in chosen():
        one,seq = prefix(c)
        ports.append(one)
        prefixes.extend(seq)
        static.extend(fixed(c,order) for order in SHUFFLES)
        for kind,js in [('first',[1]),('phase',range(c.w.start,len(c.w.states)))]:
            for j in js:
                info,rows_ = single(c,kind,j)
                sizes.append(info)
                changes.extend(rows_)
        stats,witnesses = daily(c)
        graphs.extend(stats)
        paths.extend(witnesses)
    assert len(ports)==236 and len(sizes)==236+1204
    return {name+'.tsv':table(HEADER+' '+cols,data) for name,cols,data in (
        ('ports','count start flowing discharged banned banStart',ports),
        ('prefix','j h once cycle start wet uses gaps length result',prefixes),
        ('fixed','order count start same onWet net total wet move state result',static),
        ('sizes','kind j options onWet different sameTotal sameWet unique',sizes),
        ('changes','kind j h paint real replaced ways move prices start wet uses gaps length result',changes),
        ('reach','level status vertices edges live cycle off viable recurrent gaps dry unused fail',graphs),
        ('proofs','level kind start inventory coating',paths))}

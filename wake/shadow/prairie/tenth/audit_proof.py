"""Finite stress tests for lemmas in PROOF.md. They do not prove the general case."""
from csv import DictReader
from itertools import product, combinations

from audit_tables import check, cut, routes
from witness import trace


def terminals(n, links, state, active):
    """Follow the last-used arrows, returning None for a directed cycle."""
    end = {}
    for start in active:
        u = start
        seen = set()
        while u<n:
            if u in seen:
                return None
            seen.add(u)
            u = links[2*u+1-((state>>(n-1-u)) & 1)]
        end[start] = u
    return end


def cut_tests(n):
    m = 1<<n
    graphs = good = forests = pairs = 0
    for edges in product(range(n+2),repeat=2*n):
        graphs += 1
        states = {s:terminals(n,edges,s,range(n)) for s in range(m)}
        states = {s:r for s,r in states.items() if r is not None}
        parts = cut(n,edges)
        check(bool(states)==all(tag>=0 for row in parts[:n] for tag,_ in row),
              'forest versus reachable boundary')
        if not states:
            continue
        good += 1
        forests += len(states)
        for i in range(n):
            posts = {parts[i][s][0]%m for s in states}
            check(posts==states.keys(),'permutation of forests')
            for s in states:
                via_r,t = divmod(parts[i][s][0],m)
                check(states[t][i]==n+1-via_r,'last arrow exit')
        for i,j in combinations(range(n),2):
            for s in states:
                a,t = divmod(parts[i][s][0],m)
                b,u = divmod(parts[j][t][0],m)
                c,v = divmod(parts[j][s][0],m)
                d,w = divmod(parts[i][v][0],m)
                check((u,a+b)==(w,c+d),'commutation with boundary count')
                pairs += 1
    return graphs,good,forests,pairs


def incoming_collision(n,links,tap,parts):
    """Build the common post-segment state from section 5, then invert."""
    m = 1<<n
    active = {0,1}
    for _ in range(n+1):
        active.update({links[2*i+j] for i in active if i<=n for j in (0,1)})
    check(n in active and n+1 in active,'missing fork or exit')
    active -= {n,n+1}
    # Choose all shortest paths to R before choosing any path to D.
    z = 0
    free = set(active)
    for sink in (n,n+1):
        marked = {sink}
        while True:
            span = {}
            for i in free:
                for j in (0,1):
                    if links[2*i+j] in marked:
                        span[i] = j
                        break
            if not span:
                break
            for i,j in span.items():
                z |= (1-j)<<(n-1-i)
            free.difference_update(span)
            marked.update(span)
    check(not free,'missing root')
    roots = terminals(n,links,z,active)
    check(roots and roots[0]==roots[1]==n,'two roots must be R')
    outcomes = []
    for i in (0,1):
        candidates = [s for s,(tag,_) in enumerate(parts[i])
                      if tag==m+z and terminals(n,links,s,active) is not None]
        check(len(candidates)==1,'inverse forest')
        s = candidates[0]
        pulse = trace(format(s,f'0{n}b'),i,links,(tap,))
        before = next(state for u,state,*_ in pulse.steps if u==n)
        check(int(before,2)==z and pulse.end is not None,'first hit or drain')
        outcomes.append(pulse.end)
    check(outcomes[0]==outcomes[1],'different final states')
    return active


def closed_classes(f):
    """Every minimal reachable forward cone is a closed communicating class."""
    def cone(s):
        seen = {s}
        todo = [s]
        for v in todo:
            for op in f:
                if op[v] not in seen:
                    todo.append(op[v])
                    seen.add(op[v])
        return frozenset(seen)
    all_sets = {cone(s) for s in cone(0)}
    return [c for c in all_sets if not any(other<c for other in all_sets)]


def retained(data):
    total = classes = 0
    for record in DictReader(data['retention']):
        n,tap = int(record['n']),int(record['tap'])
        links = tuple(map(int,record['links']))
        parts = cut(n,links[:2*n])
        active = incoming_collision(n,links,tap,parts)
        f,visits,_ = routes(n,tap,links,parts)
        components = closed_classes(f)
        check(components,'no terminal class')
        for group in components:
            check(all(terminals(n,links,s,active) is not None for s in group),
                  'terminal class outside forests')
            check(max(col[s][0] for col in visits for s in group)>=2,
                  'closed class with no second visit')
            # Check disjoint images in F x {0,1} before continuing from R.
            images = [{op[s][0] for s in group} for op in parts[:2]]
            check(images[0].isdisjoint(images[1]),'early merge in closed class')
            classes += 1
        total += 1
    return total,classes


def examples():
    # All words of length two are distinct. A third letter can erase the last.
    def small(word):
        state = '00'
        for letter in word:
            state = trace(state,int(letter),(1,3,2,3,1,3),(0,)).end
        return state
    check([small(w) for w in ('00','01','10','11')]==['01','10','11','00'],'fixed length')
    check(small('001')==small('010')=='00','lost last bit')
    # Check all entries in the two published transition tables.
    for code,states,posts in (
        ('23334042','000 101 010 111','101 010 101 010 111 000 111 000'),
        ('23324401','000 100 101 111','101 111 101 111 000 100 000 100')):
        links = tuple(map(int,code))
        out = []
        for s in states.split():
            for i in (0,1):
                p = trace(s,i,links,(2,))
                out.append(p.end)
                if code=='23324401':
                    check(p.end.count('1')%2==i and len(p.choices())<=2,'parity')
                    check(trace(s,i,links,(2,),True).steps==p.steps,'constant reads')
        check(out==posts.split(),'transition table')
    def run(code,state,i,cached=False):
        return trace(state,i,tuple(map(int,code)),(2,),cached)
    hold = '23324401'
    check(run(hold,'101',0).choices()=='11','second visit with no change')
    check(run(hold,'110',0).end==run(hold,'000',1).end=='111','unknown start')
    lose = '03021424'
    a = run(lose,'000',0)
    check(a.choices()=='01' and a.end=='011','fresh correction')
    check(run(lose,'001',0).end=='001' and run(lose,'001',1).end=='011','persistent ambiguity')
    for i in (0,1):
        s = run(lose,'000',i,True).end
        check(s==('010','000')[i] and run(lose,s,i,True).end=='000','cache merge')
    loop = '1204415223'
    b = run(loop,'0000',1)
    c = run(loop,'0000',1,True)
    check(b.choices()=='01' and b.end=='1011','fresh exit')
    check(c.end is None and len(c.steps)-c.loop==17 and c.steps[c.loop][:2]==(2,'1000'),
          'periodic cache')
    # Two stateless forks at 3 and 4 both read switch 2. Drain 5.
    links = (3,3,4,4,5,5,5,2,2,5)
    for s,i in product(range(8),(0,1)):
        pulse = trace(format(s,'03b'),i,links,(2,2))
        check(int(pulse.end[2])==i and len(pulse.choices())==1,'two-reader construction')


def colors(r):
    edges = list(combinations(range(r),2))
    limit = 0
    for labels in product((-1,0,1),repeat=len(edges)):
        incident = [(v,c) for edge,c in zip(edges,labels) if c>=0 for v in edge]
        if len(incident)==len(set(incident)):
            limit = max(limit,len(incident)//2)
    return limit


def verify(data):
    check([colors(i) for i in (1,2,3)]==[0,1,2],'incidence bound')
    examples()
    for n,expected in [(2,(256,216,512,512)), (3,(15625,12880,50000,150000))]:
        totals = cut_tests(n)
        check(totals==expected,'cut coverage')
        print('Cut graphs, rooted graphs, forests, commuting pairs:',n,totals,flush=True)
    hits = retained(data)
    check(hits==(14958,14958),'coverage of proof diagnostics')
    print('Inverse collisions and closed classes:',hits,flush=True)

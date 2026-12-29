"""Verify the graphs by direct reachability and mutual access."""
from collections import defaultdict
from audit import Wheel, rows, parts, full, same, kind, A, O

TESTS='EWRQ'


def allow(h,m):
    return ''.join(h[j] if m&(1<<j) else '.' for j in A)


def fit(y):
    # A gap of at least four angular units leaves everything in one closed semicircle.
    values=sorted({int(i) for i in y if i!='.'})
    gaps=[(j-i)%8 for i,j in zip(values,values[1:]+values[:1])]
    return len(values)>=3 and max(gaps)<=3


def ids(s):
    return [] if s=='-' else [int(y) for y in s.split(',')]


def find(arcs,start):
    visited=set()
    queue=list(start)
    for a in queue:
        if a not in visited:
            visited.add(a)
            queue.extend(arcs[a])
    return visited


def criteria(q,h):
    prefix,tail=q.run(h)
    good=h==O
    turns=kind(h) in ('1','S')
    restored=tail==[O]
    flags=''.join(p for p,v in zip(TESTS,(good,turns,restored,turns and restored)) if v)
    return len(prefix),len(tail),tail[0],flags or '-'


def topology(g,assessment,limit,fresh,allrows,initial,edges,register,loops):
    chosen={i for i,r in allrows.items() if assessment in r['test'] and
            int(r['mask']).bit_count()<=limit}
    adj={i:edges[i][fresh]&chosen for i in chosen}
    reach=find(adj,set(initial.values())&chosen)
    accesses={i:find(adj,adj[i]) for i in reach}
    recurrent={i for i in reach if i in accesses[i]}
    sustain={i for i in reach if accesses[i]&recurrent}
    heads=[m for m,i in initial.items() if i in sustain]
    sets=defaultdict(list)
    alternate=0
    backbone=0
    for i in recurrent:
        mine=tuple(sorted(j for j in accesses[i] if i in accesses[j]))
        sets[mine].append(i)
        yes=adj[i]&set(mine)
        alternate+=len(yes)>1
        backbone+=len(yes)
    assert all(set(c)==set(members) for c,members in sets.items())
    if limit==8:
        for ix,component in enumerate(sorted(sets)):
            for i in component:
                row=allrows[i]
                dest=loops.pop((g,assessment,fresh,ix,i))
                same(dest,'mask pins',row['mask'],row['pins'])
                assert sorted(ids(dest['within']))==sorted(adj[i]&set(component))
    r=register.pop((g,assessment,limit,fresh))
    same(r,'reached live links first components recurrent arcs flexible min',
         len(reach),len(sustain),sum(len(adj[v]&sustain) for v in sustain),len(heads),len(sets),
         len(recurrent),backbone,alternate,
         min((int(allrows[i]['mask']).bit_count() for i in recurrent),default='-'))
    assert ids(r['masks'])==sorted(heads)
    if assessment=='Q' and g!=14 and limit>=4:
        assert all(m.bit_count()==4 for m in heads)
        assert set(heads)==({85,170} if fresh or g==6 else {51,85,102,153,170,204})
        assert sustain==recurrent and not alternate
        assert all(len(c)==2 for c in sets)
    if limit==3:
        assert not sustain


def controls(q,m):
    active=allow(O,m)
    order=[]
    flags=set(TESTS)
    while active not in order:
        order.append(active)
        image=q.next(active)
        flags.intersection_update(criteria(q,image)[-1])
        active=allow(image,m)
        assert len(order)<=4096
    pos=order.index(active)
    return pos,len(order)-pos,active,''.join(k for k in TESTS if k in flags) or '-'


def relay(laws):
    summary={(int(r['g']),r['test'],int(r['max']),int(r['new'])):r for r in rows('support')}
    loops={(int(r['g']),r['test'],int(r['new']),int(r['component']),int(r['node'])):r
           for r in parts('loops')}
    groups={int(r['g']):r for r in rows('relay')}
    unchanging={(int(r['g']),int(r['mask'])):r for r in rows('fixed')}
    graph=defaultdict(dict)
    for r in parts('network'):
        g,i=map(int,(r['g'],r['node']))
        assert i not in graph[g]
        graph[g][i]=r
    assert set(graph)=={5,6,7,14}
    for g,vertices in graph.items():
        machine=Wheel(laws[g])
        keys={(int(r['mask']),r['pins']):i for i,r in vertices.items()}
        assert len(keys)==len(vertices)
        actions=0
        edges={}
        first={}
        for m in range(256):
            h=allow(O,m)
            i=keys[m,h] if fit(h) else -1
            first[m]=i
            full(unchanging.pop((g,m)),g,m,i,*controls(machine,m))
        for (m,h),i in keys.items():
            assert fit(h) and allow(h,m)==h
            p=machine.next(h)
            row=vertices[i]
            same(row,'image kind freeStart period settled test',p,kind(p),*criteria(machine,p))
            ok=set()
            novel=set()
            excluded=0
            for mask in range(256):
                if mask&m:
                    continue
                actions+=1
                y=allow(p,mask)
                if not fit(y):
                    excluded+=1
                    continue
                ok.add(keys[mask,y])
                if not (set(y)&set(h)-{'.'}):
                    novel.add(keys[mask,y])
            assert int(row['excluded'])==excluded
            assert sorted(ids(row['children']))==sorted(ok) and sorted(ids(row['new']))==sorted(novel)
            edges[i]=ok,novel
        assert set(vertices)==find({k:d[0] for k,d in edges.items()},set(first.values())-{-1})
        full(groups.pop(g),g,len(vertices),actions,*(sum(len(d[j]) for d in edges.values()) for j in (0,1)))
        for test in TESTS:
            for limit in (3,4,5,8):
                for fresh in (0,1):
                    topology(g,test,limit,fresh,vertices,first,edges,summary,loops)
    assert not (unchanging or groups or summary or loops)
    print('All 148,932 disjoint choices, 1,024 fixed masks and the recurrent regions passed.',flush=True)

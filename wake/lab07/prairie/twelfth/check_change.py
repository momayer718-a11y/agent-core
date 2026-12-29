"""Full-state audit by forward reachability and explicitly branching short words."""
from collections import defaultdict, Counter
from itertools import product
from check import PI, THREE, pack, unpack, require, get, forward, steps, answer

NS = ('graphs','before1','after1','faults1','observer','inverse1','merge1','example1')


def divide():
    parts = defaultdict(lambda:defaultdict(dict))
    for name in NS:
        for r in get(name):
            k = () if name in ('graphs','observer') else (
                (r['x'],) if name=='before1' else (r['z'],) if name=='after1'
                else (r['x'],r['r'],r['c'],r['result']) if name=='example1'
                else (r['x'],r['r'],r['c']))
            items = parts[int(r['g'])][name]
            assert k not in items
            items[k] = r
    assert len(parts)==189
    return parts


def choices(trail,d):
    return [a for a in THREE if trail!=a*d]


def remember(trail,r):
    return trail+r if trail.endswith(r) else r


def code(w):
    return w or '.'


def travel(b,state,r,override=None):
    h,t = state
    a = override if override is not None else answer(h[3*int(r):3*int(r)+3])
    return None if a=='-' else (b.operate(h,r,a),remember(t,r))


def closure(b,d,seeds):
    edge = {}
    pending = set(seeds)
    while pending:
        v = pending.pop()
        if v in edge:
            continue
        edge[v] = {r:travel(b,v,r) for r in choices(v[1],d)}
        pending.update(y for y in edge[v].values() if y is not None and y not in edge)
    return edge


def can_return(graph,v):
    found = set()
    todo = list(graph[v].values())
    for x in todo:
        if x==v:
            return True
        if x not in found:
            found.add(x)
            todo.extend(graph[x].values())
    return False


def durable(graph,v,labels):
    # Check the behavior of each seed separately, by forward traversal.
    p = labels[v]
    if p not in PI:
        return '-'
    seen = {v}
    todo = [v]
    for x in todo:
        for y in graph[x].values():
            if y is None or labels[y]!=p:
                return '-'
            if y not in seen:
                seen.add(y)
                todo.append(y)
    return p


def first_stable(edges,fixed,start):
    pending = [('',start)]
    endings = defaultdict(set)
    for w,v in pending:
        # This is a claim under test, not an assumption of eventual stability.
        assert len(w)<=3
        if v is None:
            endings['tie'].add(w)
        elif fixed[v]!='-':
            endings[fixed[v]].add(w)
        else:
            pending.extend((w+r,y) for r,y in edges[v].items())
    return endings


def compare_source(b,d,part):
    clean = closure(b,d,[(b.demo(),'')])
    detail = part['before1']
    src = {}
    loop = set()
    for (x,),r in detail.items():
        v = b.demo(),''
        for event in r['word'].replace('.',''):
            v = clean[v][event]
        assert forward(v[0])==THREE
        if can_return(clean,v):
            loop.add(v)
        require(r,'h last run rows recurrent',pack(v[0]),v[1][:1] or '-',len(v[1]),THREE,int(v in loop))
        src[x] = v
    detail.clear()
    assert set(src.values())==set(clean) and len(src)==len(clean)
    assert src['0']==(b.demo(),'')
    normal,changes,refs = [],[],{}
    for x,v in src.items():
        for r,y in clean[v].items():
            assert y==travel(b,v,r,r)
            normal.append((v,r,r,y))
            for c in THREE:
                if r==c:
                    continue
                z = travel(b,v,r,c)
                q = part['faults1'][x,r,c]
                assert src[q['y']]==y and refs.setdefault(q['z'],z)==z
                require(q,'fresh recurrent',int(v==src['0']),int(v in loop))
                changes.append(((x,r,c),v,y,z))
    assert len(refs)==len(set(refs.values()))
    allstates = closure(b,d,list(clean)+list(refs.values()))
    labels = {v:forward(v[0]) for v in allstates}
    fixed = {v:durable(allstates,v,labels) for v in allstates}
    assert all(fixed[x]==THREE for x in clean)
    result = {}
    for num,v in refs.items():
        r = part['after1'].pop((num,))
        require(r,'h last run rows fixed loop fair',pack(v[0]),v[1][0],len(v[1]),labels[v],fixed[v],'-','-')
        options = first_stable(allstates,fixed,v)
        result[v] = options
        for p in (*PI,'tie'):
            text = r[p if p=='tie' else 'to'+p]
            if p not in options:
                assert text=='-'
                continue
            assert text.replace('.','') in options[p]
            assert len(text.replace('.',''))==min(map(len,options[p]))
        require(r,'rank',max(len(a) for words in options.values() for a in words))
    counts = Counter()
    for key,v,y,z in changes:
        x,r,c = key
        q = part['faults1'].pop(key)
        flip = list(THREE)
        flip[int(r)],flip[int(c)] = c,r
        pair = ''.join(flip)
        options = result[z]
        assert all(p=='tie' or p[int(r)]==c for p in options)
        flags = (THREE in options,pair in options,bool(set(options)-{THREE,pair,'tie'}),
                 'tie' in options,any(len(s)==1 for s in options.get('tie',())),
                 False,False,set(options)=={pair},fixed[z]==pair)
        require(q,'old swap other tie nextTie loop fair must instant',*map(int,flags))
        counts[flags] += 1
    g = part['graphs'][()]
    require(g,'nodes arcs initial recurrent stable unresolved fair forced distinct must instant',
            len(allstates),sum(map(len,allstates.values())),len(clean),len(loop),
            sum(x!='-' for x in fixed.values()),0,0,len(changes),len(refs),
            sum(n for f,n in counts.items() if f[-2]),sum(n for f,n in counts.items() if f[-1]))
    return normal,changes


def labels(b,d,part,normal,changes):
    # Actually run all 36 relabeled boards. Index the possible original
    # assignments from these traces by observable quantities alone.
    detailed,material = defaultdict(set),defaultdict(set)
    totals = Counter()
    for pi,order in product(PI,repeat=2):
        allowed = closure(b,d,[(b.demo(pi,order[:2]),'')])
        for state,arcs in allowed.items():
            assert forward(state[0])==pi
            for r in arcs:
                for c in THREE:
                    fault = pi[int(r)]!=c
                    h,trail = travel(b,state,r,c)
                    marker = pi,fault
                    material[h].add(marker)
                    detailed[h,trail,c].add(marker)
                    totals[fault] += 1
    assert totals[0]==36*len(normal) and totals[1]==36*len(changes)

    def options(markers):
        return tuple(','.join(sorted(p for p,bad in markers if bad==n)) or '-' for n in (0,1))

    def bins(table):
        s = Counter()
        for value in table.values():
            a = {p for p,f in value if not f}
            v = {p for p,f in value if f}
            s.update(dict(good=int(bool(a)),bad=int(bool(v)),both=int(bool(a and v)),
                          ambiguous=int(len(a|v)>1),known=int(len(v)>1)))
        return len(table),s['good'],s['bad'],s['both'],s['ambiguous'],s['known']

    for key,v,y,z in changes:
        h,t = z
        c = key[2]
        require(part['inverse1'].pop(key),'normal wrong plainNormal plainWrong',
                *options(detailed[h,t,c]),*options(material[h]))
    require(part['observer'][()],'normal errors seen clean bad shared ambiguous known '
            'plain plainClean plainBad plainShared plainAmbiguous plainKnown',
            len(normal),len(changes),*bins(detailed),*bins(material))


def branch(b,d,pi,turn,prefix):
    v = b.demo(pi),''
    for a in prefix:
        assert a in choices(v[1],d)
        assert forward(v[0])==pi
        v = travel(b,v,a)
    assert forward(v[0])==pi
    return travel(b,v,turn)


def alternatives(b,d,part,changes,history):
    union = set()
    for key,old,ref,start in changes:
        x,r,c = key
        keep = tuple(t for t in PI if t[int(r)]==c)
        rivals = tuple(branch(b,d,t,r,history[x]) for t in keep)
        assert len(keep)==2
        nodes = [(start,rivals,(True,True),'')]
        endings = defaultdict(dict)
        seen = set()
        for v,pair,live,word in nodes:
            assert len(word)<=4
            assert all(y[1]==v[1] for y in pair)
            token = v,pair,keep,live
            seen.add(token)
            union.add(token)
            if v in pair:
                q = pair.index(v)
                # Every first coincidence is claimed to have the same realized outputs.
                assert live[q]
                endings['S'+keep[q]][word] = v[0]
                continue
            # All permitted next entrances are tried, with independently
            # selected actual outlets, up to the stated four-bead bound.
            assert len(word)<4
            for a in choices(v[1],d):
                y = travel(b,v,a)
                if y is None:
                    endings['T'][word+a] = v[0]
                    continue
                now = forward(v[0])[int(a)]
                future = tuple(travel(b,x,a) for x in pair)
                same = tuple(flag and now==forward(s[0])[int(a)] for flag,s in zip(live,pair))
                nodes.append((y,future,same,word+a))
        labels = ''.join(sorted({s[0] for s in endings}))
        eqs = [len(w) for t,words in endings.items() for w in words if t!='T']
        require(part['merge1'].pop(key),'ends shortest longest vertices lasso',labels,
                min(eqs,default='-'),max(eqs,default='-'),len(seen)+int('T' in endings),'-')
        for t,words in endings.items():
            row = part['example1'].pop((*key,t))
            brief = row['shortest'].replace('.','')
            slow = row['longest'].replace('.','')
            assert brief in words and slow in words
            assert len(brief)==min(map(len,words)) and len(slow)==max(map(len,words))
            require(row,'h mismatch',pack(words[brief]),0)
    require(part['observer'][()],'nodes',len(union))


def inspect(groups):
    files = divide()
    hits = 0
    for g,(spec,d) in enumerate(groups,1):
        part = files.pop(g)
        for name in ('graphs','observer'):
            require(part[name][()],'g p H i j B w D status',g,*spec,d,'ok')
        b = steps(*spec)
        history = {x:q['word'].replace('.','') for (x,),q in part['before1'].items()}
        normal,changes = compare_source(b,d,part)
        labels(b,d,part,normal,changes)
        alternatives(b,d,part,changes,history)
        hits += len(changes)
        part.pop('graphs')
        part.pop('observer')
        assert not any(part.values())
    assert not files and hits==8564
    print('Every forced service, all 36 labelings and every continuation up to coincidence or tie passed.',flush=True)

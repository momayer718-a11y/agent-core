"""Check the full labelled chain and all continuation equations."""
from collections import Counter,defaultdict
from fractions import Fraction as F
from itertools import permutations,product
from math import lcm
from independent import (read,parse,numbers,SITES,EDGES,DEMAND,STAMP,LAST,put,without,
                         destinations,available,move,union,window_check)


def stationarity(q):
    # Lift the reported orbit masses back to individual labelled positions.
    law = {}
    for row in read('stationary'):
        if int(row['q'])!=q:
            continue
        group = set()
        for perm in permutations(SITES):
            stock = tuple(sorted(perm[z] for z in parse(row['stock'])))
            rename = {edge:STAMP[10*perm[u]+perm[v]] for (u,v),edge in EDGES.items()}
            rename[0] = 0
            group.add((stock,tuple(rename[z] for z in numbers(row['trail']))))
        for s in group:
            assert s not in law
            law[s] = F(row['mass'])/len(group)
    unit = lcm(*(x.denominator for x in law.values()))
    weights = {z:int(w*unit) for z,w in law.items()}
    assert sum(weights.values())==unit
    incoming,origin = Counter(),Counter()
    for (cars,window),mass in weights.items():
        prev = union(window)
        for heavy in DEMAND:
            now,edge = move(cars,heavy)
            log = (*window[1:],edge)
            g = union(log)
            incoming[now,log] += 12*(q-1)*mass
            for light in DEMAND:
                x,y = divmod(light,10)
                if x not in now or y not in destinations(g,x):
                    incoming[now,log] += mass
                    continue
                later,_ = move(now,light)
                incoming[later,log] += mass
                if y in destinations(prev,x):
                    continue
                c,b = divmod(heavy,10)
                if not edge or y!=b or c==x:
                    continue
                if STAMP[10*x+c] not in log[:-1]:
                    continue
                if y in destinations(g-edge,x):
                    continue
                assert later==(y,y)
                d = next(z for z in SITES if z not in (x,y,c))
                ordered = x,y,c,d
                change = {v:STAMP[10*ordered.index(i)+ordered.index(j)]
                          for (i,j),v in EDGES.items()}
                change[0] = 0
                origin[tuple(change[t] for t in log)] += mass
    assert incoming=={z:w*144*q for z,w in weights.items()}
    dist = {k:F(v,144*q*unit) for k,v in origin.items()}
    assert dist=={numbers(z['trail']):F(z['day_mass']) for z in read('onsets') if int(z['q'])==q}
    return len(law),dist


def translate(kind,state,j):
    u,places,d = state
    dock,base_mark = move((u,),j)
    def extra(x):
        cargo,mark = move(put((u,),x),j)
        return without(cargo,dock[0])[0],mark and not base_mark
    loc = tuple(extra(x)[0] for x in places)
    if kind!='pair':
        loc = tuple(sorted(set(loc)))
    if kind=='route':
        actual,shift = extra((1,3,2)[d])
        if shift:
            if j!=(13,32,21)[d] or d==2:
                return None
            d += 1
        if actual in loc:
            return None
        assert actual==(1,3,2)[d]
    return dock[0],loc,d


def indicators(a,b):
    ok,not_ok = a[0],b[0]
    return (ok>not_ok,ok<not_ok,ok==not_ok==1,ok==not_ok==0,
            ok>not_ok and not available(a[3],a[1] & ~LAST))


def payoff(kind,state,ends,words):
    u,places,phase = state
    lo = ends[u,]
    high = [ends[put((u,),i)] for i in places]
    if kind=='pair':
        return tuple(map(sum,zip(*(indicators(x,y) for x,y in zip(*high)))))
    if kind=='many':
        return (sum(not h[0] and all(a[0] for a in z) for h,*z in zip(lo,*high)),)
    A = ends[put((u,),(1,3,2)[phase])]
    yes = again = 0
    for i,(a,h) in enumerate(zip(A,lo)):
        if not a[0] or a[4]!=1 or available(a[3],a[1] & ~LAST):
            continue
        if not available(h[3],h[1] | LAST) or h[4] or h[0]:
            continue
        if any(z[i][4] or z[i][0] or not available(z[i][3],z[i][1] | LAST) for z in high):
            continue
        delta = [j for j,x,y in zip(words[i],a[2],h[2]) if x and not y]
        if delta[:3-phase]!=[13,32,21][phase:]:
            continue
        if phase==0:
            assert False, 'Bypass would remain visible'
        yes += 1
        again += move(a[3],1)[0]==(1,1)
    return yes,again


def audit():
    words = tuple(product(DEMAND,repeat=3))
    stocks = {(i,) for i in SITES} | {put((i,),j) for i in SITES for j in SITES}
    endings = {s:[window_check(s,w) for w in words] for s in stocks}
    stages = {}
    counts = []
    reports = {int(z['q']):z for z in read('natural')}
    for q in (2,7,20):
        size,events = stationarity(q)
        counts.append(size)
        source = sum(events.values())
        z = reports[q]
        assert F(z['day_onset'])==source and F(z['per_request'])==q*source
        short = [F(0)]*8
        for history,weight in events.items():
            for h in (1,2):
                scale = weight/source*F((q-1)**(h-1),(12*q)**h)
                cnt = [0]*6
                for word in product(DEMAND,repeat=h):
                    options = [window_check(put((1,),i),word,history) for i in SITES]
                    dock = window_check((1,),word,history)
                    values = (*indicators(options[1],options[0]),
                              not dock[0] and all(t[0] for t in options))
                    for i,x in enumerate(values):
                        cnt[i] += x
                for i,x in enumerate(cnt):
                    short[i] += scale*x
        systems = defaultdict(dict)
        for rec in read('tails'):
            if int(rec['q'])==q:
                s = int(rec['dock']),numbers(rec['places']),int(rec['phase'])
                row = systems[rec['system']].setdefault(s,[])
                assert len(row)==int(rec['field'])
                row.append(F(rec['mass']))
        long = []
        for kind,start in [('pair',(1,(1,0),-1)),('many',(1,SITES,-1)),('route',(1,(0,2,3),0))]:
            values = systems[kind]
            todo = {start}
            seen = set()
            while todo:
                state = todo.pop()
                if state in seen:
                    continue
                seen.add(state)
                key = kind,state
                if key not in stages:
                    stages[key] = (payoff(kind,state,endings,words),
                                   Counter(translate(kind,state,j) for j in DEMAND))
                direct,edges = stages[key]
                todo.update(t for t in edges if t is not None)
                for c,v in enumerate(values[state]):
                    rhs = F(direct[c]*(q-1)**2,(12*q)**3)
                    rhs += F(q-1,12*q)*sum(m*values[t][c] for t,m in edges.items() if t is not None)
                    assert v==rhs
            assert seen==values.keys()
            long.extend(values[start])
        for name,k in zip(('live_only','blocked_only','both','neither','live_only_pivotal',
                             'all_sites','strict','reset'),range(8)):
            assert F(z[name])==short[k]+long[k]
            for r in read('spacing'):
                if int(r['q'])==q:
                    assert F(r[name])==(short if r['band']=='short' else long)[k]
        for name,j in (('strict',6),('reset',7)):
            assert F(z['day_'+name])==source*long[j]/12
            assert F(z['reset_per_onset' if j==7 else 'per_onset'])==long[j]/12
    return counts,len(stages)


if __name__=='__main__':
    print(audit())

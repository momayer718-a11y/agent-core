"""Separate reconstruction of the six-edge histories, changes and shocks."""
from collections import Counter
from itertools import permutations, product
from audit import (BATH, WATER, TUBES, System, data, index, compact, wet, draw, same,
                   payment, result, sequence)

BINARY = list(product((0,1),repeat=6))
ARRANGEMENTS = [''.join(v) for v in permutations(TUBES[6])
                if TUBES[6].index(v[0])<TUBES[6].index(v[-1])]
FLOW,PART = {},{}


def word(x):
    return x.word[:x.at]+'|'+x.tail


def can_recover(b,h,allowed):
    pending,old = [h],{h}
    while pending:
        x = pending.pop()
        if draw(x):
            return True
        for z in allowed.intersection(b.bids(x)):
            y = b.tomorrow(x,z)
            if y not in old:
                old.add(y)
                pending.append(y)
    return False


def history(r):
    H,q,k,j,l,t = [int(r[i]) for i in 'H q chain j l t'.split()]
    u,v = 30*j+3,30*l+9
    charges = [30*H+max(0,a) for a in [-u,u,v,-v]]
    a,b,c,d = charges
    fees = dict(L=a+c,R=b+d,P=a+d,Q=b+c,I=60*H+30*t+15)
    wear = [3 if i!=r['slow'] else int(r['wear']) for i in TUBES[6]]
    engine = System(H,q,ARRANGEMENTS[k],wear,fees)
    full = engine.simulate((3*H,)*6,alpha=True)
    assert set(full.word)<=set('LRI') and all(h[4] for h in full.all)
    second = engine.simulate(full.cyc[int(r['cut'])])
    assert all(h[4] for h in second.all) and set(second.tail)&set('PQ') and set(second.tail)&set('LRI')
    known = set(full.word+second.word)-{'-'}
    assert known==set(r['old'])
    before = second.cyc[int(r['phase'])]
    broken = engine.tomorrow(before,'-')
    assert compact(before)==r['before'] and not draw(broken)
    v = engine.simulate(broken)
    i = next(j for j,z in enumerate(v.word) if z not in known and z!='-')
    m = v.word[i]
    newer = set(v.tail)-known-{'-'}
    st = result(v,m,engine.path[m])
    kind = 'cycle' if newer else 'transient' if set(v.word[i+1:])-known-{'-'} else 'once'
    opts = set(engine.bids(broken))
    same(r,'day used at_use after_use first stable ordinary main joint',i+1,m,compact(v.all[i]),
         compact(payment(v,i+1)),st.when,st.steady,kind,int(opts=={'I'}),1)
    assert i+1<st.when and st.steady and known&opts and not can_recover(engine,broken,known)
    for k in known&opts:
        alone = tuple(x if i in engine.path[k] else 0 for i,x in enumerate(broken))
        assert not can_recover(engine,alone,set(engine.path))
    return engine,broken,v,m


def disposition(p,q):
    return [['miss','gain'],['loss','hit']][int(bool(p))][int(bool(q))]


def verify_arms(n,b,h,u,m,arms,summary,cuts):
    v = b.simulate(h,FLOW)
    ban = b.simulate(h,FLOW,exclude=m)
    req = int(not any(map(draw,ban.all)))
    path = b.path[m]
    s,t = result(u,m,path),result(v,m,path)
    once = int(not s.times and u.word.count(m)==1)
    main = int(bool(req and once and t.ok))
    assert u.all[:s.when]==v.all[:t.when] and s.when==t.when
    for key,x in [('drain',u),('plug',u),('live',v),('bar',ban)]:
        z = result(x,m,path)
        same(arms.pop((n,key)),'touch steady live uses lost recurring period first_count prefix word key',
             z.when,z.steady,z.wet,z.times,z.gap,z.bad,z.size,x.word.count(m),x.at,word(x),compact(min(x.cyc)))
    checks = [0,0,0,0,0]
    if main:
        for i,x in enumerate(v.cyc):
            a,o = b.simulate(x),b.simulate(x,FLOW,exclude=m)
            p,q = result(a,m,path),result(o,m,path)
            same(cuts.pop((n,str(i))),'state return_steady return_wet return_uses return_path '
                 'ban_steady ban_wet ban_path joint',compact(x),p.steady,p.wet,p.times,word(a),q.steady,
                 q.wet,word(o),int(not p.times and not q.steady))
            checks = [z+y for z,y in zip(checks,[1,not p.times,not q.steady,bool(q.gap),p.wet=='none'])]
    both = int(main and checks[0]==checks[1]==checks[2])
    fresh = int(s.wet=='none' and t.wet=='all')
    x = u.all[s.when-1]
    same(summary.pop((n,)),'rescue was_once need day dawn flux paint u_wet u_repeat v_wet v_repeat '
         'v_stable main disappearance phases no_return no_road any_drop dry_again both strong',
         m,once,req,s.when,compact(x),WATER[wet(x)],compact(FLOW[wet(x)]),s.wet,s.times,t.wet,
         t.times,t.steady,main,fresh,*checks,both,both*fresh)
    return v,x,main


def perturb(n,b,h,m,trial,j,places,swaps):
    road = b.pick(h)
    ordinary = b.tomorrow(h,road)
    actual = b.tomorrow(h,road,FLOW[wet(h)])
    amounts = tuple(y-x for x,y in zip(ordinary,actual))
    start = result(b.simulate(actual,FLOW),m,b.path[m])
    total = Counter()
    ref = n,trial,str(j)
    for delta in set(permutations(amounts))-{amounts}:
        total['candidates'] += 1
        y = tuple(z+x for z,x in zip(ordinary,delta))
        if max(y)>b.C:
            continue
        total['capacity'] += 1
        if wet(y)!=wet(actual):
            continue
        eq = int(b.pick(actual)==b.pick(y))
        price = int(b.bids(actual)==b.bids(y))
        end = result(b.simulate(y,FLOW),m,b.path[m])
        sign = disposition(start.ok,end.ok)
        total.update(dict(aligned=1,action=eq,price=price))
        total[sign] += 1
        same(swaps.pop((*ref,compact(y))),'vector action price stable live repeat size sign',
             compact(delta),eq,price,end.steady,end.wet,end.times,end.size,sign)
    keys = 'candidates capacity aligned action price gain loss hit miss'
    same(places.pop(ref),'state film baseline actual kept '+keys,compact(h),compact(FLOW[wet(h)]),
         compact(ordinary),compact(actual),compact(amounts),*(total[k] for k in keys.split()))


def masks(n,b,h,m,v,selected,pulses,subsets,places,swaps):
    alive = []
    for bits in BINARY:
        p = result(b.simulate(h,PART[bits]),m,b.path[m])
        if p.ok:
            alive.append(bits)
        same(next(subsets),'id mask stable live uses size accepted',n,compact(bits),p.steady,p.wet,p.times,p.size,p.ok)
    on = tuple(int(i in b.path[m]) for i in range(6))
    off = tuple(1-x for x in on)
    once = b.tomorrow(h,b.pick(h),FLOW[wet(h)])
    delay = b.tomorrow(h,b.pick(h))
    scores = pulses.pop((n,))
    for name,start,ink in [('once',once,None),('delay',delay,FLOW)]:
        p = result(b.simulate(start,ink),m,b.path[m])
        same(scores,name+' '+name+'_wet '+name+'_use',p.ok,p.wet,p.times)
    same(scores,'main begin ordinary only_m away sufficient minimum',selected,compact(h),
         int((0,)*6 in alive),int(on in alive),int(off in alive),len(alive),min(map(sum,alive),default=-1))
    perturb(n,b,h,m,'first',0,places,swaps)
    if selected:
        for j,s in enumerate(v.cyc):
            perturb(n,b,s,m,'cycle',j,places,swaps)


def replay(n,b,m,v,traces):
    path = b.path[m]
    old = result(v,m,path).ok
    deposit = [FLOW[wet(h)] for h in v.all]
    net = [tuple(y-x for y,x in zip(payment(v,j+1),b.tomorrow(h,v.word[j]))) for j,h in enumerate(v.all)]
    for kind,track in enumerate([deposit,net]):
        for perm in permutations(range(6)):
            row = next(traces[kind])
            same(row,'id map',n,compact(perm))
            seen,past,moves = {},[],[]
            h = v.all[0]
            j = 0
            while (j,h) not in seen:
                seen[j,h] = len(past)
                past.append(h)
                k = b.pick(h)
                moves.append(k)
                z = tuple(track[j][i] for i in perm)
                if kind:
                    h = tuple(a+x for a,x in zip(b.tomorrow(h,k),z))
                    if max(h)>b.C:
                        same(row,'exit scanned','cap',len(past))
                        break
                else:
                    h = b.tomorrow(h,k,z)
                j = v.at if j==len(v.all)-1 else j+1
            else:
                x = sequence(past,moves,seen[j,h])
                p = result(x,m,path)
                same(row,'exit scanned prefix length steady wet_cycle usage diff','closed',len(past),x.at,
                     p.size,p.steady,p.wet,p.times,disposition(old,p.ok))
                same(row,'total wet action equal',
                     int(all(sum(t)==sum(v.all[i]) for i,t in seen)),
                     int(all(wet(t)==wet(v.all[i]) for i,t in seen)),
                     int(all(b.pick(t)==v.word[i] for i,t in seen)),
                     int(all(t==v.all[i] for i,t in seen)))


def missed(n,b,m,v,absent,pairs):
    def relation(a,d):
        return [['neither','tape'],['live','both']][int(bool(a))][int(bool(d))]
    for j,initial in enumerate(v.cyc):
        for misses in (1,2):
            key = n,str(j),str(misses)
            runs,scores = {},{}
            for name in ['live','tape','drain']:
                past,choices,seen = [],[],{}
                now = initial
                clock = j
                for day in range(200002):
                    label = now,clock if name=='tape' else 0
                    if day>=misses:
                        if label in seen:
                            break
                        seen[label] = len(past)
                    action = '-' if day<misses else b.pick(now)
                    if day>0:
                        past.append(now)
                        choices.append(action)
                    source = v.cyc[clock] if name=='tape' else now
                    now = b.tomorrow(now,action,FLOW[wet(source)] if name!='drain' else None)
                    clock = (clock+1)%len(v.cyc)
                else:
                    raise AssertionError('unclosed')
                w = runs[name] = sequence(past,choices,seen[label])
                p = scores[name] = result(w,m,b.path[m])
                same(absent.pop((*key,name)),'status prefix length first_bad first_good steady bad wet uses passes hit moves',
                     'closed',w.at,p.size,p.gap,p.when,p.steady,p.bad,p.wet,p.times,p.ok,compact(w.all[0]),word(w))
            x,y = scores['live'],scores['tape']
            first,seen = [0]*8,set()
            i = 1
            while True:
                l,r = (payment(runs[a],i-1) for a in ['live','tape'])
                pos = (j+i)%len(v.cyc)
                if i>=misses:
                    if (l,r,pos) in seen:
                        break
                    seen.add((l,r,pos))
                z = v.cyc[pos]
                av,bv = FLOW[wet(l)],FLOW[wet(z)]
                events = [av!=bv,l!=r,i>=misses and b.pick(l)!=b.pick(r),draw(l)!=draw(r),
                          sum(av)!=sum(bv),sum(l)!=sum(r),wet(l)!=wet(z),wet(l)!=wet(r)]
                for k,f in enumerate(events):
                    if f and not first[k]:
                        first[k] = i
                i += 1
            same(pairs.pop(key),'status film stock move service amount volume wet_original wet_pair '
                 'joint ports intact vertices','closed',*first,relation(x.ok,y.ok),relation(x.steady,y.steady),
                 relation(not x.gap,not y.gap),len(seen))


def inspect(full):
    FLOW.update({k:BATH[k] for k in BINARY})
    PART.update({s:{k:tuple(x if y else 0 for x,y in zip(v,s)) for k,v in FLOW.items()} for s in BINARY})
    arms = index('arms','id arm')
    summary = index('return','id')
    cuts = index('cuts','id phase')
    pulse = index('pulse','id')
    subsets = data('subsets')
    places = index('places','id trial phase')
    swaps = index('swaps0','id trial phase placed')
    absent = index('absent','id phase misses arm')
    pairs = index('paired','id phase misses')
    tapes = [data('input'),data('kept')]
    keys = set()
    for r in data('starts'):
        b,h,u,m = history(r)
        n = r['id']
        keys.add(tuple(r[k] for k in 'H q chain slow wear j l t before'.split()))
        v,s,selected = verify_arms(n,b,h,u,m,arms,summary,cuts)
        masks(n,b,s,m,v,selected,pulse,subsets,places,swaps)
        if selected or n=='37920':
            missed(n,b,m,v,absent,pairs)
            if full:
                replay(n,b,m,v,tapes)
    assert len(keys)==593 and next(subsets,None) is None
    assert not any([arms,summary,cuts,pulse,places,swaps,absent,pairs])
    if full:
        assert all(next(stream,None) is None for stream in tapes)
    print('Independent six-edge reconstruction passed, including all absences.',flush=True)

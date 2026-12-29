"""Exposure at a single contact. All thicknesses in this file are in thirds."""
from collections import Counter
from csv import DictReader
from functools import cache
from pathlib import Path
from ring import (EDGE, NAME, B, PARAM, SUMMARY, FIELDS, costs, track, takeover,
                  choose, service, dates, encode, text, word, Trace, tsv, rotations,
                  previous_only)
from chain import CHAINS
from position import fixed, menu, retain, relocate, ALL

ROOT = Path(__file__).resolve().parent
END = {i:z[1] for i,v in enumerate(CHAINS) for z in [v if v[0]==5 else v[::-1]]
       if z[0]==5 and z[1]<4}
assert len(END)==96
DIGITS = '0123456789ABCDEF'
BASE = SUMMARY.split()
MORE = ('feasible fixed_ok joint main both joint_strong normal_ok normal_gains '
        'normal_loses normal_main normal_both shifts matches').split()
COLUMNS = ('H q chain slow wear j l t cut phase before '
           +FIELDS.split('before ')[1]+' '
           'menu free fixed isolated joint main plain_first plain_stable plain_old '
           'plain_fresh plain_main plain_strong to shifted feasible same')
GRID = [(j,l,t,tuple(3*z for z in costs(j,l,t))) for j,l,t in PARAM]
assert all(len(set(z%10 for z in r))==5 for j,l,t,r in GRID)


def unpack(a):
    return tuple(DIGITS.index(d) for d in a)


def pack(h):
    return ''.join(DIGITS[z] for z in h)


def bed(H,q,index,slow=-1,wear=3):
    cap = H*3
    loss = tuple(wear if k==slow else 3 for k in range(6))
    links = [[] for i in range(6)]
    chain = CHAINS[index]
    for a,b in zip(chain,chain[1:]):
        links[a].append(b)
        links[b].append(a)
    added = [tuple(q*3*(i in p)-loss[i] for i in range(6)) for p in B+((),)]

    @cache
    def step(h,k,active=False,spill=True):
        w = [max(0,x+y) for x,y in zip(h,added[k])]
        if active:
            w[4] += 3*q
            # In admitted histories x is always full before withdrawal.
            assert h[4]==cap and k not in (2,3)
        dawn = [min(cap,x) for x in w]
        if spill:
            for i,x in enumerate(w):
                if x>=cap+6:
                    share = 3*((x-cap)//6)
                    for j in links[i]:
                        dawn[j] = min(cap,dawn[j]+share)
        return tuple(dawn)
    return step


def blind(h,r):
    return choose(tuple(3 if z else 0 for z in h),r)


def flat_run(h,r,step):
    seen,moves = {},[]
    while h not in seen:
        seen[h] = len(moves)
        m = blind(h,r)
        moves.append(m)
        h = step(h,m)
    return Trace(list(seen),moves,seen[h])


def cold(h,open_old,step):
    return tuple(previous_only(retain(h,j),ALL,step) for j in open_old)


def measure(h,post,old,open_old,r,step):
    first,stable = dates(post)
    old_at = previous_only(h,old,step)
    flat,end = dates(flat_run(h,r,step))
    found = set(post.moves[:first-1])-old-{-1} if first else set()
    switch = next((i for i,x in enumerate(post.states[:max(0,first-1)],1)
                   if blind(x,r)!=post.moves[i-1]),0)
    strong = int(bool(stable and open_old and not old_at and not flat and found and switch))
    return first,stable,old_at,flat,end,found,switch,strong


def signature(h,post,old,r,step,normal,totals):
    open_old = sorted(old.intersection(menu(h)))
    first,stable,at,flat,end,found,probe,strong = measure(h,post,old,open_old,r,step)
    clock = rotations(h,normal.moves[normal.mu:],step)
    assert at or set(clock)<=set('BN')
    assert dates(track(h,r,step,spill=False))==(0,0)
    initial = service(post.states[first-1]) if first else ''
    restored = service(post.states[stable-1]) if stable else ''
    novel = ''.join(c for c in restored if all(c not in service(x) for x in normal.states[normal.mu:]))
    ever = any(z[4] for z in post.states)
    late = all(z[4] for z in post.states[post.mu:])
    totals['loss'] += 1
    totals['hard' if stable else 'flicker' if first else 'gone'] += 1
    totals['dry'] += int(not menu(h))
    if stable:
        flags = dict(old_open=open_old,old_impossible=not at,flat_never=not flat,
                     fresh=found,strict=probe,strong=strong,x_ever=ever,x_late=late,
                     novel=novel,rewet_no_x=not ever,live_old_failure=open_old and not at)
        totals.update(k for k,v in flags.items() if v)
    totals['flat_beats'] += int(bool(end and not stable))
    record = (word(sorted(old)),encode(post),first,stable,flat,end,word(open_old) or '-',
              at,probe,word(sorted(found)) or '-',clock,initial or '-',int(ever),int(late),
              restored or '-',novel or '-',strong)
    return record,open_old


def prediction(h,H,q,index,slow,wear):
    """Best connection possible when e is at the end beside a slant."""
    paths = menu(h)
    if 0 in paths or 1 in paths:
        return 'R'
    if 4 not in paths:
        return 'N'
    a = END[index]
    erosion = [wear if i==slow else 3 for i in range(6)]
    gain = 3*q-erosion[5]
    tau = (3*H+6-h[5]+gain-1)//gain
    for i in range(4):
        if i!=a and h[i]>erosion[i]*tau:
            return 'F' if i%2!=a%2 else 'R'
    return 'N'


def diagnose(spec,h,r,old,open_old,record,step,plain,totals):
    H,q,index,slow,wear = spec
    first,stable,at,found = record[2],record[3],record[7],record[9]!='-'
    paths = menu(h)
    free = previous_only(h,ALL,step)
    order = fixed(h,step,(0,1,4,2,3))
    assert (order!='N')==bool(free)
    assert order==prediction(h,*spec), (spec,h,order)
    isolated = cold(h,open_old,step)
    joint = int(bool(stable and found and not at and isolated and not any(isolated)))
    main = int(joint and paths==(4,))
    plain_post = track(h,r,plain)
    f,d,prior,_,_,fresh,_,strict = measure(h,plain_post,old,open_old,r,plain)
    again = int(bool(paths==(4,) and open_old and d and fresh and not prior
                     and not any(cold(h,open_old,plain))))
    targets,responses,best = [],[],[]
    options = []
    for z in relocate(h):
        assert sum(z)==sum(h) and paths==(4,)
        dest, = [i for i in range(4) if z[i]]
        assert choose(z,r)==choose(h,r)
        targets.append(EDGE[dest])
        early,end = dates(track(z,r,step))
        responses.append('R' if end else 'F' if early else 'N')
        reach = previous_only(z,ALL,step)
        status = fixed(z,step,(0,1,4,2,3))
        assert (status!='N')==bool(reach) and status==prediction(z,*spec)
        best.append(status)
        options.append(z)
    if main:
        assert len(options)==3 and best[targets.index(EDGE[END[index]])]=='N'
    flags = dict(feasible=free,fixed_ok=order=='R',joint=joint,main=main,both=main and record[-1],
                 joint_strong=joint and record[-1],normal_ok=d,normal_gains=d and not stable,
                 normal_loses=stable and not d,normal_main=again,normal_both=main and again)
    totals.update(k for k,v in flags.items() if v)
    totals['shifts'] += len(options)
    extra = (word(paths) or '-',free,order,','.join(map(str,isolated)) or '-',joint,main,
             f,d,prior,word(sorted(fresh)) or '-',again,strict,
             *(''.join(a) or '-' for a in (targets,responses,best)))
    return extra,options


def scan(H,q,index,slow,wear,grid=GRID):
    spec = H,q,index,slow,wear
    step = bed(*spec)
    plain = bed(H,q,index)
    totals,result = Counter(bases=len(grid)),[]
    for j,l,t,r in grid:
        pre = track((3*H,)*6,r,step,active=True)
        if pre is None:
            continue
        totals['admit'] += 1
        pending,actual = [],set()
        for cut,h in enumerate(pre.states[pre.mu:]):
            totals['cuts'] += 1
            normal = track(h,r,step)
            if not takeover(normal,r):
                continue
            totals['takes'] += 1
            old = set(pre.moves+normal.moves)
            for phase,z in enumerate(normal.states[normal.mu:]):
                totals['missed'] += 1
                failed = step(z,-1)
                post = track(failed,r,step)
                if service(failed):
                    totals['held' if all(service(s) for s in post.states) else 'delayed'] += 1
                    continue
                record,open_old = signature(failed,post,old,r,step,normal,totals)
                if slow==-1:
                    assert all(v%3==0 for v in z)
                    result.append((H,q,index,j,l,t,cut,phase,text(v//3 for v in z),*record))
                    continue
                actual.add(failed)
                extra,options = diagnose(spec,failed,r,old,open_old,record,step,plain,totals)
                row = (H,q,index,EDGE[slow],wear,j,l,t,cut,phase,pack(z),*record,*extra)
                pending.append((row,options))
        for row,options in pending:
            same = ''.join('1' if x in actual else '0' for x in options)
            totals['matches'] += same.count('1')
            result.append(row+(same or '-',))
    assert totals['missed']==totals['held']+totals['delayed']+totals['loss']
    assert totals['loss']==totals['gone']+totals['flicker']+totals['hard']==len(result)
    step.cache_clear()
    plain.cache_clear()
    keys = BASE if slow==-1 else BASE+MORE
    return tuple(totals[k] for k in keys),result


def control(progress=None):
    # Ensure that using thirds itself changes nothing for the original material.
    from position import cases
    prior = {}
    with (ROOT/'chains.tsv').open() as f:
        for e in DictReader(f,delimiter='\t'):
            spec = tuple(int(e[z]) for z in ['H','q','chain'])
            if spec[0]<=5 and spec[2] in END:
                prior[spec] = tuple(int(e[k]) for k in BASE)
    records = {}
    for spec,n,h,e in cases('chain'):
        if spec[:3] in prior:
            records.setdefault(spec[:3],[]).append(tuple(e.values()))
    assert len(prior)==1536
    checked = 0
    for spec,counts in prior.items():
        observed,part = scan(*spec,-1,3)
        assert counts==observed, (spec,counts,observed)
        assert [tuple(map(str,row)) for row in part]==records.get(spec,[]),spec
        checked += len(part)
    if progress:
        progress(len(prior)*len(GRID),checked)
    return checked


def tables(progress=None):
    output,checks = {},[]
    for H in range(2,6):
        part = []
        for q in range(3,7):
            for index in END:
                for slow in range(6):
                    for wear in (1,2):
                        counts,events = scan(H,q,index,slow,wear)
                        checks.append((H,q,index,EDGE[slow],wear,*counts))
                        part.extend(events)
            if progress:
                progress(H,q,len(part))
        for start in range(0,len(part),10000):
            output[f'wind{H}_{start//10000}.tsv'] = tsv(COLUMNS,part[start:start+10000])
    assert len(checks)==18432
    output['wind.tsv'] = tsv('H q chain slow wear '+' '.join(BASE+MORE),checks)
    return output

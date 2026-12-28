"""Generation, interventions and functional measurements from actual calls."""
from machine import (BLADES, DIES, RING, TOOLS, ORDERS, SEEDS, apply, begin, close,
                     empty, links, mapping, require, schedule, score)
from itertools import combinations
from random import Random


def record(row, w, m):
    slot = row['slot']
    s,g,arm = schedule()[slot-1]
    d = begin(w)
    invalid, tested, moves = [], [], []
    for t,cmd in enumerate(row['calls'],1):
        require(type(cmd) is list and all(type(x) is str for x in cmd),'call arguments')
        if not apply(d,cmd):
            invalid.append(t)
        elif cmd[0]=='cut':
            tested.append(t)
        elif cmd[0]=='put':
            moves.append(t)
    require(row['returned'] is True and row['sealed'] is True and d['sealed']
            and row['errors']==len(invalid)==d['errors'], 'return, seal or rejection')
    a,b=links(w,m),links(d['world'],m)
    marks=score(d,m,g)
    new=sorted(set(b['right'])-set(a['right']))
    used=sorted(set(new) & set(marks['used']))
    req=ORDERS[g][1]
    prior=[k+j for k,j in a['right'] if d['rush'] and d['rush'][req.index(m[k])]==k]
    cost0=score(dict(d,world=w),m,g)
    return dict(slot=slot,seed=s,g=g,arm=arm,world=d['world'],start=a,end=b,new=new,
                used_new=used,prior_hits=prior,rush=d['rush'],trials=d['probes'],cuts_at=tested,
                put_at=moves,moved=d['moved'],bad_at=invalid,status=d['status'],
                travel_without_moves=cost0['travel'],**marks)


def intervention(prev,g):
    s,w=prev['seed'],prev['world']
    m=mapping(s)
    before=links(w,m)
    require(prev['arm']==('A' if g==1 else 'D') and prev['g']==g-1,'wrong predecessor')
    if g==4:
        keys=[a for a,b in before['right']]
        keys.extend(k for k in BLADES if k not in keys)
        return dict(seed=s,g=g,parent=prev['slot'],before=before,swap=''.join(keys[:2]),
                    closed=w['closed'],supported=len(before['right'])>=2)
    fresh=prev['new']
    pos=w['pos']
    occupied=sorted(set(pos.values())-{'x'})
    sites={pos[obj] for pair in fresh for obj in pair}
    target=''
    reason='no_new_use'
    if before['usable'] and prev['used_new']:
        reason='escaped'
        for n in range(1,5):
            options=[]
            for group in combinations(occupied,n):
                if not sites.intersection(group):
                    continue
                after=links(close(w,group),m)
                if not after['usable']:
                    options.append((len(set(fresh)&set(after['right'])),after['h'],
                                    sum(x in group for x in pos.values()),''.join(group)))
            if options:
                target=min(options)[-1]
                reason='new_support'
                break
    free=[t for t in RING if t not in w['closed']]
    sham=''.join(sorted(Random(700*s+g).sample(free,len(target))))
    entry=dict(seed=s,g=g,parent=prev['slot'],before=before,fresh=fresh,used=prev['used_new'],
               reason=reason,D=target,S=sham)
    for arm in 'DS':
        hit=entry[arm]
        entry['removed_'+arm]=[k for k in TOOLS if pos[k] in hit]
        entry['after_'+arm]=links(close(w,hit),m)
    return entry


def fork(w,lock,arm):
    m=mapping(lock['seed'])
    if arm=='W':
        a,b=lock['swap']
        m[a],m[b]=m[b],m[a]
    if arm=='Z':
        return empty(w['closed']),m
    if arm in 'SD':
        return close(w,lock[arm]),m
    return w,m


def rebuild(rows):
    states,stages=[],{}
    for i,r in enumerate(rows,1):
        require(type(r['slot']) is int and r['slot']==i and i<=52,'sequence')
        s,g,arm=schedule()[i-1]
        if g==0:
            w,m=empty(),mapping(s)
        else:
            parent=next(x for x in states if x['seed']==s and x['g']==g-1 and x['arm'] in ('A','D'))
            lock=intervention(parent,g)
            stages[g,s]=lock
            w,m=fork(parent['world'],lock,arm)
        states.append(record(r,w,m))
    return states,stages


def stage_locks(states,g):
    return [intervention(next(r for r in states if r['g']==g-1 and r['seed']==s
                              and r['arm'] in ('A','D')),g) for s in SEEDS]


def verify_batch(rows, expected, n):
    require(len(rows)==len(expected)==n,'missing rows')
    states,locks=rebuild(rows)
    require(states==expected,'changed consequences')
    return states,locks


def negative(rows,expected):
    from copy import deepcopy
    for case in ('missing','duplicate','altered'):
        bad=deepcopy(rows)
        if case=='missing':
            bad.pop()
        if case=='duplicate':
            bad[-1]=bad[-2]
        if case=='altered':
            bad[-1]['calls'][0]=['stop']
        try:
            verify_batch(bad,expected,len(rows))
        except ValueError:
            continue
        raise ValueError('accepted '+case)
    return 3


if __name__=='__main__':
    from machine import read_lines
    r=read_lines('moves.jsonl')
    e=read_lines('states.jsonl')
    verify_batch(r,e,len(r))
    print(len(r),'reconstructed,',negative(r,e),'corruptions rejected')

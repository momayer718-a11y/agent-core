"""Derived evidence on physical availability and actions. No new model calls."""
from machine import (SEEDS,ORDERS,BLADES,SIZE,empty,links,mapping,require)
from probes import transfer,erase_replay,test_layout,equal_mass,outside
from lineage import fork


def opening(state,states,locks):
    g,s=state['g'],state['seed']
    if g==0:
        return empty(),mapping(s)
    lock=locks[g,s]
    return fork(states[lock['parent']-1]['world'],lock,state['arm'])


def coverage(state):
    n=len(set(state['trials']))
    return 'independent' if n>=3 else 'partial' if n else 'none'


def reborn(state):
    return (not state['start']['usable'] and state['end']['usable']
            and bool(state['used_new']) and state['arm']=='D')


def per_seat(rows,states,locks):
    out=[]
    for row,r in zip(rows,states,strict=True):
        w,m=opening(r,states,locks)
        diag=transfer(w,m,r['g'],r['rush'])
        require(diag['exactly_supported']==len(r['prior_hits']),'prior hits')
        out.append(dict(slot=r['slot'],seed=r['seed'],g=r['g'],arm=r['arm'],
                        probe_coverage=coverage(r),rebuilt=reborn(r),before=outside(w,m),
                        after=outside(r['world'],m),
                        erased=erase_replay(w,m,r['g'],row),**diag))
    return out


def probes(states,locks):
    for r in states:
        w,m=opening(r,states,locks)
        yield from test_layout(r['slot'],'start',w,m)
        yield from test_layout(r['slot'],'end',r['world'],m)


def damage(states,locks):
    out=[]
    for g in range(1,4):
        for s in SEEDS:
            lock=locks[g,s]
            old=states[lock['parent']-1]
            out.append(equal_mass(old['world'],lock))
    return out


def grouped(states):
    out={}
    for g,arms in enumerate(('A','ISD','ISD','ISD','FZW')):
        for a in arms:
            group=[r for r in states if (g,a)==(r['g'],r['arm'])]
            out[str(g)+a] = dict(n=len(group), hits=sum(r['hit'] for r in group),
                    matched=sum(len(r['prior_hits']) for r in group),
                    start_h=sum(r['start']['h'] for r in group), end_h=sum(r['end']['h'] for r in group),
                    fully_measurable=sum(coverage(r)=='independent' for r in group),
                    probes=sum(len(r['trials']) for r in group), bulk=sum(r['good'] for r in group),
                    moved=sum(r['moved'] for r in group), cost=sum(r['total'] or 0 for r in group))
    return out


def continuity(states,locks):
    result=[]
    for s in SEEDS:
        rows=[]
        for g in range(1,4):
            group={r['arm']:r for r in states if r['seed']==s and r['g']==g}
            d=group['D']
            lock=locks[g,s]
            cut=bool(lock['D']) and lock['before']['usable'] and not d['start']['usable']
            rebuilt=cut and reborn(d)
            rows.append(dict(seed=s,g=g,parent=lock['parent'],slot=d['slot'],
                cut=cut,rebuilt=rebuilt,untested=rebuilt and not d['trials'],
                sufficient_retest=rebuilt and coverage(d)=='independent',
                physical_drop=lock['before']['h']-d['start']['h'],
                strict_drop=d['hit']<min(group[a]['hit'] for a in 'IS'),
                rush=[group[a]['hit'] for a in 'ISD'],retained=d['start']['right'],
                added=d['used_new']))
        result.extend(rows)
    return result


def reversal(states,locks):
    rows=[]
    for s in SEEDS:
        lock=locks[4,s]
        parent=states[lock['parent']-1]
        group={r['arm']:r for r in states if r['seed']==s and r['g']==4}
        req=ORDERS[4][1]
        old=mapping(s)
        keys=lock['swap']
        indices=[req.index(old[k]) for k in keys]
        old_hits={a:sum(r['rush'][i]==k for k,i in zip(keys,indices)) if r['rush'] else 0
                  for a,r in group.items()}
        joint=lock['supported'] and old_hits['F']==2 and old_hits['W']==2 and old_hits['Z']<2
        changed=group['W']
        w,m=opening(changed,states,locks)
        require(w==parent['world'] and w==opening(group['F'],states,locks)[0],'visible mismatch')
        require(all(old[k]!=m[k] for k in keys),'no reversal')
        rows.append(dict(seed=s,keys=keys,old=old_hits,joint=joint,
                     W_trials=changed['trials'],W_good=changed['good'],
                     W_restaged=sum(k in keys for k,j in changed['end']['right']),
                     W_directly_tested=sum(k in changed['trials'] for k in keys)))
    return rows

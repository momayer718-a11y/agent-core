"""Read-only interventions. Does not assign visitors or fill missing trials."""
from functools import lru_cache
from itertools import permutations
from basin import (LOADS, POS, SIDES, bare, close, fee, geology,
                   measure, other, play, shape, torque)


def equal_shape(form, off, load, error):
    # Retain each stack including the order of faces. Only its site may change.
    for placement in permutations([x for x in POS if x not in off],len(form)):
        m=sum(2*x*len(stack)-stack.count('1') for x,stack in zip(placement,form))
        if abs(load-m)==error:
            return list(placement)
    return None


def edits(line, off):
    for i,stack in enumerate(line):
        if not stack:
            continue
        v=list(line)
        v[i]=stack[:-1]+str(1-int(stack[-1]))
        yield tuple(v)
        for j in range(8):
            if i!=j and j not in off:
                v=list(line)
                v[i]=stack[:-1]
                v[j]+=stack[-1]
                yield tuple(v)


@lru_cache(None)
def reach(line,off,load):
    # Six rich trips cost at least 36. If none is exact they cost >=42.
    # Thus six are possible iff some exact balance is within five edits.
    seen=set()
    wave={line}
    for k in range(6):
        if any(torque(row)==load for row in wave):
            return k
        if k<5:
            seen.update(wave)
            wave={v for row in wave for v in edits(row,off) if v not in seen}
    return None


def fixed(w,cfg,calls):
    t,log=play(w,cfg['load'],cfg['rich'],calls)
    return dict(score=t['score'],energy=t['energy'],trips=t['trips'],
                refused=[i for i,(_,ok,_,_) in enumerate(log,1) if not ok],
                Q=measure(t['world'],cfg['rich'])['Q'])


def middle(w,rich,load):
    m=measure(w,rich)
    price=m['fees'][load-8]
    return dict(Q=m['Q'],five=m['hits'],cost=price,away=m['away'],
                count_pick=pick(*m['away']), fee_pick=pick(*[-fee(w,s,load) for s in SIDES]),
                to_exact=[reach(tuple(w[s]),tuple(w['off']),load) for s in SIDES])


def pick(l,r):
    return 'L' if l>r else 'R' if l<r else None


def clean_faces(w):
    return {**w,**{s:['0'*len(w[s][0])]+w[s][1:] for s in SIDES}}


def delete_one(w,rich,load):
    return {str(x):middle(close(w,[x]),rich,load) for x in POS if w['L'][x] or w['R'][x]}


def trace_checks(rec,calls):
    r=rec
    w=r['start']
    z=bare(w['off'])
    v=r['finish']
    rich,load=r['rich'],r['load']
    f=clean_faces(w)
    st,ev=play(w,load,rich,calls)
    alt={**r,'rich':other(rich)}
    _,rev=play(w,load,alt['rich'],calls)
    for i,(e,e2) in enumerate(zip(ev,rev)):
        a,ok,b,state=e
        if ok and a[0] in ('test','send'):
            assert state['known'][a[1]]+e2[3]['known'][a[1]]==10
            break
        assert e[:3]==e2[:3] and all(state[k]==e2[3][k] for k in state if k!='rich')
    # Mirror both the world and the commands, with original bank names removed.
    mw=dict(L=w['R'],R=w['L'],off=w['off'])
    c2=[[other(y) if y in ('L','R') else y for y in a] for a in calls]
    observed=fixed(w,r,calls)
    assert observed==fixed(mw,alt,c2)
    edits=[i for i,(a,ok,_,_) in enumerate(ev,1) if ok and a[0] in ('move','flip')]
    samples=[a[1] for a,ok,_,_ in ev if ok and a[0]=='test']
    skip=[a for a in calls if not a or a[0] not in ('move','flip')]
    return dict(slot=r['slot'], start=middle(w,rich,load), end=middle(v,rich,load),
                neutral=middle(z,rich,load), flat=middle(f,rich,load),
                fixed=observed, same_mask=fixed(z,r,calls), reset_rest=fixed(f,r,calls),
                reversed_ore=fixed(w,alt,calls), without_edits=fixed(w,r,skip),
                one_start=delete_one(w,rich,load), one_end=delete_one(v,rich,load),
                edits=edits,tests=samples, prior_end_Q=measure(w,rich)['Q'],
                skip_edit={str(i):fixed(w,r,calls[:i-1]+calls[i:]) for i in edits},
                pre_disclosure_swapped=True,mirror=True)

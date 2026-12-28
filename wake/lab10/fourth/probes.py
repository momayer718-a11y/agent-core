"""Read-only diagnostics. A decoded relation is not a visitor decision."""
from itertools import combinations, permutations
from machine import (BLADES, DIES, V, SIZE, TOOLS, RING, ORDERS, close, links,
                     empty, mapping, require)


def outside(w,m):
    rel=links(w,m)
    # Test the same physical prediction at two new base lengths.
    trials=[]
    for a,b in rel['right']+rel['wrong']:
        for base in (17,23):
            trials.append((a,b,base,base+SIZE[b],base+m[a]))
    require(sum(y==z for _,_,_,y,z in trials)==2*rel['h'],'transfer')
    return dict(tested=len(trials),hit=sum(y==z for _,_,_,y,z in trials))


def equal_mass(w,lock):
    k=len(lock['D'])
    s=lock['seed']
    free=[t for t in RING if t not in w['closed']]
    m=mapping(s)
    mass=len(lock['removed_D'])
    total=loss=matched=matched_loss=0
    for sites in combinations(free,k):
        size=sum(p in sites for p in w['pos'].values())
        z=links(close(w,sites),m)
        dead=int(not z['usable'] and lock['before']['usable'])
        total+=1
        loss+=dead
        if size==mass:
            matched+=1
            matched_loss+=dead
    return dict(seed=s,g=lock['g'],closed=k,items=mass,sham_items=len(lock['removed_S']),
                candidates=total,below=loss,same_mass=matched,same_mass_below=matched_loss)


def perturb(w,m):
    """Leave one object loose, exchange two placed dies, or remove one table."""
    p=w['pos']
    active=[k for k in TOOLS if p[k]!='x']
    for k in active:
        yield 'omit',k,dict(w,pos=dict(p,**{k:'x'}))
    for a,b in combinations([t for t in active if t in DIES],2):
        if p[a]!=p[b]:
            pos=p.copy()
            pos[a],pos[b]=pos[b],pos[a]
            yield 'swap',a+b,dict(w,pos=pos)
    for t in sorted(set(p.values())-{'x'}):
        yield 'site',t,close(w,t)


def test_layout(slot,phase,w,m):
    original=links(w,m)
    yield dict(slot=slot,phase=phase,kind='as_is',item='',**original,**outside(w,m))
    for kind,item,z in perturb(w,m):
        if kind=='swap':
            require(sorted(w['pos'].values())==sorted(z['pos'].values()),'mass changed')
        yield dict(slot=slot,phase=phase,kind=kind,item=item,**links(z,m),**outside(z,m))

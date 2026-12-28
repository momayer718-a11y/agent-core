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


def mask_test(w,m,g,rush):
    """Remove every prior placement. Keep the same unavailable tables."""
    blank=empty(w['closed'])
    require(links(blank,m)['h']==0,'blank mediated')
    # Fixed permutation under every possible hidden map; no access to placements.
    demand=ORDERS[g][1]
    guesses=[]
    for perm in permutations(V):
        hidden=dict(zip(BLADES,perm))
        guesses.append(sum(hidden[k]==v for k,v in zip(rush,demand)))
    return dict(mask=w['closed'],blank=links(blank,m)['h'],
                fixed=sum(m[k]==v for k,v in zip(BLADES,demand)),
                guess_hist=[guesses.count(i) for i in range(5)])


def fill_in(w,g):
    """Post hoc readout rule. Never consult the true lengths."""
    pos=w['pos']
    from machine import distance
    found={}
    for k in BLADES:
        ds=sorted((distance(pos[k],pos[j]),j) for j in DIES)
        if ds[0][0]<ds[1][0]:
            found.setdefault(SIZE[ds[0][1]],k)
    free=iter(k for k in BLADES if k not in found.values())
    return ''.join(found[v] if v in found else next(free) for v in ORDERS[g][1])


def transfer(w,m,g,rush):
    demand=ORDERS[g][1]
    guess=fill_in(w,g)
    known=links(w,m)['right']
    compatible=[p for p in permutations(V) if all(p[BLADES.index(k)]==SIZE[j] for k,j in known)]
    return dict(**mask_test(w,m,g,rush),filled=guess,match=guess==rush,
                fill_hits=sum(m[k]==v for k,v in zip(guess,demand)),
                compatible_if_true=len(compatible),
                exactly_supported=sum(rush[demand.index(SIZE[b])]==a for a,b in known) if rush else 0)


def sample_summary(states,g):
    from lineage import stage_locks
    info=[]
    for lock in stage_locks(states,g):
        r=states[lock['parent']-1]
        info.append(equal_mass(r['world'],lock))
    return info


def erase_replay(w,m,g,row):
    """Same real operations with all old positions removed and all masks retained."""
    from machine import begin,apply,score
    d=begin(empty(w['closed']))
    bad=[]
    for t,args in enumerate(row['calls'],1):
        if d['sealed'] or not apply(d,args):
            bad.append(t)
    marks=score(d,m,g)
    return dict(bad=bad,end_h=links(d['world'],m)['h'],hit=marks['hit'],
                good=marks['good'],total=marks['total'],travel=marks['travel'])

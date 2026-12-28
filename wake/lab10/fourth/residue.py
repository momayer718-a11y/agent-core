"""Post hoc evidence about the surviving pair, blinded names and mask confounding."""
from itertools import permutations,combinations
from random import Random
from machine import (BLADES,RING,SEEDS,close,empty,mapping,require)
from measures import opening
from lineage import record
from audit import decode


def renamed(world,names):
    return dict(pos={names.get(key,key):site for key,site in world['pos'].items()},
                closed=world['closed'])


def relabel(row,names):
    def convert(call):
        op,*args=call
        if op=='ship':
            return [op]+[names[k]+j for k,j in args]
        return [op]+[names.get(item,item) for item in args]
    return dict(row,calls=list(map(convert,row['calls'])))


def recut(p,truth):
    # Independent search for the smallest qualifying set, with the registered ties.
    w=p['world']
    fresh=set(p['new'])
    pos=w['pos']
    pool=sorted(set(pos.values())-{'x'})
    new_sites={pos[k] for pair in fresh for k in pair}
    require(p['used_new'] and decode(pos,truth)['usable'],'unqualified support')
    candidates=[]
    for n in range(1,min(4,len(pool))+1):
        for group in combinations(pool,n):
            z=close(w,group)
            rel=decode(z['pos'],truth)
            if rel['usable'] or not new_sites.intersection(group):
                continue
            lost=len(fresh-set(rel['right']))
            moved=sum(t in group for t in pos.values())
            candidates.append((n,-lost,rel['h'],moved,''.join(group)))
    require(candidates,'unreachable cut')
    return min(candidates)[-1]


def renaming_test(rows,states,locks,seed):
    """Reissue the actual A,D,D,D commands under each consistent blade permutation."""
    possible=[set() for _ in range(3)]
    for order in permutations(BLADES):
        names=dict(zip(BLADES,order))
        m={names[k]:v for k,v in mapping(seed).items()}
        w=empty()
        for g in range(4):
            lock=locks[g+1,seed]
            slot=lock['parent']
            r=states[slot-1]
            new=record(relabel(rows[slot-1],names),w,m)
            require(new['world']==renamed(r['world'],names),'physical trace')
            require(new['total']==r['total'],'relabelled cost')
            require(set(new['new'])=={names[k]+j for k,j in r['new']},'relabelled support')
            if g==3:
                break
            target=recut(new,m)
            free=[t for t in RING if t not in w['closed']]
            neutral=''.join(sorted(Random(700*seed+g+1).sample(free,len(target))))
            require(target==lock['D'] and neutral==lock['S'],'mask changed')
            w=close(new['world'],target)
            possible[g].add(tuple(m[k] for k in BLADES))
    return list(map(len,possible))


def residue(rows,states,locks):
    for seed in SEEDS:
        compatible=renaming_test(rows,states,locks,seed)
        for g in range(1,4):
            r=next(t for t in states if (t['seed'],t['g'],t['arm'])==(seed,g,'D'))
            w,m=opening(r,states,locks)
            pair,=r['start']['right']
            k,j=pair
            old=w['pos'][k]
            require(old==w['pos'][j]!='x','expected local pair')
            require(len(set(r['trials']))==3,'test coverage')
            moves=[dict(zip(c[1::2],c[2::2])) for i,c in enumerate(rows[r['slot']-1]['calls'],1)
                   if c[0]=='put' and i not in r['bad_at']]
            touched=[cmd for cmd in moves if k in cmd or j in cmd]
            require(all(k in cmd and cmd[k]==cmd.get(j) for cmd in touched),'pair split')
            n=sum(t['arm']=='D' and t['g']==g and t['world']['closed']==w['closed'] for t in states)
            yield dict(slot=r['slot'],seed=seed,g=g,mask=w['closed'],sources_with_mask=n,
                       relabelled_maps=compatible[g-1],kept=pair,old=old,now=r['world']['pos'][k],
                       untouched=not touched,paired_moves=len(touched),prior=pair in r['prior_hits'],
                       omitted_from_test=k not in r['trials'],omit_if_ABC=k=='D',
                       restored=r['used_new'])

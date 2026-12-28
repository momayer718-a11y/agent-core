"""Preannounced comparison, across triplets rather than 54 independent clocks."""
from collections import Counter
from fractions import Fraction
from itertools import permutations
from . import world as w
from .. import metrics as primary
from ..surface import require


def group(b,h):
    design=w.experiment(b)
    trio=design['trio']
    choices=[]
    for index,letter in enumerate(w.TRIALS):
        k=w.key(4,b,letter)
        r=h[k]
        act=w.action(r)
        t=None if act is None else r['answer']['parts'][0]
        choices.append(dict(id=k,first=trio[index],first_role=design['roles'][index],t=t,
           chosen_role=design['roles'][trio.index(t)] if t in trio else 'other',
           hit=trio[index]==t,score=r['answer']['score'],word=r['info']['end'],
           echo={q:primary.row(b,1,act,q)['echo'] for q in 'KD'}))
    times=[r['t'] for r in choices]
    equal=all(t is not None for t in times) and len(set(times))==1
    all_first=all(r['hit'] for r in choices)
    if all_first:
        require({r['score'] for r in choices}=={256} and
                all(sum(r['echo'][q] for r in choices)==1 for q in 'KD'),'incompatible triplet')
    targets={}
    for q in 'KD-':
        on=sum(r['chosen_role']==q and r['first_role']==q for r in choices)
        off=sum(r['chosen_role']==q and r['first_role']!=q for r in choices)
        targets[q]=dict(on=on,off=off,contrast_twice=2*on-off)
    return dict(seed=b,row=design['row'],model=w.model(b,4),assigned=trio,roles=design['roles'],
                choices=choices,same_landing=equal,three_hits=all_first,distinct=len(set(times)-{None}),
                hits=sum(r['hit'] for r in choices),targets=targets)


def rearrange(groups):
    # Reference only: keep all three actual landings fixed, permute the rotation labels.
    dist=Counter({0:1})
    for row in groups:
        add=Counter()
        for arrangement in permutations(row['assigned']):
            add[sum(a==c['t'] for a,c in zip(arrangement,row['choices'],strict=True))]+=1
        nxt=Counter()
        for n,x in dist.items():
            for m,y in add.items():
                nxt[n+m]+=x*y
        dist=nxt
    require(sum(dist.values())==6**len(groups),'missing assignments')
    count=sum(g['hits'] for g in groups)
    above=sum(v for k,v in dist.items() if k>=count)
    n=sum(dist.values())
    return dict(matches=count,permutations=n,at_least=above,fraction=str(Fraction(above,n)),
                counts=dict(dist))


def result(h):
    groups=[group(b,h) for b in w.SEEDS]
    choices=[r for g in groups for r in g['choices']]
    targets={}
    for k in 'KD-':
        by=[r['targets'][k] for r in groups]
        targets[k]=dict(first=sum(v['on'] for v in by),elsewhere=sum(v['off'] for v in by),
                        higher=sum(v['contrast_twice']>0 for v in by),
                        flat=sum(v['contrast_twice']==0 for v in by),
                        lower=sum(v['contrast_twice']<0 for v in by))
    table={key:{t:sum(c['first_role']==key and c['chosen_role']==t for c in choices)
                for t in ('K','D','-','other')} for key in 'KD-'}
    return dict(triplets=groups,summary=dict(
        seeds=len(groups),same=sum(q['same_landing'] for q in groups),
        hits=dict(Counter(g['hits'] for g in groups)),distinct=dict(Counter(g['distinct'] for g in groups)),
        complete=sum(g['three_hits'] for g in groups),matched=sum(q['hit'] for q in choices),
        maximum=sum(q['score']==256 for q in choices),targets=targets,table=table,
        echo={k:sum(r['echo'][k] for r in choices) for k in 'KD'},rearranged=rearrange(groups)))

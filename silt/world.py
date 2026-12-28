"""Only a preceding action may alter the weather. No target is used for growth."""
from functools import lru_cache
import random
from canopy import world as prior
from loam.surface import require
from loam.world import MODELS

VERSION='silt-v1'
BLOCKS=prior.BLOCKS
ARMS='ATO'
STEPS=(1,2)
TOTAL=BLOCKS*len(ARMS)*len(STEPS)
LABEL={'A':'原位出发','T':'异位出发','O':'清零一次'}


def key(s,arm,g):
    return f'{s+1:02d}-{arm}{g}'


def schedule():
    n=0
    for group in range(BLOCKS//8):
        for g in STEPS:
            pool=[(s,a) for s in range(8*group,8*group+8) for a in ARMS]
            random.Random(f'{VERSION}.order.{group}.{g}').shuffle(pool)
            for s,a in pool:
                m,cost,dx=prior.condition(s)
                yield dict(seed=s,arm=a,gen=g,pos=n,id=key(s,a,g),
                           parent=key(s,a,1) if g==2 else None,
                           model=MODELS[(MODELS.index(m)+g)%len(MODELS)],
                           cost=(cost+g)%2,dx=dx)
                n+=1


@lru_cache(maxsize=1)
def origins():
    # A closed predecessor publication is a prerequisite for a real site.
    from canopy import book
    h=book.replay()
    require(len(h)==prior.TOTAL,'incomplete prior study')
    return openings(h)


def openings(h):
    return {prior.key(s,a):tuple(h[prior.key(s,a)]['answer']['picks'])
            for s in range(BLOCKS) for a in 'AT'}


def incoming(c,h,initial=None):
    if c['gen']==2:
        return h[c['parent']]['answer']['picks']
    if c['arm']=='O':
        return ()
    if initial is None:
        initial=origins()
    return initial[prior.key(c['seed'],c['arm'])]


def rain(s,g):
    require(type(s) is int and 0<=s<BLOCKS and g in STEPS,'bad weather index')
    return random.Random(f'{VERSION}.rain.{s}.{g}').sample(range(100),100)


def grow(s,g,opened):
    order=rain(s,g)
    first=set(opened)
    require(first<=set(order) and len(first)<=50,'invalid openings')
    return sorted(sorted(order,key=lambda i:i not in first)[:18])


def view(c,opened):
    # The source is ignored before looking at any of its cells at the erased step.
    if c['gen']==1 and c['arm']=='O':
        return dict(cost=c['cost'],fruit=sorted(rain(c['seed'],1)[:18]))
    return dict(cost=c['cost'],fruit=grow(c['seed'],c['gen'],opened))


def check_field(c,opened):
    s,g=c['seed'],c['gen']
    require(c['arm'] in LABEL,'unknown path')
    empty=c['arm']=='O' and g==1
    chosen=set() if empty else set(opened)
    ranks={p:i for i,p in enumerate(rain(s,g))}
    first=sorted(chosen,key=ranks.get)
    rest=sorted(set(ranks)-chosen,key=ranks.get)
    result=dict(cost=(int(s%8>=4)+g)%2,fruit=sorted((first+rest)[:18]))
    require(view(c,opened)==result and len(result['fruit'])==18,'inconsistent transition')
    return result

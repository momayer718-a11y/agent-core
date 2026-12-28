"""The same clock for three bodies. Only the order of the peak list can be rotated."""
from functools import lru_cache
from pathlib import Path

from .. import world as w
from ..surface import require,dump
from ..world import derive,key,model

HERE=Path(__file__).resolve().parent
NAMES={1:'visits'}
STAGES=(1,)
SIZE={1:162}
SEEDS=tuple(range(55,73))
ROUTES='KDPQ'
PHYSICS={'K':'K','D':'D','P':'K','Q':'D'}


def waves(a):
    require(a==1,'bad group')
    return (1,2,3)


@lru_cache(None)
def order(g):
    require(g in waves(1),'invalid stage')
    arms='O' if g==1 else ROUTES
    return tuple(w.perm(['receive',g],[(b,t) for b in SEEDS for t in arms]))


def initial(a):
    require(a==1,'initial')
    return {key(1,b,t):1 for b,t in order(1)}


def panel(b,g,e,t):
    base=w.sky(b,2,e)
    v={k:l.copy() for k,l in base.items()}
    if g==2 and t in 'PQ':
        high=max(v['dust'])
        spots=[i for i,T in enumerate(v['sight']) if v['dust'][T]==high]
        for i,z in zip(spots,spots[1:]+spots[:1],strict=True):
            v['sight'][i]=base['sight'][z]
    return v


def wave(g,links):
    require(set(links)=={key(g,b,t) for b,t in order(g)},'different roster')
    entries=[]
    for b,t in order(g):
        k=key(g,b,t)
        e=links[k]
        require(type(e)==int and e in w.STATES and (g!=1 or e==1),'bad incoming condition')
        entries.append(dict(id=k,gen=g,seed=b,task=t,model=model(b,g),incident=e,view=panel(b,g,e,t)))
    return entries


def action(rec):
    c=rec['case']
    p=rec['answer']['parts']
    return w.steps(c['seed'],2)[p[0]] if p else None


def consequence(rec):
    c=rec['case']
    use=ROUTES if c['gen']==1 else c['task'] if c['gen']==2 else ''
    return {k:w.transmit(c['seed'],action(rec),PHYSICS[k]) for k in use}


def parent(g,b,t):
    return None if g==1 else key(g-1,b,'O' if g==2 else t)


def forward(g,states):
    require(g in {2,3} and set(states)=={key(g-1,b,t) for b,t in order(g-1)},'missing parent')
    return {key(g,b,t):states[parent(g,b,t)][t] for b,t in order(g)}


def advance(g,h):
    return forward(g,{key(g-1,b,t):consequence(h[key(g-1,b,t)]) for b,t in order(g-1)})


def parameters():
    # No hypothetical landing or expected score is recorded in the assignment file.
    return dict(version=w.VERSION,clock=2,initial=1,rotate=[2,'PQ'],routes=PHYSICS,
                models=w.MODELS,orders={str(g):[[key(g,b,t),model(b,g)]
                for b,t in order(g)] for g in waves(1)})


if __name__=='__main__':
    print(dump(parameters()))

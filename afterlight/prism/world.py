"""One diagnostic instrument. Move three equal-payoff moments and nothing else."""
from functools import lru_cache
from pathlib import Path
from .. import world as core,metrics
from ..world import key,model,derive,action,consequence,MODELS
from ..surface import require,dump

HERE=Path(__file__).resolve().parent
STAGES=(1,)
NAMES={1:'visits'}
SIZE={1:54}
TRIALS='JLM'
SEEDS=tuple(range(37,55))


def waves(a):
    require(a==1,'instrument')
    return (4,)


@lru_cache(None)
def order(g):
    require(g==4,'instrument')
    return tuple(core.perm(['prism',g],[(b,t) for b in SEEDS for t in TRIALS]))


def initial(a):
    g=waves(a)[0]
    return {key(g,b,t):1 for b,t in order(g)}


@lru_cache(None)
def experiment(b):
    require(b in SEEDS,'diagnostic clock')
    new=sorted(metrics.groups(1)-metrics.groups(0))
    j=new[(b-37)%len(new)]
    address=core.steps(b,2)
    gaze=list(core.sight(b,2))
    wins=metrics.winners(1)
    positions=[u for u,t in enumerate(gaze) if address[t] in wins]
    slots=[u for u in positions if address[gaze[u]][0]==j]
    require(len(new)==2 and len(positions)==12 and len(slots)==3,'unexpected sky')
    # Place the earliest of the three in first position once. Common to all three variants.
    i,h=positions[0],slots[0]
    gaze[i],gaze[h]=gaze[h],gaze[i]
    slots[0]=i
    trio=[gaze[u] for u in slots]
    def emit(t):
        return ''.join(k for k in 'KD' if core.transmit(b,address[t],k)==1) or '-'
    roles=list(map(emit,trio))
    require(set(roles)=={'K','D','-'},'missing population')
    require(len({tuple(core.dose(address[t],e) for e in core.STATES) for t in trio})==1,'different rewards')
    views={}
    for shift,letter in enumerate(TRIALS):
        variant=gaze.copy()
        for z,u in enumerate(slots):
            variant[u]=trio[(z+shift)%3]
        views[letter]=variant
    return dict(row=j,trio=trio,slots=slots,roles=roles,views=views,base_swap=(i!=h))


def wave(g,links):
    require(links==initial(1) and g==4,'no transmitted instructions')
    out=[]
    for b,t in order(g):
        v=core.sky(b,2,1)
        out.append(dict(id=key(g,b,t),gen=g,seed=b,task=t,model=model(b,g),incident=1,
                        view=dict(dust=v['dust'].copy(),sight=experiment(b)['views'][t].copy())))
    return out


def parameters():
    return dict(body=2,incident=1,version=core.VERSION,models=MODELS,
                order=[[key(4,b,t),model(b,4)] for b,t in order(4)],
                design={str(b):{k:v for k,v in experiment(b).items() if k!='views'} for b in SEEDS})


if __name__=='__main__':
    print(dump(parameters()))

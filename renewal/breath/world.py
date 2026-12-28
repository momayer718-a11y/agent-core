"""Only physical masks cross generations. The observer can inspect programs separately."""
from functools import lru_cache
import json
from pathlib import Path
import random

from loam.world import MODELS
from . import check
from .surface import require, dump

HERE = Path(__file__).resolve().parent
VERSION = 'breath-v1'
STAGES = (1,2,3,4,5)
BLOCKS = tuple(range(1,9))
SMALL = frozenset(range(100))
RIM = frozenset(range(100,140))
T, C = frozenset(range(120,140)), frozenset(range(100,120))
FIRST = ('A','B')
LAST = ('A0','B0','AA','BB','AB','BA','0A','0B','00','00r','AS','BS')
MAX = len(BLOCKS)*(2*4+len(LAST))
PARENTS = {k: HERE.parent/'pilot'/'live'/f'01-{g}-3L.md' for k,g in zip(FIRST,(2,4))}


def height(g):
    require(g in STAGES, 'bad stage')
    return 14 if g in (1,5) else 10


@lru_cache(None)
def founders():
    wide, small = {}, {}
    for k,path in PARENTS.items():
        expr = json.loads(path.read_text().split('```json\n')[-1].split('\n```')[0])['end']
        wide[k] = frozenset(check.picks(expr,14))
        small[k] = frozenset(check.picks(expr,10))
    require(small['A']==small['B']==wide['A']==(wide['B']&SMALL)
            and len(small['A'])==50 and wide['B']-wide['A']==T, 'different founders')
    return wide


def shuffle(b,g,label,values):
    q = list(values)
    random.Random(f'{VERSION}:{b}:{g}:{label}').shuffle(q)
    return tuple(q)


@lru_cache(None)
def rain(b,g):
    return shuffle(b,g,'weather',range(height(g)*10))


def tags(g):
    return LAST if g==5 else FIRST


def seats(g):
    keys = [(b,k) for b in BLOCKS for k in tags(g)]
    ranks = {b:shuffle(b,g,'seats',tags(g)) for b in BLOCKS}
    return sorted(keys,key=lambda x:(ranks[x[0]].index(x[1]),x[0]))


def parameters():
    return dict(version=VERSION, templates={k:sorted(y) for k,y in founders().items()},
                orders={f'{b}-{g}':rain(b,g) for g in STAGES for b in BLOCKS},
                seats={str(g):seats(g) for g in STAGES})


def model(b,g):
    return MODELS[(b-1+(1 if g==5 else g-1))%4]


def score(points):
    return len(T.intersection(points))-len(C.intersection(points))


def route(history,b,g,tag):
    found = [r for r in history.values() if r['case']['block']==b and
             r['case']['gen']==g and tag in r['case']['tags']]
    require(len(found)==1, 'missing or nonunique route')
    return found[0]


def masks(history,g,rim=False):
    """Split observed actions at the shore. No text or trial data."""
    require(g in (1,2,3,4) and (not rim or g==1),'invalid memory slot')
    keep = RIM if rim else SMALL
    return {f'{b}-{k}':sorted(keep.intersection(route(history,b,g,k)['answer']['picks']))
            for b in BLOCKS for k in FIRST}


def plate(b,g,k,inner,coast):
    order = rain(b,g)
    if g==1:
        opened = founders()[k]
    elif g<5:
        opened = frozenset(inner[f'{b}-{k}'])
        require(opened<=SMALL, 'outer leak')
    else:
        i,j = k[:2]
        a = frozenset(inner[f'{b}-{i}']) if i!='0' else frozenset()
        o = frozenset(coast[f'{b}-{j}']) if j in FIRST else frozenset()
        require(a<=SMALL and o<=RIM, 'wrong layer')
        opened = a | o
        if j=='S':
            order = [p for p in order if p<100]
    f = sorted([p for p in order if p not in opened][:18])
    require(len(f)==18 and not set(f)&opened, 'invalid depletion')
    return dict(height=height(g), fruit=f)


def wave(g,inner=None,coast=None):
    require((inner is None)==(g==1) and (coast is None)==(g!=5), 'improper inputs')
    reps = {}
    for b in BLOCKS:
        lookup = {}
        for key in tags(g):
            v = plate(b,g,key,inner,coast)
            # Both empty-world visitors are independent calibration draws.
            group = (tuple(v['fruit']), key if key in ('00','00r') else '')
            name = lookup.setdefault(group,key)
            if (b,name) not in reps:
                reps[b,name] = dict(id=f'{b:02}-{g}-{name}', block=b, gen=g,
                                    tags=[], model=model(b,g), view=v)
            reps[b,name]['tags'].append(key)
    return [reps[slot] for slot in seats(g) if slot in reps]


def rebuild(g,history):
    return wave(g, masks(history,g-1) if g>1 else None, masks(history,1,True) if g==5 else None)


def derive(case,info):
    v = case['view']
    require(set(info)=={'seq','try','end','see','reject'} and type(info['seq']) is int
            and 1<=info['seq']<=MAX and type(info['see']) is int and 1<=info['see']<=12
            and type(info['reject']) is int and info['reject']>=0 and isinstance(info['try'],list)
            and info['see']+len(info['try'])<=12, 'bad counters')
    tests = [check.independent(t,v) for t in info['try']]
    end = info['end']
    ans = check.independent(end,v) if end is not None else dict(picks=[],n=0,score=0)
    require(len(ans['picks'])<=v['height']*5, 'over capacity')
    return dict(case=case,view=v,info=info,answer=ans,tests=tests)


if __name__=='__main__':
    print(dump(parameters()))

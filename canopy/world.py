"""Make new sites from the founder's actual openings, never from a target classifier."""
from functools import lru_cache
from hashlib import sha256
import json
import random
from loam import book, world
from loam.surface import require

VERSION='canopy-v1'
ARMS='ATHEKS'
BLOCKS=24
TOTAL=BLOCKS*len(ARMS)
DIGEST='541c357391989ad5d2ec4bf9e2916d3d32fba5f1e4449ececd3ae9e5548b3463'
LABEL=dict(A='全部',T='平移',H='只留收获',E='只留采空',K='等量采空',S='打散')


def rng(tag, seed):
    return random.Random(f'{VERSION}.{tag}.{seed}')


@lru_cache(maxsize=1)
def source():
    raw=book.path('22-F0').read_bytes()
    require(sha256(raw).hexdigest()==DIGEST,'founder changed')
    log=json.loads(raw.decode().split('```json\n')[-1].split('\n```')[0])
    row=book.derive('22-F0',log,{})
    require(book.render(row)==raw.decode(),'source reproduction failed')
    picks=frozenset(row['answer']['picks'])
    fruit=frozenset(row['view']['fruit'])
    require(len(picks)==20 and len(fruit&picks)==6 and len(picks-fruit)==14,'wrong founder')
    return picks, picks&fruit, picks-fruit


def condition(s):
    repeat, rem = divmod(s,8)
    cost, mid = divmod(rem,4)
    return world.MODELS[mid], cost, 1+(mid+2*cost+repeat)%4


def shift(cells,amount):
    return {(i//10)*10 + (i%10+amount)%10 for i in cells}


def weather(s):
    return rng('rain',s).sample(range(100),100)


def field(s,arm):
    require(arm in ARMS and len(arm)==1 and 0<=s<BLOCKS,'unknown condition')
    f,h,e=source()
    order=weather(s)
    fringe=[i for i in order if i not in f]
    kept=[i for i in order if i in f][:18]
    dry=rng('downsample',s).sample(sorted(e),len(h))
    return sorted({'A':kept,'T':shift(kept,condition(s)[2]),
                   'H':sorted(h)+fringe[:12],'E':sorted(e)+fringe[:4],
                   'K':dry+fringe[:12],'S':order[:18]}[arm])


def view(c):
    return dict(cost=c['cost'],fruit=field(c['seed'],c['arm']))


def key(seed,arm):
    return f'{seed+1:02d}-{arm}'


def schedule():
    # One balanced group of eight climates at a time. Random order conceals sibling pairs.
    idx=0
    for group in range(3):
        pack=[(s,a) for s in range(8*group,8*group+8) for a in ARMS]
        rng('distribution',group).shuffle(pack)
        for s,a in pack:
            model,cost,dx=condition(s)
            yield dict(seed=s,arm=a,model=model,cost=cost,dx=dx,id=key(s,a),pos=idx)
            idx+=1


def check_field(c):
    f,h,e=source()
    order=weather(c['seed'])
    a=c['arm']
    rank={v:j for j,v in enumerate(order)}
    if a=='S':
        result=order[:18]
    elif a in 'AT':
        points=sorted(f,key=rank.get)[:18]
        result=[v+c['dx']-(10 if v%10+c['dx']>=10 else 0) for v in points] if a=='T' else points
    else:
        marked={'H':h,'E':e,'K':set(rng('downsample',c['seed']).sample(sorted(e),6))}[a]
        result=list(marked)+sorted(set(range(100))-f,key=rank.get)[:18-len(marked)]
    truth=dict(cost=bool(c['seed']%8>=4)*1,fruit=sorted(result))
    require(truth==view(c) and len(set(result))==18,'different intervention')
    return truth

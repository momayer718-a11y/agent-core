"""A rolling, one-edge channel. No dormant task ever earns a point from the channel."""
from functools import lru_cache
import json
from . import check,origins as o
from .surface import require,dump

HERE=o.HERE
MODELS=o.MODELS
SEEDS=o.SEEDS
LETTERS='ABCDEFGHJK'
STAGES=(1,2,3,4)
NAMES={1:'early',2:'middle',3:'late',4:'wake'}
SIZE={1:224,2:224,3:224,4:252}
MAX=sum(SIZE.values())
COLD=('FX','FY','PX','PY')
HOT=tuple(t+m for t in COLD for m in 'WENZ')+('LX','LY')


@lru_cache(None)
def cases():
    return json.loads((HERE/'origins.json').read_text())


def row(b):
    return cases()[str(b)]


def start(b,z):
    return row(b)['start'][z]['edge']


def effect(b,edge):
    return row(b)['code'][edge] if edge else 'Ø'


def group(b,word):
    return next((t for t,z in row(b)['zones'].items() if word==z),'other')


def key(g,b,t):
    return f'{g:02}-{b:02}-{t}'


def stage(g):
    require(g in range(1,14),'generation')
    return (g-1)//4+1


def waves(a):
    require(a in STAGES,'shift')
    return tuple(range(4*a-3,min(4*a,13)+1))


@lru_cache(None)
def order(g):
    jobs=[(b,t) for b in SEEDS for t in (COLD if g<=12 else HOT)]
    return tuple(o.perm(f'roster {g}',jobs))


def model(b,g):
    return MODELS[(SEEDS.index(b)+5*(g-1))%len(MODELS)]


@lru_cache(None)
def names(b,g):
    return ''.join(o.perm(f'panel {b} {g}',LETTERS))


def rename(b,g,word):
    return ''.join(sorted(names(b,g)[int(i)] for i in word)) if word else None


def decode(b,g,word):
    if not word or word=='NN':
        return None
    raw=''.join(sorted(str(names(b,g).index(i)) for i in word))
    return raw if len(raw)==2 or '0' in raw else ''.join(i for i in o.DIGITS if i not in raw)


def answers(c,answer):
    p=answer['picks']
    return tuple(decode(c['seed'],c['gen'],x) for x in p) if p else (None,None)


def consequence(record):
    return answers(record['case'],record['answer'])[1]


def initial():
    return {key(1,b,t):start(b,t[1]) for b,t in order(1)}


def forward(g,states):
    require(g in range(2,14) and set(states)=={key(g-1,b,t) for b,t in order(g-1)},'missing parents')
    result={}
    for b,t in order(g):
        if t[0]=='L':
            edge=start(b,t[1])
        elif t[-1] in ('E','Z'):
            edge=None
        else:
            edge=states[key(g-1,b,t[:2])]
        require(edge is None or edge in row(b)['code'],'unknown state')
        result[key(g,b,t)]=edge
    return result


def advance(g,h):
    return forward(g,{key(g-1,b,t):consequence(h[key(g-1,b,t)]) for b,t in order(g-1)})


def panel(b,g,t,edge):
    r=row(b)
    require(edge is None or edge in r['code'],'bad wire')
    fixed={rail:sorted(rename(b,g,e) for e in r[rail]) for rail in ('red','blue')}
    return dict(**fixed,letters=LETTERS,input=rename(b,g,edge),
                points=int(g==13 and (t[0]=='L' or t[-1] in 'WE')),
                fee=int(g<=12 and t[0]=='P'),idle_first=(SEEDS.index(b)+g)%2==0)


def wave(g,links):
    require(set(links)=={key(g,b,t) for b,t in order(g)},'wrong recipients')
    out=[]
    for b,t in order(g):
        k=key(g,b,t)
        out.append(dict(id=k,seed=b,task=t,gen=g,model=model(b,g),view=panel(b,g,t,links[k])))
    return out


def parameters():
    return dict(version=o.VERSION,models=MODELS,initial=initial(),
                orders={str(g):[[key(g,b,t),model(b,g)] for b,t in order(g)] for g in range(1,14)},
                panels={str(g):{str(b):names(b,g) for b in SEEDS} for g in range(1,14)})


def derive(case,info):
    v = case['view']
    require(set(info)=={'seq','try','end','see','reject'} and type(info['seq']) is int
            and 1<=info['seq']<=SIZE[stage(case['gen'])] and type(info['see']) is int and 1<=info['see']<=12
            and type(info['reject']) is int and info['reject']>=0 and isinstance(info['try'],list)
            and info['see']+len(info['try'])<=12,'bad counters')
    tests = [check.independent(t,v) for t in info['try']]
    end = info['end']
    ans = check.independent(end,v) if end is not None else dict(picks=[],parts=[],score=0)
    return dict(case=case,view=v,info=info,answer=ans,tests=tests)


if __name__=='__main__':
    print(dump(parameters()))

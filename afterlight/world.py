"""Construct clocks from a multiset of responses. A gate sees only dust and sight order."""
from functools import lru_cache
from hashlib import sha256
from itertools import permutations
from pathlib import Path
import json

from . import check
from .surface import require,dump

HERE=Path(__file__).resolve().parent
VERSION='afterlight-fold-01'
STAGES=(1,2)
NAMES={1:'first',2:'second'}
SIZE={1:288,2:288}
MAX=sum(SIZE.values())
MODELS=('gpt-5.6-luna','gpt-6-astra','gpt-6-sol','gpt-6-luna','gpt-6.1-sol','gpt-6.1-terra',
        'gpt-6.2-sol','gpt-6.2-astra','gpt-6.3-astra')
STATES=tuple(range(7))
BRANCHES='KDSB'
ROLES='ABCDEFG'
ROWS=tuple((b,(0,*map(int,signs))) for b,signs,n in json.loads((HERE/'spectrum.json').read_text())
           for _ in range(n))
ACTIONS=tuple((j,c) for j in range(len(ROWS)) for c in STATES)
RING=len(ACTIONS)
ALL=tuple(range(RING))
DERANGE=tuple((0,*p) for p in permutations(range(1,7)) if all(i!=k for i,k in enumerate(p,1)))


def number(*parts):
    return int(sha256(dump([VERSION,*parts]).encode()).hexdigest(),16)


def perm(tag,items):
    return sorted(items,key=lambda item:number(tag,item))


def stage(g):
    require(1<=g<=8,'unknown wave')
    return (g-1)//4+1


def waves(a):
    require(a in STAGES,'unknown flight')
    return tuple(range(4*a-3,4*a+1))


def phase(g):
    return (g-1)%4+1


def body(g):
    return 2 if phase(g)==4 else phase(g)


def seeds(a):
    return tuple(range((a-1)*18+1,a*18+1))


def key(g,b,t):
    return f'{g:02}-{b:02}-{t}'


@lru_cache(None)
def order(g):
    roles={1:'O',2:BRANCHES,3:BRANCHES,4:ROLES}[phase(g)]
    return tuple(perm(['seats',g],[(b,t) for b in seeds(stage(g)) for t in roles]))


def model(b,g):
    return MODELS[(b-1+4*(body(g)-1))%len(MODELS)]


@lru_cache(None)
def steps(b,d):
    return tuple(perm(['clock',b,d],ACTIONS))


@lru_cache(None)
def sight(b,d):
    return tuple(perm(['sky',b,d],ALL))


@lru_cache(None)
def matched(bits):
    return tuple(p for p in DERANGE if all(bits[i]==bits[p[i]] for i in STATES))


@lru_cache(None)
def route(b,j,k):
    fixed,bits=ROWS[j]
    if k=='K':
        return STATES
    if k=='B':
        return (0,)*7
    require(k in 'DS','unknown transport')
    pool=matched(bits) if k=='D' and fixed>=6 else DERANGE
    return pool[number('rewire',b,j,k)%len(pool)]


def transmit(b,action,k):
    if action is None:
        return 0
    j,c=action
    return route(b,j,k)[c]


def dose(action,incident,flat=False):
    j,c=action
    b,bits=ROWS[j]
    return 1 if flat else 2**(b+bits[incident]+bits[c])


@lru_cache(None)
def sky(b,d,incident):
    codebook=steps(b,d)
    return dict(dust=[dose(act,incident,d==1) for act in codebook],
                sight=list(sight(b,d)))


def wave(g,links):
    require(set(links)=={key(g,b,t) for b,t in order(g)},'roster')
    output=[]
    for b,t in order(g):
        k=key(g,b,t)
        incident=links[k]
        require(type(incident)==int and incident in STATES,'bad sky')
        output.append(dict(id=k,gen=g,seed=b,task=t,model=model(b,g),incident=incident,
                           view=sky(b,body(g),incident)))
    return output


def initial(a):
    g=waves(a)[0]
    return {key(g,b,t):0 for b,t in order(g)}


def action(rec):
    c=rec['case']
    parts=rec['answer']['parts']
    return steps(c['seed'],body(c['gen']))[parts[0]] if parts else None


def consequence(rec):
    c=rec['case']
    act=action(rec)
    use=BRANCHES if phase(c['gen'])==1 else (c['task'] if phase(c['gen'])==2 else '')
    return {k:transmit(c['seed'],act,k) for k in use}


def parent(g,b,t):
    if phase(g) not in (2,3):
        return None
    return key(g-1,b,'O' if phase(g)==2 else t)


def forward(g,states):
    require(phase(g)!=1 and set(states)=={key(g-1,b,t) for b,t in order(g-1)},'predecessors')
    # The last wave is a diagnostic intervention, not a fourth generation.
    if phase(g)==4:
        return {key(g,b,t):ROLES.index(t) for b,t in order(g)}
    return {key(g,b,t):states[parent(g,b,t)][t] for b,t in order(g)}


def advance(g,h):
    return forward(g,{key(g-1,b,t):consequence(h[key(g-1,b,t)]) for b,t in order(g-1)})


def parameters():
    return dict(version=VERSION,models=MODELS,orders={str(g):[[key(g,b,t),model(b,g)]
        for b,t in order(g)] for g in range(1,9)},seeds=list(range(1,37)),
        spectrum=sha256((HERE/'spectrum.json').read_bytes()).hexdigest())


def derive(case,info):
    v=case['view']
    require(set(info)=={'seq','try','end','see','reject'} and type(info['seq']) is int and
            1<=info['seq']<=SIZE[stage(case['gen'])] and type(info['see']) is int and
            1<=info['see']<=12 and type(info['reject']) is int and info['reject']>=0 and
            isinstance(info['try'],list) and info['see']+len(info['try'])<=12,
            'invalid counts')
    trials=[check.independent(t,v) for t in info['try']]
    last=info['end']
    ans=check.independent(last,v) if last is not None else dict(picks=[],parts=[],score=0)
    return dict(case=case,view=v,info=info,answer=ans,tests=trials)


if __name__=='__main__':
    print(dump(parameters()))

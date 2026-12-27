"""Matched artificial shifts. Keep only four renamed contacts across each boundary."""
from functools import lru_cache
from itertools import combinations
from pathlib import Path
import json
import random
from . import check
from .surface import dump, require

HERE=Path(__file__).resolve().parent
STAGES=(1,2,3)
NAMES={1:'first',2:'second',3:'third'}
ABC={1:'ABCDEFGHJK',2:'LMNPQRSTUV',3:'0123456789'}
MODELS=('gpt-5.6-luna','gpt-6-astra','gpt-6-sol','gpt-6-luna','gpt-6.1-sol',
        'gpt-6.1-terra','gpt-6.2-sol','gpt-6.2-astra','gpt-6.3-astra')
SEEDS=tuple(range(1,19))
VERSION='toll-1'
ALL=tuple(range(10))
EDGES=tuple(combinations(ALL,2))
SOURCE=HERE.parent/'pulse'/'coincide.json'
BLOCKS=tuple(t+a for t in 'OKEPCFR' for a in 'AB')
REFERENCES=('ZA','ZB','ZH','ZX','ZY')
LEVELS={1:BLOCKS,2:BLOCKS+REFERENCES,3:tuple(t+a+p for t in 'KC' for a in 'AB' for p in 'PU')}
SIZE={stage:len(SEEDS)*len(v) for stage,v in LEVELS.items()}
MAX=sum(SIZE.values())
BONUS=dict(O=10,K=10,E=8,P=6,C=6,F=6,R=6)


def shuffled(key,x):
    z=list(x)
    random.Random(VERSION+':'+key).shuffle(z)
    return z


def key(b,mode):
    return f'{b:02}-{mode}'


def side(items):
    z=set(items)
    require(z<=set(ALL) and len(z)==5,'expected five')
    return tuple(sorted(z if 0 in z else set(ALL)-z))


@lru_cache(None)
def source():
    old=json.loads(SOURCE.read_text())
    acts=[t['first'] for t in old['witness']]
    matrix=[[sum(abs(x-y) for x,y in zip(a,b,strict=True))//2 for b in acts] for a in acts]
    require(matrix==old['metric'] and len(matrix)==10,'incompatible source')
    anchor=tuple(i for i,v in enumerate(old['actual']) if v=='0')
    require(anchor==side(anchor) and len(set(tuple(row) for row in matrix))==3,'bad source')
    return matrix,anchor,side(i for i,v in enumerate(old['hypothetical']) if v=='0')


def trace(z,rotor):
    # A group of five contacts along the first two adjacent pairs of its own rotor order.
    pairs=[]
    for belongs in (False,True):
        row=[i for i in rotor if (i in z)==belongs]
        require(len(row)==5,'bad tray')
        pairs.extend(tuple(sorted(row[k:k+2])) for k in (0,2))
    return tuple(sorted(pairs))


def independent(rotor):
    return tuple(sorted(tuple(sorted(rotor[k:k+2])) for k in range(0,8,2)))


def print_edges(pair,names):
    return sorted(''.join(sorted((names[i],names[j]))) for i,j in pair)


@lru_cache(None)
def layout(b):
    require(b in SEEDS,'unknown seed')
    old,orig,alt=source()
    def perm(k,t):
        return shuffled(f'{b}:{k}',t)
    middle=tuple(i for i in ALL if old[orig[0]][i]==1)
    p,a=perm('outer',orig)[:2]
    x,d=perm('middle',middle)[:2]
    trans=list(ALL)
    trans[p],trans[x]=x,p
    trans[a],trans[d]=d,a
    moved=side(trans[i] for i in orig)
    ref=side((set(orig)-{a})|{x})
    names=[None]+[''.join(perm('alphabet'+str(g),ABC[g])) for g in STAGES]
    # Each model sees each code once for the informative mode over the two replications.
    mode='XY'[int(b>9)]
    ordering='XY' if ((b-1)%9)%2==0 else 'YX'
    return dict(source=orig,moved=moved,alternative=alt,swap=trans,marked=sorted([p,x]),
                ref=ref,names=names,mode=mode,ordering=ordering,
                rotors=[None,perm('press',ALL),perm('rack',ALL)],base=independent(perm('frame',ALL)),
                exit3=independent(perm('frame3',ALL)))


def model(b,g):
    return MODELS[(b-1+3*(g-1))%len(MODELS)]


def target(b,arm):
    return layout(b)[{'A':'source','B':'moved'}[arm]]


def old_grid(b,arm):
    m,_,_=source()
    perm=ALL if arm=='A' else layout(b)['swap']
    return [[m[i][j] for j in perm] for i in perm]


def displayed(b,g,z):
    names=layout(b)['names'][g]
    return ''.join(sorted(names[i] for i in z))


def decode(k,record):
    b=int(k[:2])
    g=record['case']['gen']
    picks=record['answer']['picks']
    if not picks:
        return None
    names=layout(b)['names'][g]
    return side(names.index(t) for t in picks[0])


def panel_one(b,t,a):
    l=layout(b)
    names=l['names'][1]
    m=old_grid(b,a)
    indexes=[names.index(r) for r in ABC[1]]
    fee={}
    if t in 'CFR':
        for form in l['ordering']:
            local=form==l['mode']
            charge=int((t=='C' and local) or (t=='R' and not local))
            fee[form]=[int(local),charge]
    return dict(task='load',letters=ABC[1],matrix=[[m[i][j] for j in indexes] for i in indexes],
                mark=''.join(sorted(names[i] for i in l['marked'])),premium=BONUS[t],
                reference='' if t=='O' else displayed(b,1,l['ref']),options=fee,
                order=l['ordering'] if fee else '')


def outcome(b,record):
    g=record['case']['gen']
    l=layout(b)
    z=decode(record['case']['id'],record)
    if z is None:
        return l['base' if g==1 else 'exit3']
    if g==1 and record['view']['options']:
        if record['answer']['picks'][1]!=l['mode']:
            return l['base']
    return trace(z,l['rotors'][g])


def pattern(b,code,g,history):
    l=layout(b)
    if g==2 and code in REFERENCES:
        if code in ('ZX','ZY'):
            return l['base']
        z=l['ref'] if code=='ZH' else target(b,code[1])
        return trace(z,l['rotors'][1])
    parent=history[key(b,code[:2])]
    require(parent['case']['gen']==g-1,'wrong generation')
    return outcome(b,parent)


def handover(g,history):
    require(g in (2,3) and len(history)==SIZE[g-1],'missing previous stage')
    return {key(b,k):print_edges(pattern(b,k,g,history),layout(b)['names'][g])
            for b in SEEDS for k in LEVELS[g]}


def order(g):
    return shuffled('order'+str(g),[(b,c) for b in SEEDS for c in LEVELS[g]])


def wave(g,links=None):
    require((g==1)==(links is None),'wrong handover')
    if g>1:
        require(set(links)=={key(b,c) for b,c in order(g)},'handover keys')
    items=[]
    for b,code in order(g):
        k=key(b,code)
        if g==1:
            v=panel_one(b,*code)
        else:
            v=dict(task='rack' if g==2 else 'room',letters=ABC[g],
                   points=1 if g==2 or code[-1]=='P' else 0,contacts=links[k])
        items.append(dict(id=k,seed=b,task=code,gen=g,model=model(b,g),view=v))
    return items


def parameters():
    return dict(version=VERSION,labels=MODELS,prior=source(),layout={str(b):layout(b) for b in SEEDS},
                order={str(g):[key(b,k) for b,k in order(g)] for g in STAGES},
                bonus=BONUS,panels={r['id']:r['view'] for r in wave(1)},sizes=SIZE)


def derive(case,info):
    v = case['view']
    require(set(info)=={'seq','try','end','see','reject'} and type(info['seq']) is int
            and 1<=info['seq']<=SIZE[case['gen']] and type(info['see']) is int and 1<=info['see']<=12
            and type(info['reject']) is int and info['reject']>=0 and isinstance(info['try'],list)
            and info['see']+len(info['try'])<=12,'bad counters')
    tests = [check.independent(t,v) for t in info['try']]
    end = info['end']
    ans = check.independent(end,v) if end is not None else dict(picks=[],parts=[],score=0)
    return dict(case=case,view=v,info=info,answer=ans,tests=tests)


if __name__=='__main__':
    print(dump(parameters()))

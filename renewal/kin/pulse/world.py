"""A new current task with only a count of co-occurrences on the surface."""
from functools import lru_cache
from itertools import permutations
import json

from . import check, draw
from .surface import require,dump

HERE=draw.HERE
STAGES=(1,)
MAX=80
N=tuple(range(8))
CASES=draw.cases()
PARENTS={'beyond':draw.SOURCE}


@lru_cache(None)
def joint(block,i,j,code,side):
    name=(block,i,j,code)
    base=next(u for key,u in CASES.values() if key==name)
    links=[tuple(map(int,item)) for item in code.split('.')]
    cables=[[0]*8 for _ in N]
    for a,b in links:
        cables[a][b]=cables[b][a]=2
    for a in N:
        for b in N:
            if a!=b and not cables[a][b] and any(cables[a][k]==cables[k][b]==2 for k in N):
                cables[a][b]=1
    jobs=base[side]
    values=sorted(map(int,base['hist']))
    place={x:i for i,x in enumerate(values)}
    data=[[0]*len(values) for _ in values]
    trans=(0,1,5,3,4,2,6,7)
    # p gives a socket to each machine. Changing sockets 2 and 5 is a left composition.
    for p in permutations(N):
        x=sum(cables[p[s]][p[t]] for s,t in jobs)
        y=sum(cables[trans[p[s]]][trans[p[t]]] for s,t in jobs)
        data[place[x]][place[y]]+=1
    return data


@lru_cache(None)
def pairing(b):
    key,base=CASES[b]
    hist=list(sorted((int(x),n) for x,n in base['hist'].items()))
    n=len(hist)
    values=[q for q,(score,m) in enumerate(hist) for _ in range(m)]
    after=draw.shuffle(f'{b}:lost',values)
    erased=[[0]*n for _ in range(n)]
    for left,right in zip(values,after,strict=True):
        erased[left][right]+=1
    raw={'A':joint(*key,'left'),'B':joint(*key,'right'),'X':erased,'Y':erased}
    rows=draw.shuffle(f'{b}:rows',range(n))
    cols=draw.shuffle(f'{b}:cols',range(n))
    targets=[t for x,t in hist]
    require(sum(targets)==40320 and all(list(map(sum,t))==targets==list(map(sum,zip(*t)))
                                        for t in raw.values()),'changed marginal')
    return dict(raw=raw,rows=rows,cols=cols,values=[x for x,t in hist])


def key(b,m,a):
    return f'{b:02}-{m}{a}'


def view(b,m,a):
    p=pairing(b)
    v=p['raw'][a]
    return dict(ports=draw.NAMES[:len(v)],cap=m=='C',
                table=[[v[i][j] for j in p['cols']] for i in p['rows']])


def wave(stage):
    require(stage==1,'one wave only')
    return [dict(id=key(b,m,a),block=b,arm=a,task=m,gen=1,model=draw.model(b),view=view(b,m,a))
            for b,m,a in draw.order()]


def parameters():
    require(json.loads((HERE/'draw.json').read_text())==json.loads(dump(draw.print_draw())),
            'different draw')
    return dict(draw=draw.print_draw(),designs={str(b):pairing(b) for b in draw.GROUPS})


def rebuild(stage,history):
    return wave(stage)


def derive(case,info):
    v = case['view']
    require(set(info)=={'seq','try','end','see','reject'} and type(info['seq']) is int
            and 1<=info['seq']<=MAX and type(info['see']) is int and 1<=info['see']<=12
            and type(info['reject']) is int and info['reject']>=0 and isinstance(info['try'],list)
            and info['see']+len(info['try'])<=12,'bad counters')
    tests = [check.independent(t,v) for t in info['try']]
    end = info['end']
    ans = check.independent(end,v) if end is not None else dict(picks=[],parts=[],score=0)
    return dict(case=case,view=v,info=info,answer=ans,tests=tests)


if __name__=='__main__':
    print(dump(parameters()))

"""Preserve incidence alone. Cross an unlabelled bottleneck, or repair a cut in parallel."""
from functools import lru_cache
from . import graphs as g, check
from .surface import BUILD, PORT, JOB, WIRE, require, dump

HERE = g.HERE
MODELS = ('gpt-6.3-astra','gpt-6.2-astra','gpt-6.2-sol','gpt-6.1-terra','gpt-6.1-sol')
STAGES = (1,2,3)
TASKS = {1:'N',2:'DE',3:'UVPM'}
ARMS = ('A','B')
PAIRS = tuple((b,r) for b in g.BLOCKS for r in g.SEEDS)
MAX = len(PAIRS)*len(ARMS)*sum(map(len,TASKS.values()))
PARENTS = {p.stem:p for p in sorted(g.OLD.glob('[0-9][0-9]-[15]-*.md'))}


def key(b,r,t,a):
    return f'{b:02}-{r}-{t}{a}'


def model(b,r,t):
    offset = {'N':0,'D':1,'E':1,'U':2,'V':2,'P':3,'M':3}[t]
    return MODELS[(b-1+r-1+offset)%5]


def perm(b,r,label,abc):
    return ''.join(g.shuffle(f'{b}:{r}:{label}',abc))


@lru_cache(None)
def exposure(b,r):
    a,h,x,y = g.draw(b,r)
    z = g.far(b,r)
    left,right = g.banks(x,y)
    left,right = g.shuffle(f'{b}:{r}:banks',[left,right])
    left = g.shuffle(f'{b}:{r}:left',left)
    right = g.shuffle(f'{b}:{r}:right',right)
    side = g.shuffle(f'{b}:{r}:side','LR')[0]
    return dict(old=a, broad=z, local=h, hidden=x, foil=y, left=left, right=right, old_offer=side,
                names={k:perm(b,r,k,abc) for k,abc in
                       [('net',BUILD),('plug',PORT),('A',JOB),('B',JOB),('wire',WIRE)]})


def offered(b,r,t,arm):
    first = exposure(b,r)['old_offer']
    require(t in 'DE' and arm in ARMS,'wrong arm')
    return first if (t=='D')==(arm=='A') else ('L' if first=='R' else 'R')


def view(b,r,t,arm,store=None):
    p = exposure(b,r)
    n = p['names']
    if t=='N':
        graph = p['old'] if arm=='A' else p['broad']
        return dict(task='net',edges=g.display(graph,n['net']))
    if t in 'DE':
        skeleton = store[key(b,r,'N',arm)]
        return dict(task='dock',cable=g.display(skeleton,n['plug']),
                    **{offered(b,r,t,a):g.display(p[k],n[a]) for a,k in zip(ARMS,('old','broad'))})
    v = p['old'] if arm=='A' else p['local']
    x = p['hidden']
    task = {'U':'flat','V':'flat','P':'near','M':'far'}[t]
    l = [n['wire'][i] for i in p['left']]
    q = [n['wire'][i] for i in p['right']]
    return dict(task=task,edges=g.display(g.without(v,x),n['wire']),left=l,
                right=q[::-1] if t=='V' else q)


def order(stage):
    items = [(b,r,t,a) for b,r in PAIRS for t in TASKS[stage] for a in ARMS]
    return g.shuffle('wave:'+str(stage),items)


def parameters():
    return dict(version=g.VERSION,models=MODELS,inputs={str(b):g.source(b)[:2] for b in g.BLOCKS},
                layouts={f'{b}-{r}':exposure(b,r) for b,r in PAIRS},
                order={str(s):[key(*v) for v in order(s)] for s in STAGES})


def wave(stage,store=None):
    require((store is not None)==(stage==2),'no other cross-generation input')
    return [dict(id=key(b,r,t,a),block=b,seed=r,arm=a,task=t,gen=stage,
                 view=view(b,r,t,a,store),model=model(b,r,t)) for b,r,t,a in order(stage)]


def discard_names(history):
    """No retained station, order, trial, model or score. Passes create an empty graph."""
    out = {}
    for b,r in PAIRS:
        for arm in ARMS:
            k = key(b,r,'N',arm)
            v = history[k]['answer']['picks']
            out[k] = [list(e) for e in g.canonical(g.parse(v,BUILD))]
    return out


def rebuild(stage,history):
    return wave(stage,discard_names(history) if stage==2 else None)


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

"""Independent reconstruction from the public rain permutations and observed actions."""
import json
from pathlib import Path

from loam.check import grid
from . import pages
from .surface import require, dump

HERE = Path(__file__).resolve().parent
SMALL, OUTER, BIG = (frozenset(range(100)), frozenset(range(100,140)), frozenset(range(140)))
T, C = frozenset(range(120,140)), frozenset(range(100,120))
MODELS = ('gpt-5.6-luna','gpt-6-luna','gpt-6-sol','gpt-6-astra')
LAST = ('A0','B0','AA','BB','AB','BA','0A','0B','00','00r','AS','BS')


def spec():
    plan = json.loads((HERE/'orders.json').read_text())
    require(plan['version']=='breath-v1' and len(plan['orders'])==40, 'version or size')
    a = {i for i in BIG if i//10 in (0,1,3,6,7)}
    for label, generation, shape in [('A',2,a),('B',4,a|T)]:
        p = HERE.parent/'pilot'/'live'/f'01-{generation}-3L.md'
        expr = json.loads(p.read_text().split('```json\n')[-1].split('\n```')[0])['end']
        require(list(grid(expr,[(i%10,i//10) for i in range(140)]))
                == plan['templates'][label] == sorted(shape), 'seed')
    for g in range(1,6):
        slots = sorted((b,x) for b in range(1,9) for x in (LAST if g==5 else 'AB'))
        require(sorted(map(tuple,plan['seats'][str(g)]))==slots, 'seating')
        for b in range(1,9):
            order = plan['orders'][f'{b}-{g}']
            require(sorted(order)==list(range(140 if g in (1,5) else 100)), 'weather')
    return plan


def blocked(plan, routes, b, g, label):
    def opened(j, tag):
        return set(routes[b,j,tag]['answer']['picks'])
    if g==1:
        return set(plan['templates'][label])
    if g in (2,3,4):
        return opened(g-1,label)&SMALL
    i, o = label[:2]
    return ((opened(4,i)&SMALL if i in 'AB' else set())
            | (opened(1,o)&OUTER if o in 'AB' else OUTER if o=='S' else set()))


def expected(plan, routes, b, g, tag):
    order = plan['orders'][f'{b}-{g}']
    rank = {p:i for i,p in enumerate(order)}
    eligible = set(order)-blocked(plan,routes,b,g,tag)
    return sorted(sorted(eligible, key=rank.__getitem__)[:18])


def audit(history, strict=True):
    plan = spec()
    routes, seq, groups = {}, {}, {}
    for key,r in history.items():
        c = r['case']
        b,g,labels = c['block'], c['gen'], c['tags']
        model = MODELS[(b+(0 if g==5 else g-2))%4]
        require(b in range(1,9) and g in range(1,6) and labels
                and c['id']==key==f'{b:02}-{g}-{labels[0]}' and c['model']==model, 'assignment')
        v = r['view']
        require(c['view']==v and v['height']==(14 if g in (1,5) else 10)
                and len(set(v['fruit']))==18, 'screen')
        no = r['info']['seq']
        require(no not in seq, 'duplicate seal')
        seq[no] = g
        for tag in labels:
            ref = b,g,tag
            require(ref not in routes and tag in (LAST if g==5 else ('A','B')), 'route')
            routes[ref] = r
            group = (b,g,tuple(v['fruit']),tag if tag in ('00','00r') else None)
            require(groups.setdefault(group,key)==key, 'duplicate exposure')
        require(len({q for q,val in groups.items() if val==key})==1, 'invalid pooling')
        programs = r['info']['try']+[r['info']['end']]
        for code, trial in zip(programs,r['tests']+[r['answer']],strict=True):
            pts = [(i%10,i//10) for i in range(v['height']*10)]
            chosen = [] if code is None else list(grid(code,pts))
            require(trial['picks']==chosen and trial['score']==trial['n']
                    ==len(set(chosen)&set(v['fruit'])), 'evaluation')
        require(len(r['answer']['picks'])<=v['height']*5, 'excess')
    require(sorted(seq)==list(range(1,len(seq)+1)) and
            [seq[s] for s in sorted(seq)]==sorted(seq.values()), 'sequence')
    for (b,g,x), r in routes.items():
        all_tags = LAST if g==5 else ('A','B')
        fruit = r['view']['fruit']
        require(expected(plan,routes,b,g,x)==fruit, 'ground mismatch')
        aliases = [x] if x in ('00','00r') else [t for t in all_tags if t not in ('00','00r')
                    and expected(plan,routes,b,g,t)==fruit]
        require(aliases==r['case']['tags'], 'missing or wrong aliases')
    for g in range(1,max(seq.values(),default=1)):
        require(sum(j==g for b,j,t in routes)==16, 'partial predecessor')
    require(not strict or len(routes)==160, 'partial study')
    return routes


if __name__=='__main__':
    h = pages.replay()
    routes = audit(h)
    print(dump(dict(actual=len(h),slots=len(routes),merged=len(routes)-len(h))))

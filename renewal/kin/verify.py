"""Check the observation chain with an independent old-program reader and graph matcher."""
from collections import Counter
from functools import lru_cache
from itertools import combinations
import json

from ..breath import check as old
from . import world as w, graphs as g, pages, surface
from .surface import require,dump


def graph(tokens, alphabet):
    q = {frozenset((alphabet.index(i),alphabet.index(j))) for i,j in tokens}
    require(len(q)==len(tokens) and all(len(e)==2 for e in q),'bad graph')
    return q


def iso(x,y):
    """Separate backtracking test, with both required edges and required non-edges."""
    if len(x)!=len(y):
        return False
    def adj(v):
        return [{j for e in v if i in e for j in e if j!=i} for i in range(8)]
    a,b = adj(x),adj(y)
    order = sorted(range(8),key=lambda i:-len(a[i]))
    def extend(mapping):
        if len(mapping)==8:
            return True
        i = order[len(mapping)]
        return any(j not in mapping.values() and len(a[i])==len(b[j])
                   and all((k in a[i])==(l in b[j]) for k,l in mapping.items())
                   and extend(mapping|{i:j}) for j in range(8))
    return extend({})


def check_old(b):
    names,diff,orig = g.source(b)
    masks = []
    for k in names:
        raw = w.PARENTS[k].read_text()
        expr = json.loads(raw.split('```json\n')[-1].split('\n```')[0])['end']
        masks.append(set(old.picks(expr,14)))
    require(len({frozenset(q) for q in masks})==8,'old identity repeated')
    confirm = tuple(sum((i in a)!=(i in z) for i in range(140))
                    for a,z in combinations(masks,2))
    require(diff==confirm and set(orig)=={(i,j) for i,j in combinations(range(8),2)
            if sum((p in masks[i])==(p in masks[j]) for p in range(140))>=80},'different ancestor')


def margins(x):
    return Counter(i for pair in x for i in pair)


@lru_cache(None)
def design():
    require((w.HERE/'orders.json').read_text()==dump(w.parameters())+'\n','design drift')
    require(len({k for s in w.STAGES for k in w.order(s)})==w.MAX,'wrong schedule')
    for b in g.BLOCKS:
        check_old(b)
        require(len({w.exposure(b,r)['hidden'] for r in g.SEEDS})==3,'cut repeated')
    for b,r in w.PAIRS:
        p = w.exposure(b,r)
        for k in ('broad','local'):
            a,z = [set(map(frozenset,p[j])) for j in ('old',k)]
            require(margins(a)==margins(z) and not iso(a,z),'relabelled control')
        ports = set(p['left']+p['right'])
        require(len(ports)==4 and len(p['left'])==len(p['right'])==2,'bad ports')
        x,y = [set(map(frozenset,p[j])) for j in ('hidden','foil')]
        require(len(x)==len(y)==2 and x<=a and x<=z and not (a|z)&y and
                all(len(e&set(p['left']))==1 for e in x|y) and
                margins(x)==margins(y)==Counter(ports),'leaking cut')
        require(not any(e<=ports for e in a^z) and not iso(a-x,z-x),'changed seam')
        for t in 'UVPM':
            views = [w.view(b,r,t,arm) for arm in w.ARMS]
            require(views[0]|dict(edges=views[1]['edges'])==views[1],'pair differs beyond edges')
            for v,base in zip(views,(a,z)):
                require(graph(v['edges'],p['names']['wire'])==base-x,'wrong missing links')
                costs = [surface.evaluate(v,' '.join(g.display(p[q],p['names']['wire'])))['score']
                         for q in ('hidden','foil')]
                if t in 'UV':
                    require(costs==[2,2],'asymmetric payment')
    return True


def audit(history,strict=True):
    design()
    require(not strict or len(history)==w.MAX,'unfinished visits')
    current = set()
    seqs = []
    seen = {}
    for phase in w.STAGES:
        cases = w.rebuild(phase,history)
        for c in cases:
            k = c['id']
            if k not in history:
                continue
            current.add(k)
            data = history[k]
            seqs.append(data['info']['seq'])
            require(data==w.derive(c,data['info']),'reconstruction drift')
            b,r,t,a = (c[j] for j in ('block','seed','task','arm'))
            p,v = w.exposure(b,r),c['view']
            if t=='N':
                require(graph(v['edges'],p['names']['net'])==set(map(frozenset,p['old' if a=='A' else 'broad'])),
                        'wrong requests')
            if t in 'DE':
                src = history[w.key(b,r,'N',a)]['answer']['picks']
                oldgraph = graph(src,surface.BUILD)
                entered = graph(v['cable'],surface.PORT)
                require(iso(oldgraph,entered),'wrong anonymous map')
                cache = seen.setdefault((b,r,t),[])
                for other,display in cache:
                    require(iso(oldgraph,other)==(v==display),'label leak')
                cache.append((oldgraph,v))
                for arm,field in [('A','old'),('B','broad')]:
                    side = w.offered(b,r,t,arm)
                    require(graph(v[side],p['names'][arm])==set(map(frozenset,p[field])),'offer drift')
        if any(c['id'] not in history for c in cases):
            break
    require(current==set(history) and sorted(seqs)==list(range(1,len(history)+1)),'missing or additional visits')
    return dict(visits=len(current),trials=sum(len(t['tests']) for t in history.values()))


if __name__=='__main__':
    print(dump(audit(pages.replay())))

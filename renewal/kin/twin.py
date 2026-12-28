"""Two legal replacements at the terminal generation. Never write to the old world."""
import sys

from ..breath import pages as prior, check as prior_check, surface as prior_gate
from . import graphs as g, world as w, surface as gate
from .surface import require, dump

SUBSTITUTE = {6:'y<1 or 8<y<12 or(3<=y<=6 or y%4<1)and(x<2 or x==3 or x>7)',
              7:'y==0 or y==1 or y==3 or y==4 or y==5 or y==7 or y==12'}


def relations(masks):
    require(len(set(masks))==8,'different vertex selection')
    return tuple(e for e in g.P if len(masks[e[0]]^masks[e[1]])<=60)


def prove(substitute=SUBSTITUTE, b=5, r=1):
    old = prior.replay()
    names = g.source(b)[0]
    p = w.exposure(b,r)
    orig = [frozenset(old[k]['answer']['picks']) for k in names]
    after = orig.copy()
    edits = []
    for i,expr in substitute.items():
        k = names[i]
        row = old[k]
        require(row['case']['gen']==5,'has descendants')
        kind,_,out = prior_gate.step(row['view'],['end',expr])
        require(kind=='take' and len(expr)<=60,'not a legal harvest')
        mask = after[i] = frozenset(prior_check.picks(expr,14))
        fruit = set(row['view']['fruit'])
        require(sorted(mask)==out['picks'] and out['score']==row['answer']['score']
                and len(orig[i])==len(mask),'not matched reward and cost')
        edits.append(dict(source=k,actual=row['info']['end'],replacement=expr,
                          length=len(expr),size=len(mask),earned=out['score'],
                          changed=sorted(orig[i]^mask),lost=sorted((orig[i]-mask)&fruit),
                          gained=sorted((mask-orig[i])&fruit)))
    before,other = map(relations,(orig,after))
    x,y = p['hidden'],p['foil']
    require(before==p['old'] and set(before)-set(other)==set(x) and
            set(other)-set(before)==set(y) and g.degree(before)==g.degree(other),'not opposite histories')
    current = g.without(before,x)
    require(current==g.without(other,y) and g.banks(x,y)==g.banks(y,x),'not the same wound')
    assigned = p['names']['wire']
    views = {}
    for task in 'UVPM':
        v = w.view(b,r,task,'A')
        twin = dict(v,edges=g.display(g.without(other,y),assigned))
        require(dump(twin)==dump(v) and gate.show(v)==gate.show(twin),'different experience')
        checks = {}
        for option in (x,y):
            expr = ' '.join(g.display(option,assigned))
            for op in ('try','end'):
                require(gate.step(v,[op,expr])==gate.step(twin,[op,expr]),'action leak')
            checks[expr]=gate.evaluate(v,expr)['score']
        views[task] = dict(panel=v,score=checks)
    return dict(sources=names,roles=assigned,original=g.display(x,assigned),
                alternative=g.display(y,assigned),edits=edits,views=views)


if __name__=='__main__':
    out = prove()
    path = w.HERE/'twin.json'
    if '--write' in sys.argv:
        path.write_text(dump(out)+'\n')
    else:
        require(path.read_text()==dump(out)+'\n','different alternative')
    print(out['original'],out['alternative'],[(q['earned'],q['lost'],q['gained']) for q in out['edits']])
    print([z['score'] for z in out['views'].values()])

"""Pre-stated contrasts plus explicitly separated diagnostics on the 24 later seeds."""
import ast
import copy
from fractions import Fraction
import math
from . import book, world
from .surface import cell, parse

CELLS = set(range(100))
LEFT = {i for i in CELLS if i%10 < 5}
PILOT = tuple(range(16,24))
HOLDOUT = tuple(s for s in range(world.BLOCKS) if s not in PILOT)


def sign(deltas):
    wins = sum(x > 0 for x in deltas)
    losses = sum(x < 0 for x in deltas)
    n = wins + losses
    exact = (min(1., 2*sum(math.comb(n, i) for i in range(min(wins,losses)+1)) / (1 << n))
             if n else None)
    return dict(n=len(deltas),win=wins,loss=losses,tie=len(deltas)-n,p=exact,
                mean=float(sum(deltas)/len(deltas)) if deltas else None)


def response(node):
    try:
        return {i for i in CELLS if cell(node, i%10, i//10)}
    except (ValueError, ArithmeticError):
        return None


def influence(tree, node, value, before):
    # deepcopy's identity memo changes only this particular occurrence.
    changed = copy.deepcopy(tree,{id(node): ast.Constant(value=value)})
    after = response(changed)
    return None if after is None else dict(area=len(after),flipped=len(before ^ after))


def components(expr, target):
    out = dict(tested=0,matched=[],active=False)
    if not expr or not target:
        return out
    root = parse(expr)
    base = response(root)
    if base==target:
        return out
    for part in ast.walk(root):
        if part is root or not (isinstance(part,(ast.Compare,ast.BoolOp)) or
                  isinstance(part,ast.UnaryOp) and isinstance(part.op,ast.Not)):
            continue
        out['tested'] += 1
        if response(part) != target:
            continue
        effects = [influence(root,part,j,base) for j in (0,1)]
        active = any(v and v['flipped']>0 for v in effects)
        out['matched'].append(dict(piece=ast.get_source_segment(expr.strip(),part),
                                   zero=effects[0],one=effects[1],active=active))
        out['active'] |= active
    return out


def empty_contrast(origin, picked, fruit):
    inside = origin - fruit
    outside = CELLS - origin - fruit
    a,b = len(inside & picked),len(outside & picked)
    score = (Fraction(a,len(inside))-Fraction(b,len(outside)) if inside and outside else None)
    return score, (a,len(inside),b,len(outside))


def features(h):
    data={}
    for k, r in h.items():
        c = r['case']
        key = world.key(c['seed'],0,'F')
        origin = set(h[key]['answer']['picks'])
        here = set(r['answer']['picks'])
        seen = set(r['view']['fruit'])
        expr = r['info']['end']
        component = components(expr, origin) if c['gen'] else dict(active=False,tested=0,matched=[])
        reverse = components(expr, CELLS-origin) if c['gen'] and origin else dict(active=False)
        blank, counts = empty_contrast(origin,here,seen)
        data[k]=dict(same=int(r['same']),gap=int(r['with_observed_gap']),
                     opposite=int(r['complement']),part=int(component['active']),
                     either=int(r['same'] or component['active']),
                     reverse=int(r['complement'] or reverse['active']),
                     part_detail=component, reverse_detail=reverse, blank=blank,counts=counts,
                     allfruit=int(seen<=here), area=len(here), area0=len(origin),
                     hit=len(seen&here), missed=len(origin-here), added=len(here-origin),
                     empty=len(here-seen), fp_rate=Fraction(len(here-seen),len(CELLS-seen)) if seen!=CELLS else None,
                     score=r['answer']['score'],corr=r['phi'], tries=len(r['tests']),
                     left=origin==LEFT, leftnow=here==LEFT, literal=r['match']['literal'],
                     extended=r['match']['extended'], ast=r['match']['ast'],
                     origin_share=Fraction(len(origin&seen),len(seen)))
    return data


def paired(data, arm, g, field, seeds=range(world.BLOCKS), ref='S'):
    values=[]
    for seed in seeds:
        a,b = (world.key(seed,g,x) for x in (arm,ref))
        if a in data and b in data:
            x,y=data[a][field],data[b][field]
            if x is not None and y is not None:
                values.append((seed+1,x,y))
    summary=sign([x-y for _,x,y in values])
    return dict(summary,values=values,left=sum(x for _,x,_ in values),
                right=sum(y for _,_,y in values),missing=len(seeds)-len(values))


def primary(data, seeds=range(world.BLOCKS)):
    return [paired(data,'P',1,'same',seeds),paired(data,'D',2,'gap',seeds)]


def additional(data,seeds=HOLDOUT):
    return [paired(data,'P',1,'either',seeds),paired(data,'P',1,'blank',seeds)]


def cycles(d, seed, arm):
    rows=[d[world.key(seed,j,arm)] for j in range(1,5)]
    hits=[i+1 for i,v in enumerate(rows) if v['same']]
    return dict(first=min(hits) if hits else None,all4=len(hits)==4,
                three=all(v['same'] for v in rows[:2]) or
                      any(all(v['same'] for v in rows[i:i+3]) for i in (0,1)),
                double_return=bool(rows[1]['gap'] and rows[3]['gap']),
                alternation=all(rows[i]['opposite' if i%2==0 else 'same'] for i in range(4)))


def brief(d):
    for key,x in zip(('P1-v-S1','D2-v-S2 gap','24: shape or piece','24: blank'),
                     primary(d)+additional(d),strict=True):
        print(key,{k:v for k,v in x.items() if k not in ('values','left','right')})
    for k, v in d.items():
        if v['part']:
            print('component', k, v['part_detail']['matched'])


if __name__=='__main__':
    brief(features(book.replay()))

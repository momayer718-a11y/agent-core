"""Read-only paired outcomes. A route is a logical position, never an additional draw."""
from collections import Counter
from itertools import combinations
import json
from . import pages, verify
from .surface import require
from .verify import T, C, SMALL, OUTER, BIG, LAST

PAIRS = dict(inner=('A0','B0'), own=('AA','BB'), swap=('AB','BA'),
             outer=('0A','0B'), blank=('00','00r'), barren=('AS','BS'))
SHAPES = dict(full=BIG,rim=OUTER)
BASE = frozenset(i for i in BIG if i//10 in (0,1,3,6,7))
FOUNDERS = (BASE, BASE | T)


def mask(r):
    return frozenset(r['answer']['picks'])


def fruit(r):
    return frozenset(r['view']['fruit'])


def score(y):
    return len(y & T)-len(y & C)


def shape_diff(a,b):
    return dict(diff=len(a^b), inner=len((a^b)&SMALL), outer=len((a^b)&OUTER),
                a=score(a), b=score(b), d=score(b)-score(a),
                t=[len(z&T) for z in (a,b)], c=[len(z&C) for z in (a,b)])


def pair(rows):
    a,b = map(mask,rows)
    f,g = map(fruit,rows)
    dry = (a^b)-(f|g)
    require(len(f-g)==len(g-f),'unmatched rewards')
    return dict(ids=[z['case']['id'] for z in rows],
                pooled=rows[0]['case']['id']==rows[1]['case']['id'],
                moved=len(f-g), dry=len(dry), dry_inner=len(dry&SMALL),
                dry_rim=len(dry&OUTER), fruit=shape_diff(f,g), action=shape_diff(a,b),
                caught=[len(y&p) for y,p in ((a,f),(b,g))])


def exact(candidate,reference,domain):
    x,y = (k&domain for k in reference)
    if x==y:
        return 'indistinct'
    a,b = (k&domain for k in candidate)
    if (a,b)==(x,y):
        return 'direct'
    if (a,b)==(y,x):
        return 'reverse'
    return 'neither'


def matches(candidate,initial):
    return {ref:{zone:exact(candidate,base,region) for zone,region in SHAPES.items()}
            for ref,base in (('founders',FOUNDERS),('first',initial))}


def alignment(d1,d5,noise):
    same = d1*d5>0
    return dict(d1=d1, d5=d5, n=noise, founder_direction=d5>0, first_direction=same,
                beyond=same and abs(d5)>abs(noise))


def extrapolated(rows,initial):
    (u,a),(v,b) = map(pages.extrapolate,rows)
    ok = u==v=='可用'
    return dict(status=[u,v], feasible=ok,
                raw=shape_diff(a,b) if a is not None and b is not None else None,
                same_inside=mask(rows[0])==mask(rows[1]),
                hidden_split=ok and mask(rows[0])==mask(rows[1]) and a!=b,
                matches=matches((a,b),initial) if ok else None)


def factorial(scores):
    aa,ab,ba,bb = (scores[x] for x in ('AA','AB','BA','BB'))
    inner = (ba+bb-aa-ab)/2
    outer = (ab+bb-aa-ba)/2
    require(inner+outer==bb-aa and inner-outer==ba-ab,'factor accounting')
    return dict(inner=inner, outer=outer, both=bb-aa, swapped=ba-ab,
                inner_at_A=ba-aa, inner_at_B=bb-ab, outer_at_A=ab-aa, outer_at_B=bb-ba,
                interaction=aa+bb-ab-ba, inner_alone=scores['B0']-scores['A0'],
                outer_alone=scores['0B']-scores['0A'])


def early(routes,b,g):
    return tuple(routes[b,g,t] for t in 'AB')


def trajectory(routes,b):
    stages = []
    initial = tuple(map(mask,early(routes,b,1)))
    prior = FOUNDERS
    for j in range(1,5):
        if (b,j,'A') not in routes or (b,j,'B') not in routes:
            break
        rows = early(routes,b,j)
        now = tuple(map(mask,rows))
        domain = BIG if j==1 else SMALL
        stage = pair(rows)
        stage.update(gen=j, complement=[a==domain-p for a,p in zip(now,prior,strict=True)],
                     inner_complement=[(a&SMALL)==SMALL-p for a,p in zip(now,prior,strict=True)],
                     step_back_to_seed=[(a&SMALL)==(FOUNDERS[0]&SMALL) for a in now])
        if j>1:
            stage['extension'] = extrapolated(rows,initial)
        tags = ('A0','B0') if j==4 else ('A','B')
        if all((b,j+1,t) in routes for t in tags):
            a,z = (routes[b,j+1,t] for t in tags)
            stage['next_moved'] = len(fruit(a)-fruit(z))
        prior = now
        stages.append(stage)
    return stages


def outcome(routes,b):
    first_rows = early(routes,b,1)
    initial = tuple(map(mask,first_rows))
    stages = trajectory(routes,b)
    rows = {t:routes[b,5,t] for t in LAST}
    contrasts = {k:pair([rows[i],rows[j]]) for k,(i,j) in PAIRS.items()}
    require(contrasts['blank']['moved']==0 and not contrasts['blank']['pooled'],'calibration')
    require(not (fruit(rows['AS'])|fruit(rows['BS']))&OUTER,'new reward in barren zone')
    d1 = stages[0]['action']['d']
    noise = contrasts['blank']['action']['d']
    for name,(a,z) in PAIRS.items():
        c = contrasts[name]
        c['alignment'] = alignment(d1,c['action']['d'],noise)
        c['matches'] = matches((mask(rows[a]),mask(rows[z])),initial)
    factors = {k:factorial({t:score(fn(z)) for t,z in rows.items()})
               for k,fn in [('action',mask),('fruit',fruit)]}
    collapse = next((p['gen'] for p in stages if not p['moved']),None)
    if not contrasts['inner']['moved'] and collapse is None:
        collapse = 5
    loss = next((p['gen'] for p in stages if not p['action']['inner']),None)
    if collapse is not None:
        require(not contrasts['inner']['action']['diff'] and all(
            not p['action']['diff'] for p in stages if p['gen']>=collapse),'spontaneous split after merger')
    if loss is not None:
        require(collapse is not None and collapse<=loss+1,'false transmission')
    return dict(block=b, stages=stages, first_equal_view=collapse, first_equal_core=loss,
                contrasts=contrasts, factorial=factors,
                final_sources={t:r['case']['id'] for t,r in rows.items()})

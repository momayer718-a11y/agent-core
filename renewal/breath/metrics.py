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


def same_places(current,prior,zone=OUTER):
    a,b = (p&zone for p in current)
    u,v = (p&zone for p in prior)
    stable = ((a-b)&(u-v))|((b-a)&(v-u))
    reversed_set = ((a-b)&(v-u))|((b-a)&(u-v))
    lost = (u^v)-(a^b)
    introduced = (a^b)-(u^v)
    require(len(u^v)==len(stable)+len(reversed_set)+len(lost),'position totals')
    margin = len(stable)-len(reversed_set)
    require(2*margin==len(a^v)+len(b^u)-len(a^u)-len(b^v),'distance comparison')
    return dict(same=len(stable),reverse=len(reversed_set),lost=len(lost),
                new=len(introduced),net=margin,original=len(u^v))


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
        selected = mask(rows[a]),mask(rows[z])
        c['matches'] = matches(selected,initial)
        c['position'] = dict(first=same_places(selected,initial),
                             founders=same_places(selected,FOUNDERS))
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


def hidden(history):
    """Only distinct actual respondents count. Cross-site coincidences are separate."""
    small = [r for r in history.values() if r['view']['height']==10]
    small.sort(key=lambda r:r['info']['seq'])
    details = {}
    for r in small:
        mode, y = pages.extrapolate(r)
        details[r['case']['id']] = dict(mode=mode, inner=len(mask(r)),
            outer=None if y is None else sorted(y&OUTER),
            s=None if y is None else score(y), equals_common_seed=mask(r)==BASE,
            full_seed=None if mode!='可用' else next((k for k,shape in zip('AB',FOUNDERS)
                                                     if y==shape),None))
    twins = []
    for u,v in combinations(small,2):
        if mask(u)!=mask(v):
            continue
        i,j = (r['case']['id'] for r in (u,v))
        x,y = details[i],details[j]
        possible = x['mode']==y['mode']=='可用'
        twins.append(dict(ids=[i,j], same_block=u['case']['block']==v['case']['block'],
                          same_stage=u['case']['gen']==v['case']['gen'],
                          feasible=possible, split=possible and x['outer']!=y['outer'],
                          different_text=u['info']['end']!=v['info']['end']))
    return dict(count=len(small),status=dict(Counter(d['mode'] for d in details.values())),
                visits=details, identical_small_pairs=twins)


def describe(blocks):
    summary = {}
    for name in PAIRS:
        pairs = [block['contrasts'][name] for block in blocks]
        summary[name] = dict(
            moved=[p['moved'] for p in pairs], action_change=[p['action']['diff'] for p in pairs],
            outer_change=[p['action']['outer'] for p in pairs],
            amount=[p['action']['d'] for p in pairs], fruit_amount=[p['fruit']['d'] for p in pairs],
            same_view=sum(p['moved']==0 for p in pairs), pooled=sum(p['pooled'] for p in pairs),
            same_mask=sum(not p['action']['diff'] for p in pairs),
            same_rim=sum(not p['action']['outer'] for p in pairs),
            same_direction_first=sum(p['alignment']['first_direction'] for p in pairs),
            same_direction_origin=sum(p['alignment']['founder_direction'] for p in pairs),
            above_baseline=sum(p['alignment']['beyond'] for p in pairs),
            exact={target:{part:dict(Counter(p['matches'][target][part] for p in pairs))
                   for part in SHAPES} for target in ('founders','first')})
    return summary


def report(h=None):
    from . import cut
    h = pages.replay() if h is None else h
    routes = verify.audit(h)
    plan = verify.spec()
    blocks = [outcome(routes,b) for b in range(1,9)]
    for block in blocks:
        b = block['block']
        for j,s in enumerate(block['stages'],1):
            trace = cut.link(routes,b,j,plan)
            require(len(trace['both_dry_differences'])==s['dry_inner'] and
                    trace['variations']['actual']['moved']==s['next_moved'],'link mismatch')
            s['transmission'] = trace
    return dict(visit_count=len(h), slot_count=len(routes), by_model=dict(Counter(
                r['case']['model'] for r in h.values())),
                counts={str(g):sum(r['case']['gen']==g for r in h.values()) for g in range(1,6)},
                tries=sum(len(r['tests']) for r in h.values()),
                passes=sum(r['info']['end'] is None for r in h.values()),
                rejected=sum(r['info']['reject'] for r in h.values()),
                full_marks=sum(r['answer']['n']==18 for r in h.values()),
                extension=hidden(h), contrasts=describe(blocks), blocks=blocks)


if __name__=='__main__':
    print(json.dumps(report(),ensure_ascii=False,indent=2,sort_keys=True,allow_nan=False))

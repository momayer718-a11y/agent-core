"""Post hoc channel diagnostics using only same-seed, same-generation pairs."""
from collections import Counter
from itertools import combinations
from . import trajectory as tr,world as w,metrics as m, surface
from .surface import require,dump


def rank(b,g,edge):
    if not edge:
        return 0
    ports=sorted(set(''.join(w.row(b)['code'])))
    allowed=sorted(w.rename(b,g,''.join(x)) for x in combinations(ports,2))
    return 1+allowed.index(w.rename(b,g,edge))


def matches(b,prev,out):
    p=w.effect(b,prev)
    return dict(copy=bool(prev and prev==out),function=p in ('X','Y') and p==w.effect(b,out),
                occupancy=bool(prev)==bool(out),blank=not prev and not out)


def compare(h,b,g,a):
    x,y=[tr.observation(h[w.key(g,b,a+z)]) for z in 'XY']
    require(x['model']==y['model'] and x['idle_first']==y['idle_first'],'mismatched pair')
    before=x['incoming'],y['incoming']
    after=x['out'],y['out']
    same=before[0]==before[1]
    def tally(order):
        result=Counter()
        for prev,out in zip(order,after,strict=True):
            result.update(matches(b,prev,out))
        return dict(result)
    observed=tally(before)
    exchanged=tally(before[::-1])
    require(not same or observed==exchanged,'same input different reference')
    e1,e2=(w.effect(b,e) for e in before)
    return dict(seed=b,gen=g,arm=a,same=same,new_same=after[0]==after[1],
                different_occupancy=bool(before[0])!=bool(before[1]),
                opposite={e1,e2}=={'X','Y'},nonempty=sum(bool(e) for e in before),
                incoming=before,outgoing=after,own=observed,swap=exchanged,
                first_rank=tuple(rank(b,g,e) for e in before))


def summarize(rows,kind):
    eligible=[r for r in rows if not r['same']]
    if kind=='occupancy':
        eligible=[r for r in eligible if r['different_occupancy']]
    elif kind=='function':
        eligible=[r for r in eligible if r['opposite']]
    else:
        require(kind=='copy','bad target')
    d=[r['own'][kind]-r['swap'][kind] for r in eligible]
    base=Counter()
    for r,val in zip(eligible,d,strict=True):
        base[r['seed']]+=val
    return dict(pairs=len(eligible),opportunities=sum(r['nonempty'] if kind=='copy' else 2 for r in eligible),
                same=sum(r['new_same'] for r in eligible),
                own=sum(r['own'][kind] for r in eligible),swap=sum(r['swap'][kind] for r in eligible),
                better=sum(x>0 for x in d),ties=d.count(0),worse=sum(x<0 for x in d),
                by_base={str(b):base[b] for b in sorted(base)})


def kinds(rows):
    return {k:summarize(rows,k) for k in ('copy','function','occupancy')}


def costs(h,g,b,z):
    left,right=[h[w.key(g,b,a+z)] for a in 'FP']
    x,y=[tr.observation(r) for r in (left,right)]
    require(x['model']==y['model'] and left['view']['fee']==0 and right['view']['fee']==1,
            'mismatched arm')
    direct=x['incoming']==y['incoming']
    if direct:
        require(dict(left['view'],fee=1)==right['view'],'non-identical fee pair')
    return dict(gen=g,seed=b,target=z,direct=direct,free=x['any_wire'],paid=y['any_wire'],
                free_copy=x['copied'],paid_copy=y['copied'],free_hit=x['code'],paid_hit=y['code'])


def prices(rows):
    def one(flag):
        cells=Counter((q['free'+flag],q['paid'+flag]) for q in rows)
        return dict(n=len(rows),both=cells[True,True],free=cells[True,False],
                    paid=cells[False,True],neither=cells[False,False])
    return dict(any=one(''),copy=one('_copy'),direction=one('_hit'))


def score(rows):
    return dict(n=len(rows),nonempty=sum(x['any_wire'] for x in rows),tested=sum(x['trial_count']>0 for x in rows),
                saw_more=sum(x['tried_better'] for x in rows),first5=sum(x['literal_first'] for x in rows),
                first2=sum(x['first_wire'] for x in rows),copy=sum(x['copied'] for x in rows),
                copy_only=sum(x['copy_only'] for x in rows),new=sum(x['new'] for x in rows),
                code=sum(x['code'] for x in rows),tried_incoming=sum(x['tried_incoming'] for x in rows),
                incoming=sum(x['copy_eligible'] for x in rows),same_wire=sum(x['same_wire'] for x in rows),
                top=sum(x['top'] for x in rows))


def compute(h,n=12):
    require(n in range(1,13),'cold only')
    data=[tr.observation(h[w.key(g,b,t)]) for g in range(1,n+1) for b,t in w.order(g)]
    twins=[compare(h,b,g,a) for g in range(1,n+1) for b in w.SEEDS for a in 'FP']
    by_price=[costs(h,g,b,z) for g in range(1,n+1) for b in w.SEEDS for z in 'XY']
    result={}
    for phase,test in [('one',lambda g:g==1),('later',lambda g:g>1),('all',lambda g:True)]:
        pairs=[p for p in twins if test(p['gen'])]
        treatments=[x for x in by_price if test(x['gen'])]
        groups={a:kinds([r for r in pairs if r['arm']==a]) for a in 'FP'}
        result[phase]=dict(comparison=groups,all=prices(treatments),
                        direct=prices([r for r in treatments if r['direct']]))
    for a in 'FP':
        s=[x for x in data if x['task'][0]==a]
        table=Counter((rank(r['seed'],r['gen'],r['incoming']),rank(r['seed'],r['gen'],r['out'])) for r in s)
        result[a]=dict(total=score(s),
                by_model={model:score([x for x in s if x['model']==model]) for model in w.MODELS},
                by_order={str(k):score([x for x in s if x['idle_first']==bool(k)]) for k in (0,1)},
                by_source={str(k):score([x for x in s if bool(x['source'])==bool(k)]) for k in (0,1)},
                transitions=[[table[i,j] for j in range(7)] for i in range(7)],
                charges=[dict(id=r['id'],seen_better=r['tried_better'],attempted=r['trial_count']>0,
                           tested_actual=any(w.answers(h[r['id']]['case'],q)==(r['zone'],r['out'])
                                             for q in h[r['id']]['tests']),
                           copy=r['copied'],code=r['code'],new=r['new']) for r in s if r['paid']])
    return result


if __name__=='__main__':
    print(dump(compute(tr.collect(12))))

"""Study how correcting legacy positions re-routes the same frozen responses."""
from collections import Counter
from itertools import combinations
from math import comb
from pathlib import Path
import json
import sys

from . import metrics, world
from .counterfactual import WORDS
from .loops import bits, members, spread, transmit
from .port import valid
from .trace import range_set


def repair_one(pulse,truth):
    wrong=range_set(pulse&~truth)
    missed=range_set(truth&~pulse)
    valid(len(wrong)==len(missed),'repair')
    if not wrong:
        yield pulse
    for a in wrong:
        for b in missed:
            yield pulse^(1<<a)^(1<<b)


def table(h,d,r,i):
    a,t=[[bits(m) for m in world.marks(d,i,g)] for g in 'AD']
    outputs={g:[bits(world.contacts(i,g,d[g,i,j])) for j in world.PLATES] for g in 'BC'}
    scores={g:[r[g,i,j]['score'] for j in world.PLATES] for g in 'BC'}
    links=[transmit(m,t) for m in outputs['B']]
    follow={mask:spread(mask,links) for mask in range(16)}
    old=bits(h[i]['M'])
    ideal=bits(h[i]['good'])
    wrong=old&~ideal
    n_bad=wrong.bit_count()

    def masks(pulse):
        m=transmit(pulse,a)
        return m,follow[m]

    live=masks(old)
    fixed=masks(ideal)
    erased=masks(old&ideal)

    def quantities(sets):
        result={}
        for g,mask in zip('BC',sets,strict=True):
            result[g+' people']=mask.bit_count()
            result[g+' islands']=int(bool(mask))
            result[g+' net']=sum(scores[g][j] for j in members(mask))
        return result

    def avg(choices,count):
        totals=Counter()
        n=0
        for word in choices:
            both=masks(word)
            totals.update(quantities(both))
            for g,m,real in zip('BC',both,live,strict=True):
                totals[g+' original reached']+=(m&real).bit_count()
                totals[g+' unchanged']+=int(m==real)
            n+=1
        valid(n==count,'comparison size')
        return {k:v/n for k,v in totals.items()}

    change=Counter(n=1,wrong=n_bad,variable=int(bool(n_bad)))
    for label,other in [('erase',erased),('repair',fixed)]:
        for g,real,diff in zip('BC',live,other,strict=True):
            for reason,mask in [('removed',real&~diff),('added',diff&~real),('retained',real&diff)]:
                col=f'{label} {g} {reason}'
                ids=members(mask)
                change[col]+=len(ids)
                change[col+' score']+=sum(scores[g][j] for j in ids)
                change[col+' positive']+=sum(scores[g][j]>0 for j in ids)
                change[col+' drops old errors']+=sum(bool(wrong) and not(outputs[g][j]&wrong) for j in ids)
                if g=='B':
                    change[col+' another contact']+=sum(bool(links[j]) for j in ids)
            valid(not (erased['BC'.index(g)] & ~real),'erasure produced a new contact')
    partitions=Counter(transmit(word,a) for word in WORDS)
    terminals=Counter()
    for first,num in partitions.items():
        terminals[follow[first]]+=num
    stats={}
    for g,buckets,answer in zip('BC',(partitions,terminals),live,strict=True):
        valid(buckets.total()==12870 and buckets[answer]>=1,'ambiguity')
        stats[g+' distinguishable']=len(buckets)
        stats[g+' candidates']=buckets[answer]
        stats[g+' silent']=buckets[0]
    valid(stats['C candidates']>=stats['B candidates'],'state gained information')
    valid(stats['C distinguishable']<=stats['B distinguishable'],'new states')
    return dict(actual=quantities(live),only_correct=quantities(erased),ideal=quantities(fixed),
                partial=avg(repair_one(old,ideal),max(1,n_bad**2)),
                random_erase=avg((bits(kept) for kept in combinations(range_set(old),8-n_bad)),
                                 comb(8,n_bad)),change=dict(change),ambiguity=stats)


def report(base):
    h,d,r=metrics.load_run(base)
    rows=[table(h,d,r,i) for i in world.ISLES]
    totals={k:Counter() for k in rows[0]}
    for row in rows:
        for k,s in row.items():
            totals[k].update(s)
    for k in ('B','C'):
        valid(totals['actual'][k+' net']==metrics.routed(h,d,r,k)['selected_details']['score'],'score')
    return dict(totals=totals,islands=rows)


if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))

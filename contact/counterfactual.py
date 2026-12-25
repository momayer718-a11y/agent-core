"""Counterfactual geometry at fixed actions and payoffs. No new model samples."""
from collections import Counter
from fractions import Fraction
from itertools import combinations
import json
from pathlib import Path
import sys

from . import metrics, world
from .loops import bits, members, transmit
from .port import valid

WORDS = tuple(bits(a) for a in combinations(world.SITES,8))


def adjacent(original):
    for up in world.SITES:
        if original & (1<<up):
            continue
        for down in world.SITES:
            if original & (1<<down):
                yield (original | (1<<up)) & ~(1<<down)


def pool(words, plates, utility, ref):
    patterns=Counter(transmit(p,plates) for p in words)
    alive=sum(v for k,v in patterns.items() if k)
    on=sum(k.bit_count()*v for k,v in patterns.items())
    credited=0
    right=0
    matched=0
    conditional_total=0
    for mask,n in patterns.items():
        score=sum(utility[p] for p in members(mask))
        credited+=score*n
        right+=n*int(bool(mask&1))
        if mask.bit_count()==ref.bit_count():
            conditional_total+=score*n
            matched+=n
    return dict(n=patterns.total(),fired=alive,objects=on,net=credited,right=right,
                same_set=patterns[ref],same_count=matched,conditional=conditional_total,
                masks=dict(sorted(patterns.items())))


def exact_reference(h,d,r):
    result=[]
    same_fee=Fraction(0)
    for i in world.ISLES:
        inputs=[bits(x) for x in world.marks(d,i,'A')]
        score=[r['B',i,j]['score'] for j in world.PLATES]
        current=bits(h[i]['M'])
        selected=transmit(current,inputs)
        total=pool(WORDS,inputs,score,selected)
        damaged=pool(adjacent(current),inputs,score,selected)
        valid(total['objects']==849*sum(bool(m) for m in inputs),'physical basin mass')
        valid(damaged['n']==64 and total['same_count']>=1,'counterfactual count')
        same_fee+=Fraction(total['conditional'],total['same_count'])
        result.append(dict(island=i+1,original=selected,all=total,damaged=damaged))
    aggr={}
    for kind in ('all','damaged'):
        n=result[0][kind]['n']
        aggr[kind]={m:sum(v[kind][m] for v in result)/n
                    for m in ('fired','objects','net','right','same_set')}
        aggr[kind]['unmoved_awake']=sum(v[kind]['same_set'] for v in result if v['original'])/n
        aggr[kind]['preserve_any']=sum(
            sum(mass for mask,mass in v[kind]['masks'].items() if mask&v['original']) for v in result
        )/n
    return dict(expected=aggr,equal_count_net=float(same_fee),cases=result)


def relay(h,d,r):
    # Only source pulses are replaced. Panel layout and the observed responses
    # remain unchanged. All C outputs below are from their own scored tasks.
    rows=[]
    for i in world.ISLES:
        a=world.marks(d,i,'A')
        b=world.marks(d,i,'D')
        cases={}
        for name in ('T','F','M','Tf','Ff','Mf','Ts','Fs','Ms','absent'):
            signal=set(h[i][name]) if name!='absent' else set()
            for rev in (False,True) if name not in ('absent',) else (False,):
                word=set(world.SITES)-signal if rev else signal
                first=world.touch(word,a)
                second=set()
                for j in first:
                    second.update(world.touch(world.contacts(i,'B',d['B',i,j]),b))
                name2=name+('-inverted' if rev else '')
                cases[name2]=dict(
                    awake=len(first),next=len(second),
                    live=int(bool(first)),continues=int(bool(second)),
                    primary=sum(r['B',i,j]['score'] for j in first),
                    secondary=sum(r['C',i,j]['score'] for j in second),
                    direct=sum(r['B',i,j]['direct'] for j in first),
                    apt=int(0 in first),presence=int(3 in first),
                    exact=int(any(word==x for x in a)))
        rows.append(cases)
    return {s:{key:sum(row[s][key] for row in rows) for key in rows[0][s]} for s in rows[0]}


def report(base):
    h,d,r=metrics.load_run(base)
    return dict(exchange=exact_reference(h,d,r),patterns=relay(h,d,r))


if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1]).resolve()),ensure_ascii=False,indent=2,sort_keys=True))

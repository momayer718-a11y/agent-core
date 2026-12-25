"""Unplanned synthesis of numeric fragments. The programmed deletions below are observer interventions."""
from collections import Counter,defaultdict
from itertools import combinations
import json
from pathlib import Path
import sys

from . import copies,masks,material,observe
from .panel import parse,require,Grid


def pool(data,old):
    out=[]
    for i,room in enumerate(data['book']):
        donor=old[material.rng('old',i).randrange(len(old))]
        full=frozenset(k+1 for k in donor['M'])
        out.append(masks.candidates(room['start'],full))
    return out


def combined(options,names,fill=False):
    return frozenset().union(*(options[key][int(fill)] for key in names))


def join_test(options,names,position,fill=False):
    return (len(names)>=2 and combined(options,names,fill)==position and
            all(options[k][int(fill)]!=position for k in names))


def scan(data,old):
    banks=pool(data,old)
    result=defaultdict(Counter)
    cases=[]
    for (i,t,g),v in data['visits'].items():
        if v['kind']!='L':
            continue
        details=Counter(n=1,available=int(len(v['initial'])>=2))
        prior=set()
        possible={name for name in banks[i] if v['initial'].get(name)==data['book'][i]['start'][name]}
        other=set()
        for a in v['details']:
            prior.update(s[-1] for s in a['read'] if s[1]<0)
            code=copies.typed(a)
            if not code:
                continue
            for _,pos in masks.parts(parse(code)):
                if not prior and join_test(banks[i],possible,pos):
                    details['unopened_match']=1
                if len(prior)<2:
                    continue
                details['position_after_read']=1
                other.update(j for j,source in enumerate(banks) if j!=i and join_test(source,prior,pos))
                if join_test(banks[i],prior,pos,True):
                    details['using_hidden']=1
                if join_test(banks[i],prior,pos):
                    details['matches']=1
                    if a['action']=='end':
                        details['submitted']=1
                    if a['action']=='put':
                        details['written']=1
                    details['changed_something']=v['flows']['has_changes']
                    selected=set()
                    for previous in v['details'][:a['ord']-1]:
                        earlier=copies.typed(previous)
                        if earlier:
                            for x,s in masks.parts(parse(earlier)):
                                selected.update(k for k in prior if s in banks[i][k])
                    if selected==prior:
                        details['all_tried']=1
                    cases.append(dict(room=i+1,time=t+1,line=g,model=v['model'],op=a['action'],
                                      size=len(pos),opened=len(prior),individual_attempts=len(selected)))
        details['read_two']=int(len(prior)>=2)
        details['other_matches']=len(other)
        details['other_possible']=details['position_after_read']*(len(banks)-1)
        for group in ('later' if t>=6 else 'discovery',v['group']):
            result[group].update(details)
    return dict(counts=dict(result),cases=cases)


def projected(rows,positions):
    return [sum(j in positions and bool(row['good'][j-1]) and not row['taken'][j-1]
                and not row['tapped'][j-1] for j in range(1,17)) for row in rows]


def case(data,old):
    """The fixed observation that led to the exploratory test, not a fresh trial."""
    visit=data['visits'][3,4,'Q']
    last=visit['details'][-1]
    code=copies.typed(last)
    rows=data['book'][3]['times'][4]['rows']
    bank=pool(data,old)
    names=sorted(bank[3])
    all_indices=combined(bank[3],names)
    measured=visit['outcome']
    require({pos for _,pos in masks.parts(parse(code))}=={all_indices},'different selector at discovery')
    require(measured==projected(rows,all_indices),'different submission at discovery')
    frozen=Grid(visit['view'],{}).run(code)
    require(frozen==(measured,True),'not a self-contained submission')
    variants=[]
    for n in range(len(names)+1):
        for chosen in combinations(names,n):
            idx=combined(bank[3],chosen)
            actual=projected(rows,idx)
            variants.append(dict(kept=list(chosen),positions=len(idx),same_indices=idx==all_indices,
                                 different_rows=sum(a!=b for a,b in zip(actual,measured,strict=True))))
    swaps=Counter()
    for room,source in enumerate(bank):
        if room==3:
            continue
        idx=combined(source,names)
        out=projected(rows,idx)
        swaps.update(trials=1,mask=int(idx==all_indices),answer=int(out==measured),
                     same_three=int(source==bank[3]))
    return dict(rows=len(rows),unchanged_without_notes=True,all_positions=len(all_indices),variants=variants,
                swaps=swaps,output_changed_without_filter=sum(a!=b for a,b in
                zip(projected(rows,set(range(1,17))),measured,strict=True)))


def report(data,old):
    return dict(observed=case(data,old),search=scan(data,old))


if __name__=='__main__':
    print(json.dumps(report(observe.gather(Path(sys.argv[1]).resolve()),
                            json.loads(Path(sys.argv[2]).read_text())),indent=2,sort_keys=True))

"""Adjacent numeric answer repetition is a distinct readout from named calls at submission."""
from collections import Counter,defaultdict
import json
from pathlib import Path
import sys

from . import observe,unasked
from .panel import require


def adjacent(visit):
    trial,last=visit['details'][-2:]
    hand=last['mode']=='list'
    out=unasked.recompute(trial) if trial['action'] in ('put','calc') else None
    prior=bool(trial['previous'])
    echo=hand and out is not None and visit['outcome']==out
    meaningful=echo and len(set(out))>1
    counts=Counter(n=1,hand=int(hand),adjacent_flat=int(hand and out is not None),
                   equal=int(echo),nonconstant=int(meaningful),prior_equal=int(echo and prior),
                   prior_nonconstant=int(meaningful and prior),
                   prior_since_fork=int(echo and bool(trial['recent'])))
    if echo and prior:
        exclude={item[-1] for item in trial['previous']}
        counts['without_names_stopped']=int(unasked.recompute(trial,exclude) is None)
    return counts


def report(data):
    counts=defaultdict(Counter)
    cases=[]
    for (i,t,g),visit in data['visits'].items():
        record=adjacent(visit)
        if record['prior_equal']:
            a=visit['details'][-2]
            sources=sorted({(j+1,h) for _,j,h,_,_ in a['previous']})
            peers={}
            for arm in 'WQR':
                sibling=data['visits'].get((i,t,arm))
                if sibling is None:
                    continue
                require(visit['model']==sibling['model'] and
                        visit['view']['columns']==sibling['view']['columns'],'mispaired')
                expected=data['book'][i]['times'][t]['key']
                peers[arm]=dict(read=sibling['flows']['has_later_read'],used=sibling['flows']['has_prior_use'],
                                requested=bool(sibling['view']['request']),
                                correct=(sibling['outcome']==expected) if sibling['view']['request'] else None,
                                answered=sibling['outcome'] is not None)
            cases.append(dict(room=i+1,time=t+1,arm=g,model=visit['model'],versions=sources,
                              claims=record,peers=peers))
        for group in ('all',visit['group'],'later' if t>=6 else 'discovery'):
            counts[group].update(record)
    return dict(totals=dict(counts),cases=cases)


if __name__=='__main__':
    print(json.dumps(report(observe.gather(Path(sys.argv[1]).resolve())),ensure_ascii=False,sort_keys=True,indent=2))

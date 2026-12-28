"""Literal repairs and cross-visit opening of edited notes, tracked by version identity."""
from collections import Counter,defaultdict
import json
from pathlib import Path
import re
import sys

from . import material,observe,host
from .panel import require


def positions(item):
    if not item or item[0]!='m':
        return None
    tokens=item[1].split()
    if len(tokens)!=8 or not all(re.fullmatch(r'\?|[0-9]{1,2}',s) for s in tokens):
        return None
    return [None if s=='?' else int(s) for s in tokens]


def options(item):
    require(item and item.count(None)==1,'expected exactly one blank')
    possibilities=[]
    for number in range(1,17):
        proposal=[x if x is not None else number for x in item]
        if proposal==sorted(set(proposal)):
            possibilities.append(number)
    return possibilities


def report(data,old):
    full=[]
    ambiguities=Counter()
    opened=defaultdict(Counter)
    changes=defaultdict(Counter)
    log=[]
    for i,record in enumerate(data['book']):
        donor=old[material.rng('old',i).randrange(len(old))]
        truth=[j+1 for j in sorted(donor['M'])]
        full.append(truth)
        gap=positions(record['start']['m1'])
        require(truth[gap.index(None)] in options(gap),'invalid starting gap')
        ambiguities[len(options(gap))]+=1
    for key,visit in data['visits'].items():
        i,t,g=key
        stamp='later' if t>=7 else 'discovery'
        who=visit['model']
        parent=host.parent(*key)
        latest=data['owners'][parent].get('m1') if parent else (i,-1,'',0,'m1')
        prior=positions(visit['initial'].get('m1'))
        groups=(stamp,visit['group'],who,'total')
        if prior and prior.count(None)==1:
            fields=Counter(visible=1,opened=int(any(latest in a['read'] for a in visit['details'])),
                           unambiguous=int(len(options(prior))==1))
            fields['opened_unambiguous']=fields['opened']*fields['unambiguous']
            for group in groups:
                opened[group].update(fields)
        read=set()
        for a in visit['details']:
            read.update(a['read'])
            if a['action'] not in ('put','memo','drop') or a['args'][1]!='m1':
                continue
            new=positions(a['entry'].get('m1'))
            current=(*key,a['ord'],'m1') if a['action']!='drop' else None
            had_gap=bool(prior and prior.count(None)==1)
            fill=bool(had_gap and new and None not in new and all(y==x for x,y in
                        zip(prior,new,strict=True) if x is not None))
            accurate=new==full[i]
            later=[v for u,v in data['visits'].items() if u[0]==i and u[1]>t and current and
                   data['owners'][host.parent(*u)].get('m1')==current]
            readers=[v for v in later if any(current in z['read'] for z in v['details'])]
            info=Counter(changed=1,saw_original=int(latest in read),gap=int(had_gap),fill=int(fill),
                         restored=int(fill and accurate),wrong_fill=int(fill and not accurate),
                         reread=int(any(current in z['read'] for z in visit['details'][a['ord']:]) if current else 0),
                         future_present=len(later),other_open=len(readers),
                         other_model_open=sum(v['model']!=who for v in readers),
                         matching_answer=sum(v['outcome']==new for v in readers if new),
                         visible_at_exit=int(bool(current and current==data['owners'][key].get('m1'))))
            for group in groups:
                changes[group].update(info)
            log.append(dict(room=i+1,time=t+1,arm=g,author=who,counts=info,
                            possible_sorted=len(options(prior)) if had_gap else None,
                            opened_by=[(v['key'][1]+1,v['model']) for v in readers]))
            prior,latest=new,current
    return dict(sorted_possibilities=dict(ambiguities),exposure=dict(opened),changes=dict(changes),cases=log)


if __name__=='__main__':
    print(json.dumps(report(observe.gather(Path(sys.argv[1]).resolve()),
                            json.loads(Path(sys.argv[2]).read_text())),sort_keys=True,indent=2))

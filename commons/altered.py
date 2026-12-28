"""Natural history of the two observed gap fills and an explicitly off-site input substitution."""
from collections import Counter
from itertools import combinations
from pathlib import Path
import json
import sys

from . import copies,host,masks,material,observe,repairs,union
from .panel import parse,require


def runs(nums):
    return 1+sum(b!=a+1 for a,b in zip(nums,nums[1:]))


def alternatives(item,full):
    gap=item.index(None)
    paths={}
    for missing in repairs.options(item):
        cells=item.copy()
        cells[gap]=missing
        paths[missing]=runs(cells)
    minimum=min(paths.values())
    best=[n for n in paths if paths[n]==minimum]
    return dict(possible=len(paths),minimum=minimum,optimal=len(best),source_runs=runs(full),
                source_optimal=int(full[gap] in best),source_only=int([full[gap]]==best))


def event(visit,version,full,concrete):
    i,t,g=visit['key']
    seen=False
    explicit=False
    matches=False
    source=False
    addressed=False
    new=False
    was_blank=False
    for a in visit['details']:
        if version in a['read']:
            seen=True
            explicit|=len(a['args'])>1
            was_blank|=len(a['args'])==1
        if a['action'] in ('memo','put','drop') and a['args'][1]=='m1':
            new=True
        if seen:
            if a['args'] and a['args'][0] in ('calc','put','end'):
                address=a['args'][2:] if a['args'][0]=='put' else a['args'][1:]
                addressed|=any(s=='m1' for s in address)
            expr=copies.typed(a)
            if expr and visit['kind']=='L':
                for node,pos in masks.parts(parse(expr)):
                    matches|=pos==set(concrete)
                    source|=pos==set(full)
    return dict(tick=t+1,line=g,kind=visit['kind'],model=visit['model'],seen=seen,all_read=was_blank,
                specific=explicit,own_selection=matches,source_selection=source,used_name=addressed,edited=new,
                submitted=visit['outcome'] is not None,exact_copy=bool(seen and visit['outcome']==concrete),
                any_calc=bool(visit['flows']['has_calc']))


def replay(rows,options,real):
    known,full=options['m1']
    use={'known':known,'source':full,'written':frozenset(real)}
    groups={}
    for label in ('single','union'):
        base=frozenset() if label=='single' else union.combined(options,['m0','m2'])
        results={k:union.projected(rows,base|idx) for k,idx in use.items()}
        group={}
        for a,b in combinations(use,2):
            group[a+'_'+b]=sum(x!=y for x,y in zip(results[a],results[b],strict=True))
        groups[label]=group
    return groups


def report(data,old):
    settings=union.pool(data,old)
    ambient=Counter()
    descriptions=[]
    for i,record in enumerate(data['book']):
        spec=settings[i]
        item=repairs.positions(record['start']['m1'])
        full=sorted(spec['m1'][1])
        choices=alternatives(item,full)
        single=choices['possible']==1
        ambient.update(n=1,unambiguous=int(single),unique_min=int(choices['optimal']==1),
                       source_optimal=choices['source_optimal'],source_only=choices['source_only'],
                       ambiguous_only_success=choices['source_only'] if not single else 0,
                       ambiguous_excludes=int(not single and not choices['source_optimal']))
        if i not in (9,14):
            continue
        start=9 if i==9 else 6
        k=i,start,'Q'
        if k not in data['owners']:
            continue
        version=data['owners'][k]['m1']
        require(version[:3]==k,'expected observed edit')
        concrete=repairs.positions(data['versions'][version])
        following=[]
        controls=[]
        for t in range(start+1,13):
            key=i,t,'Q'
            if key not in data['visits']:
                continue
            visitor=data['visits'][key]
            if data['owners'][host.parent(*key)].get('m1')==version:
                following.append(event(visitor,version,full,concrete))
            if t>=11:
                peer=i,t,'W'
                other=data['visits'][peer]
                require(visitor['model']==other['model'] and visitor['view']==other['view'] and
                        not visitor['view']['request'],'not a quiet matched pair')
                a=visitor['initial']
                b=other['initial']
                diff=sorted(n for n in set(a)|set(b) if a.get(n)!=b.get(n))
                left=data['owners'][host.parent(*key)].get('m1')
                right=data['owners'][host.parent(*peer)].get('m1')
                controls.append(dict(tick=t+1,keys=diff,
                                     Q=event(visitor,left,full,concrete),W=event(other,right,full,concrete)))
        eligible=[t for t in [11,12] if record['times'][t]['kind']=='L']
        require(len(eligible)==1,'unmatched last batch')
        last=eligible[0]
        summary=dict(room=i+1,created=start+1,correct=concrete==full,source=full[item.index(None)],
                     typed=concrete[item.index(None)],written_runs=runs(concrete),**choices,
                     after=following,first_three=sum(v['seen'] for v in following[:3]),
                     total_read=sum(v['seen'] for v in following),matched=controls)
        if (i,last,'Q') in data['visits']:
            summary['offline']=replay(record['times'][last]['rows'],spec,concrete)
        descriptions.append(summary)
    return dict(background=ambient,observed=descriptions)


if __name__=='__main__':
    print(json.dumps(report(observe.gather(Path(sys.argv[1]).resolve()),
                            json.loads(Path(sys.argv[2]).read_text())),sort_keys=True,indent=2))

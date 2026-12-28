"""Conservative evidence for non-name copying and the fates of versions in snapshots."""
import ast
from collections import Counter,defaultdict
import json
from pathlib import Path
import sys

from . import observe,host,material
from .panel import parse,require,Grid


def tree(code):
    node=parse(code)
    if isinstance(node,(ast.Constant,ast.Name)):
        return None
    return ast.dump(node)


def typed(act):
    if act['pending'] or not act['expr']:
        return None
    return act['entry'][act['args'][1]][1] if act['action']=='put' else act['expr']


def comparison(answer,body):
    nums=[int(a) if a!='?' else None for a in body.split()]
    require(len(nums)==len(answer)==8,'eight-position fragment')
    known=[a for a in nums if a is not None]
    seq=all(a==b for a,b in zip(answer,nums,strict=True) if b is not None)
    same=len(set(answer))==8 and len(set(known))==len(known) and set(known)<=set(answer)
    return int(seq),int(same)


def seeds(data):
    reports=defaultdict(Counter)
    examples=[]
    offset=Counter()
    n=len(data['book'])
    for (i,t,g),v in data['visits'].items():
        if v['kind']!='L' or v['view']['count']!=8:
            continue
        opened={s[-1] for a in v['details'] for s in a['read'] if s[1]==-1}
        result=v['outcome']
        con=Counter(visits=1,attempt=int(result is not None),read_any=int(bool(opened)),
                    eligible=int(bool(opened) and result is not None))
        if con['eligible']:
            for j in range(n):
                other=data['book'][(i+j)%n]['start']
                marks={name:comparison(result,other[name][1]) for name in sorted(opened)}
                seq=max(z[0] for z in marks.values())
                bag=max(z[1] for z in marks.values())
                offset[str(j)+' order']+=seq
                offset[str(j)+' set']+=bag
                if j:
                    con['other_order']+=seq
                    con['other_set']+=bag
                    con['others']+=1
                else:
                    con['own_order']+=seq
                    con['own_set']+=bag
                    if seq or bag:
                        examples.append(dict(room=i+1,tick=t+1,line=g,matches=marks))
        for label in ('all',v['group'],'requested' if v['view']['request'] else 'unrequested'):
            reports[label].update(con)
    return dict(by_line=dict(reports),positions=offset,examples=examples)


def restoration(data,old):
    """Retrospective check for apparent gap recovery. Never infer intention from agreement."""
    totals=defaultdict(Counter)
    cases=[]
    for i,item in enumerate(data['book']):
        require(item['start']==material.initial(old,i),'wrong notes')
    for (i,t,g),v in data['visits'].items():
        answer=v['outcome']
        if v['kind']!='L' or not answer or len(answer)!=8:
            continue
        opened={s[-1] for a in v['details'] for s in a['read'] if s[1]==-1}
        if 'm1' not in opened:
            continue
        text=data['book'][i]['start']['m1'][1]
        source=old[material.rng('old',i).randrange(len(old))]
        full=[k+1 for k in sorted(source['M'])]
        require(comparison(full,text)[0],'gap material')
        ordered=comparison(answer,text)[0]
        fields=Counter(exposed_answers=1,seven=ordered,restored=int(full==answer),
                       sequence=int(answer==list(range(1,9))))
        for label in (v['group'],'all'):
            totals[label].update(fields)
        if ordered:
            also=Counter()
            for j,item in enumerate(data['book']):
                if j==i:
                    continue
                matches={k:comparison(answer,item['start'][k][1])[0] for k in opened}
                also['same_fragment_type']+=matches['m1']
                also['any_opened_type']+=int(any(matches.values()))
            cases.append(dict(room=i+1,time=t+1,line=g,model=v['model'],other_rooms=also,**fields))
    return dict(groups=dict(totals),examples=cases)


def versions(data):
    written={k:x for k,x in data['versions'].items() if k[1]>=0}
    life={k:Counter() for k in written}
    printed=defaultdict(set)
    for key,visit in data['visits'].items():
        i,t,g=key
        for a in visit['details']:
            code=typed(a)
            if code:
                for piece in ast.walk(parse(code)):
                    if isinstance(piece,ast.expr):
                        printed[t,g,visit['kind'],ast.dump(piece)].add(i)
    merged=defaultdict(Counter)
    examples=[]
    for key,v in data['visits'].items():
        i,t,g=key
        p=host.parent(*key)
        inherited=data['owners'].get(p,{})
        counts=Counter(visits=1)
        used_columns=set()
        opened=set()
        for a in v['details']:
            opened.update(a['read'])
            code=typed(a)
            if not code:
                continue
            names={s.id for s in ast.walk(parse(code)) if isinstance(s,ast.Name)}
            seen=names & v['view']['columns'].keys()
            if seen:
                counts['direct_measure']=1
            if seen and a['previous']:
                counts['prior_plus_direct']=1
            used_columns.update(seen)
            for *_,source in a['ref']:
                expanded=parse(a['entry'][source][1])
                used_columns.update({s.id for s in ast.walk(expanded) if isinstance(s,ast.Name)}
                                    & v['view']['columns'].keys())
        counts['any_measure']=int(bool(used_columns))
        counts['explicit_and_calculated']=int(bool(used_columns) and v['flows']['has_sense'])
        counts['seed_and_calculated']=int(v['flows']['has_seed_read'] and bool(used_columns))
        counts['with_external']=v['flows']['has_prior_use']
        counts['has_across_multiple_earlier_authors']=int(any(
            len({src[:3] for src in a['previous']})>1 for a in v['details']))
        for name,src in inherited.items():
            if src not in written:
                continue
            kind,body=written[src]
            record=Counter(shown=1,read=int(src in opened),
                           invoked=int(any(src in a['ref'] for a in v['details'])),
                           submitted=int(src in v['details'][-1]['ref']),
                           retained=int(data['owners'][key].get(name)==src))
            if kind=='f':
                try:
                    Grid(v['view'],v['initial']).run(name)
                    record['can_run']=1
                except ValueError:
                    record['cannot_run']=1
                pattern=tree(body)
                if pattern:
                    independent=printed[t,g,v['kind'],pattern]-{i}
                    record['same_time_elsewhere']=int(bool(independent))
                    read=False
                    for a in v['details']:
                        if src in a['read']:
                            read=True
                        code=typed(a)
                        if not code or src in a['ref']:
                            continue
                        if pattern in {ast.dump(node) for node in ast.walk(parse(code)) if isinstance(node,ast.expr)}:
                            record['typed_after_read' if read else 'typed_without_read']=1
                            examples.append(dict(room=i+1,tick=t+1,line=g,opened=read,put_at=src[1]+1,
                                                 same_time_elsewhere=len(independent)))
                    if record['typed_after_read']:
                        counts['has_retype']=1
            life[src].update(record)
        merged[v['group']].update(counts)
    summary=defaultdict(Counter)
    details=[]
    for version,stats in life.items():
        i,t,g,j,name=version
        kind=written[version][0]
        label=observe.period(t,g)+' '+kind
        survived=int(data['owners'][i,t,g].get(name)==version)
        for category in (label,kind):
            summary[category].update(dict(created=1,at_exit=survived))
            summary[category].update(stats)
            for field in ('shown','can_run','invoked','read','submitted','typed_after_read','typed_without_read'):
                summary[category]['ever_'+field]+=int(stats[field]>0)
        details.append(dict(room=i+1,tick=t+1,arm=g,ord=j,kind=kind,at_exit=survived,subsequent=stats))
    return dict(by_creation=dict(summary),by_visit=dict(merged),details=details,retyped=examples)


def report(data):
    return dict(inherited=seeds(data),new=versions(data))


if __name__=='__main__':
    print(json.dumps(report(observe.gather(Path(sys.argv[1]).resolve())),sort_keys=True,indent=2))

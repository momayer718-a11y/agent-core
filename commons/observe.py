"""Read-only event attribution and paired measurements. Roles never appear on the desk."""
import ast
from collections import Counter,defaultdict
from contextlib import closing
import json
from pathlib import Path
import sys
from . import host,material
from .panel import require


def exact(deltas):
    """Two-sided reference for exchangeable signs, including ties in the cohort count."""
    distribution=Counter({0:1})
    vals=list(deltas)
    for delta in vals:
        if delta==0:
            continue
        nxt=Counter()
        for prior,freq in distribution.items():
            nxt[prior+delta]+=freq
            nxt[prior-delta]+=freq
        distribution=nxt
    total=distribution.total()
    valid=sum(v for k,v in distribution.items() if abs(k)>=abs(sum(vals)))
    return dict(n=len(vals),deltas=vals,effect=sum(vals),plus=sum(x>0 for x in vals),
                minus=sum(x<0 for x in vals),ties=vals.count(0),
                count=valid,total=total,two=valid/total)


def period(t,g):
    if t<4:
        return 'before'
    return g+('_after' if t>10 else '')


def normalize(expr):
    # ast.dump omits empty fields by default on newer Python versions.
    def structure(value):
        if isinstance(value,ast.AST):
            return [type(value).__name__,[[name,structure(child)] for name,child in ast.iter_fields(value)
                                          if child is not None]]
        if isinstance(value,list):
            return list(map(structure,value))
        return value
    return json.dumps(structure(ast.parse(expr.strip(),mode='eval')),separators=(',',':'))


def gather(base,limit=12,*,prefix=None):
    book=host.load(base)
    visits={}
    versions={}
    provenance={}
    states={}
    timeline=[]
    for i in material.DESKS:
        for label,val in book[i]['start'].items():
            versions[i,-1,'',0,label]=val
    with closing(host.connect(base)) as db:
        for t in range(limit+1):
            for key in host.roster(t):
                i,_,g=key
                k=host.name(*key)
                if prefix is not None and k not in prefix:
                    require(t==limit,'only the last tick may be incomplete in a snapshot')
                    continue
                row=db.execute('select model,view,initial,desk,answer,attempts from calls where token=?',(k,)).fetchone()
                require(row and row[4],'not sealed')
                model,raw,start,last,reply,attempts=row
                v=json.loads(raw)
                initial=json.loads(start)
                entry=dict(initial)
                outcome=json.loads(reply)['answer']
                parent=host.parent(*key)
                owners=(dict(provenance[parent]) if parent else {a:(i,-1,'',0,a) for a in initial})
                require({x:versions[src] for x,src in owners.items()}==initial,'snapshot origin')
                info=book[i]['times'][t]
                kind=info['kind']
                group=period(t,g)
                counters=Counter(visits=1,inputs=v['count'],commands=attempts,
                                 answers=int(outcome is not None),empty=int(outcome is None))
                acts=[]
                for j,(argv,response,meta) in enumerate(db.execute(
                        'select cmd,reply,detail from ops where token=? order by seq',(k,)),1):
                    words=json.loads(argv)
                    detail=json.loads(meta)
                    cmd=detail['action']
                    counters[cmd]+=1
                    prev,old=dict(owners),dict(entry)
                    if cmd in ('put','memo','drop'):
                        a=detail['write']
                        counters['changes']+=1
                        if a in owners:
                            counters['overwrites']+=1
                            counters['prior_overwrite']+=int(owners[a][1]<t)
                        if cmd=='drop':
                            del owners[a],entry[a]
                        else:
                            src=(i,t,g,j,a)
                            owners[a]=src
                            value=['f' if cmd=='put' else 'm',' '.join(words[2:]).strip()]
                            versions[src]=value
                            entry[a]=value
                            counters['identical_rewrite']+=int(old.get(a)==value)
                    ref=[owners[a] for a in detail.get('used',[])]
                    previous=[s for s in ref if 0<=s[1]<t]
                    recent=[s for s in previous if s[1]>=4 and s[2]==g]
                    across=[s for s in recent if host.model(s[0],s[1])!=model]
                    reads=[prev[a] for a in detail.get('read',[])]
                    counters['seed_read']+=int(any(s[1]<0 for s in reads))
                    counters['later_read']+=int(any(0<=s[1]<t for s in reads))
                    counters['new_read']+=int(any(4<=s[1]<t and s[2]==g for s in reads))
                    counters['pending']+=int(bool(detail.get('pending')))
                    counters['prior_use']+=int(bool(previous))
                    counters['within']+=int(bool(recent))
                    counters['cross']+=int(bool(across))
                    counters['mixed']+=int(len({src[1] for src in ref})>=2)
                    counters['prior_names']+=len(recent)
                    counters['hand_end']+=int(cmd=='end' and detail['mode']=='list')
                    counters['formula_end']+=int(cmd=='end' and detail['mode']=='form')
                    if cmd=='end':
                        counters['submitted_prior']+=int(bool(previous))
                        counters['submitted_within']+=int(bool(recent))
                        counters['submitted_cross']+=int(bool(across))
                    if cmd in ('put','calc','end') and (cmd!='end' or detail.get('mode')=='form'):
                        code=words[1] if cmd=='put' else ' '.join(words[1:])
                    else:
                        code=None
                    rec=dict(key=key,group=group,kind=kind,ord=j,action=cmd,args=words,
                             read=reads,ref=ref,recent=recent,previous=previous,cross=across,
                             view=v,entry=dict(entry),expr=code,response=response,
                             pending=bool(detail.get('pending')),mode=detail.get('mode'))
                    acts.append(rec)
                    timeline.append(rec)
                require(entry==json.loads(last) and len(acts)==attempts,'view replay')
                require(acts[-1]['action']=='end','missing end')
                for field in ('read','seed_read','new_read','later_read','sense','calc','drop','put','memo',
                              'changes','within','prior_use','cross','mixed','reject'):
                    counters['has_'+field]=int(counters[field]>0)
                counters['quiet']=int(all(a['action'] in ('see','end') for a in acts) and outcome is None)
                counters['new_items']=sum(s[1]==t for s in owners.values())
                counters['active_items']=sum(s[1]>=0 for s in owners.values())
                counters['touched_after']=int(t>10 and any(4<=s[1]<=10 for a in acts for s in a['read']+a['ref']))
                provenance[key]=dict(owners)
                states[key]=dict(entry)
                visits[key]=dict(key=key,group=group,kind=kind,view=v,initial=initial,final=dict(entry),
                                 outcome=outcome,details=acts,flows=counters,model=model)
    if prefix is not None:
        require(len(visits)==len(prefix),'not all visits in the snapshot were found')
    return dict(book=book,visits=visits,versions=versions,owners=provenance,states=states,actions=timeline)


def flows(data):
    totals=defaultdict(Counter)
    desks=defaultdict(lambda:defaultdict(Counter))
    times=defaultdict(Counter)
    cases=[]
    for (i,t,g),visit in data['visits'].items():
        label=visit['group']
        counts=visit['flows']
        totals[label].update(counts)
        desks[label][i].update(counts)
        times[f'{t+1}-{g}'].update(counts)
        if counts['prior_use'] or counts['changes']:
            cases.append(dict(desk=i+1,time=t+1,line=g,kind=visit['kind'],
                              facts={k:v for k,v in counts.items() if v}))
    coverage={group:{field:sum(c[field]>0 for c in rooms.values()) for field in
                     ('changes','read','later_read','new_read','put','memo','within','cross','mixed',
                      'submitted_within','prior_use','touched_after','quiet','sense','drop')}
              for group,rooms in desks.items()}
    report=dict(totals=dict(totals),coverage=coverage,time=dict(times),examples=cases)
    if all(totals.get(arm,{}).get('visits',0)==140 for arm in 'WQR'):
        report['primary']=exact([int(desks['W'][i]['within']>0)-int(desks['Q'][i]['within']>0)
                                 for i in material.DESKS])
        report['where']={g:[i+1 for i in material.DESKS if desks[g][i]['within']>0] for g in 'WQ'}
    return report


def quality(data):
    measures=defaultdict(lambda:defaultdict(Counter))
    amounts=defaultdict(lambda:defaultdict(lambda:defaultdict(Counter)))
    seen=set()
    local=defaultdict(set)
    cases=[]
    for t in range(4,11):
        for i in material.DESKS:
            a=data['book'][i]['times'][t]
            w,q,z=[data['visits'][i,t,g] for g in 'WQR']
            require(w['view']==z['view'] and {**w['view'],'request':''}==q['view'],'request-only intervention')
            k=a['kind']
            for g,v in [('W',w),('R',z)]:
                targets=a['key']
                okay=v['outcome']==targets
                volume=v['flows']
                constant=v['outcome'] is not None and len(set(v['outcome']))==1
                values=Counter(jobs=1,exact=int(okay),commands=volume['commands'],attempt=int(v['outcome'] is not None),
                               constant=int(constant),constant_hit=int(constant and okay),
                               constant_key=int(len(set(targets))==1),any_invalid=volume['has_reject'],
                               measured=volume['has_sense'],any_read=volume['has_read'],
                               formula_correct=int(okay and volume['formula_end']>0),
                               uses=volume['submitted_within'],hand=volume['hand_end'],formula=volume['formula_end'],
                               changes=volume['changes'],invalid=volume['reject'],reads=volume['read'])
                for group in ('all',k):
                    measures[g][group].update(values)
                    amounts[g][group][i].update(values)
            counts={'W':0,'R':0}
            for n,(item,target) in enumerate(zip(a['rows'],a['key'],strict=True)):
                sig=material.digest(item)
                labels=['all',k]
                if sig not in seen:
                    labels.extend(['unique',k+'_unique'])
                if sig not in local[i]:
                    labels.extend(['new',k+'_new'])
                else:
                    labels.extend(['repeat',k+'_repeat'])
                if k=='G':
                    labels.append('risk' if target else 'clear')
                else:
                    labels.append('negative' if target<0 else 'nonnegative')
                for g,v in [('W',w),('R',z)]:
                    value=v['outcome'][n] if v['outcome'] is not None else None
                    values=Counter(rows=1,correct=int(value==target),missing=int(value is None),
                                   zeros=int(value==0),zero_guess=int(target==0))
                    counts[g]+=value==target
                    for group in labels:
                        measures[g][group].update(values)
                        amounts[g][group][i].update(values)
                local[i].add(sig)
                seen.add(sig)
            cases.append(dict(room=i+1,tick=t+1,kind=k,correct=counts,count=len(a['key'])))
    paired={}
    for group in measures['W']:
        for metric in ('correct','exact','commands'):
            if metric in measures['W'][group]:
                delta=[amounts['W'][group][i][metric]-amounts['R'][group][i][metric] for i in material.DESKS]
                paired[group+' '+metric]=exact(delta)
    return dict(by_line={g:dict(a) for g,a in measures.items()},paired=paired,cases=cases)


def result(base):
    history,receipt=host.audit(base)
    require(receipt==json.loads((base/'private'/'receipts.json').read_text()),'receipts')
    data=gather(base)
    require(history==data['states'],'reconstructed desk')
    return dict(activity=flows(data),scores=quality(data))


if __name__=='__main__':
    print(json.dumps(result(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))

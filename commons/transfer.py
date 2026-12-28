"""Observer replay only. A submitted expression is private unless the visitor also saved it."""
from collections import Counter,defaultdict
from pathlib import Path
import json
import sys
from . import material,observe
from .panel import Grid,require


def bank(book):
    cases={'G':{},'L':{}}
    already=defaultdict(set)
    for i,item in enumerate(book):
        for a in item['times']:
            if a['key'] is None:
                continue
            k=a['kind']
            for row,target in zip(a['rows'],a['key'],strict=True):
                sig=material.digest(row)
                if sig in cases[k]:
                    require(cases[k][sig][1]==target,'same signal, two different labels')
                cases[k][sig]=(row,target)
                already[i,k].add(sig)
    out={}
    for k,records in cases.items():
        features=[data for data,score in records.values()]
        truth=[score for data,score in records.values()]
        out[k]=(material.panel(k,features,True),truth,list(records))
    return out,already


class Offline:
    def __init__(self,data):
        self.panels,self.already=bank(data['book'])
        self.cache={}

    def evaluate(self,kind,formula,desk):
        # Grid resolves only names used by this expression.
        sig=material.digest((kind,formula,desk))
        if sig not in self.cache:
            v,_,_=self.panels[kind]
            try:
                raw,flat=Grid(v,desk).run(formula)
                out=raw if flat and all(int(x)==x and abs(x)<=1000000 for x in raw) else None
            except (ValueError,ArithmeticError,RecursionError):
                out=None
            self.cache[sig]=out
        return self.cache[sig]

    def test(self,i,kind,out):
        _,key,sigs=self.panels[kind]
        indices=[n for n,sig in enumerate(sigs) if sig not in self.already[i,kind]]
        require(indices,'holdout missing')
        exact=sum(out[n]==key[n] for n in indices) if out is not None else 0
        return dict(outside_count=len(indices),outside_correct=exact,outside_full=int(exact==len(indices)),
                    every=int(out==key),functional=int(out is not None),
                    signature=material.digest(out) if out is not None else None)


def artifact_classes(context,data,tick):
    groups=defaultdict(Counter)
    detail=[]
    for i in material.DESKS:
        for g in ('P' if tick==3 else 'WQ'):
            key=i,tick,g
            if key not in data['states']:
                continue
            state=data['states'][key]
            owners=data['owners'][key]
            formulas=[name for name,value in state.items() if value[0]=='f']
            for k in 'GL':
                stats=Counter(rooms=1,formulas=len(formulas))
                outcomes={}
                for name in formulas:
                    out=context.evaluate(k,name,state)
                    checked=context.test(i,k,out)
                    outcomes[name]=checked
                    stats['usable']+=checked['functional']
                    stats['perfect']+=checked['every']
                    stats['perfect_from_work']+=int(checked['every'] and 4<=owners[name][1]<=10)
                stats['has_full']+=int(stats['perfect']>0)
                stats['has_work_full']+=int(stats['perfect_from_work']>0)
                groups[g+' '+k].update(stats)
                if outcomes:
                    detail.append(dict(room=i+1,arm=g,kind=k,values=outcomes))
    return dict(groups=dict(groups),detail=detail)


def submissions(context,data):
    totals=defaultdict(Counter)
    records=[]
    same_trees=defaultdict(list)
    behaviors=defaultdict(list)
    for key,visit in data['visits'].items():
        i,t,g=key
        if not visit['view']['request']:
            continue
        last=visit['details'][-1]
        k=visit['kind']
        status=Counter(jobs=1)
        if not last['expr']:
            status['literal_or_empty']=1
        else:
            code=last['expr']
            items=last['entry']
            status['program']=1
            out=context.evaluate(k,code,items)
            metrics=context.test(i,k,out)
            for field in ('outside_count','outside_correct','outside_full','every','functional'):
                status[field]+=metrics[field]
            stripped=context.evaluate(k,code,{})
            status['every_without_items']=int(stripped==context.panels[k][1])
            status['same_without_items']=int(out is not None and stripped==out)
            matches=[]
            if out is not None:
                for name,value in items.items():
                    if value[0]=='f' and context.evaluate(k,name,items)==out:
                        matches.append(name)
            status['left_equivalent']=int(bool(matches))
            status['full_equivalent']=int(bool(matches) and metrics['every'])
            status['prior_in_result']=int(bool(last['recent']))
            status['full_prior_in_result']=int(bool(last['recent']) and metrics['every'])
            syntax=material.digest(observe.normalize(code))
            if out is not None:
                behaviors[k,metrics['signature']].append([i+1,t+1,g,syntax])
            if not last['ref']:
                same_trees[k,syntax].append([i+1,t+1,g])
            records.append(dict(room=i+1,tick=t+1,line=g,model=visit['model'],kind=k,
                                syntax=syntax,equivalent=matches,has_prior=bool(last['recent']),**metrics))
        for label in (g,g+' '+k):
            totals[label].update(status)
    independent=[dict(kind=k,signature=sig,visits=locations) for (k,sig),locations in same_trees.items()
                 if len({x[0] for x in locations})>=2]
    repeated=[dict(kind=k,signature=sig,n=len(locations),rooms=len({x[0] for x in locations}),
                   forms=len({x[3] for x in locations})) for (k,sig),locations in behaviors.items()
              if len({x[0] for x in locations})>=2]
    return dict(summary=dict(totals),details=records,independent_syntax=independent,repeat_behavior=repeated)


def ablate(data):
    def value(action,items):
        try:
            out,flat=Grid(action['view'],items).run(action['expr'])
            if action['action']=='end' and (not flat or any(v!=int(v) or abs(v)>1_000_000 for v in out)):
                return None
            return out
        except ValueError:
            return None
    candidates=[]
    totals=defaultdict(Counter)
    for a in data['actions']:
        if a['pending'] or not a['expr'] or not a['previous']:
            continue
        i,t,g=a['key']
        old=[s[-1] for s in a['previous']]
        baseline=value(a,a['entry'])
        require(baseline is not None,'missing original result')
        v=a['view']
        changes=[]
        for name in old:
            state=dict(a['entry'])
            del state[name]
            try:
                Grid(v,state).run(a['expr'])
                stopped=False
            except ValueError:
                stopped=True
            differs=False
            meaningful=False
            for literal in ('0','1','-1'):
                item={**state,name:['f',literal]}
                result=value(a,item)
                differs|=result!=baseline
                meaningful|=result is not None and baseline is not None and result!=baseline
            changes.append(dict(name=name,no_run=stopped,changed=differs,changed_numeric=meaningful))
        summary=Counter(invocations=1,links=len(old),deleted_blocks=sum(u['no_run'] for u in changes),
                        numeric_effect=sum(u['changed_numeric'] for u in changes),
                        prior_cross_model=int(any(host_model(data,s)!=data['visits'][i,t,g]['model'] for s in a['previous'])))
        if a['action']=='end':
            targets=data['book'][i]['times'][t]['key']
            summary['submitted']=1
            summary['correct_job']=int(bool(v['request']) and baseline==targets)
            summary['different_result']=int(any(u['changed_numeric'] for u in changes))
        totals[a['group']].update(summary)
        candidates.append(dict(room=i+1,tick=t+1,arm=g,use=a['action'],changes=changes))
    return dict(summary=dict(totals),cases=candidates)


def host_model(data,source):
    return data['visits'][source[:3]]['model']


def measure(data):
    env=Offline(data)
    return dict(size={k:len(q[1]) for k,q in env.panels.items()},
                tasks=submissions(env,data),ablation=ablate(data),
                frozen={t+1:artifact_classes(env,data,t) for t in (3,10,12)})


if __name__=='__main__':
    print(json.dumps(measure(observe.gather(Path(sys.argv[1]).resolve())),sort_keys=True,indent=2))

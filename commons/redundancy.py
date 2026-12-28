"""Post-hoc observer replay only. No re-entry, model call or new transmission pathway."""
from collections import Counter
import json
from pathlib import Path
import sys

from . import host,masks,material,observe,repairs,union
from .panel import Grid,parse,require


def effects(rows,base,fill):
    before=union.projected(rows,base)
    after=union.projected(rows,base|{fill})
    # The only possible increment is the event in the new column.
    delta=[b-a for a,b in zip(before,after,strict=True)]
    check=[int(fill not in base and row['good'][fill-1] and
               not row['taken'][fill-1] and not row['tapped'][fill-1]) for row in rows]
    require(delta==check,'marginal effect differs from direct count')
    return sum(delta)


def targets(base,values,truth):
    visible=[x for x in values if x not in base]
    unknown=[x for x in values if x!=truth]
    novel=[x for x in unknown if x in visible]
    require(truth in values,'source not among candidates')
    return Counter(desks=1,unambiguous=int(not unknown),correct_adds=int(truth in visible),
                   alternatives=len(unknown),alternatives_add=len(novel),
                   only_wrong_can_add=int(truth not in visible and bool(novel)),
                   only_correct_can_add=int(bool(unknown) and truth in visible and not novel),
                   both_can_add=int(truth in visible and bool(novel)),
                   neither_can_add=int(bool(unknown) and not visible))


def rotation(rows):
    """Control for unequal availability of different positions, preserving each row's joint pattern."""
    return [{k:r[k][n:]+r[k][:n] for k in ('taken','tapped','good')}
            for r in rows for n in range(16)]


def last_selection(visit,bank,batches):
    action=visit['details'][18]
    known,archive=bank['m1']
    require(visit['kind']=='L' and not visit['view']['request'] and visit['initial']==visit['final']
            and visit['outcome'] is None and action['action']=='calc','last case not reproduced')
    require(any(v[1]<0 and v[-1]=='m1' for step in visit['details'][:18] for v in step['read']),
            'missing prior read')
    code=action['expr']
    require(code.count('t==1)')==1,'unexpected selector')
    corrected=code.replace('t==1)','t==3)')
    omitted=code.replace('t==1)','t==0)')
    out={}
    for label,formula,idx in [('written',code,known|{1}),('source',corrected,archive),('missing',omitted,known)]:
        require([s for _,s in masks.parts(parse(formula))]==[idx],'unexpected selected positions')
        for name,rows in batches.items():
            values,flat=Grid(material.panel('L',rows,False),{}).run(formula)
            require(flat and values==union.projected(rows,idx),'independent projection failed')
            if name=='quiet' and label=='written':
                require(values==json.loads(action['response']),'changed original response')
            out.setdefault(name,{})[label]=values
    pairs=[('written','source'),('written','missing'),('source','missing')]
    return {name:{a+'_'+b:sum(x!=y for x,y in zip(r[a],r[b],strict=True)) for a,b in pairs}
            for name,r in out.items()}


def report(study,old):
    book=host.load(study)
    options=union.pool(dict(book=book),old)
    rows=[r for d in book for a in d['times'][4:11] if a['kind']=='L' for r in a['rows']]
    unique=list({material.digest(row):row for row in rows}.values())
    require(len(rows)==304 and len(unique)==286,'archived row counts')
    # Isolate each candidate once, with no other eligible position.
    singletons=[dict(good=[int(j==n) for j in range(16)],taken=[0]*16,tapped=[0]*16,
                     t=list(range(1,17)),fee=[0]*16)
                for n in range(16)]
    shifted=rotation(rows)
    total=sum(sum(r['good'][j] and not r['tapped'][j] and not r['taken'][j] for j in range(16))
              for r in rows)
    ambient=Counter()
    records=[]
    for i,(d,s) in enumerate(zip(book,options,strict=True),start=1):
        known,full=s['m1']
        truth,=full-known
        choices=repairs.options(repairs.positions(d['start']['m1']))
        together=union.combined(s,('m0','m1','m2'))
        ambient.update(targets(together,choices,truth))
        if i not in (10,15):
            continue
        quiet,=[a['rows'] for a in d['times'][11:] if a['kind']=='L']
        panels=dict(ledger=rows,distinct=unique,quiet=quiet,singletons=singletons)
        comparisons=[]
        for fill in choices:
            counts={}
            for label,base in [('alone',known),('with_m0',known|s['m0'][0]),
                               ('with_m2',known|s['m2'][0]),('together',together)]:
                counts[label]={k:effects(batch,base,fill) for k,batch in panels.items()}
                require(counts[label]['singletons']==int(fill not in base),'one-hot probe')
            comparisons.append(dict(fill=fill,source=truth==fill,effects=counts))
            if i==10:
                for label,base in [('alone',known),('together',together)]:
                    change=effects(shifted,base,fill)
                    require(change==(0 if fill in base else total),'unbalanced rotation')
                    counts[label]['shifted']=change
        records.append(dict(desk=i,alternatives=comparisons))
    require(sum(ambient[k] for k in ('unambiguous','only_wrong_can_add','only_correct_can_add',
                                    'both_can_add','neither_can_add'))==20,'incomplete enumeration')
    last=observe.gather(study)['visits'][19,12,'Q']
    trials=dict(ledger=rows,distinct=unique,quiet=book[19]['times'][12]['rows'],singletons=singletons)
    return dict(desks=ambient,cases=records,shifted_rows=len(shifted),
                final_selection=last_selection(last,options[19],trials))


if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1]).resolve(),json.loads(Path(sys.argv[2]).read_text())),
                     sort_keys=True,indent=2))

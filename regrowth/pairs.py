"""Optional historical comparison and deliberate mismatches. Never shown to a visitor."""
import ast,json,sys
from collections import Counter,defaultdict
from pathlib import Path
from commons import observe,origin
from commons.panel import parse
from . import environments as e,geometry,history,criteria
from .environments import check,digest

BELT='abs(x-u)+a<=p/2 and abs(y-v)+b<=q/2'
FLAT='abs(x-u)+a<=p/2 and abs(z-w)+c<=q/2'
ORIGINAL='max(where((abs(x-u)+a<=p/2) and (abs(y-v)+b<=q/2),1,0))'
BLOCKS=dict(xy=BELT,xz=FLAT,frame='where('+BELT+',1,0)',whole=ORIGINAL)


def pieces(expressions):
    seen={ast.dump(a) for node in expressions for a in ast.walk(node) if isinstance(a,ast.expr)}
    return {k:int(ast.dump(parse(v)) in seen) for k,v in BLOCKS.items()}


def historical(legacy):
    data=observe.gather(legacy/'study',1)
    file=legacy/'study/private/record.sqlite'
    check(digest(file.read_bytes())+'  study/private/record.sqlite' in
          (legacy/'SHA256SUMS').read_text().splitlines(),'unverified predecessor')
    check(data['visits'][7,1,'P']['final']['m3']==['f',ORIGINAL],'different earlier version')
    result=[]
    for i in range(e.BLOCKS):
        v=data['visits'][i,i%2,'P']
        new=e.geometry(i,'A')[0]
        check(v['kind']=='G' and not v['view']['request'] and v['view']['columns']==new['columns']
              and v['view']['schema']==new['schema'],'different readings')
        older=set()
        expressions=[]
        action=None
        matches=[]
        for a in v['details']:
            if a['read']:
                older.update(s[-1] for s in a['read'])
            if a['pending'] or not a['expr']:
                continue
            expressions.append(parse(a['expr']))
            expressions.extend(parse(a['entry'][s[-1]][1]) for s in a['ref'])
            if origin.match(a)[1]:
                matches.append(a['ord'])
                if action is None:
                    action=dict(opened=len(older),ord=a['ord'])
        result.append(dict(seed=i,model=v['model'],role=int(bool(matches)),first=action,
                           answered=int(v['outcome'] is not None),**pieces(expressions)))
    return result


def shifted(rows):
    labels=[e.geometry(i,'B')[1]['roles'] for i in range(e.BLOCKS)]
    score=defaultdict(Counter)
    results=[]
    cases=[]
    for row in rows:
        if row['phase']:
            continue
        v=geometry.outcome(row)
        expressions=[a['formula'] for a in v['codes']]
        roles=row['key']['roles']
        structure=pieces([criteria.translation(x,roles) for x in expressions])
        attributes=dict(seed=v['seed'],arm=v['arm'],model=v['model'],role=v['role'],
                        hits=sum(x['role'] for x in v['codes']),answered=v['submitted'],**structure)
        results.append(attributes)
        stats=Counter(visits=1,role=v['role'],**structure)
        if v['arm'] in 'BD':
            shifts=[]
            for delta in range(e.BLOCKS):
                alt=labels[(v['seed']+delta)%e.BLOCKS]
                flag=any(criteria.origin(criteria.translation(x,alt))[0] for x in expressions)
                shifts.append(int(flag))
            check(shifts[0]==v['role'],'wrong true mapping')
            stats.update(other_matches=sum(shifts[1:]),other_total=19,other_computed=19*int(bool(expressions)))
        if v['role'] or any(structure.values()):
            cases.append(attributes)
        for g in (v['arm'],v['model'],'all'):
            score[g].update(stats)
    return dict(cases=cases,examples=results,score=dict(score))


def report(rows,legacy):
    old=historical(legacy)
    now=shifted(rows)
    counts=Counter()
    matched=[]
    for a in now.pop('examples'):
        b=old[a['seed']]
        if a['arm']!='A' or b['model']!=a['model']:
            continue
        counts.update(n=1,prior=b['role'],current=a['role'],both=b['role']*a['role'],
                      old_submit=b['answered'],new_submit=a['answered'])
        matched.append(dict(previous=b,current=a))
    return dict(**now,same=counts,matched=matched,original=[s for s in rows_for(7,rows)])


def rows_for(seed,rows):
    for r in rows:
        if r['phase']==0 and r['seed']==seed:
            v=geometry.outcome(r)
            yield dict(model=v['model'],arm=v['arm'],role=v['role'],n=len(v['codes']),
                       **pieces([criteria.translation(z['formula'],r['key']['roles']) for z in v['codes']]))


if __name__=='__main__':
    root,gate,old=map(lambda s:Path(s).resolve(),sys.argv[1:4])
    rows=history.gather(root,gate,phase=0)
    r=report(rows,old)
    print(r['same'])
    print(r['score']['all'])
    print('shifts',sum(r['score'].get(g,{}).get('other_matches',0) for g in 'BD'))

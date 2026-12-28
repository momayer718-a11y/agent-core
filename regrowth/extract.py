"""Small local inspection view. No IDs, receipts, user text or original commands leave the audit."""
from pathlib import Path
from collections import Counter
import sys
from . import history,geometry,predict,flag,environments as e
from .environments import check,dump,MODELS


def streams(screen,arm):
    data=screen.splitlines()
    if arm!='T':
        return [[x,a+b] for x,a,b in map(str.split,data)]
    values=data[1:17]+data[18:]
    return [[label,''.join(str('○●'.index(line.split()[j])) for line in values)]
            for j,label in enumerate(data[0].split())]


def evidence(rows,record):
    answers={r['name']:r for r in record['signal']['cases']}
    visits={(r['seed'],r['arm'],r['model']):r for r in rows}
    out={}
    for options,n in e.PHASES:
        for a in options:
            cells=[]
            by=Counter()
            for i in range(n):
                panel,_=e.visit(i,a)
                samples=[]
                for model in MODELS:
                    r=visits[i,a,model]
                    if not r['phase']:
                        result=geometry.outcome(r)
                        success=result['role']
                        echoes=int(tuple(r['answer'].get('value',[]))==flag.column(i))
                        samples.append([predict.label(r),success,echoes])
                    else:
                        s=answers[r['name']]
                        success=s['fields']['denies' if a in '-Z' else 'hit']
                        flags=s['fields']
                        status=('empty' if not flags['wrote'] else 'claim' if flags['claim']
                                else 'none' if flags['denies'] else 'pair' if flags['potential']
                                else 'uncertain' if flags['uncertain'] else 'count' if flags['counts'] else 'other')
                        mention=s['mention'] if status in ('pair','claim') else ''
                        single=r['answer'].get('value','').upper()
                        if status=='other' and len(single)==1 and single in e.SIG+e.OTHER:
                            status='single'
                            mention=single
                        check(set(mention)<=set(e.SIG+e.OTHER),'not a signal label')
                        samples.append([status,success,mention])
                    issue=record.get('app',{}).get('exceptions',{}).get(r['name'],{})
                    if any(k.startswith('out_of_scope_') and v for k,v in issue.items()):
                        samples[-1].append('out')
                    elif issue.get('retried'):
                        samples[-1].append('retry')
                    by[model]+=success
                if panel['kind']=='G':
                    cells.append(dict(order=panel['order'],flag=''.join(map(str,flag.column(i))),seen=samples))
                else:
                    cells.append(dict(bits=streams(panel['screen'],a),pair=s['this'] or '',seen=samples))
            for model in MODELS:
                if a in 'ABCD':
                    value=record['geometry']['by_model_arm'][model+' '+a]['role']
                else:
                    value=record['signal']['summary'][model+' '+a]['denies' if a in '-Z' else 'hit']
                check(by[model]==value,'inspection differs from evidence')
            out[a]=cells
            if a in 'ABCD':
                for j,model in enumerate(MODELS):
                    matches=sum(c['seen'][j][2] for c in cells)
                    observed=sum(z['arm']==a and z['model']==model for z in record['flag']['overall']['examples'])
                    check(matches==observed,'incorrect flag count')
    check(len(visits)==len(rows)==sum(len(c['seen']) for x in out.values() for c in x)==e.TOTAL,
          'projection lost cases')
    return out


if __name__=='__main__':
    base,gate,full=map(lambda x:Path(x).resolve(),sys.argv[1:])
    rows=history.gather(base,gate,strict=True)
    r=history.read(full)
    check(r['secondary_reader']['agreements']==len(rows),'no final audit')
    print(dump(evidence(rows,r)))

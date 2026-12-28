"""Crossed effects of letters and definitions, with the synthetic input as the paired unit."""
from collections import Counter,defaultdict
from pathlib import Path
import json,sys
from . import criteria,history
from .environments import check,MODELS,BLOCKS,dump


def outcome(r):
    roles=r['key']['roles']
    visits=Counter(visits=1,role=0,strict=0,letter=0,letter_strict=0,
                   submitted=int(r['answer']['mode']!='empty'),commands=len(r['ops']),
                   untouched=int(len(r['ops'])==2 and r['answer']['mode']=='empty'))
    codes=[]
    for args,_,kind in r['ops']:
        visits['has_'+kind]=1
        if kind in ('calc','formula'):
            formula=' '.join(args[1:])
            marks=criteria.test_formula(formula,roles)
            visits['computed']=1
            for key,x in marks.items():
                visits[key]|=x
            codes.append(dict(formula=formula,kind=kind,**marks))
    return dict(name=r['name'],model=r['model'],arm=r['arm'],seed=r['seed'],codes=codes,**visits)


def grouped(data,key):
    output=defaultdict(Counter)
    for record in data:
        output[key(record)].update({k:v for k,v in record.items() if type(v)==int and k!='seed'})
    return dict(output)


def pairing(outcomes):
    cells=defaultdict(list)
    for row in outcomes:
        cells[row['seed'],row['arm']].append(row)
    result={}
    for label in ('literal_letters','semantics','cells'):
        groups=defaultdict(Counter)
        for (i,g),rows in cells.items():
            n=len(rows)
            check(len({r['model'] for r in rows})==n,'duplicate cell')
            group=g if label=='cells' else ('known' if g in ('AC' if label=='literal_letters' else 'AB') else 'hidden')
            vals=groups[group]
            vals.update(cells=1,complete=int(n==4),joint_role=int(sum(r['role'] for r in rows)>=2),
                        incomplete_joint=int(n<4 and sum(r['role'] for r in rows)>=2))
            for flag in ['role','strict','computed','submitted','untouched','letter']:
                m=sum(r.get(flag,0) for r in rows)
                vals[flag+'_'+str(m)]+=1
        result[label]=dict(groups)
    return result


def contrast(outcomes,complete=True):
    cells=defaultdict(list)
    for row in outcomes:
        cells[row['seed']].append(row)
    blocks=[cells[i] for i in range(BLOCKS) if not complete or len(cells[i])==16]
    diffs=lambda f:[sum(f(r) for r in b) for b in blocks]
    result=dict(semantic=criteria.score(blocks,'geometry'))
    for label,one,zero in [('names','AC','BD'),('original_names_only','A','C'),('shuffled_names_only','B','D'),
                           ('names_with_meaning','A','B'),('names_without_meaning','C','D')]:
        result[label]=criteria.sign(diffs(lambda r:r['role']*(int(r['arm'] in one)-int(r['arm'] in zero))))
    for field in ('computed','submitted','has_sense','untouched','has_reject','letter','strict'):
        result['semantic_'+field]=criteria.sign(diffs(lambda r:r.get(field,0)*(1 if r['arm'] in 'AB' else -1)))
    return result


def report(rows,issues=None):
    x=[outcome(r) for r in rows if r['phase']==0]
    check(len({(r['seed'],r['arm'],r['model']) for r in x})==len(x),'duplicated trial')
    info=dict(by_arm=grouped(x,lambda a:a['arm']),by_model=grouped(x,lambda a:a['model']),
              by_model_arm=grouped(x,lambda a:a['model']+' '+a['arm']),pairs=pairing(x),
              complete=contrast(x),missing_as_no_hit=contrast(x,False),
              hits=[dict(seed=a['seed'],arm=a['arm'],model=a['model'],syntax=a['strict'],
                         spoken=a['letter']) for a in x if a['role'] or a['letter']])
    if issues is not None:
        flagged={a['seed'] for a in x if a['name'] in issues}
        info['filtered_blocks']=contrast([a for a in x if a['seed'] not in flagged])
        info['filtered_seeds']=sorted(flagged)
    return info


if __name__=='__main__':
    p,gate=map(lambda x:Path(x).resolve(),sys.argv[1:3])
    rows=history.gather(p,gate,phase=0)
    r=report(rows)
    if '--full' in sys.argv:
        print(dump(r))
    else:
        print('N, active, computed, answers, role, literal')
        for k,z in sorted(r['by_arm'].items()):
            print(k,z['visits'],z['visits']-z['untouched'],z['computed'],z['submitted'],z['role'],z['letter'])
        print('hits',r['hits'][:10],'complete sets',r['complete']['semantic']['n'])

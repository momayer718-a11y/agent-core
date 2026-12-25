"""Single frozen training block, no fitting or tuning on the later blocks."""
from collections import Counter,defaultdict
from pathlib import Path
import sys
from .environments import MODELS,check,dump,digest,schedule
from .history import gather,read
from .prepare import save


def label(row):
    kinds={kind for a,b,kind in row['ops']}
    ran=bool(kinds&{'calc','formula'})
    deliver=row['answer']['mode']!='empty'
    if deliver:
        return 4 if ran else 3
    return 2 if ran else int('sense' in kinds)


def group(row,method):
    return {'overall':'*','arm':row['arm'],'model':row['model'],
            'combined':row['model']+' '+row['arm']}[method]


def forecast(counts):
    n=sum(counts)+len(counts)
    return dict(prob=[(1+c)/n for c in counts],choice=counts.index(max(counts)))


def fit(rows):
    check(len(rows)==80 and {r['position'] for r in rows}==set(range(80)),'training cohort changed')
    check(len({r['seed'] for r in rows})==5 and all(not r['phase'] for r in rows),'wrong training inputs')
    result={}
    for outcome,n in [('action',5),('reply',2)]:
        tables={}
        for method in ('overall','arm','model','combined'):
            counts=defaultdict(lambda:[0]*n)
            for r in rows:
                y=label(r)
                counts[group(r,method)][y if n==5 else int(y>=3)]+=1
            check(len(counts)=={'overall':1,'arm':4,'model':4,'combined':16}[method],'incomplete predictors')
            tables[method]={k:forecast(v) for k,v in counts.items()}
        result[outcome]=tables
    for method,values in [('model',MODELS),('arm','ABCD')]:
        counts={str(k):[0]*4 for k in range(5)}
        for r in rows:
            counts[str(label(r))][values.index(r[method])]+=1
        result['infer_'+method]={k:forecast(v) for k,v in counts.items()}
    return result


def make(rows):
    early=sorted([r for r in rows if r['position']<80],key=lambda r:r['position'])
    predictions=fit(early)
    return dict(training=digest([(r['name'],r['seal']) for r in early]),predictions=predictions)


def measures(row,model):
    a=label(row)
    for target in ('action','reply') if row['phase']==0 else ('reply',):
        y=int(a>=3) if target=='reply' else a
        for method,table in model[target].items():
            if row['phase'] and method not in ('model','overall'):
                continue
            yield target+' '+method,y,table[group(row,method)]
    if not row['phase']:
        yield 'infer_model',MODELS.index(row['model']),model['infer_model'][str(a)]
        yield 'infer_arm','ABCD'.index(row['arm']),model['infer_arm'][str(a)]


def report(rows,frozen):
    check(make(rows)==frozen,'different prediction lock')
    known=frozen['predictions']
    seeds={v['seed'] for v in rows if v['position']<80}
    records=defaultdict(Counter)
    blocks=defaultdict(Counter)
    for r in sorted(rows,key=lambda x:x['position']):
        if r['position']<80:
            continue
        if not r['phase']:
            check(r['seed'] not in seeds,'training seed reappeared')
        phase=['trajectory','signal','question'][r['phase']]
        for method,value,prediction in measures(r,known):
            loss=sum((q-int(j==value))**2 for j,q in enumerate(prediction['prob']))
            rec=Counter(n=1,correct=int(prediction['choice']==value),loss=loss)
            for group_name in (phase,phase+' '+r['model'],phase+' '+r['arm']):
                records[group_name+' '+method].update(rec)
            if phase=='trajectory' and method in ('action model','action arm'):
                blocks[str(r['seed'])+' '+method].update(rec)
    for z in list(records.values())+list(blocks.values()):
        z['brier']=round(z['loss']/z['n'],9)
        del z['loss']
    wins=Counter()
    for i in range(20):
        m=blocks.get(str(i)+' action model')
        a=blocks.get(str(i)+' action arm')
        if m and m['n']==16 and a['n']==16:
            wins.update(inputs=1,win=int(m['brier']<a['brier']),tie=int(m['brier']==a['brier']),
                        lose=int(m['brier']>a['brier']))
    return dict(values=dict(records),blocks=dict(blocks),model_v_arm=wins)


if __name__=='__main__':
    mode,base,gate=sys.argv[1],Path(sys.argv[2]).resolve(),Path(sys.argv[3]).resolve()
    frozen=base/'work/forecast.json'
    if mode=='train':
        identifiers={r['name'] for r in schedule() if r['position']<80}
        rows=gather(base,gate,only=identifiers)
        save(frozen,make(rows))
        print('fixed',len(rows),digest(frozen.read_bytes()))
    elif mode=='test':
        data=gather(base,gate)
        print(dump(report(data,read(frozen))))

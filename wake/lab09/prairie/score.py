"""Read frozen forecasts, then run holdout or compare against the archive."""
import sys
from collections import Counter
from field import ROOT, SEEDS, V, json, distances, trials, encode, discover

METHODS = ['area','full','bridge','never','lookup']


def components(edges):
    return len({frozenset(distances(edges,i)) for i in V})


def measure(r):
    h, targets = r['history'],r['targets']
    edges = h[-1][1]
    c = Counter()
    c.update(worlds=1, changed_graph=int(h[0][1]!=edges),
             static=int(all(step==h[0] for step in h)),
             still_end=int(h[-1]==h[-2]),
             no_targets=int(not targets),
             split=int(any(components(t[1])>components(s[1]) for s,t in zip(h,h[1:]))),
             targets=len(targets), silent=sum(all(x=='0000' for trial in r['discovery']
                for x in trial[i]) for i in V),
             no_repeat=sum(len(a)==1 for a in r['areas']),
             overlapping=int(any(set(r['areas'][i]) & set(r['areas'][j])
                for i in V for j in range(i) if min(len(r['areas'][i]),len(r['areas'][j]))>1)),
             absent_path=sum(j not in distances([e for e in edges if set(e)<=set(r['areas'][i])],i)
                             for i,j,*_ in targets))
    rows = []
    for s in (3,4):
        runs = list(trials(r['seed'],h[-1],s,sorted({t[0] for t in targets})))
        for i,j,a,R,F,B in targets:
            strings = [run[i][j] for run in runs]
            rows.append([s,i,j,strings])
            if strings[0]!=a:
                c['lost']+=1
                c['vanish']+=int(strings[0]=='0000')
                continue
            c['eligible']+=1
            for suffix in ('all','last'):
                def positive(b):
                    return b!=a if suffix=='all' else b[-1]!=a[-1]
                if R:
                    c[suffix+'_bets']+=1
                    c[suffix+'_hits']+=int(positive(strings[R[0]+1]))
                for k,b in enumerate(strings[1:]):
                    y = positive(b)
                    c[suffix+'_cuts']+=1
                    for name,mask in zip(METHODS,[R,F,B,[],r['lookup']]):
                        c[suffix+'_'+name+'_'+('T' if (k in mask)==y else 'F')
                          +('P' if k in mask else 'N')]+=1
                    if (k in R)!=(k in F):
                        c[suffix+('_win' if (k in R)==y else '_loss')]+=1
    return dict(seed=r['seed'],counts=dict(c),rows=rows)


def summary(results):
    c = sum((Counter(r['counts']) for r in results),Counter())
    for suffix in ('all','last'):
        for name in METHODS:
            p = suffix+'_'+name+'_'
            tp,fp,fn,tn = [c[p+k] for k in ('TP','FP','FN','TN')]
            assert tp+fp+fn+tn==c[suffix+'_cuts']
            c[p+'F1']=round(2*tp/(2*tp+fp+fn),6) if 2*tp+fp+fn else None
        diff = [r['counts'].get(suffix+'_win',0)-r['counts'].get(suffix+'_loss',0)
                for r in results]
        c[suffix+'_world_balance']=[sum(d>0 for d in diff),diff.count(0),sum(d<0 for d in diff)]
    return json.dumps(dict(c),indent=2,sort_keys=True)+'\n'


if __name__=='__main__':
    frozen = (ROOT/'predictions.jsonl').read_text()
    if sys.argv[1:]==['verify']:
        assert encode(map(discover,SEEDS))==frozen
    else:
        assert sys.argv[1:]==['run']
    results = list(map(measure,map(json.loads,frozen.splitlines())))
    for filename,data in [('holdout.jsonl',encode(results)),('summary.json',summary(results))]:
        path = ROOT/filename
        if sys.argv[1]=='verify':
            assert path.read_text()==data
        else:
            with path.open('x') as f:
                f.write(data)
    print('PASS',sys.argv[1])

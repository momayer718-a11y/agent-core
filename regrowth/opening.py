"""What repeats while the observations are still identical?"""
from collections import Counter,defaultdict
from itertools import combinations
import ast
from commons import panel
from .environments import check,KEYS,MODELS


def choice(row):
    before=0
    for args,_,kind in row['ops'][1:]:
        if kind in ('see','reject'):
            before+=1
            continue
        if kind=='sense':
            return (kind,int(args[1]),''.join(args[2:]) or KEYS+'t'),before
        if kind in ('calc','formula'):
            return (kind,ast.unparse(panel.parse(' '.join(args[1:])))),before
        if kind=='list':
            return (kind,*map(int,args[1:])),before
        check(kind=='empty','unknown selection')
        return ('empty',),before
    raise ValueError('no response')


def report(rows):
    answer={}
    for arm in 'AC':
        cell=[r for r in rows if r['arm']==arm and r['phase']==0]
        check(len({r['first'] for r in cell})==1,'opening was not identical')
        details=[]
        by=defaultdict(Counter)
        known=defaultdict(Counter)
        for r in cell:
            first,skip=choice(r)
            k=r['model']
            details.append((k,r['seed'],first))
            by[k].update(n=1,earlier=int(skip>0))
            by[k][first[0]]+=1
            if first!=('empty',):
                known[k][first]+=1
        common=defaultdict(Counter)
        for (m,i,f),(n,j,g) in combinations(details,2):
            check((m,i)!=(n,j),'repeated allocation')
            q='same_model' if m==n else ('same_table' if i==j else 'different')
            both=f[0]!='empty' and g[0]!='empty'
            stats=Counter(pairs=1,both=int(both),same_verb=int(both and f[0]==g[0]),
                          same_active=int(both and f==g),both_leave=int(f==g==('empty',)))
            common[q].update(stats)
            if m==n:
                common[m].update(stats)
        modal={}
        for m in MODELS:
            v=known[m]
            count=max(v.values(),default=0)
            modal[m]=dict(distinct=len(v),peak=count,actions=sorted(t for t,n in v.items() if n==count))
        answer[arm]=dict(model=dict(by),pairs=dict(common),modal=modal)
    return answer

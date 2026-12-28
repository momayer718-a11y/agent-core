"""Counterfactual errors at matched fidelity. All scores come from frozen acts."""
from collections import Counter
from itertools import combinations
from math import comb
from pathlib import Path
import json
import sys

from . import metrics, world
from .loops import bits, members, transmit
from .port import valid

PULSES=('T','F','M','Mf','Ms')
FULL=(1<<16)-1


def union(words):
    mask=0
    for x in words:
        mask|=x
    return mask


def downstream(first,bs,cs,links):
    b=[bs[j] for j in members(first)]
    second=union(links[j] for j in members(first))
    c=[cs[j] for j in members(second)]
    connected=union(bs[j]&cs[k] for j in members(first) for k in members(links[j]))
    valid(connected&union(b)&union(c)==connected,'edge identity')
    return second,b,c,connected


def observe(word,truth,first,flow,nets):
    second,b,c,path=flow
    correct=word&truth
    wrong=word&~truth
    x,y=union(b),union(c)
    return dict(n=1,correct=correct.bit_count(),wrong=wrong.bit_count(),
                awake=int(bool(first)),onward=int(bool(second)),
                b_count=first.bit_count(),c_count=second.bit_count(),
                net=sum(nets[q] for q in members(first)),
                b_exact=int(word in b),c_exact=int(word in c),
                b_true=(x&correct).bit_count(),c_true=(y&correct).bit_count(),
                b_error=(x&wrong).bit_count(),c_error=(y&wrong).bit_count(),
                path_error=(path&wrong).bit_count(),path_true=(path&correct).bit_count(),
                path_any_error=int(bool(path&wrong)))


def candidates(truth,correct,fixed):
    x=correct.bit_count()
    good=[correct] if fixed else [bits(p) for p in combinations(range_set(truth),x)]
    err=[bits(p) for p in combinations(range_set(FULL^truth),8-x)]
    for right in good:
        for wrong in err:
            yield right|wrong


def range_set(mask):
    return [q for q in range(16) if mask&(1<<q)]


def one(old,data,records,i):
    truth=bits(old[i]['good'])
    a,b=[[bits(p) for p in world.marks(data,i,g)] for g in 'AD']
    bs,cs=[[bits(world.contacts(i,g,data[g,i,j])) for j in world.PLATES] for g in 'BC']
    nets=[records['B',i,j]['score'] for j in world.PLATES]
    links=[transmit(x,b) for x in bs]
    route={x:downstream(x,bs,cs,links) for x in range(16)}
    result={}
    for label in PULSES:
        original=bits(old[i][label])
        current=transmit(original,a)
        observed=observe(original,truth,current,route[current],nets)
        v={'observed':observed,'support':{}}
        correct=original&truth
        for fixed in (False,True):
            name='same_true_sites' if fixed else 'same_true_count'
            all_out=Counter()
            matched=Counter()
            present=0
            for word in candidates(truth,correct,fixed):
                first=transmit(word,a)
                entry=observe(word,truth,first,route[first],nets)
                all_out.update(entry)
                if first.bit_count()==current.bit_count():
                    matched.update(entry)
                present+=word==original
            valid(present==1 and all_out['n']==comb(8,observed['wrong'])**(1 if fixed else 2),
                  'reference support')
            for key,c in [(name,all_out),(name+'_k',matched)]:
                v['support'][key]=c['n']
                v[key]={k:u/c['n'] for k,u in c.items()}
        result[label]=v
    return result


def report(base):
    h,d,r=metrics.load_run(base)
    by_isle=[one(h,d,r,i) for i in world.ISLES]
    results={}
    for label in PULSES:
        total={}
        support=Counter()
        for record in by_isle:
            row=record[label]
            for ref,obs in row.items():
                if ref=='support':
                    for key,n in obs.items():
                        support[key]+=int(n>1)
                    continue
                total.setdefault(ref,Counter()).update(obs)
        valid(total['observed']['correct']+total['observed']['wrong']==128,'initial mass')
        for key,section in total.items():
            valid(abs(section['correct']-total['observed']['correct'])<1e-7,'same truth mass')
            if key.endswith('_k'):
                valid(section['b_count']==total['observed']['b_count'],'conditioned count')
            valid(section['path_error']<=min(section['b_error'],section['c_error'])+1e-7,'broken path')
        results[label]=dict(comparisons=total,variable_islands=support)
    return dict(sources=results,islands=by_isle)


if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))

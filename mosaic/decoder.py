"""Tie-aware source attribution and an exact, within-island permutation reference."""
from collections import Counter,defaultdict
from fractions import Fraction
from itertools import permutations
from pathlib import Path
import sys

from . import drift, host, tide, fog
from .measure import fit, marks, flip_reference, raw

TRIPLE='TFM'  # true, false, mixed in the holdout


def winners(row):
    best=max(row)
    n=row.count(best)
    return tuple(Fraction(int(x==best),n) for x in row)


def permutations_total(matrices):
    # Three candidate sources. Every possible row credit is a multiple of 1/6.
    null=Counter({0:1})
    observed=0
    sample=[]
    for mat in matrices:
        ranks=[winners(row) for row in mat]
        scores=[sum(6*ranks[r][q] for r,q in enumerate(p))
                for p in permutations(range(3))]
        host.require(all(k.denominator==1 for k in scores),'fractional tie')
        observed+=int(scores[0])
        sample.append(scores[0]/6)
        current=Counter()
        for prev,n in null.items():
            for v,m in Counter(map(int,scores)).items():
                current[prev+v]+=n*m
        null=current
    denom=null.total()
    host.require(denom==6**len(matrices),'null mass')
    host.require(sum(v*n for v,n in null.items())==denom*6*len(matrices),'null mean')
    p=Fraction(sum(n for v,n in null.items() if v>=observed),denom)
    return Fraction(observed,6),p,sample


def describe(name,matrices,labels):
    credit,p,changes=permutations_total(matrices)
    print('attribution',name,'total',str(credit),'of',len(matrices)*3,
          'chance',len(matrices),'upper reference',float(p),'per island',list(map(str,changes)))
    for j,label in enumerate(labels):
        rows=[mat[j] for mat in matrices]
        credits=[sum(winners(row)[q] for row in rows) for q in range(3)]
        print('origin',label,'credits',list(map(str,credits)),
              'sole winner',sum(row[j]==max(row) and row.count(row[j])==1 for row in rows),
              'tied winner',sum(row[j]==max(row) and row.count(row[j])>1 for row in rows),
              'self match counts',dict(sorted(Counter(row[j] for row in rows).items())))
    return changes


def match(acts,candidates,places):
    return [[fit(z,b,places) for b in candidates] for z in acts]


def discovered(root):
    parents=host.audit(root)
    data=tide.read(root/'tide',parents)
    no_sand=fog.read(root/'fog',parents,data)
    for name,replies in [('previous sand',data),('previous fog',no_sand)]:
        matrices=[]
        for i in host.ISLANDS:
            out=[marks(replies[i,4,a]) for a in 'ytu']
            candidates=[marks(data[i,3,a]) for a in 'ytu']
            matrices.append(match(out,candidates,host.SITES))
        describe(name,matrices,'ytu')


def report(data):
    tables=defaultdict(list)
    actions=defaultdict(Counter)
    repeats=[]
    for i in drift.ISLES:
        c=drift.land(i)
        arms=c.source+('Y' if c.source=='X' else 'X')+'M'
        candidates=[marks(data[i,'p',a]) for a in arms]
        letters=[c.labels[a] for a in arms]
        truth=letters[0]
        distinct=len({tuple(x if x[0]==1 else [-s for s in x]) for x in candidates})
        if distinct!=3:
            repeats.append((i,distinct))
        for g in 'fs':
            out=[marks(data[i,g,a]) for a in arms]
            tables[g,'acts'].append(match(out,candidates,host.SITES))
            tables[g,'content'].append(match(out,letters,range(8)))
            for arm,z,b in zip(TRIPLE,out,candidates):
                a=actions[g,arm]
                a['equal parent']+=fit(z,b,host.SITES)==16
                a['match sum']+=fit(z,b,host.SITES)
                a['same as sand']+=fit(z,marks(c.sand),host.SITES)==16
                a['true partition']+=fit(z,truth,host.SITES)==16
                a['right pairs']+=sum(truth[j]==truth[q] for j in host.SITES
                                      for q in range(j) if z[j]==z[q])
                a['reward']=2*a['right pairs']-56*(i+1)
        for arm,z,b in zip(TRIPLE,candidates,letters):
            a=actions['p',arm]
            a['targets selected']+=raw(z,[s*c.want for s in truth],host.SITES)//2
            a['align with marks']+=raw(z,[s*c.want for s in b],range(8))
            if arm!='M':
                a['full directed']+=z==[s*c.want for s in b]
    print('degenerate donor sets',repeats)
    primary=describe('holdout no sand / real actions',tables['f','acts'],TRIPLE)
    control=describe('holdout sand / real actions',tables['s','acts'],TRIPLE)
    print('paired contrast of credits',sum(primary)-sum(control),
          flip_reference([x-y for x,y in zip(primary,control)]))
    for g in 'fs':
        describe('holdout '+g+' / written content',tables[g,'content'],TRIPLE)
    for k,c in actions.items():
        print('holdout action',k,dict(c))
    return tables,actions


if __name__=='__main__':
    root=Path(sys.argv[1]).resolve()
    if len(sys.argv)>2 and sys.argv[2]=='discovery':
        discovered(root)
    else:
        report(drift.read(root/'drift'))

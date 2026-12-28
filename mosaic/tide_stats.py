"""Measure switching between two inherited shapes and loss across the next tide."""
from collections import Counter, defaultdict
from pathlib import Path
import sys

from .host import ISLANDS, SITES, audit, world
from .measure import fit, flip_reference, marks, raw
from .tide import coast, read


def contrast(overlap):
    return (overlap['y'][0]-overlap['y'][1]+overlap['t'][1]-overlap['t'][0])/2


def stage(parents,results,g):
    totals=defaultdict(Counter)
    deltas=[]
    for i in ISLANDS:
        c=coast(i,parents)
        y,t=c.truth['y'],c.truth['t']
        diff=[j for j in SITES if y[j]!=t[j] and j not in c.probes]
        ov={}
        choices={}
        for a in ('ytu' if g==3 else 'ytur'):
            act=marks(results[i,g,a])
            names=[a,'tested'] if a in 'yt' else [a]
            truth=c.truth.get(a,c.truth[c.fallback])
            ov[a]=[fit(act,s,SITES) for s in (y,t)]
            stats=Counter()
            stats['n']=1
            stats['y sum'],stats['t sum']=ov[a]
            stats['exact y'],stats['exact t']=[int(z==16) for z in ov[a]]
            stats['fits local truth']=fit(act,truth,SITES)
            stats['exact local truth']=int(fit(act,truth,SITES)==16)
            stats['original texture']=int(fit(act,world(i).signs['Y'],SITES)==16)
            if g==3:
                good=[u*c.want for u in truth]
                stats['full directed']=int(good==act)
                stats['correct triggers']=raw(act,good,SITES)//2
                stats['unprobed dispute match']=raw(act,good,diff)
                stats['unprobed dispute n']=len(diff)
                stats['matches at probes']=raw(act,good,c.probes)
                choices[a]=[raw(act,good,diff),len(diff),int(act==good)]
            else:
                prior=marks(results[i,3,a if a!='r' else c.fallback])
                holes=marks(c.random_holes) if a=='r' else prior
                stats['holes']=int(fit(act,holes,SITES)==16)
                stats['sand']=int(fit(act,marks(c.sand),SITES)==16)
                stats['prior exact']=int(fit(act,prior,SITES)==16)
                stats['prior sum']=fit(act,prior,SITES)
                stats['prior & local truth exact']=stats['prior exact']*stats['exact local truth']
                stats['holes & sand']=stats['holes']*stats['sand']
                stats['old local correct pairs']=sum(truth[j]==truth[k] for j in SITES
                                                     for k in range(j) if act[j]==act[k])
                choices[a]=[stats['holes'],stats['sand'],stats['prior exact']]
            for name in names:
                totals[(name,'distinct' if y!=t else 'collision')].update(stats)
        d=contrast(ov)
        if y!=t:
            deltas.append(d)
        print('tide',g,i,'first',c.first,'fit y t',ov,'actions',choices,'pair delta',d)
    for k,v in totals.items():
        print('tide totals',g,k,dict(v))
    print('paired tide',g,'n',len(deltas),'mean',sum(deltas)/len(deltas) if deltas else None,
          'islands',deltas,'tails',flip_reference(deltas))
    return totals,deltas


def report(parents,data,through=4):
    for g in range(3,through+1):
        stage(parents,data,g)
    if through==4:
        for i in ISLANDS:
            y=world(i).signs['Y']
            if fit(marks(parents[i,2,'Y']),y,SITES)!=16:
                continue
            print('original four',i,[(a,fit(marks(data[i,3,a]),y,SITES),
                  fit(marks(data[i,4,a]),y,SITES)) for a in 'ytu'])


if __name__=='__main__':
    root=Path(sys.argv[1]).resolve()
    gens=int(sys.argv[2])
    parents=audit(root)
    report(parents,read(root/'tide',parents,gens),gens)

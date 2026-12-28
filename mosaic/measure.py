"""Island-level contrasts. Neither IDs nor group polarity have to survive."""
from collections import Counter
from itertools import product
from math import comb
from pathlib import Path
from statistics import mean
import sys

from .host import ARMS, ISLANDS, SITES, audit, cycle, world

MARKED = range(8)
NEW = range(8,16)


def marks(seq):
    return [1 if j in seq else -1 for j in SITES]


def raw(a,b,sites):
    return sum(a[j]==b[j] for j in sites)


def fit(a,b,sites):
    n=raw(a,b,sites)
    return max(n,len(sites)-n)


def generalize(a,b):
    visible=raw(a,b,MARKED)
    fresh=raw(a,b,NEW)
    return fresh if visible>4 else 8-fresh if visible<4 else 4


def roads(seq,target,same):
    return sum((target[u]==target[v])==same for u,v in cycle(seq))


def statistic(x,i,g,symbol,part):
    land=world(i)
    signs=land.signs[symbol]
    if g==1:
        return roads(x,signs,land.same)
    if part=='extend':
        return generalize(marks(x),signs)
    return fit(marks(x),signs,{'known':MARKED,'fresh':NEW,'all':SITES}[part])


def chance(size):
    # Exact count for eight distinguished letters in a balanced 16-land partition.
    if size==16:
        return sum(comb(8,j)**2*max(2*j,16-2*j) for j in range(9))/comb(16,8)
    return sum(comb(4,j)*comb(4,k)*comb(8,8-j-k)*(4+abs(j-k))
               for j,k in product(range(5),repeat=2))/comb(16,8)


def paired(lives,i,g,kind,part):
    a,b=kind
    def f(arm,symbol):
        return statistic(lives[i,g,arm],i,g,symbol,part)
    own=(f(a,a)+f(b,b))/2
    other=(f(a,b)+f(b,a))/2
    blank=(f('B',a)+f('B',b))/2
    return own,other,blank,own-other


def flip_reference(numbers):
    # Exchange whole histories within each island. Directional and two-sided.
    counts=Counter({0:1})
    for x in numbers:
        out=Counter()
        for prev,n in counts.items():
            out[prev+x]+=n
            out[prev-x]+=n
        counts=out
    s=sum(numbers)
    return (sum(n for k,n in counts.items() if k>=s)/counts.total(),
            sum(n for k,n in counts.items() if abs(k)>=abs(s))/counts.total())


def describe(lives,gen,part,indices=ISLANDS):
    print('stage',gen,'part',part,'islands',len(indices))
    for pair in ('XY','TN'):
        values=[paired(lives,i,gen,pair,part) for i in indices]
        totals=[sum(col) for col in zip(*values)]
        ds=[r[-1] for r in values]
        print(pair,'sum self other blank delta',totals,'mean',
              [round(x/len(ds),3) for x in totals],'island delta',ds,
              'tails',flip_reference(ds))
    for a in ARMS:
        totals = [sum(statistic(lives[i,gen,a],i,gen,f,part) for i in indices) for f in 'XYTN']
        print('source',a,'against XYTN',*totals)


def outcomes(data,g):
    for arm in ARMS:
        full=Counter()
        for i in ISLANDS:
            z=data[i,g,arm]
            land=world(i)
            s=land.signs['T']
            if g==0:
                hits=sum(s[j]==land.want for j in z)
                full['right']+=hits
                full['points']+=2*hits-8
                if arm!='B':
                    result=marks(z)
                    prediction=[f*land.direction[arm]*land.want for f in land.signs[arm]]
                    full['observed aligned']+=raw(result,prediction,MARKED)
                    full['new aligned']+=raw(result,prediction,NEW)
                    full['all 16 aligned']+=result==prediction
                full['X exact unsigned']+=fit(marks(z),land.signs['X'],SITES)==16
                full['Y exact unsigned']+=fit(marks(z),land.signs['Y'],SITES)==16
            if g==1:
                hits=roads(z,s,land.same)
                full['right']+=hits
                full['points']+=2*hits-16
                score=roads(z,marks(data[i,0,arm]),land.same)
                full['follows ash']+=score
                full['optimal under ash']+=score==(14 if land.same else 16)
            if g==2:
                hits=sum(s[j]==s[k] for j in SITES for k in range(j)
                         if (j in z)==(k in z))
                full['right']+=hits
                full['points']+=2*hits-56
                memory=fit(marks(z),marks(data[i,0,arm]),SITES)
                full['ash']+=memory
                full['ash exact']+=memory==16
        print('payoff',g,arm,dict(full))


def report(lives,gens):
    print('random best polarity /8 and /16',chance(8),chance(16))
    for g in range(gens):
        outcomes(lives,g)
        for part in (['edge'] if g==1 else ['known','fresh','extend','all']):
            describe(lives,g,part)
    if gens>=2:
        for same in (False,True):
            group=[i for i in ISLANDS if world(i).same==same]
            print('reward same',same)
            for g in range(1,gens):
                for part in (['edge'] if g==1 else ['known','fresh','extend','all']):
                    describe(lives,g,part,group)


if __name__=='__main__':
    n=int(sys.argv[2])
    report(audit(Path(sys.argv[1]).resolve(),n),n)

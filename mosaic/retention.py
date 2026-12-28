"""Differentiate the presence of an earlier partition from actual recovery."""
from collections import Counter,defaultdict
from math import comb
from statistics import mean
from pathlib import Path
import sys

from .host import ISLANDS, ARMS, MODELS, SITES, audit, world
from .measure import fit, marks, MARKED, roads


def spans(seq,group):
    boundary=roads(seq,group,False)
    return {2:'two arcs',16:'alternating'}.get(boundary,'other')


def report(d):
    stats=defaultdict(Counter)
    for i in ISLANDS:
        land=world(i)
        for a in ARMS:
            fire,seq,out=(d[i,g,a] for g in range(3))
            first,last=marks(fire),marks(out)
            prior=spans(seq,first)
            kind=spans(seq,last)
            same=fit(first,last,SITES)
            symbols=land.signs
            if same==16:
                print('full transfer',i,a,prior,kind,'original and X Y T N',
                      [fit(last,symbols[s],SITES) for s in 'XYTN'])
            if a in 'XY' and fit(last,symbols[a],SITES)==16:
                print('axis intact',i,a,prior,kind,'first',fit(first,symbols[a],SITES))
            # Every cut is an unlabeled pair of groups. Fixing the first point
            # of a contiguous arc additionally requires a choice of boundary.
            parity=marks(seq[::2])
            halves=[marks((seq+seq)[j:j+8]) for j in range(8)]
            for name in ['all',a,prior,('motor',prior,kind),('read',MODELS[(i+2)%4])]:
                c=stats[name]
                c['n']+=1
                c[kind]+=1
                c['exact ash']+=same==16
                c['ash fit']+=same
                c['parity -> ash']+=fit(first,parity,SITES)
                c['arc -> ash']+=mean(fit(first,z,SITES) for z in halves)
                c['true fit']+=fit(last,symbols['T'],SITES)
                if a!='B':
                    c['marked exact']+=fit(last,symbols[a],MARKED)==8
                    c['source exact']+=fit(last,symbols[a],SITES)==16
                    c['source fit']+=fit(last,symbols[a],SITES)
                    c['source fit parity']+=fit(parity,symbols[a],SITES)
    for k,c in stats.items():
        print('retention',k,dict(c))
    print('chance exact partition',2/comb(16,8))
    print('threshold for arc match if two true arcs, uniform cut',1/8)


if __name__=='__main__':
    report(audit(Path(sys.argv[1]).resolve()))

"""Bounded follow-up over all eight observed degree sequences, including synthetic pairs."""
from collections import Counter,defaultdict
from itertools import combinations
from math import comb
import sys
from . import graphs as g,oracle as o,moments as m,doubles as d,readout as rr,verify
from .surface import require,dump


def candidates(b):
    deg=g.degree(g.source(b)[2])
    return sorted({g.canonical(z) for z in g.same_degrees(deg)})


def histogram(pointset,networks):
    out=[0]*24
    for straight,reachable in networks:
        out[(pointset & straight).bit_count()+(pointset & reachable).bit_count()]+=1
    return tuple(out)


def measure():
    panels={b:candidates(b) for b in g.BLOCKS}
    classes={b:[tuple(m.counts(q)[k] for k in m.NAMES) for q in choices] for b,choices in panels.items()}
    values={b:[o.pack(t) for t in q] for b,q in panels.items()}
    reports=[]
    for b in g.BLOCKS:
        entries=classes[b]
        matching=sum(comb(n,2) for n in Counter(entries).values())
        reports.append(dict(block=b,graphs=len(entries),pairs=comb(len(entries),2),
                            matched_three=matching,cases=0,identical=[],peak_ties=0,
                            peak_all=[],closest=None))
    signatures={b:[[] for q in v] for b,v in panels.items()}
    for code,n in sorted(o.space()['classes'].items()):
        networks=[(q,o.reach(q)) for q in o.orbit(o.shape(code))]
        require(len(networks)==n,'bad orbit')
        for b in g.BLOCKS:
            current=reports[b-1]
            hists=[histogram(q,networks) for q in values[b]]
            groups=defaultdict(list)
            for j,h in enumerate(hists):
                groups[h].append(j)
                signatures[b][j].append(max(s for s,n in enumerate(h) if n))
            for group in groups.values():
                if len(group)<2:
                    continue
                for i,j in combinations(group,2):
                    left,right=[panels[b][v] for v in (i,j)]
                    require(not verify.iso(set(map(frozenset,left)),set(map(frozenset,right))),
                            'isomorphic pair')
                    x,y=[d.independent(q,code) for q in (left,right)]
                    require(x==y,'unconfirmed collision')
                    current['identical'].append(dict(i=i,j=j,code=code,left=left,right=right,hist=x,
                                                      same3=classes[b][i]==classes[b][j]))
            for i,j in combinations(range(len(hists)),2):
                variation=sum(abs(u-v) for u,v in zip(hists[i],hists[j]))*(m.COUNT//n)//2
                if variation and (current['closest'] is None or current['closest']['tv']>variation):
                    current['closest']=dict(i=i,j=j,code=code,tv=variation)
                current['cases']+=1
                current['peak_ties']+=int(signatures[b][i][-1]==signatures[b][j][-1])
    for b,v in signatures.items():
        for i,j in combinations(range(len(v)),2):
            if v[i]==v[j]:
                reports[b-1]['peak_all'].append([i,j])
        nearest=reports[b-1]['closest']
        a,z=[panels[b][nearest[k]] for k in ('i','j')]
        left,right=[d.independent(e,nearest['code']) for e in (a,z)]
        require(nearest['tv']==sum(abs(left.get(i,0)-right.get(i,0)) for i in set(left)|set(right))//2,
                'different nearest pair')
        nearest.update(left=a,right=z,first=left,second=right)
    return reports


if __name__=='__main__':
    records=measure()
    print([(q['graphs'],q['pairs'],q['cases'],len(q['identical']),len(q['peak_all'])) for q in records])
    rr.write_files({'beyond.json':dump(records)+'\n'},'--write' in sys.argv)

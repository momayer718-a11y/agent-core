"""Exploratory controls preserving true positions. Each island has unit weight."""
from collections import Counter
from fractions import Fraction
from itertools import combinations
from pathlib import Path
import json
import sys
from . import independent


def summarize(blocks,observed):
    mass={0:1}
    expected=Fraction()
    for block in blocks:
        updated=Counter()
        for v,n in block.items():
            for score,count in mass.items():
                updated[v+score]+=n*count
        expected+=Fraction(sum(v*n for v,n in block.items()),block.total())
        mass=updated
    full=sum(mass.values())
    independent.require(Fraction(sum(v*n for v,n in mass.items()),full)==expected,'convolution mean')
    upper=sum(n for v,n in mass.items() if v>=observed)
    lower=sum(n for v,n in mass.items() if v<=observed)
    return dict(expectation=float(expected),observed=observed,total=full,right=upper/full,left=lower/full,
                right_count=upper,left_count=lower,minimum=min(mass),maximum=max(mass))


def report(base):
    h=json.loads((base/'memory.json').read_text())
    data,_,_=independent.read(base)
    keys=('all','same_true_count','same_true_sites')
    quantities=('b_count','net','path_error')
    pools={name+extra:{k:[] for k in quantities} for name in keys for extra in ('','_k')}
    observed=Counter()
    supports=Counter()
    for i in range(16):
        selected=tuple(j for j in range(4) if data['B',i,j]['stage']==1)
        original=set(h[i]['M'])
        good=set(h[i]['good'])
        anchored=good&original
        ant=[data['A',i,j]['trace'] for j in range(4)]
        arcs=[set() for j in range(4)]
        scores=[data['B',i,j]['score'] for j in range(4)]
        for j in range(4):
            step=data['B',i,j]['trace']
            for m in range(4):
                if len(step & data['D',i,m]['trace'])>=6:
                    arcs[j].update(step & data['C',i,m]['trace'])
        local={key:{c:Counter() for c in quantities} for key in pools}
        for candidate in combinations(range(16),8):
            word=set(candidate)
            hits=word&good
            active=tuple(j for j in range(4) if len(word&ant[j])>=6)
            flow=set().union(*(arcs[j] for j in active))
            values=dict(b_count=len(active),net=sum(scores[j] for j in active),
                        path_error=len((word-good)&flow))
            if word==original:
                independent.require(active==selected,'different direct exposure')
                observed.update(values)
            groups=['all']
            if len(hits)==len(anchored):
                groups.append('same_true_count')
                if hits==anchored:
                    groups.append('same_true_sites')
            if len(active)==len(selected):
                groups+=[g+'_k' for g in groups]
            for g in groups:
                for q,v in values.items():
                    local[g][q][v]+=1
        for name,row in local.items():
            supports[name]+=int(row['net'].total()>1)
            for q,block in row.items():
                independent.require(block.total()>0,'empty conditional law')
                pools[name][q].append(block)
    result={name:{q:summarize(blocks,observed[q]) for q,blocks in row.items()} for name,row in pools.items()}
    return dict(pools=result,variable_islands=supports)


if __name__=='__main__':
    print(json.dumps(report(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))

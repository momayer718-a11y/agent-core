"""Use all eligible worlds. Selection uses the wire, never an answer downstream."""
from collections import Counter
from itertools import combinations
from pathlib import Path
from .. import world as old, pages, origins as o
from .surface import dump, require

HERE=Path(__file__).resolve().parent
VERSION='dormancy-1'
SEEDS=(1,2,5,6,7,8,9,10,12,13,14,15,16,17)
DIGITS=o.ALPH
MODELS=old.MODELS


def perm(tag,items):
    return o.perm(VERSION+' '+str(tag),items)


def build():
    old_h=pages.replay(1)
    prepared={}
    seen=used=0
    for b in o.MAIN:
        graph=old.damage(b,'R','F')
        require(all(old.damage(b,s,t)==graph for s in 'MR' for t in 'OFB'),'different starting graphs')
        candidates=sorted(set(DIGITS)-set(''.join(graph['blue'])))
        data=old.row(b)
        zones=dict(X=data['old'],Y=data['novel'])
        require(set(o.fits(*graph.values()))==set(zones.values()),'incorrect targets')
        code={}
        for a,c in combinations(candidates,2):
            tags=''.join(z for z,group in zones.items() if o.same(group,a+c))
            code[a+c]=tags or '-'
        require(Counter(code.values())==dict(X=2,Y=2,XY=1,**{'-':1}),'capacity')
        records={'X':[],'Y':[]}
        for t in 'OFB':
            for s in 'MR':
                k=old.key(b,s+t)
                worker=old_h[k]
                _,e=old.answers(worker['case'],worker['answer'])
                if code.get(e) in records:
                    records[code[e]].append([k,e])
                    seen+=1
        if not any(records.values()):
            continue
        start={}
        for z,values in records.items():
            choices=sorted(e for e,x in code.items() if x==z)
            if values:
                source,edge=values[0]
                used+=1
            else:
                source,edge=None,perm(f'mirror {b} {z}',choices)[0]
            start[z]=dict(edge=edge,source=source,eligible=values)
        prepared[str(b)]=dict(**graph,zones=zones,code=code,start=start)
    require(tuple(map(int,prepared))==SEEDS and (seen,used)==(31,17),'selection drift')
    return prepared


if __name__=='__main__':
    print(dump(build()))

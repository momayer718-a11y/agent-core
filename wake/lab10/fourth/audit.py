"""Separate tabulation, with no import from the apparatus or replay."""
from pathlib import Path
from itertools import permutations,product
from random import Random
from collections import Counter
import json

HERE=Path(__file__).resolve().parent
PADS={'H':7,'K':2,'N':11,'T':4}
SIZES=[2,4,7,11]
NEEDS=[[7,2,11,4],[4,11,2,7],[11,7,4,2],[2,4,7,11],[4,7,11,2]]
TARGETS=[[4,8,14,22,9,15],[14,6,22,4,18,8],[8,11,4,13,14,22],
         [22,14,15,8,9,4],[6,8,14,18,4,22]]
VOLUMES=[[12,11,10,9,5,4],[9,5,12,10,4,11],[10,5,9,4,12,11],
         [10,11,5,9,4,12],[4,12,10,5,11,9]]


def read(name):
    return list(map(json.loads,(HERE/name).read_text().splitlines()))


def check(ok,msg):
    if not ok:
        raise ValueError(msg)


def preflight():
    table=read('calibration.jsonl')
    check(len(table)==20,'calibration size')
    for i,r in enumerate(table):
        s,g=5101+i//5,i%5
        m=Random(s).sample(SIZES,4)
        check((s,g,m)==(r['seed'],r['g'],r['lengths']),'mapping')
        check(sum(x==y for x,y in zip(m,NEEDS[g]))==r['fixed_hits'],'fixed rule')
        check(3*sum(VOLUMES[g])+12==r['loose_oracle']==165,'cost')
        check(r['guess_hist']==[9,8,6,0,1],'permutation counts')
    tested=0
    for m in permutations(SIZES):
        for g in range(5):
            check(sorted(NEEDS[g])==sorted(m),'rush')
            for t in TARGETS[g]:
                check(any(a+b==t for a,b in product(m,PADS.values())),'bulk')
                tested+=1
    return tested


if __name__=='__main__':
    print('independent feasibility checks',preflight())

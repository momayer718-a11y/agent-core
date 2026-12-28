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


def dist(a,b):
    if 'x' in (a,b):
        return 3
    gap=(ord(a)-ord(b))%16
    return 0 if gap==0 else 1 if gap in [1,15] else 3


def decode(pos,truth):
    yes,no=[],[]
    for k,v in truth.items():
        costs=sorted((dist(pos[k],pos[t]),t) for t in PADS)
        if costs[0][0]<=1 and costs[1][0]>costs[0][0]:
            j=costs[0][1]
            (yes if PADS[j]==v else no).append(k+j)
    return dict(right=yes,wrong=no,h=len(yes),w=len(no),
                same=sum(pos[x]==pos[y] for x,y in yes+no),
                usable=len(yes)>=2 and len(yes)>len(no))


def assignments():
    for g in range(5):
        for s in range(5101,5105):
            arms=list(['A','ISD','ISD','ISD','FZW'][g])
            Random(100*s+g).shuffle(arms)
            for arm in arms:
                yield s,g,arm


def history():
    calls,states=read('moves.jsonl'),read('states.jsonl')
    previous={}
    checks=0
    for index,((s,g,arm),r,t) in enumerate(zip(assignments(),calls,states),1):
        check((index,s,g,arm)==(t['slot'],t['seed'],t['g'],t['arm']),'schedule')
        truth=dict(zip('ABCD',Random(s).sample(SIZES,4)))
        pos=dict.fromkeys('ABCDHKNT','x')
        closed=''
        if g:
            lock=read('lock'+str(g)+'.jsonl')[s-5101]
            world=previous[s,g-1]
            pos=world['pos'].copy()
            closed=world['closed']
            if arm in ['D','S']:
                closed=''.join(sorted(closed+lock[arm]))
                pos={k:'x' if loc in closed else loc for k,loc in pos.items()}
            if arm=='Z':
                pos=dict.fromkeys(pos,'x')
            if arm=='W':
                a,b=lock['swap']
                truth[a],truth[b]=truth[b],truth[a]
        check(decode(pos,truth)==t['start'],'start links')
        fee=good=hit=0
        for order,cmd in enumerate(r['calls'],1):
            if order in t['bad_at']:
                continue
            op,*args=cmd
            if op=='rush':
                hit=sum(truth[a]==x for a,x in zip(args,NEEDS[g],strict=True))
                fee+=12*(4-hit)
            elif op=='cut':
                fee+=4*len(args)
            elif op=='put':
                fee+=len(args)//2
                pos.update(zip(args[::2],args[1::2]))
                check(all(n<=2 for loc,n in Counter(pos.values()).items() if loc!='x'),'overfilled')
                check(not set(closed).intersection(pos.values()),'closed table')
            elif op=='ship':
                for (k,j),target,n in zip(args,TARGETS[g],VOLUMES[g],strict=True):
                    exact=truth[k]+PADS[j]==target
                    good+=int(exact)
                    fee+=n*(dist(pos[k],pos[j])+20*(not exact))
        check(t['world']==dict(pos=pos,closed=closed) and t['end']==decode(pos,truth),'end')
        check((hit,good,fee if t['status']=='shipped' else None)==(t['hit'],t['good'],t['total']),'billing')
        if arm in ['A','D']:
            previous[s,g]=dict(pos=pos,closed=closed)
        checks+=1
    check(checks==len(calls)==len(states),'history length')
    return checks


if __name__=='__main__':
    print('independent checks',preflight(),'orders',history(),'seats')

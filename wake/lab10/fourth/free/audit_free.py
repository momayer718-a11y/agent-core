"""Cross-check by station occupancy. Does not import the fork or scoring program."""
import json
from pathlib import Path
from itertools import product,permutations
from collections import Counter
from random import Random
from verify_free import (verify_seats,prices,ORDER,SIZES,check,distance,RING,charge,geometry)

HERE=Path(__file__).resolve().parent


def read(name):
    return list(map(json.loads,(HERE/name).read_text(encoding='utf-8').splitlines()))


def by_station(initial):
    old=read('../states.jsonl')
    schedule=list(product(range(5101,5105),(2,3),'KRXZLB'))
    Random(410806).shuffle(schedule)
    for i,((s,g,a),o) in enumerate(zip(schedule,initial,strict=True),1):
        check((s,g,a,i)==(o['seed'],o['g'],o['arm'],o['slot']),'assignment')
        parent,=[r for r in old if (s,g-1,'D')==(r['seed'],r['g'],r['arm'])]
        check(o['parent']==parent['slot'],'actual parent')
        p=parent['world']['pos']
        pads={p[k]:k+j for k in 'ABCD' for j in SIZES if p[k]==p[j]!='x'}
        check(len(pads)==4 and set(pads.values())==set(parent['end']['right']),'pads')
        older,=set(pads.values())-set(parent['new'])
        # With three new pairs and four occupied pads, R leaves the last
        # newly occupied pad alphabetically. K leaves the only older pair.
        rev=max(t for t,v in pads.items() if v!=older)
        keep=next(t for t,v in pads.items() if v==older)
        left=keep if a=='K' else rev
        cut=''.join(sorted(set(pads)-{left}))
        closed=''.join(sorted(parent['world']['closed']+cut))
        same=pads[left]
        if a=='X':
            same=same[0]+older[1]
        if a in 'ZB':
            same=''
        pos={k:left if k in same else 'x' for k in 'ABCDHKNT'}
        check(o['world']==dict(pos=pos,closed=closed) and o['cut']==cut,'fork')
        check((o['old'],o['newer'],o['false_pair'])==
              (older,pads[rev],pads[rev][0]+older[1]),'pair labels')
        check(o['rates']==prices(g,a),'tariff')


def minimum(o):
    g,a=o['g'],o['arm']
    w=o['world']
    m=dict(zip('ABCD',Random(o['seed']).sample([2,4,7,11],4)))
    p=w['pos']
    if a in 'LB':
        # No mixed pair is initially together. To place each disjoint mixed
        # pair, move both or move one onto a full pad and displace the occupant.
        # In these two starts the only non-empty pad is an equal-length pair.
        check(not any(p[k]==p[j]!='x' and m[k]!=SIZES[j] for k in m for j in SIZES),'fee start')
        return 4
    sites=[t for t in RING if t not in w['closed']]
    values=m|SIZES
    tasks=[]
    for v,n in ORDER[g][1]:
        if v in (4,8,14,22):
            continue
        k,j=next((k,j) for k in m for j in SIZES if m[k]+SIZES[j]==v)
        left=[t for t in values if values[t]==m[k]]
        right=[t for t in values if values[t]==SIZES[j]]
        block=[]
        for i,b in permutations(sites,2):
            moving=sum(p[t]!=i for t in left)+sum(p[t]!=b for t in right)
            block.append(({i,b},moving+n*distance(i,b)))
        tasks.append(block)
    optimum=min(c+d for xy,c in tasks[0] for uv,d in tasks[1] if not xy.intersection(uv))
    check(optimum<18,'split alternative')
    return optimum


def verify_partial():
    starts=read('openings.jsonl')
    rows=read('moves.jsonl')
    results=read('states.jsonl')
    by_station(starts)
    count=verify_seats(starts,rows,results)
    return count, [minimum(o) for o in starts]

"""Post hoc. Enumerate every minimum-cost end position when only two products pay."""
from itertools import permutations,product
from collections import Counter
from starts import (RING,TOOLS,SIZE,BLADES,DIES,ORDERS,mapping,require)
from meter import decode


def all_min(o):
    w=o['world']
    p=w['pos']
    g=o['g']
    m=mapping(o['seed'])
    free=[t for t in RING if t not in w['closed']]
    require(o['arm'] in 'LB','fee treatment')
    chosen=[]
    for (v,n),rate in zip(ORDERS[g][2],o['rates']):
        if rate:
            opts=[k+j for k in BLADES for j in DIES if m[k]+SIZE[j]==v]
            require(len(opts)==2 and n>=4,'mixed order')
            chosen.append(opts)
    # One nonlocal charged job costs at least 4 by itself. With no moves
    # neither of the two jobs is local on an L or B opening. At a minimum
    # of 4 both jobs must therefore be local at different tables.
    require(not any(p[k]==p[j]!='x' for opts in chosen for k,j in opts),'unexpected local')
    positions=set()
    for a,b in product(*chosen):
        require(len(set(a+b))==4,'complement pairs overlap')
        for x,y in permutations(free,2):
            assigned={k:x for k in a}|{k:y for k in b}
            extra=[k for k in TOOLS if k not in assigned and p[k] in (x,y)]
            moves=sum(p[k]!=v for k,v in assigned.items())+len(extra)
            require(moves>=4,'less than lower bound')
            if moves!=4:
                continue
            # Extras may be moved anywhere legal. Tools that were not required
            # to move must stay put at cost four.
            choices=['x']+[t for t in free if t not in (x,y)]
            for dest in product(choices,repeat=len(extra)):
                final=p|assigned|dict(zip(extra,dest))
                if all(t=='x' or n<=2 for t,n in Counter(final.values()).items()):
                    positions.add(''.join(final[k] for k in TOOLS))
    n=len(free)
    expected=4*(n-1)*(n if o['arm']=='B' else 2*n-3)
    require(len(positions)==expected,'independent position count')
    return positions


def tabulate(o,position=None):
    sites=all_min(o)
    m=mapping(o['seed'])
    hist=Counter()
    for layout in sites:
        w=dict(o['world'],pos=dict(zip(TOOLS,layout)))
        both=decode(w,m,o['g'])
        d,c=both['direct'],both['mixed']
        hist[d['h'],d['same_true'],c['h'],c['same_true'],c['w'],c['usable']]+=1
    return dict(slot=o['slot'],layouts=len(sites),
                observed_in_minima=None if position is None else ''.join(position[t] for t in TOOLS) in sites,
                counts=[dict(h=k[0],same=k[1],mixed=k[2],same_mixed=k[3],wrong_mixed=k[4],
                             usable_mixed=k[5],n=hist[k]) for k in sorted(hist)])

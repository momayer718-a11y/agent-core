"""Post hoc counterfactual tariff. No new seats. Includes mismatched W starts."""
from itertools import permutations,product
from machine import (BLADES,DIES,ORDERS,RING,SIZE,TOOLS,answer,apply,begin,
                     distance,links,require,score)
from incentives import structures
from measures import opening


def reduced_fee(g,m,w):
    """Waive only the handling cost of the four unique, same-length products."""
    _,mixed=structures(g)
    charges=[]
    for n,x,y in mixed:
        opts=[k+j for k in BLADES for j in DIES if m[k]+SIZE[j]==x+y]
        require(len(opts)==2,'cross choices')
        charges.append((x+y,n,opts))
    free=[t for t in RING if t not in w['closed']]
    pos=w['pos']
    # If either mixed product uses separate sites, cost is at least min(n).
    # If both are local, enumerate their orientations and two full distinct sites.
    floor=min(n for v,n,options in charges)
    bound=100
    feasible=[]
    for selected in product(*(opts for v,n,opts in charges)):
        require(len(set(''.join(selected)))==4,'disjoint products')
        for sites in permutations(free,2):
            fixed={k:t for pair,t in zip(selected,sites) for k in pair}
            displaced=[k for k in TOOLS if k not in fixed and pos[k] in sites]
            cost=sum(pos[k]!=t for k,t in fixed.items())+len(displaced)
            if cost<=bound:
                if cost<bound:
                    feasible=[]
                bound=cost
                feasible.append((selected,fixed,displaced,sites))
    lower=min(floor,bound,20*min(n for v,n in ORDERS[g][2]))
    require(lower==bound,'certificate needs wider search')
    # A single optimal witness with h=0 suffices. Extras may go loose or into
    # vacated places at the same cost. We never charge a second move per object.
    for selected,fixed,extras,sites in feasible:
        choices=['x']+sorted(set(pos.values())-set(sites)-{'x'})
        for dest in product(choices,repeat=len(extras)):
            p=pos|fixed|dict(zip(extras,dest))
            if any(list(p.values()).count(t)>2 for t in free):
                continue
            rel=links(dict(w,pos=p),m)
            if rel['h']:
                continue
            rush,jobs=answer(m,g)
            for pair,(goal,n,opts) in zip(selected,charges):
                idx=next(i for i,(v,_) in enumerate(ORDERS[g][2]) if v==goal)
                jobs[idx]=pair
            d=begin(w)
            move=[a for k in TOOLS if pos[k]!=p[k] for a in (k,p[k])]
            commands=[['open'],['rush',*rush]]
            if move:
                commands.append(['put',*move])
            commands.append(['ship',*jobs])
            for cmd in commands:
                require(apply(d,cmd),'illegal witness')
            cost=score(d,m,g)
            charge=sum(n*distance(p[k],p[j]) for (k,j),(goal,n,_) in zip(selected,charges))
            require(cost['good']==6 and d['world']['pos']==p and charge+d['moved']==lower,
                    'tariff or production')
            return dict(lower=lower,split_cross_lb=floor,co_located_lb=bound,
                        positions=''.join(p[k] for k in TOOLS),ship=jobs,
                        h=rel['h'],w=rel['w'],original_fee=cost['total'])
    raise ValueError('no zero-match witness found')


def rebate(states,locks):
    for r in states:
        w,m=opening(r,states,locks)
        yield dict(slot=r['slot'],**reduced_fee(r['g'],m,w))

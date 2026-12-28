"""Post hoc tests of cost incentives. No new visitor decisions."""
from itertools import permutations, product
from machine import (ORDERS,RING,SIZE,TOOLS,V,apply,begin,
                     distance,links,require,score)
from measures import opening


def structures(g):
    anchor=[]
    mixed=[]
    for v,n in ORDERS[g][2]:
        ways=[(x,y) for x,y in product(V,V) if x+y==v]
        if len(ways)==1:
            x,y=ways[0]
            require(x==y,'anchor equality')
            anchor.append((n,x))
        else:
            require(len(ways)==2 and ways[0]==ways[1][::-1],'cross symmetry')
            mixed.append((n,*ways[0]))
    require(sorted(x for n,x in anchor)==list(V),'one anchor per size')
    require(sorted(x for n,a,b in mixed for x in (a,b))==list(V),'disjoint crosses')
    return sorted(anchor),mixed


def optimal(r,w,m):
    """Conditional long-order minimum after rush and with truth known."""
    g=r['g']
    anchor,mixed=structures(g)
    # A free mixed item occupies a whole table, splitting at least two anchors.
    # If one anchor is split, both mixed items still cost at least one per unit.
    one=anchor[0][0]+sum(n for n,x,y in mixed)
    two=anchor[0][0]+anchor[1][0]
    defect=20*min(n for v,n in ORDERS[g][2])
    lower=min(one,two,defect)
    free=[t for t in RING if t not in w['closed']]
    tool={v:[k for k in TOOLS if (m|SIZE)[k]==v] for v in V}
    require(all(len(pair)==2 for pair in tool.values()),'pairs')
    moves={(v,t):sum(w['pos'][k]!=t for k in tool[v]) for v in V for t in free}
    gap={(a,b):distance(a,b) for a in free for b in free}
    best,count,plan=10**6,0,None
    for dest in permutations(free,4):
        site=dict(zip(V,dest))
        cost=sum(moves[v,t] for v,t in site.items())+sum(n*gap[site[x],site[y]] for n,x,y in mixed)
        if cost<best:
            best,plan,count=cost,site,1
        elif cost==best:
            count+=1
    require(best<lower,'no strict incentive bound')
    from machine import answer
    rush,jobs=answer(m,g)
    d=begin(w)
    changed=[y for v,t in plan.items() for k in tool[v] if w['pos'][k]!=t for y in (k,t)]
    commands=[['open'],['rush',*rush]]
    if changed:
        commands.append(['put',*changed])
    commands.append(['ship',*jobs])
    for cmd in commands:
        require(apply(d,cmd),'infeasible certificate')
    require(score(d,m,g)['total']==best and links(d['world'],m)['h']==4,'certificate')
    observed=r['waste']+r['travel']+r['moved']
    require(observed>=best,'incoherent lower bound')
    return dict(slot=r['slot'],closed=w['closed'],split_one_lb=one,split_many_lb=two,
                defect_lb=defect,best=best,plans=count,witness=''.join(plan[v] for v in V),
                observed=observed,gap=observed-best)


def incentives(states,locks):
    for r in states:
        yield optimal(r,*opening(r,states,locks))

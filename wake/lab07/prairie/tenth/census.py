"""Recreate the earlier sampling frame from constants, including the excluded cases."""
from functools import cache
from itertools import product, permutations
from bed import EDGES,pack,read,live

ORDERS = tuple(''.join(p) for p in permutations(EDGES) if EDGES.index(p[0])<EDGES.index(p[-1]))
END = tuple(i for i,x in enumerate(ORDERS) if (
    (x[-1]=='e' and x[-2] in 'abcd') or (x[0]=='e' and x[1] in 'abcd')))
assert len(END)==96
COORD = (-5,-3,-1,1,3,5)
PARAM = tuple(product(COORD,COORD,range(13)))
MOVES = ((0,2),(1,3),(0,3,4),(1,2,4),(5,),())
BIG = 10000


def fees(j,l,t):
    u,v = 30*j+3,30*l+9
    a,b,c,d = max(0,-u),max(0,u),max(0,v),max(0,-v)
    return a+c,b+d,a+d,b+c,30*t+15


GRID = tuple((j,l,t,fees(j,l,t)) for j,l,t in PARAM)


@cache
def variable(h):
    a,b,c,d,x,e = (v*10 if v else BIG for v in h)
    return a+c,b+d,a+x+d,b+x+c,e


def run_cell(H,q,index,slow,wear):
    order = ORDERS[index]
    contacts = tuple((EDGES.index(a),EDGES.index(b)) for a,b in zip(order,order[1:]))
    attrition = tuple(wear if e==slow else 3 for e in EDGES)
    cap = 3*H

    @cache
    def go(h,choice,alpha=False):
        a = [max(0,z-d+3*q*((i in MOVES[choice])+(alpha and i==4)))
             for i,(z,d) in enumerate(zip(h,attrition))]
        give = [3*(max(0,z-cap)//6) for z in a]
        for i,j in contacts:
            a[i] += give[j]
            a[j] += give[i]
        return tuple(min(v,cap) for v in a)

    def walk(h,price,alpha=False):
        ja,jb,jp,jq,je = price
        positions = {}
        while h not in positions:
            positions[h] = len(positions)
            a,b,p,r,e = variable(h)
            a += ja
            b += jb
            p += jp
            r += jq
            e += je
            v = min(a,b,p,r,e)
            m = 5 if v>=BIG else 0 if v==a else 1 if v==b else 2 if v==p else 3 if v==r else 4
            if alpha and (m in (2,3,5) or h[4]!=cap):
                return None
            h = go(h,m,alpha)
        return list(positions),positions[h]

    def responsive(seq,k,price):
        if any(not h[4] for h in seq):
            return False
        loop = seq[k:]
        lowest = min(h[4] for h in loop)
        highest = max(h[4] for h in loop)
        if lowest==highest:
            return False
        crossed = bypassed = changes = False
        for h in loop:
            a,b,p,r,e = (x+y for x,y in zip(variable(h),price))
            through = min(p,r)
            outside = min(a,b,e)
            if through<outside and through<BIG:
                crossed = True
            if outside<through and outside<BIG:
                bypassed = True
            if max(outside,through)<BIG and through+10*(lowest-h[4])<outside<through+10*(highest-h[4]):
                changes = True
        return crossed and bypassed and changes

    admit = cuts = takes = missed = held = delayed = gone = flicker = 0
    recovered = []
    # Match equal trajectories under different cuts without changing their weights.
    for j,l,t,price in GRID:
        active = walk((cap,)*6,price,True)
        if active is None:
            continue
        admit += 1
        initial,mu = active
        scored = {}
        for cut,h in enumerate(initial[mu:]):
            cuts += 1
            seq,k = walk(h,price)
            if not responsive(seq,k,price):
                continue
            takes += 1
            for phase,x in enumerate(seq[k:]):
                missed += 1
                if x not in scored:
                    z = go(x,5)
                    post,first_cycle = walk(z,price)
                    ok = [live(s) for s in post]
                    first = next((d for d,b in enumerate(ok,1) if b),0)
                    steady = 1+max((i for i,a in enumerate(ok,1) if not a),default=0) if all(ok[first_cycle:]) else 0
                    scored[x] = first,steady
                first,steady = scored[x]
                if first==1:
                    if steady==1:
                        held += 1
                    else:
                        delayed += 1
                elif steady:
                    recovered.append((H,q,index,slow,wear,j,l,t,cut,phase,pack(x),first,steady))
                elif first:
                    flicker += 1
                else:
                    gone += 1
    go.cache_clear()
    total = len(recovered)+gone+flicker
    assert held+delayed+total==missed
    return (H,q,index,slow,wear,len(GRID),admit,cuts,takes,missed,held,delayed,total,gone,
            flicker,len(recovered)),recovered


def check(progress=None):
    cells,rows = read('grid.tsv'),read('lineage.tsv')
    count = 0
    for H,q in product(range(2,6),range(3,7)):
        for i,slow,d in product(END,EDGES,[1,2]):
            actual,events = run_cell(H,q,i,slow,d)
            assert tuple(map(str,actual))==tuple(next(cells).values()),actual
            for event in events:
                assert tuple(map(str,event))==tuple(next(rows).values())[:13],event
                count += 1
        if progress:
            progress(H,q,count)
    assert count==48555 and next(cells,None) is None and next(rows,None) is None
    return count

"""Lower bound via an enlarged state graph. Allow arbitrary stack order and lift
any component out of a pile. Horizontal pieces still require a clear bay to add.
"""
from independent import expect

def verify(stock,job,cap):
    # Supply counts are W1 W2 N1 N2 N3 N4 (wide and narrow by thickness).
    # Each pile is a base-11 vector of counts by thickness, with no ordering.
    # The largest possible supply of a single type is 4+2*3 = 10.
    # Return of ANY buried piece is allowed here. This enlarges the legal graph.
    upper=min(cap-6,8)
    roots={(stock,(0,0,0,0,0,0)):(0,1000,1000)}
    done={False:999,True:999}
    def choices(c,piles):
        for i,n in enumerate(c):
            if n==0:continue
            rem=list(c);rem[i]-=1
            if i<2:
                split=rem.copy();split[2+i]+=2
                yield tuple(split),piles
                cols=(0,3)
            else:
                cols=(1,2,4,5)
            d=11**(i if i<2 else i-2)
            for col in cols:
                if i<2 and (piles[col+1] or piles[col+2]):continue
                cp=list(piles);cp[col]+=d
                yield tuple(rem),tuple(cp)
        for j,v in enumerate(piles):
            if not v:continue
            for i in (range(2) if j%3==0 else range(2,6)):
                d=11**(i if i<2 else i-2)
                if (v//d)%11:
                    cp=list(piles);cp[j]-=d
                    nc=list(c);nc[i]+=1
                    yield tuple(nc),tuple(cp)
    def cost(p,h):
        return 2+abs(p[0]-h)+abs(p[1]-h),6+abs(4+p[2]-h)+abs(4+p[3]-h)
    for ops in range(upper+1):
        following={}
        for (c,piles),vals in roots.items():
            l=[sum((i+1)*((v//11**i)%11) for i in range(4)) for v in piles]
            p=l[0]+l[1],l[0]+l[2],l[3]+l[4],l[3]+l[5]
            d,e,f=vals
            e=min(e,d+min(cost(p,job[0])))
            f=min(f,e+min(cost(p,job[1])))
            finish=f+min(cost(p,job[2]))
            if finish<=cap:
                g=all(cost(p,h)[0]<cost(p,h)[1] for h in (5,9))
                done[g]=min(done[g],finish)
            if ops<upper:
                for a,b in choices(c,piles):
                    q,r,s,t,u,v=b
                    neighbor=a,(q,min(r,s),max(r,s),t,min(u,v),max(u,v))
                    base=following.get(neighbor,(999,999,999))
                    following[neighbor]=min(base[0],1+d),min(base[1],1+e),min(base[2],1+f)
        roots=following
    return {k:v if v<999 else None for k,v in done.items()}


def check_bounds(pressure):
    settings=[
        ("A",(3,3,0,4,4,4),(6,6,6)),
        ("D1",(3,0,0,4,4,4),(7,6,7)),
        ("D2",(3,0,0,4,0,0),(6,7,8)),
        ("D3",(0,0,0,0,0,0),(7,7,6)),
    ]
    for name,inventory,heights in settings:
        rec=pressure[name]
        # Both upper bounds are explicit, physically valid sequences. Exclude
        # every strictly better non-R price in this more permissive model.
        cap=rec["best_not_R"]-1
        result=verify(inventory,heights,cap)
        expect(result[False] is None,"cheaper non-R in relaxed removal graph")
        expect(result[True]==rec["best_R"],"lower or missing R cost")

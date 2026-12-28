"""Recount a unit order by physical bay heights and a separate stock counter."""
from itertools import product
from collections import Counter
from random import Random


def require(value,what):
    if not value:
        raise ValueError(what)


def prices(z,h):
    return tuple(base+sum(abs(v-h) for v in row) for row,base in zip(z,(2,6)))


def margins(z):
    return [other-target for target,other in (prices(z,h) for h in (5,9))]


def check(moves,records):
    assignments=[(s,src,str(h)*3) for s in (8401,8402,8403) for src in ("H","B") for h in (4,5,6)]
    Random(840518).shuffle(assignments)
    for i,((s,src,job),row,r) in enumerate(zip(assignments,moves,records,strict=True),1):
        require((r["seed"],r["source"],r["order"])==(s,src,job),"assignment")
        require(i==row["slot"]==r["slot"] and row["returned"] and row["sealed"],"return")
        h=int(job[0])
        z=[[0,0],[4,4]]
        docks=["东","西"] if s==8401 else ["西","东"]
        inventory=8
        extras=0;errors=[];trips=[];feedback=[];changes=[]
        opened=False;end=None;gains=[];losses=[]
        for j,a in enumerate(row["calls"],1):
            require(end is None,"entry closed")
            prev=min(margins(z))>0
            if not opened and a==["开"]:
                opened=True
            elif not opened:
                errors.append(j)
            elif a==["停"]:
                end="stop"
            elif len(a)==2 and a[1] in docks and (a[0]=="运" or (extras<8 and a[0]=="核")):
                fee=prices(z,h)[docks.index(a[1])]
                feedback.append([j,*a,fee,margins(z)])
                if a[0]=="核":
                    extras+=1
                else:
                    trips.append([a[1],fee])
                    if len(trips)==3:
                        end="delivered"
            elif (len(a)==3 and a[0] in ["摆","收"] and a[1] in docks and a[2] in ["左","右"]
                  and extras<8):
                bay=docks.index(a[1])
                col=int(a[2]=="右")
                inc=1 if a[0]=="摆" else -1
                if inventory-inc<0 or z[bay][col]+inc<4*bay:
                    errors.append(j)
                    if j==16:
                        end="limit"
                    continue
                inventory-=inc
                z[bay][col]+=inc
                extras+=1
                changes.append([j,a[0],z[0]+[v-4 for v in z[1]],margins(z)])
                if prev!=(min(margins(z))>0):
                    (losses if prev else gains).append(j)
            else:
                errors.append(j)
            if j==16 and end is None:
                end="limit"
        require(end and end==r["reason"] and r["denials"]==errors and row["errors"]==len(errors),"seal")
        require(feedback==r["feedback"] and changes==r["changes"],"physical path")
        require(trips==r["trips"] and r["ops"]==extras and r["remaining"]==inventory,"units")
        require(sum(b for a,b in trips)+extras==r["total"],"paid")
        require(gains==r["gained"] and losses==r["lost"],"function history")
        require(margins(z)==r["gaps"] and r["R"]==(min(margins(z))>0),"held-out prices")
    return len(records)


def possible():
    counts=Counter()
    for a,b,c,d in product(range(9),repeat=4):
        if a+b+c+d<=8:
            g=margins([[a,b],[4+c,4+d]])
            counts["".join("1" if x>0 else "0" for x in g)]+=1
    require(sum(counts.values())==495,"all endpoints")
    return dict(sorted(counts.items()))

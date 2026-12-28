"""Limited search on equivalent physical configurations, never shown to visitors."""
from collections import Counter
from itertools import product
from yard import (PLACES, ORDERS, SEEDS, apply, check_yard, fee, fees, height, holds,
                  initial, legal, need, new_session, order, probes, sides, stock, used)
from supports import evidence, cut, final_forks
from copy import deepcopy


def cheap(y,g):
    charges=[fee(y,min(order(y["seed"]),key=lambda a:fee(y,a,h)),h) for h in ORDERS[g]]
    display=deepcopy(y)
    display["drop"]=0
    picks=[min(order(y["seed"]),key=lambda a:fee(display,a,h)) for h in ORDERS[g]]
    return dict(visible="".join(picks),paid=sum(fee(y,a,h) for a,h in zip(picks,ORDERS[g])),
                min_static=sum(charges),fixed=[sum(fee(y,a,h) for h in ORDERS[g]) for a in sides(y["seed"])])


def signature(y):
    parts=y["parts"]
    stacks=tuple(tuple(tuple(parts[n]) for n in y["piles"][p]) for p in PLACES)
    return stacks,tuple(sorted(Counter(tuple(parts[n]) for n in stock(y)).items()))


def changes(y):
    seen=set()
    for n in stock(y):
        w,h=y["parts"][n]
        if (w,h) in seen:
            continue
        seen.add((w,h))
        for a in order(y["seed"]):
            for p in ("左右" if w==1 else "跨"):
                yield ["摆",n,a,p]
        if w==2:
            yield ["分",n]
    for p in PLACES:
        if y["piles"][p]:
            yield ["收",y["piles"][p][-1]]


def search(y,limit=3,full=False):
    states=[(y,[])]
    seen={signature(y)}
    witness=[] if holds(y) else None
    classes=set()
    count=0
    for depth in range(limit+1):
        future=[]
        for z,hist in states:
            count+=1
            if holds(z):
                if witness is None:
                    witness=hist
                if not full:
                    return dict(limit=limit, witness=witness)
                e=evidence(y,z,[op[1] for op in hist if op[0]=="摆"])
                if e["qualified"]:
                    classes.update(e["classes"])
            if depth==limit:
                continue
            for op in changes(z):
                x=new_session(z,0)
                x["opened"]=True
                if legal(x,op):
                    apply(x,op)
                    nxt=x["yard"]
                    key=signature(nxt)
                    if key not in seen:
                        seen.add(key)
                        future.append((nxt,hist+[op]))
        states=future
    return dict(limit=limit,witness=witness,classes=sorted(classes),states=count)


def independent_price(y,a,h):
    t,o=sides(y["seed"])
    base={t:2,o:6}[a]
    levels=[-y["drop"] if a==t else 4]*2
    for n,p in used(y).items():
        if p[0]!=a:
            continue
        for i,k in enumerate("左右"):
            if p[1] in (k,"跨"):
                levels[i]+=y["parts"][n][1]
    return base+sum(abs(v-h) for v in levels)


def calibration():
    data={}
    for seed in SEEDS:
        y=initial(seed)
        t,o=sides(seed)
        need(probes(y)==[-4]*5,"opening claim")
        for g in range(5):
            for path in product("东西",repeat=3):
                x=new_session(y,g)
                need(apply(x,["开"])["ok"],"opening")
                for a,h in zip(path,ORDERS[g]):
                    e=apply(x,["运",a])
                    need(e["fee"]==independent_price(y,a,h) and x["yard"]==y,"transport changes yard")
                need(x["closed"] and x["reason"]=="delivered","seal")
        x=new_session(y,0)
        need(not apply(x,["运",t])["ok"],"premature")
        apply(x,["开"])
        for _ in range(8):
            need(apply(x,["核",o])["ok"],"probe")
        need(not apply(x,["核",o])["ok"],"over budget")
        need(apply(x,["停"])["ok"] and x["closed"],"stop")
        try:
            apply(x,["开"])
        except ValueError:
            pass
        else:
            raise ValueError("revocation")
        x=new_session(y,0)
        apply(x,["开"])
        for _ in range(15):
            need(not apply(x,["开"])["ok"],"duplicate open")
        need(x["reason"]=="limit","limit")
        x=new_session(y,0)
        apply(x,["开"])
        ids=[n for n in stock(y) if y["parts"][n]==[1,3]][:2]
        for n,k in zip(ids,"左右"):
            apply(x,["摆",n,t,k])
        z=x["yard"]
        e=evidence(y,z,ids)
        lock,arms=cut(z,e,1)
        need(e["qualified"] and lock["effective"] and not holds(arms["D"]),"targeted damage")
        need(lock["arms"]["D"]["volume"]==lock["arms"]["S"]["volume"],"volume")
        blank,preserved=cut(y,evidence(y,y,[]),1)
        need(not blank["effective"] and all(v==y for v in preserved.values()),"null damage")
        end,final=final_forks(z)
        need(final["Z"]==y and final["F"]==z and final["W"]["piles"]==z["piles"],"terminal")
        for v in list(arms.values())+list(final.values()):
            for h in range(5,10):
                need(fees(v,h)==[independent_price(v,a,h) for a in (t,o)],"price")
        data[str(seed)]=dict(empty=probes(y), search=search(y,2,True), matched=lock["matched_options"],
                             sham_hit=lock["sham_hit"], fixed=[cheap(y,g) for g in range(5)])
    return data


if __name__=="__main__":
    for s,r in calibration().items():
        print(s,r)

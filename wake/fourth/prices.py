"""独立从出价公式、库存类型、每步实发指令重建运费和支点。"""
from collections import Counter
from itertools import combinations, product
from random import Random
from support import HERE, WAKE, load, lines, check

LAB=WAKE/"lab08"/"fourth"
SEEDS=(8401,8402,8403)
ORDERS=[(6,6,6),(7,6,7),(6,7,8),(7,7,6),(8,6,7)]


def prices(p,h):
    return [2+abs(h-p[0])+abs(h-p[1]),6+abs(h-p[2])+abs(h-p[3])]


def margin(p,h):
    x,y=prices(p,h)
    return y-x


def advantage(p):
    return margin(p,5)>0 and margin(p,9)>0


def positions(parts,order,layout,drop=0):
    p=[-drop,-drop,4,4]
    for k,where in layout.items():
        for j,side in enumerate("左右"):
            if where[1] in ("跨",side):
                p[order.index(where[0])*2+j]+=parts[k][1]
    return p


def find_classes(parts,order,layout):
    # 留下该子集的 T 支承，其他 T 支点撤走，比较所有更小子集。
    t=[k for k,w in layout.items() if w[0]==order[0]]
    store={k:v for k,v in layout.items() if k not in t}
    covers=[]
    tags=set()
    for n in range(len(t)+1):
        for item in combinations(t,n):
            if any(set(c)<=set(item) for c in covers):
                continue
            clean={**store,**{k:layout[k] for k in item}}
            if advantage(positions(parts,order,clean)):
                covers.append(list(item))
                breadth={parts[k][0] for k in item}
                tags.add("span" if breadth=={2} else "columns" if breadth=={1} else "mixed")
    return covers,sorted(tags)


def main_study():
    locks={(r["seed"],g):r for g in range(1,5) for r in load(LAB/f"lock{g}.json")}
    schedule=[]
    for g,kinds in enumerate(("A","ISD","ISD","ISD","FZW")):
        for j,s in enumerate(SEEDS,1):
            arms=list(kinds)
            Random(84000+10*g+j).shuffle(arms)
            schedule.extend((s,g,a) for a in arms)
    sources,results={},[]
    for i,((s,g,a),m,r) in enumerate(zip(schedule,lines(LAB/"moves.jsonl"),
                                           lines(LAB/"observations.jsonl"),strict=True),1):
        check([i,s,g,a]==[r[q] for q in ("slot","seed","stage","arm")] and i==m["slot"],"schedule")
        order="东西" if s==8401 else "西东"
        labels=list(range(11,29))
        Random(s).shuffle(labels)
        parts={str(k):sz for k,sz in zip(labels,[(1,2)]*4+[(1,3)]*4+[(1,4)]*4+[(2,1)]*3+[(2,2)]*3)}
        parent,old,lost,former=sources.get((s,g-1),(None,{},set(),[]))
        original=positions(parts,order,old)
        cut=[]
        if g:
            lock=locks[s,g]
            check(lock["source"]==parent,"source")
            if a in "DS":
                cut=lock["arms"][a]["ids"]
        removed=lost|set(cut)
        left=set(parts)-removed
        used={k:v for k,v in old.items() if k in left and a!="Z"}
        drop=4 if a=="W" else 0
        opening=positions(parts,order,used,drop)
        check([margin(opening,h) for h in range(5,10)]==r["start"],"start prices")
        first=None
        at_feedback=None
        freight,before,blank,ops=0,0,0,0
        trips=[]
        baseline=[-drop,-drop,4,4]
        for index,cmd in enumerate(m["calls"][1:],2):
            op,k,*tail=cmd
            ops+=op!="运"
            if op=="摆":
                check(k in left and k not in used,"stock")
                side,c=tail
                check((parts[k][0]==2)==(c=="跨"),"piece")
                used[k]=side+c
            elif op in ("运","核"):
                p=positions(parts,order,used,drop)
                if first is None:
                    first=index
                    at_feedback=advantage(p)
                if op=="运":
                    h=ORDERS[g][len(trips)]
                    f=prices(p,h)[order.index(k)]
                    trips.append([k,h,f])
                    freight+=f
                    before+=prices(opening,h)[order.index(k)]
                    blank+=prices(baseline,h)[order.index(k)]
            else:
                raise ValueError(op)
        final=positions(parts,order,used,drop)
        check(trips==r["trips"] and ops+freight==r["total"] and ops==r["ops"],"bills")
        check([margin(final,h) for h in range(5,10)]==r["end"],"end prices")
        check(used=={x:w for w,values in r["deployed"].items() for x in values},"real positions")
        covers,tags=find_classes(parts,order,used)
        check(tags==sorted(r["evidence"]["classes"]),"minimal forms")
        if a in "AD":
            sources[s,g]=(i,used,removed,tags)
        broken=bool(cut) and advantage(original) and not advantage(opening)
        repair=bool(a=="D" and broken and advantage(final) and covers and min(map(len,covers))>=2)
        results.append(dict(slot=i,seed=s,arm=a,stage=g,pre=original,start=opening,end=final,
                            cut=cut,remaining=len(left),broken=broken,repair=repair,
                            active=advantage(final),before_feedback=at_feedback,first=first,
                            margin6=margin(final,6),forms=tags,different=repair and not set(tags)&set(former),
                            minimal=covers,ops=ops,freight=freight,undo=before,clear=blank,first_trip=trips[0][0]))
    return results


def minima(h):
    # 每步累计已付总额。相同已出车数、操作数和四列高度只保留最低费用。
    states={(0,0,0,(0,0,4,4)):0}
    best={False:(999,999),True:(999,999)}
    for t in range(11):
        future={}
        for (step,moves,done,p),cost in states.items():
            check(step==t and done<3,"time")
            for j,f in enumerate(prices(p,h)):
                if done==2:
                    z=advantage(p)
                    best[z]=min(best[z],(cost+f,moves))
                else:
                    k=(t+1,moves,done+1,p)
                    future[k]=min(future.get(k,999),cost+f)
            if moves==8:
                continue
            choices={p}
            for i,change in product(range(4),(-1,1)):
                q=list(p)
                q[i]+=change
                if all(x>=y for x,y in zip(q,(0,0,4,4))) and sum(q)<=16:
                    choices.add(tuple(q))
            for q in choices:
                k=(t+1,moves+1,done,q)
                future[k]=min(future.get(k,999),cost+1)
        states=future
    return {"true":list(best[True]),"false":list(best[False])}


def units():
    folder=LAB/"unit"
    schedule=list(product(SEEDS,"HB",(4,5,6)))
    Random(840518).shuffle(schedule)
    out=[]
    for i,((s,a,h),m,r) in enumerate(zip(schedule,lines(folder/"moves.jsonl"),
                                          lines(folder/"observations.jsonl"),strict=True),1):
        order="东西" if s==8401 else "西东"
        p=[0,0,4,4]
        ops,cost,trips=0,0,0
        for op,side,*where in m["calls"][1:]:
            j=order.index(side)
            if op=="运":
                cost+=prices(p,h)[j]
                trips+=1
            else:
                ops+=1
                if op=="摆":
                    p[j*2+"左右".index(where[0])]+=1
                else:
                    check(op=="核","command")
        check(i==r["slot"]==m["slot"] and (s,a,str(h)*3)==(r["seed"],r["source"],r["order"]),"unit order")
        check(ops+cost==r["total"] and trips==3 and advantage(p)==r["R"],"unit prices")
        out.append(dict(slot=i,seed=s,source=a,h=h,ops=ops,freight=cost,end=p,
                        active=advantage(p),probe9=margin(p,9)>0))
    return dict(rows=out,optima={str(h):minima(h) for h in (4,5,6)})


def run():
    return dict(main=main_study(),unit=units())


if __name__=="__main__":
    out=run()
    check(out==load(HERE/"prices.json"),"prices")
    print("OK 08",len(out["main"]),out["unit"]["optima"])

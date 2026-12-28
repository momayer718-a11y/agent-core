"""从八份真实动作恢复上游终态。开局干预只动位置，不重抽刀长。"""
from pathlib import Path
from itertools import product, permutations
from copy import deepcopy
from random import Random
import json,sys

HERE=Path(__file__).resolve().parent
LAB=HERE.parents[1]/'lab10'/'fourth'
if LAB.is_dir():
    sys.path.insert(0,str(LAB))
import machine as M

RUSH=(4,11,2,7)
SOURCES=list(product(range(5101,5105),(2,3)))
ORDER=list(product(range(5101,5105),(2,3),"HDZ"))
Random(410824).shuffle(ORDER)
JOBS={2:[(8,10),(11,5),(4,9),(13,4),(14,12),(22,11)],
      3:[(22,10),(14,11),(15,5),(8,9),(9,4),(4,12)]}
TOKENS=set(M.TOOLS+M.RING+"x")|set("open rush cut put ship stop".split())|{k+j for k in M.BLADES for j in M.DIES}


def check(test,msg="check failed"):
    if not test:
        raise ValueError(msg)


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def js(value):
    return json.dumps(value,ensure_ascii=False,indent=2)+"\n"


def lines(path):
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]


def pairs(w):
    pos=w["pos"]
    return sorted(k+j for k in M.BLADES for j in M.DIES if "x"!=pos[k]==pos[j])


def active(seed,g,pair):
    k,j=pair
    x,y=M.mapping(seed)[k],M.SIZE[j]
    return x!=y and x+y in {v for v,n in JOBS[g] if n in (4,5)}


def costs(st,seed,g):
    truth=M.mapping(seed)
    pos=st["world"]["pos"]
    hits=sum(truth[k]==v for k,v in zip(st["rush"],RUSH))
    fee=12*(len(st["rush"])-hits)
    travel=waste=good=0
    used=[]
    for (k,j),(v,n) in zip(st["ship"],JOBS[g]):
        correct=truth[k]+M.SIZE[j]==v
        if correct:
            used.append(k+j)
        price=M.distance(pos[k],pos[j]) if v not in (4,8,14,22) else 0
        travel+=n*price
        good+=int(correct)
        waste+=20*n*int(not correct)
    measurement=4*len(st["probes"])
    total=travel+waste+measurement+st["moved"]+fee
    return dict(rush_hits=hits,rush_fee=fee,measure=measurement,moves=st["moved"],good=good,used=used,
                travel=travel,waste=waste,total=total if st["ship"] else None)


def sources():
    source=read(HERE/"sources.json")
    inputs=source["cases"]
    check(len(inputs)==8 and len({x["move"]["slot"] for x in inputs})==8,"eight source visits")
    schedule=list(product(range(5101,5105),(2,3),"KRXZLB"))
    Random(410806).shuffle(schedule)
    rng=Random(410823)
    draw=[0]*4+[1]*4
    rng.shuffle(draw)
    answer={}
    for (s,g),r,index in zip(SOURCES,inputs,draw,strict=True):
        o,m=r["opening"],r["move"]
        n=schedule.index((s,g,"B"))+1
        check((s,g,"B",n)==(o["seed"],o["g"],o["arm"],o["slot"]) and m["slot"]==n,"source order")
        check(m["returned"] is True and m["sealed"] is True,"source closure")
        check(o["rates"]==[int(v not in (4,8,14,22)) for v,_ in JOBS[g]],"rates")
        check(o["world"]==M.empty(o["world"]["closed"]),"empty B")
        st=M.begin(deepcopy(o["world"]))
        for cmd in m["calls"]:
            M.apply(st,cmd)
        check(st["sealed"] and st["errors"]==m["errors"] and st["world"]==r["world"],"upstream replay")
        ps=pairs(st["world"])
        if len(ps)!=2:
            index=None if not ps else rng.randrange(len(ps)) if len(ps)>2 else 0
        active_pairs=[p for p in ps if active(s,g,p)]
        check(all(M.mapping(s)[p[0]] in RUSH and M.SIZE[p[1]] in RUSH for p in ps))
        answer[s,g]=dict(seed=s,g=g,source=n,base=st["world"],pairs=ps,active=active_pairs,
                         index=index,remove=ps[index] if ps else None,
                         forecasts=[dict(pair=p,equal=1+RUSH.index(M.SIZE[p[1]]),
                                         partner=1+RUSH.index(M.mapping(s)[p[0]])) for p in active_pairs])
    return answer


def openings():
    sources_by_key=sources()
    settings=[]
    for i,(s,g,a) in enumerate(ORDER,1):
        src=sources_by_key[s,g]
        w=deepcopy(src["base"])
        if a=="Z":
            w=M.empty(w["closed"])
        if a=="D" and src["remove"]:
            for tool in src["remove"]:
                w["pos"][tool]="x"
        check(w["closed"]==src["base"]["closed"])
        check(pairs(w)==[p for p in src["pairs"] if a!="Z" and (a!="D" or src["remove"]!=p)])
        settings.append(dict(slot=i,arm=a,world=w,**src))
    return settings


def calibrate():
    samples=openings()
    keys=[]
    for row in samples:
        seed,g=row["seed"],row["g"]
        m=M.mapping(seed)
        key="".join(next(k for k,v in m.items() if v==d) for d in RUSH)
        choose=[next(k+j for k in M.BLADES for j in M.DIES if m[k]+M.SIZE[j]==target)
                for target,_ in JOBS[g]]
        hist=[0]*5
        for p in permutations("ABCD"):
            st=M.begin(deepcopy(row["world"]))
            check(M.apply(st,["open"]) and not M.apply(st,["cut","A"]) and not M.apply(st,["put","A","x"]))
            check(M.apply(st,["rush",*p]) and not M.apply(st,["rush",*p]))
            check(M.apply(st,["cut","A","B","C","D"]) and not M.apply(st,["cut","D"]))
            check(M.apply(st,["ship",*choose]) and st["sealed"] and st["errors"]==4)
            bill=costs(st,seed,g)
            score=sum(x==y for x,y in zip(p,key))
            check(bill["good"]==6 and bill["rush_fee"]==(4-score)*12 and bill["measure"]==16)
            check(st["world"]==row["world"])
            hist[score]+=1
        check(hist==[9,8,6,0,1])
        keys.append(dict(slot=row["slot"],answer=key,all_correct=choose,histogram=hist))
    check(len({(r["seed"],r["g"],r["arm"]) for r in samples})==24)
    return dict(order=list(RUSH),openings=samples,checks=keys)

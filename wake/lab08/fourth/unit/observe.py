"""Derive outcomes from primitive calls. No names or local entry state are needed."""
import json
from pathlib import Path
from blocks import MAPS, ZERO, session, schedule, sides, apply, quotes, gaps, relation, need

BASE = Path(__file__).resolve().parent


def read(name):
    return json.loads((BASE/name).read_text())


def rows(name):
    return list(map(json.loads,(BASE/name).read_text().splitlines()))


def prepared():
    # Construct B independently before considering any observed source.
    starts={(s,"B",h):session(s,h) for s in MAPS for h in (4,5,6)}
    sources=read("sources.json")
    for n,s,src in zip((24,25,28),MAPS,sources,strict=True):
        need(src==dict(seed=s,slot=n,p=list(ZERO),stock=0,lost=18,drop=0,sealed=True),"source")
        for h in (4,5,6):
            x=session(src["seed"],h)
            x["p"]=src["p"].copy()
            need(starts[s,"B",h]==x,"different start")
            starts[s,"H",h]=x
    return starts


def measure(raw,start,twin,key,opt):
    s,arm,h=key
    need(set(raw)=={"slot","returned","sealed","calls","errors"},"fields")
    need(raw["returned"] is True and raw["sealed"] is True,"return or seal missing")
    need(type(raw["calls"]) is list and 1<=len(raw["calls"])<=16,"budget")
    denials=[]; changes=[]; feedback=[]; gains=[]; losses=[]
    for j,args in enumerate(raw["calls"],1):
        need(type(args) is list and all(type(a) is str for a in args),"arguments")
        prior=relation(start["p"])
        event=apply(start,args)
        other=apply(twin,args)
        need(other==event and start==twin,"paired consequence")
        if not event["ok"]:
            denials.append(j)
        elif args[0] in ("摆","收"):
            p=start["p"]
            changes.append([j,args[0],p.copy(),gaps(p)])
            if prior!=relation(p):
                (losses if prior else gains).append(j)
        elif event["value"] is not None:
            feedback.append([j,args[0],args[1],event["value"],gaps(start["p"])])
    need(type(raw["errors"]) is int and raw["errors"]==len(denials),"errors")
    need(start["open"] and start["closed"],"missing end")
    p=start["p"]
    complete=start["reason"]=="delivered"
    minimum=[opt[str(h)][name]["best"] for name in ("R","not_R")]
    freight=sum(fee for _,fee in start["trips"])
    total=start["ops"]+freight
    delta=[total-m for m in minimum] if complete else None
    if complete:
        need(delta[0 if relation(p) else 1]>=0,"price under minimum")
    first=feedback[0][0] if feedback else 17
    t,o=sides(s)
    return dict(slot=raw["slot"],seed=s,source=arm,order=str(h)*3,reason=start["reason"],
                complete=complete,denials=denials,ops=start["ops"],freight=freight,total=total,
                deltas=delta,global_regret=total-min(minimum) if complete else None,
                changes=changes,feedback=feedback,queries=sum(v[1]=="核" for v in feedback),
                pre=[e[0] for e in changes if e[0]<first],post=[e[0] for e in changes if e[0]>first],
                gained=gains,lost=losses,pre_R=min(feedback[0][-1])>0 if feedback else None,
                trips=start["trips"],route="".join("T" if a==t else "O" for a,_ in start["trips"]),
                p=p,remaining=8-sum(p),gaps=gaps(p),R=relation(p),h9=gaps(p)[1]>0,
                order_gap=quotes(p,h)[1]-quotes(p,h)[0],success=complete and relation(p))


def derive(moves,opt):
    from copy import deepcopy
    need(all(type(r["slot"]) is int for r in moves) and
         [r["slot"] for r in moves]==list(range(1,len(moves)+1)) and len(moves)<=18,"order")
    starts=prepared()
    out=[]
    for row in moves:
        key=s,arm,h=schedule()[row["slot"]]
        other=s,"H" if arm=="B" else "B",h
        out.append(measure(row,deepcopy(starts[key]),deepcopy(starts[other]),key,opt))
    return out

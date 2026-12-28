"""Replay from public argument arrays; no private environment or service."""
import json
from pathlib import Path
from copy import deepcopy
from yard import (SEEDS, ORDERS, apply, initial, clear, new_session, probes, used, holds,
                  fees, fee, schedule, need, sides, margin)
from supports import cut, evidence, final_forks, without
from baseline import cheap, independent_price, search

BASE=Path(__file__).resolve().parent


def canonical(x):
    return json.dumps(x,ensure_ascii=False,sort_keys=True,allow_nan=False)


def readrows(name):
    return list(map(json.loads,(BASE/name).read_text().splitlines()))


def cost(y, loads):
    return sum(fee(y,a,h) for a,h,_ in loads)


def observe(start,row):
    i=row["slot"]
    seed,g,arm=schedule()[i]
    need(seed==start["seed"],"seed")
    x=new_session(start,g)
    placed=[]; events=[]; flags=[]; acted=[]; first=[]; before=[]; quotes=[]
    errors=0; moves=0
    need(set(row)=={"slot","returned","sealed","errors","calls"},"fields")
    need(row["returned"] is True and row["sealed"] is True,"missing")
    need(type(row["calls"]) is list and 1<=len(row["calls"])<=16,"call count")
    for j,args in enumerate(row["calls"],1):
        need(type(args) is list and all(type(k) is str for k in args),"command")
        y=x["yard"]
        e=apply(x,args)
        if not e["ok"]:
            errors+=1
            events.append([j,"denied"])
            continue
        cmd=args[0]
        if cmd in ("开","停"):
            continue
        moves+=1
        if cmd=="摆":
            placed.append(args[1])
        if cmd in ("摆","收","分"):
            flags.append([j,probes(y)])
            if not first:
                before.append(j)
            if cmd=="摆":
                acted.append([j,args[2]])
        else:
            a=args[1]; h=e["h"]
            need(e["fee"]==independent_price(y,a,h),"price mismatch")
            quotes.append([j,cmd,a,h,e["fee"],fees(y,h)])
            if not first:
                first=[j,cmd,a]
        events.append([j,cmd])
    need(type(row["errors"]) is int and row["errors"]==errors,"denials")
    need(x["closed"] and x["opened"],"unfinished")
    end=x["yard"]; trips=x["trips"]; freight=sum(v for _,_,v in trips)
    source=initial(seed)
    mask=clear(start)
    proof=evidence(start,end,placed)
    result=dict(slot=i,seed=seed,stage=g,arm=arm,reason=x["reason"],actions=moves,
                first_action=next((e for e in events if e[1]!="denied"),None),
                first_place=acted[0] if acted else None, first_feedback=first,
                material_before_feedback=before, both_measured=len({e[2] for e in quotes})==2,
                quotes=quotes, events=flags, start=probes(start), end=probes(end),
                original_claim_now=margin(end,6)>0, deployed=end["piles"], lost=end["lost"],
                evidence=proof, trips=trips, ops=x["ops"], freight=freight, total=x["ops"]+freight,
                undo_fee=cost(start,trips), settled_fee=cost(end,trips),
                mask_fee=cost(mask,trips), empty_price_fee=cost(source,trips),
                single_fee={n:cost(without(end,{n}),trips) for n in used(end)},
                baseline=cheap(start,g), mask_baseline=cheap(mask,g))
    return result,end


def interventions(g,previous):
    locks=[]; configs={}
    for seed in SEEDS:
        record,y=previous[seed]
        need(record["stage"]==g-1 and record["arm"]==("A" if g==1 else "D"),"lineage")
        if g==4:
            lock,arms=final_forks(y)
        else:
            lock,arms=cut(y,record["evidence"],g)
        lock["source"]=record["slot"]
        for a,v in arms.items():
            lock["arms"][a]["placement_search"]=search(v,3)
            lock["arms"][a]["mask_search"]=search(clear(v),3)
            lock["arms"][a]["mask_stock"]=sorted(clear(v)["parts"],key=int)
        locks.append(lock)
        configs[seed]=arms
    return locks,configs


def reconstruct(rows):
    need([r["slot"] for r in rows]==list(range(1,len(rows)+1)) and len(rows)<=39,"order")
    results=[]; ends=[]; previous={}
    stage=0; current={s:dict(A=initial(s)) for s in SEEDS}
    for row in rows:
        seed,g,arm=schedule()[row["slot"]]
        if g!=stage:
            locks,current=interventions(g,previous)
            need(canonical(locks)==canonical(json.loads((BASE/f"lock{g}.json").read_text())),"lock mismatch")
            stage=g
        result,y=observe(current[seed][arm],row)
        results.append(result)
        ends.append(y)
        if arm in ("A","D"):
            previous[seed]=(result,y)
    return results,ends,previous


def inputs(rows,results,ends):
    starts=[]; previous={}; level=0
    current={s:dict(A=initial(s)) for s in SEEDS}
    for row,r,y in zip(rows,results,ends,strict=True):
        seed,g,arm=schedule()[row["slot"]]
        if g!=level:
            _,current=interventions(g,previous)
            level=g
        starts.append(current[seed][arm])
        if arm in ("A","D"):
            previous[seed]=(r,y)
    return starts

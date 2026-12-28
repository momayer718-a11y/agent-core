"""Counterfactual replay on cleared stores; no evaluations are fed back to visitors."""
from yard import (new_session, apply, clear, holds, probes, initial, ORDERS,
                  used, need, fees, sides)
from supports import evidence
from baseline import cheap


def repeat(start,calls,stage):
    x=new_session(start,stage)
    denied=[];placed=[];trace=[]
    for j,cmd in enumerate(calls,1):
        if x["closed"]:
            break
        event=apply(x,cmd)
        if not event["ok"]:
            denied.append(j)
        elif cmd[0]=="摆":
            placed.append(cmd[1])
        trace.append(event)
    end=x["yard"]
    return dict(reason=x["reason"],denied=denied,trips=x["trips"],
                ops=x["ops"],total=x["ops"]+sum(f for a,h,f in x["trips"]),
                end=probes(end),qualified=evidence(start,end,placed)["qualified"])


def mask_test(y,stage,calls):
    mask=clear(y)
    blank=initial(y["seed"])
    blank["drop"]=y["drop"]
    need(not used(mask) and mask["lost"]==y["lost"],"clearing retained deployed parts")
    return dict(original=repeat(y,calls,stage),mask=repeat(mask,calls,stage),
                pristine=repeat(blank,calls,stage),already_empty=mask==y,
                mask_differs_from_pristine=mask!=blank,
                missing_kinds=sorted(list(y["lost"].values())))


def feedback_detail(start,row,rec):
    x=new_session(start,rec["stage"])
    first=rec["first_feedback"][0] if rec["first_feedback"] else 17
    physical=[]
    front=None
    before_quote=None
    for j,args in enumerate(row["calls"],1):
        if j==first:
            before_quote=probes(x["yard"])
        ev=apply(x,args)
        if not ev["ok"]:
            continue
        if args[0] in ("摆","收","分"):
            physical.append(j)
        if args[0]=="运" and front is None:
            front=j
    held=lambda z:z[0]>0 and z[4]>0
    return dict(before=before_quote,pre_held=held(before_quote) if before_quote else None,
                initial_R=holds(start),end_R=held(rec["end"]),
                first_ship=front,ship_without_query=(front==first),
                pre_ops=[j for j in physical if j<first],
                post_ops=[j for j in physical if j>first],
                ever_R=holds(start) or any(held(v) for j,v in rec["events"]))


def analyze(starts,moves,results):
    data=[]
    for y,row,record in zip(starts,moves,results,strict=True):
        effects=mask_test(y,record["stage"],row["calls"])
        need(effects["original"]["total"]==record["total"],"original fee")
        data.append(dict(slot=row["slot"],feedback=feedback_detail(y,row,record),**effects))
    return data

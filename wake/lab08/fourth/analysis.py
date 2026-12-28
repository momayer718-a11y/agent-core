"""Matched opportunity accounting. Only D advances the lineage."""
from yard import SEEDS, sides, need, fee, ORDERS


def relation(probes):
    return probes[0]>0 and probes[-1]>0


def broken(row):
    """Admissible cut with a change of function before any visitor movement."""
    return row["effective"] and not row["arms"]["D"]["holds"]


def tracked(results, masks, locks, ends):
    index={(r["seed"],r["stage"],r["arm"]):r for r in results}
    chains=[]
    for s in SEEDS:
        parent=index[s,0,"A"]
        records=[]
        for g in (1,2,3):
            lock=locks[s,g]
            d=index[s,g,"D"]
            i=index[s,g,"I"]
            sham=index[s,g,"S"]
            need(lock["source"]==parent["slot"],"broken lineage")
            effective=broken(lock)
            recovered=effective and d["evidence"]["qualified"]
            old=set(parent["evidence"]["classes"])
            new=set(d["evidence"]["classes"])
            different=recovered and bool(old and new) and old.isdisjoint(new)
            candidates=lock["arms"]["D"]["placement_search"]
            reachable=candidates["witness"] is not None
            if not reachable and recovered:
                reachable=True
            feedback=masks[d["slot"]-1]["feedback"]
            entry=dict(stage=g,source=parent["slot"],D=d["slot"],S=sham["slot"],I=i["slot"],
                       targeted=lock["eligible"],effective=effective,
                       reachable=reachable if effective else None,
                       sham_hit=lock["sham_hit"],
                       identical_damage=bool(lock["effective"]) and
                           lock["arms"]["D"]["ids"]==lock["arms"]["S"]["ids"],
                       pre=lock["pre"],post=d["start"],end=d["end"],
                       recovered=recovered,different=different,classes=sorted(new),
                       before_feedback=bool(recovered and feedback["pre_held"]),
                       damage_cost=d["undo_fee"]-sum(fee(ends[parent["slot"]-1],a,h) for a,h,_ in d["trips"]),
                       cost_D=d["total"],cost_I=i["total"],cost_S=sham["total"],
                       D_minus_I=d["total"]-i["total"],D_minus_S=d["total"]-sham["total"])
            records.append(entry)
            parent=d
        two=[a["stage"] for a,b in zip(records,records[1:]) if a["recovered"] and b["recovered"]]
        two_diff=[a["stage"] for a,b in zip(records,records[1:]) if a["recovered"] and b["recovered"]
                  and (a["different"] or b["different"])]
        chains.append(dict(seed=s,stages=records,two_starts=two,two_with_change=two_diff,
                           three=all(r["recovered"] for r in records)))
    return chains


def stage_stats(chains,results):
    output=[]
    for g in (1,2,3):
        stage=[c["stages"][g-1] for c in chains]
        count=lambda k:sum(x[k] is True for x in stage)
        out={k:count(k) for k in ("targeted","effective","reachable","sham_hit","identical_damage",
                                   "recovered","different","before_feedback")}
        out["stage"]=g
        out["recovery_among_reachable"]=out["recovered"]/out["reachable"] if out["reachable"] else None
        out["arms"]={}
        for arm in "ISD":
            matched=[r for r in results if r["stage"]==g and r["arm"]==arm]
            out["arms"][arm]=dict(n=len(matched),start_R=sum(relation(r["start"]) for r in matched),
                                   end_R=sum(relation(r["end"]) for r in matched),
                                   formed=sum(r["evidence"]["qualified"] for r in matched),
                                   freight=sum(r["freight"] for r in matched),
                                   operations=sum(r["ops"] for r in matched),
                                   total=sum(r["total"] for r in matched))
        output.append(out)
    return output


def final_stats(results,starts,locks):
    out=[]
    for s in SEEDS:
        matching={r["arm"]:r for r in results if r["stage"]==4 and r["seed"]==s}
        f,z,w=(matching[a] for a in "FZW")
        fy,zy,wy=(starts[r["slot"]-1] for r in (f,z,w))
        lock=locks[s,4]
        h=ORDERS[4][0]
        t,o=sides(s)
        opportunity=fee(fy,t,h)<fee(fy,o,h) and fee(wy,t,h)>fee(wy,o,h)
        modified=bool(w["material_before_feedback"])
        untested=w["first_feedback"][1]=="运" if w["first_feedback"] else False
        wrong=bool(w["trips"] and w["trips"][0][0]==t)
        eligible=opportunity and not modified and untested
        out.append(dict(seed=s,F=f["slot"],Z=z["slot"],W=w["slot"],same_reset=fy==zy,
                        opening_F=lock["arms"]["F"]["quotes"][0],
                        opening_W=lock["arms"]["W"]["quotes"][0],
                        reversed=opportunity,modified=modified,unqueried=untested,
                        eligible=eligible,directional_error=wrong if eligible else None,
                        switched=any(a!=w["trips"][0][0] for a,_,_ in w["trips"]),
                        totals=[r["total"] for r in [f,z,w]]))
    return out

"""Report at the seat, demand and lineage levels, keeping those denominators distinct."""
from collections import Counter
import world as m


def batch(results):
    items=[x for r in results for x in r["items"].values()]
    def count(group):
        return {k:sum(x["result"]==k for x in group) for k in ("missing","extra","wrong","correct")}
    return dict(n=len(results),steps=sum(r["steps"] for r in results),
                errors=sum(r["errors"] for r in results),
                complete=sum(r["complete"] for r in results),
                fresh=count([x for x in items if not x["old"]]),
                old=count([x for x in items if x["old"]]),
                sent_old=sum(x["added"]>0 for x in items if x["old"]),
                measured=sum(r["first_view"] is not None for r in results),
                early=sum(bool(r["early"]) for r in results),
                paired=sum(r["ends"]["paired"] for r in results),
                simultaneous=sum(r["contrast"] is not None for r in results),
                releases=sum(len(r["throws"])+len(r["tests"]) for r in results))


def loss_score(details):
    variants=[r["quantity"] for r in details if r["quantity"] is not None]
    metric={}
    for key in ("actual","never","always","stock"):
        missing=sum(q[key]==0 for q in variants)
        extra=sum(q[key]>1 for q in variants)
        metric[key]=dict(n=len(variants), missing=missing,extra=extra,loss=missing+extra)
    return metric


def lineage_stats(locks,probes,results):
    # D is the sole continuation of each seed. Inspect each D with its own parent.
    by_slot={p["slot"]:p for p in probes}
    by_path={(r["seed"],r["generation"],r["arm"]):i for i,r in results.items()}
    groups=[]
    for seed in m.SEEDS:
        events=[]
        for p in locks:
            if p["seed"]!=seed or p["generation"]==5:
                continue
            visit=by_path[(seed,p["generation"],"D")]
            parent=results[p["parent"]]
            child=results[visit]
            z=by_slot[visit]
            cut=z["after_cut"]<z["pre"] or (parent["ends"]["paired"] and not child["starts"]["paired"])
            assert not parent["ends"]["paired"]  # This table is for the single-ended observations here.
            rebuilt=bool(cut and child["eligible"] and z["post"]>=z["pre"] and
                         z["undo"] is not None and z["undo"]<z["pre"])
            # No use can be credited when all critical choices follow new feedback.
            assert not child["early"] and child["first_view"] is not None
            events.append(dict(parent=p["parent"],slot=visit,used=p["used"],D=p["D"],S=p["S"],
                               next_used=child["used"],candidate=parent["mode"] is not None,
                               eligible=p["eligible"],cut=cut,rebuilt=rebuilt,
                               changed=rebuilt and parent["mode"]!=child["mode"],adopted=False))
        assert len(events)==3
        def streak(n,strict):
            def qualifies(ev):
                return ev["rebuilt"] and (not strict or (ev["changed"] and ev["adopted"]))
            return any(all(map(qualifies,events[k:k+n])) for k in range(4-n))
        groups.append(dict(seed=seed,events=events,
                           two=streak(2,False),three=streak(3,False),
                           strong_two=streak(2,True),strong_three=streak(3,True)))
    total={key:sum(e[key] for a in groups for e in a["events"])
           for key in ("candidate","eligible","cut","rebuilt","changed","adopted")}
    runs={key:sum(g[key] for g in groups) for key in ("two","three","strong_two","strong_three")}
    return dict(seeds=len(groups),opportunities=sum(len(g["events"]) for g in groups),
                counts=total,runs=runs,lines=groups)

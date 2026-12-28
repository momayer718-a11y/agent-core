"""Six-route physical probes and clear-history controls. Never run on live worlds."""
from itertools import permutations
from copy import deepcopy
from verify import independent
import world as m


def bench_test(seed, w, layout):
    # Project the retained paper pattern back to its three inputs, conditional on
    # an observer knowing layout. Do not give this reconstruction to a visitor.
    loads=[list(m.paper(w["places"][letter])) for letter in layout]
    outputs=set()
    reverse=set()
    bare=set()
    for order in permutations(m.OUT):
        route="".join(order)
        dirty=m.reset(seed,w)
        dirty["route"]=route
        bare.add(m.fingerprint(dirty["places"]))
        for i,load in enumerate(loads,1):
            dirty["places"][str(i)]=list(load)
            for x in load:
                for c in x:
                    dirty["places"]["0"].remove(c)
        m.check(dirty)
        out,bad,_=independent(dirty,[["go"]])
        assert not bad
        outputs.add(m.fingerprint([out["places"][d] for d in m.OUT]))
        # For an observer who lacks the original inputs, explicitly construct
        # all six histories ending with exactly the same visible material.
        alternative=deepcopy(w)
        alternative["route"]=route
        assert not any(w["places"][p] for p in m.PORTS)
        for src,dst in zip(m.PORTS,route):
            alternative["places"][src]=list(m.paper(w["places"][dst]))
            alternative["places"][dst]=[x for x in w["places"][dst] if not set(x)<=set(m.PAPER)]
        m.check(alternative)
        other,errors,_=independent(alternative,[["go"]])
        assert not errors and other["places"]==w["places"]
        reverse.add(route)
    assert len(bare)==1 and len(reverse)==6
    assert m.relation(w)["K"]==len(outputs)
    return dict(K=len(outputs),compatible_without_source=len(reverse),empty_views=len(bare))


def loss_map(rows, locks, starts, ends, results):
    totals=[]
    for p in locks:
        seed,g,j=p["seed"],p["generation"],p["parent"]
        route=ends[j]["route"]
        before=bench_test(seed,ends[j],route)
        for i,r in results.items():
            if r["seed"]!=seed or r["generation"]!=g:
                continue
            start,end=starts[i],ends[i]
            after=bench_test(seed,start,route)
            final=bench_test(seed,end,end["route"])
            step=r["contrast"]
            without=None
            if step and not r["moved_tray"]:
                # Cancel the entire release of paper by omitting the individual
                # loading calls when the trace consists of simple table moves.
                ops=rows[i-1]["calls"]
                indices=[k for k,op in enumerate(ops[:step-1])
                         if len(op)==4 and op[0]=="put" and op[2]=="0" and
                         op[3] in list(m.PORTS) and set(op[1])<=set(m.PAPER)]
                edited=[op for k,op in enumerate(ops) if k not in indices]
                no_add,bad,_=independent(start,edited)
                kept = [k+1 for k in range(len(ops)) if k not in indices]
                original_bad = rows[i-1]["refused"]
                if [kept[k-1] for k in bad]==original_bad and no_add["bins"]==end["bins"]:
                    without=m.relation(no_add)["K"]
                    assert without==r["without_new"]["K"]
            totals.append(dict(seed=seed,generation=g,arm=r["arm"],slot=i,
                               pre=before["K"],after_cut=after["K"],post=final["K"],undo=without))
    return totals

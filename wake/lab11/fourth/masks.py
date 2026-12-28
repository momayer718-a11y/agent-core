"""Control for missing material and for the informational value of a fresh test."""
from itertools import permutations
from collections import defaultdict
from verify import independent, measure
import world as m


def inspect(rows, starts, results):
    observed=defaultdict(set)
    probes=[]
    for i,r in results.items():
        w=starts[i]
        missing="".join(sorted(set(w["removed"])))
        observed[missing].add(w["route"])
        # Retain only the unavailable kinds. Hold goals fixed within a seat.
        bare=m.reset(r["seed"],w)
        assert bare["removed"]==w["removed"] and measure(bare)["K"]==1
        assert r["first_view"] and not r["early"]
        prefix=rows[i-1]["calls"][:r["first_view"]]
        assert prefix[-1]==["look"] and prefix.count(["go"])==1
        before=set()
        after=set()
        for p in permutations(m.OUT):
            bare["route"]="".join(p)
            m.check(bare)
            before.add(m.fingerprint(bare["places"]))
            y,refused,closed=independent(bare,prefix)
            assert not closed and refused==[k for k in rows[i-1]["refused"] if k<=len(prefix)]
            after.add(m.fingerprint(y["places"]))
        probes.append(dict(slot=i,mask=missing,initial_views=len(before),
                           views_after_actual_test=len(after)))
    return dict(routes_by_missing={k:sorted(v) for k,v in observed.items()},copies=probes)

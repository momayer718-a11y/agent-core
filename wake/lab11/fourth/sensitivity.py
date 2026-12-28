"""Post-hoc controls on the two observed paper placements. No extra participants."""
from itertools import permutations
from copy import deepcopy
from collections import Counter
from verify import independent, measure
import world as m


def one_paper(rows,starts,ends,results):
    results_one=[]
    for i,r in results.items():
        calls=rows[i-1]["calls"]
        failed=rows[i-1]["refused"]
        first=r["contrast"]
        assert r["mode"]=="material" and first and len(r["tests"])==1
        drops=[j for j,q in enumerate(calls[:first-1],1)
               if j not in failed and q[0]=="put" and q[1] in m.PAPER]
        assert len(drops)==2
        variants=[]
        for drop in drops:
            kept=[k for k in range(1,len(calls)+1) if k!=drop]
            ops=[calls[k-1] for k in kept]
            out,errors,done=independent(starts[i],ops)
            assert done and [kept[x-1] for x in errors]==failed and out["bins"]==ends[i]["bins"]
            # Hold the entire old display fixed, vary only the *current* route,
            # and count distinct next observations of the visitor's one-paper test.
            seen=Counter()
            for order in permutations(m.OUT):
                modified=deepcopy(starts[i])
                modified["route"]="".join(order)
                next_view,bad,_=independent(modified,ops[:r["first_view"]-1])
                assert [kept[x-1] for x in bad]==failed
                seen[m.fingerprint(next_view["places"])]+=1
            variants.append(dict(drop=drop,kind=calls[drop-1][1],K=measure(out)["K"],
                                 new_views=len(seen),routes_per_view=sorted(seen.values())))
        results_one.append(dict(slot=i,arm=r["arm"],removals=variants))
    return results_one

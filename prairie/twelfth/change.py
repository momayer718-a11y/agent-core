"""One-way exchange of provenance during a recurrent state. Phase is part of that state."""
from collections import Counter
from tables import table, read, launch
from runner import job

HEAD = ("n d h before after count old_clock max_head max_period phases same_loop "
        "new_loop stayed mixed pending max_same_time strict all_target some_target no_target")
KEY = "n word d cap h"
TRACE = ("kind arm pre period t phase backlog occupied belt left right gate x made near "
         "driven idle in_l in_r out_l out_r spill_l spill_r after")


def run(write=False):
    out=job("change")
    assert set(out)=={"C","M","P","R","G","E"}
    table("change",HEAD,out["G"],write)
    table("shapes",KEY+" follower independent strict_f strict_i",out["M"],write)
    table("leaders","kind "+KEY+" pre period side",out["E"],write)
    table("pairs","kind phase pre period side back",out["P"],write)
    table("curves",TRACE,out["R"],write)
    table("common","neither both unknown no_cart tape_f tape_i",out["C"],write)
    cross=Counter()
    sums=[Counter() for _ in range(4)]
    for row in out["G"]:
        a=dict(zip(HEAD.split(),map(int,row),strict=True))
        i=a["after"]
        cross[a["before"],i]+=a["count"]
        if i<2:
            assert a["phases"] == sum(a[k] for k in "same_loop new_loop stayed mixed pending".split())
            assert a["count"] == a["all_target"]+a["some_target"]+a["no_target"]
        for key,v in a.items():
            if key.startswith("max_"):
                sums[i][key]=max(sums[i][key],v)
            elif key in HEAD.split()[5:]:
                sums[i][key]+=v
    before=read("cart")
    assert [sum(int(r[k]) for r in before) for k in ("follower","independent","rest","unknown")] == [
        sum(cross[i,j] for j in range(4)) for i in range(4)]
    assert sum(cross.values())==1008798
    print("cross",cross)
    for i,r in enumerate(sums):
        print(i,dict(r))
        if i<2:
            rings=[q for q in out["M"] if int(q[7+i])>0]
            all_phases=[q for q in rings if q[0]==q[7+i]]
            assert sum(int(q[7+i]) for q in rings)==r["strict"]
            print("rings",i,len(rings),len(all_phases),len({tuple(q[:2]) for q in all_phases}))
    print(out["C"],out["E"])


if __name__=="__main__":
    launch(run)

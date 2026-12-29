"""The two-track discharge cart."""
from collections import Counter
from tables import launch, table
from runner import job

COLS = ("eligible ctrl_unknown unknown follower independent rest shifting touched "
        "one_f one_i turns_f turns_i reverse_f reverse_i clean_f clean_i "
        "single_f single_i once_f once_i single_nonnegative_f undisturbed "
        "max_pre max_period max_turns")
TRACE = ("kind n word d cap h pre period t phase backlog occupied belt left right gate "
         "x made near driven idle in_l in_r out_l out_r spill_l spill_r after")


def run(write=False):
    r = job("cart")
    assert set(r) == {"T","R","W"}
    table("cart","n d cap h "+COLS,r["T"],write)
    table("rounds","n word follower independent rest preblocked",r["W"],write)
    table("first",TRACE,r["R"],write)
    total = Counter()
    for v in r["T"]:
        q = dict(zip(COLS.split(), map(int,v[4:]),strict=True))
        assert q["eligible"] == sum(q[k] for k in ("unknown","follower","independent","rest"))
        for k,i in q.items():
            if k.startswith("max"):
                total[k]=max(total[k],i)
            else:
                total[k]+=i
    nums = [sum(int(t[i]) for t in r["W"]) for i in range(2,6)]
    assert nums[:3] == [total[k] for k in ("follower","independent","rest")]
    print("Warm-up only",nums[3],"unknown in main",total["unknown"],dict(total))
    for row in r["R"]:
        if row[8]=="0":
            print("first"," ".join(row[:8]))


if __name__=="__main__":
    launch(run)

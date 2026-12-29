"""Extend only unresolved trials. Preserve the first decision and all source tables."""
import csv
from collections import Counter
from drum import build, select, follow, POLICIES, LOGS, DETAIL, emit
from world import ROOT

LIMIT = 65536


def run():
    extra = []
    counts = Counter()
    with (ROOT/"trial.csv").open() as stream:
        for r in csv.DictReader(stream):
            seed,step,flag = (int(r[k]) for k in ("seed","step","unknown"))
            if step==0 or (step>0 and not flag):
                continue
            board,start = build(seed)
            index,state = select(board,start,LIMIT)
            counts["pre" if step<0 else "post"] += 1
            if state is None:
                counts["no_hit" if index[0]==0 else "pre_unknown"] += 1
                extra.append((seed,step,*index,-1,-1,-1,-1,-1,*([-1]*24)))
                continue
            metrics = [follow(board,state,rule,LIMIT)[0] for rule in POLICIES]
            live = sum(2**i for i,e in enumerate(metrics) if e[0]==1)
            ever = sum(2**i for i,e in enumerate(metrics) if e[1]==1)
            unknown = sum(2**i for i,e in enumerate(metrics) if e[0]==-1)
            cost = gain = -1
            if not unknown&3:
                a,b = (m[2]&~(1<<state[0]) for m in metrics[:2])
                cost,gain = (b&~a).bit_count(),(a&~b).bit_count()
            if step>0:
                assert step==index[0] and not (unknown&~flag)
                for name,val in (("live",live),("ever",ever)):
                    assert int(r[name])==val&~flag
            counts["hit"] += 1
            counts["new_hit"] += step<0
            counts["post_unknown"] += bool(unknown)
            counts["still_primary_unknown"] += bool(unknown and index[2] and index[3])
            counts["strict_gain"] += bool(index[2] and index[3] and live&3==1 and not unknown&3)
            extra.append((seed,step,*index,live,ever,unknown,cost,gain,*(x for m in metrics for x in m[3:])))
    assert len(extra)==566
    print(counts)
    emit("audit.csv","seed prior_step "+LOGS.split(" ",1)[1]+" "+DETAIL.split(" ",1)[1],extra)


if __name__=="__main__":
    run()

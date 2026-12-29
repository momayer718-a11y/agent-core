"""Check complete tray records by injecting only the archived load times into the equations."""
from pathlib import Path
from itertools import combinations, groupby
from collections import Counter, defaultdict
from math import prod
import csv
import sys


def audit(folder):
    def table(n):
        return list(csv.reader((folder / ("fan_"+n+".csv")).read_text().splitlines()))[1:]
    totals = Counter()
    changes = Counter()
    pairs = list(combinations(range(6), 2))
    all_rows = table("runs")
    roots = 0
    for (mask, a), it in groupby(all_rows, key=lambda r:(int(r[0]), int(r[1]))):
        roots += 1
        by = defaultdict(list)
        rows = list(it)
        assert [int(r[2]) for r in rows] == list(range(1,49))
        es = [p for i,p in enumerate(pairs) if (mask>>i)&1]
        def edge(i,j):
            return tuple(sorted((i,j))) in es
        def classify(i, label):
            if label in "x?":
                return "lost" if label == "x" else "wait"
            return "neighbor" if edge(i,int(label)) else "other"
        for _, _, j, external, loaded, before, after in rows:
            seq = tuple(sorted((int(t),int(dest)) for t,dest in zip(after.split(),loaded)
                               if dest.isdecimal()))
            by[seq].append((int(j), loaded, after))
            by[()].append((int(j), external, before))
            for b in range(6):
                u, v = classify(b, external[b]), classify(b, loaded[b])
                deg = sum(b in p for p in es)
                for tag in ["all"] + (["remote"] if b != a and not edge(a,b) else []):
                    changes[tag,u,v] += 1
                    for mode, kind in [("external",u), ("loaded",v)]:
                        totals[tag,mode,kind] += 1
                        if kind in ("neighbor","other"):
                            totals[tag,mode,"numerator"] += deg
        # At any load event the denominator is multiplied by the product of local masses.
        # The accumulated distance deficit is allowed to continue past every release.
        for seq, requests in by.items():
            events = defaultdict(Counter)
            for time, dest in seq:
                events[time][dest] += 1
            x, u = [0]*6, [int(i == a) for i in range(6)]
            q = 2
            first = {pair:[] for pair in pairs}
            for t in range(1,129):
                x = [i+j for i,j in zip(x,u)]
                for (i,j),times in first.items():
                    cap = min(48,(abs(x[i]-x[j])*16 - 1)//q)
                    if cap > len(times):
                        times.extend([t]*(cap-len(times)))
                v = [6*z for z in u]
                for i,j in es:
                    v[i] += u[j]-u[i]
                    v[j] += u[i]-u[j]
                q *= 6
                u, x = v, [6*s for s in x]
                if t in events:
                    d = events[t]
                    f = prod(r+1 for r in d.values())
                    u = [f*q - (q-u[i])*(f//(1+d[i])) for i in range(6)]
                    x = [f*s for s in x]
                    q *= f
            for j, codes, stamps in requests:
                for b, (char,time) in enumerate(zip(codes,stamps.split(),strict=True)):
                    last = []
                    for i in range(6):
                        if i != b:
                            hits = first[min(b,i),max(b,i)]
                            last.append((hits[j-1] if len(hits)>=j else 129,i))
                    (t,_),(s,k) = sorted(last)[-2:]
                    assert t%129 == int(time)
                    assert char == ("?" if t>128 else "x" if s==t else str(k))
    assert roots == 112*6
    assert dict(changes) == {tuple(r[:3]):int(r[-1]) for r in table("contrast")}
    for l, m, *z in table("modes"):
        assert [totals[l,m,k] for k in ["neighbor","other","lost","wait","numerator"]] == list(map(int,z))
    print("Reconstructed",len(all_rows),"whole installations, both kinds of power, all dispatch times.")


if __name__ == "__main__":
    audit(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parent)

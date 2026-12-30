"""Post hoc decomposition of identified first errors by request and minimal repair."""

from collections import Counter
import csv
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def records():
    lines = [("family","condition","rule","request","influence","correct","stopped","passed")]
    for layout,mode in product(("mixed","cross"),("direct","alternate","reverse")):
        totals = Counter()
        stopped = Counter()
        with (ROOT/("mix_"+layout+"_"+mode+"12.csv")).open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if row["at_T"][1] not in "1357":
                    continue
                j = int(row["T"])-1
                q = row["word"][j]
                k = row["rule"],q,row["influence"]
                totals[k] += 1
                for t in range(j):
                    if row["word"][t]!=q:
                        continue
                    x = int(row["physical"][t])
                    a,b = x//4,(x//2)%2
                    if mode=="direct":
                        bad = a!=int(q) or b!=int(q)
                    else:
                        left = int(row["swap"]) ^ (t%2) ^ int(mode=="reverse")
                        bad = (a,b)[left]!=int(q)
                    if bad:
                        stopped[k] += 1
                        break
        with (ROOT/"mix_alarm12.csv").open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if (row["family"],row["condition"],row["policy"],row["T_status"])!=(
                        layout,mode,"partial","saved_T"):
                    continue
                if sum(v for k,v in stopped.items() if k[0]==row["rule"])!=int(row["cases"]):
                    raise ValueError("different held request")
        for k,n in sorted(totals.items()):
            lines.append((layout,mode,*k,n,stopped[k],n-stopped[k]))
    return "".join(",".join(map(str,line))+"\n" for line in lines)


if __name__=="__main__":
    with (ROOT/"local_effects.csv").open("x",encoding="utf-8") as stream:
        stream.write(records())

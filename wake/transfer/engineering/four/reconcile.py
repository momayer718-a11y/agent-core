"""Compare both fixed-source filters to commonline on every distinct physical prefix."""

from collections import Counter
from pathlib import Path
import csv

from commonline import stable

ROOT = Path(__file__).resolve().parent


def possible(prefix, polarity):
    takes, releases = {}, {}
    for t,symbol in enumerate(prefix,1):
        x = int(symbol)
        if x%2 == polarity:
            takes["t"+str(t)] = t
        for source, level in (("A", x//4),("B", (x//2)%2)):
            if level == polarity:
                releases[source+str(t)] = [source,t]
    result = stable(takes,releases,{"A":[0,0],"B":[0,0]},{"A":len(prefix),"B":len(prefix)})
    return {s for s,row in result.items() if row is not None}


def label(options):
    return {"A":"3","B":"5"}[next(iter(options))] if len(options)==1 else "?" if options else "!"


def records():
    numbers = Counter()
    for kind in ("tank","tail"):
        seen = {}
        for mode in ("direct","shadow","sync"):
            with (ROOT/(kind+"_"+mode+"10.csv")).open(encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    physical = row["physical"]
                    for i in range(11):
                        prefix = physical[:i]
                        if prefix not in seen:
                            pos, neg = possible(prefix,1), possible(prefix,0)
                            seen[prefix] = label(pos)+label(neg)+label(pos & neg)
                        interpretation = seen[prefix]
                        if interpretation[0] != row["positive_path"][i]:
                            raise ValueError("positive mismatch")
                        if i==10 and interpretation!=row["last"][2:5]:
                            raise ValueError("final fixed mismatch")
                        if i+1==int(row["T"]) and interpretation!=row["at_T"][2:5]:
                            raise ValueError("pre-request fixed mismatch")
                        numbers[kind,"visits"] += 1
        numbers[kind,"distinct"] = len(seen)
    return "device,visits,distinct,engine_calls\n"+"".join(
        f"{k},{numbers[k,'visits']},{numbers[k,'distinct']},{2*numbers[k,'distinct']}\n"
        for k in ("tank","tail"))


if __name__=="__main__":
    body = records()
    (ROOT/"reconciled.csv").write_text(body,encoding="utf-8")
    print(body,end="")

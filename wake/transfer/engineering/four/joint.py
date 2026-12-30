"""Pair the same request, naming and gate. Track changes in the first error."""

from collections import Counter, defaultdict
from pathlib import Path
from itertools import product
from contextlib import ExitStack
import csv

ROOT = Path(__file__).resolve().parent
NAMES = ("tank","tail","mixed","cross")
MODES = ("direct","alternate","reverse")
RULES = ("A","B","and","or")
COMPARISONS = (("tank","mixed"),("tail","mixed"),("tank","cross"),("tail","cross"),("mixed","cross"))
COUNTS = ("runs","neither","only_old","only_new","earlier","later","same","old_only_hit",
          "new_only_hit","both_hit","no_hit","old_hit","new_hit")


def known(row):
    decision = row["at_T"][1]
    true = {"A":"35","B":"53","and":"11","or":"77"}[row["rule"]][int(row["swap"])]
    if decision not in (".","?",true):
        raise ValueError("unexpected honest decision")
    return decision==true


def records():
    pairs = defaultdict(Counter)
    best = {}
    for mode in MODES:
        with ExitStack() as stack:
            tables = []
            for f in NAMES:
                name = ("mix_" if f in ("mixed","cross") else "")+f+"_"+mode+"12.csv"
                tables.append(csv.DictReader(stack.enter_context((ROOT/name).open(encoding="utf-8"))))
            for batch in zip(*tables,strict=True):
                if len({(r["word"],r["rule"],r["swap"]) for r in batch})!=1:
                    raise ValueError("pair order")
                actual = dict(zip(NAMES,batch,strict=True))
                gate = batch[0]["rule"]
                for old,new in COMPARISONS:
                    c = pairs[mode,old,new,gate]
                    a,b = actual[old],actual[new]
                    t,u = int(a["T"]),int(b["T"])
                    x,y = known(a),known(b)
                    c["runs"] += 1
                    c["old_hit"] += x
                    c["new_hit"] += y
                    if not t or not u:
                        c["only_old" if t else "only_new" if u else "neither"] += 1
                    elif t!=u:
                        c["earlier" if u<t else "later"] += 1
                    else:
                        c["same"] += 1
                        c["both_hit" if x and y else "old_only_hit" if x else
                          "new_only_hit" if y else "no_hit"] += 1
                for layout in ("mixed","cross"):
                    row = actual[layout]
                    if row["swap"]=="0" and known(row):
                        key = layout,mode,gate
                        t = int(row["T"])
                        best[key] = min(best.get(key,(13,"")),(t,row["word"][:t]))
    with (ROOT/"reach.csv").open(encoding="utf-8") as stream:
        lengths = {(r["wiring"],r["condition"],r["rule"]):(int(r["length"]),r["shortest"])
                   for r in csv.DictReader(stream) if (r["p"],r["d"],r["w"])==("3","4","7")}
    for key in product(("mixed","cross"),MODES,RULES):
        n,word = lengths[key]
        if best.get(key)!=((n,word) if 0<n<=12 else None):
            raise ValueError("shortest path differs from enumerated requests",key)
    lines = [("condition","before","after","rule",*COUNTS)]
    for name,c in sorted(pairs.items()):
        if c["runs"]!=8192 or sum(c[k] for k in COUNTS[1:7])!=8192:
            raise ValueError("missing pair")
        if sum(c[k] for k in COUNTS[7:11])!=c["same"]:
            raise ValueError("same-error partition")
        lines.append((*name,*(c[k] for k in COUNTS)))
    return "".join(",".join(map(str,line))+"\n" for line in lines)


if __name__=="__main__":
    body = records()
    with (ROOT/"joint.csv").open("x",encoding="utf-8") as f:
        f.write(body)

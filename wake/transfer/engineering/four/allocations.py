"""Literal enumeration of allocations for a small integer grid and larger samples."""

from collections import Counter
from itertools import product
from pathlib import Path
from random import Random

from commonline import stable

SOURCES = ("x", "Y")
WINDOWS = ((0,0), (0,1), (1,1))
SEALS = (None,0,1,2,3)


def literal(takes, releases, source, window, seal):
    lo, hi = window
    order = sorted(takes, key=lambda k:(takes[k],k))
    options = []
    for name in order:
        valid = [key for key, (s,r) in releases.items() if s==source and lo <= r-takes[name] <= hi]
        if seal is None or seal-takes[name] < hi:
            valid.append(None)
        options.append(valid)
    best, witness = None, None
    for proposal in product(*options):
        items = [p for p in proposal if p is not None]
        if len(set(items)) != len(items):
            continue
        # Favor all available placeholders. Then minimize return times and names.
        cost = (len(items), tuple((releases[p][1],p) for p in items))
        if best is None or cost < best:
            best = cost
            witness = dict(zip(order,proposal,strict=True))
    return witness


def compare(counter, family, args, wanted):
    got = stable(*args)
    if got != wanted or list(got) != sorted(wanted):
        raise ValueError(args,wanted,got)
    for assignment in got.values():
        if assignment is None:
            key = "impossible"
        else:
            if list(assignment) != sorted(assignment):
                raise ValueError("unstable witness order")
            k = sum(v is None for v in assignment.values())
            key = "empty" if not assignment else "sealed" if k==0 else "all_open" if k==len(assignment) else "mixed"
        counter[family,key] += 1


def records():
    counts = Counter()
    values = (None, *product(SOURCES, range(4)))
    for t,u in product(range(3),repeat=2):
        takes = {"b":t,"A":u}
        for pattern in product(values,repeat=3):
            releases = {name:list(v) for name,v in zip(("r2","r10","R"),pattern,strict=True) if v is not None}
            # Independent per-source facts can be reused in every cross-source combination.
            answers = {(s,w,j):literal(takes,releases,s,w,j)
                       for s,w,j in product(SOURCES,WINDOWS,SEALS)}
            for wx,wy in product(WINDOWS,repeat=2):
                windows = {"x":list(wx),"Y":list(wy)}
                for a,b in product(SEALS,repeat=2):
                    through = {k:v for k,v in (("x",a),("Y",b)) if v is not None}
                    wanted = {"x":answers["x",wx,a], "Y":answers["Y",wy,b]}
                    compare(counts,"grid",(takes,releases,windows,through),wanted)
    if sum(counts.values())!=2952450:
        raise ValueError("incomplete enumeration")
    rng = Random(413)
    for _ in range(4096):
        names = list("sAZ9")[:rng.randrange(1,5)]
        takes = {"t"+str(i):rng.randrange(7) for i in range(rng.randrange(7))}
        releases = {"r"+str(i):[rng.choice(names),rng.randrange(10)] for i in range(rng.randrange(9))}
        windows = {s:sorted([rng.randrange(4),rng.randrange(4)]) for s in names}
        through = {s:rng.randrange(10) for s in names if rng.randrange(3)}
        args = takes,releases,windows,through
        expected = {s:literal(takes,releases,s,windows[s],through.get(s)) for s in names}
        compare(counts,"sample",args,expected)
        compare(counts,"reordered",tuple(dict(reversed(list(d.items()))) for d in args),expected)
    return "population,status,source_tests\n" + "".join(
        f"{p},{s},{v}\n" for (p,s),v in sorted(counts.items()))


if __name__ == "__main__":
    body = records()
    print(body,end="")
    Path("allocations.csv").write_text(body,encoding="utf-8")

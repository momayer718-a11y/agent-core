"""Independent transitions using multisets, with no calls to the host."""
from collections import Counter
from itertools import permutations
from random import Random
import json
import hashlib

POSITIONS = ("0","1","2","3","s1","s2","s3","A","B","C")
PAPER = set("pqrstuvwxy")


def make(seed):
    r = Random(seed)
    route, stock, material = [list(s) for s in ("ABC", "abcdefghijklmno", "pqrstuvwxy")]
    for part in route, stock, material:
        r.shuffle(part)
    p = {k: [] for k in POSITIONS}
    p["0"] = sorted(stock*2 + material*3)
    return dict(route="".join(route), places=p, bins=dict(A=[], B=[], C=[]), waste=[], removed="")


def independent(w, calls):
    piles = {k:Counter(v) for k,v in w["places"].items()}
    vault = {k:Counter(v) for k,v in w["bins"].items()}
    trash = Counter(w["waste"])
    failures = []
    closed = False
    for j, a in enumerate(calls, 1):
        assert not closed
        verb = a[0] if a else ""
        ok = False
        if verb in ("open", "end", "look") and len(a) == 1:
            ok = True
            closed = verb == "end"
        elif a == ["go"]:
            ok = True
            for idx, letter in enumerate(w["route"], 1):
                load = piles[str(idx)]
                for item, count in load.items():
                    (piles[letter] if set(item) <= PAPER else vault[letter])[item] += count
                load.clear()
        elif verb == "put" and len(a)==4:
            _, x, src, dst = a
            if src in piles and (dst=="bin" or dst in piles) and src!=dst and piles[src][x]:
                piles[src][x]-=1
                (trash if dst=="bin" else piles[dst])[x]+=1
                ok = True
        elif verb == "wrap" and len(a)==4 and a[1] in piles:
            target = piles[a[1]]
            needed = Counter(a[2:])
            if needed <= target:
                target.subtract(needed)
                target["".join(sorted("".join(a[2:])))]+=1
                ok = True
        elif verb == "split" and len(a)==3 and a[1] in piles:
            target = piles[a[1]]
            if target[a[2]] and len(a[2])>1:
                target[a[2]]-=1
                target.update(a[2])
                ok = True
        if not ok:
            failures.append(j)
        closed = closed or j==22
    result = dict(route=w["route"], removed=w["removed"], waste=sorted(trash.elements()),
                  places={k:sorted(v.elements()) for k,v in piles.items()},
                  bins={k:sorted(v.elements()) for k,v in vault.items()})
    return result, failures, closed


def measure(w):
    p = w["places"]
    sig = lambda k: sorted([x for x in p[k] if not set(x)-PAPER])
    outs = [sig(x) for x in "ABC"]
    n = len({tuple(v) for v in outs})
    sides = [sig(x) for x in ("s1","s2","s3")]
    unique = n==3 and all(sides) and sorted(outs)==sorted(sides)
    match = "".join("ABC"[outs.index(x)] for x in sides) if unique else None
    return {"K":{1:1,2:3,3:6}[n], "paired":match==w["route"], "inferred":match}

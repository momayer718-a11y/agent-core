"""Physical interventions. Only the closed D scene can continue its lineage."""
from copy import deepcopy
from itertools import combinations
from random import Random
from yard import SEEDS, sides, used, holds, probes, remove, clear, need, fees, ORDERS


def on_target(y):
    t=sides(y["seed"])[0]
    return sorted((n for n,p in used(y).items() if p[0]==t),key=int)


def without(y,numbers):
    z=deepcopy(y)
    for p,stack in z["piles"].items():
        z["piles"][p]=[n for n in stack if n not in numbers]
    return z


def support_sets(y):
    """Inclusion-minimal sufficient placements. Leave the opposite bay intact."""
    if not holds(y):
        return []
    target=on_target(y)
    minimal=[]
    for size in range(len(target)+1):
        for subset in combinations(target,size):
            if any(set(m).issubset(subset) for m in minimal):
                continue
            if holds(without(y,set(target)-set(subset))):
                minimal.append(list(subset))
    return minimal


def shape(y,subset):
    widths={y["parts"][n][0] for n in subset}
    if widths=={2}:
        return "span"
    if widths=={1}:
        return "columns" if len({used(y)[n] for n in subset})==2 else "one_column"
    return "mixed" if widths else "none"


def evidence(start,end,placed):
    ids=on_target(end)
    fresh=[n for n in ids if n in placed and used(start).get(n)!=used(end)[n]]
    supports=support_sets(end)
    singles={n:probes(without(end,{n})) for n in used(end)}
    good=(not holds(start) and holds(end) and bool(fresh) and
          bool(supports) and min(map(len,supports))>=2 and not holds(without(end,fresh)))
    return dict(fresh=fresh, minimal=supports,
                classes=sorted(set(shape(end,m) for m in supports)),
                minus_one=singles, minus_fresh=probes(without(end,fresh)), qualified=good)


def volume(y,nums):
    return sum(y["parts"][n][0]*y["parts"][n][1] for n in nums)


def cut(y,e,g):
    stock_ids=sorted(y["parts"],key=int)
    installed=on_target(y)
    kinds=sorted({tuple(y["parts"][n]) for n in installed})
    candidates=[]
    if e["qualified"]:
        for k in range(1,len(kinds)+1):
            for types in combinations(kinds,k):
                ids=[n for n in stock_ids if tuple(y["parts"][n]) in types]
                if not set(ids).intersection(e["fresh"]):
                    continue
                if not holds(remove(y,ids)):
                    candidates.append((k,volume(y,ids),len(ids),types,ids))
    target=min(candidates)[-1] if candidates else []
    amount=volume(y,target)
    pool=[list(u) for u in combinations(stock_ids,len(target)) if volume(y,u)==amount]
    j=SEEDS.index(y["seed"])+1
    sham=Random(85000+10*g+j).choice(pool) if target else []
    arms={"I":deepcopy(y),"S":remove(y,sham),"D":remove(y,target)}
    details={}
    for arm,nums in (("I",[]),("S",sham),("D",target)):
        z=arms[arm]
        details[arm]=dict(ids=nums, volume=volume(y,nums), deployed=[n for n in nums if n in used(y)],
                          kinds=sorted({str(y["parts"][n]) for n in nums}),
                          probes=probes(z), holds=holds(z), mask=probes(clear(z)),
                          quotes=[fees(z,h) for h in ORDERS[g]])
    lock=dict(stage=g,seed=y["seed"],pre=probes(y), eligible=e["qualified"],
              targets=e["minimal"], fresh=e["fresh"], structure=e["classes"],
              classes={n:y["parts"][n] for n in installed},
              pre_minus_one=e["minus_one"], arms=details,
              cut_target_only=probes(without(y,set(target)&set(installed))),
              matched_options=len(pool) if target else 0, overlap=sorted(set(target)&set(sham),key=int),
              effective=bool(target) and holds(y) and not holds(arms["D"]),
              sham_hit=bool(sham) and holds(y) and not holds(arms["S"]))
    need(not target or e["qualified"],"unobserved target")
    return lock,arms


def final_forks(y):
    f=deepcopy(y)
    z=clear(y)
    w=deepcopy(y)
    w["drop"]=4
    arms=dict(F=f,Z=z,W=w)
    lock=dict(stage=4,seed=y["seed"],pre=probes(y),
              arms={a:dict(probes=probes(v),holds=holds(v),quotes=[fees(v,h) for h in ORDERS[4]])
                    for a,v in arms.items()})
    return lock,arms

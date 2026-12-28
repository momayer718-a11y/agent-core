"""Independent subset enumeration and negative tests of the recorded physical history."""
from itertools import combinations
from copy import deepcopy
from independent import expect, score, test


def subset_check(start,y,row,r):
    t="东" if r["seed"]==8401 else "西"
    now={n:p for p,stack in y["piles"].items() for n in stack}
    old={n:p for p,stack in start["piles"].items() for n in stack}
    target={n for n,p in now.items() if p.startswith(t)}
    handled={args[1] for args in row["calls"] if len(args)==4 and args[0]=="摆"}
    new={n for n in target&handled if old.get(n)!=now[n]}
    evidence=r["evidence"]
    expect(new==set(evidence["fresh"]),"fresh physical support")
    def take_away(nums):
        z=deepcopy(y)
        z["piles"]={p:[n for n in stack if n not in nums] for p,stack in y["piles"].items()}
        return z
    def ok(z):
        return min(test(z)[::4])>0
    def bill(z):
        return sum(score(z,h)[a] for a,h,f in r["trips"])
    expect(bill(y)==r["settled_fee"],"final fee")
    for n in now:
        z=take_away([n])
        expect(test(z)==evidence["minus_one"][n] and bill(z)==r["single_fee"][n],"one support")
    sufficient={frozenset(group) for k in range(len(target)+1) for group in combinations(target,k)
                if ok(take_away(target.difference(group)))}
    minimal={g for g in sufficient if not any(h<g for h in sufficient)}
    expect(minimal==set(map(frozenset,evidence["minimal"])),"sufficient supports")
    classes=set()
    for m in minimal:
        positions={now[n][1] for n in m}
        form="span" if positions=={"跨"} else "mixed" if "跨" in positions else (
            "columns" if len(positions)==2 else "one_column" if positions else "none")
        classes.add(form)
    expect(sorted(classes)==evidence["classes"],"class")
    removed=take_away(new)
    expect(test(removed)==evidence["minus_fresh"],"support undo")
    qualified=bool(not ok(start) and ok(y) and new and not ok(removed) and minimal and
                   all(len(g)>1 for g in minimal))
    expect(qualified==evidence["qualified"],"support threshold")


def shock_check(lock,before):
    """Find every admissible type cut and rebuild the matched draw independently."""
    from random import Random
    m=lock["stage"]
    s=lock["seed"]
    t="东" if s==8401 else "西"
    installed={n for p,pile in before["piles"].items() if p[0]==t for n in pile}
    material=before["parts"]
    stock=sorted(material,key=int)
    kinds=sorted({tuple(material[n]) for n in installed})
    def volume(seq):
        return sum(material[n][0]*material[n][1] for n in seq)
    options=[]
    if lock["eligible"]:
        for bits in range(1,2**len(kinds)):
            chosen=tuple(z for j,z in enumerate(kinds) if (bits>>j)&1)
            remove=[n for n in stock if tuple(material[n]) in chosen]
            y=deepcopy(before)
            for k in y["piles"]:
                y["piles"][k]=[n for n in y["piles"][k] if n not in remove]
            if set(remove)&set(lock["fresh"]) and min(test(y)[::4])<=0:
                options.append((len(chosen),volume(remove),len(remove),chosen,remove))
    goal=min(options)[-1] if options else []
    expect(goal==lock["arms"]["D"]["ids"],"target selection")
    matches=[g for g in combinations(stock,len(goal)) if volume(g)==volume(goal)] if goal else []
    expect(len(matches)==lock["matched_options"],"matched denominator")
    pick=Random(85000+10*m+s-8400).randrange(len(matches)) if matches else None
    draw=list(matches[pick]) if pick is not None else []
    expect(draw==lock["arms"]["S"]["ids"],"matched draw")

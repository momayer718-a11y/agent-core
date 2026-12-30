"""Post hoc local inequalities and descriptive checks of the frozen records."""

from collections import Counter,defaultdict
from itertools import permutations,product
from pathlib import Path

from audit import HELD, TIME, grade, match, physical, read, source, unit_stats

ROOT = Path(__file__).resolve().parent


def csv(header,values):
    return "".join(",".join(map(str,r))+"\n" for r in (header,*values))


def edge_check():
    # Check inequalities for every one-round input/action allowed by the design.
    result = []
    for n in (2,3):
        for cost in (0,2):
            cases = delayed = passive = active_gain = saved = 0
            for rank in permutations("ABC"[:n]):
                for a in product((0,1),repeat=n):
                    old = physical(cost,rank,a,(0,)*n)
                    for h in product((0,1),repeat=n):
                        new = physical(cost,rank,a,h)
                        cases += 1
                        saved += sum(old)>sum(new)
                        if cost==0 and sum(old)>sum(new):
                            raise ValueError("jobs completed before immediate optimum")
                        if n==3 and not h[2]:
                            passive += 1
                            delayed += new[2]>old[2]
                            active_gain += sum(old[:2])>sum(new[:2])
                            if cost==0 and sum(old[:2])>sum(new[:2]):
                                raise ValueError("passive third could pay for active gain")
                        if n==2:
                            clash = (a[0]+h[0])==(a[1]+h[1])
                            for i,name in enumerate("AB"):
                                actual = new[i]-1-h[i]
                                match(actual,(cost+rank.index(name))*int(clash),"queue charge")
            result.append((n,cost,cases,saved,passive,delayed,active_gain))
    return csv(("parties","cost","cases","positive_net","C_passive","C_slower","AB_sum_saved"),result)


def conflict(tag,cost):
    # Stronger than grouping by local history alone. Supply earlier B and
    # priority to a hypothetical decision maker, but still hide the new C.
    groups = defaultdict(Counter)
    actual = {}
    for r in source(tag,"AC_"+str(cost)):
        x = read(r["local"])
        y = read(r["toggle"])
        wait = int(HELD[x[0][0]])
        key = r["a"],r["b"],r["order"]
        match(actual.setdefault(key,wait),wait,"same prior should give same action")
        chosen,other = unit_stats(x),unit_stats(y)
        if grade(chosen,other)[0]=="++":
            groups[key][1-wait] += 1
        elif grade(other,chosen)[0]=="++":
            groups[key][wait] += 1
        else:
            groups[key]["unresolved"] += 1
    unresolved = sum(c["unresolved"] for c in groups.values())
    count = sum(c[0]+c[1] for c in groups.values())
    unavoidable = sum(min(c[0],c[1]) for c in groups.values())
    mismatches = sum(c[1-actual[k]] for k,c in groups.items())
    if mismatches<unavoidable:
        raise ValueError("inconsistent lower bound")
    return (tag,cost,len(groups),count,unresolved,unavoidable,mismatches)


def footprint(tag,cost):
    # Among joint improvements for A,B with loss to C, distinguish C's
    # own verdict from the three-way label after C is forced to act now.
    totals = Counter()
    for x,y in zip(source(tag,"ABC_"+str(cost)),source(tag,"masks_"+str(cost)),strict=True):
        before = unit_stats(read(x["base"]))
        active = unit_stats(read(x["local"]))
        fixed = unit_stats(read(y["AB"]))
        ac = grade(before,active)[0]
        fc = grade(before,fixed)[0]
        totals["n"] += 1
        totals["c_harmed"] += ac[2]=="-"
        totals["fixed_c_harmed"] += fc[2]=="-"
        totals["ab"] += ac=="++-"
        if ac=="++-":
            totals["both"] += fc=="++-"
            totals["still_harmed"] += fc[2]=="-"
            totals["fixed_better"] += fc[2]=="+"
            totals["fixed_neutral"] += fc[2]=="="
        if fc=="++-":
            totals["total_up"] += fixed[2][0]>before[2][0]
            totals["worst_up"] += fixed[2][1]>before[2][1]
            totals["late_up"] += fixed[2][2]>before[2][2]
            totals["two_up"] += fixed[2][1]>before[2][1] and fixed[2][2]>before[2][2]
        if cost==0 and fc[:2]=="++":
            raise ValueError("zero setup active pair")
    return totals


def version_pairs(part,cost,route):
    left = source("one_"+part,route+"_"+str(cost))
    right = source("two_"+part,route+"_"+str(cost))
    c = Counter()
    for x,y in zip(left,right,strict=True):
        for k in ("order","a","b","c","base"):
            match(x[k],y[k],"pairing")
        first,second = (v["phases"][0] for v in (x,y))
        c[first=="J",second=="J"] += 1
        c["lost_harm"] += first=="H" and second!="H"
        c["new_harm"] += first!="H" and second=="H"
        for j,z in enumerate((x,y)):
            c[j,"phase_safe"] += z["phases"]=="J"*12
            c[j,"fragile"] += z["phases"][0]=="J" and "H" in z["phases"]
    return (part,cost,route,c[1,1],c[1,0],c[0,1],c[0,0],c["lost_harm"],c["new_harm"],
            c[0,"phase_safe"],c[1,"phase_safe"],c[0,"fragile"],c[1,"fragile"])


def records():
    conflicts = []
    footprints = []
    paired = []
    keys = ("n c_harmed fixed_c_harmed ab both still_harmed fixed_better fixed_neutral "
            "total_up worst_up late_up two_up").split()
    for part,cost in product(("dev","new"),(0,2)):
        for policy in ("one","two"):
            tag = policy+"_"+part
            conflicts.append(conflict(tag,cost))
            c = footprint(tag,cost)
            footprints.append((tag,cost,*(c[k] for k in keys)))
        for scene in ("AB","AC","ABC"):
            paired.append(version_pairs(part,cost,scene))
    return {
        "edges.csv":edge_check(),
        "lower.csv":csv(("panel","cost","groups","strict","unresolved","lower","actual"),conflicts),
        "footprint.csv":csv(("panel","cost",*keys),footprints),
        "versions.csv":csv(("sample","cost","route","both","one_only","two_only","neither",
                            "harm_removed","new_harm","safe_one","safe_two","fragile_one","fragile_two"),
                           paired)
    }

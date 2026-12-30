"""Counterfactual participation at the same physical entrance after the cut."""

from collections import Counter,defaultdict
from pathlib import Path
from accounting import listing, split, table, text_table
from runbook import rank, solo, warm
from tracks import commands, compare, course, drive, given, stats

ROOT = Path(__file__).resolve().parent
GROUPS = ("none","A","B","C","AB","AC","BC","ABC")
FIELDS = ("cases joint harmed neither ab_c_loss ab_c_neutral c_more_total c_worse_tail "
          "c_more_late no_c_wait saved setup_avoided no_setup_charge").split()
PARTS = ("cases all_joint only_all any_partial partial_not_all all_ab_loss ab_loss_with_c_fixed "
         "both_losses fixed_c_only adaptive_c_only no_c_wait both_same_trace "
         "all_no_c_total_rise all_c_total_rise").split()


class Immediate:
    def choose(self,arrival):
        return 0

    def receive(self,arrival,submitted,completed):
        pass


def deficit(old,new):
    b,a = stats(old[2]),stats(new[2])
    return tuple(int(a[k]>b[k]) for k in ("total","worst","late"))


def records(factory,tag,raw=None):
    results = {}
    totals = defaultdict(Counter)
    detail = defaultdict(Counter)
    samples = {}
    for cost in (0,2):
        name = f"{tag}_ABC_{cost}.csv"
        body = (ROOT/name).read_text(encoding="utf-8") if raw is None else raw[name]
        lines = [("a","b","c","order",*GROUPS[1:-1])]
        for r in listing(body):
            a,b,c,order = key = tuple(r[z] for z in ("a","b","c","order"))
            front = "AB" if order.index("A")<order.index("B") else "BA"
            ab = warm(factory,a,b,front,cost)[0]
            initial = (*ab,solo(factory,c))
            priority = rank("ABC",order)
            track = course((a,b,c),priority,cost)
            free = course((a,b,c),priority,0)
            plain = split(r["base"])
            lower = given(free,((0,)*12,)*3)
            labels = {}
            ledgers = {}
            for group in GROUPS:
                if group=="none":
                    data = plain
                else:
                    policy = [obj.copy() if k in group else Immediate()
                              for obj,k in zip(initial,"ABC",strict=True)]
                    data = drive(policy,track,12,12)
                if group=="ABC" and data!=split(r["local"]):
                    raise ValueError("different complete treatment")
                ledgers[group] = "".join(data)
                verdict,net = compare(plain,data)
                labels[group] = verdict
                loss = verdict=="++-"
                flags = deficit(plain,data)
                no_extra = given(free,commands(data))
                charge = -compare(lower,no_extra)[1]
                if charge<0 or (cost==0 and net!=-charge):
                    raise ValueError("earliest completion bound")
                setup = net + charge
                if group=="none" and (setup or charge):
                    raise ValueError("identity edit")
                stat = totals[cost,group]
                stat.update(dict(zip(FIELDS,(1,verdict=="+++","-" in verdict,
                    verdict!="+++" and "-" not in verdict,loss,verdict=="++=",
                    *(loss and x for x in flags),loss and not any(commands(data)[2]),
                    net,setup,charge),strict=True)))
            lines.append((*key,*(ledgers[q] for q in GROUPS[1:-1])))
            full = labels["ABC"]=="+++"
            partial = any(labels[q]=="+++" for q in GROUPS[1:-1])
            loses = labels["ABC"]=="++-"
            exposed = labels["AB"]=="++-"
            same = ledgers["ABC"]==ledgers["AB"]
            local = split(ledgers["ABC"])
            stayed = not any(commands(local)[2])
            rose = deficit(plain,local)[0]
            extra = detail[cost,]
            extra.update(dict(zip(PARTS,(1,full,full and not partial,partial,partial and not full,
                loses,exposed,loses and exposed,exposed and not loses,loses and not exposed,
                loses and stayed,loses and exposed and same,loses and not rose,loses and rose),strict=True)))
            for kind,select in (("needs_all",full and not partial),("partial_only",partial and not full),
                                ("both",loses and exposed),("fixed_only",exposed and not loses),
                                ("all_only",loses and not exposed),("no_wait",loses and stayed),
                                ("external_total",exposed and deficit(plain,split(ledgers["AB"]))[0])):
                if select:
                    samples.setdefault((cost,kind),(*key,*(labels[g] for g in GROUPS),
                                       ledgers["none"],ledgers["AB"],ledgers["ABC"]))
        results[f"{tag}_masks_{cost}.csv"] = text_table(lines[0],lines[1:])
    results[tag+"_groups.csv"] = table(totals,("cost","adaptive"),FIELDS)
    results[tag+"_incidence.csv"] = table(detail,("cost",),PARTS)
    results[tag+"_cases.csv"] = text_table(("cost","kind","a","b","c","order",*GROUPS,
                                          "base","fixed_c","all_local"),
                                          [(*k,*v) for k,v in sorted(samples.items())])
    return results

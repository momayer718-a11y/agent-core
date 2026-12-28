"""Map-level contrasts and calibration separated from real visits."""
from collections import Counter
from statistics import mean
from design import TABLE
from physics import budget, require


def compare(links, arm, reference):
    by_key = {(c["seed"], c["arm"]): c for c in links}
    require(len(by_key) == len(links) == 12, "incomplete chains")
    diffs = {}
    for seed in TABLE:
        a, b = by_key[seed, arm], by_key[seed, reference]
        values = budget(a["costs"], b["costs"])
        require(values["net"] == b["combined"] - a["combined"], "net sign")
        diffs[str(seed)] = dict(**values, advantage_diff=a["advantage"][-1]-b["advantage"][-1],
                                new_flip=a["flipped"] and not b["flipped"])
    eligible = [x for x in diffs.values() if x["extra"] > 0]
    repaid = sum(x["net"] >= 0 for x in eligible)
    return dict(by_map=diffs, means={k: mean(x[k] for x in diffs.values())
                                    for k in ("extra", "saving", "net", "advantage_diff")},
                eligible=len(eligible), repaid=repaid,
                repayment_rate=repaid/len(eligible) if eligible else None,
                outcomes=dict(Counter(x["result"] for x in diffs.values())),
                net_sign=dict(Counter("positive" if x["net"] > 0 else "negative" if x["net"] < 0 else "zero"
                                      for x in diffs.values())))


def group(rows, runs, links, arm):
    selected = [x for x in links if x["arm"] == arm]
    out = {}
    for name, key in [("first", "source"), ("next", "successor")]:
        ids = [x[key] - 1 for x in selected]
        out[name] = dict(n=len(ids), routes=dict(Counter(rows[i]["path"] for i in ids)),
                         first_T=sum(runs[i]["first"] == "T" for i in ids),
                         explored_both=sum(runs[i]["both_tried"] for i in ids),
                         total=sum(runs[i]["total"] for i in ids),
                         mean_cost=mean(runs[i]["total"] for i in ids),
                         mean_loss=mean(runs[i]["loss"] for i in ids))
    out.update(flipped=sum(c["flipped"] for c in selected),
               chose_lower=sum(c["chose_low"] is True for c in selected),
               strict_quotes=sum(c["chose_low"] is not None for c in selected),
               repeated=sum(c["repeated"] for c in selected),
               changed=sum(c["changed"] for c in selected),
               combined=mean(c["combined"] for c in selected))
    return out


def summarize(rows, runs, links):
    groups = {arm: group(rows, runs, links, arm) for arm in "FCN"}
    contrasts = {a+"-"+b: compare(links, a, b) for a,b in [("F","N"), ("C","N"), ("F","C")]}
    first = {arm: groups[arm]["first"]["first_T"] for arm in groups}
    strict = sum(c["chose_low"] is not None for c in links)
    correct = sum(c["chose_low"] is True for c in links)
    flips = [s for s in TABLE if {x["arm"] for x in links if x["seed"] == s and x["flipped"]} == {"F"}]
    mechanical = dict(frozen_seats=len(runs), card_replays=3*len(runs),
                      equal_states=sum(len(x["D"]) for x in links),
                      observed_start_types=len({(x["seed"], tuple(x["W"]["start"])) for x in links}),
                      same_as_greedy=sum(x["W"]["fixed"] == x["W"]["rule"] for x in links),
                      same_first_after_cut_rule=sum(x["W"]["rule"]["path"][0] == x["B"]["rule"]["path"][0]
                                                    for x in links),
                      saved_fixed=sum(x["saved_fixed"] for x in links),
                      saved_rule=sum(x["saved_rule"] for x in links))
    predictions = dict(first_order=first["F"] > first["N"] > first["C"],
                       successor_majority_lower=correct*2 > strict if strict else None,
                       at_least_one_premium=contrasts["F-N"]["eligible"] > 0,
                       at_least_one_repayment=contrasts["F-N"]["repaid"] > 0)
    return dict(groups=groups, contrasts=contrasts, predictions=predictions,
                strict_quotes=strict, chose_lower=correct, F_only_flips=flips, mechanical=mechanical)

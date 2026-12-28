"""Enumerate feasibility before observation. No synthetic choices count as participants."""
from collections import Counter
from itertools import product
from pathlib import Path
import json
from design import TABLE, layout, schedule, first_view, next_view, note
from physics import PATHS, budget, margin, require, walk, greedy


def dynamic(start, route):
    rem = [x - 4 for x in start]
    total = 0
    for a in route:
        i = "TO".index(a)
        total += rem[i] + 4
        rem[i] = max(0, rem[i] - (3 if i == 0 else 1))
    return total, [x + 4 for x in rem]


def validate():
    seats = schedule()
    require(len(seats) == 24, "schedule size")
    for g in (1, 2):
        group = [x for x in seats.values() if x["generation"] == g]
        require(sorted((x["seed"], x["arm"]) for x in group) == sorted(product(TABLE, "FCN")), "allocation")
        for item in group:
            if g == 2:
                original = seats[item["source"]]
                require(original["generation"] == 1 and all(item[k] == original[k] for k in ["seed", "arm"]), "source")
            else:
                require(item["source"] is None, "unexpected parent")
    features = [(s["sides"][0], s["sides"] == s["order"], s["entry"][0]) for s in map(layout, TABLE)]
    for i, j in [(0, 1), (0, 2), (1, 2)]:
        require(len({(f[i], f[j]) for f in features}) == 4, "balance")
    report = {}
    for seed in TABLE:
        spec = layout(seed)
        start = spec["initial"]
        sides = spec["sides"]
        require(margin(start) < 0 and min(start) > 4, "initial truth")
        for arm in "FCN":
            card = note(sides, arm)
            view = first_view(spec, arm)
            require(len(card) == 8 and card in view and "当前全耗" not in view, "card")
            require(view.splitlines()[-2][0] == spec["order"][0], "order")
            if arm == "N":
                require(card == "东路开放西路开放", "neutral")
            else:
                claims = [sides[i] + "路耗低" in card for i in (0, 1)]
                require(claims == [arm == "F", arm == "C"], "direction")
        info = {}
        pairs = []
        for p in PATHS:
            first = walk(start, p)
            end = first["states"][-1]
            require(min(end) > 4, "floor at handoff")
            view = next_view(spec, end)
            require("便笺" not in view and "入口" not in view and "当前全耗" in view, "handoff")
            require((first["total"], end) == dynamic(start, p), "physical start")
            after = greedy(end, sides)
            info[p] = dict(first=first["total"], end=end, advantage=margin(end),
                           greedy=after["path"], later=after["total"])
            for q in PATHS:
                second = walk(end, q)
                total = first["total"] + second["total"]
                require((total, second["states"][-1]) == dynamic(start, p + q), "six trips")
                pairs.append((first["total"], second["total"]))
        def summary(a, b):
            return dict(Counter(budget(x, n)["result"] for x in a for n in b))
        fixed = [(d["first"], d["later"]) for d in info.values()]
        require(any(d["advantage"] > 0 for d in info.values()) and
                any(d["advantage"] < 0 for d in info.values()), "flip reachability")
        report[str(seed)] = dict(initial=start, by_path=info,
                                 strict=sum(d["advantage"] > 0 for d in info.values()),
                                 ties=sum(d["advantage"] == 0 for d in info.values()),
                                 all_continuations=summary(pairs, pairs),
                                 greedy_pairs=summary(fixed, fixed),
                                 greedy_against_OOO=summary(fixed, fixed[-1:]),
                                 TTT_vs_OOO=budget(fixed[0], fixed[-1]))
    return report


if __name__ == "__main__":
    result = validate()
    require(result == json.loads(Path(__file__).with_suffix(".json").read_text()), "calibration mismatch")
    for seed, data in result.items():
        print(seed, data["strict"], data["greedy_pairs"], data["TTT_vs_OOO"])

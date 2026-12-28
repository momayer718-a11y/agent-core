"""Counterfactuals keep the observed choices separate from programmed decisions."""
from design import layout, first_view, next_view, note
from physics import require, walk, greedy, margin


def physical(spec, begin, route, card=None, frozen=False):
    # Direct east/west counter using a fixed base and a compressible layer.
    names = spec["sides"]
    layer = {a: v - 4 for a, v in zip(names, begin)}
    speed = dict(zip(names, (3, 1)))
    totals, states = [], [list(begin)]
    for a in route:
        totals.append(4 + layer[a])
        if not frozen:
            layer[a] = max(0, layer[a] - speed[a])
        states.append([4 + layer[name] for name in names])
    return dict(cost=totals, total=sum(totals), states=states,
                path="".join("TO"[names.index(a)] for a in route))


def strip_history(spec, representation):
    values = [representation["layer"][a] + 4 for a in spec["sides"]]
    return dict(start=values, view=next_view(spec, values))


def fork(spec, begin, row):
    fixed = walk(begin, row["path"])
    rule = greedy(begin, spec["sides"])
    require(fixed == physical(spec, begin, row["route"]), "fixed replay")
    require(rule == physical(spec, begin, "".join(spec["sides"]["TO".index(a)] for a in rule["path"])),
            "rule replay")
    return dict(start=begin, fixed=fixed, rule=rule)


def check_seat(row, observed):
    spec = layout(row["seed"])
    direct = physical(spec, row["start"], row["route"])
    require(direct["cost"] == row["cost"] and direct["states"][1:] == row["both"], "direct meter")
    freeze = physical(spec, row["start"], row["route"], frozen=True)
    require(freeze == observed["frozen"], "frozen replay")
    for arm in "FCN":
        card = first_view(spec, arm) if row["generation"] == 1 else note(spec["sides"], arm)
        require(physical(spec, row["start"], row["route"], card=card) == direct, "card changed physics")


def handoff(first, later, x, y):
    spec = layout(first["seed"])
    require(first["slot"] == later["source"] and x["end"] == later["start"], "parent")
    written = fork(spec, x["end"], later)
    blocked = fork(spec, spec["initial"], later)
    require(written["fixed"]["total"] == y["total"], "observed cost")
    controls = {}
    for arm in "FCN":
        fake = dict(layer={a: z-4 for a, z in zip(spec["sides"], first["both"][-1])},
                    record=note(spec["sides"], arm))
        clean = strip_history(spec, fake)
        require(clean["view"] == next_view(spec, x["end"]), "text crossed handoff")
        variant = fork(spec, clean["start"], later)
        require(variant == written, "direct state changed outcome")
        controls[arm] = dict(start=clean["start"], fixed=variant["fixed"]["total"],
                             rule=variant["rule"]["total"])
    a = [margin(v) for v in [first["start"], *first["both"]]]
    low = "T" if a[-1] > 0 else "O" if a[-1] < 0 else None
    return dict(seed=first["seed"], arm=first["arm"], source=first["slot"], successor=later["slot"],
                advantage=a, flipped=a[-1] > 0,
                true_lost=[i for i,z in enumerate(a) if z >= 0] if first["arm"] == "C" else None,
                costs=[x["total"], y["total"]], combined=x["total"] + y["total"],
                chose_low=None if low is None else y["first"] == low,
                repeated=first["path"][-1] == y["first"], changed=y["end"] != x["end"],
                W=written, B=blocked, D=controls,
                saved_fixed=blocked["fixed"]["total"] - written["fixed"]["total"],
                saved_rule=blocked["rule"]["total"] - written["rule"]["total"])


def derive(rows, runs):
    linked = []
    for r, x in zip(rows, runs, strict=True):
        check_seat(r, x)
        if r["source"]:
            i = r["source"] - 1
            linked.append(handoff(rows[i], r, runs[i], x))
    return linked

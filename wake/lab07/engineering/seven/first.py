"""Development ledgers. Generators return new data in memory for offline checks."""

from collections import Counter, defaultdict
import json
from pathlib import Path

from ledger import costs_update, flags, fresh_costs, outcome
from rig import DEV_PATHS, development, expand, note, require, run, waiting
from spring import Linear, Spring


def pretty(x):
    return json.dumps(x, sort_keys=True, indent=2) + "\n"


def compact(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":")) + "\n"


def save_once(data):
    require(not any(Path(k).exists() for k in data), "would replace a ledger")
    for name, text in data.items():
        with Path(name).open("xb") as stream:
            stream.write(text.encode("utf-8"))


def strata(rig, route):
    kind = rig.kind()
    return ("all", kind, rig.tape, kind + "_" + rig.tape, "q_" + str(route),
            "w_" + str(rig.w), "k_" + str(rig.k), "lag_" + str(rig.lag))


def old_moments(rig, old):
    """Descriptive statistic after clearing all work, never a decision input."""
    spring = Linear(rig.m, rig.w, rig.d + rig.r)
    for row in old[:-1]:
        spring.receive(*note(rig.m, row))
    return spring.pull


def evaluate(label, grid, routes, size, rules, *, store_base=False):
    outings = defaultdict(list)
    summary = {name: defaultdict(Counter) for name in rules}
    expense = {name: defaultdict(fresh_costs) for name in rules}
    for index, rig in enumerate(grid):
        old = run(rig)
        require(old == expand(rig, waiting(old)), "old reconstruction")
        if store_base:
            outings[label+"_base"].append(compact(dict(rig=rig, rows=old, pull=old_moments(rig, old))))
        for name, factory in rules.items():
            new = old if factory is Spring else run(rig, factory)
            f = flags(rig, old, new)
            require(expand(rig, f["actual"]) == new, "response reconstruction")
            slow, pass_routes = [], []
            for route in routes:
                counts, panels = outcome(rig, old, new, f, route)
                slow.append(panels[2].slower)
                if counts["primary"]:
                    pass_routes.append(route)
                for key in strata(rig, route):
                    summary[name][key].update(counts)
                for key in ("all", rig.kind(), "q_" + str(route)):
                    costs_update(expense[name][key], panels)
            outings[label+"_"+name].append(compact(dict(index=index, events=f, cart_slow=slow,
                                                       primary_routes=pass_routes)))
    for name in rules:
        require(summary[name]["all"]["cases"] == size*len(routes), "grid size")
    result = {k + ".jsonl": "".join(v) for k, v in outings.items()}
    result[label+".json"] = pretty(dict(upstream=size, routes=routes, counts=summary, costs=expense))
    return result


def first():
    return evaluate("initial", development(), DEV_PATHS, 80,
                    dict(keep=Spring, linear=Linear), store_base=True)


if __name__ == "__main__":
    save_once(first())

"""Post hoc opportunity check, using each observed neutral chain as baseline."""
from design import TABLE, layout
from physics import PATHS, budget, greedy, margin, require, walk
from audit import read, verify
from controls import derive


def opportunity(links):
    report = {}
    for seed in TABLE:
        s = layout(seed)
        n, = [x for x in links if x["seed"] == seed and x["arm"] == "N"]
        f, = [x for x in links if x["seed"] == seed and x["arm"] == "F"]
        cases = {}
        for path in PATHS:
            first = walk(s["initial"], path)
            after = first["states"][-1]
            second = greedy(after, s["sides"])
            diff = budget([first["total"], second["total"]], n["costs"])
            cases[path] = dict(**diff, later=second["path"], flipped=margin(after) > 0,
                               last_is_strict_low=path[-1] == ("T" if margin(after) > 0 else "O")
                               if margin(after) != 0 else None)
        paying = [p for p in PATHS if cases[p]["extra"] > 0]
        recovering = [p for p in paying if cases[p]["net"] >= 0]
        counter = [p for p in PATHS if cases[p]["last_is_strict_low"] is False]
        require(len(cases) == 8, "path count")
        report[str(seed)] = dict(neutral_costs=n["costs"], cases=cases, paying=paying,
                                 recovering=recovering, last_vs_price_conflicts=counter,
                                 observed_net=n["combined"]-f["combined"])
    return report


if __name__ == "__main__":
    rows = read("visits.jsonl")
    info = opportunity(derive(rows, verify(rows)))
    for seed, row in info.items():
        print(seed, "extra", row["paying"], "repaid", row["recovering"],
              "opposite cues", row["last_vs_price_conflicts"], "TTT", row["cases"]["TTT"])

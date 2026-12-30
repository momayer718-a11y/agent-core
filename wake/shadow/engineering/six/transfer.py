"""Replay a fixed pair of policies and the registered single-receipt edits."""

from itertools import product
import sys

from csvfix import output
from learning import History
from line import Case, cases, run, heat_cost
from local import Keep, Timing
from measures import evaluate, pretty, aggregate


def examples():
    result = []
    for u, h, b in product((0, 1), range(3), range(2)):
        case = Case(13, u, h, b, 0, "010000")
        a, other = run(case, Keep).rows
        effects = {}
        # Clearing the last pair ensures these continuations require no backlog.
        for w in (0, 3):
            charge = heat_cost((w, b), 0, h)
            effects[str(w)] = [w+charge[0], charge[1]]
        result.append(dict(calendar=case, focal=a, other=other, normal=effects))
    return result


def held():
    calendars = ["".join(seq) for seq in product("01", repeat=6)]
    data, stats = {}, {}
    with output():
        for p in (13, 19):
            log, counts = evaluate(cases([p], range(2), range(3), calendars),
                                   [("A", Timing), ("B", History)])
            data[f"held{p}.csv"] = log
            stats.update(counts)
        data["totals.csv"] = aggregate(stats)
    data["twins.json"] = pretty(examples())
    return data


if __name__ == "__main__":
    sys.stdout.write(held()["totals.csv"])

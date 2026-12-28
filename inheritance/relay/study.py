"""Independent replay of the first three generations and interventions."""

import json
from collections import Counter
from dataclasses import asdict

from . import adapter, independent, successor, worlds
from .evidence import Goal
from .run import absent, local_answers, powerset, run


def methods(w, controls=False):
    outcomes = {
        "answers": run(w, local_answers),
        "independent": run(w, independent.tour, direct=True),
        "optional": run(w, successor.tour),
        "fallback": run(w, successor.tour, middle=None),
        "required": run(w, adapter.tour),
    }
    if controls:
        outcomes.update(
            {
                "no_parent": run(w, adapter.tour, middle=absent),
                "no_ancestor": run(w, adapter.tour, ancestor=absent),
                "other_ancestor": run(w, adapter.tour, ancestor=powerset),
            }
        )
    return outcomes


def series(scenes, *, solo=False, controls=False):
    totals = {}
    contrast = Counter()
    count = 0
    for scene in scenes:
        truth = worlds.truth(scene)
        data = {"single": run(scene, None)} if solo else methods(scene, controls)
        count += 1
        for name, x in data.items():
            if x.verdict == "proved" and x.answer != truth:
                raise AssertionError(("bad proof", scene, name, x, truth))
            counters = totals.setdefault(name, Counter())
            counters.update(
                {
                    "exact": int(x.answer == truth),
                    "proved": int(x.verdict == "proved"),
                    "missing": int(x.verdict == "missing"),
                    "groups": x.groups,
                    "batches": x.calls,
                    "used_parent": int(x.fixes > 0),
                    "used_ancestor": int(x.discoveries > 0),
                }
            )
        if not solo:
            for key, base in [("optional", "fallback"), ("required", "independent")]:
                a, b = data[key], data[base]
                contrast[key + "_fewer"] += int(a.groups < b.groups)
                contrast[key + "_more"] += int(a.groups > b.groups)
                contrast[key + "_equal"] += int(a.groups == b.groups)
    return {"cases": count, "results": totals, "pairwise_groups": contrast}


def invalid_premise():
    g = Goal(tuple("ABC"), (2, 3, 3), 0, ("East",), 1)
    # A and B fail alone, but they rescue one another when C is absent.
    w = worlds.World(g, ((1, 2),), (("East", 3),))
    return {
        "declared_monotone": asdict(run(w, successor.tour)),
        "premise_withheld": run(w, successor.tour, monotone=False).verdict,
        "true_cancellations": worlds.truth(w),
    }


def study():
    sample = worlds.example()
    return {
        "counterexample": {k: asdict(v) for k, v in methods(sample, True).items()},
        "truth": worlds.truth(sample),
        "single": series(worlds.small(n=4, venues=1), solo=True),
        "exhaustive": series(worlds.small()),
        "typical": series(worlds.corpus(), controls=True),
        "shift": series(worlds.corpus(19128, 48, True), controls=True),
        "empty": series([worlds.World(Goal((), (), 0, ("E", "W"), 1), ((), ()))]),
        "invalid_premise": invalid_premise(),
    }


if __name__ == "__main__":
    print(json.dumps(study(), sort_keys=True, indent=2))

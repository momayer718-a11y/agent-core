"""Compare frozen methods; the default skips the deliberately slow critic sweep."""

import argparse
import json
from collections import Counter
from itertools import groupby

from . import baseline
from .challenge import gap_only
from .fresh import heldout
from .learn import fit, follow, summary
from .lookahead import Rule
from .methods import dune, loom, oak, rain
from .theatre import World, suite
from .trial import trial

METHODS = {
    "pairs": baseline.pairs,
    "sequential": baseline.sequential,
    "oak": oak.solve,
    "rain": rain.solve,
    "dune": dune.solve,
    "loom": loom.solve,
}


def summarize(rows):
    states = Counter(r["status"] for r in rows)
    values = {
        key: sum(r[key] for r in rows)
        for key in ("asked", "unique", "rounds", "entries", "minimum")
    }
    values.update(
        cases=len(rows),
        exact=sum(r["exact"] for r in rows),
        states=dict(states),
        missing=sum(max(r["missing"], 0) for r in rows),
        false=sum(max(r["extra"], 0) for r in rows),
        no_answer=sum(r["missing"] < 0 for r in rows),
    )
    if rows and "replay" in rows[0]:
        values["effort"] = summary(rows)
    return values


def score(cases, rule):
    table = {name: [trial(w, f) for w in cases] for name, f in METHODS.items()}
    for label, r in (
        ("compiled", rule),
        ("always", Rule(())),
        ("size_only", Rule(("same",))),
    ):
        table[label] = [follow(w, r) for w in cases]

    def view(row):
        return [row["asked"], row["rounds"], row["status"] == "verified"]

    return {
        "total": {m: summarize(rows) for m, rows in table.items()},
        "profiles": {
            m: {
                k: [
                    sum(v[0] for v in group),
                    sum(v[1] for v in group),
                    sum(v[2] for v in group),
                    len(group),
                ]
                for k, group in (
                    (name, [view(r) for r in gen])
                    for name, gen in groupby(
                        rows, key=lambda r: r["case"].split("/")[1]
                    )
                )
            }
            for m, rows in table.items()
        },
        "overhead": {
            name: sum(
                r["asked"] > o["asked"] for r, o in zip(rows, table["oak"], strict=True)
            )
            for name, rows in table.items()
        },
    }


def counterexample():
    w = World("one-fault", tuple(str(i) for i in range(14)), (1,))
    methods = {
        "gap_only": gap_only,
        "oak": oak.solve,
        "sequential": baseline.sequential,
    }
    return {k: trial(w, f) for k, f in methods.items()}


def run():
    rule, evidence = fit()
    return {
        "rule": rule.conditions,
        "development": evidence,
        "only_a_critic": counterexample(),
        **{
            phase: score(list(gen), rule)
            for phase, gen in (
                ("test", suite("test")),
                ("shift", suite("shift")),
                ("fresh", heldout()),
            )
        },
    }


def sweep():
    return {
        phase: summarize([trial(w, gap_only) for w in cases])
        for phase, cases in (
            ("dev", suite("dev")),
            ("test", suite("test")),
            ("shift", suite("shift")),
            ("fresh", heldout()),
        )
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--gap-sweep", action="store_true")
    print(
        json.dumps(
            sweep() if p.parse_args().gap_sweep else run(), sort_keys=True, indent=2
        )
    )

"""Replay all submissions and summarize unknowns and regressions by policy family."""

import json
from collections import Counter
from tempfile import TemporaryDirectory

from . import chalk, chalk_v2, mirror, silk, silk_v2
from .newdesk import RULES, adjudicate, corpus, family
from .study import run_case


def run():
    actors = {
        "chalk": chalk,
        "silk": silk,
        "chalk2": chalk_v2,
        "silk2": silk_v2,
        "mirror": mirror,
    }
    history, known, new = corpus()
    by_family = {}
    details = {}
    with TemporaryDirectory() as folder:
        for i, rule in enumerate(RULES):
            name = f"trial-{i}"
            outcome = run_case(
                folder,
                name,
                rule,
                True,
                history,
                known,
                new,
                actors,
                judge=adjudicate,
                compare=(("chalk", "chalk2"), ("silk", "silk2")),
            )
            details[name] = {"rule": rule, "family": family(rule), "outcome": outcome}
            report = by_family.setdefault(
                family(rule), {"rules": 0, "fresh": {}, "regression": {}}
            )
            report["rules"] += 1
            for key in actors:
                if (
                    outcome[key]["questions"] > 16
                    or outcome[key]["test_ticket_overlap"]
                ):
                    raise AssertionError("consultation breach")
            for k, view in (("fresh", "new"), ("regression", "held")):
                for key in (*actors, "consensus"):
                    report[k].setdefault(key, Counter()).update(outcome[key][view])
    return {
        "counts": [len(history), len(known), len(new)],
        "by_family": by_family,
        "runs": details,
    }


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, sort_keys=True, indent=2))

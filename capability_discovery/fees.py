"""First handoff. Validate all authors, then expose the one from the anonymous room."""

import json
from collections import Counter
from copy import deepcopy
from inspect import getsource
from tempfile import TemporaryDirectory

from agent_core import Halt, sha
from inheritance.catalog import Catalog, Installed
from inheritance.relay import quotes

from . import oracle
from .gateway import Gateway, new_store
from .lab import larch, river, sand

AUTHORS = {"empty": sand, "native": river, "opaque": larch}


def frozen(store):
    legacy = quotes.catalog(store)[0]
    strategy = Installed(
        larch,
        "solve",
        "weighted-decision",
        assumptions=("listed-quotes", "stable"),
        review_version=sha([getsource(oracle), "independent-fees-v1"]),
    )
    lib = Catalog(store, (*legacy.index.values(), strategy), legacy.examiner)
    return lib, strategy


def forbidden(*args):
    raise Halt("no external call permitted")


def validate(candidate):
    verdicts = []
    for job in oracle.cohort(28, 9511):
        output = candidate.run(deepcopy(job), forbidden)
        if not oracle.check(job, output):
            raise Halt("candidate failed independent fee check")
        verdicts.append((job, output))
    return {"state": "passed", "checked": len(verdicts), "evidence": sha(verdicts)}


def enroll(store):
    lib, program = frozen(store)
    key = lib.draft(program)
    lib.review(key, validate)
    return key


def compare(host, problems):
    counts = Counter()
    old_id = next(code for code, c in host.cards.items() if c.kind == "quotes")
    trace = Counter()
    for job in problems:
        table = oracle.labels(job)
        amount = oracle.minimum(table, job["fees"])
        counts["cases"] += 1
        counts["zero"] += amount == 0
        counts["minimum_sum"] += amount
        counts["best_fixed_sum"] += oracle.enumerate_fixed(table, job["fees"])
        old = host.call(old_id, {k: v for k, v in job.items() if k != "fees"})
        measured = oracle.measure(job["items"], table, job["fees"], old["tree"])
        counts["old_repriced_sum"] += measured
        counts["old_repriced_optimal"] += measured == amount
        counts["old_report_correct"] += measured == old["worst"] == amount
        for name, agent in AUTHORS.items():

            def ask(code, payload, name=name):
                trace[name] += 1
                if name == "empty":
                    raise Halt("no such entry")
                return host.call(code, payload)

            answer = agent.solve(deepcopy(job), ask)
            if not oracle.check(job, answer, table=table):
                raise AssertionError((name, job, answer))
            counts[name + "_exact"] += 1
    return {**counts, "external_calls": {name: trace[name] for name in AUTHORS}}


def study():
    with TemporaryDirectory() as folder:
        store = new_store(folder)
        host = Gateway(quotes.catalog(store)[0], "native")
        key = enroll(store)
        return {
            "cohort": compare(host, oracle.cohort()),
            "vary_fees": compare(host, oracle.prices()),
            "example": compare(host, [oracle.example()]),
            "new_key": key,
        }


if __name__ == "__main__":
    print(json.dumps(study(), sort_keys=True, indent=2))

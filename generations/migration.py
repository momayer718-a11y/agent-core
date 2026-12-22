"""Challenge three unedited, agent-authored checkers with a common panel."""

import json
import subprocess

from . import oracle, orders
from .lineage import source
from .record import load
from .replay import document
from .tools_probe import run

CHECKERS = ("x6_check.py", "c8_check.py", "b8_check.py")


def check(tool, doc):
    views = [orders.seat(doc, sites) for sites in orders.TRIO]
    try:
        out = run(tool, inputs=views)
    except subprocess.CalledProcessError as e:
        if e.stderr.decode().splitlines()[-1].startswith("AssertionError"):
            return "rejected", None
        raise
    score, _, raw = out.strip().split(" ", 2)
    data = json.loads(raw)
    plan = data if tool == "b8_check.py" else data[0][0]
    try:
        actual = oracle.evaluate(doc, plan)
    except ValueError:
        return "invalid", None
    return (
        "passed" if int(score) == actual == oracle.best(doc)[0] else "wrong"
    ), actual


def omit(doc):
    seen = {k for a, b, _ in doc["links"] for k in (a, b)}
    (unique,) = set(doc["orders"]) - seen
    short = dict(doc, orders={k: v for k, v in doc["orders"].items() if k != unique})
    return unique, short


def selected_examples():
    result = {}
    for n in (12, 13):
        record = load("stage" + str(n))
        full = document(record)
        src = record["params"]
        for seed in range(full["issue"] * 1000, src["seed"] + 1):
            doc = orders.build(
                seed,
                src["count"],
                src["carry"],
                linked=True,
                overlap=n == 13,
                version=full["issue"],
            )
            if n == 12:
                _, few = omit(doc)
            else:
                few = dict(doc, links=doc["links"][:-2])
            apparent, partial = oracle.best(few)
            charged = oracle.evaluate(doc, partial)
            target = oracle.best(doc)[0]
            if charged < target:
                if doc != full or target != record["score"]:
                    raise AssertionError("selection rule changed")
                result[str(n)] = {
                    "apparent": apparent,
                    "rescored": charged,
                    "best": target,
                }
                break
        else:
            raise AssertionError("no separating example")
    return result


def report():
    previous = source("x6_check.py").splitlines()
    updated = source("c8_check.py").splitlines()
    if previous != updated[:6] + updated[7:] or not updated[6].startswith(b"names +="):
        raise AssertionError("unexpected verifier change")
    panel = {}
    for label, count, overlap in (
        ("pairs", 8, False),
        ("unpaired", 9, False),
        ("overlap", 8, True),
        ("both", 9, True),
    ):
        rows = {
            name: {"passed": 0, "rejected": 0, "wrong": 0, "invalid": 0}
            for name in CHECKERS
        }
        for seed in range(70000, 70016):
            doc = orders.build(
                seed, count, {}, linked=True, overlap=overlap, version=20
            )
            for tool in CHECKERS:
                status, _ = check(tool, doc)
                rows[tool][status] += 1
        panel[label] = rows
    complete = document(load("stage12"))
    absent, short = omit(complete)
    return {
        "panel": panel,
        "examples": selected_examples(),
        "missing": {
            "order": absent,
            "true_best": oracle.best(complete)[0],
            "on_received_only": {t: list(check(t, short)) for t in CHECKERS},
        },
    }


if __name__ == "__main__":
    print(json.dumps(report(), sort_keys=True, indent=2))

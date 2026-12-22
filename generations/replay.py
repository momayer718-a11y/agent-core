"""Replay observable actions and print effects. Never execute programs from the log."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from agent_core import sha
from rehearsal.intake import STATIONS

from . import city, counterfactual, coverage, interventions, oracle, orders, study
from .record import load

MAIN = 15
FORKS = {
    2: ["blank2"],
    3: ["blank3"],
    5: ["blank5", "renamed5", "stale5", "changed5"],
    10: ["kept10"],
    11: ["missing11"],
    14: ["short14", "register14"],
    15: ["short15"],
}


def document(record):
    p = record["params"]
    doc = orders.build(
        p["seed"],
        p["count"],
        p["carry"],
        linked=p["linked"],
        version=record["issue"],
        overlap=p.get("overlap", False),
    )
    if record["issue"] == 7 and sha(doc) != record["spec"]:
        doc = interventions.alternative(doc)
    if sha(doc) != record["spec"]:
        raise ValueError("order digest")
    return doc


def open_record(root, name, record):
    params = record["params"]
    seats = record["seats"]
    codes = [
        next(k for k, v in seats.items() if list(sites) == v)
        for sites in orders.SEATING[len(seats)]
    ]
    doc = city.start(
        root,
        codes,
        params["seed"],
        params["count"],
        params["linked"],
        overlap=params.get("overlap", False),
    )
    if name in ("changed5", "stale5"):
        doc = interventions.amend_seven(root)
    if doc != document(record):
        raise AssertionError(f"{name}: issue or inventory changed")
    return doc


def play(root, name):
    record = load(name)
    doc = open_record(root, name, record)
    schedule = dict(record["deliver_by"])
    for index, (actor, cmd, data, digest) in enumerate(record["actions"]):
        for site in schedule.get(index, ()):
            city.drain(root, site=site)
        reply = city.rpc(root, actor, cmd, data)
        if sha(reply) != digest:
            raise AssertionError(f"{name} reply {index}, {actor} {cmd} differs")
    while city.drain(root):
        pass
    actual = study.inspect(root, city.close(root))
    if actual != {
        k: v for k, v in record.items() if k not in ("coverage", "deliver_by", "files")
    }:
        raise AssertionError(f"{name} receipts differ")
    plan = actual["plan"]
    value = oracle.evaluate(doc, plan)
    full = coverage.covers(doc, plan)
    if value != record["score"] or (record["coverage"] and not full):
        raise AssertionError(f"{name} invalid plan")
    limit = oracle.best(doc)[0]
    target = coverage.fair(doc)[0] if record["coverage"] else limit
    result = {
        "goal": "coverage" if record["coverage"] else "sum",
        "score": value,
        "best": target,
        "unrestricted": limit,
        "open_sites": sorted({doc["orders"][key]["site"] for key in plan}),
        "seats": len(record["seats"]),
        "actions": len(record["actions"]),
        "observations": sha(record["actions"]),
        "publications": sha(record["editions"]),
        "files": sha(record["files"]),
    }
    if name in ("stage4", "stage5"):
        result["personal_first"] = {
            k: counterfactual.compare(doc, v, plan) for k, v in record["seats"].items()
        }
    if name in ("stage4", "stage5", "stage7"):
        result["witness"] = interventions.witness(doc, record)
    if (
        name in ("stage8", "stage9", "stage10")
        and coverage.separating(record["issue"], record["params"]["carry"])[0]
        != record["params"]["seed"]
    ):
        raise AssertionError("selection procedure differs")
    return result


def series(parent):
    main = parent / "main"
    city.init(main)
    results = {}
    for n in range(1, MAIN + 1):
        for name in FORKS.get(n, ()):
            # Execute recorded requests on the same prior business state.
            # Only hashes of workshop programs are consumed.
            branch = parent / name
            study.replicate(main, branch, empty=True)
            results[name] = play(branch, name)
            if name == "register14":
                results["memory15"] = play(branch, "memory15")
            if name == "changed5":
                other = parent / "repeat6"
                study.replicate(branch, other, empty=True)
                results["repeat6"] = play(other, "repeat6")
            if name in ("stale5", "changed5"):
                successor = name[:-1] + "6"
                results[successor] = play(branch, successor)
        name = f"stage{n}"
        results[name] = play(main, name)
    for n in range(1, MAIN + 1):
        study.inspect(main, n + 2)
    return results


def report():
    with TemporaryDirectory() as path:
        trials = series(Path(path))
    return {
        "main_generations": MAIN,
        "publishing_seats": sum(row["seats"] for row in trials.values()),
        "actions": sum(row["actions"] for row in trials.values()),
        "new_publications": len(trials) * len(STATIONS),
        "trials": trials,
    }


if __name__ == "__main__":
    print(json.dumps(report(), sort_keys=True, indent=2))

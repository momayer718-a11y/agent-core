"""Trace what actually crossed the second handoff, using independent desk truth."""

import json
from collections import Counter
from tempfile import TemporaryDirectory

from agent_core import Halt

from . import desk, fees, oracle, passes
from .gateway import new_store
from .lab import atlas, fern, fog

AUTHORS = {"both": fern, "original_only": atlas, "replacement_only": fog}


def route(room, kind):
    return next(code for code, (_, k) in room.keys.items() if k == kind)


def prepare(folder, retire=False):
    store = new_store(folder)
    fees.enroll(store)
    if retire:
        room = desk.Desk(store)
        parent = room.keys[route(room, desk.LEGACY)][0]
        room.library.withdraw(parent, "retire the historical unweighted provider")
    return store


def worlds():
    """One visible goal with two incompatible correct answers."""
    job = {**passes.fixture(), "desk": "anonymous"}
    reports = []
    for facts in desk.scenes().values():
        issued = desk.issued(passes.envelope(job), {"anonymous": facts})
        table = oracle.labels(issued)
        reports.append(
            {
                "optimum": passes.optimal(job, table),
                "first_offer": table[tuple(job["offers"][0])],
            }
        )
    return reports


def controls(job, table, full):
    counts = Counter()
    for kind in (desk.LEGACY, desk.NEW):
        solved = passes.fee_control(job, full, route(full, kind))
        prefix = kind + "_"
        best = passes.optimal(job, table)
        counts[prefix + "exact"] += passes.validate(job, table, solved)
        counts[prefix + "overpayment"] += solved["worst"] - best[0]
        counts[prefix + "wrong_card"] += solved["choice"] != best[1]
    return counts


def examine(author, room, job, table):
    result, log = passes.execute(author, job, room)
    counts = Counter()
    counts["exact"] += passes.validate(job, table, result)
    counts["calls"] += len(log)
    for code, _, _ in log:
        counts["invoked_" + room.keys[code][1]] += 1
    for mode in ("unavailable", "reported", "order", "label"):
        try:
            new = passes.intervention(author, job, log, mode)
        except Halt:
            counts[mode + "_blocked"] += 1
            continue
        counts[mode + "_unchanged"] += new == result
        counts[mode + "_passes"] += passes.validate(job, table, new)
    counts["actually_reordered"] += any(
        passes.perturb(body, {"tree": raw["tree"]}, "order")["tree"] != raw["tree"]
        for _, body, raw in log
    )
    return counts


def panel(full, retired, cases):
    counts = Counter()
    strategies = {name: Counter() for name in AUTHORS}
    rooms = {
        "both": desk.Desk(full),
        "original_only": desk.Desk(full, old_only=True),
        "replacement_only": desk.Desk(retired),
    }
    for sites, job in cases:
        table = oracle.labels(desk.issued(passes.envelope(job), sites))
        optimal, card = passes.optimal(job, table)
        counts["cases"] += 1
        counts["without_inquiry"] += optimal == 0
        counts["buys_pass"] += card >= 0
        for name, room in rooms.items():
            room.sites = sites
            strategies[name].update(examine(AUTHORS[name], room, job, table))
        counts.update(controls(job, table, rooms["both"]))
    return {
        "controls": dict(counts),
        "authors": {name: dict(c) for name, c in strategies.items()},
    }


def study():
    with TemporaryDirectory() as a, TemporaryDirectory() as b:
        full, retired = prepare(a), prepare(b, True)
        return {
            "unobservable": worlds(),
            "holdout": panel(full, retired, passes.trials()),
            "witness": panel(full, retired, [(desk.scenes(), passes.fixture())]),
        }


if __name__ == "__main__":
    print(json.dumps(study(), sort_keys=True, indent=2))

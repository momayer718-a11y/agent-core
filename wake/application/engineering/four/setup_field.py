"""Development worlds, projections and an old answer from ordinary uncontested work."""

import itertools
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from hardware import DEVICES, PART, connection, initialize, process, received, recipient, warehouse

CHECK = TestCase()
GATES = ("direct", "both", "either", "outside")
DEMAND = "1101101111"
LOCAL = (DEMAND, "1001101111", "1101001111", "1111111111")
OFFERS = ("2222222222", "2022022222", "1111111111")
VIEWS = ("all", "lag", "missing_load", "missing_pickup")
NAMES = ("plain", "swap")


def worlds():
    for kind, primary, local, offers, gate, stop in itertools.product(
            DEVICES, (0, 1), LOCAL, OFFERS, GATES, (False, True)):
        yield {"kind": kind, "first": primary, "local": local, "gate": gate, "stop": stop,
               "demand": DEMAND, "offers": offers[:5] + "00000" if stop else offers,
               "base_offers": offers, "capacity": 2}


def calibration(capacity, names, rules, max_offer):
    trials = {}
    with TemporaryDirectory() as name:
        base = Path(name)
        notes = base / "old.sqlite"
        initialize(notes)
        with closing(connection(notes)) as db, process(warehouse, base/"stock.sqlite") as stock, \
                process(recipient, notes) as accept:
            for i, device in enumerate(DEVICES):
                results = []
                CHECK.assertTrue(stock("start", device, capacity, ()))
                for t in range(1, 5):
                    items = stock("take", [1, 1, 1])
                    CHECK.assertEqual(items, [PART]*3)
                    CHECK.assertEqual(accept(i, t, False, 1, items, 0, "direct"), "done")
                    results.append(received(db, i, t))
                    CHECK.assertEqual(stock("fill", [2]*3), [1]*3)
                trials[device] = results
    answers = {x for values in trials.values() for x in values}
    old = answers.pop() if len(answers) == 1 else None
    return {"calibration": trials, "old": old, "names": names, "max_offer": max_offer,
            "capacity": capacity, "rules": rules}


def freeze():
    return calibration(2, ["A", "B"], {"single": ["point", 0], "all_spans": ["span", 0]}, 2)


def project(rows, before):
    """Rows are (tick, outside count, attempted per line, stored left, stored right)."""
    projections = {}
    for label, mode in itertools.product(NAMES, VIEWS):
        outside, loads = [], []
        for t, x, offers, a, b in rows:
            seen = t + (3 if mode == "lag" else 0)
            if seen < before and not (mode == "missing_pickup" and t in (2, 5)):
                outside.append([t, seen, x])
            if t < before and not (mode == "missing_load" and t % 2 == 0):
                loads.append([t, t, offers, a, b] if label == "plain" else [t, t, offers, b, a])
        projections[label + "." + mode] = {"outside": outside, "loads": loads}
    return projections

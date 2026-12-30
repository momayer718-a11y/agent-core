"""Offline replay. Copy this directory alone and run python3.14 -B verify.py."""

import csv
import json
from pathlib import Path
import sys
import unittest

sys.dont_write_bytecode = True

import audit
import bench
import boundary
import check_items
from itemdiff import changes
import test_itemdiff
import trials


ROOT = Path(__file__).resolve().parent


def require(ok, details):
    if not ok:
        raise ValueError(details)


def match(name, text):
    require((ROOT / name).read_bytes() == text.encode("utf-8"), "different bytes: " + name)


def engineering():
    suite = unittest.defaultTestLoader.loadTestsFromModule(test_itemdiff)
    result = unittest.TextTestRunner().run(suite)
    require(result.testsRun == 14 and result.wasSuccessful(), "module tests")
    counts = check_items.check()
    match("items.json", json.dumps(counts, sort_keys=True, indent=2) + "\n")
    require(counts["arm_orders"] == 746496, "arm coverage")
    print("Checked both arm orders in 373248 three-job cases.", flush=True)


def item_replay():
    """Use the engineering module to list real gains and losses in the synthetic data."""
    totals = {}
    for row in audit.records("decisions.csv"):
        if row["arm"] != "B":
            continue
        plant = row["plant"]
        dates = [audit.timeline(row[k]) for k in ("u", "v")]
        size = len(dates[0])
        choice = [audit.decode(row[k], size) for k in "xy"]
        original = audit.physical(plant, dates, [[0]*size]*2)
        current = audit.physical(plant, dates, choice)
        jobs, base, trial = {}, {}, {}
        for owner in (1, 0):
            for i in reversed(range(size)):
                job = f"{owner}.{i+1}"
                jobs[job] = [str(owner), dates[owner][i], 2, 4]
                base[job] = original[owner][i]
                trial[job] = current[owner][i]
        result = changes(jobs, base, trial)
        require(list(result["delta"]) == sorted(jobs), "ID order")
        counters = totals.setdefault((row["size"], plant), [0, 0, 0])
        counters[0] += 1
        for d in (0, 1):
            side = result["sides"][str(d)]
            slow, fast = [], []
            for i, (x, y) in enumerate(zip(original[d], current[d]), 1):
                job = f"{d}.{i}"
                require(result["delta"][job] == y-x, "signed duration")
                if x < y:
                    slow.append(job)
                if x > y:
                    fast.append(job)
            require(side["first"] == (slow[0] if slow else None), "first loss")
            require((side["slower"], side["faster"]) == (sorted(slow), sorted(fast)), "ID lists")
            require(side["saved"]-side["lost"] == sum(original[d])-sum(current[d]), "side total")
            counters[1] += side["saved"]
            counters[2] += side["lost"]
    with (ROOT / "held.csv").open() as stream:
        for row in csv.DictReader(stream):
            if row["arm"] == "B":
                require(totals.pop((row["size"], row["plant"])) ==
                        [int(row[k]) for k in ("worlds", "saved", "lost")], "gross cost totals")
    require(not totals, "missing groups")
    print("Reconciled B by job in both lengths and all three mechanisms.", flush=True)


def verify():
    engineering()
    for generate in (bench.develop, trials.transfer, boundary.study):
        materials = generate()
        for name, body in materials.items():
            match(name, body)
        print("Rebuilt", ", ".join(materials), flush=True)
    audit.audit()
    item_replay()
    print("PASS")


if __name__ == "__main__":
    verify()

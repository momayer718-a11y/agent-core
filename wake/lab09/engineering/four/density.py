"""Re-index unchanged, pre-reveal decisions by subsets of the old calls."""

from collections import Counter
from csv import DictReader
from itertools import product
from math import comb

from experiment import tab

METRICS = "subsets clean dirty with_U no_pick_dirty hit zero lead twin_wrong"


def read(path):
    with open(path, encoding="ascii", newline="") as stream:
        return list(DictReader(stream))


def choose(n, k):
    return 0 if k < 0 else comb(n, k)


def exact(errors, start, k):
    bad = len(errors)
    b = sum(e < start for e in errors)
    total = choose(24, k)
    clean = choose(24-bad, k)
    hit = choose(24-b, k)-clean
    at_start = lead = 0
    for j, e in enumerate(errors, 1):
        if e >= start:
            count = choose(24-j, k-1)
            lead += (e-start)*count
            at_start += (e == start)*count
    return (total, clean, total-clean, choose(23, k-1) if bad else 0,
            (total-clean)*(start == 25), hit, at_start, lead, hit)


def fixed(errors, start, phase):
    first = next((e for e in errors if e % 4 == phase), 0)
    right = int(first >= start)
    return (1, int(not first), int(bool(first)), int(bool(first) and first == errors[0]),
            int(bool(first) and start == 25), right, int(first == start),
            (first-start)*right, right)


def catalogue(stage, machine):
    name = stage+"_"+machine
    worlds = read(name+"_work.csv")
    onsets = read(name+"_onsets.csv")
    hist = Counter()
    for row in onsets:
        if row["target"] not in ("A", "B"):
            continue
        w = worlds[int(row["slot"])//18]
        assert w["gate"] == row["target"]
        errors = tuple(t for t, pair in enumerate(zip(w["Y"], w["M"], strict=True), 1)
                       if pair[0] != pair[1])
        when, label, bad, drop = row["local"].split(".")
        assert label in ("-", row["target"]) and bad == drop == "0"
        start = int(when) or 25
        assert start == 25 or (errors and start > errors[0])
        hist[errors, start] += 1
    assert hist.total() == 2304
    return hist


def totals(hist, fn, index):
    counts = [fn(e, s, index) for e, s in hist]
    return [sum(n*m for n, m in zip(col, hist.values(), strict=True))
            for col in zip(*counts, strict=True)]


def outputs():
    patterns, exacts, phases = [], [], []
    for stage, machine in product(("dev", "test"), ("queue", "cool")):
        hist = catalogue(stage, machine)
        for (errors, start), n in sorted(hist.items()):
            mask = "".join(str(int(i in errors)) for i in range(1, 25))
            patterns.append((stage, machine, mask, start, n))
        for k in range(25):
            exacts.append((stage, machine, k, *totals(hist, exact, k)))
        for j in range(4):
            phases.append((stage, machine, j, *totals(hist, fixed, j)))
    return {
        "timelines.csv": tab("stage machine errors C copies", patterns),
        "density.csv": tab("stage machine k "+METRICS, exacts),
        "phases.csv": tab("stage machine residue "+METRICS, phases),
    }

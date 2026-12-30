"""Independent replay using explicit input words and closed-form physical outputs.

This audit does not import the simulator, learner, stream monitor, or scorer.
"""

from collections import Counter, defaultdict
from csv import DictReader
from functools import lru_cache
from hashlib import sha256
from itertools import permutations
from pathlib import Path
import json

POLICIES = ("rank", "latest", "row", "partial", "joint")
MODES = ("clean", "hidden", "once", "twice")
DEV = ("tank", "wheel", "window")
PROFILES = ("clear", "edge", "late", "overtake", "anchors", "half", "weave", "silent")
ROUND = range(1, 13)
PERMS = tuple(permutations((0, 1, 2)))
STARTS = {"dev": (3, 5, 7), "test": (4, 6, 8)}
WORDS = {"dev": ("000101110001", "110010001101"), "test": ("101100100011", "001110101100")}
REQUESTS = {"dev": "012012012012", "test": "012210120021"}
ALL = (1 << 4096)-1


def read(stage, name):
    with Path(f"{stage}_{name}.csv").open(encoding="utf-8", newline="") as f:
        return list(DictReader(f))


def load(stage, name):
    return json.loads(Path(f"{stage}_{name}.json").read_text(encoding="utf-8"))


def signals(device, bits):
    # Represent working inputs as a list indexed from one.
    x = [None, *bits]
    y = [None]*3
    for r in range(3, len(x)):
        if device == "tank":
            y.append(x[r])
        elif device == "wheel":
            y.append(int(x[r-2] != x[r-1]))
        else:
            y.append(max(x[r-2:r]))
    return x, y


def training(device):
    samples, rules = [], []
    for lane in range(3):
        start = 3*lane
        data = list(map(int, ("00010111"*3)[start:start+18]))
        x, y = signals(device, data)
        label = (lane+1)*10
        samples.append([x[1:], y[3:], [label]*6])
        assert len(set(tuple(x[r-2:r+1]) for r in range(3, 19))) == 8
        lags = [0] if device == "tank" else [1, 2]
        table = {"tank": [0, 1], "wheel": [0, 1, 1, 0], "window": [0, 1, 1, 1]}
        rules.append({"offsets": lags, "table": table[device], "proposal": label})
    return {"old": samples, "rules": rules}


@lru_cache(maxsize=3)
def assignments(device):
    # Each possible twelve-bit X word gets one bit in the compatibility mask.
    views = defaultdict(int)
    for word in range(4096):
        x, y = signals(device, map(int, format(word, "012b")))
        for col, values in (("x", x), ("y", y)):
            for r, value in enumerate(values):
                if value is not None:
                    views[col, r, value] |= 1 << word
    assert len(views) == 44
    return dict(views)


def detect(device, prefix):
    def column(name):
        return [(r, bit) for _, r, src, bit in sorted(prefix) if src == name]
    x, y = column("x"), column("y")
    keys = dict(x)
    masks = assignments(device)

    def expected(data, r):
        if device == "tank":
            return data.get(r)
        if r-1 in data and r-2 in data:
            a, b = data[r-1], data[r-2]
            return int(a != b) if device == "wheel" else max(a, b)
        return None

    # Re-indexed negative control, without using original event times.
    by_rank = {k+1: b for k, (_, b) in enumerate(x)}
    rank = any(expected(by_rank, k) not in (None, b) for k, (_, b) in enumerate(y, 3))
    latest = False
    if y:
        last_r, last_b = max(y)
        latest = expected(keys, last_r) not in (None, last_b)
    whole = any(expected(keys, r) not in (None, b) for r, b in y)
    candidates = ALL
    for r, bit in x:
        candidates &= masks["x", r, bit]
    assert candidates
    partial = any(not (candidates & masks["y", r, bit]) for r, bit in y)
    for r, bit in y:
        candidates &= masks["y", r, bit]
    return rank, latest, whole, partial, not candidates


def delivery(profile, lane, r, col):
    k = lane+r
    if profile == "anchors" and col == "x" and (r-1) % 3:
        return None
    if col == "y" and (profile == "silent" or profile == "half" and k % 2):
        return None
    if col == "x":
        extra = {"overtake": (4, 0, 0)[k % 3], "weave": (r+r+lane) % 9}
    else:
        extra = {"edge": 1, "late": 8, "overtake": 7*(k % 2),
                 "weave": (5*(r % 2)+lane+lane) % 10}
    return 3*r+2+extra.get(profile, 0)


@lru_cache(maxsize=16384)
def lane_check(stage, device, word, profile, lane, flips):
    start = lane*3
    xs, ys = signals(device, map(int, (WORDS[stage][word]*2)[start:start+12]))
    records = []
    for col, entries in (("x", xs), ("y", ys)):
        for r, b in enumerate(entries):
            if b is None:
                continue
            value = (1-b if col == "y" and r in flips else b)
            seen = delivery(profile, lane, r, col)
            if seen is not None:
                records.append((seen, r, col, value))

    flags = []
    for mode in ("real", "backfill"):
        latch = [False]*len(POLICIES)
        decisions = []
        for r in ROUND:
            for cut in (3*r, 3*r+1):
                visible = [row for row in records
                           if (row[0] < cut if mode == "real" else row[1] < r)]
                onset = detect(device, visible)
                latch = [a or b for a, b in zip(latch, onset, strict=True)]
                decisions.append(tuple(latch))
        flags.extend(list(zip(*decisions, strict=True)) if mode == "real"
                     else [tuple(p[-1] for p in decisions)])
    return flags, records


def design(stage):
    groups = []
    for w in range(2):
        for profile in PROFILES:
            groups.append((w, profile, "clean", -1, 0))
            for mode in ("once", "twice"):
                for target in range(3):
                    for j in STARTS[stage]:
                        groups.append((w, profile, mode, target, j))
    cases = []
    for slot, (w, profile, mode, lane, j) in enumerate(groups):
        cases += [(slot, mode, lane, j, p) for p in range(6)]
        if mode == "clean":
            for target in range(3):
                for t in STARTS[stage]:
                    cases += [(slot, "hidden", target, t, p) for p in range(6)]
    assert len(groups) == 304 and len(cases) == 2688
    return groups, cases


def slips(mode, j):
    return {"once": (j,), "twice": (j, j+1)}.get(mode, ())


def masks_for(stage, device, groups, marks):
    assert len(marks) == len(groups)
    plan = {}
    events = []
    for slot, (g, row) in enumerate(zip(groups, marks, strict=True)):
        w, profile, mode, target, j = g
        assert list(row.values())[:7] == list(map(str, (device, slot, *g)))
        masks = [[0]*24 for _ in range(6)]
        for lane in range(3):
            flipped = slips(mode, j) if lane == target else ()
            flags, receipts = lane_check(stage, device, w, profile, lane, flipped)
            for seen, r, src, bit in receipts:
                events.append((slot, lane, src, 3*r+2, seen, bit))
            for vector, flags_for_rule in zip(masks, flags, strict=True):
                for idx, held in enumerate(flags_for_rule):
                    vector[idx] += (1 << lane)*held
        plan[slot] = {}
        for name, vector in zip((*POLICIES, "backfill"), masks, strict=True):
            assert "".join(map(str, vector)) == row[name], (device, slot, name)
            plan[slot][name] = vector
    return plan, events


def actual(stage, device, word, lane, mode, target, j, r):
    base = 10*(lane+1)
    if lane != target or r <= j:
        return base
    if mode == "hidden":
        return base+1
    flips = [t for t in slips(mode, j) if t < r]
    if device == "wheel":
        return base+len(flips) % 2
    if device == "window":
        return base+int(r-max(flips) <= 3)
    delta = sum(2*int(WORDS[stage][word][(3*lane+t-1) % 12])-1 for t in flips)
    return base+delta


def runs_for(stage, device, groups, cases, runs):
    assert len(runs) == len(cases)
    results = []
    for rid, (spec, row) in enumerate(zip(cases, runs, strict=True)):
        slot, mode, target, j, perm = spec
        assert list(row.values())[:7] == list(map(str, (device, rid, *spec)))
        word = groups[slot][0]
        q = tuple(PERMS[perm][int(i)] for i in REQUESTS[stage])
        outputs = [actual(stage, device, word, lane, mode, target, j, r)
                   for r, lane in enumerate(q, 1)]
        errors = [i for i, (a, out) in enumerate(zip(q, outputs, strict=True)) if out != 10*(a+1)]
        past = [0 if not errors or t <= errors[0] else 1 << target for t in range(13)]
        assert outputs == list(map(int, row["outcomes"].split(".")))
        assert "".join(map(str, past)) == row["feedback"]
        results.append((q, outputs, errors, past))
    return results


def ledger(stage, reference, plan, events, results, records):
    """Rebuild every journal entry directly from the independent design."""
    chain = bytes(32)
    pos = 0

    def check(r, phase, content):
        nonlocal chain, pos
        data = json.dumps([r, phase, content], separators=(",", ":"), sort_keys=True).encode()
        chain = sha256(chain+data).digest()
        expected = records[pos]
        assert (str(r), phase, str(len(data)), chain.hex()) == tuple(list(expected.values())[1:])
        pos += 1

    check(0, "fit", [reference["old"], reference["rules"]])
    check(0, "start", [{"count": 304, "start": reference["rules"]}, POLICIES])
    for t in range(12):
        retired = [row[3][t] for row in results]
        for k in (0, 1):
            end = 3*t+3+k
            start = end-1 if k else end-2
            batch = sorted(e for e in events if start <= e[4] < end)
            request = {"arrivals": batch, "cut": end}
            if k:
                request["requests"] = [p[int(REQUESTS[stage][t])] for p in PERMS]
            reply = [[plan[s][m][2*t+k] for m in POLICIES] for s in range(304)]
            check(t+1, ("pre", "spot")[k], [request, reply, retired])
        check(t+1, "reveal", [row[1][t] for row in results])
    assert pos == len(records) == 38


def verify_counts(device, groups, cases, plan, results, scores, pairs, lead, examples):
    totals, differences, dist = defaultdict(Counter), defaultdict(Counter), Counter()
    first_examples = {}
    for rid, ((slot, mode, target, j, _), run) in enumerate(zip(cases, results, strict=True)):
        profile = groups[slot][1]
        q, outputs, errors, past = run
        bad = set(errors)
        first = min(errors, default=None)
        starts, held = {}, {}
        for name in ("keep", "feedback", *POLICIES, "backfill"):
            count = totals[profile, mode, name]
            if name == "feedback":
                choices = [past[i//2] for i in range(25)]
            elif name == "keep":
                choices = [0]*24
            else:
                choices = plan[slot][name]
            skipped = {i for i in range(12) if choices[2*i+1] >> q[i] & 1}
            h = len(skipped)
            held[name] = h
            starts[name] = None
            count.update(runs=1, correct=12-len(bad), wrong=len(bad), held=h,
                         cost=len(skipped-bad), saved=len(skipped & bad), left=len(bad-skipped),
                         retained=12-len(skipped | bad), matched_saved=h*len(bad),
                         matched_cost=h*(12-len(bad)))
            if first is None:
                count.update(clean=1, clean_held=h)
                continue
            count.update(bad_runs=1, matched_first=h)
            relevant = [idx for idx, mask in enumerate(choices) if mask >> target & 1]
            if relevant:
                starts[name] = relevant[0]
            if choices[2*first] >> target & 1:
                gap = first-min(relevant)//2
                count.update(early=1, lead=gap)
                dist[name, gap] += 1
            elif first in skipped:
                count["spot"] += 1
            elif relevant:
                count["after"] += 1
            else:
                count["never"] += 1

        def store(label):
            if label not in first_examples:
                first_examples[label] = dict(run=rid, slot=slot, profile=profile, mode=mode,
                    target=target, j=j, queries=list(q), outcomes=outputs,
                    first_error=first+1 if first is not None else None,
                    alarm_index=starts, held=held)

        diff = differences[profile, mode]
        diff["runs"] += 1
        if first is None:
            if mode == "clean" and held["rank"]:
                store("rank_false_hold")
            if mode == "twice" and held["joint"]:
                store("recovered_before_query")
            continue
        diff["bad_runs"] += 1
        if mode == "hidden":
            store("hidden_twin")
        a, b, c, d, e = (starts[m] if starts[m] is not None else 25
                         for m in ("backfill", "joint", "partial", "row", "latest"))
        assert a <= b <= c <= d <= e
        t = first*2
        if a <= t < b:
            diff["fake_early"] += 1
            store("backfill_only")
        if b <= t and b//2 > a//2:
            diff["inflated_runs"] += 1
            diff["inflated_rounds"] += b//2-a//2
        for label, condition in (("full_over_latest", d <= t < e),
                                 ("partial_over_full", c <= t < d),
                                 ("joint_over_partial", b <= t < c),
                                 ("earlier_partial", c <= t and c < d),
                                 ("earlier_joint", b <= t and b < c)):
            if condition:
                diff[label] += 1
                store(label)
        if b <= t and d == 25:
            diff["joint_only_early"] += 1
            store("early_no_complete_witness")
    assert examples == first_examples
    for data, expected, names in ((scores, totals, ("profile", "mode", "method")),
                                  (pairs, differences, ("profile", "mode"))):
        for item in data:
            key = tuple(item[k] for k in names)
            values = {k: int(v) for k, v in item.items() if k not in names and k != "device"}
            assert Counter(values) == expected.pop(key), (device, key)
        assert not expected
    for row in lead:
        assert dist.pop((row["method"], int(row["rounds"]))) == int(row["runs"])
    assert not dist


def run(stage):
    corpus = load(stage, "training")
    examples = load(stage, "examples")
    names = DEV[:2] if stage == "dev" else DEV
    assert set(corpus) == set(examples) == set(names)
    tables = {name: read(stage, name) for name in ("marks", "runs", "log", "scores", "pairs", "lead")}
    assert all(set(row["device"] for row in data) == set(names) for data in tables.values())
    groups, cases = design(stage)
    for device in names:
        items = {key: [row for row in data if row["device"] == device] for key, data in tables.items()}
        ref = training(device)
        assert corpus[device] == ref
        plan, events = masks_for(stage, device, groups, items["marks"])
        actual_runs = runs_for(stage, device, groups, cases, items["runs"])
        ledger(stage, ref, plan, events, actual_runs, items["log"])
        verify_counts(device, groups, cases, plan, actual_runs, items["scores"],
                      items["pairs"], items["lead"], examples[device])
    return len(names), len(tables["runs"]), len(tables["marks"]), len(tables["log"])


if __name__ == "__main__":
    import sys
    print(run(sys.argv[1]))

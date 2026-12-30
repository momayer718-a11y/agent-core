"""Post-reveal paired comparisons. Never feeds observations back to the reader."""

from collections import Counter, defaultdict
from functools import lru_cache
from itertools import product
from pathlib import Path

import plant
from experiment import SYMBOLS, pretty, tab
from score import decode, read

FIELDS = ("runs fewer_rounds fewer_runs before5_changes chosen wrong_run earlier later "
          "new_select dense_dirty dense_hit dirty hit wrong gain loss zero lead "
          "held cost saved missed both_free both_still relative_free").split()


def table(path):
    return read(Path(path+".csv").read_text(encoding="ascii"))


@lru_cache(maxsize=32768)
def observed(bits, col, offset, profile, changed, cut):
    zeros = ones = 0
    for t, value in enumerate("000"+bits, -2):
        lag = plant.delay(profile, col, t)
        if t == 1 and changed:
            lag = 3
        if lag is None or not 1 <= t+lag < cut:
            continue
        flag = 1 << (t+offset+5)
        if value == "1":
            ones |= flag
        else:
            zeros |= flag
    return zeros, ones


def freedom(world, offset, profile, mask, digits, c):
    """Clock ambiguity given a correct unique gate. Other lane is unconstrained."""
    lane = int(world["gate"] == "B")
    inputs = []
    for col in (lane, 3):
        shift = plant.OFFSETS[offset][col]
        signals = observed(world["ABMY"[col]], col, shift, profile, bool(mask & 2**col), c)
        inputs.append([(d, signals[0] >> d, signals[1] >> d)
                       for d in range(3) if int(digits[col]) & 2**d])
    pairs = [(i, j) for i, lo, hi in inputs[0] for j, y0, y1 in inputs[1]
             if not (lo & y1 or hi & y0)]
    assert pairs
    raw = all(x not in "124" for x in digits[:2])
    still = raw and len({d for d, _ in pairs}) > 1
    relative = len({i-j for i, j in pairs}) > 1
    return raw, still, relative


def main_clocks(stage, machine, worlds):
    counters = defaultdict(Counter)
    original = table(stage+"_"+machine+"_marks")
    for row in original:
        w = worlds[int(row["world"])]
        gate = w["gate"]
        if gate not in ("A", "B"):
            continue
        seq = decode(row["local"])
        if gate not in seq:
            continue
        c = seq.index(gate)+1
        digits = row["clocks"][4*c-4:4*c]
        flags = freedom(w, int(row["offset"]), row["profile"], 0, digits, c)
        errors = {t for t in plant.TIMES if w["M"][t-1] != w["Y"][t-1]}
        first = [min((t for t in errors if t % 4 == j), default=0) for j in range(4)]
        n = sum(t >= c for t in first)
        counters[row["profile"]].update(runs_chosen=1, hit=n, both_free=n*flags[0],
                                        both_still=n*flags[1], relative_free=n*flags[2])
    data = []
    for profile in plant.PROFILES:
        counts = counters[profile]
        data.append((stage, machine, profile, *(counts[key] for key in
                     ("runs_chosen", "hit", "both_free", "both_still", "relative_free"))))
    return original, data


def start(seq):
    return next((t for t, letter in enumerate(seq, 1) if letter in ("A", "B")), 25)


def assess(row, base, w, bins):
    """Every slot paired to mask 0 of the same world and physical offsets."""
    mask = int(row["mask"])
    true = w["gate"]
    target = true if true in ("A", "B") else "-"
    current = row["local"]
    for key in ("literal", "known"):
        assert row[key][4:] == base[key][4:]
    changes = 0
    for before, after in zip(base["local"][4:], current[4:], strict=True):
        assert SYMBOLS.index(before) & SYMBOLS.index(after) == SYMBOLS.index(after)
        changes += before != after
    seq = decode(current)
    previous = decode(base["local"])
    c, c0 = start(seq), start(previous)
    if c <= 24:
        assert c >= 5 and len(set(seq[c-1:])) == 1
    wrong = c <= 24 and seq[c-1] != target
    assert not wrong or true.startswith("twin")
    errors = {t for t in plant.TIMES if w["M"][t-1] != w["Y"][t-1]}
    u = int(w["U"])
    times = [min((t for t in errors if t % 4 == j), default=0) for j in range(4)]
    catch = sum(t >= c for t in times)
    gain = sum(c <= t < c0 for t in times)
    loss = sum(c0 <= t < c for t in times)
    gained = sum(2**j for j, t in enumerate(times) if c <= t < c0)
    n = 0 if wrong else catch
    end = sum(t >= c for t in errors)
    clocks = (False, False, False)
    if n:
        clocks = freedom(w, int(row["offset"]), "one", mask, row["at5"], c)
    bins.update(
        runs=1, fewer_rounds=changes, fewer_runs=bool(changes),
        before5_changes=sum(x != y for x, y in zip(base["local"][:4], current[:4], strict=True)),
        chosen=int(c <= 24), wrong_run=wrong, earlier=c < c0, later=c > c0,
        new_select=c <= 24 and c0 == 25, dense_dirty=bool(u), dense_hit=u >= c and not wrong,
        dirty=sum(bool(t) for t in times), hit=n, wrong=catch-n,
        gain=gain*(not wrong), loss=loss*(not wrong),
        zero=(c in times and not wrong), lead=sum(max(0, t-c) for t in times)*(not wrong),
        held=25-c, cost=25-c-end, saved=end*(not wrong), missed=len(errors)-end*(not wrong),
        both_free=n*clocks[0], both_still=n*clocks[1], relative_free=n*clocks[2])
    return c, gained


def minimal(masks):
    """All least-cardinality subsets for an improvement. Empty encoded as '-'."""
    if not masks:
        return "-"
    size = min(m.bit_count() for m in masks)
    return ".".join(str(m) for m in sorted(masks) if m.bit_count() == size)


def summarize(files):
    totals = defaultdict(Counter)
    minimum = []
    facts = []
    examples = defaultdict(dict)
    for stage, kind in product(("dev", "test"), ("queue", "cool")):
        label = stage+"_"+kind
        worlds = table(label+"_work")
        original, counts = main_clocks(stage, kind, worlds)
        facts.extend(counts)
        marks = read(files["pulse_"+label+".csv"])
        for i in range(0, len(marks), 16):
            group = marks[i:i+16]
            base = group[0]
            w, o = int(base["world"]), int(base["offset"])
            world = worlds[w]
            gate = world["gate"]
            old = original[w*18+o*6+1]
            assert all(old[key] == base[key] for key in ("local", "literal", "known"))
            results = [assess(m, base, world, totals[stage, kind, gate, j])
                       for j, m in enumerate(group)]
            if gate not in ("A", "B"):
                continue
            c, extra = zip(*results, strict=True)
            if c[-1] >= c[0]:
                continue
            different = [m for m in range(16) if c[m] < c[0]]
            same = [m for m in different if c[m] == c[-1]]
            gains = [minimal([m for m in different if extra[m] & 2**j]) for j in range(4)]
            minimum.append((stage, kind, w, o, c[0], c[-1], extra[-1], minimal(different),
                            minimal(same), *gains))
            example = dict(world=w, offset=o, gate=gate, start=c, gained_bits=extra, U=int(world["U"]),
                           min_earlier=minimal(different), min_equal=minimal(same), by_phase=gains)
            for tag, valid in (("earlier", True), ("hit_gain", extra[-1]),
                               ("multi", all(m.bit_count() > 1 for m in same)),
                               ("new_pick", c[0] == 25)):
                if valid:
                    examples[label].setdefault(tag, example)
    return {
        "pulse_scores.csv": tab("stage machine gate mask "+" ".join(FIELDS),
                                ((*key, *(v[field] for field in FIELDS))
                                 for key, v in sorted(totals.items()))),
        "pulse_minima.csv": tab("stage machine world offset base full gained min_earlier "
                                "min_equal p0 p1 p2 p3", minimum),
        "pulse_examples.json": pretty(examples),
        "conditional.csv": tab("stage machine profile runs_chosen hit both_free "
                               "both_still relative_free", facts),
    }

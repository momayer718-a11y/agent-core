"""Second experiment. Learn where to read each operand. The first experiment is immutable."""

import json
import math
import random
import sys
from fractions import Fraction
from functools import cache
from itertools import product
from typing import NamedTuple

from .study import (
    calibration,
    exact,
    execute,
    feedback,
    fit,
    instrument,
    mutate,
    samples,
    show,
)


class Program(NamedTuple):
    tree: tuple
    scale: str = "raw"
    whole: bool = False


def measure(obj, x, y):
    """Run a frozen program. No labels, fitted examples or feedback are consulted."""
    if obj is None or not (math.isfinite(x) and math.isfinite(y)):
        return None
    try:
        row = instrument(x, y)
        if obj.scale != "raw":
            k = {
                "half": -1,
                "twice": 1,
                "unit_x": -math.frexp(x)[1],
                "unit_y": -math.frexp(y)[1],
                "unit_pair": -math.frexp(max(abs(x), abs(y)))[1],
            }[obj.scale]
            second = instrument(math.ldexp(x, k), math.ldexp(y, k))
            if obj.whole:
                row = second
            else:
                row.update(u=second["x"], v=second["y"], h=second["r"])
        out = execute(obj.tree, row)
        if obj.whole and out is not None:
            out = math.ldexp(out, -k)
        return out if out is not None and math.isfinite(out) and out >= 0 else None
    except OverflowError:
        return None


def splices(tree):
    """For every arithmetic leaf independently, read the first or second instrument."""
    if len(tree) == 1:
        yield tree
        yield ({"x": "u", "y": "v", "r": "h"}[tree[0]],)
    else:
        for left, right in product(splices(tree[-2]), splices(tree[-1])):
            yield (*tree[:-2], left, right)


def proposals(trees, mode):
    scales = ("half", "twice", "unit_x", "unit_y", "unit_pair")
    for tree in trees:
        yield Program(tree)
    if mode == "raw":
        return
    for scale, tree in product(scales, trees):
        yield Program(tree, scale, True)
    if mode == "whole":
        return
    for scale, tree in product(scales, trees):
        for variant in splices(tree):
            if variant != tree:
                yield Program(variant, scale)


def search(trees, mode, rows, judges):
    """Counterexamples eliminate later proposals before a full replay."""
    witnesses = []
    for index, obj in enumerate(proposals(trees, mode), 1):

        def passes(i, obj=obj):
            return judges[i]([measure(obj, *rows[i])])

        if not all(passes(i) for i in witnesses):
            continue
        failure = next((i for i in range(len(rows)) if not passes(i)), None)
        if failure is None:
            return obj, index, witnesses
        witnesses.append(failure)
    return None, index, witnesses


def development():
    initial = calibration()
    probes = list(mutate(initial[0]))
    history = fit(initial, probes)
    trees = [step["tree"] for step in reversed(history) if step["tree"]]
    # The whole prior evaluation corpus is now development material.
    seen = initial + probes + [r for group in samples().values() for r in group]
    rows = [(r["x"], r["y"]) for r in seen]
    cutoff = len(rows)
    for a in (math.ulp(0.0), sys.float_info.min, 1.0, sys.float_info.max):
        for b in (0.0, math.ulp(0.0), 1.0, sys.float_info.max):
            rows.append((a, b))
    return trees, rows, cutoff


@cache
def train():
    trees, rows, cutoff = development()
    judges = [feedback([instrument(x, y)]) for x, y in rows]
    runs = {"frozen": (Program(trees[0]), 1, [])}
    for name, mode, source, n in [
        ("no_new_reading", "raw", trees, len(rows)),
        ("whole", "whole", trees, len(rows)),
        ("last_only", "mix", trees[:1], len(rows)),
        ("no_endpoints", "mix", trees, cutoff),
        ("mixed", "mix", trees, len(rows)),
    ]:
        runs[name] = search(source, mode, rows[:n], judges[:n])
    return runs


def discover():
    return train()["mixed"][0]


def near_overflow(rng):
    """The largest y at a given negative x whose ideal answer rounds to finite."""
    m = sys.float_info.max
    limit = Fraction(m) + Fraction(math.ulp(m)) / 2
    a = rng.uniform(0.125, 0.45) * m
    bound = limit * (limit - 2 * Fraction(a))
    y = math.sqrt(1 - 2 * (a / m)) * m
    while Fraction(y) ** 2 >= bound:
        y = math.nextafter(y, 0.0)
    while Fraction(math.nextafter(y, math.inf)) ** 2 < bound:
        y = math.nextafter(y, math.inf)
    return -a, y


def unseen(seed=920341, n=96):
    """Fixed transfer suite. Never accessed by train or discover."""
    rng = random.Random(seed)
    m = sys.float_info.max
    groups = {
        key: []
        for key in (
            "ordinary",
            "thin",
            "tiny_output",
            "radius_overflow",
            "small_pair",
            "axis",
            "wide",
            "rounding_boundary",
        )
    }
    for _ in range(n):
        x = math.ldexp(rng.uniform(0.5, 1.0), rng.randint(-900, 900))
        y = math.ldexp(rng.uniform(0.5, 1.0), rng.randint(-1000, 1000))
        sign = rng.choice((-1, 1))
        groups["ordinary"].append((sign * x, x * rng.uniform(-3, 3)))
        groups["thin"].append((x, sign * math.ldexp(x, -rng.randint(28, 250))))
        groups["tiny_output"].append(
            (
                rng.uniform(0.51, 1.0) * m,
                sign * math.ldexp(rng.uniform(0.5, 1.0), -rng.randint(0, 22)),
            )
        )
        groups["radius_overflow"].append(
            (rng.uniform(0.8, 1.0) * m, sign * rng.uniform(0.8, 1.0) * m)
        )
        groups["small_pair"].append(
            (
                sign * math.ulp(0.0) * rng.randint(1, 2**36),
                math.ulp(0.0) * rng.randint(1, 2**36),
            )
        )
        groups["axis"].append((sign * x, 0.0))
        groups["wide"].append((x, sign * y))
        groups["rounding_boundary"].append(near_overflow(rng))
    return groups


def nearest(row, z):
    """Secondary post-hoc audit. Check the rounding cell, including ties to even."""
    if z is None or not math.isfinite(z) or z < 0:
        return False
    x, y, v = map(Fraction, (row["x"], row["y"], z))
    unit = Fraction(math.ulp(z))
    low = x + (Fraction(math.nextafter(z, -math.inf)) + v) / 2
    high = x + v + unit / 2
    distance = x * x + y * y
    if v / unit % 2 == 0:
        return high >= 0 and max(0, low) ** 2 <= distance <= high**2
    return high > 0 and (low < 0 or low**2 < distance) and distance < high**2


def audit(obj, groups, judge=exact):
    return {
        name: [judge(instrument(x, y), measure(obj, x, y)) for x, y in group]
        for name, group in groups.items()
    }


def study():
    runs = train()
    groups = unseen()
    previous = audit(runs["frozen"][0], groups)
    result = {}
    for name, (obj, count, failed) in runs.items():
        item = {"examined": count, "witnesses": failed, "program": None}
        if obj:
            item.update(program=show(obj.tree), scale=obj.scale, whole=obj.whole)
            scores = audit(obj, groups)
            item["blind_passed"] = {k: sum(v) for k, v in scores.items()}
            item["lost"] = sum(
                a and not b for k in groups for a, b in zip(previous[k], scores[k])
            )
            item["gained"] = sum(
                b and not a for k in groups for a, b in zip(previous[k], scores[k])
            )
            item["prior_passed"] = {
                k: sum(exact(r, measure(obj, r["x"], r["y"])) for r in g)
                for k, g in samples().items()
            }
        result[name] = item
    before = audit(runs["frozen"][0], groups, nearest)
    after = audit(runs["mixed"][0], groups, nearest)
    stricter = {
        "before": sum(map(sum, before.values())),
        "after": sum(map(sum, after.values())),
        "lost": {
            k: sum(a and not b for a, b in zip(before[k], after[k])) for k in groups
        },
    }
    return {
        "runs": result,
        "n_per_group": len(groups["ordinary"]),
        "posthoc_nearest": stricter,
    }


if __name__ == "__main__":
    print(json.dumps(study(), indent=2, sort_keys=True, allow_nan=False))

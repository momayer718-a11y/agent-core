"""Synthesize a small measurement program from pass bits. No external services."""

import json
import math
import operator
import random
import sys
from decimal import Decimal, localcontext
from fractions import Fraction
from functools import cache
from itertools import permutations, product

OPS = {"+": operator.add, "-": operator.sub, "*": operator.mul, "/": operator.truediv}
SENSORS = ("x", "y", "r")
TESTS = {"<": operator.lt, "==": operator.eq}


def instrument(x, y):
    return {"x": float(x), "y": float(y), "r": math.hypot(x, y), "0": 0.0}


def label(row):
    """Private training oracle. No label or residual is returned to the solver."""
    with localcontext() as ctx:
        ctx.prec = 1500
        x, y = Decimal(row["x"]), Decimal(row["y"])
        return float((x * x + y * y).sqrt() - x)


def feedback(rows):
    targets = list(map(label, rows))

    def accept(values):
        return sum(
            1 << i
            for i, (v, goal) in enumerate(zip(values, targets, strict=True))
            if v is not None and v >= 0 and abs(v - goal) <= 3 * math.ulp(goal)
        )

    return accept


def combine(op, a, b):
    if a is None or b is None or (op == "/" and not b):
        return None
    value = OPS[op](a, b)
    return value if math.isfinite(value) else None


def execute(tree, row):
    if len(tree) == 1:
        return row[tree[0]]
    if tree[0] == "if":
        _, (op, i, j), left, right = tree
        return execute(left if TESTS[op](row[i], row[j]) else right, row)
    op, a, b = tree
    return combine(op, execute(a, row), execute(b, row))


def show(tree):
    if len(tree) == 1:
        return tree[0]
    if tree[0] == "if":
        _, (op, i, j), left, right = tree
        return f"if {i} {op} {j} then {show(left)} else {show(right)}"
    op, a, b = tree
    return f"({show(a)} {op} {show(b)})"


def synthesize(rows, accept, *, operators=tuple(OPS), depth_limit=1, limit=3):
    """Bottom up search with observational equivalence on the current examples."""
    levels = [{tuple(row[k] for row in rows): (0, (k,)) for k in SENSORS}]
    best = {}  # exact pass mask -> cheapest complete expression
    full = (1 << len(rows)) - 1
    for size in range(limit + 1):
        if size:
            layer = {}
            for n in range(size):
                for a, (da, ta) in levels[n].items():
                    for b, (db, tb) in levels[size - 1 - n].items():
                        for op in operators:
                            if op in ("+", "*") and ta > tb:
                                continue
                            out = tuple(combine(op, x, y) for x, y in zip(a, b))
                            term = max(da, db) + 1, (op, ta, tb)
                            if out not in layer or term < layer[out]:
                                layer[out] = term
            levels.append(layer)
        for values, (depth, tree) in levels[size].items():
            mask = accept(values)
            key = size, depth, tree
            if mask not in best or key < best[mask]:
                best[mask] = key
        if full in best:
            break

    tests = {}
    for op, compare in TESTS.items():
        for i, j in permutations((*SENSORS, "0"), 2):
            tests[op, i, j] = sum(
                1 << k for k, row in enumerate(rows) if compare(row[i], row[j])
            )

    @cache
    def cover(target, depth):
        answer = min((t for m, t in best.items() if m & target == target), default=None)
        if answer or not depth:
            return answer
        for predicate, passed in tests.items():
            yes = target & passed
            no = target ^ yes
            if not yes or not no:
                continue
            a, b = cover(yes, depth - 1), cover(no, depth - 1)
            if a and b:
                key = (
                    a[0] + b[0] + 2,
                    max(a[1], b[1]) + 1,
                    ("if", predicate, a[2], b[2]),
                )
                if not answer or key < answer:
                    answer = key
        return answer

    answer = cover(full, depth_limit)
    return (answer[2] if answer else None), sum(map(len, levels))


def exact(row, prediction):
    """Blind test. Bound the squared distance using exact rationals and no square root."""
    if prediction is None or not math.isfinite(prediction) or prediction < 0:
        return False
    x, y, z = map(Fraction, (row["x"], row["y"], prediction))
    tol = 4 * Fraction(math.ulp(prediction))
    lo, hi = x + z - tol, x + z + tol
    return hi >= 0 and max(0, lo) ** 2 <= x * x + y * y <= hi**2


def calibration():
    return [instrument(x, y) for x, y in [(3, 4), (4, -3), (5, 12), (15, 8), (8, 15)]]


def mutate(seed):
    """Vary one or both exponents, reflect each sign. No access to the target."""
    x, y = seed["x"], seed["y"]
    seen = set()
    for step in [0] + [s * 2**n for n in range(10) for s in (-1, 1)]:
        for i, j in ((step, 0), (0, step), (step, step)):
            for u, v in product((1, -1), repeat=2):
                xy = math.ldexp(u * x, i), math.ldexp(v * y, j)
                if xy not in seen:
                    seen.add(xy)
                    yield instrument(*xy)
    yield instrument(math.ldexp(math.frexp(x)[0], sys.float_info.max_exp), y)
    yield instrument(x, 0)


def fit(
    rows, probes, *, replay=True, ladder=((3, 1), (4, 1), (4, 2)), operators=tuple(OPS)
):
    rows, trace, start = list(rows), [], 0
    checks = [feedback([row]) for row in probes]
    for limit, depth in ladder:
        while True:
            tree, count = synthesize(
                rows,
                feedback(rows),
                limit=limit,
                depth_limit=depth,
                operators=operators,
            )
            step = {
                "rows": len(rows),
                "vectors": count,
                "grammar": [limit, depth],
                "tree": tree,
            }
            trace.append(step)
            if tree is None:
                break
            failure = next(
                (
                    i
                    for i in range(start, len(probes))
                    if not checks[i]([execute(tree, probes[i])])
                ),
                None,
            )
            if failure is None:
                return trace
            row = probes[failure]
            step["failure"] = [failure, row["x"].hex(), row["y"].hex()]
            rows.append(row)
            if not replay:
                start = failure + 1
    return trace


def samples(seed=101, n=64):
    rng = random.Random(seed)
    groups = {}
    for name in (
        "ordinary",
        "thin",
        "rescaled",
        "reversed",
        "upper_edge",
        "axis",
        "tiny_output",
    ):
        rows = []
        for _ in range(n):
            power = rng.randint(-40, 40)
            gap = rng.randint(30, 100)
            if name == "ordinary":
                gap = rng.randint(-3, 1)
            if name == "rescaled":
                power = rng.choice((-1, 1)) * rng.randint(650, 850)
            if name in ("upper_edge", "tiny_output"):
                power = 1023
            x = math.ldexp(rng.uniform(1, 1.8), power)
            y = math.ldexp(rng.uniform(1, 1.8), power - gap) * rng.choice((-1, 1))
            if name == "tiny_output":
                y = math.copysign(rng.uniform(0.25, 0.5), y)
            if name == "axis":
                y = 0.0
            rows.append(instrument(-x if name == "reversed" else x, y))
        groups[name] = rows
    return groups


def study():
    initial = calibration()
    probes = list(mutate(initial[0]))
    runs = {
        "replay": fit(initial, probes),
        "once": fit(initial, probes, replay=False),
        "no_branch": fit(initial, probes, ladder=((3, 0),)),
        "no_division": fit(
            initial, probes, ladder=((3, 1),), operators=("+", "-", "*")
        ),
        "reverse_main": fit(initial, probes[-3::-1], ladder=((3, 1),)),
    }
    # Freeze all proposals before the independent audit. Never feed the scores back.
    groups = samples()
    judge = feedback(probes)
    for trace in runs.values():
        for step in trace:
            tree = step.pop("tree")
            step["program"] = show(tree) if tree else None
            if tree:
                step["probe_passed"] = judge(
                    [execute(tree, row) for row in probes]
                ).bit_count()
                step["blind_passed"] = {
                    k: sum(exact(row, execute(tree, row)) for row in group)
                    for k, group in groups.items()
                }
    return {
        "probe_count": len(probes),
        "n_per_group": len(groups["ordinary"]),
        "runs": runs,
    }


if __name__ == "__main__":
    print(
        json.dumps(
            study(), ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False
        )
    )

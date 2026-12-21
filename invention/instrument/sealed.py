"""Additional stress cases fixed before receiving the second-generation solver.

No probe results from this module are available to either solver during fitting.
The supervisor computes a high precision target for these already rounded inputs.
"""

import json
import math
import random
from decimal import Decimal, localcontext

from . import study


def bank(seed=780543):
    rng = random.Random(seed)

    def sample(e):
        return math.ldexp(rng.uniform(0.51, 0.99), e)

    for i in range(64):
        sign = (-1) ** i
        e = rng.randint(954, 1023)
        yield "thin_high", sample(e), sign * sample((e - rng.randint(1030, 1068)) // 2)
        yield "limit", sample(1024), sign * sample(rng.randint(380, 996))
        yield (
            "tiny_pair",
            sample(rng.randint(-1060, -1020)),
            sign * sample(rng.randint(-1060, -1020)),
        )
        yield (
            "opposite",
            -sample(rng.randint(-800, 1022)),
            sign * sample(rng.randint(-830, 997)),
        )
        yield "moderate", sample(4), sign * sample(rng.randint(-42, 13))
        yield (
            "near_vertical",
            sample(rng.randint(-1020, -400)),
            sign * sample(rng.randint(432, 1023)),
        )
        yield (
            "rounds_to_zero",
            sample(rng.randint(600, 1021)),
            sign * sample(rng.randint(-1004, -720)),
        )
        yield (
            "axis",
            (sample(1024) if i % 2 else 0.0),
            (0.0 if i % 2 else sign * sample(-997)),
        )


def exact_target(x, y):
    with localcontext() as ctx:
        ctx.prec = 1800
        a, b = Decimal(x), Decimal(y)
        return float((a * a + b * b).sqrt() - a)


def accepts(target, value):
    return (
        value is not None
        and math.isfinite(value)
        and value >= 0
        and abs(target - value) <= 3 * math.ulp(target)
    )


def analytic(x, y):
    # A supervisor's hand-written numerical control, not given to the solver.
    r = math.hypot(x, y)
    if x <= 0:
        return r - x
    return (abs(y) * (abs(y) / r)) / (1 + x / r)


def examine(procedures):
    scores = {}
    disagreement = {name: 0 for name in procedures}
    for name, x, y in bank():
        row = study.instrument(x, y)
        truth = exact_target(x, y)
        if not math.isfinite(truth):
            raise AssertionError("unrepresentable expected output")
        here = scores.setdefault(name, {"n": 0, **dict.fromkeys(procedures, 0)})
        here["n"] += 1
        for strategy, f in procedures.items():
            guess = f(x, y)
            accepted = accepts(truth, guess)
            here[strategy] += int(accepted)
            disagreement[strategy] += int(study.exact(row, guess) != accepted)
    return {"slices": scores, "different_tolerances_change_pass": disagreement}


def initial():
    rows = study.calibration()
    # Use the same sensor and program learner as the initial study.
    probes = list(study.mutate(rows[0]))
    learned = study.fit(rows, probes)[-1]["tree"]
    return {
        "direct": lambda x, y: math.hypot(x, y) - x,
        "learned": lambda x, y: study.execute(learned, study.instrument(x, y)),
        "hand": analytic,
    }


def run():
    from .followup import development, discover, measure, unseen

    _, trained, _ = development()
    data = {(x, y) for _, x, y in bank()}
    previous = set(trained).union(*(set(g) for g in unseen().values()))
    if len(data) != 512 or data & previous:
        raise AssertionError("contaminated")
    obj = discover()
    return examine({**initial(), "recombined": lambda x, y: measure(obj, x, y)})


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, indent=2))

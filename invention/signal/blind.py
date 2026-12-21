"""Freeze proposals, then score each of them against a separate examiner."""

import json
from collections import Counter

from ..field.study import tally
from . import forge, prism, prism_v2, wave, wave_v2
from .channel import permitted
from .later import TESTS, unseen
from .other import OTHER, answer, bank, truth
from .plan import archive, fresh
from .route import collect


def synthesis(history, forbidden, law, teacher, mode):
    asked = []
    live = True

    def ask(t, f):
        if not live or not permitted(t, f) or len(asked) >= 24 or (t, f) in forbidden:
            raise ValueError("invalid consultation")
        asked.append((t, f))
        return teacher(t, f, law)

    p, path = forge.learn(history, ask, mode=mode)
    live = False
    info = {
        "calls": len(asked),
        "source": p[0] if p else None,
        "program": p,
        "trace": path,
    }
    return forge.deploy(p), info


def run(laws, rows, teacher, grader, *, reference=True):
    rows = tuple(rows)
    history = archive()
    forbidden = set(rows)
    if (
        not all(permitted(t, f) for t, f in rows)
        or set((x, f) for x, f, _ in history) & forbidden
        or len(forbidden) != len(rows)
    ):
        raise AssertionError("invalid holdout")
    result = {}
    totals = {}
    for law in laws:
        if not all(teacher(t, f, law) == grader(t, f, law) == y for t, f, y in history):
            raise AssertionError("inconsistent archive")
        keep = {}
        if reference:
            for name, old, new in (("wave", wave, wave_v2), ("prism", prism, prism_v2)):
                for mode in ("old", "new", "room", "fixed"):
                    predict, info = collect(
                        history, forbidden, law, old, new, mode, judge=teacher
                    )
                    keep[name + "-" + mode] = ([predict(t, f) for t, f in rows], info)
        for mode in ("tree", "greedy", "random"):
            predict, info = synthesis(history, forbidden, law, teacher, mode)
            keep[mode] = ([predict(t, f) for t, f in rows], info)
        expected = [grader(t, f, law) for t, f in rows]
        if any(
            type(y) is not bool or teacher(t, f, law) is not y
            for (t, f), y in zip(rows, expected, strict=True)
        ):
            raise AssertionError("answer mismatch")
        report = {}
        for name, (ys, info) in keep.items():
            if any(y is not None and type(y) is not bool for y in ys):
                raise ValueError("invalid answer")
            score = tally(ys, expected)
            report[name] = {**info, **score}
            totals.setdefault(name, Counter()).update(score)
        result[law] = report
    return {"n": len(rows), "totals": totals, "worlds": result}


def regression():
    return run(TESTS + OTHER, bank(), answer, truth, reference=False)


def independent():
    from .arena import LAWS, cases, judge
    from .crossgrade import check

    rows = tuple(cases())
    if (
        len(LAWS) != len(set(LAWS))
        or len(LAWS) != 8
        or len(rows) < 1000
        or set(rows) & set(fresh() + unseen() + bank())
    ):
        raise AssertionError("not a fresh trial")
    return run(LAWS, rows, judge, check)


if __name__ == "__main__":
    print(
        json.dumps(
            {"calibration": regression(), "unseen": independent()},
            sort_keys=True,
            indent=2,
        )
    )

"""Ask if a source-side reduction erases a distinction before selecting it."""

import json

from ..field.study import tally
from .aggregate import admit, eligible
from .channel import compile_feature, permitted, read
from .later import TESTS
from .other import OTHER, answer, bank, truth
from .plan import archive


def respects_swaps(history, ask):
    # No future tickets. Construct the contrast using two marked old cases
    # with the same visible event times and opposite decisions.
    seen = {}
    for ticket, flags, y in history:
        messages = [x for x in flags if x is not None]
        if len(messages) != 1:
            continue
        if (ticket, not y) in seen:
            a, b = messages[0], seen[ticket, not y]
            t = (29, (("C", 12), ("A", 17), ("A", 20)))
            return ask(t, (None, a, b)) == ask(t, (None, b, a))
        seen[ticket, y] = messages[0]
    raise ValueError("no matched observations")


def collect(history, forbidden, law, old, new, mode, judge=answer):
    left = 26 if mode == "room" else 24
    trace = []
    live = True

    def ask(t, f):
        if not live or not permitted(t, f) or (t, f) in forbidden:
            raise ValueError("outside scope")
        if len(trace) >= left:
            return None
        y = judge(t, f, law)
        trace.append((t, f, y))
        return y

    if mode in ("room", "fixed"):
        aggregate = respects_swaps(history, ask)
    else:
        aggregate = mode == "new"
    source = new if aggregate else old
    expr, predict = source.learn(history, ask)
    live = False
    if aggregate:
        fn, _ = admit(expr)

        def apply(t, f):
            return predict(t, fn(eligible(t, f)))
    else:
        select = compile_feature(expr)

        def apply(t, f):
            return predict(t, read(f, select))

    return apply, {"choice": "new" if aggregate else "old", "calls": len(trace)}


def run():
    from . import prism, prism_v2, wave, wave_v2

    roles = {"wave": (wave, wave_v2), "prism": (prism, prism_v2)}
    history = archive()
    rows = bank()
    forbidden = set(rows)
    outcomes = {}
    for law in (*TESTS, *OTHER):
        if not all(answer(t, f, law) == y for t, f, y in history):
            raise AssertionError("wrong authority")
        locked = {}
        for role, (a, b) in roles.items():
            for mode in ("old", "new", "fixed", "room"):
                apply, info = collect(history, forbidden, law, a, b, mode)
                ys = [apply(t, f) for t, f in rows]
                if any(y is not None and type(y) is not bool for y in ys):
                    raise AssertionError("invalid reply")
                locked[role, mode] = (ys, info)
        labels = [truth(t, f, law) for t, f in rows]
        if any(answer(t, f, law) != y for (t, f), y in zip(rows, labels, strict=True)):
            raise AssertionError("grading mismatch")
        report = {role: {} for role in roles}
        for (role, mode), (ys, info) in locked.items():
            report[role][mode] = {**info, **tally(ys, labels)}
        outcomes[law] = report
    return {"count": len(rows), "runs": outcomes}


if __name__ == "__main__":
    print(json.dumps(run(), sort_keys=True, indent=2))

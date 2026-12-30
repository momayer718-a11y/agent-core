"""Frozen second pass. No study runs at import time."""

from collections import defaultdict
from panels import produce
from press import development, generate, simulate, visible
from record import costs, elapsed, first_index, fork, row, table
from revision import decide, no_preparation, no_transition
from rule import decide as original


def reserved():
    return generate("H", ((20, 23), (4, 6), (1, 2, 4), (0, 1, 2, 3),
                          (0, 1, 2, 3), (0, 1), (0, 2), (7, 11),
                          ("zero", "edge", "long")))


def ablation(pair, boards, ref):
    t = pair.event+2
    pre = slice(4, 6)
    habit = passive = intact = True
    sound = True
    for side, (run, comp) in enumerate(zip(boards, ref)):
        for drive, move in (("a", 1), ("b", 0)):
            seq = getattr(run, drive)
            fast = getattr(comp["now"], drive)
            hold = getattr(comp["keep"], drive)
            if any(x != y for x, y in zip(seq[:t], hold[:t])):
                raise ArithmeticError("control affected the learning period")
            habit &= (all(x[1] == move for x in seq[pre])
                      and costs(seq[pre])[0] < costs(fast[pre])[0])
            passive &= all(x[1] == move for x in seq[4:t])
            sound &= all(x <= y for x, y in zip(costs(seq[t:]), costs(hold[t:])))
            if side == 1:
                intact &= all(elapsed(x) <= elapsed(y) for x, y in zip(seq[t:], hold[t:]))
                if drive == "a":
                    sound &= costs(seq[t:])[0] < costs(hold[t:])[0]
    stay, away = (v.a for v in boards)
    footprint = first_index(visible(stay[:i], x[0]) != visible(away[:i], y[0])
                            for i, (x, y) in enumerate(zip(stay, away)))
    wrong = any(x[1] == 0 for x in stay[t:])
    retired = all(x[1] == 0 for x in away[t+1:])
    preferred = []
    for j, c in enumerate(ref):
        trial, alternative = (c["quit"], c["keep"]) if j else (c["keep"], c["quit"])
        a, b = costs(trial.a[t:]), costs(trial.b[t:])
        x, y = costs(alternative.a[t:]), costs(alternative.b[t:])
        preferred.append(a[0] < x[0] and (j or b[0] < y[0]) and
                         all(v <= u for v, u in zip(a+b, x+y)))
    success = all((habit, passive, *preferred, not wrong, retired, sound, intact))
    return dict(pair=pair.key, habit=int(habit), passive=int(passive),
                need=int(preferred[0]), free=int(preferred[1]), visible=footprint,
                choice=fork(stay, away), wrong=int(wrong), retired=int(retired),
                no_worse=int(sound), intact=int(intact), success=int(success))


def extra(label, grid, size, standard):
    """Save only new evidence. Require byte identity before sharing any controls."""
    prefix = label + "_guard"
    output = produce(prefix, grid(), size, decide)
    for item in ("settings", "now", "keep", "quit", "plain"):
        if output.pop(prefix + "_" + item + ".csv") != standard[label + "_" + item + ".csv"]:
            raise ArithmeticError("shared comparison changed")
    controls = defaultdict(list)
    for pair in grid():
        ref = [dict(now=simulate(pair, side, original, "now"),
                    keep=simulate(pair, side, original, "keep"),
                    quit=simulate(pair, side, original, "quit")) for side in (0, 1)]
        for name, rule in (("constant", no_transition), ("proxy", no_preparation)):
            boards = []
            for j, comp in enumerate(ref):
                run = simulate(pair, j, rule)
                controls[name].append(row(pair, j, run, comp["keep"]))
                boards.append(run)
            controls[name + "_pairs"].append(ablation(pair, boards, ref))
    output.update({label + "_" + k + ".csv": table(v) for k, v in controls.items()})
    return output


def rescore(standard):
    return extra("dev", development, 1152, standard)


def holdout():
    saved = produce("hold", reserved(), 4608, original)
    saved.update(extra("hold", reserved, 4608, saved))
    return saved

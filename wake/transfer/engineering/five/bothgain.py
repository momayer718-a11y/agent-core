"""Compare per-party duration, worst duration and late count without pooling."""

import re

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_FIELDS = frozenset(("total", "worst", "late"))


def _validate(stats):
    if type(stats) is not dict or len(stats) < 2:
        raise ValueError("expected statistics for at least two parties")
    for side, row in stats.items():
        if type(side) is not str or not _ID.fullmatch(side):
            raise ValueError("invalid party ID")
        if (type(row) is not dict or any(type(k) is not str for k in row)
                or row.keys() != _FIELDS):
            raise ValueError("expected exactly total, worst and late")
        if any(type(n) is not int or n < 0 for n in row.values()):
            raise ValueError("statistics must be nonnegative integers")
        if row["worst"] > row["total"]:
            raise ValueError("worst exceeds total")


def judge(base: dict, trial: dict) -> dict:
    """Classify each party. Only a strict total reduction can earn a gain.

    An increase in any metric counts as harm. Net time saved is signed
    and cannot compensate for another party's loss in the joint verdict.
    """
    _validate(base)
    _validate(trial)
    if base.keys() != trial.keys():
        raise ValueError("parties differ")
    better, harmed, neutral = [], [], []
    net = 0
    for side in sorted(base):
        old = base[side]
        new = trial[side]
        saved = old["total"] - new["total"]
        net += saved
        if saved < 0 or new["worst"] > old["worst"] or new["late"] > old["late"]:
            harmed.append(side)
        elif saved > 0:
            better.append(side)
        else:
            neutral.append(side)
    return {"better": better, "harmed": harmed, "neutral": neutral,
            "joint": len(better) == len(base), "net": net}

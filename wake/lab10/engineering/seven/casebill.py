"""Account for paired times without allowing one loss to hide in a net gain."""

import re


_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_FIELDS = frozenset(("id", "side", "base", "trial", "limit"))
_MAX = (1 << 63) - 1


def cost(rows: list) -> dict:
    """Return trial minus base. A single slower job takes priority over all gains."""
    if type(rows) is not list:
        raise ValueError("expected a list of paired jobs")

    seen = set()
    change = 0
    slower, faster = [], []
    amounts = {}
    for row in rows:
        if (type(row) is not dict or len(row) != len(_FIELDS)
                or any(type(k) is not str for k in row) or row.keys() != _FIELDS):
            raise ValueError("incorrect job fields")
        job, side = row["id"], row["side"]
        for name in (job, side):
            if type(name) is not str or _ID.fullmatch(name) is None:
                raise ValueError("invalid job or side identifier")
        if job in seen:
            raise ValueError("duplicate job identifier")
        seen.add(job)
        old, new, limit = row["base"], row["trial"], row["limit"]
        for value in (old, new, limit):
            if type(value) is not int or not 0 <= value <= _MAX:
                raise ValueError("invalid duration or limit")

        delta = new - old
        change += delta
        if delta > 0:
            slower.append(job)
        elif delta < 0:
            faster.append(job)

        total, peak_old, peak_new, late = amounts.get(side, (0, 0, 0, 0))
        amounts[side] = (total + delta, max(peak_old, old), max(peak_new, new),
                         late + (new > limit) - (old > limit))

    sides = {side: {"change": total, "worst": peak_new - peak_old, "late": late}
             for side, (total, peak_old, peak_new, late) in amounts.items()}
    return {"label": "harm" if slower else "gain" if faster else "flat",
            "change": change, "slower": slower, "faster": faster, "sides": sides}

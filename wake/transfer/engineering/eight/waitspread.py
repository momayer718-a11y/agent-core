"""Worst excess over the fastest declared action in each setting."""

import re


_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_LIMIT = (1 << 63) - 1


def _record(name, seen):
    if type(name) is not str or not _ID.fullmatch(name) or name in seen:
        raise ValueError("invalid or duplicate ID")
    seen.add(name)


def regrets(actions, rows):
    """Keep all minimax ties and all witnesses, each in input order."""
    if type(actions) is not list or not actions:
        raise ValueError("expected a nonempty action list")
    seen = set()
    for name in actions:
        _record(name, seen)
    if type(rows) is not list:
        raise ValueError("expected a list of settings")
    if not rows:
        return {"best": [], "scores": []}

    seen = set()
    width = len(actions)
    worst = [-1] * width
    where = [[] for _ in actions]
    for row in rows:
        if (type(row) is not dict or any(type(k) is not str for k in row)
                or row.keys() != {"id", "costs"}):
            raise ValueError("expected id and costs")
        name, costs = row["id"], row["costs"]
        _record(name, seen)
        if type(costs) is not list or len(costs) != width:
            raise ValueError("one cost required per action")
        if any(type(n) is not int or not 0 <= n <= _LIMIT for n in costs):
            raise ValueError("invalid cost")
        fastest = min(costs)
        for column, n in enumerate(costs):
            excess = n - fastest
            if excess > worst[column]:
                worst[column] = excess
                where[column] = [name]
            elif excess == worst[column]:
                where[column].append(name)

    least = min(worst)
    return {
        "best": [a for a, value in zip(actions, worst) if value == least],
        "scores": [{"id": a, "worst": value, "where": settings}
                   for a, value, settings in zip(actions, worst, where)],
    }

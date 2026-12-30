"""Compare declared action costs job by job. This module does not choose an action."""

import re


_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_KEYS = frozenset(("id", "costs"))
_MAX = (1 << 63) - 1


def _register(value, seen):
    if type(value) is not str or _ID.fullmatch(value) is None or value in seen:
        raise ValueError("invalid or repeated identifier")
    seen.add(value)


def front(jobs: list, rows: list) -> dict:
    """Return the nondominated IDs and every ordered pair in input order.

    Lower costs are better. An improvement must be strict on at least one
    job and weak on every job. Equal vectors remain distinct alternatives.
    """
    if type(jobs) is not list or not jobs or type(rows) is not list:
        raise ValueError("expected nonempty jobs and a list of actions")
    job_ids = set()
    for job in jobs:
        _register(job, job_ids)

    action_ids = set()
    for row in rows:
        if (type(row) is not dict or len(row) != 2 or any(type(k) is not str for k in row)
                or row.keys() != _KEYS):
            raise ValueError("expected exactly id and costs")
        _register(row["id"], action_ids)
        costs = row["costs"]
        if type(costs) is not list or len(costs) != len(jobs):
            raise ValueError("one duration per job is required")
        if any(type(x) is not int or not 0 <= x <= _MAX for x in costs):
            raise ValueError("invalid duration")

    best, pairs = [], []
    for base in rows:
        dominated = False
        for trial in rows:
            if trial is base:
                continue
            faster, slower = [], []
            for job, old, new in zip(jobs, base["costs"], trial["costs"]):
                if new < old:
                    faster.append(job)
                elif new > old:
                    slower.append(job)
            if faster and not slower:
                dominated = True
            pairs.append({"base": base["id"], "trial": trial["id"],
                          "faster": faster, "slower": slower})
        if not dominated:
            best.append(base["id"])
    return {"front": best, "pairs": pairs}

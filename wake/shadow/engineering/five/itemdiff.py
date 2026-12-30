"""Compare two complete sets of elapsed times against one job list."""

import re


_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_LIMIT = (1 << 63) - 1


def _identifier(value):
    if type(value) is not str or _ID.fullmatch(value) is None:
        raise ValueError("invalid identifier")


def _time(value, minimum=0):
    if type(value) is not int or not minimum <= value <= _LIMIT:
        raise ValueError("invalid time or duration")


def _mapping(rows):
    if type(rows) is not dict:
        raise ValueError("expected a dictionary")
    for key in rows:
        _identifier(key)


def changes(jobs: dict, base: dict, trial: dict) -> dict:
    """Return trial minus base by job, with gross savings and losses by side.

    Durations must already include all elapsed time since original arrival.
    Lists use ID order. The first loss uses arrival time and then job ID.
    The result describes costs only and grants no authority to act.
    """
    for rows in (jobs, base, trial):
        _mapping(rows)
    if base.keys() != jobs.keys() or trial.keys() != jobs.keys():
        raise ValueError("both duration maps must cover exactly the given jobs")

    delta, sides = {}, {}
    for job in sorted(jobs):
        row = jobs[job]
        if type(row) is not list or len(row) != 4:
            raise ValueError("expected [side, arrival, service, deadline]")
        side, arrival, service, deadline = row
        _identifier(side)
        _time(arrival)
        _time(service, 1)
        _time(deadline)
        _time(base[job], service)
        _time(trial[job], service)

        diff = trial[job] - base[job]
        delta[job] = diff
        if side not in sides:
            sides[side] = {"saved": 0, "lost": 0, "slower": [], "faster": [], "first": None}
        group = sides[side]
        if diff > 0:
            group["lost"] += diff
            group["slower"].append(job)
            first = group["first"]
            # Equal arrival keeps the smaller ID already visited.
            if first is None or arrival < jobs[first][1]:
                group["first"] = job
        elif diff < 0:
            group["saved"] -= diff
            group["faster"].append(job)

    return {"delta": delta, "sides": {side: sides[side] for side in sorted(sides)}}

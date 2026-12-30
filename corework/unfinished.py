"""Lower bounds for an original workload with incomplete completion evidence."""

import re

__all__ = ["bounds"]

_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_MAX = (1 << 63) - 1


def _identifier(value):
    return type(value) is str and _ID.fullmatch(value) is not None


def _time(value):
    return type(value) is int and 0 <= value <= _MAX


def bounds(jobs: dict, times: dict, before: int) -> dict:
    """Charge known work from arrival and all missing work at least its service.

    A missing receipt says nothing about whether the job has already finished.
    This includes jobs not yet due to arrive. The cutoff excludes its own tick.
    """
    if type(jobs) is not dict or type(times) is not dict or not _time(before):
        raise ValueError("expected two objects and a valid cutoff")
    for key in times:
        if not _identifier(key) or key not in jobs:
            raise ValueError("invalid or unknown receipt ID")
    if not all(_identifier(key) for key in jobs):
        raise ValueError("invalid job ID")

    missing, future = [], []
    floor, late = {}, {}
    for key in sorted(jobs):
        row = jobs[key]
        if type(row) is not list or len(row) != 4:
            raise ValueError("expected four job fields")
        side, arrived, need, limit = row
        if (not _identifier(side) or not _time(arrived) or not _time(need)
                or need == 0 or not _time(limit)):
            raise ValueError("invalid job fields")

        if key in times:
            stamp = times[key]
            if type(stamp) is not list or len(stamp) != 3 or not all(map(_time, stamp)):
                raise ValueError("expected three valid times")
            offered, started, finished = stamp
            if not arrived <= offered <= started < finished < before or finished - started != need:
                raise ValueError("inconsistent job or receipt time")
            duration = finished - arrived
        else:
            missing.append(key)
            if arrived >= before:
                future.append(key)
            duration = need
        floor[side] = floor.get(side, 0) + duration
        late[side] = late.get(side, 0) + int(duration > limit)

    return {"missing": missing, "floor": dict(sorted(floor.items())),
            "late_floor": dict(sorted(late.items())), "future": future}

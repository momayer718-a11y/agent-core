"""End-to-end job timing, including time outside the queue."""

import re


_LIMIT = (1 << 63) - 1
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")


def _identifier(value: object) -> None:
    if type(value) is not str or _NAME.fullmatch(value) is None:
        raise ValueError("invalid identifier")


def _tick(value: object) -> None:
    if type(value) is not int or not 0 <= value <= _LIMIT:
        raise ValueError("invalid tick or duration")


def measure(jobs: dict, times: dict) -> dict:
    """Measure a complete run against the original arrivals and service needs.

    A job row holds [side, arrival, service, limit]. A timing row holds
    [submission, start, completion]. The service interval is half-open.
    A job is late only if completion minus arrival strictly exceeds its limit.
    The function does not assess concurrency, capacity or permission to act.
    """
    if type(jobs) is not dict or type(times) is not dict:
        raise ValueError("expected two dictionaries")
    for mapping in (jobs, times):
        for name in mapping:
            _identifier(name)
    if jobs.keys() != times.keys():
        raise ValueError("job sets differ")

    by_job = {}
    totals = {}
    end = None
    for name in sorted(jobs):
        job, timing = jobs[name], times[name]
        if type(job) is not list or len(job) != 4:
            raise ValueError("invalid job row")
        if type(timing) is not list or len(timing) != 3:
            raise ValueError("invalid timing row")
        side, arrival, need, promise = job
        submission, start, finish = timing
        _identifier(side)
        for n in (arrival, need, promise, submission, start, finish):
            _tick(n)
        if not arrival <= submission <= start < finish:
            raise ValueError("out of order job times")
        service = finish - start
        if need < 1 or service != need:
            raise ValueError("inconsistent service")

        total = finish - arrival
        late = total > promise
        by_job[name] = {"outside": submission - arrival, "queue": start - submission,
                        "service": service, "total": total, "late": late}
        group = totals.setdefault(side, {"total": 0, "worst": 0, "late": 0})
        group["total"] += total
        group["worst"] = max(group["worst"], total)
        group["late"] += int(late)
        if end is None or finish > end:
            end = finish

    return {"by_job": by_job, "by_side": {s: totals[s] for s in sorted(totals)}, "end": end}

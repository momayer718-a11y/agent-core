"""Separate chosen waiting, preparation, processing and receipt latency."""

import re


_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_MAX = (1 << 63) - 1


def parts(rows: dict) -> dict:
    """Account for complete [arrive, wait, send, done, known] records.

    The last column measures work from arrival through completion. Notification
    latency is shown separately and never charged to that column or to end.
    """
    if type(rows) is not dict:
        raise ValueError("expected a dictionary")
    for key in rows:
        if type(key) is not str or _ID.fullmatch(key) is None:
            raise ValueError("invalid job identifier")

    jobs = {}
    total = [0] * 5
    worst = 0
    end = None
    for key in sorted(rows):
        record = rows[key]
        if type(record) is not list or len(record) != 5:
            raise ValueError("expected five entries")
        for value in record:
            if type(value) is not int or not 0 <= value <= _MAX:
                raise ValueError("invalid tick or duration")
        arrive, wait, send, done, known = record
        if not arrive + wait <= send < done <= known:
            raise ValueError("inconsistent timing")

        elapsed = done - arrive
        jobs[key] = [wait, send - arrive - wait, done - send, known - done, elapsed]
        for i, amount in enumerate(jobs[key]):
            total[i] += amount
        worst = max(worst, elapsed)
        if end is None or done > end:
            end = done

    return {"jobs": jobs, "total": total, "worst": worst, "end": end}

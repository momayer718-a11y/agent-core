"""Reconstruct each side's immediate physical observations at original arrival."""

import re


_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}")
_MAX = (1 << 63) - 1


def _name(value):
    if type(value) is not str or _ID.fullmatch(value) is None:
        raise ValueError("invalid name")


def _times(values):
    for value in values:
        if type(value) is not int or not 0 <= value <= _MAX:
            raise ValueError("invalid time or duration")


def prefixes(jobs: dict, times: dict) -> dict[str, dict[str, list[str]]]:
    """List same-side arrivals and completions through each arrival, inclusive.

    Requires complete histories. The order in which external evidence reached
    an auditor has no bearing on these local observations.
    """
    if type(jobs) is not dict or type(times) is not dict or len(jobs) != len(times):
        raise ValueError("expected two dictionaries covering the same jobs")

    groups = {}
    for key, row in jobs.items():
        _name(key)
        if type(row) is not list or len(row) != 4:
            raise ValueError("invalid job shape")
        side, arrival, service, limit = row
        _name(side)
        _times((arrival, service, limit))
        if service == 0:
            raise ValueError("service must be positive")
        groups.setdefault(side, []).append(key)

    for key, row in times.items():
        _name(key)
        if key not in jobs or type(row) is not list or len(row) != 3:
            raise ValueError("unknown job or invalid timing shape")
        _times(row)
        submitted, started, finished = row
        _, arrival, service, _ = jobs[key]
        if not arrival <= submitted <= started or finished - started != service:
            raise ValueError("inconsistent arrival, submission or service")

    result = {}
    for group in groups.values():
        arrivals = sorted(group, key=lambda k: (jobs[k][1], k))
        returns = sorted(group, key=lambda k: (times[k][2], k))
        first = last = done = 0
        while first < len(group):
            tick = jobs[arrivals[first]][1]
            # Advance both boundaries before answering any simultaneous job.
            while last < len(group) and jobs[arrivals[last]][1] == tick:
                last += 1
            while done < len(group) and times[returns[done]][2] <= tick:
                done += 1
            for index in range(first, last):
                result[arrivals[index]] = {"arrived": arrivals[:last],
                                           "returned": returns[:done]}
            first = last
    return {key: result[key] for key in sorted(result)}

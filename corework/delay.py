"""Exact explanations for an empty-start, single-source Boolean delay line."""

import re


def routes(trace: list[dict], max_lag: int) -> list[dict[str, str | int]]:
    """Return every matching resource and lag, in resource then lag order.

    Each trace row has exactly "active" (distinct resource IDs) and "output"
    (a bool). Sources are inactive before time zero. Check only the recorded
    window, even if later output is pending. Only observed IDs are candidates.
    Invalid arguments raise ValueError. A unique match assumes fixed delay,
    complete observations, and one source. It is not proof of causation.
    """
    if type(trace) is not list or not trace:
        raise ValueError("trace must be a nonempty list")
    n = len(trace)
    if type(max_lag) is not int or not 0 <= max_lag < n:
        raise ValueError("max_lag must be an integer in the trace window")

    activations: dict[str, list[int]] = {}
    outputs: list[int] = []
    for tick, row in enumerate(trace):
        if type(row) is not dict or row.keys() != {"active", "output"}:
            raise ValueError("expected exactly active and output")
        if type(row["active"]) is not list or type(row["output"]) is not bool:
            raise ValueError("expected an active list and a Boolean output")
        for name in row["active"]:
            if type(name) is not str or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}", name):
                raise ValueError("invalid resource ID")
            times = activations.setdefault(name, [])
            if times and times[-1] == tick:
                raise ValueError("repeated active resource")
            times.append(tick)
        if row["output"]:
            outputs.append(tick)

    result = []
    count = len(outputs)
    for name in sorted(activations):
        times = activations[name]
        if not outputs:
            # Every activation must shift beyond the last recorded tick.
            for lag in range(n - times[0], max_lag + 1):
                result.append({"resource": name, "lag": lag})
            continue

        # The first true output fixes the only possible lag for this source.
        lag = outputs[0] - times[0]
        if not 0 <= lag <= max_lag or len(times) < count:
            continue
        if len(times) > count and times[count] + lag < n:
            continue
        if all(times[i] + lag == tick for i, tick in enumerate(outputs)):
            result.append({"resource": name, "lag": lag})
    return result

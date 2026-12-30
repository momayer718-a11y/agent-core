"""The only training inputs are ordinary, synchronized histories."""

import json
import sys


def laws():
    for lag in range(3):
        yield (1, 0, lag)
    for period in (2, 3):
        for phase in range(period):
            yield (period, phase, 0)


def project(outputs, rule):
    period, phase, lag = rule
    values = [0] * len(outputs)
    for t, count in enumerate(outputs):
        due = t + lag + (phase - t) % period
        if due < len(values):
            values[due] += int(count)
    return "".join(map(str, values))


def fit(histories):
    candidates = list(laws())
    limit = outstanding = 0
    for row in histories:
        jobs = [t for t, q in enumerate(row["requests"]) if q == "1"]
        ends = [t for t, q in enumerate(row["output"]) if q == "1"]
        for i, (issued, result) in enumerate(zip(jobs, ends, strict=True)):
            limit = max(limit, result - issued)
            for port in ("a", "b"):
                prior = sum(map(int, row[port][:issued]))
                outstanding = max(outstanding, i - prior)
        candidates = [r for r in candidates if project(row["output"], r) == row["a"] == row["b"]]
    if not candidates:
        raise ValueError("no compatible prior rule")
    return dict(deadline=limit, pressure=outstanding, rules=candidates)


if __name__ == "__main__":
    json.dump(fit(json.load(sys.stdin)), sys.stdout, sort_keys=True)

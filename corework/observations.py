"""Optional time-alignment check for a single, contiguous sequence."""

from collections import defaultdict

from .contract import require
from .signals import suggest


def with_previous(traces):
    """Compare current and prior reads for exactly the same output rows.

    Preserve empty steps. Caller supplies chronological order, not arbitrary run
    labels. The result is observational, including any indistinguishable inputs.
    """
    suggest(traces)  # validate all rows, including the two ends
    require(len(traces) >= 2, "at least two consecutive observations are required")
    now = traces[1:]
    prior = [
        {"run": row["run"], "reads": previous["reads"], "changed": row["changed"]}
        for previous, row in zip(traces[:-1], now, strict=True)
    ]
    buckets = defaultdict(list)
    for delay, rows in enumerate((now, prior)):
        positions = defaultdict(list)
        for i, row in enumerate(rows):
            for resource in sorted(set(row["reads"])):
                positions[resource].append(i)
        for resource in sorted(positions):
            buckets[tuple(positions[resource])].append({"lag": delay, "resource": resource})
    aliases = [group for group in buckets.values() if group[0]["lag"] != group[-1]["lag"]]
    return {
        "advisory": True,
        "comparisons": len(now),
        "current": suggest(now),
        "previous": suggest(prior),
        "indistinguishable": aliases,
    }

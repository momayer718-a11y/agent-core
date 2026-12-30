"""Combine both mechanisms without substituting one denominator for another."""

from collections import Counter, defaultdict
from pathlib import Path

from files import read, table


def combined():
    result = []
    for stage in ("dev", "hold"):
        counts = defaultdict(Counter)
        scales = set()
        for row in read(Path(stage + "_scores.csv").read_bytes()):
            scales.add(row["scale"])
            values = {k: int(v) for k, v in row.items() if k not in ("kind", "method", "change", "scale")}
            for condition in ("all", row["change"]):
                counts[condition, row["method"]].update(values)
        scale, = scales
        for (panel, method), c in sorted(counts.items()):
            for i in range(9):
                c.setdefault(f"lead{i}", 0)
            result.append(dict(stage=stage, panel=panel, method=method, scale=scale, **c))
    return {"totals.csv": table(result)}

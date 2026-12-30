"""Fit only on past requests, observed colors and normal clear events."""

import json
import sys


def fit(rows):
    result = {}
    for origin in sorted({row["origin"] for row in rows}):
        palette = {x: set() for x in "ABC"}
        limits = dict.fromkeys("ABC", 0)
        counts = {x: {k: [0, 0] for k in ("00", "01", "10", "11")} for x in "ABC"}
        for row in rows:
            if row["origin"] != origin:
                continue
            busy = set()
            previous = {}
            readings = zip(row["word"], row["colors"], row["clears"], strict=True)
            for t, (query, color, mark) in enumerate(readings):
                palette[query].add(color)
                for i, name in enumerate("ABC"):
                    key = str(int(name in busy)) + str(int(query == name))
                    seen = bool(int(mark) & (1 << i))
                    counts[name][key][int(seen)] += 1
                    if seen:
                        if name in previous:
                            limits[name] = max(limits[name], t - previous[name])
                        previous[name] = t
                        busy.discard(name)
                    elif name == query:
                        busy.add(name)
        if min(limits.values()) < 1:
            raise ValueError("missing completed interval")
        result[origin] = {
            "colors": {x: next(iter(v)) if len(v) == 1 else "?" for x, v in palette.items()},
            "intervals": limits, "counts": counts,
            "expected": {x: sorted(k for k, (no, yes) in group.items() if yes and not no)
                         for x, group in counts.items()},
        }
    return result


if __name__ == "__main__":
    json.dump(fit(json.load(sys.stdin)), sys.stdout, sort_keys=True)

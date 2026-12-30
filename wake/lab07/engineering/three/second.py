"""Directional contrast and positive evidence windows."""

import json
from pathlib import Path
import sys

from trial import encode, require, run
from worlds import network, undirected, workshop


def rings(n):
    forward = tuple((i, (i + 1) % n) for i in range(n))
    for mask in range(1 << n):
        reverse = tuple((b, a) for i, (a, b) in enumerate(forward) if mask & (1 << i))
        yield network(n, forward + reverse, True)


def measure():
    original = json.loads(Path(__file__).with_name("first.json").read_bytes())
    groups, records = {}, []
    for name, worlds in (("workshop", [workshop()]), ("undirected", undirected()), ("directed", rings(4))):
        summary, rows = run(worlds, "window.py")
        groups[name] = summary
        records.extend(rows)
        if name in original:
            for label, previous in original[name]["cohorts"].items():
                now = summary["cohorts"][label]
                for method, counts in previous["methods"].items():
                    require(now["methods"][method] == counts, "changed earlier scores")
    return groups, records


if __name__ == "__main__":
    totals, receipts = measure()
    if sys.argv[1:] == ["--records"]:
        for record in receipts:
            sys.stdout.buffer.write(encode(record))
    elif not sys.argv[1:]:
        print(json.dumps(totals, indent=2, sort_keys=True))
    else:
        raise SystemExit("unexpected argument")

"""Post-hoc five-node explanation and registered six-node stress test."""

import json
from pathlib import Path
import sys

from holdout import alias, parts, rename
from second import rings
from trial import require, run

TREATMENTS = ("repair", "steady6", "drift6")


def background(world, q, mode, marks, old, *, drift=False):
    if not marks:
        return 0
    offset = int(drift and not old)
    return marks | (1 << ((5 * q + 2 * mode + 3 + offset) % len(world.resources)))


def moving(world, q, mode, marks, old):
    return background(world, q, mode, marks, old, drift=True)


def compact(row):
    # Different internal states can issue exactly the same advice and reasons.
    # Keep all actual changes, including the final post-outcome observation.
    codes, remap = {}, []
    for vector in row["codes"]:
        remap.append(codes.setdefault(tuple(vector), len(codes)))
    changes = []
    for updates in row["changes"]:
        active, reduced = 0, []
        for tick, key in zip(updates[::2], updates[1::2], strict=True):
            new = remap[key]
            if new != active:
                reduced.extend((tick, new))
                active = new
        changes.append(reduced)
    return dict(row, codes=list(codes), changes=changes)


def measure(treatment):
    if treatment == "repair":
        worlds = (rename(w) for w in rings(5))
        decorate = alias
    elif treatment in ("steady6", "drift6"):
        worlds = (rename(w) for w in rings(6) if len(w.resources) == 11)
        decorate = background if treatment == "steady6" else moving
    else:
        raise ValueError("unknown treatment")
    summary, rows = run(worlds, "packet.py", decorate)
    if treatment == "repair":
        original = json.loads(Path(__file__).with_name("alias.json").read_bytes())
        for group, scores in summary["cohorts"].items():
            require(scores["methods"]["reopen"] == original["cohorts"][group]["methods"]["reopen"],
                    "changed original score")
    else:
        require(summary["worlds"] == 6, "six-node graphs")
        require(sum(c["runs"] for c in summary["cohorts"].values()) == 16560, "case count")
    return summary, [compact(row) for row in rows]


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3) or sys.argv[1] not in TREATMENTS or sys.argv[2:] not in ([], ["--records"]):
        raise SystemExit("supply repair, steady6 or drift6 and optionally --records")
    totals, records = measure(sys.argv[1])
    if sys.argv[2:]:
        for data in parts(records):
            sys.stdout.buffer.write(data)
    else:
        print(json.dumps(totals, indent=2, sort_keys=True))

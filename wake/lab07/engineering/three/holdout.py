"""Frozen five-node transfer. The observer receives no treatment flag."""

import json
import sys

from second import rings
from trial import encode, require, run
from worlds import World, unchanged

MODES = ("clean", "alias", "separate")


def rename(world):
    n, m = len(world.queries), len(world.resources)
    order = [(7 * i + 3) % n for i in range(n)]
    require(len(set(order)) == n, "not a permutation")
    reverse = {b: int(f"{b:0{m}b}"[::-1], 2) for b in range(1 << m)}
    menu = tuple(tuple(tuple(reverse[mask] for mask in seq) for seq in world.menu[j]) for j in order)
    return World(tuple(f"q{i:02}" for i in range(n)), tuple(f"k{i:02}" for i in range(m)), menu)


def alias(world, query, mode, marks, old):
    if not marks:
        return 0
    return marks | (1 << ((3 * query + mode + 1) % len(world.resources)))


def separate(world, query, mode, marks, old):
    if not marks:
        return 0
    size = len(world.resources)
    return marks | (1 << (size + (3 * query + mode + 1) % size))


def measure(treatment):
    decorate = {"clean": unchanged, "alias": alias, "separate": separate}[treatment]
    summary, rows = run((rename(w) for w in rings(5)), "window.py", decorate)
    require(summary["worlds"] == 32, "world count")
    require(sum(x["runs"] for x in summary["cohorts"].values()) == 40960, "case count")
    return summary, rows


def parts(rows):
    """Bound the public file size without omitting a run or changing order."""
    chunk = bytearray()
    for row in rows:
        line = encode(row)
        require(len(line) < 4_000_000, "oversize graph")
        if chunk and len(chunk) + len(line) > 2_800_000:
            yield bytes(chunk)
            chunk.clear()
        chunk.extend(line)
    if chunk:
        yield bytes(chunk)


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3) or sys.argv[1] not in MODES or sys.argv[2:] not in ([], ["--records"]):
        raise SystemExit("supply clean, alias or separate and optionally --records")
    totals, records = measure(sys.argv[1])
    if sys.argv[2:]:
        for data in parts(records):
            sys.stdout.buffer.write(data)
    else:
        print(json.dumps(totals, indent=2, sort_keys=True))

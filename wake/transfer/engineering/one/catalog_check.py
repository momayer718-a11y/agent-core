"""Exhaustive three-version check by Boolean transitive closure."""

from collections import Counter
from itertools import product
from pathlib import Path

from catalog import discover

NAMES = ("pack.2", "pack.1", "ship.1")
KINDS = ("pack", "pack", "ship")
LABELS = NAMES + ("missing",)
FLAGS = tuple(product((False, True), repeat=2))


def closure(arcs):
    # Floyd-Warshall. Reachability is by a positive number of steps.
    reach = list(arcs)
    for k in range(3):
        for i in range(3):
            if reach[i] & (1 << k):
                reach[i] |= reach[k]
    cyclic = sum(1 << i for i in range(3) if reach[i] & (1 << i))
    return tuple(mask | (1 << i) for i, mask in enumerate(reach)), cyclic


def controls(arcs, eligible, usable):
    # Two intentionally unsafe controls for the ship version. Neither control
    # feeds the catalog. The second checks all other prerequisites exactly.
    local = bool(eligible & 4) and not (arcs[2] & ~eligible)
    loose = False
    if eligible & 4 and not (arcs[2] & 12):
        resolved = usable
        for i in range(2):
            if not (eligible & (1 << i)) and usable & (1 << (1 - i)):
                resolved |= 1 << i
        loose = not (arcs[2] & ~resolved)
    return local, loose


def exhaustive():
    counts = Counter()
    for arcs in product(range(16), repeat=3):
        needed, cyclic = closure(arcs)
        parents = [[v for j, v in enumerate(LABELS) if mask & (1 << j)] for mask in arcs]
        for flags in product(FLAGS, repeat=3):
            eligible = sum(1 << i for i, (a, t) in enumerate(flags) if a and t)
            usable = sum(1 << i for i, mask in enumerate(needed)
                         if not mask & (~eligible | cyclic))
            rows = [{"id": version, "capability": KINDS[i], "requires": parents[i][:],
                     "active": flags[i][0], "tested": flags[i][1]}
                    for i, version in enumerate(NAMES)]
            for goal in ("pack", "ship"):
                expected = sorted(v for j, v in enumerate(NAMES)
                                  if usable & (1 << j) and KINDS[j] == goal)
                got = discover(rows, goal)
                if expected != got:
                    raise ValueError((arcs, flags, goal, expected, got))
                counts["queries"] += 1
                counts["suggestions"] += len(got)
            if any(rows[i]["requires"] != parents[i] for i in range(3)):
                raise ValueError("mutated requirements")
            counts["snapshots"] += 1
            counts["usable_" + str(usable.bit_count())] += 1
            counts["ship_usable"] += bool(usable & 4)
            for mode, guess in zip(("immediate", "same_name"), controls(arcs, eligible, usable)):
                counts[mode + "_extra"] += guess and not (usable & 4)
                counts[mode + "_miss"] += int(not guess and bool(usable & 4))
    return "metric,count\n" + "".join(f"{k},{n}\n" for k, n in sorted(counts.items()))


if __name__ == "__main__":
    data = exhaustive()
    print(data, end="")
    Path("catalog_counts.csv").write_text(data, encoding="utf-8")

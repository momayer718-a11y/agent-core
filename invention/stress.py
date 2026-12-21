"""Falsifiers for correctness assumptions, resource limits and universal efficiency."""

import json

from .study import METHODS
from .theatre import World
from .trial import trial


def disjoint(n=13):
    return World(
        "independent",
        tuple(map(str, range(n * 2))),
        tuple(3 << (2 * i) for i in range(n)),
    )


def unguarded(qs):
    # Performer A conflicts, except when the accompanist B is present.
    return tuple(q & 3 == 1 for q in qs)


def breached():
    w = World("remedy", tuple("ABCDEFGH"), (1,))
    full = (1 << len(w.items)) - 1
    failures = [
        q
        for q, v in zip(range(1, full + 1), unguarded(range(1, full + 1)), strict=True)
        if v
    ]
    minimum = [q for q in failures if not any(y != q and y & q == y for y in failures)]
    if tuple(minimum) != w.truth:
        raise AssertionError
    return {
        "exhaustive_cost": full,
        "minimal": minimum,
        "trusted": trial(w, METHODS["oak"], reader=unguarded),
        "revoked": trial(w, METHODS["oak"], reader=unguarded, monotone=False),
    }


def run():
    w = disjoint()
    all_together = World("everyone", tuple(map(str, range(80))), ((1 << 80) - 1,))
    entries = {
        name: f for name, f in METHODS.items() if name not in ("pairs", "sequential")
    }
    return {
        "broken_assumption": breached(),
        "capped": {name: trial(w, f) for name, f in entries.items()},
        "expanded": {name: trial(w, f, limit=16384) for name, f in entries.items()},
        "all_together": {name: trial(all_together, f) for name, f in METHODS.items()},
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))

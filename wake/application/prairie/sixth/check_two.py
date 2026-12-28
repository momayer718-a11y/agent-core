"""Independent audits, no generator imports. Run with python3.14 -B verify.py."""
from collections import Counter
from functools import cache
from itertools import product
import json
from math import comb
from pathlib import Path


def records(filename):
    return [json.loads(line) for line in Path(filename).read_text().splitlines()]


def track(sizes, p=0):
    # Use a symbolic address (group, offset). None denotes the bay.
    seq = [None]
    for gid, length in enumerate(sizes):
        seq += [(gid, j) for j in range(length)] + [None]
    return seq + [("exit", j) for j in range(p)]


def audit_two():
    rows = records("two.jsonl")
    expected = {(a, b, p)
                for i, j, p in product(range(5), range(5), range(1, 4)) if i+j <= 4
                for a in product([2, 3], repeat=i) for b in product([2, 3], repeat=j)}
    count = Counter()
    for r in rows:
        a, b, p = tuple(r["B"]), tuple(r["T"]), r["p"]
        expected.remove((a, b, p))
        x, y = track(a), track(b, p)
        m, n = len(x)-1, len(y)-1
        assert r["total"] == comb(m+n, n)
        assert r["slots"] == (len(a) <= sum(b)+p and len(b) <= sum(a))
        assert r["moves"] == (len(a) <= n and len(b) <= m)

        # Only cells on the two bay axes can have a second occurrence.
        @cache
        def solve(i, j, axes):
            key = x[i], y[j]
            if None in key:
                if key in axes:
                    return 0, None
                axes = axes | {key}
            if (i, j) == (m, n):
                return 1, ""
            options = {}
            if i < m:
                options["B"] = solve(i+1, j, axes)
            if j < n:
                options["T"] = solve(i, j+1, axes)
            return (sum(c for c, _ in options.values()),
                    min((s+w for s, (c, w) in options.items() if c), default=None))

        assert solve(0, 0, frozenset()) == (r["good"], r["first"])
        solve.cache_clear()
        assert r["serial"] == (not a and not b)
        if a or b:
            assert r["collision"] == ["B"*m + "T"*n, 0, 1+(a or b)[0]]
        else:
            assert r["collision"] is None
        if r["first"]:
            audit_payload([x, y], ["BT".index(c) for c in r["first"]])
        count.update(words=r["total"], safe=r["good"], accepted=int(r["good"] > 0))
        for k in ("serial", "moves", "slots"):
            count[k+"FP"] += int(r[k] and not r["good"])
            count[k+"FN"] += int(not r[k] and r["good"] > 0)
    assert not expected and len(rows) == 387
    print("two", len(rows), dict(count))


def audit_payload(paths, steps):
    # Target is computed by permutations, without replaying each lane's moves.
    holes = [(i, None) for i in range(len(paths))]
    slots = frozenset((i, pos) for i, path in enumerate(paths) for pos in path)
    start = slots - set(holes)
    goal = {}
    for i, path in enumerate(paths):
        groups = {}
        for v in path:
            if v is not None:
                groups.setdefault(v[0], []).append((i, v))
        for name, cells in groups.items():
            if name == "exit":
                goal.update(zip(cells, [(i, None)] + cells[:-1]))
            else:
                goal.update(zip(cells, cells[-1:] + cells[:-1]))
    plan = {}
    remain = [iter(path[1:]) for path in paths]
    for i in steps:
        key = frozenset(holes)
        assert key not in plan
        src = i, next(remain[i])
        plan[key] = src, holes[i]
        holes[i] = src
    assert all(not list(it) for it in remain) and frozenset(holes) not in plan
    plan[frozenset(holes)] = None
    where = {s: s for s in start}
    for _ in steps:
        src, dst = plan[slots - frozenset(where.values())]
        assert dst not in where.values()
        payload, = (item for item, pos in where.items() if pos == src)
        where[payload] = dst
    assert where == goal and plan[slots - frozenset(where.values())] is None


if __name__ == "__main__":
    assert __debug__
    audit_two()

"""Exhaust every nonempty inventory of size <= 5, independently of the host."""

import json
from itertools import combinations, islice

from .methods import dune, loom, oak, rain


def antichains(choices):
    """Choices are distinct nonempty sets in order of increasing size."""
    yield ()
    for i, edge in enumerate(choices):
        rest = [x for x in choices[i + 1 :] if not edge <= x]
        for other in antichains(rest):
            yield (edge,) + other


def run(solve, items, truth, conflicts, boundary):
    seen = set()
    asked = 0
    fault = False

    def require(condition):
        nonlocal fault
        if not condition:
            fault = True
            raise ValueError("invalid rehearsal or answer")

    def group(row, kinds):
        require(type(row) in kinds)
        require(all(type(x) is str and x in items for x in row))
        require(len(set(row)) == len(row))
        return frozenset(row)

    def ask(batch):
        nonlocal asked
        rows = list(islice(batch, 33))
        require(1 <= len(rows) <= 32 and asked + len(rows) <= 8192)
        queries = [group(row, (list, tuple, set)) for row in rows]
        asked += len(rows)
        seen.update(queries)
        return tuple(q in conflicts for q in queries)

    try:
        answer = solve(items, ask)
        require(not fault and type(answer) is list)
        groups = [group(row, (tuple,)) for row in answer]
        require(len(groups) == len(set(groups)))
    except (
        ValueError,
        AssertionError,
        RuntimeError,
        TypeError,
        ArithmeticError,
        LookupError,
    ):
        return "invalid_or_error", 0
    if set(groups) != set(truth):
        return "incorrect", 0
    if not seen.issuperset(truth) or not seen.issuperset(boundary):
        return "incomplete_evidence", 0
    return "verified", asked - len(seen)


def main():
    solvers = {
        "dune": dune.solve,
        "oak": oak.solve,
        "rain": rain.solve,
        "loom": loom.solve,
    }
    counts = {}
    stats = {name: {"verified": 0, "repeat_queries": 0} for name in solvers}
    for n, expected in enumerate((2, 5, 19, 167, 7580), 1):
        items = ("", "A", "a", "é", "e\u0301")[:n]
        subsets = [
            frozenset(row) for k in range(1, n + 1) for row in combinations(items, k)
        ]
        counts[n] = 0
        for truth in antichains(subsets):
            counts[n] += 1
            conflicts = {q for q in subsets if any(edge <= q for edge in truth)}
            safe = set(subsets) - conflicts
            # The empty set is guaranteed safe and needs no recorded question.
            boundary = {q for q in safe if not any(q < s for s in safe)}
            for name, solve in solvers.items():
                state, repeats = run(solve, items, truth, conflicts, boundary)
                row = stats[name]
                row[state] = row.get(state, 0) + 1
                row["repeat_queries"] += repeats
        if counts[n] != expected:
            raise AssertionError("incomplete enumeration")
    print(json.dumps({"worlds_by_n": counts, "methods": stats}, sort_keys=True))
    if any(row["verified"] != sum(counts.values()) for row in stats.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()

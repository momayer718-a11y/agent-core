"""Independent finite census by injections, plus constructions with known answers."""

from itertools import permutations
import json
from math import perm

from support import support


def require(condition, detail):
    if not condition:
        raise AssertionError(detail)


def census(n, m):
    labels = ("z", "A", "b.2", "0")
    takes, returns = labels[:n], labels[:m]
    all_maps = list(permutations(returns, n))
    fields = ("complete", "injections", "multiple", "infeasible", "no_empty_but_short",
              "enough_distinct_but_short", "edges", "supported_edges", "some_local_edge_impossible",
              "forced_despite_choice", "hidden_without_singleton")
    totals = dict.fromkeys(fields, 0)
    for mask in range(1 << (m * n)):
        options = {k: [r for j, r in enumerate(returns) if mask & (1 << (i * m + j))]
                   for i, k in enumerate(takes)}
        frozen = {k: row[:] for k, row in options.items()}
        feasible = [p for p in all_maps if all(r in options[k] for k, r in zip(takes, p))]
        union = {k: sorted({p[i] for p in feasible}) for i, k in enumerate(takes)}
        value = support(options)
        require(frozen == options and value["possible"] == union, (n, m, mask))
        flipped = {k: v[::-1] for k, v in reversed(options.items())}
        require(support(flipped) == value, ("order", n, m, mask))
        totals["edges"] += sum(map(len, options.values()))
        totals["supported_edges"] += sum(map(len, union.values()))
        if feasible:
            one = value["one"]
            require(value["shortage"] == [] and set(one) == set(takes)
                    and tuple(one[k] for k in takes) in feasible, ("witness", mask))
            totals["complete"] += 1
            totals["multiple"] += len(feasible) > 1
            totals["injections"] += len(feasible)
            hidden = any(len(union[k]) < len(options[k]) for k in takes)
            totals["some_local_edge_impossible"] += hidden
            totals["forced_despite_choice"] += any(len(union[k]) == 1 < len(options[k]) for k in takes)
            totals["hidden_without_singleton"] += hidden and all(len(options[k]) > 1 for k in takes)
        else:
            group = value["shortage"]
            require(value["one"] is None and group == sorted(set(group)) and set(group) <= set(takes)
                    and len({r for k in group for r in options[k]}) < len(group), ("shortage", mask))
            totals["infeasible"] += 1
            nonempty = all(options.values())
            totals["no_empty_but_short"] += nonempty
            totals["enough_distinct_but_short"] += nonempty and len({r for vs in options.values() for r in vs}) >= n

    graphs = 1 << (m * n)
    require(totals["complete"] + totals["infeasible"] == graphs, "census")
    # Fix each injection first. Every other edge can be present or absent.
    expected = perm(m, n) * (1 << (m * n - n)) if n <= m else 0
    require(totals["injections"] == expected, "all injections counted")
    return dict(left=n, right=m, graphs=graphs, **totals)


def stress():
    n = 100_000
    row = [f"t{i:06}" for i in range(n)]
    paths = {a: [a, b] for a, b in zip(row, row[1:])}
    paths[row[-1]] = [row[0]]
    answer = support(paths)
    require(all(answer["possible"][a] == [b] and answer["one"][a] == b
                for a, b in zip(row, row[1:] + row[:1])), "forced augmenting path")
    del answer
    paths[row[-1]] = [row[0], row[-1]]
    require(support(paths)["possible"] == paths, "long cycle")
    paths[row[-1]] = [row[-1], "x"]
    require(support(paths)["possible"] == paths, "long path to free return")
    paths[row[-1]] = [row[-1]]
    paths[row[0]] = [row[1]]
    require(support(paths)["shortage"] == row, "long shortage")
    del paths
    width = 384
    dense = {k: row[:width] for k in row[:width]}
    require(support(dense)["possible"] == dense, "dense cycles")
    dense["x"] = row[:width]
    require(support(dense)["shortage"] == sorted(dense), "dense shortage")
    return dict(depth=n, dense_width=width, checked=["path", "cycle", "spare", "deficit", "square", "tall"])


def measure():
    rows = [census(i, j) for i in range(5) for j in range(5)]
    sums = {k: sum(r[k] for r in rows) for k in rows[0] if k not in ("left", "right")}
    return dict(census=rows, totals=sums, stress=stress())


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2, sort_keys=True))

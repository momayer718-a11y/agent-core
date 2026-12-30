"""Independent closure oracle and scale checks for frontier.locate."""

from itertools import product
import json
from math import comb

from frontier import locate


def check(condition, problem):
    if not condition:
        raise AssertionError(problem)


def reject(graph):
    try:
        locate(graph, [])
    except ValueError:
        return
    raise AssertionError(("accepted cycle", len(graph)))


def closure(direct):
    reach = list(direct)
    for k in range(len(direct)):
        for i in range(len(direct)):
            if reach[i] & (1 << k):
                reach[i] |= reach[k]
    return reach


def census(n, expected_count):
    ids = ("z", "d.1", "A", "b_3", "0")[:n]
    ordered = sorted(ids)
    bits = [1 << i for i in range(n)]
    masks = range(1 << n)
    members = [[key for key, bit in zip(ids, bits) if mask & bit] for mask in masks]
    names = [sorted(row) for row in members]
    options = [[mask for mask in masks if not mask & bit] for bit in bits]
    dags = cyclic = rejected = tested = hidden = multiple = 0

    for direct in product(*options):
        reach = closure(direct)
        if any(mask & bit for mask, bit in zip(reach, bits)):
            cyclic += 1
            if n <= 4:
                reject({key: members[deps] for key, deps in zip(ids, direct)})
                rejected += 1
            continue

        dags += 1
        graph = {key: members[deps] for key, deps in zip(ids, direct)}
        cones = [mask | bit for mask, bit in zip(reach, bits)]
        for u in masks:
            # Minimal unavailable elements, intersected with each inclusive
            # ancestor set. No topological sorting or queue propagation here.
            roots = sum(bit for bit, ancestors in zip(bits, reach)
                        if u & bit and not u & ancestors)
            expected = {key: names[cone & roots] for key, cone in zip(ids, cones)}
            actual = locate(graph, members[u])
            if actual != expected or list(actual) != ordered:
                raise AssertionError((graph, members[u], expected, actual))
            tested += 1
            hidden += roots != u
            multiple += any(len(v) > 1 for v in actual.values())

    check(dags == expected_count and dags + cyclic == 2 ** (n * (n - 1)), "graph census")
    check(tested == dags * 2 ** n, "subset census")
    check(rejected == (cyclic if n <= 4 else 0), "cycle census")
    return dict(nodes=n, dags=dags, cyclic_graphs=cyclic, cycles_tested=rejected,
                snapshots=tested, with_hidden=hidden, with_joint_block=multiple)


def chain(n):
    ids = [str(i) for i in range(n)]
    graph = {a: [b] for a, b in zip(ids, ids[1:])}
    graph[ids[-1]] = []
    result = locate(graph, ids)
    check(len(result) == n and all(result[i] == ids[-1:] for i in ids), "long chain")
    graph[ids[-1]].append(ids[0])
    reject(graph)
    return dict(length=n, all_missing_one_root=True, cycle_rejected=True)


def convergence(width, copies):
    keys = [f"s{i:05}" for i in range(width)]
    joins = [f"m{i}" for i in range(copies)]
    graph = {"end": joins}
    graph.update({key: keys[::-1] for key in joins})
    graph.update({key: [] for key in keys})
    result = locate(graph, ["end", *keys])
    check(len(result) == len(graph) and all(result[k] == [k] for k in keys), "sources")
    check(all(result[k] == keys for k in [*joins, "end"]), "repeated convergence")
    return dict(roots=width, paths_per_root=copies, final_unique=len(result["end"]))


def measure():
    # Inclusion-exclusion over source subsets supplies a separate DAG count.
    counts = [1]
    rows = []
    for n in range(1, 6):
        counts.append(sum((-1) ** (k + 1) * comb(n, k) * 2 ** (k * (n - k)) * counts[n - k]
                          for k in range(1, n + 1)))
        rows.append(census(n, counts[n]))
    return dict(census=rows, chain=chain(100_000), wide=convergence(20_000, 1),
                repeated=convergence(2048, 256))


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2, sort_keys=True))

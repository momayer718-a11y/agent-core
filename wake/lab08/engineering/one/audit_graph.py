"""Exhaustive differential check with matrix closure and path enumeration."""

from itertools import product

from impact import impact


def has_cycle(labels, deps):
    # Warshall closure on the graph as supplied, including the diagonal.
    matrix = [[parent in deps[child] for parent in labels] for child in labels]
    indices = range(len(labels))
    for k in indices:
        for i in indices:
            if matrix[i][k]:
                for j in indices:
                    matrix[i][j] |= matrix[k][j]
    return any(matrix[i][i] for i in indices)


def chains(graph, start):
    pending = [[start]]
    routes = []
    while pending:
        path = pending.pop()
        routes.append(path)
        for parent in graph[path[0]]:
            if parent in path:
                raise AssertionError("Cycle escaped matrix check")
            pending.append([parent] + path)
    return routes


def invalid(graph):
    try:
        impact(graph, [])
    except ValueError:
        return
    raise AssertionError(("Accepted cyclic graph", graph))


def audit(labels, edges):
    entries = sorted(labels)
    dag = errors = calls = paths = ties = 0
    subsets = [[v for i, v in enumerate(labels) if mask >> i & 1]
               for mask in range(1 << len(labels))]
    for mask in range(1 << len(edges)):
        graph = {v: [] for v in reversed(labels)}
        for i, (v, parent) in enumerate(edges):
            if mask >> i & 1:
                graph[v].append(parent)
        if has_cycle(labels, graph):
            invalid(graph)
            errors += 1
            continue
        dag += 1
        choices = {v: chains(graph, v) for v in entries}
        for subset in subsets:
            selected = {}
            for v, routes in choices.items():
                possible = [r for r in routes if r[0] in subset]
                if possible:
                    route = min(possible, key=lambda r: (len(r), r))
                    selected[v] = route
                    ties += sum(len(r) == len(route) for r in possible) > 1
            expected = {"affected": list(selected),
                        "unaffected": [v for v in entries if v not in selected],
                        "paths": selected}
            actual = impact(graph, subset)
            if actual != expected or list(actual["paths"]) != expected["affected"]:
                raise AssertionError((graph, subset, expected, actual))
            calls += 1
            paths += len(selected)
    return dag, errors, calls, paths, ties


def run():
    four = ("m", "z", "2", "A")
    five = ("x", "B", "z", "5", "K")
    a = audit(four, list(product(four, repeat=2)))
    b = audit(five, [(node, parent) for i, node in enumerate(five) for parent in five[:i]])
    if a[:3] != (543, 64993, 8688) or b[:3] != (1024, 0, 32768):
        raise AssertionError((a, b))
    return ("family,valid_graphs,rejected_cycles,valid_calls,paths,tied_paths\n"
            + "four_all," + ",".join(map(str, a)) + "\n"
            + "five_forward," + ",".join(map(str, b)) + "\n")


if __name__ == "__main__":
    print(run(), end="")

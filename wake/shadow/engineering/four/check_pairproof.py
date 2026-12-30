"""Reference by explicit injections, independent of the augmenting-path solver."""

from itertools import combinations, permutations, product
import json

from pairproof import witness


def powerset(values):
    return tuple(list(p) for n in range(len(values)+1) for p in combinations(values, n))


def check(n):
    takes = "abcz"[:n]
    returns = "baY0"  # left and right names deliberately overlap
    choices = powerset(returns)
    subsets = {tuple(v): powerset(v) for v in choices}
    injections = tuple(permutations(returns, n))
    graphs = tested = found = ambiguous = 0
    for lists in product(choices, repeat=n):
        graphs += 1
        graph = dict(zip(takes, lists))
        reverse = {u: graph[u][::-1] for u in reversed(takes)}
        valid = [m for m in injections if all(m[i] in lists[i] for i in range(n))]
        for i in (range(n) if n == 3 else (0,)):
            allowed_sets = subsets[tuple(lists[i])] if n == 3 else (
                [v for v in lists[i] if v in side] for side in (returns[:2], returns[2:]))
            for allowed in allowed_sets:
                tested += 1
                expected = [m for m in valid if m[i] in allowed]
                actual = witness(graph, takes[i], allowed)
                other = witness(reverse, takes[i], allowed[::-1])
                if actual != other or (actual is not None and list(actual) != list(other)):
                    raise ValueError(("order dependence", graph, takes[i], allowed))
                if actual is None:
                    if expected:
                        raise ValueError(("false rejection", graph, takes[i], allowed))
                elif list(actual) != list(takes) or tuple(actual.values()) not in expected:
                    raise ValueError(("invalid explanation", graph, takes[i], allowed, actual))
                else:
                    found += 1
                    ambiguous += len(expected) > 1
    return dict(takes=n, returns=4, graphs=graphs, tests=tested, possible=found,
                impossible=tested-found, multiple_complete_examples=ambiguous)


def run():
    return [check(3), check(4)]


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, sort_keys=True))

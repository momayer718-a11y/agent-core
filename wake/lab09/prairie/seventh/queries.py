"""Exact optimal adaptive tests on partial permutations."""
from fractions import Fraction
from itertools import combinations


def optimal(states, k, den):
    # Each leaf is an unordered set of k named edges. Store max mass of
    # either hypothesis, without priors, including all compatible completions.
    n = len(states[0][0])
    leaf = {}
    for p, a, b in states:
        assert not (a and b)
        lines = [1 << (n*i+j) for i, j in enumerate(p)]
        for chosen in combinations(lines, k):
            z = sum(chosen)
            cell = leaf.setdefault(z, [0, 0])
            cell[0] += a
            cell[1] += b
    value = {z: max(a, b) for z, (a, b) in leaf.items()}
    if k == n-1:
        assert len(value) == len(states)*n and sum(value.values()) == 2*den*n
        return dict(accuracy='1', first=list(range(2*n)), leaves=len(value))
    root = []

    def descend(mask, left, right):
        if mask in value:
            return value[mask]
        sums = [0]*(2*n)
        for i in left:
            ls = left - {i}
            for j in right:
                v = descend(mask | (1 << (n*i+j)), ls, right-{j})
                sums[i] += v
                sums[n+j] += v
        value[mask] = max(sums)
        if not mask:
            root.extend(i for i, z in enumerate(sums) if z == value[mask])
        return value[mask]
    ports = frozenset(range(n))
    numerator = descend(0, ports, ports)
    return dict(accuracy=str(Fraction(numerator, 2*den)), first=root, leaves=len(leaf))


def query(states, den, uniform_error):
    assert sum(a for p, a, b in states) == den == sum(b for p, a, b in states)
    values = {str(k): optimal(states, k, den) for k in (1, 3, 5, 6)}
    acc = [Fraction(v['accuracy']) for v in values.values()]
    assert sorted(acc) == acc and acc[-1] == 1
    assert acc[0] >= Fraction(1, 2) and acc[-2] <= Fraction(1, 2) + uniform_error
    return values

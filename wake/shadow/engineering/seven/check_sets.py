"""Independent reference by increasing size and containment of prior solutions."""

from collections import Counter
from itertools import combinations
import json
from random import Random

from splitsets import minimal


def subsets(items):
    for k in range(len(items)+1):
        yield from combinations(items, k)


def reference(width, edges):
    required = tuple(map(set, edges))
    found = []
    for columns in subsets(range(width)):
        chosen = set(columns)
        if any(old <= chosen for old in found):
            continue
        if all(chosen.intersection(edge) for edge in required):
            found.append(chosen)
    return [sorted(s) for s in found]


def check():
    counts = Counter()
    def compare(w, edges):
        want = reference(w, edges)
        got = minimal(w, edges)
        if got != want:
            raise ValueError((w, edges, want, got))
        counts["families"] += 1
        counts["empty_edge"] += int(not want)
        counts["several_sizes"] += int(len({len(s) for s in want}) > 1)
        counts["solutions"] += len(want)

    for width in range(5):
        possible = [list(edge) for edge in subsets(range(width))]
        for family in subsets(possible):
            compare(width, list(family))
    if counts["families"] != 65814:
        raise ValueError("small family count")

    rng = Random(7029)
    for width in range(5, 13):
        for trial in range(64):
            edges = [rng.sample(range(width), rng.randrange(1, width+1))
                     for _ in range(1+trial % 17)]
            edges.append(edges[0][::-1])
            if trial % 23 == 0:
                edges.insert(0, [])
            compare(width, edges)
    if counts["families"] != 66326:
        raise ValueError("overall family count")
    return dict(counts)


if __name__ == "__main__":
    print(json.dumps(check(), sort_keys=True, indent=2))

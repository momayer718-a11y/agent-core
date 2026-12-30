"""Validate the immutable four-way input, including the actual ranks of the marker."""

from collections import Counter

from audit import same, T


def verify(samples):
    T.assertEqual(len(samples), 32)
    orders = set()
    ranks, seen = Counter(), Counter()
    for i, row in enumerate(samples):
        same(sorted(row), ["frames", "word"])
        T.assertEqual(len(row["frames"]), 12)
        points = []
        for j, arrivals in enumerate(row["frames"]):
            wanted = [[12*i+j, p, (j+5)*(p+2)] for p in (0, 1, 2, 3)]
            same(sorted(arrivals), wanted)
            ids = tuple(x[1] for x in arrivals)
            orders.add(ids)
            marker = ids.index(3)
            ranks[str(marker)] += 1
            value = sum(2**port for port in range(3) if ids.index(port) < marker)
            seen[str(value)] += 1
            points.append(str(value))
        same(row["word"], "".join(points))
    return dict(ranks=dict(ranks), observed=dict(seen), permutations=len(orders),
                unique=len(set(x["word"] for x in samples)))

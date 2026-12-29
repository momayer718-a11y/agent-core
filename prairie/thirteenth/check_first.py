"""Rebuild all first decisions with lost speed, net currents and no select()."""
from itertools import combinations, permutations
import csv
from pathlib import Path
from collections import Counter
import sys


def audit(folder):
    read = lambda name: list(csv.reader((folder / name).read_text().splitlines()))[1:]
    rows = read("layouts.csv")
    G = [int(r[1]) for r in read("graphs.csv") if r[0] == "all"]
    assert sorted(set(G)) == G and len(G) == 112
    N = range(6)
    E = list(combinations(N, 2))
    labels = set()
    reconstructed = []
    hist, count, example = Counter(), Counter(), {}
    names = ["neighbor", "other", "both", "waiting"]
    for mask in G:
        edges = [p for i, p in enumerate(E) if mask >> i & 1]
        orbit = {sum(1 << E.index(tuple(sorted([p[i], p[j]]))) for i, j in edges)
                 for p in permutations(N)}
        assert mask == min(orbit) and not (labels & orbit)
        labels.update(orbit)
        adj = [[int(tuple(sorted([i, j])) in edges) for j in N] for i in N]
        dist = [[0 if i == j else 1 if adj[i][j] else 7 for j in N] for i in N]
        for z in N:
            for i in N:
                for j in N:
                    dist[i][j] = min(dist[i][j], dist[i][z] + dist[z][j])
        assert max(map(max, dist)) < 6
        for a in N:
            # One half unit missing from the initial total velocity.
            y, u = [0] * 6, [int(i == a) for i in N]
            q = 2
            events = {(i, j): [] for i, j in E}
            for t in range(1, 129):
                y = [y[i] + u[i] for i in N]
                w = [k * 6 for k in u]
                for i, j in edges:
                    w[i] += u[j] - u[i]
                    w[j] -= u[j] - u[i]
                assert sum(w) == q * 3 and sum(y) * 2 == t * q
                for (i, j), times in events.items():
                    while len(times) < 48 and (len(times) + 1) * q < 16 * abs(y[i] - y[j]):
                        times.append(t)
                y, u, q = [6 * k for k in y], w, q * 6
            def hits(i, j):
                z = events[min(i, j), max(i, j)]
                return z + [129] * (48 - len(z))
            for b, c, e in permutations(N, 3):
                if a in (b, c, e) or dist[a][b] < 2 or not adj[b][c] or adj[b][e]:
                    continue
                groups = ["all"]
                if dist[a][c] == dist[a][e]:
                    groups.append("radius")
                    if sum(adj[c]) == sum(adj[e]):
                        groups.append("matched")
                v = [0] * 4
                for j, (l, r) in enumerate(zip(hits(b, c), hits(b, e)), 1):
                    k = 0 if l > r else 1 if l < r else 2 if r < 129 else 3
                    v[k] += 1
                    for g in groups:
                        count[g, mask, k] += 1
                        hist[g, j, k] += 1
                        hist[g, 0, k] += 1
                        example.setdefault((g, names[k]), [mask, a, b, c, e, j, min(l, r) % 129,
                                                         l % 129, r % 129])
                reconstructed.append([mask, a, b, c, e, *v])
    # Independent connectivity count by subtracting the possible components of vertex zero.
    from math import comb
    nconn = [0]
    for n in range(1, 7):
        total = 2 ** comb(n, 2)
        nconn.append(total - sum(comb(n-1, j-1) * nconn[j] * 2 ** comb(n-j, 2)
                                 for j in range(1, n)))
    assert nconn[6] == len(labels)
    assert reconstructed == [list(map(int, r)) for r in rows]
    for table, name in [(hist, "first.csv"), (count, "graphs.csv")]:
        actual = read(name)
        assert len(actual) == 3 * (49 if name == "first.csv" else len(G))
        for g, i, *z in actual:
            v = [table[g, int(i), k] for k in range(4)]
            assert [*v, sum(v)] == list(map(int, z))
    assert example == {(g, k): list(map(int, z)) for g, k, *z in read("cases.csv")}
    print(len(labels), "labeled connected graphs covered. Checked", len(rows) * 48, "cases.")


if __name__ == "__main__":
    audit(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent)

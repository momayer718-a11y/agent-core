"""Stage one. Exact counts for all six-wheel layouts and symmetric ports."""
from collections import Counter, defaultdict
from wheels import graphs, graph, placements, distance, layers, contact, select, flip
from wheels import at_rest, advance, publish, sys


def run():
    hist = defaultdict(Counter)
    by_mask = defaultdict(Counter)
    samples = {}
    trials = [["mask", "root", "hub", "neighbor", "other", "to_neighbor", "to_other", "both", "waiting"]]
    names = ("neighbor", "other", "both", "waiting")
    assert len(graphs()) == 112
    for m in graphs():
        g = graph(6, m)
        for fired in [(), tuple(range(6))]:
            old = at_rest(6, fired)
            x, u, q = advance(g, *old)
            assert min(x) == max(x) and min(u) == max(u) == old[1][0] * 6
        for a in range(6):
            z = contact(g, a)
            dist = distance(g, a)
            for b, c, e in placements(g, a):
                group = tuple(layers(g, dist, c, e))
                original = [0] * 4
                for j, (u, v) in enumerate(zip(z[b, c], z[b, e]), 1):
                    k, t = select(u, v)
                    assert select(v, u) == (flip(k), t)
                    original[k] += 1
                    for l in group:
                        samples.setdefault((l, k), [m, a, b, c, e, j, t, u, v])
                        hist[l, 0][k] += 1
                        hist[l, j][k] += 1
                        by_mask[l, m][k] += 1
                trials.append([m, a, b, c, e, *original])
    table = [["group", "j", *names, "total"]]
    per_graph = [["group", "mask", *names, "total"]]
    examples = [["group", "action", "mask", "root", "hub", "neighbor", "other",
                 "j", "decision", "break_neighbor_if_free", "break_other_if_free"]]
    for l in ["all", "radius", "matched"]:
        for j in range(49):
            v = hist[l, j]
            table.append([l, j, *(v[k] for k in range(4)), sum(v.values())])
        for m in graphs():
            v = by_mask[l, m]
            per_graph.append([l, m, *(v[k] for k in range(4)), sum(v.values())])
        for k in range(4):
            if (l, k) in samples:
                examples.append([l, names[k], *samples[l, k]])
    return {"first.csv": table, "layouts.csv": trials, "graphs.csv": per_graph,
            "cases.csv": examples}


if __name__ == "__main__":
    publish(run(), sys.argv[1])

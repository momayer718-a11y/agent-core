"""All positive periods with a fixed first reading two ticks after the gap."""

from math import lcm
from pathlib import Path

from plant import LAYOUTS, Line, csv, ranks, text
from sensor import closure, signature, sources, visible

FILES = ("powers", "intervals")
CAP = 256


def step_power(adj, rel):
    return {v: frozenset(w for x in ends for w in adj[x]) for v, ends in rel.items()}


def sweep(line):
    roots = sources(line)
    graph = closure(roots, line.graph(True))
    adj = {v: frozenset(w for _, w in graph[v]) for v in graph}
    blind = {v for v in graph if not visible(signature(v), 12)}
    first = {v: after & blind for v, after in step_power(adj, adj).items()}
    rel, prior, rows = adj, {}, []
    for k in range(1, CAP + 1):
        key = tuple(rel.values())
        same = prior.get(key, 0)
        sampled = {v: tuple((0, w) for w in rel[v] & blind) for v in blind}
        rank = ranks(sampled)
        survive = {v for v in blind if rank[v] < 0}
        persistent = [event for event, v in roots.items() if first[v] & survive]
        cases = " ".join(text(x) + "." + str(u) for x, u in persistent)
        rows.append((text(line.c), k, sum(map(len, rel.values())), len(survive), len(persistent), same, cases))
        if same:
            return rows, same, k - same
        prior[key] = k
        rel = step_power(adj, rel)
    return rows, None, None


def records():
    powers = [("layout", "interval", "edges", "surviving_pairs", "persistent", "same_as", "before.input")]
    intervals = [("interval", "persistent", "layouts", "same_as")]
    parts = []
    for c in LAYOUTS:
        rows, start, period = sweep(Line(c))
        parts.append((rows, start, period))
        powers.extend(rows)
    if any(not period for _, _, period in parts):
        return csv(powers), csv(intervals)
    start = max(a for _, a, _ in parts)
    period = lcm(*(b for _, _, b in parts))
    for k in range(1, start + period + 1):
        counts = [rows[(k if k < a else a + (k-a) % b)-1][4] for rows, a, b in parts]
        intervals.append((k, sum(counts), sum(n > 0 for n in counts), start if k == start+period else 0))
    return csv(powers), csv(intervals)


if __name__ == "__main__":
    for name, data in zip(FILES, records(), strict=True):
        print(name, data.count("\n") - 1, len(data))
        Path(name + ".csv").write_text(data, encoding="utf-8")

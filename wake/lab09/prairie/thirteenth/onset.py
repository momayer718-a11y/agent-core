"""Full initial-state sweep and the late-onset family."""
from collections import Counter
from itertools import product
from common import code, graph, new, table
from regular import cores, layers, split_and_erase
from phase import arrows, bridge, cyclic_edges, delays, flat, starting_time, tick


def subjects():
    for i, value in enumerate((238, 245, 371)):
        yield "abc"[i], layers(3, (238, 238, value))
    yield "line", graph(9, [(i, i+1) for i in range(8)])
    yield "grid", graph(9, [(i, i+1) for i in range(9) if i % 3 != 2]
                        + [(i, i+3) for i in range(6)])
    yield "six", graph(6, [(0, 1), (1, 2), (0, 2), (3, 0), (3, 1),
                           (4, 1), (4, 2), (5, 2), (5, 0)])


def sweep(name, near):
    n = len(near)
    counts = Counter()
    joint = Counter()
    latest, best = -1, ""
    visited, rows = 0, []
    successor, cyclic = {}, {}
    split = {}
    for start in product(range(3), repeat=n):
        seen, x, losses = {}, start, [0]*n
        flags = []
        while x not in seen:
            assert len(seen) < 3**n
            seen[x] = len(seen)
            if x not in successor:
                successor[x] = tick(near, x)
                cyclic[x] = cyclic_edges(arrows(near, x))
            y = successor[x]
            assert cyclic[x] == cyclic[start], (name, start, x)
            moved = 0
            for i, (a, b) in enumerate(zip(x, y)):
                losses[i] += int(a == b)
                moved += int(a != b)
            flags.append(moved)
            x = y
        visited += len(seen)
        offset, period = seen[x], len(seen)-seen[x]
        cycle = flags[offset:]
        outcome = "full" if min(cycle) == n else ("still" if not max(cycle) else "slow")
        arcs = cyclic[start]
        assert bool(any(arcs)) == (outcome == "full")
        assert flat(near, start) == (outcome == "still")
        if arcs not in split:
            pack, loss = split_and_erase(n, cores(arcs))
            split[arcs] = len(pack), loss.bit_count()
        b, e = split[arcs]
        if outcome == "full":
            dist = delays(near, start, [i for i, row in enumerate(arcs) if row])
            assert dist == losses and period == 3
            t = flags.index(n)
            assert starting_time(near, start, dist) == t == offset
            if t > latest:
                latest, best = t, code(start)
        counts[outcome] += 1
        joint[outcome, b, e] += 1
        rows.append((name, code(start), outcome, offset, period, b, e,
                     sum(losses) if outcome == "full" else None))
    assert len(successor) == 3**n
    summary = (name, n, len(rows), visited, counts["still"], counts["slow"],
               counts["full"], latest if latest >= 0 else None, best)
    return rows, summary, [(name, *keys, count) for keys, count in sorted(joint.items())]


def late(k, length):
    near, x = bridge(k, length)
    n = len(x)
    arcs = cyclic_edges(arrows(near, x))
    targets = [i for i, row in enumerate(arcs) if row]
    dist = delays(near, x, targets)
    predicted = starting_time(near, x, dist)
    formula = (2*k+1)*length-1
    losses = [0]*n
    t = None
    for s in range(2*n*n):
        y = tick(near, x)
        if all(a != b for a, b in zip(x, y)):
            t = s
            break
        for i in range(n):
            losses[i] += y[i] == x[i]
        x = y
    return (k, length, n, len(targets), int(t is None), t, predicted, formula,
            int(t != predicted), int(t != formula), int(dist != losses), max(dist), sum(dist))


def outputs():
    regular, other, summaries, distributions = [], [], [], []
    for name, near in subjects():
        data, summary, joint = sweep(name, near)
        (regular if name in ("a", "b", "c") else other).extend(data)
        summaries.append(summary)
        distributions.extend(joint)
    header = "graph initial outcome preperiod period B E lost_sum"
    return {
        "starts_regular.csv": table(header, regular),
        "starts_other.csv": table(header, other),
        "outcomes.csv": table("graph n starts transitions still slow full latest initial", summaries),
        "origins.csv": table("graph outcome B E starts", distributions),
        "late.csv": table("k L n seed_count cut measured path formula path_error formula_error "
                          "loss_error max_loss total_loss",
                          (late(k, length) for k in range(1, 33) for length in range(4, 32, 3))),
    }


if __name__ == "__main__":
    new(outputs())

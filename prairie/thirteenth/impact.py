"""A tray tipping toward one side puts a real load on that wheel."""
from collections import Counter
from itertools import combinations
from wheels import graphs, graph, placements, distance, contact, at_rest, advance
from wheels import select, publish, sys

END = 128
LABEL = ("neighbor", "other", "lost", "waiting")


def launch(state, hubs):
    """One wheel of inertia 1 picks up r equal, stationary plates, then releases them."""
    from math import lcm
    x, v, q = state
    loads = Counter(hubs)
    if not loads:
        return state
    m = lcm(*(r + 1 for r in loads.values()))
    u = tuple(s * m // (1 + loads[i]) for i, s in enumerate(v))
    assert min(u) > 0
    assert sum(v) * m == sum(u) + sum(u[i] for i in hubs)
    assert sum(t*t for t in u) + sum(u[i]**2 for i in hubs) < m*m*sum(t*t for t in v)
    return tuple(s*m for s in x), u, m*q


def series(g, a, end=END):
    z = [at_rest(len(g), (a,))]
    for t in range(end):
        z.append(advance(g, *z[-1]))
    return z


def response(g, state, t, dest, trial, j):
    """Exact continuation from the first shipment. No access to the first arm status."""
    b, c, e = trial
    z = launch(state, (dest,))
    for s in range(t + 1, END + 1):
        x, v, q = z = advance(g, *z)
        over = [abs(x[b]-x[i])*16 > q*j for i in (c, e)]
        if any(over):
            return (2 if all(over) else int(over[0])), s
    return 3, 0


def replay(g, a, layout, j, local=True, end=END):
    """Run all trays in parallel. Keep no list of true edges inside a tray."""
    state = at_rest(len(g), (a,))
    decisions = {}
    rows = []
    for t in range(1, end + 1):
        x, v, q = state = advance(g, *state)
        receivers = []
        for tray in layout:
            if tray in decisions:
                continue
            b, left, right = tray
            alive = [i for i in (left, right) if 16*abs(x[i]-x[b]) <= j*q]
            if len(alive) == 2:
                continue
            if alive:
                receivers += alive
                decisions[tray] = (int(alive[0] == right), t)
            else:
                decisions[tray] = (2, t)
        if local:
            state = launch(state, receivers)
        rows.append((t, x, v, q, tuple(receivers)))
    return [decisions.get(tray, (3, 0)) for tray in layout], rows


def run():
    totals = Counter()
    comparisons = Counter()
    complete = Counter()
    by_mask = Counter()
    share = Counter()
    examples = {}
    for m in graphs():
        g = graph(6, m)
        d = [distance(g, a) for a in range(6)]
        for a in range(6):
            options = list(placements(g, a))
            if len({o[0] for o in options}) < 2:
                continue
            w = contact(g, a)
            base = series(g, a)
            times = {u: [select(l, r) for l, r in zip(w[u[0], u[1]], w[u[0], u[2]])]
                     for u in options}
            # With one initial load, every speed obeys the same order-six recurrence.
            same = {u: all(z[1][u[1]] == z[1][u[2]] for z in base[:6]) for u in options}
            memo = {}
            for pair in combinations(options, 2):
                if pair[0][0] == pair[1][0]:
                    continue
                for j, (p, r) in enumerate(zip(times[pair[0]], times[pair[1]]), 1):
                    totals["total"] += 1
                    by_mask[m, "total"] += 1
                    (k, t), (l, s) = p, r
                    if t == s:
                        totals["simultaneous" if t else "neither"] += 1
                        if t and k < 2 and l < 2:
                            hubs = (pair[0][1+k], pair[1][1+l])
                            launch(base[t], hubs)
                            if hubs[0] == hubs[1]:
                                totals["shared_wheel"] += 1
                        complete["same" if t else "neither", *sorted([k, l])] += 1
                        continue
                    if not t or (s and s < t):
                        first, second = pair[::-1]
                        k, t, l, s = l, s, k, t
                    else:
                        first, second = pair
                    if k == 2:
                        totals["lost_first"] += 1
                        complete["earlier", k, l] += 1
                        continue
                    totals["controlled"] += 1
                    dest = first[1+k]
                    key = t, dest, second, j
                    if key not in memo:
                        memo[key] = response(g, base[t], t, dest, second, j)
                    h, z = memo[key]
                    complete["earlier", k, h] += 1
                    timing = ("opened" if z else "still") if not s else (
                        "blocked" if not z else "earlier" if z < s else "later" if z > s else "equal")
                    comparisons[k, l, h, timing] += 1
                    far = d[dest][second[0]] >= 2
                    quiet = same[second] and dest not in second and dest != a
                    share[far, quiet, k, l, h] += 1
                    flags = dict(
                        both_right=k == 0 and h == 0,
                        revived=l == 3 and h < 2,
                        spoiled=l == 0 and h == 1,
                        reversed=l == 1 and h == 0,
                        far_chain=k == 0 and l == 3 and h == 0 and far,
                        silent_chain=k == 0 and l == 3 and h == 0 and far and quiet,
                        silent_error=k == 0 and l == 3 and h == 1 and far and quiet,
                    )
                    for flag, hit in flags.items():
                        if not hit:
                            continue
                        totals[flag] += 1
                        by_mask[m, flag] += 1
                        row = [m, a, *first, *second, j, k, t, l, s, h, z]
                        examples.setdefault(flag, row)
    for row in examples.values():
        m, a, *u = row
        g = graph(6, m)
        pair = (tuple(u[:3]), tuple(u[3:6]))
        j, k, t, l, s, h, z = u[6:]
        assert replay(g, a, pair, j)[0] == [(k, t), (h, z)]
        assert replay(g, a, pair, j, False)[0] == [(k, t), (l, s)]
    assert sum(comparisons.values()) == totals["controlled"]
    assert sum(complete.values()) == totals["total"]
    assert totals["total"] == sum(totals[k] for k in ("simultaneous", "neither", "lost_first", "controlled"))
    cols = ["total", "both_right", "revived", "spoiled", "reversed", "far_chain",
            "silent_chain", "silent_error"]
    return {
        "pair_counts.csv": [["event", "count"], *sorted(totals.items())],
        "pair_order.csv": [["order", "outcome_1", "outcome_2", "count"],
                           *[[r, LABEL[k], LABEL[l], v] for (r, k, l), v in sorted(complete.items())]],
        "pair_graph.csv": [["mask", *cols], *[[m, *(by_mask[m, c] for c in cols)] for m in graphs()]],
        "pair_compare.csv": [["first", "control", "load", "time", "count"],
                             *[[LABEL[k], LABEL[l], LABEL[h], t, v]
                               for (k, l, h, t), v in sorted(comparisons.items())]],
        "pair_distance.csv": [["far", "same_excluding_receiver", "first", "control", "load", "count"],
                              *[[int(f), int(q), LABEL[k], LABEL[l], LABEL[h], v]
                                for (f, q, k, l, h), v in sorted(share.items())]],
        "pair_cases.csv": [["event", "mask", "root", "b", "c", "d", "f", "g", "h", "j",
                            "first", "time_1", "control", "time_2_control", "load", "time_2_load"],
                           *[[flag, *row] for flag, row in sorted(examples.items())]]
    }


if __name__ == "__main__":
    publish(run(), sys.argv[1])

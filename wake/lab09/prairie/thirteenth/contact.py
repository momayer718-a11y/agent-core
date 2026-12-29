"""One missing undirected edge for one transition, then permanent restoration."""
from collections import Counter
from fractions import Fraction
from functools import cache
from itertools import combinations, permutations, product
from common import bits, code, edges, graph, listed, new, table
from phase import arrows, cyclic_edges, delta, flat, tick
from regular import connected, cores, split_and_erase


def representatives(n):
    pairs = list(combinations(range(n), 2))
    index = {pair: 1 << i for i, pair in enumerate(pairs)}
    maps = [[index[tuple(sorted((perm[i], perm[j])))] for i, j in pairs]
            for perm in permutations(range(n))]
    unused = bytearray([1]) * (1 << len(pairs))
    for mask in range(len(unused)):
        if not unused[mask]:
            continue
        active = list(bits(mask))
        orbit = {sum(mapping[k] for k in active) for mapping in maps}
        for value in orbit:
            unused[value] = 0
        near = graph(n, (pairs[k] for k in active))
        if connected(near):
            yield mask, len(orbit), near


def missing(near, a, b):
    rows = list(near)
    assert rows[a] & (1 << b)
    rows[a] &= ~(1 << b)
    rows[b] &= ~(1 << a)
    return tuple(rows)


def shortest(near, a, b):
    seen = {a}
    queue = [a]
    distance = 0
    while queue:
        distance += 1
        later = []
        for i in queue:
            for j in bits(near[i]):
                if j == b:
                    return distance
                if j not in seen:
                    seen.add(j)
                    later.append(j)
        queue = later
    return None


def profile(near, start, cap):
    """First repeat and exact average at each site. Time zero is start."""
    position, changes = {}, []
    x = start
    while x not in position and len(changes) < cap:
        position[x] = len(changes)
        y = tick(near, x)
        changes.append(tuple(int(a != b) for a, b in zip(x, y)))
        x = y
    if x not in position:
        return None, None, None
    prefix = position[x]
    period = len(changes)-prefix
    counts = list(map(sum, zip(*changes[prefix:])))
    assert max(counts) == min(counts)
    return Fraction(counts[0], period), prefix, period


def source(near, x, v, u):
    return ((x[u]-x[v]) % 3 == 1 and
            sum((x[j]-x[v]) % 3 == 1 for j in bits(near[v])) == 1 and
            any((x[j]-x[u]) % 3 == 1 for j in bits(near[u])))


def witness(near, v, u):
    for z in bits(near[u]):
        if z != v and not (near[v] >> z & 1) and near[v] & near[z] == 1 << u:
            return z
    return None


def trial(n, mask, weight, near):
    fixed = {}
    cold = []
    for x in product(range(3), repeat=n):
        result = fixed[x] = profile(near, x, 3**n)
        assert result[0] is not None and (result[0] == 0) == flat(near, x)
        if not result[0]:
            cold.append(x)
    tally, detail = Counter(), []
    slips, first = Counter(), {}
    failures = []
    for a, b in edges(near):
        removed = missing(near, a, b)
        dist = shortest(removed, a, b)
        g = dist + 1 if dist is not None else None
        for x in cold:
            y = tick(removed, x)
            measured = fixed[y][0]
            jump = delta(y[a], y[b])-delta(x[a], x[b])-(y[b] != x[b])+(y[a] != x[a])
            predicted = []
            for v, u in ((a, b), (b, a)):
                if source(near, x, v, u):
                    predicted.append((v, u))
                    slips[v, u] += 1
                    first.setdefault((v, u), code(x))
            expected = Fraction(3, g) if predicted and g else Fraction(0)
            if (expected != measured or len(predicted) != int(abs(jump) == 3)
                    or jump not in (0, 3, -3)):
                failures.append((n, mask, a, b, code(x), code(y), str(expected), str(measured)))
            if measured == 1:
                circuits = cores(cyclic_edges(arrows(near, y)))
                pack, hit = split_and_erase(n, circuits)
                assert len(pack) == hit.bit_count() == 1
                assert all(r & (1 << a) and r & (1 << b) for r in circuits)
            tally[measured] += 1
        for v, u in ((a, b), (b, a)):
            z = witness(near, v, u)
            assert bool(slips[v, u]) == (z is not None), (n, mask, v, u)
            detail.append((n, mask, weight, v, u, g, z, slips[v, u],
                           first.get((v, u)), slips[v, u] if g else 0))
    total = len(cold)*len(edges(near))
    assert total == sum(tally.values())
    counts = (n, mask, weight, len(edges(near)), len(fixed), len(cold), total,
              sum(slips.values()), tally[0], total-tally[0]-tally[1], tally[1], len(failures))
    return counts, detail, tally, failures


def trace():
    near = graph(4, [(0, 1), (1, 2), (2, 0), (1, 3)])
    for name, moment, edge in (("none", -1, None), ("early", 1, (0, 1)),
                               ("late", 2, (0, 1)), ("leaf", 1, (1, 3))):
        x = (0, 1, 0, 2)
        for t in range(10):
            if t:
                x = tick(missing(near, *edge) if t == moment else near, x)
            yield name, t, code(x)


def tail_graph(g):
    return graph(g+1, [(i, (i+1) % g) for i in range(g)] + [(1, g)])


def comparison(g):
    cycle = tail_graph(g)
    tree = missing(cycle, g//2, g//2+1)
    x = (0, 1) + (0,)*(g-2) + (2,)
    assert flat(cycle, x) and flat(tree, x)
    common = all(Counter(x[j] for j in bits(cycle[i])) ==
                 Counter(x[j] for j in bits(tree[i])) for i in (0, 1))
    a, b = [tick(missing(near, 0, 1), x) for near in (cycle, tree)]
    fast, u, v = profile(cycle, a, 10*g*g)
    stop, w, z = profile(tree, b, 10*g*g)
    divergence = None
    for t in range(1, 10*g*g+1):
        if a[:2] != b[:2]:
            divergence = t
            break
        a, b = tick(cycle, a), tick(tree, b)
    return (g, int(common), divergence, str(fast), u, v, str(stop), w, z,
            int(fast is None or stop is None))


def outputs():
    rows, arc, speeds, mismatch = [], [], [], []
    summaries = []
    for n in range(3, 7):
        rate, metrics = Counter(), Counter()
        for mask, weight, near in representatives(n):
            counts, detail, tally, failed = trial(n, mask, weight, near)
            rows.append(counts)
            arc.extend(detail)
            mismatch.extend(failed)
            metrics["classes"] += 1
            metrics["graphs"] += weight
            for label, value in zip("starts cold trials slips still slow full errors".split(),
                                    counts[4:], strict=True):
                metrics[label] += value*weight
            metrics["simulated"] += counts[6]
            for speed, count in tally.items():
                rate[speed] += count*weight
        summaries.append((n, *(metrics[k] for k in HEADER.split()[1:])))
        speeds.extend((n, f.numerator, f.denominator, count) for f, count in sorted(rate.items()))
    return {
        "contact_totals.csv": table(HEADER, summaries),
        "contact_classes.csv": table("n graph weight edges starts cold trials slips still slow full errors",
                                     rows),
        "oriented.csv": table("n graph weight v u g z slips first persistent", arc),
        "speeds.csv": table("n numerator denominator trials", speeds),
        "exceptions.csv": table("n graph a b start post predicted actual", mismatch),
        "switch.csv": table("schedule tick state", trace()),
        "tails.csv": table("g same_counts first_difference speed lead period tree_speed tree_lead "
                           "tree_period cut", (comparison(g) for g in range(3, 31))),
    }


HEADER = "n classes graphs starts cold simulated trials slips still slow full errors"


if __name__ == "__main__":
    new(outputs())

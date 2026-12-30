"""Independent enumeration audit. Only the standard library and the saved CSVs."""

from collections import Counter, defaultdict
from csv import DictReader
from itertools import combinations
from math import comb
from pathlib import Path


def rows(name):
    with Path(name).open(encoding="utf-8", newline="") as stream:
        yield from DictReader(stream)


def connected_counts():
    # Partition all labelled graphs by the size of the component containing zero.
    c = [0, 1]
    for n in range(2, 8):
        total = 2**comb(n, 2)
        total -= sum(comb(n-1, k-1)*c[k]*2**comb(n-k, 2) for k in range(1, n))
        c.append(total)
    return c


def check_labels(n, weights):
    """Generate orbits by adjacent transpositions, without a table of permutations."""
    pairs = list(combinations(range(n), 2))
    rules = []
    for a in range(1, n-1):
        masks = defaultdict(int)
        for b in range(n):
            if b not in (a, a+1):
                low = pairs.index(tuple(sorted((a, b))))
                high = pairs.index(tuple(sorted((a+1, b))))
                masks[high-low] |= 1 << low
        rules.append(tuple(masks.items()))
    visited = bytearray(2**len(pairs))
    for start, size in sorted(weights.items()):
        assert not visited[start]
        visited[start] = 1
        orbit = [start]
        for x in orbit:
            for rule in rules:
                y = x
                for dist, low in rule:
                    flip = (x ^ (x >> dist)) & low
                    y ^= flip | (flip << dist)
                if not visited[y]:
                    assert y > start
                    visited[y] = 1
                    orbit.append(y)
        assert len(orbit) == size, (n, start, size)
    assert sum(visited) == sum(weights.values()) == connected_counts()[n]


class World:
    """Build possible writes by adding one neighbor to every smaller connected set."""

    def __init__(self, n, graph):
        self.n = n
        adj = [set() for _ in range(n)]
        for k, (a, b) in enumerate(combinations(range(n), 2)):
            if graph >> k & 1:
                adj[a].add(b)
                adj[b].add(a)
        self.adj = adj
        by_size = {1: {frozenset([v]) for v in range(n)}}
        for k in range(2, n+1):
            by_size[k] = {s | {v} for s in by_size[k-1] for u in s for v in adj[u] if v not in s}
        assert len(by_size[n]) == 1
        self.writes = {k: sorted(sum(1 << j for j in s) for s in group)
                       for k, group in by_size.items()}
        self.reads = masks = sorted(s for group in self.writes.values() for s in group if s & 1)
        # All possible prefixes are subsets of one reachable maximum.
        self.reach = [max(s for s in masks if not f or not (s >> f & 1)) for f in range(n)]
        # All known failures other than read sites are still possible.
        # Bit 0 denotes no fault, bit n denotes the still-unknown case.
        full = (1 << n)-1
        self.unknown = 1 << n
        self.states = [(s, v) for s in masks for v in range(n) if s >> v & 1]
        index = {pair: i for i, pair in enumerate(self.states)}
        assert index[1, 0] == 0
        self.valid = [(full ^ s) | 1 | self.unknown for s, _ in self.states]
        self.next = [[(index[s | (1 << j), j], (1 << j) & ~s) for j in adj[v]]
                     for s, v in self.states]

    def budgets(self, ok):
        """Least budgets via the set of winning states, increasing by one attempt."""
        n, u = self.n, self.unknown
        win = [self.valid[i] if ok[s] else 0 for i, (s, _) in enumerate(self.states)]
        prices = [None]*(n+1)
        remaining = set(range(n+1))
        depth = 0
        while True:
            for f in list(remaining):
                if win[0] >> f & 1:
                    prices[f] = depth
                    remaining.remove(f)
            if not remaining:
                break
            following = win.copy()
            for i, moves in enumerate(self.next):
                if win[i] == self.valid[i]:
                    continue
                result = win[i]
                for target, failure in moves:
                    possible = win[target]
                    # A known-fault bit survives only if the destination is usable.
                    result |= possible & (u-1)
                    # A new probe must work both when it succeeds and, at the same
                    # budget minus one, when a previously unknown failure is found.
                    if possible & u and (not failure or win[i] & failure):
                        result |= u
                    if result == self.valid[i]:
                        break
                following[i] = result
            if following == win:
                break
            win = following
            depth += 1
        return prices[:-1], prices[-1]

    def replay(self, word, ok, failed=0, fallback=None):
        assert word and word[0] == "0"
        pos = 0
        read = 1
        hit = False
        steps = list(map(int, word[1:]))
        cost = 0
        while steps:
            j = steps.pop(0)
            assert not ok[read] and j in self.adj[pos]
            cost += 1
            if j == failed and failed:
                assert not hit and fallback and int(fallback[0]) == pos
                steps = list(map(int, fallback[1:]))
                hit = True
            else:
                read |= 1 << j
                pos = j
        assert bool(fallback) == hit and ok[read]
        assert not failed or not read >> failed & 1
        return cost

    def check_costs(self, row, ok):
        prices, blind = self.budgets(ok)
        assert prices == [int(z) if z != "-" else None for z in row["distances"].split(".")]
        fixed = row["known"].split(".")
        assert len(fixed) == self.n
        for f, path in enumerate(fixed):
            assert (prices[f] is not None) == ok[self.reach[f]]
            if prices[f] is None:
                assert path == "-"
            else:
                assert self.replay(path, ok, f) == prices[f], (row, f, prices)
        if None in prices:
            assert blind is None and not any(row[k] for k in ("M", "A", "main", "backups", "gap"))
            return None, None
        m = max(prices)
        assert m == int(row["M"]) and blind == int(row["A"]), (row, prices, blind)
        assert blind-m == int(row["gap"])
        backups = [""] + row["backups"].split(".")
        assert len(backups) == self.n
        costs = [self.replay(row["main"], ok, f, alternative)
                 for f, alternative in enumerate(backups)]
        assert max(costs) == blind, (row, costs)
        return m, blind

    def review(self, row):
        n, q = self.n, int(row["q"])
        # Absence of any disjoint candidate is evaluated directly for each prefix.
        hidden = {r: next((s for s in self.writes[q] if not s & r), None) for r in self.reads}
        ok = {r: candidate is None for r, candidate in hidden.items()}
        m, a = self.check_costs(row, ok)
        values = Counter(graphs=1, worlds=n, prefixes=len(self.reads),
                         enough_prefixes=sum(ok.values()),
                         impossible_worlds=sum(not ok[c] for c in self.reach),
                         unsolved=int(m is None), zero=int(m == 0), positive=int(bool(m)))
        examples = {}

        def mark(key, f=None, r=None):
            values[key] += 1
            examples.setdefault(key, (f, r, hidden.get(r), m, a))

        if not ok[1]:
            mark("local_miss", 0, 1)
        for f, c in enumerate(self.reach):
            if not ok[c] and all(s & c or s >> f & 1 for s in self.writes[q]):
                mark("drop_failed", f, c)
            if not ok[c] and c.bit_count() > n//2:
                mark("majority_final", f, c)
            if ok[c] and n-c.bit_count() >= q:
                mark("count_holds_final", f, c)
        for r in self.reads:
            if not ok[r] and r.bit_count() > n//2:
                mark("majority_prefix", 0, r)
            if ok[r] and n-r.bit_count() >= q:
                mark("count_holds_prefix", 0, r)
        if m:
            assert m+1 <= a <= 3*m-1
            if a > m:
                mark("extra")
            if a > 2*m:
                mark("over_twice")
            if a == 3*m-1:
                mark("tight")
        elif m == 0:
            assert a == 0
        return values, examples


def tables():
    routes = defaultdict(dict)
    for name in ("walks_small.csv", "walks_7a.csv", "walks_7b.csv"):
        for row in rows(name):
            n, graph, q = (int(row[k]) for k in ("n", "graph", "q"))
            assert 2 <= n <= 7 and 2 <= q <= n and q not in routes[n, graph]
            routes[n, graph][q] = row
    stats = defaultdict(Counter)
    first = {}
    by_class, labelled = Counter(), Counter()
    for n in range(2, 8):
        weights = {}
        for size, graph in sorted(routes):
            if size != n:
                continue
            data = routes[n, graph]
            assert set(data) == set(range(2, n+1))
            weight, = {int(row["weight"]) for row in data.values()}
            weights[graph] = weight
            world = World(n, graph)
            for q, row in sorted(data.items()):
                try:
                    values, details = world.review(row)
                except AssertionError as err:
                    raise AssertionError((row, err.args)) from err
                if row["M"]:
                    pair = int(row["M"]), int(row["A"])
                    by_class[pair] += 1
                    labelled[pair] += weight
                stats[n, q, "class"].update(values)
                stats[n, q, "label"].update({k: v*weight for k, v in values.items()})
                for name, example in details.items():
                    first.setdefault(name, (n, graph, q, *example))
        check_labels(n, weights)
    for row in rows("costs.csv"):
        m, a, gap, reps, weight = map(int, row.values())
        assert gap == a-m
        assert reps == by_class.pop((m, a)) and weight == labelled.pop((m, a))
    assert not by_class and not labelled
    saved = list(rows("counts.csv"))
    assert len(saved) == len(stats)
    total = Counter()
    for row in saved:
        unit = row.pop("unit")
        key = int(row.pop("n")), int(row.pop("q")), unit
        computed = stats.pop(key)
        assert Counter({k: int(v) for k, v in row.items()}) == computed, key
        if unit == "class":
            total.update(computed)
    assert not stats
    for row in rows("examples.csv"):
        name = row.pop("case")
        assert tuple(int(v) if v else None for v in row.values()) == first.pop(name, (None,)*8)
    assert not first
    return total


def stress():
    """Check all attempted reads along the two-arm walks, including failed attempts."""
    tests = {}
    for row in rows("arms.csv"):
        m, n, q, f = (int(row[k]) for k in ("m", "n", "q", "failed"))
        assert (m, f) not in tests and n == 4*m-1 and q == 2*m
        # Cycle order uses both arms. The tails increment from each endpoint.
        ring = list(range(m+1))+list(range(2*m, m, -1))
        adj = [set() for _ in range(n)]
        for j, x in enumerate(ring):
            y = ring[j-1]
            adj[x].add(y)
            adj[y].add(x)
        for x in range(2*m+1, n):
            y = {2*m+1: m, 3*m: 2*m}.get(x, x-1)
            adj[x].add(y)
            adj[y].add(x)
        # The connected witness must be reached, and at least m moves are needed.
        target = set(range(2*m, n)) | {m}
        assert len(target) == q
        dist = {0: 0}
        order = [0]
        for x in order:
            for y in adj[x]:
                if y not in dist and (not f or y != f):
                    order.append(y)
                    dist[y] = dist[x]+1
        assert min(dist[x] for x in target if x in dist) == m == int(row["known"])
        read = {0}
        i = 0
        stops = 0
        attempts = list(map(int, row["attempts"].split(".")))
        for j in attempts:
            assert j in adj[i] and not read.intersection(target)
            if f and j == f:
                stops += 1
            else:
                read.add(j)
                i = j
        assert stops == int(row["stopped"]) == int(0 < f <= m)
        assert len(attempts) == int(row["cost"]) == (m+2*f-1 if stops else m)
        left = set(range(n))-read
        widths = []
        while left:
            part = [left.pop()]
            for x in part:
                for y in adj[x] & left:
                    part.append(y)
                    left.remove(y)
            widths.append(len(part))
        assert max(widths) == int(row["largest"]) < q
        tests[m, f] = len(attempts)
    assert set(tests) == {(m, f) for m in range(1, 33) for f in range(4*m-1)}
    for m in range(1, 33):
        assert max(tests[m, f] for f in range(4*m-1)) == 3*m-1
    return len(tests)


def run():
    tests = stress()
    counts = tables()
    return counts["graphs"], counts["worlds"], counts["prefixes"], tests


if __name__ == "__main__":
    print("Verified graph-size pairs, known scenarios, read subsets and stress cases", run())

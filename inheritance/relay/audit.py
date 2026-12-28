"""Independent set-based search over permissible commitment schedules."""

from collections import Counter
from itertools import combinations, product
from json import dumps
from random import Random

from inheritance.relay import (
    bridge,
    extension,
    repair,
    schedule_truth,
    successor,
    worlds,
)
from inheritance.relay.evidence import Goal
from invention.methods import oak


def parts(names):
    return [
        frozenset(sub) for n in range(len(names) + 1) for sub in combinations(names, n)
    ]


def antichains(names):
    choices = parts(names)[1:]
    return [
        tuple(choices.index(c) + 1 for c in sub)
        for sub in parts(choices)
        if not any(x < y for x in sub for y in sub)
    ]


def shape(world):
    g = world.goal

    def subset(mask):
        return frozenset(x for i, x in enumerate(g.items) if mask >> i & 1)

    def mask(group):
        return sum(1 << i for i, x in enumerate(g.items) if x in group)

    exceptions = {(v, subset(q)) for v, q in world.exceptions}
    forbidden = {
        v: [subset(edge) for edge in edges]
        for v, edges in zip(g.venues, world.edges, strict=True)
    }

    def conflicts(v, kept):
        return (v, kept) not in exceptions and any(
            edge <= kept for edge in forbidden[v]
        )

    protected = subset(g.protected)
    available = set(g.items) - protected
    prices = dict(zip(g.items, g.values, strict=True))
    allrows = []
    for gone in parts(sorted(available)):
        kept = frozenset(g.items) - gone
        how_many = sum(not conflicts(v, kept) for v in g.venues)
        allrows.append(
            (gone, how_many, sum(prices[x] for x in gone), tuple(sorted(gone)))
        )
    return protected, prices, conflicts, mask, allrows


def search(world, allrows, stats):
    g = world.goal
    targets = []
    minimum = []
    stop = None
    for q in range(g.k, len(g.venues) + 1):
        feasible = sorted(
            (cost, names, gone) for gone, count, cost, names in allrows if count >= q
        )
        if not feasible:
            stop = q
            stats["partial" if targets else "unreachable"] += 1
            break
        minimum.append(feasible[0][0])
        targets.append(feasible)
        if len(feasible) > 1 and feasible[0][0] == feasible[1][0]:
            stats["target_ties"] += 1
    answer = {
        "first_impossible": stop,
        "peak_regret": None,
        "total_regret": None,
        "steps": [],
    }
    if not targets:
        return answer
    # A tree of actual permissible whole chains. No assignment of exit times,
    # bitset inference, feasibility probe, or two-stage dynamic program.
    winner = None
    ties = 0

    def visit(t, already, peak, total, chain):
        nonlocal winner, ties
        if winner is not None and (peak, total) > winner[:2]:
            return
        if t == len(targets):
            if winner is None or (peak, total) < winner[:2]:
                ties = 0
            ties += 1
            candidate = (peak, total, chain)
            if winner is None or candidate < winner:
                winner = candidate
            return
        for cost, names, cancel in targets[t]:
            delta = cost - minimum[t]
            if winner is not None and max(peak, delta) > winner[0]:
                break
            if already <= cancel:
                visit(t + 1, cancel, max(peak, delta), total + delta, chain + (names,))

    visit(0, frozenset(), 0, 0, ())
    peak, total, chain = winner
    if ties > 1:
        stats["canonical_ties"] += 1
    if peak:
        stats["nonzero_regret"] += 1
    if len(set(chain)) > 1:
        stats["changing_chain"] += 1
    answer.update(
        peak_regret=peak,
        total_regret=total,
        steps=[
            {
                "k": g.k + i,
                "cancel": list(names),
                "independent_loss": minimum[i],
                "loss": (cost := next(row[0] for row in targets[i] if row[1] == names)),
                "regret": cost - minimum[i],
            }
            for i, names in enumerate(chain)
        ],
    )
    return answer


def run(world, stats, allow_invalid=False):
    g = world.goal
    protected, prices, conflicts, mask, allrows = shape(world)
    expected = search(world, allrows, stats)
    rows = []
    calls = Counter()

    def ask(v, batch):
        assert v in g.venues and 1 <= len(batch) <= 32
        labels = []
        for group in batch:
            assert len(group) == len(set(group)) and set(group) <= set(g.items)
            bad = conflicts(v, frozenset(group))
            rows.append((v, mask(group), bad))
            labels.append(bad)
        calls["ask"] += 1
        return tuple(labels)

    def discover(*args):
        calls["oak"] += 1
        return oak.solve(*args)

    def fix(*args):
        calls["repair"] += 1
        return repair.repair(*args, discover)

    def third(items, p, lock, venues, k, cb):
        assert lock >= protected and p == prices
        calls["tour"] += 1
        out = successor.tour(items, p, lock, venues, k, cb, fix)
        feasible = [
            (cost, names)
            for gone, count, cost, names in allrows
            if count >= k and not (gone & lock)
        ]
        low = min((cost for cost, names in feasible), default=None)
        truth = sorted(names for cost, names in feasible if cost == low)
        if not allow_invalid:
            assert sorted(tuple(sorted(row)) for row in out) == truth, (
                world,
                lock,
                k,
                out,
                truth,
            )
        if len(truth) > 1:
            calls["tour_tied"] += 1
        return out

    got = bridge.schedule(
        g.items, prices.copy(), protected, g.venues, g.k, ask, extension.extend, third
    )

    def serialized(x):
        return dumps(x, sort_keys=True, allow_nan=False)

    scored = schedule_truth.score(world)
    verdict = schedule_truth.judge(g, rows, got)
    if not allow_invalid:
        assert serialized(got) == serialized(expected), (world, expected, got)
        assert serialized(scored) == serialized(expected), (world, expected, scored)
        assert verdict == "proved", (world, got, rows, verdict)
    stats["cases"] += 1
    stats["protected"] += bool(g.protected)
    stats["proofs_checked"] += 1
    stats["unprotected_all"] += not g.protected
    stats["all_protected"] += bool(g.protected and g.full == g.protected)
    stats["logical_groups"] += len(rows)
    stats["all_four"] += bool(calls["oak"])
    stats["used_repair"] += bool(calls["repair"])
    stats["max_tour_calls"] = max(stats["max_tour_calls"], calls["tour"])
    stats.update(calls)
    return {
        "expected": expected,
        "got": got,
        "scored": scored,
        "verdict": verdict,
        "rows": rows,
    }


def exhaustive(n, v):
    names = tuple("CBA"[:n])
    venues = tuple("QZR"[:v])
    prices = ((1,) * n, (1, 2, 3)[:n], (3, 4, 3)[:n])
    families = antichains(names)
    for rule in product(families, repeat=v):
        # Binary mask order (powers of two) differs from combinations order.
        ordered = parts(names)
        edges = tuple(
            tuple(
                sum(1 << i for i, x in enumerate(names) if x in ordered[q])
                for q in triggers
            )
            for triggers in rule
        )
        for lock, k, p in product(range(1 << n), range(1, v + 1), prices):
            yield worlds.World(Goal(names, p, lock, venues, k), edges)


def random_cases(count=500, seed=201943):
    r = Random(seed)
    for i in range(count):
        n = r.randint(3, 7)
        v = r.randint(2, 4)
        items = tuple(
            r.sample(["X", "⏳", "左", "Aa", "é", "é", "A", "Z", "a", "尾"], n)
        )
        values = tuple(
            r.choice([1, 1, 1, 2, 2, 3, 5, 6, 7]) if i % 3 else 1 for _ in items
        )
        protected = sum(1 << j for j in range(n) if r.random() < 0.18)
        venues = tuple("QWER"[:v])
        k = 1 if i % 2 else r.randint(1, v)
        edges = tuple(
            tuple(r.randint(1, (1 << n) - 1) for _ in range(r.randint(0, 7)))
            for _ in venues
        )
        yield worlds.World(Goal(items, values, protected, venues, k), edges)


def study():
    if not __debug__:
        raise RuntimeError("use Python without -O to run reference checks")
    reports = {}
    for label, scenes in (
        ("two_items", exhaustive(2, 3)),
        ("three_items", exhaustive(3, 2)),
        ("extra", random_cases()),
    ):
        stats = Counter()
        for w in scenes:
            run(w, stats)
        reports[label] = dict(stats)
    return reports


if __name__ == "__main__":
    print(dumps(study(), sort_keys=True, indent=2))

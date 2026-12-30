"""Additional control: a job can also occupy other ports' primary positions.

For each receiver, D is the set of senders that occupy it as a side effect.
Such markers are left even when the sender's own primary was already present.
The bits for different receivers are free, so their histories factor exactly.
"""

import itertools
import json
import math
from collections import Counter, defaultdict
from unittest import TestCase

from rotation import actual, masks, partitions, rotations, unseen, visits

CHECK = TestCase()


def _responses(blockers, history):
    return tuple(not (blockers & prefix) for prefix in history)


def _families(n, orders):
    observations = [[] for _ in range(n)]
    for order in orders:
        for port, earlier in visits(order):
            observations[port].append(earlier)
    by_port = []
    classes = []
    for p, sequence in enumerate(observations):
        groups = defaultdict(list)
        for bits in range(1 << n):
            if not bits & (1 << p):
                groups[_responses(bits, sequence)].append(bits)
        classes.append(groups)
        by_port.append({d: group for group in groups.values() for d in group})
    return by_port, classes


def _score(candidates, prefix):
    possible = {not (mask & prefix) for mask in candidates}
    return "?" if len(possible) != 1 else "+" if possible.pop() else "-"


def _arm(n, orders, weights):
    candidates, classes = _families(n, orders)
    cap = math.prod(len(row) for row in candidates)
    histories = math.prod(len(c) for c in classes)
    distinctive = math.prod(sum(len(group) == 1 for group in c.values()) for c in classes)
    if n == 4:
        # Explicitly enumerate every directed assignment for a check on the product.
        histogram = Counter(itertools.product(*[
            [sig for sig, group in c.items() for _ in group] for c in classes
        ]))
        CHECK.assertEqual((sum(histogram.values()), len(histogram),
                           sum(value == 1 for value in histogram.values())),
                          (cap, histories, distinctive))

    # Count directed worlds by local blocker set. Every choice for the
    # remaining receivers contributes another copy of the same local query.
    full = Counter(correct=0, wrong=0, abstain=0)
    for (p, prefix), weight in weights.items():
        for truth, group in candidates[p].items():
            label = "+" if not truth & prefix else "-"
            prediction = _score(group, prefix)
            field = "abstain" if prediction == "?" else "correct" if label == prediction else "wrong"
            full[field] += weight * (cap // len(candidates[p]))

    # Restrict the generator to shared positions. The estimator does not get
    # that restriction. This is a separate denominator.
    sizes = Counter()
    limited = Counter(correct=0, wrong=0, abstain=0)
    matches = Counter()
    for assignment in partitions(n):
        incoming = [mask ^ (1 << p) for p, mask in enumerate(masks(assignment))]
        consistent = [candidates[p][d] for p, d in enumerate(incoming)]
        size = math.prod(map(len, consistent))
        sizes[size] += 1
        width = max(Counter(assignment).values())
        if size == 1:
            matches[str(width)] += 1
        for (p, prefix), weight in weights.items():
            label = "+" if not incoming[p] & prefix else "-"
            prediction = _score(consistent[p], prefix)
            field = "abstain" if prediction == "?" else "correct" if label == prediction else "wrong"
            limited[field] += weight
    CHECK.assertEqual(sum(full.values()), cap * sum(weights.values()))
    CHECK.assertEqual(sum(limited.values()), sum(sizes.values()) * sum(weights.values()))
    return {
        "directed": {"worlds": cap, "distinct_histories": histories, "unique": distinctive,
                     "prediction_counts": dict(full)},
        "shared_generator": {"worlds": sum(sizes.values()), "unique": sizes[1],
                             "unique_by_largest_group": dict(matches),
                             "max_compatible": max(sizes), "prediction_counts": dict(limited)},
    }


def _twins(n, tests):
    one = (0,) * n
    many = tuple(range(n))
    turns = rotations(n)
    for row in turns:
        CHECK.assertEqual(actual(one, row), actual(many, row, neighbor=True))
    incoming = [1 << ((p - 1) % n) for p in range(n)]
    family, _ = _families(n, turns)
    risky = Counter(correct=0, wrong=0, abstain=0)
    safe = Counter(correct=0, wrong=0, abstain=0)
    measured = 0
    for i, row in enumerate(tests):
        new = 0
        for p, prefix in visits(row):
            fresh = not (prefix & incoming[p])
            if fresh:
                new |= 1 << p
            risky["correct" if fresh == (prefix == 0) else "wrong"] += 1
            prediction = _score(family[p][incoming[p]], prefix)
            if prediction == "?":
                safe["abstain"] += 1
            else:
                safe["correct" if (prediction == "+") == fresh else "wrong"] += 1
        if n == 4 or i in (0, len(tests) - 1):
            CHECK.assertEqual(actual(many, row, neighbor=True), new)
            CHECK.assertEqual(actual(one, row), 1 << row[0])
            measured += 1
    return {"true_world": "neighbor", "physical_test_orders_per_twin": measured,
            "predict_as_shared": dict(risky), "allow_extra_markers": dict(safe)}


def run(n: int) -> dict:
    ring, tests = rotations(n), unseen(n)
    weights = Counter(query for row in tests for query in visits(row))
    return {
        "ports": n, "training_rows": 2 * n, "test_orders": len(tests),
        "forward_twice": _arm(n, ring * 2, weights),
        "forward_reverse": _arm(n, ring + [row[::-1] for row in ring], weights),
        "unidirectional_twins": _twins(n, tests),
    }


if __name__ == "__main__":
    print(json.dumps(run(4), sort_keys=True, indent=2))

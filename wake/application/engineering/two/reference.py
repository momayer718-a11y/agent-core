"""Independent checks using root labels, sets and circular distance extrema.

Only library imports. This verifier does not import the generator, trainer,
prediction program or erasure solver.
"""

import itertools
import json
import math
from collections import Counter, defaultdict
from unittest import TestCase

CHECK = TestCase()
NAMES = ("current", "context", "joined", "model")


def groupings(n):
    # Each group names itself by the smallest port in it.
    return [g for g in itertools.product(*(range(i + 1) for i in range(n)))
            if all(g[x] == x for x in g)]


def prefix_orders(n):
    # Select by local step, independently of the training schedule builder.
    counts = Counter()
    for row in itertools.permutations(range(n)):
        steps = {(a - b) % n for a, b in zip(row, row[1:])}
        if steps in ({1}, {n - 1}):
            continue
        for i, port in enumerate(row):
            counts[port, frozenset(row[:i])] += 1
    return counts


def _bits(ports, names):
    return sum(2 ** names[i] for i in ports)


def _trace(groups, orders):
    return tuple(frozenset(min(ports, key=row.index) for ports in set(groups))
                 for row in orders)


def _fit(log, orders, options, names):
    size = len(names)
    known = [(set(), set()) for _ in names]
    votes = [0] * size
    for first, row in zip(log, orders):
        for i, p in enumerate(row):
            fresh = p in first
            votes[p] += 1 if fresh else -1
            known[p][int(fresh)].add(frozenset(row[:i]))
    graph = [{i} for i in range(size)]
    for p, (busy, free) in enumerate(known):
        for prior in busy:
            for x in prior:
                if prior - {x} in free:
                    graph[p].add(x)
                    graph[x].add(p)
    components = []
    for p in range(size):
        connected = {p}
        todo = [p]
        while todo:
            for other in graph[todo.pop()] - connected:
                connected.add(other)
                todo.append(other)
        components.append(connected)

    rows = [None] * size
    family = []
    for p, (busy, free) in enumerate(known):
        family.append({world[p] for world in options})
        maximal = [x for x in free if not any(x < y for y in free)]
        minimal = [x for x in busy if not any(x > y for y in busy)]
        rows[names[p]] = [
            "+" if votes[p] > 0 else "-" if votes[p] < 0 else "?",
            sorted(_bits(x, names) for x in maximal), sorted(_bits(x, names) for x in minimal),
            _bits(components[p], names), sorted(_bits(x, names) for x in family[p]),
        ]
    return known, components, family, rows


def _answer(fit, names, p, earlier):
    known, components, family, rows = fit
    busy, free = known[p]
    more = any(earlier <= x for x in free)
    less = any(earlier >= x for x in busy)
    context = "?" if more == less else "+" if more else "-"
    joined = "-" if earlier & components[p] else "+"
    new = sum(not (earlier & group) for group in family[p])
    model = "+" if new == len(family[p]) else "-" if not new else "?"
    return rows[names[p]][0] + context + joined + model


def _prediction_check(n, worlds, orders, names, weights, report, packet, predictions):
    lookup = {json.dumps(rule): i for i, rule in enumerate(packet["rules"])}
    questions = {tuple(pair): i for i, pair in enumerate(packet["queries"])}
    CHECK.assertEqual(len(lookup), len(packet["rules"]))
    CHECK.assertEqual(len(questions), len(weights))
    CHECK.assertEqual(set(questions),
                      {(names[p], _bits(s, names)) for p, s in weights})
    used = set()
    for schedule, batches in orders.items():
        groups = defaultdict(list)
        for g in worlds:
            groups[_trace(g, batches)].append(g)
        counts = [Counter(correct=0, abstain=0, wrong=0, perfect_worlds=0) for _ in NAMES]
        exact = 0
        for log, options in groups.items():
            fit = _fit(log, batches, options, names)
            pos = lookup[json.dumps(fit[-1])]
            used.add(pos)
            for truth in options:
                exact += tuple(fit[1]) == truth
                perfect = [True] * len(NAMES)
                for (p, history), weight in weights.items():
                    i = questions[names[p], _bits(history, names)]
                    word = _answer(fit, names, p, history)
                    CHECK.assertEqual(predictions[pos][i], word)
                    label = "-" if history & truth[p] else "+"
                    for j, mark in enumerate(word):
                        kind = "correct" if mark == label else "abstain" if mark == "?" else "wrong"
                        counts[j][kind] += weight
                        perfect[j] &= mark == label
                for j, right in enumerate(perfect):
                    counts[j]["perfect_worlds"] += right
        CHECK.assertEqual(report["scores"][schedule], dict(zip(NAMES, counts)))
        CHECK.assertEqual(report["wiring"][schedule], {
            "distinct_histories": len(groups), "unique_worlds": sum(len(g) == 1 for g in groups.values()),
            "max_compatible": max(map(len, groups.values())), "joined_exact": exact})
    CHECK.assertEqual(len(used), len(lookup))
    CHECK.assertEqual(report["questions_per_method_and_schedule"], len(worlds) * sum(weights.values()))


def _omission_check(worlds, ring, damage, errors):
    n = len(ring)
    traces = [_trace(g, ring) for g in worlds]
    differences = Counter()
    for a, b in itertools.combinations(traces, 2):
        differences[frozenset(i * n + p for i in range(n) for p in a[i] ^ b[i])] += 1
    shortest = min(map(len, differences))
    CHECK.assertEqual(shortest, 4)
    CHECK.assertEqual(damage["erased_replies"], {
        "min_changed_replies": shortest,
        "minimal_size_erasure_sets": sum(len(d) == shortest for d in differences),
        "pairs_at_minimum": sum(k for d, k in differences.items() if len(d) == shortest)})
    for k, name in ((1, "lost_one"), (2, "lost_two")):
        unique = collisions = largest = 0
        for kept in itertools.combinations(range(n), n - k):
            sizes = Counter(tuple(log[i] for i in kept) for log in traces)
            unique += sum(v == 1 for v in sizes.values())
            collisions += len(sizes) < len(worlds)
            largest = max(largest, max(sizes.values()))
        CHECK.assertEqual(damage[name], {"sets": math.comb(n, k), "unique": unique,
                          "world_cases": len(worlds) * math.comb(n, k),
                          "sets_allowing_ambiguity": collisions, "largest_family": largest})
    CHECK.assertEqual(damage["one_row_cycle_recovered"], n * len(worlds))
    adjacent = sum(g[i] == g[i - 1] for g in worlds for i in range(n))
    CHECK.assertEqual(damage["one_row_joined_exact"], len(worlds) * n - adjacent)
    revealed = n * sum(sum(len(row) > 1 for row in set(g)) for g in worlds)
    CHECK.assertEqual(damage["silent_step_pairs"],
                      {"different": revealed, "same": n * n * len(worlds) - revealed})
    for key, mult in (("one_bad", n * n), ("erase_three", math.comb(n * n, 3)),
                      ("erase_one_bad_one", n * n * (n * n - 1))):
        CHECK.assertEqual(errors[key], {"cases": mult * len(worlds), "unique": mult * len(worlds)})
    tie = errors["two_bad_tie"]
    signals = []
    for raw, changes in zip(tie["worlds"], (tie["flip_in_first"], tie["flip_in_second"])):
        g = _to_groups(raw)
        observed = _trace(g, ring)
        positives = {n * k + p for k, row in enumerate(observed) for p in row}
        CHECK.assertEqual(len(set(changes)), 2)
        signals.append(positives ^ set(changes))
    CHECK.assertEqual(*signals)
    CHECK.assertNotEqual(*tie["worlds"])


def _limits(p, blockers, n, reverse):
    """Closest prior marker is necessary. More distant ones may be masked."""
    if not blockers:
        return set(), set()
    distances = [(p - x) % n for x in blockers]
    near, far = min(distances), max(distances)
    must = {(p - near) % n}
    if reverse:
        must.add((p - far) % n)
    may = {(p - d) % n for d in range(near, far + 1 if reverse else n)}
    return must, may


def _fanout_check(n, worlds, weights, fan):
    for name, both in (("forward_twice", False), ("forward_reverse", True)):
        directed = fan[name]["directed"]
        within = fan[name]["shared_generator"]
        bound = 2 ** (n * (n - 1))
        degree = 1 + n * (n - 1) // 2 if both else n
        CHECK.assertEqual(directed["worlds"], bound)
        CHECK.assertEqual(directed["distinct_histories"], degree ** n)
        CHECK.assertEqual(directed["unique"], (2 * n - 2 if both else 2) ** n)
        unique = Counter()
        for w in worlds:
            biggest = max(map(len, w))
            if biggest <= (2 if both else 1):
                unique[str(biggest)] += 1
        CHECK.assertEqual(within["unique_by_largest_group"], dict(unique))
        CHECK.assertEqual(within["unique"], sum(unique.values()))
        CHECK.assertEqual(within["max_compatible"], 2 ** (n * (n - (3 if both else 2))))
        for sample, total, shared in ((within, len(worlds), True), (directed, bound, False)):
            ambiguous = 0
            for p in range(n):
                if shared:
                    sets = [w[p] - {p} for w in worlds]
                else:
                    others = sorted(set(range(n)) - {p})
                    sets = [set(group) for k in range(n)
                            for group in itertools.combinations(others, k)]
                bounds = Counter((frozenset(a), frozenset(b))
                                 for a, b in (_limits(p, d, n, both) for d in sets))
                for (target, prefix), weight in weights.items():
                    if target != p:
                        continue
                    ambiguous += (total // len(sets)) * weight * sum(
                        count for (must, may), count in bounds.items()
                        if not (must & prefix) and may & prefix)
            CHECK.assertEqual(sample["prediction_counts"],
                              {"correct": total * sum(weights.values()) - ambiguous,
                               "abstain": ambiguous, "wrong": 0})
    orders = sum(weights.values()) // n
    delta = orders * (n - 2) // 2
    twin = fan["unidirectional_twins"]
    CHECK.assertEqual(twin["predict_as_shared"], {"correct": n * orders - delta,
                                                "wrong": delta, "abstain": 0})
    CHECK.assertEqual(twin["allow_extra_markers"], {"correct": n * orders - delta,
                                                   "wrong": 0, "abstain": delta})


def _to_groups(g):
    return tuple(frozenset(j for j in range(len(g)) if g[j] == label) for label in g)


def verify(n, scores, packet, answers, omissions, errors, fanout):
    names = {4: [2, 0, 3, 1], 6: [4, 1, 5, 2, 0, 3]}[n]
    worlds = [_to_groups(g) for g in groupings(n)]
    CHECK.assertEqual(len(worlds), {4: 15, 6: 203}[n])
    ring = [tuple((j + i) % n for j in range(n)) for i in range(n)]
    orders = {"fixed": [ring[0]] * n, "mirror": [ring[0], tuple(reversed(ring[0]))] * (n // 2),
              "stride2": ring[::2] * 2, "stride1": ring}
    weights = prefix_orders(n)
    _prediction_check(n, worlds, orders, names, weights, scores, packet, answers)
    _omission_check(worlds, ring, omissions, errors)
    _fanout_check(n, worlds, weights, fanout)

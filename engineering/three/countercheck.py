"""Replay the full factorial with the physical wiring, inverse assignments and set counts.

No detector, movement classifier, live journal or trial functions imported.
"""

import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction
from itertools import pairwise, permutations
from pathlib import Path

from control import features, reconstruct, sums
from worlds import FAMILIES, SIZE, Machine, reference, rng

PLAIN = (0, 1, 2, 3)
ORDERS = list(permutations(PLAIN))


def recovery(family, seed, wires):
    samples = [r["values"] for r in reference(family, seed)["samples"]]
    by = {}
    for keys in wires.values():
        for col in keys:
            x = [p[col] for p in samples]
            turns = [(a, b) for a, b in pairwise(x) if a != b]
            rises = [b for a, b in turns if a < b]
            falls = [b for a, b in turns if a > b]
            assert min(len(rises), len(falls)) >= 3 and min(rises) > max(falls)
            assert all((b - a) * (d - c) < 0 for (a, b), (c, d) in pairwise(turns))
            by[col] = (min(x), max(x), min(rises), max(falls))
    return by


def raw_warnings(values, columns, limits, levels):
    flagged = set()
    for j, cols in enumerate(columns):
        for k in cols:
            low, high, rise, fall = levels[k]
            side = 0
            for index, frame in enumerate(values):
                z = frame[k]
                if z < low:
                    side = -1
                elif z > high:
                    side = 1
                elif (side == -1 and z >= rise) or (side == 1 and z <= fall):
                    side = 0
                if side:
                    flagged.add((j, index))
        if len(cols) == 2:
            a, b = limits[j][-1]
            for index, frame in enumerate(values):
                if not a <= features(frame, cols)[-1] <= b:
                    flagged.add((j, index))
    return flagged


def inverse(history, queries, delay):
    # Here the table is indexed by physical group, with query as value.
    inverse = list(PLAIN)
    yield tuple(inverse)
    for t, moved in enumerate(history[:-1]):
        if t >= delay and moved is not None:
            q = queries[t - delay]
            j = inverse.index(q)
            inverse[j], inverse[moved] = inverse[moved], q
        yield tuple(inverse)


def verify(family, seeds, report):
    totals = defaultdict(lambda: defaultdict(Counter))
    matched = defaultdict(Counter)
    firsts = {}
    for seed in seeds:
        wiring, ranges = reconstruct(family, seed)
        levels = recovery(family, seed, wiring)
        direct = Machine(family, seed)
        labels = direct.q
        threshold = direct.onset - 1
        columns = [wiring[q] for q in labels]
        limits = [ranges[q] for q in labels]
        queries = [direct.schedule.randrange(4) for _ in range(SIZE)]
        hidden = {
            i for i, j in enumerate(queries) if direct.draw(j, "wear")[1] != "ready"
        }
        for perm in ORDERS + [None]:
            moved = perm is not None and perm.index(direct.target) != direct.target
            group = "" if perm is None else ("moved" if moved else "fixed")
            random = rng(seed, "every_assignment")
            routes = [PLAIN] * threshold + [
                perm if perm is not None else ORDERS[random.randrange(24)]
                for _ in range(SIZE - threshold)
            ]
            assignments = [tuple(order.index(j) for j in PLAIN) for order in routes]
            for state in ("wear", "steady", "shock") if perm else ("shuffled",):
                device = Machine(family, seed)
                panels = [device.panel()]
                fails = set()
                motion = []
                for i, (q, route) in enumerate(zip(queries, routes, strict=True)):
                    v = route[q]
                    _, out, after = device.draw(v, "wear" if perm is None else state)
                    if out != "ready":
                        fails.add(i)
                    before = panels[-1]
                    panels.append(after)
                    for h, cols in enumerate(columns):
                        if h != v:
                            assert all(before[k] == after[k] for k in cols)
                    motion.append(
                        v if any(before[k] != after[k] for k in columns[v]) else None
                    )
                alarms = raw_warnings(panels[:-1], columns, limits, levels)
                maps = {
                    "move": list(inverse(motion, queries, 0)),
                    "lag": list(inverse(motion, queries, 1)),
                    "given": assignments,
                    "fixed": [PLAIN] * SIZE,
                }
                signals = {
                    tag: {(table[t][g], t) for g, t in alarms}
                    for tag, table in maps.items()
                }
                if state == "wear":
                    disagree = fails ^ hidden
                    lost = {i for i in disagree if (queries[i], i) in signals["move"]}
                    matched[group].update(
                        items=SIZE,
                        disagree=len(disagree),
                        one_false_hold=len(lost),
                        one_miss=len(disagree - lost),
                    )
                    if disagree and "_" + group not in firsts:
                        i = min(disagree)
                        firsts["_" + group] = {
                            "seed": seed,
                            "permutation": list(perm),
                            "tick": i + 1,
                            "query": labels[queries[i]],
                            "held": i in lost,
                            "visible_line": "late" if i in fails else "ready",
                            "hidden_line": "late" if i in hidden else "ready",
                        }
                score = [(state, fails, "given")]
                if state == "wear":
                    score.append(("shadow", hidden, "fixed"))
                for case, wrong, actual in score:
                    key = case + "_" + group if group else case
                    for label in maps:
                        method = actual if label == "given" else label
                        counts = sums(queries, wrong, signals[method], set())
                        right = full = attested = False
                        if wrong:
                            t = min(wrong)
                            q = queries[t]
                            expectation = maps[actual][t]
                            full = maps[method][t] == expectation
                            g = expectation.index(q)
                            right = maps[method][t][g] == q
                            witness = next(
                                (
                                    motion[r]
                                    for r in range(t - 1, threshold - 1, -1)
                                    if motion[r] is not None and queries[r] == q
                                ),
                                None,
                            )
                            attested = right and g == witness
                        counts.update(
                            right=int(right),
                            all_right=int(full),
                            right_direct=int(attested),
                        )
                        totals[key][label].update(counts)
    assert matched == report["paired"] and firsts == report["examples"]
    assert totals.keys() == report["data"].keys()
    for key, methods in totals.items():
        assert methods.keys() == report["data"][key].keys()
        for label, counts in methods.items():
            expected = {k: Fraction(n) for k, n in report["data"][key][label].items()}
            assert dict(counts) == expected, (
                family,
                key,
                label,
                counts.items() ^ expected.items(),
            )
    if report["tests"]:
        raw = totals["wear_moved"]
        move = raw["move"]
        n = move["with_error"]
        assert report["tests"] == {
            "denominator": n >= 500,
            "hits": move["hit"] >= Fraction(95, 100) * n,
            "increase": move["hit"] > raw["fixed"]["hit"] + Fraction(n, 2),
            "within_query": move["hit"] > move["stratified_hit"],
            "correct_group": move["right"] >= Fraction(9, 10) * n,
            "cost": move["cost"] <= Fraction(move["correct"], 10),
        }
    return len(seeds) * 73 * SIZE


if __name__ == "__main__":
    if not __debug__ or sys.argv[1:] not in ([], ["dev"]):
        raise SystemExit("Use countercheck.py or countercheck.py dev < counts")
    dev = sys.argv[1:] == ["dev"]
    totals = (
        json.load(sys.stdin)
        if dev
        else json.loads(Path(__file__).with_name("bindings.json").read_bytes())
    )
    assert set(totals) == set(FAMILIES)
    for family in FAMILIES:
        assert bool(totals[family]["tests"]) == (not dev)
        n = verify(
            family, range(41, 47) if dev else range(40101, 40133), totals[family]
        )
        print(family, n, "jobs and related paired comparisons agree", flush=True)

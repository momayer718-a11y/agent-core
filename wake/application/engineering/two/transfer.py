"""Train on ordinary installs, then transfer frozen rules to an isolated interpreter."""

import argparse
import json
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from learn import freeze, relabel
from predict import METHODS, project
from rotation import actual, masks, outcome, partitions, schedules, unseen, visits

ROOT = Path(__file__).resolve().parent
NAMES = {4: (2, 0, 3, 1), 6: (4, 1, 5, 2, 0, 3)}
CHECK = TestCase()


def _questions(n: int) -> dict:
    return {q: i for i, q in enumerate(sorted({q for row in unseen(n) for q in visits(row)}))}


def _closed_family(worlds: list, orders: list) -> dict:
    possibilities = defaultdict(list)
    for world in worlds:
        log = tuple(outcome(world, order) for order in orders)
        possibilities[log].append(masks(world))
    return possibilities


def prepare(n: int) -> tuple[dict, dict, dict]:
    """Only this process sees assignments. Each observed batch uses a fresh directory."""
    labels = NAMES[n]
    worlds = list(partitions(n))
    by_schedule, statistics = {}, {}
    rules, memo = [], {}
    for name, orders in schedules(n).items():
        family = _closed_family(worlds, orders)
        by_schedule[name] = []
        exact = single = 0
        for world in worlds:
            observed = tuple(actual(world, order) for order in orders)
            CHECK.assertEqual(observed, tuple(outcome(world, order) for order in orders))
            fits = family[observed]
            single += len(fits) == 1
            rule = freeze(list(zip(orders, observed)), fits, labels)
            exact += all(rule[labels[i]][3] == relabel(m, labels)
                         for i, m in enumerate(masks(world)))
            key = json.dumps(rule, separators=(",", ":"))
            if key not in memo:
                memo[key] = len(rules)
                rules.append(rule)
            by_schedule[name].append(memo[key])
        statistics[name] = {"distinct_histories": len(family), "unique_worlds": single,
                            "max_compatible": max(map(len, family.values())), "joined_exact": exact}
    queries = [[labels[p], relabel(mask, labels)] for p, mask in _questions(n)]
    return {"rules": rules, "queries": queries}, by_schedule, statistics


def send(packet: dict) -> list:
    """No argument for assignments, schedule identity, expected replies or local data."""
    views = []
    for method in METHODS:
        projected = {"method": method, "queries": packet["queries"],
                     "rules": [project(rule, method) for rule in packet["rules"]]}
        with TemporaryDirectory() as empty:
            p = subprocess.run([sys.executable, "-I", "-B", "-S", ROOT / "predict.py"],
                               input=json.dumps(projected), text=True, cwd=empty, capture_output=True,
                               timeout=90, check=True)
            CHECK.assertEqual(list(Path(empty).iterdir()), [])
            CHECK.assertEqual(p.stderr, "")
            views.append(json.loads(p.stdout))
    result = [["".join(row) for row in zip(*group)] for group in zip(*views)]
    CHECK.assertEqual(len(result), len(packet["rules"]))
    for row in result:
        CHECK.assertEqual(len(row), len(packet["queries"]))
        for answer in row:
            CHECK.assertEqual(len(answer), len(METHODS))
            CHECK.assertTrue(set(answer) <= set("+-?"))
    return result


def score(n: int, packets: tuple, answers: list) -> dict:
    """Reveal replies only after the entire prediction packet has been received."""
    packet, by_schedule, stats = packets
    worlds, orders, queries = list(partitions(n)), unseen(n), _questions(n)
    total = len(worlds) * len(orders) * n
    CHECK.assertEqual(total, {4: 960, 6: 862344}[n])
    scores = {name: {method: Counter(correct=0, wrong=0, abstain=0, perfect_worlds=0)
                     for method in METHODS} for name in stats}
    measured = 0
    for w, world in enumerate(worlds):
        expected = Counter()
        for j, order in enumerate(orders):
            truth = outcome(world, order)
            if n == 4 or j in (0, len(orders) - 1):
                CHECK.assertEqual(actual(world, order), truth)
                measured += n
            for port, before in visits(order):
                code = "+" if truth & (1 << port) else "-"
                expected[queries[(port, before)], code] += 1
        for name in stats:
            row = answers[by_schedule[name][w]]
            misses = set()
            for (index, value), weight in expected.items():
                for method, pred in zip(METHODS, row[index]):
                    field = "correct" if pred == value else "abstain" if pred == "?" else "wrong"
                    scores[name][method][field] += weight
                    if pred != value:
                        misses.add(method)
            for method in METHODS:
                scores[name][method]["perfect_worlds"] += method not in misses
    for name in stats:
        for counts in scores[name].values():
            CHECK.assertEqual(sum(counts[k] for k in ("correct", "wrong", "abstain")), total)
    return {"ports": n, "worlds": len(worlds), "orders_per_world": len(orders),
            "questions_per_method_and_schedule": total, "real_test_calls": measured,
            "real_training_calls": len(worlds) * len(stats) * n * n,
            "distinct_frozen_rules": len(packet["rules"]), "distinct_queries": len(queries),
            "wiring": stats, "scores": scores}


def run(n: int, *, compare=False) -> dict:
    packets = prepare(n)
    if compare:
        CHECK.assertEqual(packets[0], json.loads((ROOT / "RULES.json").read_text(encoding="utf-8")))
    answers = send(packets[0])
    if compare:
        CHECK.assertEqual(answers, json.loads((ROOT / "FORECASTS.json").read_text(encoding="utf-8")))
    return score(n, packets, answers)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("develop", "freeze", "score"))
    action = parser.parse_args().action
    if action == "freeze":
        print(json.dumps(prepare(6)[0], sort_keys=True, separators=(",", ":")))
    else:
        report = run(4) if action == "develop" else run(6, compare=True)
        print(json.dumps(report, sort_keys=True, indent=2))

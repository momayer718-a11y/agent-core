"""Enumerate hidden dispatch and actual release times instead of fitting bounds."""

import itertools
import json
import random
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from corework.cli import main
from corework.trace import describe, trace
from corework.tracebook import extend_trace, inspect_trace, open_trace
from tests.test_trace import case, closed, event


def possibility(uses, lamps, window, seal, extra, limit):
    left, right = window
    for wait in range(limit + 1):
        options = []
        for t in uses:
            candidates = set()
            for start in range(max(0, t - wait), t + 1):
                for real in range(start + left, start + right + 1):
                    for reading in range(real, real + extra + 1):
                        if reading > seal:
                            candidates.add(None)
                        for i, mark in enumerate(lamps):
                            if mark == reading:
                                candidates.add(i)
            options.append(candidates)
        for plan in itertools.product(*options):
            known = [x for x in plan if x is not None]
            if len(set(known)) == len(known):
                return wait
    return None


def doorway():
    return closed(
        149,
        event("take", "item", 130),
        event("release", "a", 136, "A"),
        event("release", "b", 132, "B"),
        windows={"A": [4, 7], "B": [4, 7]},
    )


class PassageTests(unittest.TestCase):
    def test_shared_exit_removes_apparent_uniqueness(self):
        d = doorway()
        x = trace(d, 150, max_lag=8, exit_lag=2)
        self.assertEqual(x["fixed"]["sources"], ["A"])
        self.assertTrue(x["lag_check"]["survives"])
        self.assertFalse(x["exit_check"]["survives"])
        self.assertEqual(x["exit_check"]["sources"], ["A", "B"])
        self.assertEqual(x["exit_check"]["by_source"]["B"]["min_exit_wait"], 2)
        example = x["exit_check"]["by_source"]["B"]["example"]["item"]
        self.assertEqual(example["possible_dispatch_tick"], 128)
        self.assertEqual(example["possible_return_tick"], 132)
        self.assertIn("整批有多个可能来源", describe(x))
        self.assertTrue(trace(d, 150, exit_lag=1)["exit_check"]["survives"])

    def test_real_work_can_return_before_external_receipt(self):
        d = closed(
            30, event("release", "r", 6, "S"), event("take", "q", 11), windows={"S": [2, 4]}
        )
        x = trace(d, 31, exit_lag=12)
        check = x["exit_check"]
        self.assertEqual(check["by_source"]["S"]["min_exit_wait"], 7)
        self.assertEqual(check["state"], "unique")
        self.assertFalse(check["survives"])
        self.assertEqual(x["fixed"]["state"], "conflict")

    def test_zero_origin_and_invalid_exit_times(self):
        d = closed(
            10, event("take", "q", 1), event("release", "e", 1, "L"), windows={"L": [2, 2]}
        )
        self.assertEqual(trace(d, 11, exit_lag=2**63 - 1)["exit_check"]["state"], "conflict")
        self.assertEqual(trace(case(), 0, exit_lag=3)["exit_check"]["state"], "empty")
        for v in (True, -1, 2.5, "3", 2**63):
            with self.assertRaises(ValueError):
                trace(d, 11, exit_lag=v)

    def test_incomplete_and_per_event_waits(self):
        data = case(
            event("take", "a", 3),
            event("take", "b", 3),
            event("release", "q", 2, "A"),
            event("release", "r", 6, "A"),
            event("seal", "s", 6, "A"),
            event("close", "c", 8),
            windows={"A": [1, 1]},
        )
        check = trace(data, 9, exit_lag=2, max_lag=2)["exit_check"]
        self.assertEqual(check["state"], "unique")
        proof = check["by_source"]["A"]["example"]
        self.assertEqual({p["possible_exit_wait"] for p in proof.values()}, {0, 2})
        self.assertEqual({p["possible_meter_lag"] for p in proof.values()}, {0, 2})
        other = trace(data, 9, exit_lag=2, max_lag=3)["exit_check"]
        self.assertEqual(other["state"], "incomplete")
        self.assertTrue(
            any(not p["observed"] for p in other["by_source"]["A"]["example"].values())
        )

    def test_against_independent_assignment_enumeration(self):
        rng = random.Random(142)
        for iteration in range(600):
            times = [rng.randrange(6) for _ in range(1 + iteration % 4)]
            free = {s: [rng.randrange(11) for _ in range(rng.randrange(5))] for s in "AB"}
            w = {s: sorted([rng.randrange(4), rng.randrange(4)]) for s in free}
            marks = {s: rng.choice([2, 5, 12, 12]) for s in free}
            meter = rng.randrange(4)
            limit = rng.randrange(6)
            d = case(
                *(event("take", f"q{i}", t) for i, t in enumerate(times)),
                *(
                    event("release", s + str(i), t, s)
                    for s, v in free.items()
                    for i, t in enumerate(v)
                ),
                *(event("seal", "s" + s, t, s, seen=12) for s, t in marks.items()),
                event("close", "complete", 12),
                windows=w,
            )
            result = trace(d, 13, max_lag=meter, exit_lag=limit)
            check = result.pop("exit_check")
            self.assertEqual(result, trace(d, 13, max_lag=meter))
            for s in free:
                expected = possibility(times, free[s], w[s], marks[s], meter, limit)
                if expected is None:
                    self.assertNotIn(s, check["sources"])
                    continue
                item = check["by_source"][s]
                self.assertEqual(item["min_exit_wait"], expected)
                pairs = item["example"]
                self.assertEqual(set(pairs), set(result["visible"]["takes"]))
                used = set()
                for q, e in pairs.items():
                    a = e["possible_dispatch_tick"]
                    b = e["possible_return_tick"]
                    c = e["meter_tick"]
                    t = result["visible"]["takes"][q]
                    self.assertTrue(0 <= t - a == e["possible_exit_wait"] <= expected)
                    self.assertTrue(a >= 0 and w[s][0] <= b - a <= w[s][1])
                    self.assertTrue(0 <= c - b == e["possible_meter_lag"] <= meter)
                    if e["observed"]:
                        key = e["release"]
                        self.assertNotIn(key, used)
                        self.assertEqual(result["visible"]["releases"][key], [s, c])
                        used.add(key)
                    else:
                        self.assertIsNone(e["release"])
                        self.assertGreater(c, marks[s])

    def test_unchanged_audit_and_cli(self):
        data = doorway()
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp) / "ledger"
            a = open_trace(book, data["windows"])
            b = extend_trace(book, a["checkpoint"], data["events"], 150)
            original = inspect_trace(book)
            updated = inspect_trace(book, cut=150, check=b["checkpoint"], max_lag=8, exit_lag=2)
            self.assertEqual(original["cuts"], updated["cuts"])
            self.assertFalse(updated["view"]["exit_check"]["survives"])
            file = Path(tmp) / "case"
            file.write_text(json.dumps(data))
            for args in (
                ["trace", str(file), "--before", "150"],
                ["audit-trace", str(book), "--check", b["checkpoint"]],
            ):
                stream = StringIO()
                with redirect_stdout(stream):
                    self.assertEqual(
                        main([*args, "--max-lag", "8", "--exit-lag", "2", "--text"]), 0
                    )
                self.assertIn("出口等待 2 拍", stream.getvalue())
            self.assertEqual(inspect_trace(book), original)

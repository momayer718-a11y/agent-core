"""Offline checks for the supplementary reader and the research-only permutation."""

import itertools
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import drift
from corework.watchbook import inspect_book, record
from trial import exchange


class Drift(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.book, self.ref, self.pin = drift.example(self.root)

    def append(self, command):
        receipt = record(self.book, self.pin, command)
        self.pin = receipt["checkpoint"]

    def scan(self):
        return drift.report(self.book, self.ref, self.pin)

    def transition(self, step, values, observed=None):
        self.append({"op": "advise", "id": f"x{step}", "query": "west"})
        self.append(
            {
                "op": "prepare",
                "tick": step,
                "records": [
                    {
                        "tick": step - 1 if observed is None else observed,
                        "seen": step - 1,
                        "source": k,
                        "value": v,
                    }
                    for k, v in values.items()
                ],
            }
        )

    def test_advisory(self):
        result = self.scan()
        self.assertTrue(result["advisory"])
        self.assertFalse(result["execution_authorized"])
        self.assertEqual(
            result["counts"],
            {"same": 1, "other": 2, "still": 0, "several": 0, "missing": 0},
        )
        self.assertEqual(
            result["review"],
            [
                {
                    "after_query": "west",
                    "before": 3,
                    "moved_group": "east",
                    "changed": ["b"],
                },
                {
                    "after_query": "east",
                    "before": 4,
                    "moved_group": "west",
                    "changed": ["a"],
                },
            ],
        )

    def test_invalid_inputs(self):
        for pin in (None, "0" * 64, "bad", 1):
            with self.assertRaises(ValueError):
                drift.report(self.book, self.ref, pin)
        self.ref["samples"][0]["values"]["a"] = 2
        with self.assertRaises(ValueError):
            self.scan()

    def test_neither_ambiguous_nor_partial_is_attribution(self):
        self.transition(5, {"a": 2, "b": 1})
        self.transition(6, {"a": 3, "b": 3})
        self.transition(7, {"a": 4})
        self.transition(8, {"a": 5, "b": 4})
        self.transition(10, {"a": 6, "b": 4})
        self.transition(11, {"a": 6, "b": 4}, 9)
        self.assertEqual(
            self.scan()["counts"],
            {"same": 1, "other": 2, "still": 1, "several": 1, "missing": 4},
        )

    def test_no_result_leak(self):
        previous = self.scan()
        self.append({"op": "advise", "id": "r3", "query": "east"})
        self.append({"op": "feedback", "tick": 4, "id": "r1", "outcome": "late"})
        after = self.scan()
        self.assertEqual(after["counts"], previous["counts"])
        self.assertEqual(after["review"], previous["review"])
        self.assertEqual(
            drift.report(self.book, self.ref, previous["checkpoint"]), after
        )
        self.assertEqual(inspect_book(self.book)["stopped"], {"west": "r1"})

    def test_cli_read_only(self):
        refs = self.root / "signals"
        refs.write_text(json.dumps(self.ref))
        command = [
            sys.executable,
            "-B",
            drift.__file__,
            str(refs),
            str(self.book),
            "--check",
            self.pin,
        ]

        def snapshot():
            return {f.name: f.read_bytes() for f in self.book.iterdir()}

        original = snapshot()
        self.assertEqual(json.loads(subprocess.check_output(command)), self.scan())
        for bad in (b"[]", b'{"a":1,"a":2}', b"1" * (8 * 1024**2 + 1)):
            refs.write_bytes(bad)
            result = subprocess.run(
                command, capture_output=True, timeout=30, check=False
            )
            self.assertEqual((result.returncode, result.stdout), (2, b""))
        self.assertEqual(original, snapshot())

    def test_permutation_only(self):
        keys = "abcd"
        for order in itertools.permutations(keys):
            for q, k in itertools.product(keys, repeat=2):
                before = dict(zip(keys, order, strict=True))
                now = before.copy()
                for absent, group in ((None, [k]), (q, []), (q, ["a", "b"])):
                    exchange(now, absent, group)
                    self.assertEqual(before, now)
                exchange(now, q, [k])
                self.assertEqual(sorted(now.values()), list(keys))
                self.assertEqual(now[q], k)
                self.assertEqual(
                    sum(now[x] != before[x] for x in keys), 2 * int(before[q] != k)
                )
                exchange(now, q, [before[q]])
                self.assertEqual(before, now)


if __name__ == "__main__":
    unittest.main()

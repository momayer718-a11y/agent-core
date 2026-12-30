"""Check state bookkeeping and the public-prefix comparison on small fixtures."""

import json
from pathlib import Path
import unittest

from frontier import limits
from third_run import Coupled, for_grading
from trial import Trace, run_batch
from variety import ActivityBook, COLUMNS, Memory


class VarietyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = Path(__file__).resolve().with_name("extended.json")
        cls.coded = json.loads(path.read_text(encoding="utf-8"))["coded"]

    def test_triggering_job_is_not_counted_twice(self):
        m = Memory()
        self.assertEqual(m.close(1, 2), "1000000")
        self.assertEqual(m.close(1, 2), "1100100")
        self.assertEqual(m.close(1, 2), "1110100")
        self.assertEqual(m.close(1, 4), "1111110")

    def test_recovery_resets_wait(self):
        m = Memory()
        m.close(2)
        m.close(2, 4)
        self.assertEqual(m.close(0, 1), "0000000")
        self.assertEqual(m.close(2, 1), "2000000")
        self.assertEqual(m.close(2, 1), "2200020")

    def test_post_feedback_is_separate(self):
        m = Memory()
        m.close(4)
        self.assertEqual(m.close(4, 4, False), "0000000")
        self.assertEqual(m.close(4, 2), "0000000")
        self.assertEqual(m.close(4, 4, True), "4444444")
        self.assertEqual(m.close(0, 2), "4444444")

    def test_no_unregistered_arrival_change(self):
        book = ActivityBook(self.coded["pan"])
        snapshot = Coupled("pan", 0, "quiet", 1).snapshot()
        book.put("start", [snapshot])
        other = "a" + str((int(snapshot[0]) + 1) % 4) + snapshot[1:]
        with self.assertRaises(ValueError):
            book.put("ask", [other])
        with self.assertRaises(ValueError):
            book.put("see", ["2" + snapshot])

    def test_known_column_and_public_prefix(self):
        masks = ("010", "000", "000", "000", "010", "000", "001")
        bad = Trace("a", "a", 0, "physical", ("0000000", "0000000"),
                    ("0000000",), "1", "2", masks)
        good = bad._replace(mode="meter", outcomes="1")
        group = [(1, bad), (-1, good)]
        scored = for_grading(group)
        self.assertEqual([x.masks[4] for x in scored], ["010", "000"])
        lines = limits("sample", group)
        self.assertIn(["sample", "working", "unknown", 1, 1, 1, 1, 1], lines)
        self.assertIn(["sample", "working", "known", 0, 1, 1, 1, 0], lines)

    def test_reader_routine_only(self):
        for world, rule in self.coded.items():
            specs = [(q, "b", 2, "quiet") for q in "abc"]
            devices = [Coupled(world, 1, "quiet", -1) for _ in specs]
            logs, _ = run_batch("variety.py", rule, specs, devices, len(COLUMNS))
            self.assertEqual([log.masks for log in logs], [("000",) * 7] * 3)


if __name__ == "__main__":
    unittest.main()

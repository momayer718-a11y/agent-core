"""Development checks for isolation and the order of decision and observation."""

from collections import Counter
from pathlib import Path
import unittest

from grade import assess
from ledger import Book, stamp
from rig import CHANNELS, Rig, archive
from trial import Trace, run_batch
from watcher import fit, freeze, serialize


def reader(_):
    return lambda s: (int(s[0]), int(s[1]))


EXAMPLE = {"answers": dict(a="1", b="2", c="3"), "channels": "ABCDEFG"}


class TimingTests(unittest.TestCase):
    def test_frozen_archive(self):
        folder = Path(__file__).resolve().parent
        raw = archive()
        self.assertEqual((folder / "catalog.csv").read_bytes(), raw.encode())
        rules = freeze(raw, CHANNELS)
        self.assertEqual((folder / "rules.json").read_bytes(), serialize(rules).encode())
        self.assertEqual(len(raw.splitlines()) - 1, 1536)
        for rule in rules.values():
            self.assertEqual(len(rule["profile"]), 28)
            self.assertEqual(sorted(len(qs) for qs in rule["changed_by"].values()),
                             [1, 1, 1, 1, 1, 1, 3])

    def test_absent_and_inconsistent_answers(self):
        with self.assertRaises(ValueError):
            fit("AB", [])
        with self.assertRaises(ValueError):
            fit("AB", [("00", "a", "0", "11"), ("11", "a", "1", "00")])

    def test_no_answer_before_opening_and_no_overwrite(self):
        book = Book(EXAMPLE, reader)
        with self.assertRaises(ValueError):
            book.put("see", ["00000000"])
        book.put("start", ["0000000"])
        with self.assertRaises(ValueError):
            book.put("see", ["10000000"])
        mark = book.put("ask", ["a0000000"])
        self.assertEqual(mark, stamp(["a00000001000"]))
        with self.assertRaises(ValueError):
            book.put("ask", ["b0000000"])
        with self.assertRaises(ValueError):
            book.finish()
        with self.assertRaises(ValueError):
            book.put("see", ["?0000000"])
        book.put("see", ["20000000"])
        self.assertEqual(book.events[-1][0][-1], "1")
        log = book.finish()
        self.assertEqual(mark, stamp(log[1]))
        with self.assertRaises(ValueError):
            book.put("ask", ["a0000000"])

    def test_prior_and_arrival_masks_use_bit_union(self):
        book = Book(EXAMPLE, reader)
        book.put("start", ["1200000"])
        book.put("ask", ["c2100000"])
        self.assertEqual(book.events[-1][0][-3:], "330")
        book.put("see", ["30000000"])
        book.put("ask", ["a0000000"])
        self.assertEqual(book.events[-1][0][-3:], "000")
        book.put("see", ["10000000"])
        book.finish()

    def test_corruption_and_batch_mismatch(self):
        book = Book(EXAMPLE, reader)
        book.put("start", ["0000000"])
        with self.assertRaises(ValueError):
            book.put("ask", ["a0000000", "b0000000"])
        book.put("ask", ["b0000000"])
        book.put("see", ["20000000"])
        book.events[0] = ("0000000001",)
        with self.assertRaises(ArithmeticError):
            book.finish()

    def test_timing_categories_and_matching(self):
        # Two requests. First loss on the second one. Masks alternate close and ask.
        sample = Trace("ba", "a", 1, "fixture", (), (), "21", "23", ())
        for mask, key, lead in (("11111", "early", 2), ("00111", "early", 1),
                                ("00011", "arrival", 0), ("00001", "after", 0),
                                ("00000", "missed", 0)):
            data, times = Counter(), Counter()
            assess(data, times, sample, mask)
            self.assertEqual(data[key], 1)
            self.assertEqual(data["saved"], int(key in ("early", "arrival")))
            self.assertEqual(data["uniform_first_num"], data["held"])
            self.assertEqual(sum(k * n for k, n in times.items()), lead)

    def test_independent_reader_on_old_examples(self):
        rules = freeze(archive(), CHANNELS)
        for name, rule in rules.items():
            rigs = [Rig(name) for _ in "abc"]
            specs = [(q, "a", 0, "quiet") for q in "abc"]
            traces, checks = run_batch("watcher.py", rule, specs, rigs, 3)
            self.assertEqual(len(checks), 3)
            for trace in traces:
                self.assertEqual(trace.proposed, trace.outcomes)
                self.assertEqual(trace.masks, ("000",) * 3)


if __name__ == "__main__":
    unittest.main()

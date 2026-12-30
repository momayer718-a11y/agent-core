"""Run with python -B -m unittest test_narrowing."""

import copy
import itertools
import unittest

from corework.narrowing import history

MAX = (1 << 63) - 1


def frame(before, *names):
    return {"before": before, "sources": list(names)}


def expected(first=None, source=None, lost=None, remaining=(), drops=()):
    return dict(first=first, source=source, lost=lost, remaining=list(remaining), drops=list(drops))


def _reference(frames):
    """Read each ID vertically. A valid membership word has the form 1*0*."""
    times = [row["before"] for row in frames]
    names = sorted({item for row in frames for item in row["sources"]})
    removed = {}
    for name in names:
        present = [name in r["sources"] for r in frames]
        if present != sorted(present, reverse=True):
            return None
        if False in present:
            removed.setdefault(times[present.index(False)], []).append(name)
    singles = [(r["before"], r["sources"][0]) for r in frames if len(r["sources"]) == 1]
    first, source = singles[0] if singles else (None, None)
    lost = next((r["before"] for r in frames if not r["sources"]), None)
    return expected(first, source, lost, sorted(frames[-1]["sources"]),
                    [{"before": t, "removed": removed[t]} for t in sorted(removed)])


def exhaustive():
    alphabet = [list(group) for n in range(4) for group in itertools.combinations("zA0", n)]
    counts = [0, 0]
    for size in range(1, 6):
        for word in itertools.product(alphabet, repeat=size):
            seq = [frame(i*i, *a) for i, a in enumerate(word)]
            target = _reference(seq)
            try:
                value = history(seq)
            except ValueError:
                if target is not None:
                    raise
                counts[1] += 1
            else:
                if value != target:
                    raise AssertionError((word, target, value))
                counts[0] += 1
    return counts


class HistoryTests(unittest.TestCase):
    def reject(self, frames):
        with self.assertRaises(ValueError):
            history(frames)

    def test_full_trajectory(self):
        rows = [frame(0, "z", "a", "B", "A"), frame(1, "B", "A", "z", "a"),
                frame(5, "z", "a"), frame(7, "a"), frame(8, "a"), frame(11), frame(12)]
        self.assertEqual(history(rows), expected(7, "a", 11, (), [
            {"before": 5, "removed": ["A", "B"]},
            {"before": 7, "removed": ["z"]},
            {"before": 11, "removed": ["a"]},
        ]))

    def test_initial_empty_or_singleton(self):
        self.assertEqual(history([frame(0), frame(MAX)]), expected(lost=0))
        self.assertEqual(history([frame(MAX, "A")]), expected(MAX, "A", None, ["A"]))
        self.assertEqual(history([frame(0, "Q"), frame(1, "Q"), frame(MAX)]),
                         expected(0, "Q", MAX, (), [{"before": MAX, "removed": ["Q"]}]))

    def test_skip_singleton(self):
        rows = [frame(5, "z", "1", "Z"), frame(8), frame(10)]
        self.assertEqual(history(rows), expected(lost=8, drops=[
            {"before": 8, "removed": ["1", "Z", "z"]}]))

    def test_ordering_and_no_change(self):
        seq = [frame(0, "Z", "A", "a"), frame(4, "a", "A"), frame(6, "A", "a")]
        target = expected(remaining=["A", "a"], drops=[{"before": 4, "removed": ["Z"]}])
        self.assertEqual(history(seq), target)
        self.assertEqual(history([dict(sources=r["sources"][::-1], before=r["before"])
                                  for r in seq]), target)

    def test_exact_container_types(self):
        for bad in (None, False, "x", 1, [], {}, (), (frame(0),), [None], [[]], [0], ["row"]):
            self.reject(bad)
        for bad in (None, "A", False, 1, (), set(), {"A": 1}):
            self.reject([{"before": 1, "sources": bad}])

    def test_exact_fields(self):
        for obj in ({}, {"before": 1}, {"sources": []}, frame(1) | {"note": ""},
                    {"sources": [], "tick": 0}, {"before": 1, 0: []}):
            self.reject([frame(0), obj])

    def test_time_bounds(self):
        for bad in (-1, MAX+1, 10**100, True, False, 1.0, "1", None, {}, []):
            self.reject([frame(bad)])
        for times in ((0, 0), (2, 3, 2), (0, MAX, MAX), (5, 4)):
            self.reject([frame(t) for t in times])

    def test_ascii_id_exact_match(self):
        valid = "9.A_-" + "B"*59
        self.assertEqual(len(valid), 64)
        self.assertEqual(history([frame(0, valid)])["source"], valid)
        for bad in ("", "x"*65, "_a", ".a", "-a", "x\n", "a\0", "a b", "é", "甲", "K",
                    "Ａ", "9/", 1, False, 1.0, None, [], {}, b"x"):
            self.reject([frame(0, bad)])

    def test_duplication_and_reentry(self):
        for example in ([frame(0, "x", "x")],
                        [frame(0, "x", "X"), frame(1, "x", "x")],
                        [frame(0, "x"), frame(2, "X")],
                        [frame(0, "x", "X"), frame(1, "X"), frame(2, "x", "X")],
                        [frame(1), frame(2, "a")], [frame(1, "b"), frame(9), frame(10, "b")]):
            self.reject(example)

    def test_fresh_outputs_and_late_error(self):
        rows = [frame(0, "y", "a"), frame(1, "y")]
        snapshot = copy.deepcopy(rows)
        result = history(rows)
        result["drops"][0]["removed"].clear()
        result["remaining"].clear()
        self.assertEqual(rows, snapshot)
        self.assertEqual(history(rows)["drops"], [{"before": 1, "removed": ["a"]}])
        self.reject(rows + [frame(2, "new")])
        self.assertEqual(rows, snapshot)

    def test_long_and_wide(self):
        names = ["A" + str(i) for i in range(12000)]
        seq = [frame(0, *names)] + [frame(k, names[-1]) for k in range(1, 20001)]
        result = history(seq + [frame(MAX)])
        self.assertEqual(result, expected(1, names[-1], MAX, (), [
            {"before": 1, "removed": sorted(names[:-1])},
            {"before": MAX, "removed": [names[-1]]}]))

    def test_all_short_words(self):
        # For k rows each source has k+1 possible prefix lengths.
        accepted = sum((k+1)**3 for k in range(1, 6))
        self.assertEqual(exhaustive(), [accepted, sum(8**k for k in range(1, 6))-accepted])


if __name__ == "__main__":
    unittest.main()

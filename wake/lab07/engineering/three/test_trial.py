"""Clock and observation controls, independent of the main run sizes."""

import unittest

from trial import collect, counters, expand, original, score
from watch import Watch, freeze
from worlds import network, unchanged


class ClockTests(unittest.TestCase):
    def test_missing_outcome_is_not_correct(self):
        proposal, _ = freeze([[0, 0, None, 0], [1, 0, 1, 1], [1, 1, 0, 0], [2, 0, 1, 2]])
        self.assertEqual(proposal, [None, None, 1])
        events = [(0, 0, 1, 1), (2, 0, None, 0), (2, 1, 1, 2), (2, 0, 0, 0)]
        self.assertEqual(original(proposal, events), (4, 8, 2, 1))

    def test_alternative_avoids_common_mark(self):
        model = Watch([[0, 0, 1, 1], [0, 1, 1, 2], [1, 0, 1, 1], [1, 1, 1, 1]])
        self.assertEqual(model.notice(model.start), [-1, 0, 0, 0])
        moved = model.observe(model.start, (0, 0, 1, 2))
        self.assertEqual(model.notice(moved), [1, 3, 2, 0])
        failed = model.observe(moved, (1, 0, 0, 0))
        self.assertEqual(model.notice(failed), [1, 3, 2, 2])

    def test_receipt_index_and_post_feedback(self):
        self.assertEqual(expand([2, 1, 4, 2], 3), [0, 1, 1, 2])
        with self.assertRaises(AssertionError):
            expand([1, 1], 2)
        with self.assertRaises(ValueError):
            expand([2], 2)

    def test_no_signal_before_a_bridge_fails(self):
        world = network(3, [(0, 1), (1, 2)], False)
        record, batches = collect(world, "watch.py", unchanged)
        totals = {key: counters(record["methods"]) for key in ("normal", "error", "quiet")}
        score(record, batches, totals)
        faulty = totals["error"]
        self.assertGreater(faulty["runs"], 0)
        self.assertEqual(faulty["indistinguishable"], faulty["runs"])
        self.assertEqual(faulty["methods"]["reactive"]["after"], faulty["runs"])
        self.assertEqual(faulty["methods"]["common"]["early"], 0)


if __name__ == "__main__":
    unittest.main()

"""Small hand-solvable boundaries for the synthetic mechanism."""

from itertools import product
import unittest

from arena import Scene, run, single, view
from costs import account, facts, METRICS, rotate
from experiment import impact
from local import immediate, learn, mismatch


class GateTests(unittest.TestCase):
    def test_after_drain(self):
        dates = ((0, 4, 9),) * 2
        scene = Scene("pair", "memory", 0, dates)
        base, pulse = run(scene, immediate), single(scene, 0, 1)
        self.assertEqual(base.blocked, (0, 4, 5, 9, 10))
        self.assertEqual(pulse.blocked, (0, 9))
        self.assertEqual(base.starts, ((1, 6, 12), (2, 7, 11)))
        self.assertEqual(pulse.starts, ((1, 5, 11), (2, 4, 10)))
        effects = impact(scene, base, pulse, 4, 0, 1)
        self.assertEqual(effects["clear_own_net"], 1)
        self.assertEqual(effects["clear_other_net"], 1)

    def test_cutoff_and_parity(self):
        for gate, expected in (("rigid", ()), ("spring", (0, 5, 11)),
                               ("memory", (0, 5, 6, 11))):
            first = run(Scene("a", gate, 0, ((0, 5, 11),) * 2), immediate)
            other = run(Scene("b", gate, 1, ((0, 5, 11),) * 2), immediate)
            self.assertEqual(first.blocked, expected)
            self.assertEqual(first.starts, other.starts[::-1])

    def test_overlapping_closures_and_late_return(self):
        # Delaying both second items brings two collisions adjacent.
        scene = Scene("near", "memory", 0, ((0, 2, 4),) * 2)
        data = run(scene, script=((0, 1, 0),) * 2)
        self.assertEqual(data.collisions, (0, 3, 4))
        self.assertEqual(data.blocked, (0, 3, 4, 5))
        self.assertEqual(view(scene, data, 0, 1), ((0, 2), (2,), (0,)))
        self.assertEqual(view(scene, data, 1, 1), ((0, 2), (), (0,)))

    def test_gap_estimation_no_rounding(self):
        self.assertEqual(learn((0, 3, 6), (2, 5), (0, 0)), 0)
        self.assertEqual(learn((0, 3, 6), (2, 6), (0, 0)), 1)
        self.assertEqual(learn((0, 3, 7), (2, 6), (0, 0)), 0)
        self.assertEqual(mismatch((0, 3, 7), (2, 6), (0, 0)), 1)
        self.assertEqual(learn((0, 3, 6, 9), (1, 6, 8), (0, 0, 0)), 1)

    def test_memory_edit_preserves_past_work(self):
        scene = Scene("local", "memory", 0, ((0, 4, 8),) * 2)
        original = run(scene, learn)
        patched = run(scene, learn, edit=(1, 2))
        self.assertEqual(view(scene, original, 1, 2)[1], (3, 8))
        self.assertEqual(view(scene, patched, 1, 2)[1], (3, 5))
        self.assertEqual(original.waits[1], (0, 0, 1))
        self.assertEqual(patched.waits[1], (0, 0, 0))
        for p in (0, 1):
            self.assertEqual(original.starts[p][:2], patched.starts[p][:2])

    def test_rotation_positions(self):
        for gate, phase in product(("rigid", "spring", "memory"), range(2)):
            scene = Scene("grid", gate, phase, ((0, 3, 6, 9), (0, 4, 6, 8)))
            base = run(scene, immediate)
            stats = account(scene, base)[0]
            sample = ((0, 0, 1, 0), (0, 1, 0, 1))
            bits = rotate(scene, run(scene, script=sample), base, stats)
            for i, j in product(range(3), repeat=2):
                moved = tuple((0,) + w[1+k:] + w[1:1+k] for w, k in zip(sample, (i, j)))
                row, _ = facts(scene, run(scene, script=moved), base, stats)
                for name in METRICS[:-1]:
                    self.assertEqual(int(bits[name + "_bits"][1:], 16) >> (3*i + j) & 1, row[name])


if __name__ == "__main__":
    unittest.main()

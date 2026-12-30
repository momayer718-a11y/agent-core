"""Small fixtures outside both registered grids."""

from itertools import product
import unittest

from assess import changes, rotation_wins, shifts
from field import Scene, decode, masks, receipts, run, visible
from series import opposition, record, summary
from station import clear, fixed, immediate


class FieldTests(unittest.TestCase):
    def test_known_break_and_its_counterworld(self):
        scene = Scene(5, 0, 0, 3, 1, 0)
        base = run(scene, "press", immediate)
        self.assertEqual(base, run(scene, "meter", immediate))
        trial = run(scene, "press", clear(4))
        self.assertEqual(masks(trial), [0, 30])
        self.assertEqual(trial[1][0], (0, 0, 4, 6))
        self.assertEqual(trial[1][1], (12, 13, 13, 15))
        score, events = changes(scene, "press", base, trial)
        self.assertEqual((score["net"], score["joint"], events["gain"]), (20, 1, "A01"))
        control = run(scene, "meter", clear(4))
        self.assertEqual(opposition(scene, trial, control), [1, 1, [2, 3], [-1, 0]])
        self.assertEqual(changes(scene, "meter", base, control)[0]["joint"], 0)

    def test_copy_and_lag(self):
        scene = Scene(5, 0, 0, 3, 1, 0)
        row, history = record(scene, 4, "press", clear(4), summary(), True)
        self.assertEqual(row["chip"][0], row["chip"][1])
        self.assertEqual(row["copies"][0][:2], [1, 1])
        self.assertEqual(row["copies"][0][3] & 2, 0)
        local = receipts(history, 1, 2)
        self.assertEqual(visible(local, "lag", 1, 2, scene), ((0, 0, 2), (12, 1, 19)))
        self.assertEqual(visible(local, (1, 1), 1, 2, scene), ((0, 0, 2), (12, 1, 15)))
        self.assertEqual(visible(local, (1, 1), 0, 2, scene), local)

    def test_receipt_at_next_arrival_and_no_other_inputs(self):
        scene = Scene(3, 2, 2, 5, 0, 1)
        calls = []

        def spy(now, past):
            calls.append((now, past))
            return fixed(now, past)

        rows = run(scene, "press", spy)
        self.assertEqual(calls[0], calls[1])
        self.assertEqual(calls[2], calls[3])
        self.assertEqual(calls[4], (24, ((0, 0, 7), (15, 1, 24))))
        self.assertEqual(calls[5], (24, ((0, 0, 7), (15, 1, 23))))
        self.assertEqual(rows[0][-1][3], 32)

    def test_mirror(self):
        for world in ("press", "meter"):
            a = run(Scene(7, 9, 3, 4, 0, 2), world, clear(5))
            b = run(Scene(7, 3, 9, 4, 1, 2), world, clear(5))
            self.assertEqual(a, b[::-1])

    def test_movement_and_first_fixed(self):
        self.assertEqual(shifts(2, 5), [2, 4, 8, 16])
        self.assertEqual(shifts(18, 5), [18, 6, 12, 24])
        with self.assertRaises(AssertionError):
            shifts(1, 5)
        with self.assertRaises(AssertionError):
            run(Scene(3, 1, 1, 4), "press", lambda a, b: 1)

    def test_every_small_shift_by_direct_timing(self):
        for world, c in product(("press", "meter"), (2, 3, 5)):
            scene = Scene(4, 3, 2, c, 0, 1)
            base = run(scene, world, immediate)
            answers = {}
            for x, y in product(range(0, 16, 2), repeat=2):
                rows = decode(scene, world, [x, y])
                scores, _ = changes(scene, world, base, rows)
                answers[x, y] = scores["joint"]
            for x, y in answers:
                lhs, rhs = shifts(x, 4), shifts(y, 4)
                common = sum(answers[pair] << i for i, pair in enumerate(zip(lhs, rhs)))
                all_hits = sum(answers[pair] for pair in product(lhs, rhs))
                self.assertEqual(rotation_wins(scene, world, base, (x, y)), (common, all_hits))


if __name__ == "__main__":
    unittest.main()

"""Boundary cases, contrary observations and rejection of altered evidence."""

from pathlib import Path
import unittest

from calendar_check import Audit, Trace, grid, clock, requests, verify_row
from witness import find, render, unpack, view


class EvidenceTests(unittest.TestCase):
    def test_matching_prefix_needs_opposite_actions(self):
        left, left_cost = unpack("H0126", 0, "keep")
        right, right_cost = unpack("H0318", 1, "keep")
        self.assertEqual(left, right)
        self.assertEqual(left_cost, right_cost)
        self.assertEqual(left[8], [164, 1, 167, 168, 168])
        self.assertLess(left_cost["total"][-1], unpack("H0126", 0, "quit")[1]["total"][-1])
        self.assertGreater(right_cost["total"][-1], unpack("H0318", 1, "quit")[1]["total"][-1])

    def test_equal_instant_and_one_tick_late(self):
        early = unpack("U0586", 1)[0]
        late = unpack("U0687", 1)[0]
        self.assertEqual((early[10][4], late[10][4]), (203, 204))
        self.assertEqual(early[11][:2], [203, 0])
        self.assertEqual(late[11][:2], [203, 1])
        self.assertEqual(view(early, 11)[10][3:], (3, 18))
        self.assertEqual(view(late, 11)[10][3:], (None, None))
        self.assertEqual(late[12][1], 0)

    def test_first_shift_wrong_then_recovery(self):
        stay = unpack("T0484", 0)[0]
        away = unpack("T0484", 1)[0]
        self.assertEqual(stay[:12], away[:12])
        self.assertEqual([j[1] for j in stay[11:14]], [0, 0, 1])
        self.assertEqual([j[1] for j in away[11:14]], [0, 0, 0])
        self.assertEqual(view(stay, 12), view(away, 12))
        self.assertNotEqual(view(stay, 13), view(away, 13))
        self.assertEqual(unpack("T0484", 0, "keep"), unpack("T0485", 1, "keep"))
        self.assertNotEqual(unpack("T0484", 0, "keep", "b"),
                            unpack("T0485", 1, "keep", "b"))

    def test_placement_helps_and_hurts(self):
        for first, later, waits in (("T0586", "T0618", (0, 1)), ("T0501", "T0533", (1, 0))):
            a, b = unpack(first, 1), unpack(later, 1)
            self.assertEqual(a[1]["total"][1], b[1]["total"][1])
            self.assertEqual((a[0][11][1], b[0][11][1]), waits)

    def test_reader_and_bounds(self):
        self.assertIn("T0484", render("T0484", "T0485", "keep"))
        self.assertIn("[13, 2, 19, 0, 34]", render("H0126", "H0318", "keep"))
        for bad in ("", "T0484x", "../", "T9999", "a0", "U０８０１"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                unpack(bad, 0)
        for bad in ("invalid", "message", "body"):
            with self.assertRaises(ValueError):
                unpack("D0000", 0, bad)
        with self.assertRaises(ValueError):
            render("D0000", "T0000")

    def test_all_unedited_paths_account(self):
        for stem in ("D0016", "H0024", "T0484", "U0687"):
            for arm in ("base", "guard", "now", "keep", "quit", "plain"):
                for branch in (0, 1):
                    for side in "ab":
                        rows, values = unpack(stem, branch, arm, side)
                        self.assertEqual(sum(t[3]-t[0] for t in rows), values["total"][4])

    def test_independent_checker_rejects_bad_totals_and_moves(self):
        spec = next(grid("dev"))
        moves = [[0, 0]+[1]*14, [0]*16]
        actual = clock(spec, requests(spec, 0), moves, "keep")
        record = find("dev_keep", pair=spec.key, away=0)
        verify_row(record, actual, actual)
        with self.assertRaises(ValueError):
            verify_row(record | {"total_a": "0"}, actual, actual)
        audit = Audit()
        audit.choices(spec, actual, "base", "keep")
        first = actual.a[0]
        faked = ((first[0], 1, *first[2:]),) + actual.a[1:]
        with self.assertRaises(ValueError):
            audit.choices(spec, Trace(faked, actual.b, actual.hits), "base", "keep")

    def test_early_cost_can_hurt_the_other_drive(self):
        spent = lambda arm: unpack("T0484", 0, arm, "b")[1]["total"][4]
        self.assertEqual(spent("keep")-spent("plain"), 1)
        self.assertEqual(spent("guard")-spent("keep"), 2)

    def test_calibration_is_not_a_direct_sensor(self):
        for name in ("rule.py", "revision.py"):
            import ast
            tree = ast.parse(Path(__file__).with_name(name).read_text(encoding="utf-8"))
            self.assertFalse(any(isinstance(node, (ast.Import, ast.ImportFrom))
                                 for node in ast.walk(tree)))
            decision = next(t for t in tree.body if getattr(t, "name", None) == "decide")
            self.assertEqual([a.arg for a in decision.args.args], ["history"])
            self.assertFalse(decision.args.kwonlyargs)


if __name__ == "__main__":
    unittest.main()

"""Replay named cases without recomputing a trajectory or looking at a hidden answer."""

import unittest

from witness import open_case, render


class RecordedCases(unittest.TestCase):
    def test_bar_cannot_resolve_the_same_total(self):
        equal = open_case("D00008")["steps"][4]
        uneven = open_case("D00104")["steps"][4]
        self.assertEqual(equal[:3], ((2, 2), (1, 1), "f"))
        self.assertEqual(uneven[:3], ((3, 1), (0, 2), "j"))
        self.assertEqual(open_case("D00104", rule="spring")["steps"][4][2], "g")
        self.assertEqual(open_case("D00008", rule="short")["steps"][4][2], "g")

    def test_observation_ends_before_recovery(self):
        short = open_case("H00000", rule="spring")
        long = open_case("H00001", rule="spring")
        self.assertEqual(short["steps"], long["steps"][:-1])
        self.assertEqual(short["steps"][-1][2], "f")
        self.assertEqual(long["steps"][-1][2], "g")
        self.assertEqual(short["bill"]["label"], "gain")
        self.assertEqual(open_case("H00001", "erase", "spring")["steps"][3][2], "g")

    def test_joint_history_and_counterfactual_nonconsumption(self):
        current = open_case("M00039")
        self.assertEqual(current["steps"][5][:3], ((18, 11), (0, 2), "f"))
        self.assertEqual(current["steps"][6][:3], ((4, 0), (8, 13), "g"))
        other = open_case("M00039", "skip5")
        self.assertEqual(other["steps"][:6], current["steps"][:6])
        self.assertEqual(other["steps"][6][:3], ((16, 9), (0, 4), "f"))
        for i in (2, 3, 7, 8):
            with self.subTest(i=i):
                alt = open_case("M00039", "no"+str(i))
                self.assertEqual(alt["steps"][:i+1], current["steps"][:i+1])
                self.assertEqual(alt["steps"][5 if i < 5 else 10][2], "g")

    def test_same_visible_history_opposite_consequences(self):
        early = open_case("M00039", phase=1)
        late = open_case("M00039", phase=5)
        self.assertEqual([s[:3] for s in early["steps"]], [s[:3] for s in late["steps"]])
        self.assertEqual(early["steps"][5][3:], ((12, 2, 4), (10, 2, 2)))
        self.assertEqual(late["steps"][5][3:], ((13, 2, 5), (10, 7, 4)))
        self.assertEqual(early["bill"]["change"], -8)
        self.assertEqual(late["bill"]["change"], 2)
        self.assertEqual(late["bill"]["slower"], ["b5", "b10"])
        self.assertEqual(late["bill"]["sides"]["b"], dict(change=10, worst=5, late=2))
        self.assertIn("判定 harm", render(late))

    def test_repeat_and_quarter_step_jam(self):
        both = open_case("M03117")["steps"]
        self.assertEqual(both[5][0], (26, 25))
        self.assertEqual([s[2] for s in both[5:7]], ["f", "f"])
        self.assertEqual(open_case("M03117", "wipe")["steps"][6][2], "g")
        self.assertEqual(open_case("M00036")["steps"][5][1:3], ((0, 5), "j"))
        self.assertEqual(open_case("M00036", "stops")["steps"][5][2], "g")

    def test_neighbor_changes_at_same_target_clearance(self):
        small = open_case("M03602")["steps"]
        wide = open_case("W07706")["steps"]
        self.assertEqual(small[4][:3], ((7, 30), (5, 0), "j"))
        self.assertEqual(wide[4][:3], ((0, 30), (12, 0), "g"))
        self.assertEqual(small[5:7], wide[5:7])

    def test_off_target_piece_reverses_loss_with_same_work(self):
        ridge = open_case("S08749", phase=5)["steps"][7]
        other = open_case("W08749", phase=5)["steps"][7]
        flat = open_case("W03050", phase=5)["steps"][4]
        self.assertEqual(ridge, other)
        self.assertEqual(ridge[:3], flat[:3])
        self.assertEqual(ridge[1], (2, 2))
        self.assertEqual(ridge[3:], ((14, 2, 6), (13, 2, 5)))
        self.assertEqual(flat[3:], ((13, 2, 5), (10, 7, 4)))

    def test_no_invented_record(self):
        for args in [("M99999",), ("M00039", "erase"), ("H00000", "live", None, 5),
                     ("D00001", "no2"), ("M00039", "live", "short"), ("W00063", "live", None, 2),
                     ("M00039.csv",)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                open_case(*args)


if __name__ == "__main__":
    unittest.main()

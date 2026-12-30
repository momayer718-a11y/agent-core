"""Examples on a forty-slot calibration ring outside all parameter sweeps."""

import unittest

from mold import Shape, clearances, replay, route, score, spring
from moldcheck import received


EXAMPLE = Shape("sample", 40, 4, 24, 0, 20, "FG")


class ImprintTests(unittest.TestCase):
    def test_half_and_quarter_work_boundaries(self):
        self.assertTrue(spring(4, 4))
        self.assertTrue(spring(5, 0))
        self.assertFalse(spring(5, 3))
        trial = ((7, 13),)
        self.assertEqual(route(trial, "live").mode, "j")
        self.assertEqual(route(trial, "stops").mode, "g")

    def test_two_real_charges_and_a_single_use(self):
        all_paths = replay(EXAMPLE)
        live = all_paths["live"]
        self.assertEqual(live.gap[5:7], ((18, 20), (4, 5)))
        self.assertEqual(live.mode, "gggggfggggfg")
        self.assertEqual(all_paths["skip5"].gap[6], (16, 18))
        self.assertEqual(all_paths["no2"].gap[5], (0, 20))
        self.assertEqual(all_paths["no3"].gap[5], (18, 0))
        self.assertEqual(all_paths["no3"].entry[3], 8)
        self.assertEqual(score(EXAMPLE, all_paths, 1)["needed"], 1)
        self.assertEqual(score(EXAMPLE, all_paths, 5)["success"], 0)

    def test_large_initial_surplus_survives_real_draw(self):
        loaded = EXAMPLE._replace(height=32)
        actual = replay(loaded)
        self.assertEqual(actual["live"].gap[5:7], ((26, 28), (12, 13)))
        self.assertEqual(actual["live"].mode[5:7], "ff")
        self.assertEqual(actual["wipe"].mode[5:7], "fg")
        self.assertEqual(score(loaded, actual, 1)["success"], 0)

    def test_local_draw_is_not_a_full_reset(self):
        for member in ("FG", "AG", "FB"):
            shape = EXAMPLE._replace(middle=member)
            for name in ("live", "no2", "no3", "no7", "no8", "carry", "wipe", "blank",
                         "reverse", "skip5"):
                self.assertEqual(tuple(received(shape._asdict(), name)), clearances(shape, name))
        a = clearances(EXAMPLE._replace(middle="AG"), "live")
        self.assertEqual(a[5], (6, 20))

    def test_reverse_is_about_writing_order(self):
        r = replay(EXAMPLE)
        self.assertEqual(r["reverse"].gap[5], (20, 18))
        self.assertEqual(r["reverse"].entry[:5], r["live"].entry[:5])


if __name__ == "__main__":
    unittest.main()

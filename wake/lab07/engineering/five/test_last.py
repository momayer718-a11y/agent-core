"""History substitutions on short, non-grid fixtures."""

import unittest

from field import Scene, decode, masks, run
from contrast import interval
from last import advantage, replacement, reporter, single


class LastTests(unittest.TestCase):
    def test_change_only_the_perceived_wait(self):
        past = ((6, 0, 13), (23, 0, 28), (40, 1, 46))
        self.assertEqual(replacement(past, True), past[:2] + ((40, 1, 43),))
        self.assertEqual(replacement(past, False), past)
        self.assertEqual(reporter(True)(57, past), 1)
        self.assertEqual(reporter(False)(57, past), 0)

    def test_physical_cost_is_separate(self):
        scene = Scene(6, 0, 0, 3, 1, 0)
        actual = run(scene, "meter", interval(None))
        self.assertEqual(masks(actual), [0, 4])
        self.assertEqual(advantage(actual, scene, "meter", 1, 2), [-1, 0])
        self.assertEqual(single(actual, 1, 2, 3, 3), 1)
        self.assertEqual(single(actual, 1, 2, 3, 6), 0)
        quick = run(scene, "meter", reporter(True))
        self.assertEqual(masks(quick), [0, 60])
        self.assertEqual(quick[1][:3], actual[1][:3])
        self.assertEqual(quick[1][3][3], actual[1][3][3] + 1)

    def test_peer_effect_has_two_signs(self):
        scene = Scene(6, 0, 0, 4)
        together = decode(scene, "press", [2, 2])
        apart = decode(scene, "press", [2, 0])
        self.assertEqual(advantage(together, scene, "press", 0, 1), [-5, -4])
        self.assertEqual(advantage(apart, scene, "press", 0, 1), [3, 4])


if __name__ == "__main__":
    unittest.main()

"""Hand-worked fixtures outside the two grids."""

import unittest

from first import primary
from score import count, difference
from world import Scene, encoded, expand, force_stop, formation_check, kept, play, view_at


def toy(shift=0, early=2, plant="heat", lag=0):
    return Scene(9, 30, 4, 8, 2, 5, lag, plant, shift, early, 0)


class WorldTests(unittest.TestCase):
    def test_formation_and_holding(self):
        scene = toy()
        rows = kept(scene)
        self.assertEqual(rows[0][:3], [[30, 0, 30, 42, 42], [60, 0, 60, 73, 73],
                                       [90, 4, 94, 98, 98]])
        self.assertEqual(formation_check(scene, rows), [4, 8])
        self.assertEqual(rows, expand(scene, encoded(rows)))

    def test_known_exactly_in_time(self):
        scene = toy(shift=1, lag=25)
        rows = kept(scene)
        self.assertEqual(rows[0][5], [178, 4, 182, 185, 210])
        self.assertEqual(view_at(rows, 0, 6)[5], (32, 4, 4, 7, 32))
        late = kept(toy(shift=0, lag=25))
        self.assertEqual(view_at(late, 0, 6)[5], (32, 4, 4, None, None))
        self.assertEqual(primary(toy(lag=25))["first"], [6, 5, 3, None, 7])

    def test_mirror_without_order_effect(self):
        for mode in ("heat", "plain", "light"):
            scene = toy(plant=mode)
            self.assertEqual(play(scene), play(scene._replace(side=1))[::-1])

    def test_natural_benefit_and_avoidable_extra_wait(self):
        scene = toy(shift=1)
        rows = kept(scene)
        natural = difference(scene, kept(scene._replace(early=0)), rows)
        self.assertEqual([r[0] for r in natural], [1, 0])
        self.assertEqual(rows[0][5], [178, 4, 182, 185, 185])
        changed = force_stop(scene)
        self.assertEqual(changed[0][:6], rows[0][:6])
        delta = difference(scene, rows, changed)
        self.assertEqual([r[0] for r in delta], [12, 3])
        self.assertEqual(count(delta)["strict_both_safe"], 1)

    def test_loss_can_move_to_peer(self):
        scene = toy(shift=5)
        delta = difference(scene, kept(scene), force_stop(scene))
        self.assertEqual([r[0] for r in delta], [12, -3])
        self.assertEqual(count(delta)["transferred"], 1)

    def test_an_earlier_arrival_need_not_create_a_visible_difference(self):
        self.assertEqual(primary(toy(plant="plain"))["cause"], "same_history")
        self.assertEqual(primary(toy(early=0))["cause"], "no_early")
        self.assertEqual(primary(toy(lag=120))["cause"], "late")
        self.assertEqual(primary(toy()._replace(event=8))["cause"], "no_next")


if __name__ == "__main__":
    unittest.main()

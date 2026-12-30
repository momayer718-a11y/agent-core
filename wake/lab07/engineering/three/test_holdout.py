"""Encoding checks use only the four-node development graphs."""

from unittest import TestCase, main

from holdout import alias, rename, separate
from second import rings
from worlds import perform


class EncodingTests(TestCase):
    def test_physical_orders_preserved(self):
        for source in rings(4):
            moved = rename(source)
            n = len(source.queries)
            m = len(source.resources)
            for q in range(n):
                original = (7 * q + 3) % n
                for mode in (0, 1):
                    for j in range(m):
                        x, physical = perform(source, original, mode, 1 << j)
                        y, visible = perform(moved, q, mode, 1 << (m - 1 - j))
                        self.assertEqual(x, y)
                        self.assertEqual(physical, int(f"{visible:0{m}b}"[::-1], 2))

    def test_background_does_not_depend_on_failure_or_stage(self):
        world = rename(next(rings(4)))
        for decoration in (alias, separate):
            self.assertEqual(decoration(world, 1, 0, 1, False), decoration(world, 1, 0, 1, True))
            self.assertEqual(decoration(world, 1, 0, 0, False), 0)
        self.assertEqual(alias(world, 1, 0, 1, False), 1)
        self.assertEqual(separate(world, 1, 0, 1, False), 17)


if __name__ == "__main__":
    main()

"""Contract tests for interval coverage, with an independent tick oracle."""

from copy import deepcopy
from itertools import combinations_with_replacement, product
import unittest

from waitparts import cover


MAX = (1 << 63) - 1


class Ticks(int):
    pass


class Rows(list):
    pass


def by_ticks(rows):
    sets = [set(range(a, b)) for a, b in rows]
    common = set.intersection(*sets) if sets else set()
    any_ticks = set().union(*sets)
    groups = []
    for tick in sorted(any_ticks):
        if tick - 1 in any_ticks:
            groups[-1][1] += 1
        else:
            groups.append([tick, tick + 1])
    return {"common": [min(common), max(common)+1] if common else None,
            "shared": len(common), "union": groups, "total": len(any_ticks),
            "floor": min(map(len, sets), default=None)}


class Coverage(unittest.TestCase):
    def test_no_evidence(self):
        self.assertEqual(cover([]), dict(common=None, shared=0, union=[], total=0, floor=None))

    def test_point_waits_only(self):
        self.assertEqual(cover([[4, 4], [0, 0], [4, 4], [MAX, MAX]]),
                         dict(common=None, shared=0, union=[], total=0, floor=0))

    def test_intersection_is_shorter_than_floor(self):
        self.assertEqual(cover([[5, 12], [3, 10], [1, 9], [5, 12]]),
                         dict(common=[5, 9], shared=4, union=[[1, 12]], total=11, floor=7))

    def test_touching_not_shared(self):
        self.assertEqual(cover([[4, 8], [0, 4]]),
                         dict(common=None, shared=0, union=[[0, 8]], total=8, floor=4))

    def test_bridge_out_of_order(self):
        self.assertEqual(cover([[8, 11], [3, 5], [7, 9], [13, 15], [3, 4], [1, 3], [5, 8]]),
                         dict(common=None, shared=0, union=[[1, 11], [13, 15]], total=12, floor=1))

    def test_zero_counts_even_inside_every_wait(self):
        self.assertEqual(cover([[0, 10], [3, 8], [5, 5]]),
                         dict(common=None, shared=0, union=[[0, 10]], total=10, floor=0))

    def test_single_and_duplicates(self):
        for n in (1, 2, 5):
            self.assertEqual(cover([[4, 7]]*n),
                             dict(common=[4, 7], shared=3, union=[[4, 7]], total=3, floor=3))

    def test_zero_does_not_bridge_one_tick_gap(self):
        self.assertEqual(cover([[2, 5], [1, 1], [0, 1], [2, 2]]),
                         dict(common=None, shared=0, union=[[0, 1], [2, 5]], total=4, floor=0))

    def test_boundaries_and_large_gap(self):
        self.assertEqual(cover([[0, MAX], [MAX-1, MAX]]),
                         dict(common=[MAX-1, MAX], shared=1, union=[[0, MAX]], total=MAX, floor=1))
        self.assertEqual(cover([[0, 1], [MAX-1, MAX]])["total"], 2)
        self.assertEqual(cover([[0, MAX]])["floor"], MAX)

    def test_no_mutation_or_shared_lists(self):
        shared = [2, 8]
        source = [shared, [0, 9], shared]
        before = deepcopy(source)
        answer = cover(source)
        answer["common"][0] = 100
        self.assertEqual(answer["union"], [[0, 9]])
        answer["union"][0][1] = 100
        answer["union"].clear()
        self.assertEqual(source, before)
        self.assertEqual(cover(source), by_ticks(source))
        one = cover([shared])
        one["union"][0][1] = 1
        self.assertEqual(one["common"], shared)
        self.assertEqual(shared, [2, 8])

    def test_full_shape_and_ordinary_types(self):
        out = cover([[2, 3]])
        self.assertIs(type(out), dict)
        self.assertTrue(all(type(k) is str for k in out))
        for value in (out["common"], out["union"], *out["union"]):
            self.assertIs(type(value), list)
        for value in (out["floor"], out["total"], out["shared"], *out["common"], *out["union"][0]):
            self.assertIs(type(value), int)

    def test_bad_outer(self):
        for value in (None, "12", b"", 3, True, {}, (), ([1, 2],), Rows(), iter([[0, 0]])):
            with self.assertRaises(ValueError):
                cover(value)

    def test_bad_inner(self):
        for value in (None, 3, True, "", "01", {0: 1, 1: 2}, (0, 1), [], [1], [1, 2, 3],
                      Rows([1, 2]), iter([1, 2])):
            with self.assertRaises(ValueError):
                cover([value])

    def test_illegal_ticks_and_order(self):
        for value in (-1, MAX+1, True, False, 0.0, 1.0, float("nan"), None, "1", Ticks(1), [], {}):
            for row in ([0, value], [value, MAX]):
                with self.assertRaises(ValueError):
                    cover([row])
        with self.assertRaises(ValueError):
            cover([[6, 5]])

    def test_invalid_suffix_after_both_floor_and_shared_hit_zero(self):
        for value in ([0, False], [8, 7], [3, MAX+1], [0], None):
            rows = [[8, 9], [0, 2], [1, 1], value]
            before = deepcopy(rows)
            with self.assertRaises(ValueError):
                cover(rows)
            self.assertEqual(rows, before)

    def test_small_grid(self):
        intervals = list(combinations_with_replacement(range(4), 2))
        for size in range(4):
            for choice in product(intervals, repeat=size):
                rows = [list(pair) for pair in choice]
                self.assertEqual(cover(rows), by_ticks(rows), rows)


if __name__ == "__main__":
    unittest.main()

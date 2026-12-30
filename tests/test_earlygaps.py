"""Public contract tests using synthetic times."""

from itertools import accumulate
import unittest

from corework.earlygaps import gaps


TOP = (1 << 63) - 1


class Number(int):
    pass


class Times(list):
    pass


def reference(arrivals, window):
    lengths = []
    rows = []
    for j, t in enumerate(arrivals):
        d = t - arrivals[j - 1] if j else None
        a = sorted(lengths[-window:])
        n = len(a)
        m = a[(n - 1) // 2] + a[n // 2] if n else None
        rows.append({"gap": d, "median2": m, "early": None if m is None else 2 * d < m})
        if d is not None:
            lengths.append(d)
    return rows


class GapTests(unittest.TestCase):
    def test_empty_and_first(self):
        self.assertEqual(gaps([], 1), [])
        self.assertEqual(gaps([TOP], TOP), [{"gap": None, "median2": None, "early": None}])

    def test_one_gap_suffices_only_for_the_next_decision(self):
        self.assertEqual(gaps([2, 12, 18], 5), [
            {"gap": None, "median2": None, "early": None},
            {"gap": 10, "median2": None, "early": None},
            {"gap": 6, "median2": 20, "early": True}])

    def test_equal_is_not_early_and_bool_is_exact(self):
        x = gaps([0, 8, 16, 24, 31], 2)
        self.assertIsNone(x[1]["early"])
        self.assertIs(x[2]["early"], False)
        self.assertIs(x[3]["early"], False)
        self.assertIs(x[4]["early"], True)
        self.assertIs(type(x[4]["gap"]), int)
        self.assertIs(type(x[4]["median2"]), int)

    def test_even_median_is_not_rounded(self):
        x = gaps([1, 8, 18, 26, 35], 2)
        self.assertEqual(x[3], {"gap": 8, "median2": 17, "early": True})
        self.assertEqual(x[4], {"gap": 9, "median2": 18, "early": False})

    def test_exact_near_top(self):
        d = (TOP - 2) // 3
        x = gaps([0, d, 2 * d + 1, 3 * d + 1], TOP)
        self.assertEqual(x[-1], {"gap": d, "median2": 2 * d + 1, "early": True})
        self.assertEqual(gaps([0, TOP - 1, TOP], 1)[-1],
                         {"gap": 1, "median2": 2 * (TOP - 1), "early": True})
        self.assertEqual(gaps([0, TOP], TOP)[1]["gap"], TOP)

    def test_window_one_replaces_the_oldest(self):
        records = gaps([0, 100, 101, 111, 114], 1)
        self.assertEqual([r["median2"] for r in records], [None, None, 200, 2, 20])
        self.assertEqual([r["early"] for r in records], [None, None, True, False, True])

    def test_prefixes_do_not_see_later_arrivals(self):
        times = [4, 11, 26, 41, 50, 52, 70, 71, 77, 78]
        for window in (1, 2, 5, TOP):
            long = gaps(times, window)
            for n in range(len(times) + 1):
                self.assertEqual(long[:n], gaps(times[:n], window))

    def test_translation_and_scale(self):
        times = [0, 2, 5, 7, 13, 18, 22, 27]
        known = gaps(times, 3)
        self.assertEqual(known, gaps([i + TOP - 27 for i in times], 3))
        for a, b in zip(known, gaps([i * 13 for i in times], 3), strict=True):
            self.assertIs(a["early"], b["early"])
            for key in ("gap", "median2"):
                self.assertEqual(b[key], None if a[key] is None else 13 * a[key])

    def test_shape_is_independent_and_input_untouched(self):
        ticks = [0, 1, 2, 3, 4, 5]
        snapshot = ticks.copy()
        result = gaps(ticks, 3)
        self.assertIs(type(result), list)
        self.assertTrue(all(type(r) is dict and set(r) == {"gap", "median2", "early"}
                            for r in result))
        result[2].clear()
        self.assertEqual(ticks, snapshot)
        self.assertEqual(result[3], {"gap": 1, "median2": 2, "early": False})
        self.assertEqual(gaps(ticks, 3), reference(ticks, 3))

    def test_repeated_and_buried_expirations(self):
        lengths = ([8, 1, 8, 4, 8, 7, 8, 1, 1, 1] * 29 + list(range(1, 400)) +
                   list(range(400, 0, -1)) + [13, 13, 13] * 87)
        series = list(accumulate(lengths, initial=0))
        for size in (1, 2, 3, 4, 5, 17, 84, 127):
            self.assertEqual(gaps(series, size), reference(series, size))

    def test_sparse_large_window(self):
        n = 24000
        start = TOP - n * (n + 1) // 2
        ticks = list(accumulate(range(1, n + 1), initial=start))
        x = gaps(ticks, n // 2)
        self.assertEqual(len(x), n + 1)
        for j in (2, n // 2, n // 2 + 1, n // 2 + 2, n):
            self.assertEqual(x[j]["median2"], max(1, j - n // 2) + j - 1)
            self.assertIs(x[j]["early"], False)

    def test_window_is_checked_even_when_empty(self):
        for bad in (0, -1, True, False, TOP + 1, 1.0, "3", None, [], {}, Number(1)):
            with self.assertRaises(ValueError):
                gaps([], bad)

    def test_plain_list_only(self):
        for bad in (None, 0, "", {}, (0, 1), range(3), iter([1, 2]), Times([1, 2])):
            with self.assertRaises(ValueError):
                gaps(bad, 1)

    def test_tick_types_and_range(self):
        for bad in (None, False, True, "1", 1.0, Number(1), [1], {"a": 3}, -1, TOP + 1):
            with self.assertRaises(ValueError):
                gaps([bad], 1)
            with self.assertRaises(ValueError):
                gaps([0, bad], 4)

    def test_bad_tail_rejected_without_sorting_or_mutation(self):
        for seq in ([1, 1], [3, 2], [0, 3, 7, 3], [0, 3, 8, 8], [0, 2, TOP, TOP + 1]):
            old = seq.copy()
            with self.assertRaises(ValueError):
                gaps(seq, 1)
            self.assertEqual(seq, old)


if __name__ == "__main__":
    unittest.main()

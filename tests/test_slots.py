"""Portable contract tests for service occupancy."""

from copy import deepcopy
import json
import unittest

from corework.slots import occupancy

MAXIMUM = 2**63 - 1


class SpecialInt(int):
    pass


class SpecialID(str):
    pass


class SpecialRow(list):
    pass


class SpecialTimes(dict):
    pass


class SlotTests(unittest.TestCase):
    def expect(self, rows, limit, peak, busy, area, over=0, first=None, names=()):
        snapshot = deepcopy(rows)
        result = occupancy(rows, limit)
        self.assertEqual(snapshot, rows)
        self.assertEqual(result, dict(peak=peak, busy=busy, area=area, over=over,
                                      first=first, witness=list(names)))
        self.assertEqual(result, occupancy(dict(reversed(rows.items())), limit))
        self.assertEqual(result, json.loads(json.dumps(result)))
        for field in ("peak", "busy", "area", "over"):
            self.assertIs(type(result[field]), int)
        if first is not None:
            self.assertIs(type(result["first"]), int)
        return result

    def reject(self, rows, capacity=1):
        old = deepcopy(rows)
        with self.assertRaises(ValueError):
            occupancy(rows, capacity)
        self.assertEqual(rows, old)

    def test_empty_and_single(self):
        self.expect({}, 1, 0, 0, 0)
        self.expect({"x": [0, 0, 1]}, MAXIMUM, 1, 1, 1)

    def test_cutover_never_joins_finishing_jobs(self):
        self.expect({"a": [0, 1, 3], "b": [2, 3, 7], "c": [0, 7, 8]}, 1, 1, 7, 7)
        self.expect({"a": [0, 0, 2], "b": [1, 2, 5], "c": [0, 0, 3],
                     "d": [2, 2, 4]}, 2, 3, 5, 10, 1, 2, ("b", "c", "d"))

    def test_exact_capacity_and_gaps(self):
        rows = {"x": [0, 3, 5], "y": [1, 3, 5], "w": [0, 12, 20]}
        self.expect(rows, 2, 2, 10, 12)
        self.expect(rows, 1, 2, 10, 12, 2, 3, ("x", "y"))

    def test_first_is_zero_and_witness_is_not_limited_to_capacity(self):
        rows = {k: [0, 0, 4] for k in ("0", "a", "z", "B", "b")}
        self.expect(rows, 1, 5, 4, 20, 4, 0, ("0", "B", "a", "b", "z"))

    def test_first_and_peak_are_different(self):
        rows = {"b": [0, 1, 3], "a": [1, 1, 9], "d": [0, 3, 5], "e": [0, 3, 5],
                "g": [0, 7, 8], "c": [1, 3, 6]}
        self.expect(rows, 1, 4, 8, 18, 6, 1, ("a", "b"))

    def test_over_is_time_not_excess_area(self):
        rows = {k: [0, 7, 10] for k in ("x", "y", "z", "A")}
        self.expect(rows, 2, 4, 3, 12, 3, 7, ("A", "x", "y", "z"))

    def test_submission_is_not_occupation(self):
        rows = {"p": [0, 99, 100], "q": [1, 100, 101]}
        self.expect(rows, 1, 1, 2, 2)
        self.assertEqual(occupancy(rows, 1), occupancy({"p": [99, 99, 100], "q": [88, 100, 101]}, 1))

    def test_wide_range_and_unbounded_totals(self):
        limit = MAXIMUM
        self.expect({"A": [0, 0, limit], "a": [1, 1, limit],
                     "q": [limit - 1, limit - 1, limit]},
                    2, 3, limit, 2 * limit, 1, limit - 1, ("A", "a", "q"))
        self.expect({"x": [0, 0, 1], "z": [0, limit - 1, limit]}, 1, 1, 2, 2)

    def test_id_boundaries_aliases_and_fresh_output(self):
        maximum = "X" + "-_." * 21
        shared = [0, 1, 2]
        rows = {maximum: shared, "A": shared}
        result = self.expect(rows, 1, 2, 1, 2, 1, 1, ("A", maximum))
        result["witness"].clear()
        self.assertIs(rows["A"], shared)
        self.expect(rows, 1, 2, 1, 2, 1, 1, ("A", maximum))
        self.assertIsNot(occupancy({}, 1)["witness"], occupancy({}, 1)["witness"])

    def test_capacity_type_and_bounds(self):
        for bad in (True, False, None, 0, -1, 1.0, SpecialInt(1), "1", [], {}, MAXIMUM + 1):
            self.reject({}, bad)

    def test_exact_mapping_and_rows(self):
        for bad in (None, True, 0, "", [], (), [("x", [0, 0, 1])], SpecialTimes()):
            self.reject(bad)
        for row in (None, True, 1.0, "", {}, {"a": 1}, (0, 1, 2), SpecialRow([0, 1, 2]),
                    [], [0], [0, 1], [0, 1, 2, 3], [0, [1], 2], [0, {}, 2]):
            self.reject({"x": row})

    def test_exact_integer_times(self):
        for i in range(3):
            for bad in (False, True, None, "1", -1, 1.0, SpecialInt(1), MAXIMUM + 1):
                row = [0, 1, 2]
                row[i] = bad
                self.reject({"x": row})
        self.reject({"y": [0, 0, SpecialInt(1)]})
        self.reject({"y": [0, 0, True]})

    def test_id_restrictions(self):
        for key in (True, 1, 0.0, None, ("a",), "", "a" * 65, "-a", "_a", ".a", "é", "字",
                    "x\n", " x", "a ", "a／", "q/", "a\x00", "a３", SpecialID("a")):
            self.reject({key: [0, 0, 1]})

    def test_time_order(self):
        for row in ([0, 0, 0], [2, 1, 3], [0, 2, 1], [0, 2, 2], [MAXIMUM] * 3):
            self.reject({"x": row})

    def test_must_validate_after_first_overload(self):
        self.reject({"a": [0, 0, 2], "b": [0, 0, 1], "z": [3, 5, 5]})


if __name__ == "__main__":
    unittest.main()

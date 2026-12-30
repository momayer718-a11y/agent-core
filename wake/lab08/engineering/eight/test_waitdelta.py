"""Public examples, exact schema checks and error paths for decompose."""

from copy import deepcopy
import unittest

from waitdelta import decompose


LIMIT = (1 << 63) - 1


def item(name="r", times=None):
    return {"id": name, "times": [0, 1, 2, 3] if times is None else times}


class Name(str):
    pass


class Tick(int):
    pass


class Rows(list):
    pass


class Row(dict):
    pass


class Durations(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(decompose([]), [])

    def test_same_tick(self):
        self.assertEqual(decompose([item("a", [LIMIT] * 4)]),
                         [{"id": "a", "parts": [0] * 4, "delta": [0] * 4}])

    def test_first_is_the_reference(self):
        data = [item("z", [8, 9, 13, 16]), item("0", [8, 13, 13, 16]),
                item("a", [8, 9, 10, 17]), item("Z", [8, 8, 8, 9])]
        self.assertEqual(decompose(data), [
            dict(id="z", parts=[1, 4, 3, 8], delta=[0, 0, 0, 0]),
            dict(id="0", parts=[5, 0, 3, 8], delta=[4, -4, 0, 0]),
            dict(id="a", parts=[1, 1, 7, 9], delta=[0, -3, 4, 1]),
            dict(id="Z", parts=[0, 0, 1, 1], delta=[-1, -4, -2, -7]),
        ])

    def test_extreme_differences(self):
        m = LIMIT
        out = decompose([item("x", [0, m, m, m]), item("y", [0, 0, m, m]),
                         item("z", [0, 0, 0, m]), item("0", [0] * 4)])
        self.assertEqual([r["delta"] for r in out],
                         [[0] * 4, [-m, m, 0, 0], [-m, 0, m, 0], [-m, 0, 0, -m]])

    def test_equal_durations_at_different_offsets(self):
        a, b = decompose([item("one", [5, 6, 10, 11]), item("two", [5, 11, 15, 16])])
        self.assertEqual(a["parts"], [1, 4, 1, 6])
        self.assertEqual(b["delta"], [5, 0, 0, 5])

    def test_rebase(self):
        a, b, c = data = [item("X"), item("y", [0, 3, 3, 7]), item("Y", [0, 0, 4, 4])]
        old, new = decompose(data), decompose([b, c, a])
        self.assertEqual([r["id"] for r in new], ["y", "Y", "X"])
        for row, earlier in zip(new, [old[1], old[2], old[0]], strict=True):
            self.assertEqual(row["parts"], earlier["parts"])
            self.assertEqual(row["delta"], [x - y for x, y in zip(earlier["delta"], old[1]["delta"])])

    def test_identifier_limits(self):
        names = ["0", "r", "R", "9" + ".-_" * 21, "T-_.9"]
        self.assertEqual([r["id"] for r in decompose([item(n) for n in names])], names)

    def test_no_shared_lists_or_mutation(self):
        t = [3, 3, 3, 3]
        a = [item("a", t), item("b", t)]
        old = deepcopy(a)
        rows, second = decompose(a), decompose(a)
        self.assertEqual(a, old)
        rows[0]["parts"][0] = 6
        rows[0]["delta"].append(8)
        self.assertEqual(rows[1], dict(id="b", parts=[0] * 4, delta=[0] * 4))
        self.assertEqual(second, decompose(old))
        self.assertEqual(a, old)


class InvalidInputs(unittest.TestCase):
    def reject(self, *bad):
        for n, data in enumerate(bad):
            with self.subTest(case=n):
                with self.assertRaises(ValueError):
                    decompose(data)

    def test_container_types(self):
        self.reject(None, True, 1, "", {}, (), iter([]), Rows([item()]),
                    [Row(item())], [1], [None], [[1, 2, 3, 4]])

    def test_exact_fields(self):
        self.reject([{}], [{"id": "r"}], [{"times": [0] * 4}],
                    [dict(item(), other=3)], [{Name("id"): "r", "times": [0] * 4}],
                    [{"id": "r", Name("times"): [0] * 4}], [{1: "r", "times": [0] * 4}])

    def test_bad_names(self):
        for name in (None, 1, True, Name("a"), [], {}, "-", " a", "a\n", "a ", ".r",
                     "_r", "a/b", "q\0", "a" * 65, "", "é", "８", "a..$"):
            self.reject([item(name)])

    def test_duplicate_with_other_rows(self):
        self.reject([item("a"), item("A"), item("a", [0] * 4)])

    def test_times_shape(self):
        for t in ([], (), "0123", True, None, [0] * 3, [0] * 5, (0, 1, 2, 3),
                  Rows([0] * 4), {0: 0, 1: 1, 2: 2, 3: 3}):
            self.reject([{"id": "r", "times": t}])

    def test_tick_type_and_bounds(self):
        for i in range(4):
            for v in (True, False, 1.0, Tick(1), "1", None, [], {}, -1, LIMIT + 1):
                t = [0] * i + [v] + [LIMIT] * (3 - i)
                self.reject([item("x", t)])

    def test_any_decrease(self):
        self.reject([item("a", [2, 1, 2, 3])], [item("b", [0, 2, 1, 2])],
                    [item("c", [0, 1, 2, 1])])

    def test_late_mismatched_origin(self):
        rows = [item("a"), item("b"), item("c", [1, 1, 2, 3])]
        saved = deepcopy(rows)
        self.reject(rows, list(reversed(rows)))
        self.assertEqual(rows, saved)


if __name__ == "__main__":
    unittest.main()

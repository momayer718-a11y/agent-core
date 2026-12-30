"""Interface checks for the independent per-job bill."""

from copy import deepcopy
import unittest

from corework.casebill import cost


MAX = 2**63-1


def job(name="x", side="a", base=5, trial=5, limit=5):
    return dict(id=name, side=side, base=base, trial=trial, limit=limit)


class Number(int):
    pass


class Text(str):
    pass


class Table(list):
    pass


class Row(dict):
    pass


class BillTests(unittest.TestCase):
    def test_empty_results_are_independent(self):
        first = cost([])
        first["slower"].append("z")
        first["sides"]["a"] = {}
        self.assertEqual(cost([]), dict(label="flat", change=0, slower=[], faster=[], sides={}))

    def test_flat_including_existing_late_jobs(self):
        self.assertEqual(cost([job("a", "a", 0, 0, 0), job("b", "a", 7, 7, 2)]),
                         dict(label="flat", change=0, slower=[], faster=[],
                              sides={"a": dict(change=0, worst=0, late=0)}))

    def test_net_gain_cannot_conceal_one_slower_job(self):
        self.assertEqual(cost([job("w", "a", 15, 2, 2), job("s", "b", 1, 2, 1)]), {
            "label": "harm", "change": -12, "slower": ["s"], "faster": ["w"],
            "sides": {"a": {"change": -13, "worst": -13, "late": -1},
                      "b": {"change": 1, "worst": 1, "late": 1}}})

    def test_neutral_total_can_include_harm(self):
        result = cost([job("r", "a", 4, 3, 3), job("q", "a", 3, 4, 3)])
        self.assertEqual(result, dict(label="harm", change=0, slower=["q"], faster=["r"],
                                      sides={"a": dict(change=0, worst=0, late=0)}))

    def test_peaks_can_move_between_jobs(self):
        rows = [job("q", "a", 14, 3, 3), job("a", "a", 2, 11, 15), job("r", "a", 7, 4, 4)]
        value = cost(rows)
        self.assertEqual(value["sides"]["a"], dict(change=-5, worst=-3, late=-2))
        self.assertEqual(value["label"], "harm")

    def test_limits_are_per_job_and_strict(self):
        rows = [job("i", "x", 3, 2, 2), job("j", "x", 5, 4, 5),
                job("k", "x", 2, 1, 0), job("m", "y", 0, 0, 0)]
        self.assertEqual(cost(rows), dict(label="gain", change=-3, slower=[],
                         faster=["i", "j", "k"], sides={
                             "x": dict(change=-3, worst=-1, late=-1),
                             "y": dict(change=0, worst=0, late=0)}))

    def test_lists_keep_original_order_across_sides(self):
        rows = [job("z", "b", 0, 1), job("k", "a", 2, 0), job("p"),
                job("A", "c", 1, 8), job("K", "b", 5, 2), job("0", "a", 3, 4)]
        result = cost(rows)
        self.assertEqual(result["slower"], ["z", "A", "0"])
        self.assertEqual(result["faster"], ["k", "K"])
        self.assertEqual(result["sides"], cost(rows[::-1])["sides"])
        self.assertEqual(result["change"], 4)

    def test_exact_boundaries_and_wide_totals(self):
        for old, new in ((0, MAX), (MAX, 0)):
            result = cost([job(str(i), "1", old, new, MAX) for i in range(5)])
            self.assertEqual(result["change"], 5*(new-old))
            self.assertEqual(result["sides"]["1"], dict(change=5*(new-old), worst=new-old, late=0))
            for v in result["sides"]["1"].values():
                self.assertIs(type(v), int)

    def test_no_mutation_or_sharing(self):
        rows = [job("a", "a", 1, 2), job("b", "b", 1, 2)]
        original = deepcopy(rows)
        result = cost(rows)
        result["slower"].clear()
        result["sides"]["a"]["change"] = 88
        self.assertEqual(result["sides"]["b"]["change"], 1)
        self.assertEqual(rows, original)
        self.assertEqual(cost(rows)["slower"], ["a", "b"])
        self.assertEqual(cost(rows)["sides"]["a"]["change"], 1)

    def test_ids_and_sides(self):
        names = ["A", "a", "0", "a.-_", "1_"+"9"*62, "9"*64]
        self.assertEqual(set(cost([job(k, k) for k in names])["sides"]), set(names))
        for key in ("id", "side"):
            for invalid in ("", "-0", "_q", ".q", "q ", "q\n", "a/b", "x"*65, "２",
                            "é", "a\0", Text("ok"), False, 1, {}, [], None):
                with self.subTest(key=key, invalid=invalid), self.assertRaises(ValueError):
                    cost([job() | {key: invalid}])

    def test_job_identifiers_unique_across_all_sides(self):
        for side in ("a", "b"):
            with self.assertRaises(ValueError):
                cost([job(), job("y"), job("x", side)])

    def test_plain_list_of_plain_objects_only(self):
        for invalid in (None, 0, "", (), {}, Table(), Table([job()]), (job(),)):
            with self.assertRaises(ValueError):
                cost(invalid)
        for invalid in (None, True, [], (), {}, 1, "x", Row(job()), list(job().values())):
            with self.assertRaises(ValueError):
                cost([invalid])

    def test_exact_ordinary_keys(self):
        for key in job():
            rest = job()
            v = rest.pop(key)
            for invalid in (rest, rest | {Text(key): v}, rest | {0: v},
                            job() | {"extra": 1}, rest | {"extra": 1}):
                with self.assertRaises(ValueError):
                    cost([invalid])

    def test_numbers_strictly_bounded(self):
        for key in ("trial", "base", "limit"):
            for invalid in (None, True, False, Number(1), 1.0, "1", -1, MAX+1, 1<<150, [], {}):
                with self.subTest(key=key, invalid=invalid), self.assertRaises(ValueError):
                    cost([job() | {key: invalid}])

    def test_full_validation_after_harm(self):
        rows = [job(str(i), "s", 0, 1, 0) for i in range(10000)]
        self.assertEqual(cost(rows)["sides"]["s"]["late"], 10000)
        with self.assertRaises(ValueError):
            cost(rows+[job("bad", trial=True)])


if __name__ == "__main__":
    unittest.main()

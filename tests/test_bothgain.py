"""Public boundary and regression tests for judge."""

from copy import deepcopy
import json
import unittest

from corework.bothgain import judge


def stat(total=10, worst=4, late=2):
    return {"total": total, "worst": worst, "late": late}


def baseline():
    return {"b": stat(), "A": stat()}


class Verdicts(unittest.TestCase):
    def test_all_better_with_ties_on_guardrails(self):
        self.assertEqual(judge(baseline(), {"b": stat(8, 4, 2), "A": stat(9, 3, 2)}),
                         {"better": ["A", "b"], "harmed": [], "neutral": [],
                          "joint": True, "net": 3})

    def test_one_neutral_blocks_joint(self):
        result = judge(baseline(), {"A": stat(8), "b": stat(10, 1, 0)})
        self.assertEqual(result, {"better": ["A"], "harmed": [], "neutral": ["b"],
                                  "joint": False, "net": 2})

    def test_worse_tail_or_more_late_overrules_total(self):
        result = judge(baseline(), {"b": stat(8, 5, 1), "A": stat(8, 2, 3)})
        self.assertEqual(result, {"better": [], "harmed": ["A", "b"], "neutral": [],
                                  "joint": False, "net": 4})

    def test_third_party_pays(self):
        old = dict(baseline(), newcomer=stat())
        new = {"A": stat(5), "b": stat(6), "newcomer": stat(12, 2, 0)}
        self.assertTrue(judge(baseline(), {k: new[k] for k in baseline()})["joint"])
        self.assertEqual(judge(old, new), {"better": ["A", "b"], "harmed": ["newcomer"],
                                           "neutral": [], "joint": False, "net": 7})

    def test_net_zero_transfer(self):
        result = judge(baseline(), {"A": stat(11), "b": stat(9)})
        self.assertEqual(result, {"better": ["b"], "harmed": ["A"], "neutral": [],
                                  "joint": False, "net": 0})

    def test_negative_net(self):
        result = judge(baseline(), {"A": stat(50), "b": stat(40)})
        self.assertEqual(result["net"], -70)
        self.assertEqual(result["harmed"], ["A", "b"])

    def test_flat_total_with_late_rise(self):
        self.assertEqual(judge(baseline(), {"A": stat(10, 3, 3), "b": stat()})["harmed"],
                         ["A"])

    def test_exact_shared_input(self):
        both = baseline()
        got = judge(both, both)
        self.assertEqual(got, {"better": [], "harmed": [], "neutral": ["A", "b"],
                               "joint": False, "net": 0})
        self.assertIs(type(got["joint"]), bool)
        self.assertIs(type(got["net"]), int)

    def test_only_stated_relations(self):
        strange = {"A": stat(0, 0, 100000), "b": stat(1, 0, 98)}
        self.assertEqual(judge(strange, strange)["neutral"], ["A", "b"])

    def test_unbounded_signed_sums(self):
        n = 1 << 50000
        old = {s: stat(n, n, n) for s in "AB"}
        new = {s: stat(0, 0, 0) for s in "AB"}
        self.assertEqual(judge(old, new)["net"], n*2)
        self.assertEqual(judge(new, old)["net"], -n*2)
        self.assertTrue(judge(old, new)["joint"])

    def test_ascii_order_and_independent_lists(self):
        ids = ["n2", "n10", "Z", "0", "x_-." + "a"*60, "z", "A", "n", "a"]
        old = {s: stat() for s in ids}
        new = {s: stat(9+i%3) for i, s in enumerate(ids)}
        expected = {"better": sorted(ids[::3]), "neutral": sorted(ids[1::3]),
                    "harmed": sorted(ids[2::3]), "net": 0, "joint": False}
        out = judge(old, new)
        self.assertEqual(out, expected)
        out["harmed"].clear()
        self.assertEqual(judge(dict(reversed(list(old.items()))), new), expected)

    def test_json_round_trip_and_no_mutation(self):
        shared = stat()
        arms = ({"A": shared, "b": shared}, {"A": stat(9), "b": shared})
        untouched = deepcopy(arms)
        result = judge(*arms)
        self.assertEqual(arms, untouched)
        self.assertEqual(result, judge(*json.loads(json.dumps(arms))))

    def test_large_multi_party(self):
        sides = [str(i) for i in range(12000)]
        old = {s: stat() for s in sides}
        new = {s: stat(8) for s in reversed(sides)}
        result = judge(old, new)
        self.assertEqual(result["better"], sorted(sides))
        self.assertTrue(result["joint"])
        self.assertEqual(result["net"], 24000)


class Rejection(unittest.TestCase):
    def reject(self, bad):
        with self.assertRaises(ValueError):
            judge(bad, baseline())
        with self.assertRaises(ValueError):
            judge(baseline(), bad)

    def test_empty_and_solo(self):
        for bad in ({}, {"A": stat()}):
            with self.assertRaises(ValueError):
                judge(bad, bad)

    def test_mismatched_parties(self):
        self.reject({"A": stat(), "B": stat()})
        self.reject(dict(baseline(), extra=stat()))

    def test_no_implicit_conversion(self):
        for x in (None, True, 0, "A", [stat(), stat()], (stat(), stat())):
            self.reject(x)
            self.reject({"A": x, "b": stat()})

    def test_bad_ids_even_when_matching(self):
        for k in ("", ".a", "-z", "_k", "a/b", "a b", "é", "a中", "A\n", "x"*65,
                  "\x1b", 0, False, ("key",), None, type("S", (str,), {})("A")):
            bad = {k: stat(), "b": stat()}
            with self.assertRaises(ValueError):
                judge(bad, bad)

    def test_extra_or_missing(self):
        for name in stat():
            row = stat()
            del row[name]
            self.reject({"A": row, "b": stat()})
            row["other"] = 0
            self.reject({"A": row, "b": stat()})
        self.reject({"A": stat(), "b": dict(stat(), extra=1)})

    def test_no_bool_float_negative_or_subclass(self):
        for field in stat():
            for v in (True, False, -1, None, 0.0, "0", [], {}, type("I", (int,), {})(0)):
                row = stat(0, 0, 0)
                row[field] = v
                self.reject({"A": stat(), "b": row})

    def test_mapping_and_field_subclasses(self):
        mapping = type("M", (dict,), {})
        self.reject(mapping(baseline()))
        self.reject({"A": stat(), "b": mapping(stat())})
        string = type("S", (str,), {})
        self.reject({"A": {string(k): v for k, v in stat().items()}, "b": stat()})

    def test_impossible_worst_in_last_party(self):
        self.reject({"A": stat(), "b": stat(4, 5, 0)})


if __name__ == "__main__":
    unittest.main()

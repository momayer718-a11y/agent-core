"""Run with python -B -m unittest -v test_unfinished."""

import copy
import itertools
import unittest

from corework.unfinished import bounds

MAX = 2**63 - 1
ONE = {"j": ["j", 0, 1, 1]}
DONE = {"j": [0, 0, 1]}


class Integer(int):
    pass


class Name(str):
    pass


class Array(list):
    pass


class Object(dict):
    pass


def small_grid():
    """Generate legal times forward, then compare every possible supplied triple."""
    good = rejected = 0
    for arrived, need, limit, cut in itertools.product(range(4), range(1, 4), range(5), range(6)):
        jobs = {"x": ["a", arrived, need, limit]}
        domain = {}
        for submitted in range(arrived, cut):
            for started in range(submitted, cut-need):
                finish = started+need
                domain[submitted, started, finish] = finish-arrived
        for trip in itertools.chain([None], itertools.product(range(5), repeat=3)):
            times = {} if trip is None else {"x": list(trip)}
            allowed = trip is None or trip in domain
            try:
                got = bounds(jobs, times, cut)
            except ValueError:
                if allowed:
                    raise
                rejected += 1
            else:
                duration = domain.get(trip, need)
                expected = {"missing": ["x"] if trip is None else [],
                            "future": ["x"] if arrived >= cut else [],
                            "floor": {"a": duration}, "late_floor": {"a": int(duration > limit)}}
                if not allowed or got != expected:
                    raise AssertionError((jobs, times, cut, got))
                good += 1
    return good, rejected


class BoundsTests(unittest.TestCase):
    def bad(self, jobs, times, cut):
        with self.assertRaises(ValueError):
            bounds(jobs, times, cut)

    def test_empty_and_unlimited_sides(self):
        self.assertEqual(bounds({}, {}, 0), {"missing": [], "future": [], "floor": {}, "late_floor": {}})
        jobs = {s: [s, 0, 1, 0] for s in "cbAz1"}
        result = bounds(jobs, {}, 0)
        self.assertEqual(result["future"], sorted(jobs))
        self.assertEqual(result["future"], result["missing"])
        self.assertEqual(list(result["floor"]), sorted(jobs))
        self.assertEqual(list(result["late_floor"]), sorted(jobs))
        self.assertEqual(result["floor"], {k: 1 for k in jobs})
        self.assertEqual(result["late_floor"], result["floor"])

    def test_charge_from_arrival_and_include_future(self):
        jobs = {"b": ["Y", 8, 2, 1], "a": ["X", 0, 2, 6], "Z": ["X", 5, 1, 0],
                "q": ["X", 1, 3, 40], "Y": ["Y", 7, 1, 1]}
        result = bounds(jobs, {"a": [2, 4, 6], "Z": [5, 5, 6]}, 7)
        self.assertEqual(result, {"missing": ["Y", "b", "q"], "future": ["Y", "b"],
                                  "floor": {"X": 10, "Y": 3}, "late_floor": {"X": 1, "Y": 1}})

    def test_no_receipt_is_not_evidence_of_waiting(self):
        self.assertEqual(bounds(ONE, {}, MAX), bounds(ONE, {}, 1))
        self.assertEqual(bounds(ONE, {}, MAX)["floor"], {"j": 1})
        self.assertEqual(bounds(ONE, DONE, MAX)["late_floor"], {"j": 0})
        self.assertEqual(bounds(ONE, {"j": [8, 9, 10]}, 11)["late_floor"], {"j": 1})

    def test_bounds_and_large_sum(self):
        job = {"x": ["Y", 0, MAX, MAX], "a": ["Y", 0, MAX, 0], "z": ["Z", MAX, 2, 1]}
        self.assertEqual(bounds(job, {}, MAX), {
            "floor": {"Y": 2*MAX, "Z": 2}, "late_floor": {"Y": 1, "Z": 1},
            "missing": ["a", "x", "z"], "future": ["z"]})
        self.assertEqual(bounds(ONE, {"j": [0, MAX-2, MAX-1]}, MAX)["floor"]["j"], MAX-1)
        self.bad(ONE, {"j": [0, MAX-1, MAX]}, MAX)

    def test_nonmonotone_times_and_wrong_work(self):
        for triple in ([1, 0, 1], [0, 1, 1], [0, 3, 2], [0, 0, 2], [0, 3, 4]):
            self.bad(ONE, {"j": triple}, 4)
        self.bad({"j": ["x", 1, 1, 0]}, DONE, 5)
        self.bad(ONE, DONE, 1)
        self.bad(ONE, {"unknown": [0, 0, 1]}, 2)
        self.bad({}, DONE, 3)
        self.bad({"j": ["j", 0, 0, 1]}, {}, 0)

    def test_structures_and_subclasses(self):
        for bad in (None, [], [ONE], 1, "job", (), Object()):
            self.bad(bad, {}, 2)
            self.bad({}, bad, 2)
        for row in (None, (), ("x", 0, 1, 1), ["x", 0, 1], ["x", 0, 1, 1, 2],
                    {"side": "x"}, "abc1", Array(ONE["j"])):
            self.bad({"j": row}, {}, 0)
        for time in (None, 0, (0, 0, 1), [0, 1], [0, 0, 1, 2], {}, "001", Array(DONE["j"])):
            self.bad(ONE, {"j": time}, 2)

    def test_strict_integers(self):
        for bad in (-1, MAX+1, 2**200, True, False, 0.0, 1.0, "0", [], {}, None, Integer(0), Integer(1)):
            self.bad({}, {}, bad)
            for index in (1, 2, 3):
                fields = ONE["j"].copy()
                fields[index] = bad
                self.bad({"j": fields}, {}, 0)
            for index in range(3):
                times = DONE["j"].copy()
                times[index] = bad
                self.bad(ONE, {"j": times}, 2)

    def test_identifier_and_distinct_namespaces(self):
        key = "0.-_" + "a"*60
        self.assertEqual(bounds({key: [key, 0, 1, 0]}, {key: [0, 0, 1]}, 2)["floor"], {key: 1})
        for item in ("", "a"*65, "X\n", "A\0", "-x", "_x", ".x", "x y", "a/b", "甲", "K",
                     "Ａ", 1, None, False, (), b"x", Name("j")):
            self.bad({item: ONE["j"]}, {}, 5)
            self.bad({"j": [item, 0, 1, 1]}, {}, 5)
            self.bad(ONE, {item: DONE["j"]}, 5)
        for item in ([], {}):
            self.bad({"j": [item, 0, 1, 1]}, {}, 5)

    def test_no_aliasing_or_mutation(self):
        jobs = {"B": ["p", 1, 1, 0], **ONE}
        times = copy.deepcopy(DONE)
        copy_jobs = copy.deepcopy(jobs)
        before = bounds(jobs, times, 2)
        before["missing"].clear()
        before["floor"].clear()
        before["late_floor"]["p"] = 9
        self.assertEqual(bounds(jobs, times, 2)["missing"], ["B"])
        self.assertEqual(jobs, copy_jobs)
        self.assertEqual(times, DONE)
        self.bad(jobs, times, 1)
        self.assertEqual(jobs, copy_jobs)

    def test_all_partial_receipt_sets(self):
        jobs = {k: ["Y" if i % 2 else "A", i, i+1, 2*i+1] for i, k in enumerate("eACba")}
        full = {k: [i+1, 3*i+1, 4*i+2] for i, k in enumerate(jobs)}
        for word in itertools.product((0, 1), repeat=5):
            sent = {k: full[k] for k, flag in zip(jobs, word) if flag}
            r = bounds(jobs, sent, 20)
            self.assertEqual(r, bounds(dict(reversed(list(jobs.items()))),
                                       dict(reversed(list(sent.items()))), 20))
            self.assertEqual(r["missing"], sorted(set(jobs)-set(sent)))
            for side in ("A", "Y"):
                same = [k for k in jobs if jobs[k][0] == side]
                d = {k: full[k][2]-jobs[k][1] if k in sent else jobs[k][2] for k in same}
                self.assertEqual(r["floor"][side], sum(d.values()))
                self.assertEqual(r["late_floor"][side], sum(d[k] > jobs[k][3] for k in same))

    def test_many_jobs(self):
        jobs = {str(i): ["s", 0, 1, 1] for i in range(20000)}
        result = bounds(jobs, {}, MAX)
        self.assertEqual(result["floor"], {"s": len(jobs)})
        self.assertEqual(len(result["missing"]), len(jobs))

    def test_exhaustive_times(self):
        accepted, rejected = small_grid()
        self.assertEqual(accepted + rejected, 45360)
        self.assertGreater(accepted, 360)


if __name__ == "__main__":
    unittest.main()

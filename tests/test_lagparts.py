"""Public interface tests for lagparts.parts."""

from copy import deepcopy
import unittest

from corework.lagparts import parts


LIMIT = 2**63 - 1


class Number(int):
    pass


class Identifier(str):
    pass


class Records(dict):
    pass


class Entry(list):
    pass


class LagPartsTests(unittest.TestCase):
    def test_empty_and_independent_results(self):
        expected = {"jobs": {}, "total": [0, 0, 0, 0, 0], "worst": 0, "end": None}
        first = parts({})
        self.assertEqual(first, expected)
        first["total"][0] = 77
        first["jobs"]["added"] = []
        self.assertEqual(parts({}), expected)

    def test_account_for_every_column(self):
        data = {"p": [3, 2, 8, 12, 15], "q": [1, 1, 2, 3, 60]}
        self.assertEqual(parts(data), {
            "jobs": {"p": [2, 3, 4, 3, 9], "q": [1, 0, 1, 57, 2]},
            "total": [3, 3, 5, 60, 11], "worst": 9, "end": 12})

    def test_late_message_changes_only_notification(self):
        a = parts({"a": [5, 1, 6, 7, 7]})
        b = parts({"a": [5, 1, 6, 7, LIMIT]})
        self.assertEqual(b["total"], [1, 0, 1, LIMIT-7, 2])
        self.assertEqual((a["worst"], a["end"]), (b["worst"], b["end"]))
        self.assertEqual((b["worst"], b["end"]), (2, 7))

    def test_moving_preparation_to_wait_does_not_shorten_work(self):
        a = parts({"n": [8, 0, 12, 15, 22]})
        b = parts({"n": [8, 4, 12, 15, 22]})
        self.assertEqual(a["total"], [0, 4, 3, 7, 7])
        self.assertEqual(b["total"], [4, 0, 3, 7, 7])
        self.assertEqual(a["end"], b["end"])
        self.assertEqual(a["worst"], b["worst"])

    def test_arbitrary_order_and_ties(self):
        records = {"late": [8, 0, 8, 9, 9], "begin": [0, 0, 0, 3, 12],
                   "twin": [0, 2, 3, 4, 4], "tie": [8, 0, 8, 9, 9]}
        response = parts(records)
        self.assertEqual(response, parts(dict(reversed(records.items()))))
        self.assertEqual(response["total"], [2, 1, 6, 9, 9])
        self.assertEqual(response["worst"], 4)
        self.assertEqual(response["end"], 9)
        self.assertEqual(set(response["jobs"]), set(records))

    def test_max_bound_and_unbounded_sums(self):
        data = {"last": [LIMIT-1, 0, LIMIT-1, LIMIT, LIMIT]}
        for job, record in (("a", [0, LIMIT-1, LIMIT-1, LIMIT, LIMIT]),
                            ("b", [0, 0, LIMIT-1, LIMIT, LIMIT]),
                            ("c", [0, 0, 0, LIMIT, LIMIT]),
                            ("d", [0, 0, 0, 1, LIMIT])):
            data[job] = data[job + "2"] = record
        observed = parts(data)
        self.assertEqual(observed["total"],
                         [2*LIMIT-2, 2*LIMIT-2, 2*LIMIT+7, 2*LIMIT-2, 6*LIMIT+3])
        self.assertEqual(observed["worst"], LIMIT)
        self.assertEqual(observed["end"], LIMIT)

    def test_no_mutation_or_aliases(self):
        data = dict.fromkeys(("x", "y"), [0, 1, 2, 3, 5])
        snapshot = deepcopy(data)
        record = parts(data)
        record["jobs"]["x"][0] = 18
        self.assertEqual(record["jobs"]["y"], [1, 1, 1, 2, 3])
        self.assertEqual(record["total"], [2, 2, 2, 4, 6])
        self.assertEqual(data, snapshot)
        self.assertEqual(parts(data)["jobs"]["x"][0], 1)

    def test_identifier_grammar(self):
        names = ["9", "a", "A", "Y." + "-_"*31, "z9.Y_-", "7"*64]
        self.assertEqual(set(parts(dict.fromkeys(names, [0, 0, 0, 1, 1]))["jobs"]), set(names))
        for name in ["", "-id", ".id", "_x", "t a", "a\n", "a\0", "２", "Z乙",
                     "a/b", "a"*65, Identifier("a"), None, 1, True, ("A",)]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                parts({name: [0, 0, 0, 1, 1]})

    def test_dictionary_required(self):
        for bad in (None, 1, "log", [], (), Records(), Records(x=[0, 0, 0, 1, 1])):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                parts(bad)

    def test_list_length_and_type(self):
        for bad in (None, True, {}, 8, "00011", (), (0, 0, 0, 1, 1), [], [0, 0, 0, 1],
                    [0, 0, 0, 1, 1, 1], Entry([0, 0, 0, 1, 1])):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                parts({"a": bad})

    def test_all_five_fields_strict(self):
        for i in range(5):
            for bad in (True, False, -1, LIMIT+1, 10**100, 0.0, 1.0, None, "", "0", {},
                        [], Number(0), Number(1)):
                row = [0, 0, 0, 1, 1]
                row[i] = bad
                with self.subTest(i=i, bad=bad), self.assertRaises(ValueError):
                    parts({"job": row})

    def test_timing_violations(self):
        for row in ([3, 0, 2, 4, 5], [2, 4, 5, 6, 7], [2, 1, 3, 3, 5],
                    [2, 1, 4, 3, 4], [0, 0, 1, 5, 4], [LIMIT-1, 3, LIMIT-1, LIMIT, LIMIT]):
            with self.subTest(row=row), self.assertRaises(ValueError):
                parts({"a": row})

    def test_one_bad_job_in_long_collection(self):
        data = {str(i): [i, 1, i+3, i+5, i+8] for i in range(12000)}
        self.assertEqual(parts(data)["total"], [12000, 24000, 24000, 36000, 60000])
        data["zz"] = [1, 0, 2, 3, 1]
        before = deepcopy(data)
        with self.assertRaises(ValueError):
            parts(data)
        self.assertEqual(data, before)


if __name__ == "__main__":
    unittest.main()

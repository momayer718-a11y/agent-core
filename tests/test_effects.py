"""The import below is the sole adaptation needed in a package."""

import copy
import json
import unittest

from corework.effects import assess


class EffectsTest(unittest.TestCase):
    def setUp(self):
        self.expected = dict(id="job.4", target="box-A", digest="ab03" * 16, revision=8)
        self.row = dict(self.expected, effect="e2", source="reader1")

    def check(self, rows, state, effects):
        self.assertEqual(assess(self.expected, rows), {"state": state, "effects": effects})

    def test_empty_observation(self):
        self.check([], "unknown", [])

    def test_reread_same_and_different_sources(self):
        self.check([self.row, self.row, dict(self.row, source="other")], "verified", ["e2"])

    def test_late_conflict_after_reopen(self):
        first = [self.row, dict(self.row, source="other")]
        self.check(first, "verified", ["e2"])
        saved = json.dumps([self.expected, first])
        expected, reopened = json.loads(saved)
        reopened.append(dict(self.row, effect="e1"))
        self.assertEqual(assess(expected, reopened), {"state": "conflict", "effects": ["e1", "e2"]})
        self.check(first, "verified", ["e2"])

    def test_mismatches_survive_deduplication_in_both_orders(self):
        for k, v in dict(id="job.5", target="box-B", digest="0" * 64, revision=9).items():
            for source in ("reader1", "other"):
                with self.subTest(field=k, source=source):
                    wrong = dict(self.row, source=source, **{k: v})
                    self.check([wrong], "conflict", ["e2"])
                    self.check([wrong, self.row], "conflict", ["e2"])
                    self.check([self.row, wrong], "conflict", ["e2"])

    def test_all_effects_remain_visible_after_conflict(self):
        rows = [dict(self.row, effect=k) for k in ("e2", "e10", "E", "0", "e10", "e-")]
        rows[-1]["revision"] = 2
        self.check(rows, "conflict", ["0", "E", "e-", "e10", "e2"])
        self.check(rows[::-1], "conflict", ["0", "E", "e-", "e10", "e2"])

    def test_boundaries_and_key_order(self):
        long_id = "9" + "._-" * 21
        for name in ("0", "z", "A", long_id):
            expected = dict(id=name, target=name, digest="f" * 64, revision=2**80)
            row = dict(reversed(list(dict(expected, effect=name, source=name).items())))
            self.assertEqual(assess(expected, [row]), {"state": "verified", "effects": [name]})

    def test_invalid_field_values_in_receipt_and_expectation(self):
        bad_ids = ("", "?", ".x", "_", "-z", "x" * 65, "a\n", "a b", "x/y", "а", "Ｋ", "0\0")
        for key in self.row:
            if key == "digest":
                invalid = ("0" * 63, "0" * 65, "A" * 64, "g" * 64, "a" * 64 + "\n", "０" * 64)
            elif key == "revision":
                invalid = (0, -1, 1.0, "1", False, True)
            else:
                invalid = bad_ids
            for value in (*invalid, None, [], {}, b"a", False):
                with self.subTest(field=key, value=value):
                    wrong = {key: value}
                    self.assertRaises(ValueError, assess, self.expected, [dict(self.row, **wrong)])
                    if key in self.expected:
                        self.assertRaises(ValueError, assess, dict(self.expected, **wrong), [])

    def test_invalid_containers(self):
        for bad in (None, 0, True, "s", (), set(), {}):
            self.assertRaises(ValueError, assess, bad, [])
            self.assertRaises(ValueError, assess, self.expected, bad)
            self.assertRaises(ValueError, assess, self.expected, [bad])
        self.assertRaises(ValueError, assess, self.expected, (self.row,))
        self.assertRaises(ValueError, assess, self.expected, [list(self.row.items())])
        self.assertRaises(ValueError, assess, [], [])

    def test_exact_field_sets(self):
        for record in (self.expected, self.row):
            for key in record:
                wrong = dict(record)
                del wrong[key]
                for bad in (wrong, dict(wrong, other=1), dict(record, extra="x")):
                    if record is self.expected:
                        self.assertRaises(ValueError, assess, bad, [])
                    else:
                        self.assertRaises(ValueError, assess, self.expected, [bad])
        self.assertRaises(ValueError, assess, self.row, [])
        self.assertRaises(ValueError, assess, self.expected, [self.expected])

    def test_format_failure_has_priority_even_after_conflicts(self):
        rows = [self.row, dict(self.row, id="other", effect="e1"), dict(self.row, revision=True)]
        before = copy.deepcopy(rows)
        self.assertRaises(ValueError, assess, self.expected, rows)
        self.assertEqual(rows, before)

    def test_reentrant_and_detached(self):
        rows = [self.row, dict(self.row, source="other")]
        before = copy.deepcopy((self.expected, rows))
        output = assess(self.expected, rows)
        output["effects"].append("different")
        self.assertEqual((self.expected, rows), before)
        self.check(rows, "verified", ["e2"])
        rows.clear()
        self.assertEqual(output["effects"], ["e2", "different"])

    def test_long_snapshot(self):
        snapshots = [dict(self.row, effect=f"op{i:05d}") for i in range(9999, -1, -1)]
        self.check(snapshots * 2, "conflict", [f"op{i:05d}" for i in range(10000)])


if __name__ == "__main__":
    unittest.main()

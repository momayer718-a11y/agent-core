"""Contract tests using only synthetic, untrusted JSON values."""

import copy
import itertools
import json
import string
import unittest

from corework.reconcile import reconcile


def item(key="A", **changes):
    return {
        "id": key, "target": "inbox", "digest": "01abcdef" * 8, "revision": 2,
        **changes,
    }


def observed(key="A", origin="east", **changes):
    return {**item(key, **changes), "origin": origin}


class ReconciliationTests(unittest.TestCase):
    def test_sorted_complete_partition_and_case_sensitive_ids(self):
        ids = ["x.1", "x-1", "A", "9", "a", "x_1"]
        plan = [item(k) for k in ids]
        evidence = [observed("a"), observed("9", target="Inbox"), observed("x.1")]
        answer = reconcile(plan, evidence)
        self.assertEqual(list(answer), ["9", "A", "a", "x-1", "x.1", "x_1"])
        self.assertEqual(answer, {
            "9": "conflict", "A": "unknown", "a": "verified",
            "x-1": "unknown", "x.1": "verified", "x_1": "unknown",
        })
        self.assertEqual(reconcile(plan, []), dict.fromkeys(sorted(ids), "unknown"))

    def test_shared_target_payload_and_origin_do_not_merge_ids(self):
        plan = [item("B"), item("A")]
        a, b = observed(), observed("B")
        self.assertEqual(reconcile(plan, [a]), {"A": "verified", "B": "unknown"})
        self.assertEqual(reconcile(plan, [a, b]), {"A": "verified", "B": "verified"})
        self.assertEqual(reconcile(plan, [a, a, b]), {"A": "conflict", "B": "verified"})

    def test_wrong_destination_digest_or_revision_is_conflict(self):
        for change in ({"target": "other"}, {"digest": "a" * 64}, {"revision": 1},
                       {"revision": 3}, {"target": "other", "revision": 3}):
            with self.subTest(fields=change):
                wrong = observed(**change)
                for rows in ([wrong], [wrong, observed()], [observed(), wrong]):
                    self.assertEqual(reconcile([item()], rows), {"A": "conflict"})

    def test_swapped_destinations_and_crossed_contents(self):
        a = item()
        b = item("B", target="second", digest="b" * 64)
        for field in ("target", "digest"):
            left, right = dict(a, origin="left"), dict(b, origin="right")
            left[field], right[field] = right[field], left[field]
            self.assertEqual(reconcile([a, b], [left, right]), dict.fromkeys("AB", "conflict"))

    def test_same_and_different_origin_duplicates_in_every_order(self):
        for second in (observed(), observed(origin="other"), observed(revision=1)):
            for rows in itertools.permutations([observed(), second, observed("B")]):
                self.assertEqual(reconcile([item(), item("B")], list(rows)),
                                 {"A": "conflict", "B": "verified"})

    def test_replacement_snapshots_and_restart_are_independent(self):
        plan = [item("B"), item()]
        earlier = [observed()]
        complete = earlier + [observed("B"), observed(origin="west")]
        self.assertEqual(reconcile(plan, earlier), {"A": "verified", "B": "unknown"})
        restored = json.loads(json.dumps([plan, complete]))
        self.assertEqual(reconcile(*restored), {"A": "conflict", "B": "verified"})
        self.assertEqual(reconcile(plan, list(reversed(complete))), reconcile(*restored))
        self.assertEqual(reconcile(plan, earlier), {"A": "verified", "B": "unknown"})
        self.assertEqual(reconcile(plan, []), {"A": "unknown", "B": "unknown"})

    def test_late_old_revision_is_not_a_current_receipt(self):
        current = [item(revision=3)]
        self.assertEqual(reconcile(current, []), {"A": "unknown"})
        self.assertEqual(reconcile(current, [observed()]), {"A": "conflict"})
        self.assertEqual(reconcile(current, [observed(), observed(revision=3)]),
                         {"A": "conflict"})

    def test_no_input_mutation_or_shared_result(self):
        same = observed()
        plan, rows = [item("B"), item()], [same, observed("B"), same]
        before = copy.deepcopy((plan, rows))
        first = reconcile(plan, rows)
        first["A"] = "verified"
        self.assertEqual(reconcile(plan, rows), {"A": "conflict", "B": "verified"})
        self.assertEqual((plan, rows), before)
        self.assertIs(rows[0], rows[2])
        broken = rows + [observed("outside")]
        snapshot = copy.deepcopy(broken)
        with self.assertRaises(ValueError):
            reconcile(plan, broken)
        self.assertEqual((plan, broken), (before[0], snapshot))

    def test_unplanned_id_invalidates_the_whole_batch(self):
        for prefix in ([], [observed()], [observed(), observed()], [observed(target="bad")]):
            with self.assertRaises(ValueError):
                reconcile([item()], prefix + [observed("outside")])
        with self.assertRaises(ValueError):
            reconcile([item()], [observed("outside"), observed()])

    def test_matching_strings_do_not_authenticate_an_origin(self):
        self.assertEqual(reconcile([item()], [observed(origin="unattested")]),
                         {"A": "verified"})

    def test_large_reversed_plan(self):
        keys = [f"unit-{k:05}" for k in range(10000)]
        plan = [item(k) for k in reversed(keys)]
        rows = [observed(k) for k in keys[::2]]
        self.assertEqual(list(reconcile(plan, rows).items()),
                         [(k, "verified" if i % 2 == 0 else "unknown")
                          for i, k in enumerate(keys)])


class ValidationTests(unittest.TestCase):
    def test_lists_and_objects_only(self):
        with self.assertRaises(ValueError):
            reconcile([], [])
        for invalid in (None, 1, False, "A", {}, (), (item(),), {1}):
            with self.assertRaises(ValueError):
                reconcile(invalid, [])
            with self.assertRaises(ValueError):
                reconcile([item()], invalid)
        for invalid in (None, 1, True, "A", [1], (item(),), {}):
            with self.assertRaises(ValueError):
                reconcile([invalid], [])
            with self.assertRaises(ValueError):
                reconcile([item()], [invalid])

    def test_fields_are_exact_and_required_on_each_row(self):
        for source in (item(), observed()):
            def attempt(row):
                if "origin" in source:
                    return reconcile([item()], [observed(), observed(), row])
                return reconcile([row], [])
            for key in source:
                missing = source.copy()
                del missing[key]
                with self.assertRaises(ValueError):
                    attempt(missing)
            for extra in ("extra", "seq", "ID", 0):
                with self.assertRaises(ValueError):
                    attempt({**source, extra: "x"})
        with self.assertRaises(ValueError):
            reconcile([observed()], [])

    def test_duplicate_plans_rejected_regardless_of_content(self):
        for other in (item(), item(target="elsewhere"), item(revision=1)):
            with self.assertRaises(ValueError):
                reconcile([item(), other], [])

    def invalid_field(self, key, value):
        if key != "origin":
            with self.assertRaises(ValueError):
                reconcile([{**item(), key: value}], [])
        with self.assertRaises(ValueError):
            reconcile([item()], [observed(), observed(), {**observed(), key: value}])

    def test_ascii_id_grammar_and_length(self):
        for key in ("id", "target", "origin"):
            for value in ("", "x" * 65, "é", "Ａ", "a\u0301", "a\x00", "a\n", "a\r",
                          ".x", "_x", "-x", "a/b", " a", "a ", None, 0, False, [], {}):
                self.invalid_field(key, value)
        for value in ("0", "Z", "x" + ".-_" * 21):
            p = item(value, target=value)
            self.assertEqual(reconcile([p], [{**p, "origin": value}]), {value: "verified"})

    def test_ascii_alphabet_by_position(self):
        first = string.ascii_letters + string.digits
        for n in range(128):
            ch = chr(n)
            for candidate, allowed in ((ch + "x", first), ("x" + ch, first + "_.-")):
                if ch in allowed:
                    self.assertEqual(reconcile([item(candidate)], [observed(candidate)]),
                                     {candidate: "verified"})
                else:
                    self.invalid_field("id", candidate)

    def test_exact_lowercase_hex(self):
        for invalid in ("", "a" * 63, "0" * 65, "a" * 64 + "\n", "g" + "1" * 63,
                        "A" * 64, "٠" * 64, 123, True, None, [], {}):
            self.invalid_field("digest", invalid)
        for value in ("0" * 64, "0123456789abcdef" * 4):
            self.assertEqual(reconcile([item(digest=value)], [observed(digest=value)]),
                             {"A": "verified"})

    def test_positive_integer_revision_not_boolean_or_numeric_string(self):
        for invalid in (True, False, 0, -1, 1.0, 2.0, "1", None, {}, []):
            self.invalid_field("revision", invalid)
        for value in (1, 2**100):
            self.assertEqual(reconcile([item(revision=value)], [observed(revision=value)]),
                             {"A": "verified"})

    def test_validation_does_not_echo_supplied_values(self):
        for bad in (observed("outside"), observed(origin="raw value"),
                    observed(digest="bad-content")):
            with self.assertRaises(ValueError) as error:
                reconcile([item()], [bad])
            for literal in ("outside", "raw value", "bad-content"):
                self.assertNotIn(literal, str(error.exception))


if __name__ == "__main__":
    unittest.main()

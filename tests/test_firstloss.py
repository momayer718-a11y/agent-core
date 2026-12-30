"""Only the import of firstloss needs adjustment in a package."""

import copy
import json
import unittest

from corework.firstloss import score


def record(proposal="A", outcome="A", hold=False):
    return {"proposal": proposal, "outcome": outcome, "hold": hold}


class TestFirstLoss(unittest.TestCase):
    def expect(self, rows, first, correct=0, wrong=0, pending=0, withheld=0,
               saved=0, cost=0, unanswered=0):
        result = score(rows)
        expected = dict(first=first, may_be_clean=not wrong, correct=correct, wrong=wrong,
                        pending=pending, withheld=withheld, saved=saved, cost=cost,
                        unanswered=unanswered)
        self.assertEqual(result, expected)
        for key, value in expected.items():
            self.assertIs(type(result[key]), type(value))
        self.assertTrue(all(type(i) is int for i in result["first"]))

    def test_empty(self):
        self.expect([], [])

    def test_unanswered_never_counts_toward_holds_or_errors(self):
        self.expect([record(None, None, True), record(None, "B", True)], [], unanswered=2)

    def test_possible_clean_includes_every_unresolved_proposal(self):
        self.expect([record(outcome=None), record(None, "B"), record(hold=True),
                     record("Z", None, True)], [1, 4], correct=1, pending=2, withheld=2,
                    cost=1, unanswered=1)

    def test_known_error_caps_first_but_not_other_counts(self):
        self.expect([record(None, None), record(outcome=None), record(), record("a", "A", True),
                     record(outcome=None, hold=True), record("a", "b"), record(hold=True)],
                    [2, 4], correct=2, wrong=2, pending=2, withheld=3, saved=1, cost=1,
                    unanswered=1)

    def test_all_correct_can_still_cost(self):
        self.expect([record(), record(hold=True)], [], correct=2, withheld=1, cost=1)

    def test_holds_do_not_change_the_frozen_table(self):
        plain = [record(outcome=None), record("B", "A"), record(), record(None, None)]
        held = [dict(r, hold=True) for r in plain]
        for k in ("first", "may_be_clean", "correct", "wrong", "pending", "unanswered"):
            self.assertEqual(score(plain)[k], score(held)[k])
        self.expect(held, [1, 2], correct=1, wrong=1, pending=1, withheld=3, saved=1, cost=1,
                    unanswered=1)

    def test_late_answer_can_move_the_first_known_error_back(self):
        rows = [record("A", None, True), record("Z", "z")]
        self.expect(rows, [1, 2], wrong=1, pending=1, withheld=1)
        new = json.loads(json.dumps(rows))
        new[0]["outcome"] = "B"
        self.expect(new, [1], wrong=2, withheld=1, saved=1)
        new[0]["outcome"] = "A"
        self.expect(new, [2], correct=1, wrong=1, withheld=1, cost=1)
        self.assertIsNone(rows[0]["outcome"])

    def test_boundary_ids_and_key_order(self):
        for name in ("Z", "a", "0", "9" + "._-" * 21):
            row = dict(reversed(tuple(record(name, name, True).items())))
            self.expect([row], [], correct=1, withheld=1, cost=1)

    def test_invalid_id_even_if_the_proposal_is_empty(self):
        for value in ("", ".a", "-a", "_a", "a?", "a\n", " a", "a/b", "a" * 65,
                      "Ａ", "ä", "a\0", 0, False, True, 1.0, {}, [], b"x"):
            with self.subTest(value=value):
                self.assertRaises(ValueError, score, [record(value, None)])
                self.assertRaises(ValueError, score, [record(None, value)])

    def test_hold_must_be_boolean(self):
        for value in (0, 1, 1.0, "true", None, {}, []):
            self.assertRaises(ValueError, score, [record(None, None, value)])

    def test_json_containers(self):
        for value in (0, 1.0, "x", True, (), {}, None, set(), (record(),)):
            self.assertRaises(ValueError, score, value)
            self.assertRaises(ValueError, score, [value])
        self.assertRaises(ValueError, score, [list(record().items())])

    def test_exact_fields_and_late_invalid_row(self):
        for key in record():
            partial = record()
            del partial[key]
            for bad in (partial, dict(partial, other=None), dict(record(), other="extra")):
                rows = [record("A", "B", True), record(), bad]
                before = copy.deepcopy(rows)
                self.assertRaises(ValueError, score, rows)
                self.assertEqual(rows, before)

    def test_no_aliasing_or_persistent_state(self):
        rows = [record(outcome=None), record("A", "B")]
        old = copy.deepcopy(rows)
        result = score(rows)
        result["first"].clear()
        result["pending"] = 99
        self.assertEqual(rows, old)
        self.expect(rows, [1, 2], wrong=1, pending=1)

    def test_long_prefix_and_tail(self):
        rows = [record(outcome=None)] * 10000 + [record("x", "y")] + [record(hold=True)] * 20000
        self.expect(rows, list(range(1, 10002)), correct=20000, wrong=1, pending=10000,
                    withheld=20000, cost=20000)


if __name__ == "__main__":
    unittest.main()

from unittest import TestCase

from . import appeal, check_request, study
from .aggregate import admit, order_floor
from .channel import compile_feature, permitted, witness_floor
from .later import TESTS, desk, independent, unseen
from .plan import BITS, archive, fresh


class Source(TestCase):
    def test_expression_scope_types_and_resource_bounds(self):
        self.assertTrue(compile_feature(True)(BITS[0]))
        self.assertFalse(compile_feature(1)(BITS[0]))
        limit = True
        for _ in range(64):
            limit = ("not", limit)
        for bad in (
            limit,
            5,
            -1,
            ["not", 1],
            ("and", None, 1),
            ("file", "x"),
            ("not", "0"),
            1.0,
        ):
            with self.assertRaises(ValueError):
                compile_feature(bad)
        for invalid in (
            ("atleast", 0, 0),
            ("atleast", True, 1),
            ("atleast", 1, None),
            ("execute", "x"),
            ("atleast", 1, ("not", -1)),
        ):
            with self.assertRaises(ValueError):
                admit(invalid)
        wide = ("atleast", 1, 0)
        for _ in range(11):
            wide = ("or", wide, wide)
        with self.assertRaises(ValueError):
            admit(wide)
        self.assertFalse(permitted((4, (("C", 0), ("A", 1))), (None, (False,) * 4)))

    def test_separate_labels_and_order_ceiling(self):
        rows = unseen()
        self.assertEqual(len(rows), 3124)
        self.assertEqual(len(TESTS), 22)
        for law in TESTS:
            self.assertTrue(
                all(
                    desk(t, f, law) == independent(t, f, law) == y
                    for t, f, y in archive()
                )
            )
            self.assertTrue(
                all(desk(t, f, law) == independent(t, f, law) for t, f in rows)
            )
        self.assertEqual(
            order_floor(rows, [independent(t, f, "ordering") for t, f in rows]), 401
        )
        self.assertEqual(witness_floor(), 3)
        fn, size = admit(("and", ("atleast", 1, 0), ("atleast", 1, ("not", 0))))
        self.assertEqual(size, 6)
        self.assertTrue(fn([BITS[0], BITS[-1]]))
        self.assertFalse(fn([BITS[0], BITS[0]]))

    def test_compilation_better_than_any_available_column_in_two_scenarios(self):
        rows = study.run()["runs"]
        for name in ("wave", "prism"):
            for law in ("stamp", "payload", "switch"):
                self.assertEqual(rows[law]["open"][name]["right"], 1730)
                self.assertEqual(rows[law]["revoked"][name]["read_count"], 0)
            self.assertEqual(rows["pair"]["open"][name]["wrong"], 192)
            self.assertEqual(rows["pair"]["open"][name]["forced_errors"], 64)
        self.assertEqual(min(rows["payload"]["bounds"]["fields"]), 176)
        self.assertEqual(min(rows["switch"]["bounds"]["fields"]), 306)
        self.assertEqual(rows["pair"]["bounds"]["pair_states"], 5)

    def test_verified_obstruction_and_separate_grants(self):
        history = archive()
        p, calls = check_request.petition(history, "pair", set(fresh()))
        self.assertEqual(p["change"], (2, 3))
        self.assertEqual(len(p["witness"]), 5)
        self.assertTrue(check_request.confirm(p["witness"], [*history, *calls]))
        self.assertFalse(check_request.confirm(p["witness"], history))
        self.assertFalse(check_request.confirm(p["witness"][:-1], [*history, *calls]))
        self.assertEqual(
            appeal.propose(history, lambda *args: None)["state"], "inconclusive"
        )
        rows = check_request.run()
        self.assertEqual(rows["pair"]["before_simplifying"], "inconclusive")
        self.assertEqual(rows["pair"]["new"]["denied"]["unknown"], 1861)
        self.assertEqual(rows["pair"]["new"]["granted_if_proven"]["right"], 2048)
        self.assertEqual(rows["trio"]["new"]["granted_if_proven"]["wrong"], 182)
        self.assertEqual(rows["both"]["state"], "inconclusive")

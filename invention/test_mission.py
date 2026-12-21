from tempfile import TemporaryDirectory
from unittest import TestCase

from .mission import mission, run, simulate_grant, synthesize
from .signal.aggregate import admit
from .signal.appeal import INPUTS, source_bit
from .signal.plan import fresh


class Mission(TestCase):
    def test_obstruction_and_denial(self):
        rows = run()
        self.assertEqual(rows["ordinary"]["initial"], ("and", 0, ("or", ("not", 1), 2)))
        self.assertEqual(rows["ordinary"]["state"], "sample-pass")
        self.assertEqual(rows["denied"]["state"], "pending")
        self.assertEqual(rows["denied"]["counts"]["unknown"], 1024)
        self.assertEqual(rows["denied"]["requested"], rows["accepted"]["executed"])
        self.assertEqual(rows["accepted"]["witness_size"], 5)
        self.assertEqual(rows["accepted"]["counts"]["right"], 1730)
        self.assertEqual(rows["accepted"]["executed"], rows["transfer"]["executed"])
        self.assertEqual(rows["transfer"]["counts"]["right"], 2048)
        self.assertEqual(rows["falsified"]["state"], "refuted")
        self.assertIsNotNone(rows["falsified"]["counterexample"])
        for result in rows.values():
            self.assertEqual(result["additional_on_reopen"], 0)

    def test_neither_scope_nor_authorization_suffices_alone(self):
        with TemporaryDirectory() as d:
            sample = fresh()[-12:]
            for k, allow, callback in (
                ("absent", True, None),
                ("drift", True, lambda key: "wrong"),
                ("denied", False, simulate_grant),
            ):
                r = mission(d, k, "pair", allow, sample, callback)
                self.assertFalse(r["granted"])
                self.assertEqual(r["state"], "pending")
            with self.assertRaises(ValueError):
                mission(d, "invalid", "pair", "false", sample, simulate_grant)

    def test_executable_expression_equals_its_hypothesis(self):
        for table, change in ((INPUTS[::3], (1, 4)), (INPUTS[1::2], (2, 3))):
            _, expr = synthesize(table, change)
            fn, _ = admit(expr)
            for a in INPUTS:
                for b in INPUTS:
                    self.assertEqual(fn((a, b)), source_bit((a, b), table, change))

import copy
import json
import unittest

from corework.learner import Predictor, fit


class HistoryTest(unittest.TestCase):
    def setUp(self):
        self.traces = [
            {"run": name, "steps": [["a", "x"], ["a", "y"], ["b", "x"], ["a", "x"]]}
            for name in ("first", "second")
        ]

    def test_query_alone_ambiguous(self):
        p = Predictor(fit(self.traces, 0))
        self.assertEqual(p.predict([["a", "x"]], "a")["reason"], "ambiguous")

    def test_reset_not_invented(self):
        p = Predictor(fit(self.traces))
        self.assertEqual(p.predict([], "a", start=True)["output"], "x")
        self.assertIsNone(p.predict([], "a")["output"])

    def test_transfer_is_plain_data(self):
        raw = fit(self.traces)
        other = copy.deepcopy(self.traces)
        self.traces.clear()
        p = Predictor(json.loads(json.dumps(raw)))
        self.assertEqual(p.predict([["a", "x"]], "a")["output"], "y")
        self.assertEqual(p.predict([["b", "x"]], "a")["output"], "x")
        self.assertEqual(p.predict([], "b")["depth"], 0)
        self.assertEqual(p.predict([], "unknown")["reason"], "unseen")
        self.assertEqual(raw, fit(other[::-1]))

    def test_one_run_cannot_cast_multiple_votes(self):
        traces = [{"run": "one", "steps": [["a", "x"]] * 300}]
        out = Predictor(fit(traces)).predict([["a", "x"]], "a")
        self.assertEqual(out["support"], {"x": 1})
        self.assertEqual(out["reason"], "insufficient")
        self.assertIsNone(out["output"])

    def test_conflict_not_overwritten(self):
        data = self.traces + [{"run": "other", "steps": [["a", "x"], ["a", "z"]]}]
        out = Predictor(fit(data)).predict([["a", "x"]], "a", start=True)
        self.assertEqual(out["reason"], "ambiguous")
        self.assertIsNone(out["output"])
        self.assertEqual(out["support"], {"y": 2, "z": 1})

    def test_model_checks(self):
        model = fit(self.traces)
        for bad in (
            dict(model, runs=True),
            dict(model, depth=-1),
            dict(model, rules=[]),
            dict(model, rules=model["rules"] * 2),
            dict(model, schema="unknown"),
            dict(model, rules=[row for row in model["rules"] if row["past"]]),
        ):
            with self.assertRaises(ValueError):
                Predictor(bad)
        for value in (None, [], [self.traces[0]] * 2, [{"run": "a", "steps": [["a", None]]}]):
            with self.assertRaises(ValueError):
                fit(value)
        with self.assertRaises(ValueError):
            Predictor(model).predict([["q", "x"]], "q", start=1)

    def test_future_responses_do_not_enter_context(self):
        one = fit(
            [
                {"run": "one", "steps": [["a", "x"], ["b", "y"]]},
                {"run": "two", "steps": [["a", "x"], ["b", "z"]]},
            ],
            2,
        )
        p = Predictor(one)
        self.assertEqual(p.predict([], "a")["output"], "x")
        self.assertIsNone(p.predict([["a", "x"]], "b")["output"])

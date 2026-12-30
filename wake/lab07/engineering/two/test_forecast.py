"""Development checks, each with at most five nodes."""

import unittest

from forecast import predict, remember
from frontier import locate


class ForecastTests(unittest.TestCase):
    def test_one_change_cannot_hit_both_sides(self):
        graph = {"a": [], "b": [], "c": [], "d": ["a"], "e": ["b"]}
        note = remember(locate(graph, ["c", "e"]))
        self.assertEqual(note, ["a", "b", "d"])
        now = locate(graph, ["c", "b", "a", "e"])
        result = predict(graph, now, note)
        self.assertEqual(result["current"]["certain"], [])
        self.assertEqual(result["fixed"]["certain"], ["a"])
        self.assertEqual(result["fixed"]["bounds"], {"a": [2, 2], "b": [1, 1], "c": [1, 1]})
        self.assertEqual(result["box"]["certain"], [])
        self.assertEqual(result["joint"]["certain"], ["a"])
        self.assertEqual(result["joint"]["bounds"], {"a": [1, 2], "b": [1, 2], "c": [1, 1]})
        self.assertEqual(predict(graph, now), {"current": result["current"]})
        # Two changes hide a new problem at d and remove the old one at e.
        self.assertEqual(locate(graph, ["a", "b", "c", "d"]), now)
        after_a = locate(graph, ["b", "c", "d"])
        after_b = locate(graph, ["a", "c", "d"])
        self.assertEqual([sum(not v for v in row.values()) for row in (after_a, after_b)], [1, 2])

    def test_hidden_under_earlier_source(self):
        graph = {"a": [], "b": [], "c": [], "d": ["a"], "e": ["d"]}
        now = locate(graph, ["a", "b", "c"])
        for previous in (["a"], ["a", "d"]):
            self.assertEqual(predict(graph, now, remember(locate(graph, previous)))["fixed"]["bounds"]["a"],
                             [1, 3])
        old = remember(locate(graph, ["c", "d"]))
        self.assertEqual(predict(graph, now, old)["joint"]["bounds"]["a"], [1, 3])

    def test_inconsistent_notes_and_current_map(self):
        graph = {"a": [], "b": [], "c": [], "d": ["a"]}
        now = locate(graph, ["a", "b", "c"])
        for bad in ([], ["a"], ["b", "c", "d"], ["a", "b", "c"], ["a", "a", "b"], ["x"], [True]):
            with self.assertRaises(ValueError):
                predict(graph, now, bad)
        with self.assertRaises(ValueError):
            predict(graph, locate(graph, ["a"]), ["b", "c"])


if __name__ == "__main__":
    unittest.main()

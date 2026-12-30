"""Tests of the combined pre-request reader, without the book or CLI."""

import copy
import itertools
import unittest

from corework.guard import Guard, horizon, profile


def signals(t=4):
    return [
        {"tick": t, "seen": t, "source": k, "value": v} for k, v in zip("abcd", [4, 3, 6, 0])
    ]


def examples():
    return {
        "samples": [
            {"tick": 2 * t, "query": q, "values": {"a": x, "b": x, "c": y, "d": 0}}
            for t, (q, x, y) in enumerate(
                [(None, 0, 0), ("left", 9, 0), ("right", 9, 8), ("right", 9, 1), ("left", 3, 1)]
            )
        ]
    }


def declared():
    ref = examples()
    for row in ref["samples"]:
        del row["query"]
    return dict(
        **ref,
        targets=["x", "y", "z"],
        groups={"pair": ["a", "b"], "single": ["c"]},
        ways={
            "pair": [],
            "single": [],
            "x": [["pair"], ["single"]],
            "y": [["pair", "single"]],
            "z": [["x"], ["y"]],
        },
    )


def states(frame):
    return {r["query"]: r["state"] for r in frame["rows"]}


class Combined(unittest.TestCase):
    def test_self_grouping(self):
        orig = examples()
        g = Guard(orig)
        self.assertEqual(g.info["groups"], {"left": ["a", "b"], "right": ["c"]})
        self.assertEqual(g.info["unassigned"], ["d"])
        self.assertEqual(g.info["max_gap"], 2)
        del orig["samples"][0]
        g.info["groups"].clear()
        f = g.scan(signals(), 5)
        self.assertEqual(states(f), {"left": "hold", "right": "pass"})
        self.assertEqual(f["details"]["left"]["violations"], [["a", "b"]])
        self.assertFalse(f["execution_authorized"])
        self.assertTrue(f["advisory"])
        f["rows"][0]["signals"].clear()
        self.assertEqual(g.scan(signals(), 5)["rows"][0]["signals"], ["a", "b"])

    def test_input_validation(self):
        wrong = [None, False, {}, {"samples": []}]
        for index, name, value in [
            (0, "query", "a"),
            (1, "query", False),
            (3, "query", "third"),
            (1, "tick", 0),
            (2, "tick", True),
            (3, "tick", 2**63),
            (4, "values", {}),
            (1, "values", {"z": 1}),
            (0, "action", "try"),
        ]:
            o = examples()
            o["samples"][index][name] = value
            wrong.append(o)
        for v in [1.5, True, None, 2**63]:
            o = examples()
            o["samples"][1]["values"]["a"] = v
            wrong.append(o)
        for key, v in [
            ("targets", ["na"]),
            ("ways", {}),
            ("groups", {}),
            ("targets", ["x", "x"]),
            ("groups", {"pair": ["a"], "single": ["e"]}),
        ]:
            o = declared()
            o[key] = v
            wrong.append(o)
        for o in wrong:
            with self.assertRaises(ValueError):
                profile(o)

    def test_no_explanation_means_unknown(self):
        r = examples()
        for row in r["samples"]:
            row["values"]["a"] = 0
            row["values"]["b"] = 0
        guard = Guard(r)
        f = guard.scan(signals(), 5, extra=["new"])
        self.assertEqual(states(f), {"left": "unknown", "right": "pass", "new": "unknown"})
        self.assertEqual(f["details"]["left"]["kind"], "unassigned")
        self.assertEqual(states(guard.scan(signals(), 5, stopped=["right"]))["right"], "hold")

    def test_arrival_and_expiry(self):
        g = Guard(examples())
        original = signals()
        expected = g.scan(original, 5)
        for stream in itertools.permutations(original + [dict(original[1], seen=5, value=4)]):
            self.assertEqual(g.scan(list(stream), 5), expected)
        with self.assertRaises(ValueError):
            g.scan(original + [dict(original[1], seen=5, value=4)], 6)
        self.assertEqual(states(g.scan(original, 6)), states(expected))
        self.assertEqual(states(g.scan(original, 7)), {"left": "unknown", "right": "unknown"})
        self.assertEqual(states(g.scan(original[:-2], 5)), {"left": "hold", "right": "unknown"})
        self.assertEqual(states(g.scan([], 0)), {"left": "unknown", "right": "unknown"})
        mixed = g.scan([*original, dict(original[0], tick=5, seen=5)], 6)
        self.assertEqual(mixed["details"]["left"]["kind"], "mixed")
        for bad in [
            {"value": False},
            {"source": "foreign"},
            {"tick": -1},
            {"seen": 2**63},
            {"value": 2**63},
        ]:
            with self.assertRaises(ValueError):
                g.scan([dict(original[0], **bad)], 5)

    def test_alternative_support_and_unknown(self):
        plan = declared()
        copy_before = copy.deepcopy(plan)
        g = Guard(plan)
        f = g.scan(signals(), 5)
        self.assertEqual(states(f), {"x": "pass", "y": "hold", "z": "pass"})
        self.assertEqual(f["causes"], {"y": ["pair"]})
        missing = g.scan(signals()[:2], 5)
        self.assertEqual(states(missing), {"x": "unknown", "y": "hold", "z": "unknown"})
        both = g.scan(signals() + [{"source": "c", "value": 9, "tick": 5, "seen": 5}], 6)
        self.assertEqual(states(both), dict.fromkeys("xyz", "hold"))
        self.assertEqual(both["causes"]["z"], ["pair", "single"])
        self.assertEqual(copy_before, plan)

    def test_current_and_future_distinctions_are_separate(self):
        model = {"a": {"go": ["ok", "b"]}, "b": {"go": ["ok", "c"]}, "c": {"go": ["out", "c"]}}
        f = horizon({"model": model, "starts": ["a", "b"], "history": []})
        self.assertEqual(f["word"], ["go", "go"])
        self.assertEqual(f["agreed_steps"], 1)
        self.assertFalse(f["execution_authorized"])
        self.assertFalse(f["all_future_agree"])
        self.assertTrue(
            horizon({"model": model, "starts": ["c"], "history": []})["all_future_agree"]
        )
        bad = horizon({"model": model, "starts": ["a"], "history": [["go", "out"]]})
        self.assertFalse(bad["compatible"])
        self.assertFalse(bad["all_future_agree"])
        for case in [None, {"model": {}, "starts": ["a"], "history": []}]:
            with self.assertRaises(ValueError):
                horizon(case)

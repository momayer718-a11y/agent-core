"""Permitted information, true reset boundaries, missing cells and conditional advice."""

import copy
import itertools
import json
from random import Random
import unittest

from corework.forecast import compile_table, forecast, monitor
from corework.learner import fit
from corework.selection import select

SMALL = [
    {"run": "r1", "steps": [["a", "y"], ["b", "y"]]},
    {"run": "r2", "steps": [["a", "y"], ["a", "y"], ["b", "y"], ["b", "y"]]},
    {
        "run": "r3",
        "steps": [["a", "y"], ["a", "y"], ["b", "y"], ["a", "y"], ["b", "y"], ["b", "y"]],
    },
]


def bins():
    return {
        "model": {
            "b0": {"a": ["y", "b1"], "b": ["x", "b0"]},
            "b1": {"a": ["y", "b2"], "b": ["y", "b0"]},
            "b2": {"a": ["x", "b2"], "b": ["y", "b1"]},
            "c0": {"a": ["y", "c1"], "b": ["x", "c0"]},
            "c1": {"a": ["y", "c2"], "b": ["y", "c0"]},
            "c2": {"a": ["y", "c3"], "b": ["y", "c1"]},
            "c3": {"a": ["x", "c3"], "b": ["y", "c2"]},
        },
        "starts": ["b0", "c0"],
    }


def run(word, device):
    out = []
    for i, q in enumerate(word):
        three = word[i - 3] if i >= 3 else 0
        two = word[i - 2] if i >= 2 else 0
        prev = int(out[-1][1]) if out else 0
        delta = {"tap": three, "dial": prev, "joint": two + prev}[device]
        out.append([str(q), str((q + delta) % 3)])
    return out


class Advice(unittest.TestCase):
    def test_same_history_true_alternatives(self):
        reader = compile_table(fit(SMALL))
        case = {"history": [["a", "y"], ["a", "y"]], "query": "a"}
        combined = forecast(reader, case, bins())
        self.assertEqual(combined["observed"]["output"], "y")
        self.assertEqual(
            combined["compatible"], {"outputs": ["x", "y"], "states": ["b2", "c2"]}
        )
        self.assertEqual(combined["reason"], "multiple_outputs")
        self.assertIsNone(combined["output"])
        self.assertFalse(combined["execution_authorized"])
        self.assertTrue(combined["advisory"])
        for initial, output, reason in [
            ("c0", "y", "conditional_agreement"),
            ("b0", None, "model_disagreement"),
        ]:
            answer = forecast(reader, case, {**bins(), "starts": [initial]})
            self.assertEqual((answer["output"], answer["reason"]), (output, reason))
        case["history"] = [["b", "y"]]
        self.assertEqual(forecast(reader, case, bins())["reason"], "incompatible_model")

    def test_model_alone_never_fills_missing_training_response(self):
        data = [{"run": "R" + str(i), "steps": [["a", "y"]]} for i in range(3)]
        for table in [fit(data), select(data, 2, ["a", "x"])]:
            result = forecast(compile_table(table), {"query": "b", "history": []}, bins())
            self.assertEqual(result["compatible"]["outputs"], ["x"])
            self.assertIsNone(result["output"])
            self.assertEqual(result["reason"], "unseen")

    def test_keep_missing_steps_and_do_not_bridge_them(self):
        episodes = [
            {"run": str(i), "steps": [["a", "x"], ["b", "x"], ["b", "y"], ["a", "y"]]}
            for i in range(2)
        ]
        p = compile_table(fit(episodes))
        for missing in [[None, None], ["a", None], [None, "y"]]:
            r = forecast(p, {"history": [["a", "x"], missing], "query": "b", "start": True})
            self.assertIsNone(r["output"])
            self.assertEqual(r["observed"]["prefix_discarded"], 2)
        r = forecast(p, {"history": [[None, None], ["a", "x"]], "query": "b"})
        self.assertEqual(r["output"], "x")

    def test_unknown_inputs_rejected_even_before_gap(self):
        for table in [fit(SMALL), select(SMALL, 2, ["a", "x"])]:
            reader = compile_table(table)
            for case in [
                None,
                {},
                {"query": "a", "history": [], "action": "submit"},
                {"query": "a", "history": [], "start": 1},
                {"query": "a", "history": [["a", 1], [None, None]]},
                {"query": "a", "history": [["x"], ["a", "x"]]},
            ]:
                with self.subTest(case=case), self.assertRaises(ValueError):
                    forecast(reader, case)

    def test_hold_when_the_selected_cell_is_missing(self):
        rng = Random(9017)
        episodes = [
            {"run": str(i), "steps": run([rng.randrange(3) for _ in range(8)], "tap")}
            for i in range(64)
        ]
        reader = compile_table(select(episodes, 48, ["0", "0"]))
        case = {"query": "2", "history": [["1", None], [None, None], [None, None]]}
        self.assertEqual(forecast(reader, case)["output"], "0")
        case["history"] = []
        self.assertEqual(forecast(reader, case)["reason"], "missing_cell")
        self.assertEqual(forecast(reader, {**case, "start": True})["output"], "2")
        case["history"] = [[None, None]] * 3
        self.assertEqual(forecast(reader, {**case, "start": True})["reason"], "missing_cell")

    def test_selection_replays_all_three_devices_and_switch(self):
        rng = Random(9017)
        words = [[rng.randrange(3) for _ in range(8)] for _ in range(64)]
        balanced = [
            w
            for w in itertools.product(range(3), repeat=9)
            if w.count(0) == w.count(1) == w.count(2)
        ]
        self.assertEqual(len(balanced), 1680)
        for d, mask in [("tap", 4), ("dial", 8), ("joint", 10)]:
            early = [{"run": str(i), "steps": run(w, d)} for i, w in enumerate(words)]
            before = copy.deepcopy(early)
            table = select(early, 48, ["0", "0"])
            self.assertEqual(early, before)
            self.assertEqual(table["mask"], mask)
            self.assertEqual(table["validation"], {"right": 128, "wrong": 0, "held": 0})
            reader = compile_table(json.loads(json.dumps(table)))
            switched = 0
            for word in balanced:
                pairs = run(word, d)
                case = {"history": pairs[:-1], "query": pairs[-1][0]}
                v = forecast(reader, case)["output"]
                self.assertEqual(v, pairs[-1][1])
                if d == "tap":
                    switched += v != str((word[-1] + int(pairs[-2][1])) % 3)
            if d == "tap":
                self.assertEqual(switched, 1120)

    def test_first_disagreement_counts_and_cannot_be_cured_by_future_agreement(self):
        later = [{"run": "changed", "steps": [["a", "x"], ["a", "x"], ["b", "y"], ["a", "y"]]}]
        for table in (fit(SMALL), select(SMALL, 1, ["a", "x"])):
            reader = compile_table(table)
            audit = monitor(reader, later)
            self.assertEqual(audit["frozen"], {"right": 2, "wrong": 2, "held": 0})
            self.assertEqual(audit["stop_on_conflict"], {"right": 1, "wrong": 1, "held": 2})
            self.assertEqual(audit["stopped"]["a"]["position"], 1)
            case = {"history": [], "query": "a"}
            self.assertEqual(
                forecast(reader, case, after=later)["reason"], "past_contradiction"
            )
            self.assertEqual(
                forecast(reader, {**case, "query": "b"}, after=later)["output"], "y"
            )
            self.assertEqual(forecast(reader, case)["output"], "y")
            for invalid in [[], later * 2, [{"run": "bad", "steps": [[None, None]]}]]:
                with self.assertRaises(ValueError):
                    monitor(reader, invalid)

    def test_independent_replay_of_unannounced_sparse_changes(self):
        # Device identifiers are the requests. Only early observations build the table.
        sums = {policy: [0, 0, 0] for policy in ("frozen", "stop_on_conflict")}
        for seed in range(32):
            rng = Random(seed)
            initial = [(rng.randrange(8), rng.randrange(8)) for _ in range(192)]
            early = [
                {"run": str(i), "steps": [[str(k), str(k % 2)]]}
                for i, (k, _) in enumerate(initial)
            ]
            reader = compile_table(fit(early, depth=0))
            history = []
            for _ in range(4):
                seq = list(itertools.product(range(8), repeat=2))
                rng.shuffle(seq)
                history.extend(
                    [[str(k), str((k % 2 + int(k in (1, 6) and h < 2)) % 2)] for k, h in seq]
                )
            audit = monitor(reader, [{"run": "new", "steps": history}])
            self.assertEqual(list(audit["stopped"]), ["1", "6"])
            for policy, counts in sums.items():
                for j, key in enumerate(("right", "wrong", "held")):
                    counts[j] += audit[policy][key]
        self.assertEqual(sums, {"frozen": [7680, 512, 0], "stop_on_conflict": [6271, 64, 1857]})

    def test_protect_selection_fields_and_partition(self):
        for split in (-1, 0, False, 3, 4, None):
            with self.assertRaises(ValueError):
                select(SMALL, split, ["a", "x"])
        with self.assertRaises(ValueError):
            select([SMALL[0]] * 2, 1, ["a", "x"])
        model = select(SMALL, 1, ["a", "x"])
        for override in [
            None,
            {},
            {"mask": 64},
            {"mask": True},
            {"validation": None},
            {"pad": []},
            {"positions": 999},
            {"split": 3},
            {"rules": []},
            {"rules": model["rules"] * 2},
            {"schema": "run_code"},
            {"rules": [{"key": False, "support": {}}]},
        ]:
            bad = {**model, **override} if override else override
            with self.assertRaises(ValueError):
                compile_table(bad)


if __name__ == "__main__":
    unittest.main()

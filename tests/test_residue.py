"""Contract tests for residue.predict."""

from copy import deepcopy
import json
import unittest

from corework.residue import predict


def device():
    return {
        "a": {"load": ["ok", "b"], "take": ["empty", "a"]},
        "b": {"load": ["ok", "c"], "take": ["sent", "a"]},
        "c": {"load": ["full", "c"], "take": ["sent", "b"]},
    }


class ReplayTests(unittest.TestCase):
    def test_no_history_and_nonmutating_query(self):
        self.assertEqual(predict(device(), ["c", "b"], [], "take"),
                         {"states": ["b", "c"], "outputs": ["sent"]})
        self.assertEqual(predict(device(), ["b", "c"], [], "load"),
                         {"states": ["b", "c"], "outputs": ["full", "ok"]})

    def test_missing_reply_uses_known_request(self):
        self.assertEqual(predict(device(), ["a"], [["load", None]], "take"),
                         {"states": ["b"], "outputs": ["sent"]})

    def test_missing_request_uses_observed_reply(self):
        self.assertEqual(predict(device(), ["b", "c"], [[None, "sent"]], "take"),
                         {"states": ["a", "b"], "outputs": ["empty", "sent"]})

    def test_whole_missing_tick_still_advances(self):
        self.assertEqual(predict(device(), ["b"], [[None, None]], "load"),
                         {"states": ["a", "c"], "outputs": ["full", "ok"]})

    def test_missing_request_may_have_equal_outputs(self):
        model = {"b": {"x": ["ok", "a"], "y": ["ok", "b"]},
                 "a": {"y": ["no", "a"], "x": ["ok", "a"]}}
        self.assertEqual(predict(model, ["b"], [[None, "ok"]], "y"),
                         {"states": ["a", "b"], "outputs": ["no", "ok"]})

    def test_same_observation_twice_is_two_ticks(self):
        step = ["load", "ok"]
        self.assertEqual(predict(device(), ["a"], [step, step], "load"),
                         {"states": ["c"], "outputs": ["full"]})

    def test_branches_can_merge(self):
        self.assertEqual(predict(device(), ["a", "b"], [["take", None]], "take"),
                         {"states": ["a"], "outputs": ["empty"]})

    def test_late_evidence_replaces_the_blank_in_the_projection(self):
        incomplete = [[None, None], ["take", "sent"]]
        model = device()
        self.assertEqual(predict(model, ["a"], incomplete, "load"),
                         {"states": ["a"], "outputs": ["ok"]})
        evidence = [["load", "ok"], ["take", "sent"]]
        self.assertEqual(predict(model, ["a"], evidence, "take"),
                         {"states": ["a"], "outputs": ["empty"]})
        self.assertEqual(predict(model, ["a"], [["take", "empty"], evidence[1]], "take"),
                         {"states": [], "outputs": []})
        self.assertEqual(predict(model, ["c"], [], "load")["outputs"], ["full"])

    def test_reconstruction_from_a_fresh_snapshot(self):
        original = [device(), ["b"], [[None, None], [None, None]], "take"]
        result = predict(*original)
        self.assertEqual(result, {"states": ["a", "b", "c"], "outputs": ["empty", "sent"]})
        restored = json.loads(json.dumps(original))
        restored[2][0] = ["load", "ok"]
        self.assertEqual(predict(*restored), {"states": ["b", "c"], "outputs": ["sent"]})
        self.assertEqual(predict(*restored), predict(*restored))
        result["states"].clear()
        self.assertEqual(predict(*original)["states"], ["a", "b", "c"])

    def test_unknown_valid_reply_is_inconsistent_not_invalid(self):
        for seen in ["sent", "never_seen"]:
            self.assertEqual(predict(device(), ["a"], [["load", seen], [None, None]], "take"),
                             {"states": [], "outputs": []})

    def test_no_input_changes(self):
        args = [device(), ["b", "a"], [[None, None], [None, "sent"]], "take"]
        before = deepcopy(args)
        answer = predict(*args)
        answer["states"].append("d")
        answer["outputs"].clear()
        self.assertEqual(args, before)
        self.assertEqual(predict(*args), {"states": ["a", "b"], "outputs": ["empty", "sent"]})

    def test_ascii_identity_and_lexical_order(self):
        ids = ["v2", "v10", "V", "2", "A._-", "z" * 64]
        table = {x: {"Q": [x, x]} for x in ids}
        self.assertEqual(predict(table, ids, [[None, None]], "Q"),
                         {"states": sorted(ids), "outputs": sorted(ids)})

    def test_long_history_does_not_enumerate_paths(self):
        model = {"a": {"x": ["r", "a"], "y": ["r", "b"]},
                 "b": {"x": ["r", "a"], "y": ["r", "b"]}}
        self.assertEqual(predict(model, ["a"], [[None, "r"]] * 50000, "x"),
                         {"states": ["a", "b"], "outputs": ["r"]})


class RejectionTests(unittest.TestCase):
    def test_bad_top_level_and_rows(self):
        for table in [None, [], {}, True, "a", {"a": None}, {"a": []}, {"a": {}},
                      {"a": {"x": ["o", "a"]}, "b": {"x": ["o", "b"], "z": ["o", "a"]}},
                      {"a": {"x": ["o", "a"]}, "b": {"y": ["o", "b"]}}]:
            with self.subTest(table=table), self.assertRaises(ValueError):
                predict(table, ["a"], [], "x")

    def test_unreachable_bad_edge_is_rejected(self):
        for invalid in (None, {"x": "a"}, "ok", ("ok", "a"), [], ["ok"],
                        ["ok", "a", "c"], ["ok", "absent"], ["ok", None], [None, "b"]):
            table = device()
            table["c"]["take"] = invalid
            with self.subTest(edge=invalid), self.assertRaises(ValueError):
                predict(table, ["a"], [], "load")

    def test_starts(self):
        for starts in (None, [], {}, "a", ("a",), ["a", "a"], ["d"], ["a", []], [True]):
            with self.subTest(starts=starts), self.assertRaises(ValueError):
                predict(device(), starts, [], "load")

    def test_unknown_requests_and_missing_query(self):
        for query in ("Load", "other", None, "", False, 1, [], {}):
            with self.assertRaises(ValueError):
                predict(device(), ["a"], [], query)
        with self.assertRaises(ValueError):
            predict(device(), ["a"], [["other", None]], "load")

    def test_history_shape_and_tail_after_inconsistency(self):
        for history in (None, False, {}, "x", (), [[None]], [None], ["ab"],
                        [("load", "ok")], [["load", None, None]], [["load", True]],
                        [["take", "impossible"], ["bad", None]],
                        [["take", "impossible"], [None, []]]):
            before = deepcopy(history)
            with self.subTest(history=history), self.assertRaises(ValueError):
                predict(device(), ["a"], history, "load")
            self.assertEqual(history, before)

    def test_bad_ids_in_all_positions(self):
        for bad in ("", " a", ".a", "_a", "-1", "x\n", "x\0", "r*", "中文", "a" * 65,
                    "１２", "K", "ſ", 0, True, 1.5):
            samples = [
                ({bad: {"x": ["r", bad]}}, [bad], [], "x"),
                ({"a": {bad: ["r", "a"]}}, ["a"], [], bad),
                ({"a": {"x": [bad, "a"]}}, ["a"], [], "x"),
                (device(), ["a"], [[None, bad]], "load"),
                (device(), ["a"], [[bad, None]], "load"),
            ]
            for args in samples:
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    predict(*args)


if __name__ == "__main__":
    unittest.main()

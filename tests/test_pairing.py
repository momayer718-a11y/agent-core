from contextlib import redirect_stdout, redirect_stderr
from copy import deepcopy
from itertools import product
import io
import json
from pathlib import Path
import tempfile
import unittest

from corework.balance import balance
from corework.cli import main
from corework.pairing import pair_balance, describe_pair, rejoin_balance


def sample():
    d = {"required": ["order", "reset"]}
    for arm in ("base", "trial"):
        points = {"order": {"p": [0, 1], "q": [0, 1]}, "reset": {"p": [3, 0], "q": [3, 0]}}
        slots = [[0, 3, 4], [0, 4, 5]] if arm == "base" else [[0, 0, 1], [1, 1, 2]]
        d[arm] = dict(
            capacity=1,
            jobs=dict(p=["A", 0, 1, 4], q=["B", 0, 1, 4]),
            ready=dict(p=0, q=0),
            conditions=points,
            events=[
                dict(arm=arm, id=k, times=t, seen=t[-1])
                for k, t in zip("pq", slots, strict=True)
            ],
        )
    return d


class PairTests(unittest.TestCase):
    def setUp(self):
        self.data = sample()
        self.a = self.data["base"]
        self.b = self.data["trial"]
        self.column = self.b["conditions"]["order"]

    def test_matches_normal_comparison(self):
        before = deepcopy(self.data)
        r = pair_balance(self.data, 6, focus="p")
        case = {k: self.a[k] for k in ("jobs", "capacity", "ready")}
        case["events"] = self.b["events"] + self.a["events"]
        self.assertEqual(r["view"], balance(case, 6, focus="p"))
        self.assertTrue(r["view"]["verdict"]["clean_joint"])
        self.assertFalse(r["execution_authorized"])
        self.assertEqual(self.data, before)
        self.assertEqual(
            (r["pairing"], r["compared"], r["different"], r["unknown"]), ("matched", 4, 0, 0)
        )

    def test_equal_readings_can_arrive_at_different_times(self):
        self.column["p"] = [0, 6]
        early = pair_balance(self.data, 6)
        self.assertEqual(early["pairing"], "unknown")
        self.assertIsNone(early["view"])
        self.assertEqual(early["first_unknown"], dict(factor="order", job="p", arms=["trial"]))
        self.assertEqual(pair_balance(self.data, 7)["pairing"], "matched")

    def test_missing_source_and_explicit_null_both_block(self):
        self.a["conditions"].pop("order")
        self.column["p"] = None
        self.column.pop("q")
        r = pair_balance(self.data, 6)
        self.assertEqual((r["unknown"], r["compared"]), (2, 2))
        self.assertEqual(r["first_unknown"]["arms"], ["base", "trial"])
        self.assertIsNone(r["view"])

    def test_late_difference_does_not_change_earlier_evidence(self):
        self.column["q"] = [0, 6]
        early = pair_balance(self.data, 6)
        self.column["q"] = [1, 7]
        self.assertEqual(early, pair_balance(self.data, 6))
        self.column.pop("q")
        self.assertEqual(early, pair_balance(self.data, 6))
        self.column["q"] = [1, 6]
        late = pair_balance(self.data, 7)
        self.assertEqual(late["pairing"], "different")
        self.assertIsNone(late["view"])
        self.assertEqual(
            late["first_difference"], dict(job="q", factor="order", base=0, trial=1)
        )
        self.assertIn("q / order", describe_pair(late))

    def test_factors_bind_evidence_not_scores(self):
        r = pair_balance(self.data, 6)
        for arm in (self.a, self.b):
            arm["conditions"]["order"]["q"] = [1, 1]
        s = pair_balance(self.data, 6)
        self.assertNotEqual(r["evidence"], s["evidence"])
        self.assertEqual(r["view"], s["view"])
        self.data["required"].reverse()
        self.assertEqual(s, pair_balance(self.data, 6))

    def test_exhaust_all_small_visibility_and_conflict_patterns(self):
        for four in product((None, [0, 1], [1, 1], [1, 6]), repeat=4):
            for case, items in ((self.a, four[:2]), (self.b, four[2:])):
                case["conditions"]["order"] = dict(zip("pq", items, strict=True))
            visible = [v[0] if v and v[1] < 6 else None for v in four]
            count = sum(
                None not in pair and pair[0] != pair[1]
                for pair in zip(visible[:2], visible[2:], strict=True)
            )
            unknown = sum(None in pair for pair in zip(visible[:2], visible[2:], strict=True))
            r = pair_balance(self.data, 6)
            self.assertEqual(r["different"], count)
            self.assertEqual(r["unknown"], unknown)
            self.assertEqual(r["view"] is None, bool(count or unknown))
            self.assertEqual(
                r["pairing"], "different" if count else "unknown" if unknown else "matched"
            )

    def test_manifest_mismatch(self):
        self.b["ready"]["q"] = 1
        self.b["jobs"]["q"][-1] = 3
        self.b["capacity"] = 2
        r = pair_balance(self.data, 6)
        self.assertEqual(r["manifest_differences"], ["capacity", "jobs", "ready"])
        self.assertEqual(r["pairing"], "different")
        self.assertIsNone(r["view"])

    def test_do_not_match_only_intersection(self):
        for item in (self.b["ready"], self.b["jobs"], *self.b["conditions"].values()):
            item["r"] = item.pop("q")
        self.b["events"][1]["id"] = "r"
        r = pair_balance(self.data, 6)
        self.assertEqual(r["common_jobs"], 1)
        self.assertEqual(r["pairing"], "different")
        self.assertIsNone(r["view"])

    def test_cannot_waive_missing_receipts(self):
        self.b["events"][-1]["seen"] = 6
        r = pair_balance(self.data, 6)
        self.assertEqual(r["pairing"], "matched")
        self.assertEqual(r["view"]["state"], "incomplete")
        self.assertIsNone(r["view"]["verdict"])

    def test_matched_over_capacity(self):
        self.b["events"][1]["times"] = [0, 0, 1]
        r = pair_balance(self.data, 6)
        self.assertEqual(r["view"]["state"], "over_capacity")
        self.assertIsNone(r["view"]["verdict"])

    def test_bad_conditions(self):
        for bad in (
            [],
            1,
            0,
            {},
            [0],
            [-1, 2],
            [True, 4],
            [0, False],
            [2**63, 0],
            [1, 2**63 - 1],
            [0, 0, 1],
        ):
            self.column["p"] = bad
            with self.subTest(value=bad), self.assertRaises(ValueError):
                pair_balance(self.data, 0)
        self.column["p"] = [2**63 - 1, 2**63 - 2]
        self.assertEqual(pair_balance(self.data, 2**63 - 1)["pairing"], "different")

    def test_invalid_coverage(self):
        for keys in (
            [],
            None,
            True,
            ["order", "order"],
            ["order", "!"],
            ["order"],
            ["reset"] + [str(k) for k in range(16)],
        ):
            with self.subTest(names=keys), self.assertRaises(ValueError):
                pair_balance({**self.data, "required": keys}, 6)
        self.column["extra"] = None
        with self.assertRaises(ValueError):
            pair_balance(self.data, 6)

    def test_invalid_receipt_or_ownership(self):
        self.column["q"] = None
        for edit in (dict(arm="base"), dict(id="absent"), dict(times=[1, 1, 3])):
            d = deepcopy(self.data)
            d["trial"]["events"][1].update(edit)
            with self.assertRaises(ValueError):
                pair_balance(d, 0)

    def test_invalid_args_and_unexpected_fields(self):
        for before in (-1, False, 2**63):
            with self.assertRaises(ValueError):
                pair_balance(self.data, before)
        with self.assertRaises(ValueError):
            pair_balance(self.data, 6, focus="absent")
        with self.assertRaises(ValueError):
            pair_balance({**self.data, "scores": {}}, 6)
        self.a.pop("ready")
        with self.assertRaises(ValueError):
            pair_balance(self.data, 6)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            inp = Path(tmp) / "data.json"
            for value, expected in (
                ([0, 0], "matched"),
                (None, "unknown"),
                ([1, 1], "different"),
            ):
                self.column["p"] = value
                inp.write_text(json.dumps(self.data))
                with redirect_stdout(io.StringIO()) as out:
                    rc = main(["pair-balance", str(inp), "--before", "6", "--focus", "q"])
                self.assertEqual(rc, 0)
                data = json.loads(out.getvalue())
                self.assertEqual(data["pairing"], expected)
                with redirect_stdout(io.StringIO()) as text:
                    self.assertEqual(
                        main(["pair-balance", str(inp), "--before", "6", "--text"]), 0
                    )
                self.assertIn("只核对双方声明", text.getvalue())
                if expected != "matched":
                    self.assertNotIn("合计节省", text.getvalue())
            inp.write_text('{"required":[],"required":["a"]}')
            with redirect_stderr(io.StringIO()), redirect_stdout(io.StringIO()) as out:
                self.assertEqual(main(["pair-balance", str(inp), "--before", "6"]), 2)
                self.assertFalse(out.getvalue())
            self.assertEqual(list(Path(tmp).iterdir()), [inp])


class RejoinTests(unittest.TestCase):
    def setUp(self):
        x = sample()
        self.batch = {"base": [x["base"]], "trial": [x["trial"]], "required": x["required"]}

    def two(self):
        for name in ("base", "trial"):
            self.batch[name].append(deepcopy(self.batch[name][0]))

    def test_scrambled_inputs(self):
        self.two()
        self.batch["base"][1]["conditions"]["order"]["q"] = [1, 1]
        self.batch["trial"][0]["conditions"]["order"]["q"] = [1, 2]
        result = rejoin_balance(self.batch, 6)
        self.assertEqual(result["summary"]["unique"], 2)
        self.assertEqual(result["summary"]["net"], 12)
        self.assertEqual(
            {(g["base"][0], g["trial"][0]) for g in result["groups"]}, {(0, 1), (1, 0)}
        )
        self.assertFalse(result["execution_authorized"])

    def test_same_receipts_no_unique_origins(self):
        self.two()
        self.batch["trial"][1]["events"].pop()
        result = rejoin_balance(self.batch, 6)
        self.assertEqual(result["summary"]["equivalent"], 2)
        self.assertEqual(result["summary"]["complete"], 1)
        self.assertEqual(result["summary"]["incomplete"], 1)
        self.assertEqual(result["summary"]["joint"], 1)
        self.assertIsNone(result["groups"][0]["results"][1]["verdict"])

    def test_different_base_receipts_force_abstention(self):
        self.two()
        self.batch["base"][1]["events"][0]["seen"] = 5
        result = rejoin_balance(self.batch, 6)
        self.assertEqual(result["summary"]["unresolved_trial"], 2)
        self.assertEqual(result["groups"][0]["state"], "ambiguous")
        self.assertEqual(result["groups"][0]["results"], [])

    def test_distinct_conditions_incomplete_multiset(self):
        self.two()
        self.batch["trial"][1]["conditions"]["order"]["p"] = [1, 1]
        result = rejoin_balance(self.batch, 6)
        self.assertEqual(result["summary"]["compared"], 0)
        self.assertEqual([g["state"] for g in result["groups"]], ["unbalanced", "unbalanced"])

    def test_do_not_reuse_one_reference_twice(self):
        self.batch["trial"] *= 2
        s = rejoin_balance(self.batch, 6)["summary"]
        self.assertEqual(
            (s["unresolved_base"], s["unresolved_trial"], s["complete"]), (1, 2, 0)
        )

    def test_no_future_information(self):
        self.two()
        for name in ("base", "trial"):
            self.batch[name][1]["conditions"]["order"]["p"] = [1, 1]
        c = self.batch["trial"][0]["conditions"]["order"]
        c["p"] = [1, 6]
        before = rejoin_balance(self.batch, 6)
        self.assertEqual(before["groups"][0]["state"], "unknown")
        self.assertEqual(before["summary"]["compared"], 0)
        c["p"] = [0, 6]
        self.assertEqual(before, rejoin_balance(self.batch, 6))
        self.assertEqual(rejoin_balance(self.batch, 7)["summary"]["compared"], 2)

    def test_ignore_unseen_receipt_facts(self):
        self.two()
        self.batch["base"][1]["events"][-1]["seen"] = 9
        a = rejoin_balance(self.batch, 5)
        self.assertEqual(a["groups"][0]["state"], "equivalent")
        self.batch["base"][1]["events"][-1]["seen"] = 10
        self.assertEqual(a, rejoin_balance(self.batch, 5))
        self.assertEqual(rejoin_balance(self.batch, 10)["groups"][0]["state"], "ambiguous")

    def test_unrelated_unknown_does_not_block_other_workloads(self):
        self.two()
        self.batch["trial"][1]["conditions"]["reset"] = {}
        for side in ("base", "trial"):
            self.batch[side][1]["capacity"] = 2
        r = rejoin_balance(self.batch, 6)
        self.assertEqual(r["summary"]["complete"], 1)
        self.assertEqual(r["summary"]["unresolved_base"], 1)

    def test_empty_and_limits(self):
        self.batch["base"] = []
        self.assertEqual(rejoin_balance(self.batch, 6)["summary"]["unresolved_trial"], 1)
        self.batch["trial"] *= 1025
        with self.assertRaises(ValueError):
            rejoin_balance(self.batch, 6)
        self.batch["trial"] = []
        with self.assertRaises(ValueError):
            rejoin_balance(self.batch, 6)

    def test_overlapping_service(self):
        self.batch["trial"][0]["events"][-1]["times"] = [0, 0, 1]
        x = rejoin_balance(self.batch, 6)
        self.assertEqual(x["summary"]["over_capacity"], 1)
        self.assertEqual(x["summary"]["complete"], 0)
        self.assertIsNone(x["groups"][0]["results"][0]["verdict"])

    def test_batch_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "runs.json"
            f.write_text(json.dumps(self.batch))
            cmd = ["pair-balance", str(f), "--batch", "--before", "6"]
            with redirect_stdout(io.StringIO()) as out:
                self.assertEqual(main(cmd), 0)
            self.assertEqual(json.loads(out.getvalue()), rejoin_balance(self.batch, 6))
            with redirect_stdout(io.StringIO()) as text:
                self.assertEqual(main(cmd + ["--text"]), 0)
            self.assertIn("按所列条件可配 1 份", text.getvalue())
            with redirect_stderr(io.StringIO()), redirect_stdout(io.StringIO()):
                self.assertEqual(main(cmd + ["--focus", "p"]), 2)


if __name__ == "__main__":
    unittest.main()

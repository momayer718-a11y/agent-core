"""Regression checks for time, counterfactual costs and the published claims."""

import csv
from pathlib import Path
import unittest

from inspect_jobs import HEADER, inspect
from local_reader import action
from localrule import next_wait
from replay_actions import levels
from retry import read


def rows(name):
    path = Path(__file__).resolve().parent / (name + ".csv")
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def ints(row, fields):
    return tuple(int(row[k]) for k in fields.split())


class Decisions(unittest.TestCase):
    def test_threshold_is_strict_and_requires_a_past(self):
        self.assertEqual(next_wait((), 0), 0)
        self.assertEqual(next_wait([(2, 2, 5)], 5), 0)
        self.assertEqual(next_wait([(0, 0, 1), (2, 2, 4)], 4), 0)
        self.assertEqual(next_wait([(0, 0, 1), (2, 2, 5)], 5), 1)

    def test_ordinary_returns_expire_and_slow_wait_cancels(self):
        past = [(0, 0, 1), (2, 2, 5)]
        self.assertEqual(next_wait(past + [(6, 7, 9)], 9), 0)
        for n in range(5):
            t = 6 + 3 * n
            self.assertEqual(next_wait(past, t), int(n < 3))
            self.assertEqual(next_wait(past, t, None), 1)
            past.append((t, t + 1, t + 2))

    def test_future_receipts_cannot_be_consumed(self):
        for past in [[(0, 0, 5)], [(1, 0, 3)], [(0, 2, 3)], [(0, 1, 1)]]:
            with self.assertRaises(ValueError):
                next_wait(past, 4)
            with self.assertRaises(ValueError):
                read(past, 4, "fall", 7)

    def test_misassignment_is_not_just_a_late_read(self):
        past = [(0, 0, 1), (10, 10, 11), (20, 20, 23), (30, 30, 33)]
        self.assertEqual([action(k, past, 40) for k in ("wrong", "confirm", "lag")], [1, 1, 1])
        past.append((40, 41, 42))
        self.assertEqual([action(k, past, 50) for k in ("wrong", "confirm", "lag")], [0, 0, 1])

    def test_impossible_local_explanations_are_detected(self):
        with self.assertRaises(ArithmeticError):
            levels({("3.3/15.15", "0000/1000"): 1})
        with self.assertRaises(ValueError):
            levels({("3.3/15.15", "0000"): 1})

    def test_names_hidden_but_offline_controls_can_disagree(self):
        for sample in ("dev", "hold"):
            count = {r["policy"]: int(r["different_actions"]) for r in rows(sample + "_views")}
            for k in ("one", "three", "keep", "wrong", "erase"):
                self.assertEqual(count[k], 0)
            for k in ("onlyA", "onlyB", "rotate", "splice"):
                self.assertGreater(count[k], 0)
        table = rows("blind")
        self.assertTrue(all(r["seen_on_both"] == r["distinct_inputs"] for r in table))
        totals = tuple(sum(int(r[k]) for r in table)
                       for k in ("runs", "decisions", "distinct_inputs", "waits"))
        self.assertEqual(totals, (29640, 1516800, 113844, 201620))


class Findings(unittest.TestCase):
    def test_full_denominators_not_just_wins(self):
        for sample, expected in (("dev", (184, 112, 48, 3196, 144)),
                                 ("hold", (152, 48, 64, 4952, 208))):
            cases = rows(sample + "_cases")
            data = rows(sample + "_runs")
            main = [r for r in data if r["policy"] == "three"]

            def group(r):
                return ints(cases[int(r["id"])], "warm reset")

            target = [r for r in main if group(r) == (2, 1)]
            self.assertEqual(len(target), 240)
            self.assertTrue(all(r["harmed"] == r["net_harm"] for r in target))
            mis = sum(int(r["both"]) for r in data if r["policy"] == "wrong" and group(r) == (2, 1))
            self.assertEqual((*[sum(int(r[k]) for r in target)
                                for k in ("both", "both_clean", "harmed", "net")], mis), expected)
            self.assertEqual(sum(r["harmed_both"] == "1" and group(r) == (2, 2) for r in main), 240)
            quiet = [r for r in main if 0 in group(r)]
            self.assertEqual(len(quiet), 240 if sample == "dev" else 960)
            self.assertTrue(all(ints(r, "acts effect") == (0, 0) for r in quiet))

    def test_changed_memory_can_reverse_by_clearance(self):
        sites = rows("hold_cases")
        edits = [r for r in rows("hold_splice")
                 if ints(sites[int(r["id"])], "warm reset") == (2, 1)]
        self.assertEqual(len(edits), 240)
        self.assertTrue(all(ints(r, "round previous_elapsed replacement old_wait new_wait") ==
                            (3, 3, 1, 1, 0) for r in edits))
        self.assertTrue(all(sum(ints(r, "own_delta other_delta")) == 2 for r in edits))
        self.assertEqual(sum(int(r["total_delta"]) < 0 for r in edits), 64)

    def test_count_and_unique_minimax_word(self):
        for batch, n, R, probes in (("short", 14, 4, [5, 9, 12, 14]),
                                    ("long", 35, 7, [8, 15, 21, 26, 30, 33, 35])):
            hist = [ints(r, "tests worst words") for r in rows(batch + "_words")]
            self.assertEqual(sum(x[2] for x in hist), 2 ** n)
            self.assertEqual([x for x in hist if x[1] <= R], [(R, R, 1)])
            after = list(inspect(batch, "fall", [n], 3, None, "A"))
            self.assertEqual(len(after), n)
            self.assertEqual([row[2] - 2 for row in after if row[8] == 0], probes)
            self.assertEqual(max(sum(p < s for p in probes) + next(p for p in probes + [n + 1]
                                                                   if p >= s) - s
                                 for s in range(1, n + 2)), R)

    def test_cost_bound_does_not_maximize_joint_wins(self):
        score = {r["policy"]: ints(r, "max_extra both both_clean harmed unseen")
                 for r in rows("long_summary")}
        self.assertEqual(score["fall"], (7, 128, 32, 16, 0))
        self.assertEqual(score["one"], (18, 136, 72, 4, 4))
        self.assertEqual(score["keep"], (35, 72, 4, 72, 140))
        self.assertEqual(score["informed"], (0, 140, 140, 0, 0))
        self.assertEqual([score[k][0] for k in ("rise", "flat", "double", "old")], [14, 11, 20, 25])

    def test_a_gap_can_separate_identical_looking_rules(self):
        facts = {r["order"]: ints(r, "n positions errors same_confirmation same_lag")
                 for r in rows("predictions")}
        self.assertEqual(facts, {"fixed": (240, 4440, 0, 240, 0), "turns": (240, 4440, 0, 0, 0)})
        sites = rows("check_cases")
        pairs = rows("check_match")
        for gap, count in [(0, 240), (4, 240), (5, 0), (6, 240)]:
            sample = [r for c, r in zip(sites, pairs, strict=True)
                      if len(c["order"]) == 1 and int(c["pause"]) == gap]
            self.assertEqual(len(sample), 240)
            self.assertEqual(sum(int(r["confirm_pressure"]) for r in sample), count)

    def test_hidden_pairs_keep_the_moving_cases_separate(self):
        table = rows("hidden")
        self.assertEqual(len(table), 480)
        self.assertEqual(sum(int(r["fixed"]) for r in table), 240)
        self.assertTrue(all(r["fixed"] == r["same_before"] == r["same_complete"] for r in table))
        self.assertTrue(all(ints(r, "saved_plain saved_gap") == (1, -1) for r in table))
        self.assertTrue(all(int(r["net_plain"]) - int(r["net_gap"]) == 3 for r in table))
        self.assertEqual(sum(int(r["joint_plain"]) for r in table), 400)
        self.assertEqual(sum(int(r["joint_gap"]) for r in table), 376)
        self.assertFalse(any(int(r["joint_gap"]) > int(r["joint_plain"]) for r in table))

    def test_same_lifetime_record_opposite_cost(self):
        seen = {20: [], 23: []}
        for row in inspect("check", "wrong", [20, 23], 0, None, None):
            r = dict(zip(HEADER, row, strict=True))
            if r["job"][0] == "A":
                seen[r["case"]].append(r)
            self.assertEqual(r["outside"] + r["queue"] + r["service"], r["total"])
            self.assertEqual(r["extra"], r["total"] - r["immediate_total"])
            self.assertNotIn(r["job"], r["returned"].split("/"))

        def own(data):
            return [(r["arrival"], r["submit"], r["finish"], r["returned"]) for r in data]

        self.assertEqual(own(seen[20]), own(seen[23]))
        self.assertEqual(len(seen[20]), 23)
        self.assertEqual([seen[i][7]["extra"] for i in seen], [-1, 1])
        self.assertEqual([sum(r["total"] for r in seen[i]) for i in seen], [48, 48])
        self.assertEqual([sum(r["immediate_total"] for r in seen[i]) for i in seen], [49, 47])

    def test_case_inspector_rejects_unknown_selections(self):
        for group, mode, cases, start, end in (("other", "now", [0], 0, 1),
                                               ("short", "keep", [-1], 0, 1),
                                               ("long", "unknown", [0], 0, 1),
                                               ("dev", "now", [0], 1, 0)):
            with self.assertRaises(ValueError):
                list(inspect(group, mode, cases, start, end, None))


if __name__ == "__main__":
    unittest.main()

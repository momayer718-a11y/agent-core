"""Checks for decision boundaries, accounting, aliasing and negative results."""

from collections import Counter
import csv
from pathlib import Path
import unittest

from habit import Habit
from look import ledger, COLUMNS
from world import run, serve
from review import view_counts


def table(name):
    with (Path(__file__).resolve().parent / (name + ".csv")).open(
            encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def values(rows, fields):
    return tuple(sum(int(r[k]) for r in rows) for k in fields.split())


def jobs(batch, rule, cases):
    result = {}
    for item in ledger(batch, rule, cases):
        row = dict(zip(COLUMNS, item, strict=True))
        result.setdefault((row["pair"], row["arm"]), []).append(row)
    return result


def visible(records):
    return [(r["arrive"], r["wait"], r["done"], r["known"]) for r in records]


class Boundaries(unittest.TestCase):
    def test_habit_requires_strict_slowdown(self):
        for work, choice in ((2, 0), (3, 1)):
            actor = Habit()
            self.assertEqual(actor.choose(None), 0)
            actor.receive(0, 1, 1)
            self.assertEqual(actor.choose(20), 0)
            actor.receive(0, work, work)
            self.assertEqual(actor.choose(20), choice)

    def test_service_and_notification_are_separate(self):
        posted = serve((8, 6), (0, 1), 0, True)
        split = serve((8, 6), (0, 1), 0, False)
        self.assertEqual(posted[1].done, split[1].done)
        self.assertEqual((posted[1].known, split[1].known), (9, 8))
        clash = serve((8, 7), (0, 1), 0, True)
        self.assertEqual([x.done for x in clash], [10, 11])

    def test_unavailable_receipts_are_rejected(self):
        with self.assertRaises(ArithmeticError):
            run([(8, 6), (8, 8)], 0, True, Habit)

    def test_identical_histories_cannot_explain_opposite_votes(self):
        with self.assertRaises(ArithmeticError):
            view_counts([("a", 0, [(0, 0, 0, 1, 1)]),
                         ("a", 1, [(30, 31, 31, 32, 32)])])

    def test_reconstruction_rejects_bad_selections(self):
        for args in (("other", "keep", [0]), ("dev", "keep", [-1]),
                     ("short", "unknown", [0]), ("hold", "keep", [0], 4, 3)):
            with self.assertRaises(ValueError):
                list(ledger(*args))


class Results(unittest.TestCase):
    def test_all_six_cohorts_and_reader_subsets(self):
        counts = [table(batch + "_audit")[0]
                  for batch in ("dev", "hold", "short", "phase", "board", "test")]
        self.assertEqual(values(counts, "pairs runs jobs"), (2576, 61344, 3522816))
        blind = table("blind")
        self.assertEqual(len(blind), 44)
        self.assertEqual(values(blind, "runs decisions inputs both_names waits"),
                         (39040, 2240896, 152033, 152033, 797312))

    def test_habit_already_helped_before_the_change(self):
        cases = table("hold_cases")
        self.assertEqual(len(cases), 768)
        self.assertTrue(all(int(c["usefulF"]) > 0 and int(c["usefulP"]) > 0 for c in cases))
        trials = table("hold_pairs")
        exact = [r for r in trials if r["rule"] == "exact"]
        self.assertEqual(len(exact), 384)
        self.assertEqual(values(exact, "hit false_stop missed no_work_loss no_lag_loss all_same"),
                         (16, 0, 368, 16, 0, 288))
        for name in ("mask", "finish", "older", "swap"):
            self.assertEqual(sum(int(r["hit"]) for r in trials if r["rule"] == name), 0)

    def test_late_yesterday_can_look_like_an_early_today(self):
        r = jobs("hold", "pooled", [26])[26, 0]
        self.assertEqual([v["gap"] for v in r[16:19]], [17, 15, 16])
        self.assertEqual([v["wait"] for v in r[16:19]], [1, 1, 0])
        self.assertTrue(r[17]["early"])

    def test_arrival_disambiguates_but_not_before(self):
        r = jobs("phase", "bounce", [21, 45])
        a, b = r[21, 0], r[45, 1]
        self.assertEqual(visible(a[:25]), visible(b[:25]))
        self.assertEqual((a[25]["gap"], b[25]["gap"]), (19, 21))
        self.assertEqual((a[25]["wait"], b[25]["wait"]), (1, 0))
        twins = table("phase_twins")
        self.assertEqual(len(twins), 48)
        self.assertEqual(values(twins, "same_until_received bounce0 bounce1 toggle0 toggle1"),
                         (48, 0, 48, 48, 0))

    def test_different_aggregates(self):
        pairs = table("phase_pairs")
        r = [q for q in pairs if q["rule"] == "bounce"]
        self.assertEqual(values(r, "hit false_stop missed cost_clean lag_clean saveF0 saveP0 saveF1"),
                         (72, 36, 540, 36, 0, -288, -288, 864))
        self.assertEqual([int(row["unavoidable"]) for row in table("phase_bounds")], [432] * 3)
        matches = table("phase_matches")
        self.assertTrue(all(int(x["candidates"]) for x in matches))
        self.assertEqual((len(matches), values(matches, "direct")), (648, (432,)))

    def test_board_prediction_and_cost_filters(self):
        pred = table("test_forecast")
        self.assertEqual(len(pred), 864)
        self.assertEqual(values(pred, "hit false_stop work notice later lifetime known mistakes"),
                         (112, 56, 56, 12, 2, 2, 12, 0))
        all_rows = table("test_safety")
        same = [q for q in all_rows if q["rule"] == "fixed"]
        self.assertEqual(values(same, "same_action"), (864,))
        hardest = [int(q["id"]) for q in all_rows if q["rule"] == "floor" and q["lifetime"] == "1"]
        self.assertEqual(hardest, [168, 384])

    def test_new_lag_can_be_offset_by_work_finishing_earlier(self):
        found = [q for q in table("test_charges")
                 if q["rule"] == "floor" and q["id"] == "167" and q["arm"] == "1"]
        self.assertEqual(len(found), 1)
        self.assertEqual(values(found, "later_max later_known_max later_count"), (1, 0, 3))

    def test_one_early_arrival_and_harmful_twin(self):
        r = jobs("test", "loose", [6, 60, 96])
        late, moved, twin = r[60, 0], r[60, 1], r[96, 0]
        self.assertEqual([j["round"] for j in moved if j["early"]], [20])
        self.assertEqual(visible(twin[:21]), visible(moved[:21]))
        self.assertEqual((late[20]["done"], moved[20]["done"]), (408, 408))
        self.assertEqual((late[20]["known"], moved[20]["known"]), (409, 408))
        self.assertEqual((r[6, 1][21]["wait"], late[21]["wait"], moved[21]["wait"]), (1, 1, 0))
        self.assertEqual((twin[21]["total"], moved[21]["total"]), (3, 1))
        self.assertEqual(values(late, "total late"), (56, 1))
        self.assertEqual(values(moved, "total late"), (48, 1))
        self.assertEqual(values(twin, "total late"), (64, 9))
        base = jobs("test", "keep", [60, 96, 73])
        self.assertEqual(visible(base[60, 1]), visible(base[96, 0]))
        self.assertEqual(visible(base[60, 0]), visible(base[73, 1]))

    def test_one_record_edits_exclude_calibration(self):
        rows = table("test_edits")
        self.assertEqual(len(rows), 864)
        for field, expected in (("read", Counter({"11": 264, "10": 112, "00": 56})),
                                ("mask", Counter({"11": 432})),
                                ("normal", Counter({"11": 432})),
                                ("without_wait", Counter({"11": 432})),
                                ("exchange", Counter({"11": 264, "10": 56, "01": 56, "00": 56}))):
            actual = Counter(a[field] + b[field] for a, b in zip(rows[::2], rows[1::2], strict=True))
            self.assertEqual(actual, expected)
        x, y = (q for q in rows if q["id"] == "60")
        self.assertEqual((x["exchange"], y["exchange"]), ("0", "1"))

    def test_opponents_with_and_without_reuse(self):
        matches = table("test_witnesses")
        self.assertEqual(values(matches, "direct equal"), (608, 864))
        pairs = table("test_conflicts")
        self.assertEqual(len(pairs), 616)
        self.assertEqual(len({r["aligned"] for r in pairs}), len(pairs))
        self.assertEqual(len({r["moved"] for r in pairs}), len(pairs))
        self.assertEqual(values(pairs, "direct"), (608,))


if __name__ == "__main__":
    unittest.main()

"""Regression tests for the registered examples, calendars and prior decisions."""

from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import unittest

from freeze import calibration, exercise
from guard import record
from inspect_run import read, show
from learning import Note
from motors import mixed
from second import seal as second_seal
from sweep import seal as third_seal

ROOT = Path(__file__).resolve().parent


class TestTime(unittest.TestCase):
    def test_calibration(self):
        exercise()
        self.assertEqual(calibration()[1], (ROOT / "frozen.json").read_text(encoding="utf-8"))
        self.assertEqual(second_seal(), (ROOT / "mixed.json").read_text(encoding="utf-8"))
        self.assertEqual(third_seal(), "1.63.63.63.63.0.-----|0|000-")

    def test_causal_bounds(self):
        for school in (calibration()[0], calibration(mixed)[0]):
            past = school.initial
            for e in (47, 49, 50):
                with self.assertRaises(ValueError):
                    school.add(past, (1, 1, e, 0, 0))
            now = school.add(past, (1, 1, 48, 0, 0))
            with self.assertRaises(ValueError):
                school.add(now, (0, 1, 48, 1, 0))
            self.assertEqual(len(past.y), 48)
            self.assertEqual(past.end, 47)

    def test_late_zero_is_not_a_missing_value(self):
        school = calibration()[0]
        past = school.add(school.initial, (0, 1))
        waiting = school.add(past, (0, 1))
        fresh = school.add(past, (0, 1, 49, 0, 1))
        self.assertEqual(waiting.exact, (7, 7))
        self.assertEqual(fresh.exact, (1, 6))
        for _ in range(3):
            waiting = school.add(waiting, (0, 1))
        arrived = school.add(waiting, (1, 1, 49, 0, 1))
        self.assertEqual(arrived.exact, fresh.exact)
        self.assertEqual(arrived.last, fresh.last)
        self.assertEqual(arrived.last[1], 49)

    def test_empty_not_unanimous(self):
        for full in (0, 7, 63):
            note = Note(1, 0, 0, 0, 0, full, "-----")
            self.assertTrue(record(note, 0).endswith("|000-"))

    def test_inspection_uses_prior_decision(self):
        cases = list(show("dev", [402, 2544], 69, 69))
        left, right = [line.split() for line in cases[-2:]]
        self.assertEqual(left[2:-1], right[2:-1])
        self.assertEqual(left[2:5], ["68/00", "t9", "t5"])
        self.assertEqual((left[-1], right[-1]), ("1/1", "1/0"))
        with self.assertRaises(ValueError):
            list(show("dev", [-1], 69, 69))

    def test_reporting_counterexample(self):
        lines = list(show("dev", [4524, 4525, 4526], 64, 64))[-3:]
        self.assertEqual([line.split()[2] for line in lines], ["63/00", "59/10", "63/00"])
        self.assertEqual([line.split()[6][0] for line in lines], ["-", "b", "B"])


class TestPairs(unittest.TestCase):
    def test_timing_and_relative_displacement(self):
        # Recount without the production comparison code.
        cases = read("joint", "cases")
        by_arm = defaultdict(Counter)
        for c in cases:
            if (c["link"], c["report"], c["wait"]) != ("direct", "live", "28"):
                continue
            self.assertTrue(c["T"])
            part = c["world"], c["drive"]
            targets = by_arm[part]
            targets["n"] += 1
            a, b = map(int, c["pivot"].split(".")[1:3])
            targets["named"] += int(bool(a) != bool(b))
            mask = a | b
            targets["clock"] += int(bool(mask & 7) != bool(mask >> 3))
            before, after = c["neighbor"].split(".")
            if before == ("late" if c["distance"] in ("4", "5") else "early"):
                targets["size_" + after] += 1
                targets[after] += int(bool(a) != bool(b))
        self.assertEqual(len(by_arm), 4)
        for (device, drive), counts in by_arm.items():
            self.assertEqual(counts["n"], 44)
            extra = int((device, drive) == ("lift", "pause"))
            self.assertEqual(counts["clock"], (40 + 4 * extra) if drive == "pause" else 0)
            self.assertEqual(counts["named"], 24 + 8 * extra)
            for action in ("single", "echo", "aligned", "solo"):
                self.assertEqual(counts["size_" + action], 4)
                self.assertEqual(counts[action], 2 * extra if action in ("single", "echo") else 4)

    def test_price_of_an_extra_law(self):
        fixed, joint = read("ticks", "cases"), read("joint", "cases")
        changes = Counter()
        self.assertEqual(len(fixed), len(joint))
        for a, b in zip(fixed, joint):
            if a["link"] == "direct" and a["T"]:
                x, y = a["pivot"].split(".")[-1][0], b["pivot"].split(".")[-1][0]
                changes[a["world"]] += int(y != "-") - int(x != "-")
                if a["world"] == "belt" and x != "-" and y == "-":
                    self.assertTrue(a["neighbor"] in ("early.single", "early.echo"))
                    self.assertEqual((a["distance"], a["wait"], a["report"]), ("5", "28", "live"))
        self.assertEqual(changes, {"belt": -8, "lift": 160})
        self.assertEqual(joint[2292]["pivot"].split(".")[1:3], ["16", "16"])
        self.assertEqual(joint[2292]["T"], "99")

    def test_hidden_fourth_cart(self):
        lines = list(show("sweep", [558, 561, 564], 95, 96))[-6:]
        self.assertEqual([line.split()[-2:] for line in lines],
                         [["011-", "1/0"], ["011-", "1/0"], ["011-", "1/1"],
                          ["011-", "1/0"], ["011-", "1/0"], ["010-", "1/0"]])

    def test_filtering_is_not_the_same_as_warning(self):
        totals = Counter()
        with (ROOT / "risk.csv").open(encoding="utf-8", newline="") as f:
            risk = iter(csv.DictReader(f))
            for c in read("sweep", "cases"):
                gate, agree, viable = next(risk), next(risk), next(risk)
                if c["link"] == "direct" and c["T"]:
                    self.assertEqual(agree["at_T"], viable["at_T"])
                    self.assertEqual(agree["lead"], agree["at_T"])
                    self.assertEqual(viable["wrong"], "0")
                    if gate["right"] != viable["right"]:
                        self.assertEqual(viable["right"], "1")
                        totals[c["world"], viable["at_T"]] += 1
            self.assertIsNone(next(risk, None))
        self.assertEqual(totals, {("belt", "1"): 160, ("lift", "1"): 104, ("lift", "0"): 16})

    def test_clock_distance_and_name(self):
        with (ROOT / "joint_book.json").open(encoding="utf-8") as f:
            rules = json.load(f)["rules"]
        totals = defaultdict(Counter)
        for c in read("joint", "cases"):
            if c["link"] != "direct" or not c["T"]:
                continue
            a, b = map(int, c["pivot"].split(".")[1:3])
            target = ("t" if c["world"] == "belt" else "m") + c["distance"]
            expected = 2 ** rules.index(target)
            tally = totals[c["world"]]
            self.assertTrue((a if c["effect"] == "a" else b) & expected)
            tally["law"] += int((a | b) == expected)
            tally["named"] += int(not a or not b)
            tally["both"] += int((a | b) == expected and (not a or not b))
        self.assertEqual(totals["belt"], {"law": 122, "named": 168, "both": 84})
        self.assertEqual(totals["lift"], {"law": 226, "named": 248, "both": 164})


if __name__ == "__main__":
    unittest.main()

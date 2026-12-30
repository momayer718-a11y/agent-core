"""End-to-end invariants, distinct from the per-module contracts."""

import itertools
import json
import random
import unittest
from copy import deepcopy

from corework.balance import LAST, balance, describe, validate
from corework.balancedemo import demo, example


def ordinary():
    events = []
    for arm in ("base", "trial"):
        for k in ("x", "y"):
            events.append({"arm": arm, "id": k, "times": [0, 0, 1], "seen": 1})
    return {"jobs": {"x": ["A", 0, 1, 2], "y": ["B", 0, 1, 2]}, "capacity": 2, "events": events}


class Balance(unittest.TestCase):
    def test_no_rewriting_history(self):
        d = example()
        before = deepcopy(d)
        data = balance(d, 26, focus="q5")
        self.assertEqual(d, before)
        self.assertEqual(data["state"], "incomplete")
        self.assertEqual(data["bounds"]["trial"]["missing"], ["q5"])
        self.assertIsNone(data["verdict"])
        self.assertIsNone(data["arms"])
        d["events"].pop()
        self.assertEqual(balance(d, 26, focus="q5"), data)
        self.assertFalse(data["execution_authorized"])

    def test_concrete_counterexample(self):
        b = balance(example(), 28, focus="q5")
        self.assertTrue(b["complete"])
        self.assertEqual(
            b["verdict"],
            {
                "better": ["A", "B"],
                "neutral": [],
                "harmed": [],
                "joint": True,
                "net": 8,
                "no_slower": False,
                "clean_joint": False,
                "end_delta": 0,
                "cleared_no_later": True,
            },
        )
        self.assertEqual(
            b["arms"]["trial"]["segments"]["B"], {"outside": 2, "queue": 19, "service": 14}
        )
        self.assertEqual(b["delta"]["sides"]["A"]["first"], "q3")
        self.assertEqual(b["delta"]["sides"]["B"]["first"], "q5")
        self.assertEqual(b["arms"]["trial"]["history"]["focus"]["returned"], ["q2"])
        self.assertIn("逐件无损　否", describe(b))
        self.assertFalse(b["execution_authorized"])
        self.assertEqual(json.loads(json.dumps(b)), b)

    def test_delayed_receipt(self):
        d = example()
        self.assertEqual(balance(d, 27)["received"], 15)
        view = balance(d, 28)
        self.assertEqual(view["received"], 16)
        self.assertEqual(view["occupancy"]["trial"]["area"], 25)
        self.assertEqual(view["occupancy"]["trial"]["busy"], 25)

    def test_overload_precedes_missing(self):
        c = ordinary()
        c["capacity"] = 1
        c["events"].pop()
        b = balance(c, 2)
        self.assertFalse(b["complete"])
        self.assertEqual(b["state"], "over_capacity")
        self.assertEqual(b["occupancy"]["base"]["witness"], ["x", "y"])
        self.assertIsNone(b["verdict"])
        self.assertIn("超容", describe(b))
        c["events"].append({"arm": "trial", "id": "y", "times": [1, 1, 2], "seen": 2})
        b = balance(c, 3)
        self.assertTrue(b["complete"])
        self.assertIsNone(b["verdict"])

    def test_ready_and_absence(self):
        c = ordinary()
        for e in c["events"]:
            e.update(times=[2, 2, 3], seen=3)
        c.update(ready={"x": 1, "y": 2})
        b = balance(c, 4, focus="y")
        h = b["arms"]["base"]["history"]
        self.assertFalse(h["focus"]["eligible"])
        self.assertEqual(h["choices"], 0)
        self.assertIsNone(h["earliest_fit"])
        self.assertEqual(b["arms"]["trial"]["segments"]["A"]["outside"], 2)
        c["ready"]["x"] = 3
        with self.assertRaises(ValueError):
            balance(c, 2)

    def test_identities_and_no_prior_returns(self):
        c = ordinary()
        c["events"][-1].update(times=[1, 1, 2], seen=2)
        b = balance(c, 3)
        self.assertEqual(b["verdict"]["harmed"], ["B"])
        self.assertEqual(b["verdict"]["neutral"], ["A"])
        h = b["arms"]["trial"]["history"]
        self.assertIsNone(h["earliest_fit"])
        self.assertEqual(h["curve"][16]["min_disagreements"], 1)
        self.assertEqual(h["curve"][0]["first"], {"jobs": ["x", "y"], "recent": []})
        c["events"][-1].update(times=[0, 0, 1], seen=1)
        self.assertEqual(balance(c, 3)["arms"]["trial"]["history"]["earliest_fit"], 0)
        self.assertIsNone(balance(c, 0)["delta"])

    def test_no_looking_forward(self):
        c = example()
        a = balance(c, 31, focus="q1")
        c["events"][-1].update(times=[7, 25, 30], seen=30)
        b = balance(c, 31, focus="q1")
        self.assertEqual(
            a["arms"]["trial"]["history"]["focus"], b["arms"]["trial"]["history"]["focus"]
        )
        self.assertNotEqual(a["verdict"], b["verdict"])
        self.assertFalse(b["verdict"]["cleared_no_later"])

    def test_higher_tail_disqualifies_even_when_totals_fall(self):
        c = example()
        for k in ("q3", "q6"):
            c["jobs"][k][3] = 8
        c["jobs"]["q6"][3] = 5
        b = balance(c, 28)
        self.assertFalse(b["verdict"]["joint"])
        self.assertIn("A", b["verdict"]["harmed"])
        self.assertEqual(b["verdict"]["net"], 8)

    def test_future_data_still_validated(self):
        for patch in (
            {"id": "alien"},
            {"times": [7, 13, 17]},
            {"arm": "repeat"},
            {"seen": LAST},
        ):
            c = example()
            c["events"][-1].update(patch)
            with self.assertRaises(ValueError):
                balance(c, 1)

    def test_shape_and_clock(self):
        c = ordinary()
        for invalid in (True, -1, 1.0, 2**63, None, "3", []):
            with self.assertRaises(ValueError):
                balance(c, invalid)
        for extra in (
            {"ready": []},
            {"ready": {"x": 0}},
            {"ready": {"x": 0, "y": False}},
            {"jobs": {}},
            {"jobs": {"z": ["C", 0, 1, 1]}},
            {"hint": True},
            {"capacity": False},
            {"events": (1,)},
            {"events": c["events"] * 2},
        ):
            with self.assertRaises(ValueError):
                balance({**c, **extra}, 2)
        for focus in (0, False, "unknown", ["y"], "a\n"):
            with self.assertRaises(ValueError):
                balance(c, 3, focus=focus)
        for v in (None, {}, False, [], ("a",), 123):
            with self.assertRaises(ValueError):
                balance(v, 1)
        with self.assertRaises(ValueError):
            validate({"jobs": c["jobs"], "capacity": 3, "ready": {"x": 0, "y": LAST - 1}})
        with self.assertRaises(ValueError):
            validate({"jobs": {"l": ["a", 0, 1, 1], "r": ["a", 0, 1, 1]}, "capacity": 1})

    def test_horizon_boundary(self):
        c = ordinary()
        for e in c["events"]:
            e.update(times=[LAST - 2, LAST - 2, LAST - 1], seen=LAST - 1)
        self.assertIsNone(balance(c, LAST - 1)["verdict"])
        b = balance(c, LAST)
        self.assertTrue(b["verdict"]["no_slower"])
        self.assertFalse(b["verdict"]["joint"])

    def test_history_minimum_by_enumeration(self):
        rng = random.Random(461)
        for i in range(80):
            c = {"capacity": 2, "jobs": {}, "events": []}
            for j in range(6):
                name = f"k{j}"
                t = 5 * (j // 2)
                c["jobs"][name] = ["AB"[j % 2], t, 1, 2]
                for arm in ("base", "trial"):
                    wait = rng.randrange(2)
                    stop = t + wait + 1
                    c["events"].append(
                        {
                            "arm": arm,
                            "id": name,
                            "seen": 30,
                            "times": [t + wait, t + wait, stop],
                        }
                    )
            b = balance(c, 31)
            stream = {e["id"]: e["times"] for e in c["events"] if e["arm"] == "trial"}
            record = b["arms"]["trial"]["history"]
            for d in range(3):
                keys, acts = [], []
                for name, (side, t, *_) in c["jobs"].items():
                    history = []
                    for k, (who, t0, *_) in c["jobs"].items():
                        if who == side and stream[k][2] <= t:
                            history.append((stream[k][0] - t0, stream[k][2] - t0))
                    keys.append(tuple(history[max(0, len(history) - d) :]))
                    acts.append(int(stream[name][0] > t))
                ordered = sorted(set(keys))
                best = min(
                    sum(a != f[ordered.index(k)] for a, k in zip(acts, keys, strict=True))
                    for f in itertools.product((0, 1), repeat=len(ordered))
                )
                self.assertEqual(record["curve"][d]["min_disagreements"], best)

    def test_maximum_batch(self):
        rows = {f"n{i}": ["LR"[i % 2], 2 * i, 1, 2] for i in range(256)}
        events = [
            {"arm": a, "id": k, "times": [t, t, t + 1], "seen": t + 1}
            for k, (_, t, *_) in rows.items()
            for a in ("trial", "base")
        ]
        case = {"jobs": rows, "capacity": 1, "events": events}
        v = balance(case, 512, focus="n255")
        self.assertEqual(v["received"], 512)
        self.assertEqual(len(v["arms"]["base"]["history"]["focus"]["recent"]), 16)
        rows["n256"] = ["L", 512, 1, 1]
        with self.assertRaises(ValueError):
            balance(case, 513)

    def test_demo_can_be_reproduced_exactly(self):
        one = demo(True)
        self.assertEqual(one, demo(True))
        self.assertEqual(one["late"], balance(example(), 28, focus="q5"))

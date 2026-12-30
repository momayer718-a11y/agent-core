import json
import unittest
from copy import deepcopy

from corework.contrast import ARMS, END, KINDS, contrast, describe
from corework.contrastdemo import example


def make(left, right):
    names = [f"n{i}" for i in range(len(left))]
    entries = []
    for arm, seq in zip(ARMS, (left, right), strict=True):
        for name, row in zip(names, seq, strict=True):
            for k, v in zip(KINDS, row, strict=True):
                if v is not None:
                    entries.append(
                        {
                            "id": name,
                            "arm": arm,
                            "kind": k,
                            "value": v,
                            "seen": row[0] if k == "wait" else v,
                        }
                    )
    return {"order": {"V": names}, "events": sorted(entries, key=lambda e: e["seen"])}


def ev(case, arm, name, k):
    return next(e for e in case["events"] if (e["arm"], e["id"], e["kind"]) == (arm, name, k))


class Plain(str):
    pass


class Timeline(unittest.TestCase):
    def test_late_audit(self):
        data = example()
        old = deepcopy(data)
        before = contrast(data, 65, focus="A5")
        after = contrast(data, 66, focus="A5")
        self.assertEqual(data, old)
        self.assertEqual(before["received"], 99)
        self.assertFalse(before["complete"])
        self.assertEqual(before["missing"], {"left": {}, "right": {"A4": ["known"]}})
        self.assertIn("右侧经历仍缺 A4 获知", describe(before))
        self.assertIsNone(before["focus"]["sources"][1]["frame"])
        self.assertEqual(before["sides"]["A"]["action"]["proved_at"], 52)
        self.assertEqual(before["sides"]["A"]["relation"], "unknown")
        self.assertTrue(after["complete"])
        self.assertEqual(after["external"]["value"]["at"], 44)
        a, b = after["sides"].values()
        self.assertEqual(a["local"]["proved_at"], 65)
        self.assertEqual(a["relation"], "together")
        self.assertEqual(b["relation"], "local_only")
        self.assertEqual(b["local"]["first"], 3)
        self.assertEqual(
            after["focus"]["decision"]["difference"],
            {"from": "A4", "field": "done_after", "values": [5, 4]},
        )
        self.assertEqual(
            [s["frame"][-1] for s in after["focus"]["sources"]],
            [[13, 2, 2, 5, 5], [13, 2, 2, 4, 4]],
        )
        self.assertEqual(a["costs"]["change"], [-2, 0, -1, 0, -3])
        self.assertEqual(a["costs"]["faster_right"], ["A4", "A5"])
        self.assertEqual(before["sides"]["A"]["costs"]["paired"], 4)
        self.assertEqual(a["rows"][3]["gap"][0], {"gap": 11, "median2": 24, "early": True})
        self.assertFalse(after["execution_authorized"])
        self.assertTrue(after["advisory"])
        self.assertEqual(after, json.loads(json.dumps(after)))
        self.assertEqual(after["evidence"], contrast(data, 66)["evidence"])

    def test_unheard_is_different_from_missing(self):
        out = contrast(example(unheard=True), 66, focus="A5")
        a = out["sides"]["A"]
        self.assertEqual(a["relation"], "action_only")
        self.assertEqual(a["fixed_rule"]["local"]["minimum"], 1)
        self.assertEqual(
            a["fixed_rule"]["local"]["first"],
            [{"arm": "left", "id": "A5", "wait": 2}, {"arm": "right", "id": "A5", "wait": 0}],
        )
        self.assertEqual(out["focus"]["sources"][0]["frame"][-1], [13, 2, 2, None, None])
        self.assertIsNone(out["focus"]["decision"]["difference"])
        self.assertIn("解释不了", describe(out))

    def test_receipt_tie_and_age(self):
        l = [[0, 0, 2, 5, 10], [10, 1, 11, 12, 12]]
        r = [[0, 0, 2, 5, 11], [10, 0, 11, 13, 20]]
        a = contrast(make(l, r), 30, focus="n1")
        self.assertEqual(a["focus"]["decision"]["difference"]["values"], [5, None])
        self.assertIn("当时尚不可见", describe(a))
        self.assertEqual(a["sides"]["V"]["costs"]["right"]["jobs"]["n1"], [0, 1, 2, 7, 3])
        l[0] = [0, 0, 10, 11, 14]
        r[0] = [0, 0, 11, 12, 14]
        self.assertEqual(
            contrast(make(l, r), 30, focus="n1")["focus"]["decision"]["difference"]["values"],
            [10, None],
        )
        r[1] = [12, 0, 12, 15, 17]
        self.assertEqual(
            contrast(make(l, r), 30, focus="n1")["focus"]["decision"]["difference"]["field"],
            "age",
        )

    def test_incomplete_wait_before_a_visible_difference(self):
        c = example()
        c["events"].remove(ev(c, "right", "A1", "wait"))
        x = contrast(c, 66)["sides"]["A"]
        self.assertEqual(
            x["action"],
            {
                "first": 4,
                "gap": 0,
                "state": "unknown",
                "id": "A5",
                "blocked_by": "A1",
                "proved_at": None,
            },
        )
        self.assertEqual(x["relation"], "unknown")
        self.assertIsNone(x["rows"][-1]["local"])
        self.assertIs(x["rows"][-1]["action"], False)
        c = example()
        ev(c, "right", "A1", "wait")["seen"] = 64
        c["events"].sort(key=lambda r: r["seen"])
        self.assertEqual(contrast(c, 65)["sides"]["A"]["action"]["proved_at"], 64)

    def test_strict_cutoff_and_all_prefixes(self):
        for case in [example(), example(unheard=True)]:
            for cut in range(68):
                prior = {**case, "events": [e for e in case["events"] if e["seen"] < cut]}
                one = contrast(case, cut, focus="A4")
                self.assertEqual(one, contrast(prior, cut, focus="A4"))
                self.assertEqual(one["received"], len(prior["events"]))
        a = example()
        b = deepcopy(a)
        b["events"][-1]["value"] = 64
        self.assertEqual(contrast(a, 65), contrast(b, 65))
        self.assertNotEqual(contrast(a, 66)["evidence"], contrast(b, 66)["evidence"])

    def test_clock_shift_preserves_full_signals(self):
        l = [[2, 0, 2, 3, 4], [9, 2, 11, 13, 14]]
        r = [[a + 2, w, s + 2, d + 2, k + 2] for a, w, s, d, k in l]
        same = contrast(make(l, r), 30)
        self.assertEqual(same["sides"]["V"]["relation"], "neither")
        self.assertTrue(same["external"]["value"])
        self.assertEqual(same["sides"]["V"]["costs"]["change"], [0] * 5)

    def test_action_precedes_new_experience(self):
        l = [[0, 0, 1, 2, 3], [5, 2, 7, 8, 9]]
        r = [[0, 1, 1, 2, 3], [5, 2, 7, 8, 9]]
        x = contrast(make(l, r), 20)["sides"]["V"]
        self.assertEqual(x["relation"], "action_first")
        self.assertEqual(x["rows"][1]["difference"]["field"], "wait")
        self.assertEqual(x["returns"]["state"], "same")
        self.assertEqual(x["fixed_rule"]["local"]["minimum"], 1)
        self.assertEqual(x["costs"]["change"], [1, -1, 0, 0, 0])

    def test_coarsening_can_hide_information(self):
        l = [[2, 0, 2, 3, 4], [9, 2, 11, 13, 14], [18, 0, 19, 20, 20]]
        r = [[2, 0, 2, 3, 4], [10, 2, 12, 14, 15], [19, 1, 20, 21, 21]]
        x = contrast(make(l, r), 30)["sides"]["V"]
        self.assertEqual(x["relation"], "local_first")
        self.assertEqual(x["fixed_rule"]["local"]["minimum"], 0)
        self.assertEqual(x["fixed_rule"]["returns"]["minimum"], 1)

    def test_first_external_ties_and_receipt_only(self):
        r = [[1, 0, 1, 2, 2]]
        c = make(r, r)
        for e in c["events"]:
            if e["arm"] == "right":
                e["seen"] = 4
        c["events"].sort(key=lambda x: x["seen"])
        x = contrast(c, 5)
        self.assertIsNone(x["external"]["value"])
        self.assertEqual(len(x["external"]["receipt"]["fields"]), 5)
        self.assertEqual(x["sides"]["V"]["relation"], "neither")

    def test_zero_cut_and_limit(self):
        case = {"order": {"Z": [f"n{i}" for i in range(128)]}, "events": []}
        x = contrast(case, 0)
        self.assertEqual(x["sides"]["Z"]["costs"]["paired"], 0)
        self.assertIsNone(x["sides"]["Z"]["costs"]["left"]["end"])
        self.assertFalse(x["complete"])
        self.assertEqual(x["expected"], 1280)
        last = [[END - 3, 0, END - 3, END - 1, END - 1]]
        self.assertTrue(contrast(make(last, last), END)["complete"])
        many = [[i, 0, i, 300 + i, 302 + i] for i in range(128)]
        out = contrast(make(many, many), END, focus="n127")
        self.assertEqual(out["sides"]["V"]["fixed_rule"]["local"]["repeated"], 128)

    def test_bad_manifest_and_focus(self):
        for order in (
            {},
            {"X": []},
            {"x": ["a", "a"]},
            {"x": ["a"], "y": ["a"]},
            {"x": ("a",)},
            {"bad side": ["x"]},
            {"s": [None]},
            {Plain("X"): ["x"]},
            {"a": [Plain("x")]},
            {"k": [str(i) for i in range(129)]},
            {str(i): [str(i)] for i in range(9)},
        ):
            with self.assertRaises(ValueError):
                contrast({"order": order, "events": []}, 10)
        for focus in (True, Plain("A1"), "no", "a\n"):
            with self.assertRaises(ValueError):
                contrast(example(), 10, focus=focus)
        for c in (
            {**example(), "seed": 1},
            {Plain("order"): {"x": ["x"]}, "events": []},
            {"order": {}},
            None,
        ):
            with self.assertRaises(ValueError):
                contrast(c, 0)

    def test_reject_impossible_partial_and_invisible_tail(self):
        def entry(name, k, v, t):
            return {"arm": "left", "id": name, "kind": k, "value": v, "seen": t}

        for rows in (
            [entry("x", "arrive", 5, 5)],
            [entry("n", "known", 0, 1)],
            [entry("m", "arrive", 0, 0)],
            [entry("n", "wait", 2, 0), entry("n", "send", 1, 1)],
            [entry("m", "wait", 3, 0)],
            [entry("n", "wait", 2, 0), entry("n", "known", 2, 2)],
            [entry("n", "wait", END, 0)],
            [entry("n", "done", 2, 2), entry("n", "known", 1, 3)],
            [entry("n", "arrive", 1, END)],
            [entry("n", "send", 0, 0), entry("n", "send", 1, 1)],
            [entry("n", "arrive", END - 2, END - 2)],
            (),
            False,
        ):
            with self.assertRaises(ValueError):
                contrast({"order": {"S": ["n", "m"]}, "events": rows}, 0)
        for cut in (True, END + 1, 0.0, None, -1):
            with self.assertRaises(ValueError):
                contrast(example(), cut)

import copy
import itertools
import json
import random
import unittest

from corework.precedent import _divide, explain, plan_id, review
from corework.precedentdemo import demo, example


def event(case, key, kind, name=None):
    return next(
        e
        for e in case["events"]
        if e["id"] == key and e["kind"] == kind and e.get("column") == name
    )


def reorder(case):
    case["events"].sort(key=lambda e: e["seen"])


def one(case, key="I", before=131):
    return review(case, before, focus=key)["rows"][0]


def replace_cue(case, key, column, value):
    event(case, key, "cue", column)["value"] = value
    for arm in event(case, key, "pair")["conditions"].values():
        arm[column]["a"][0] = value


class Review(unittest.TestCase):
    def setUp(self):
        self.case = example()

    def test_first_round(self):
        r = one(self.case, before=130)
        self.assertEqual(r["prior"]["state"], "ambiguous")
        self.assertFalse(r["prior"]["settled"])
        self.assertEqual(r["prior"]["minimal"], [["stock"], ["lane"]])
        self.assertEqual(r["prior"]["support"], ["G"])
        self.assertEqual(r["prior"]["against"], ["F"])
        self.assertEqual(r["prior"]["pending"], ["H"])
        self.assertIsNone(r["single"])
        self.assertEqual(r["prior"]["sources"][2]["receipt"], None)
        self.assertEqual(r["actual"], 0)

    def test_new_evidence_cannot_rewrite_the_old_cut(self):
        a, b = one(self.case, before=130), one(self.case)
        self.assertEqual(a["at_decision"], b["at_decision"])
        self.assertTrue(b["revised"])
        self.assertTrue(b["single"])
        p = b["prior"]
        self.assertTrue(p["settled"])
        self.assertEqual((p["minimal"], p["state"]), ([["stock"]], "consistent"))
        self.assertEqual(p["sources"][2]["receipt"], [55, 130])
        self.assertEqual(p["support"], ["G", "H"])
        self.assertEqual(p["leave_one_out"][-1]["state"], "ambiguous")
        self.assertEqual(p["leave_one_out"][0]["state"], "unseen")
        self.assertEqual(p["differences"][-1], {"id": "H", "different": ["lot"], "gain": True})

    def test_cost_separate_from_classification(self):
        original = one(self.case)
        cost = original["outcome"]
        self.assertEqual((cost["change"], cost["label"], cost["slower"]), (-1, "harm", ["c"]))
        self.assertEqual(cost["finish"], [75, 74])
        self.assertEqual(cost["sides"]["C"], {"change": 1, "worst": 1, "late": 1})
        self.case["events"].remove(event(self.case, "I", "pair"))
        self.case["events"].remove(event(self.case, "I", "action"))
        updated = one(self.case)
        self.assertIsNone(updated["actual"])
        self.assertIsNone(updated["outcome"])
        self.assertEqual(original["prior"], updated["prior"])
        self.assertIsNone(updated["single"])

    def test_action_not_inferred_from_cost(self):
        self.case["events"].remove(event(self.case, "I", "action"))
        r = one(self.case)
        self.assertIsNone(r["actual"])
        self.assertIsNone(r["single"])
        self.assertEqual(r["outcome"]["label"], "harm")

    def test_late_and_pending_disjoint(self):
        j = one(self.case, "J")
        self.assertEqual(
            j["prior"]["target"], {"values": [None, 1, 0], "missing": [], "late": [0]}
        )
        self.assertEqual(j["prior"]["late"], ["I"])
        self.assertNotIn("I", j["prior"]["usable"])
        self.assertEqual(j["at_decision"]["pending"], ["H", "I"])
        self.assertEqual(j["at_decision"]["state"], "missing")
        self.assertEqual(j["prior"]["state"], "unseen")

    def test_partial_cues_block_transfer(self):
        self.case["events"].remove(event(self.case, "G", "cue", "lot"))
        p = one(self.case)["prior"]
        self.assertEqual(p["incomplete_cues"], ["G"])
        self.assertEqual(p["pending"], ["G"])
        self.assertNotIn("G", p["usable"])
        self.case["events"].remove(event(self.case, "I", "cue", "lot"))
        p = one(self.case)["prior"]
        self.assertEqual(p["state"], "missing")
        self.assertIsNone(p["differences"])
        self.assertEqual(p["projections"], [])

    def test_exact_only_and_conflict(self):
        r = one(self.case, "G")["prior"]
        self.assertEqual((r["mode"], r["minimal"], r["state"]), ("exact", [[]], "unseen"))
        replace_cue(self.case, "G", "stock", 0)
        replace_cue(self.case, "G", "lane", 0)
        g = one(self.case, "G")["prior"]
        self.assertEqual((g["state"], g["against"]), ("opposed", ["F"]))
        h = one(self.case, "H")["prior"]
        self.assertEqual(h["state"], "conflict")
        self.assertEqual(h["clash"], ["G", "F"])
        self.assertEqual(h["minimal"], [])
        self.assertEqual(h["mode"], "conflict")
        self.assertIn("相同条件得失相反", explain(review(self.case, 131)))

    def test_end_and_run(self):
        self.assertIsNone(one(self.case, "K")["single"])
        event(self.case, "J", "action")["value"] = 0
        view = review(self.case, 131)
        self.assertEqual(view["actions"]["runs"][0]["ids"], ["I", "J", "K"])
        self.assertTrue(all(r["single"] is False for r in view["rows"]))
        self.assertEqual(view["observed"]["harm"], 1)
        self.assertNotIn("then_harm", view["observed"])

    def test_exact_time(self):
        h = event(self.case, "H", "pair")
        h["ready"] = h["seen"] = 70
        reorder(self.case)
        r = one(self.case, before=71)
        self.assertIn("H", r["at_decision"]["usable"])
        self.assertNotIn("I", r["prior"]["usable"])
        self.assertFalse(r["revised"])
        self.assertIsNone(r["outcome"])
        self.assertEqual(review(self.case, 70)["actions"]["unknown"], ["I", "J", "K"])
        with self.assertRaises(ValueError):
            one(self.case, before=70)
        h["ready"] = h["seen"] = 71
        reorder(self.case)
        self.assertIn("H", one(self.case)["prior"]["late"])

    def test_no_result_in_earlier_view(self):
        original = one(self.case, "I")["prior"]
        for v in ("I", "J", "K"):
            self.case["events"].remove(event(self.case, v, "pair"))
        self.assertEqual(one(self.case)["prior"], original)

    def test_valid_suffix_independence_all_boundaries(self):
        for t in sorted({0, 1, 131, *(e["seen"] for e in self.case["events"])}):
            expected = review(self.case, t)
            copy_ = {**self.case, "events": [e for e in self.case["events"] if e["seen"] < t]}
            self.assertEqual(review(copy_, t), expected)
            self.assertFalse(expected["execution_authorized"])
        self.assertEqual(review(self.case, 0)["rows"], [])
        self.assertIn("暂无", explain(review(self.case, 1)))

    def test_mutation_and_stable_fingerprint(self):
        result = review(self.case, 131, focus="I")
        result["plan"]["columns"].clear()
        result["rows"][0]["prior"]["sources"][0]["cue"]["values"].clear()
        result["rows"][0]["outcome"]["jobs"].clear()
        self.assertEqual(self.case, example())
        before = plan_id(self.case["plan"])
        self.assertEqual(
            before, plan_id(json.loads(json.dumps(self.case["plan"], sort_keys=True)))
        )
        review(self.case, 131, expect=before)
        self.case["plan"]["scope"]["limits"]["C"] = 5
        with self.assertRaises(ValueError):
            review(self.case, 131, expect=before)

    def test_unknown_inputs(self):
        for v in (None, True, 0, {}, [1], "bad"):
            with self.assertRaises(ValueError):
                review(v, 130)
        for v in (-1, True, 1 << 63, None, 0.2, "0"):
            with self.assertRaises(ValueError):
                review(self.case, v)
        for v in (True, "missing", 0, []):
            with self.assertRaises(ValueError):
                review(self.case, 131, focus=v)
        for v in (False, "0" * 64, "not a plan"):
            with self.assertRaises(ValueError):
                review(self.case, 131, expect=v)

    def test_validate_plan(self):
        p = self.case["plan"]
        for k, v in [
            ("columns", []),
            ("columns", ["absent"]),
            ("columns", ["stock"] * 2),
            ("columns", [None]),
            ("columns", ["lane"] * 13),
            ("decisions", p["decisions"][::-1]),
            ("decisions", []),
            ("decisions", [p["decisions"][0]] * 2),
            ("decisions", [{"id": "foo", "at": (1 << 63) - 4}]),
            ("decisions", [{"at": i, "id": str(i)} for i in range(129)]),
            ("anchor", "c"),
            ("anchor", "unknown"),
            ("base", 0),
            ("trial", False),
            ("scope", {**p["scope"], "conditions": {}}),
            ("other", 1),
        ]:
            with self.subTest(k=k, v=v), self.assertRaises(ValueError):
                plan_id({**p, k: v})

    def test_bad_pair_outside_cut(self):
        def mutate(change):
            c = example()
            e = event(c, "H", "pair")
            change(e)
            with self.assertRaises(ValueError):
                review(c, 10)

        mutate(lambda e: e["case"]["events"].pop())
        mutate(lambda e: e.update(ready=54))
        mutate(lambda e: e.update(ready=131))
        mutate(lambda e: e["conditions"]["right"]["lot"].pop("b"))
        mutate(lambda e: e["conditions"]["right"]["stock"].update(a=[9, 3]))
        mutate(lambda e: e["conditions"]["left"]["lane"].update(b=[0, 56]))
        mutate(lambda e: e["case"]["order"].update(B=["new"]))
        for name in "ab":
            mutate(
                lambda e, name=name: next(
                    r
                    for r in e["case"]["events"]
                    if r["arm"] == "right" and r["kind"] == "wait" and r["id"] == name
                ).update(value=1)
            )

    def test_cue_pair_consistency_both_orders(self):
        for k in ("H", "I"):
            ev = event(self.case, k, "cue", "lot")
            ev["value"] = 123
            ev["seen"] = 130 if k == "I" else 50
            reorder(self.case)
            with self.assertRaisesRegex(ValueError, "paired condition"):
                review(self.case, 131)
            self.case = example()

    def test_validate_events(self):
        for kind, field, value in [
            ("cue", "known", True),
            ("cue", "known", 81),
            ("cue", "value", -1),
            ("cue", "column", "unused"),
            ("action", "value", True),
            ("action", "seen", 69),
            ("action", "value", 3),
            ("action", "id", "xxx"),
            ("action", "kind", "post"),
            ("pair", "ready", None),
            ("pair", "seen", (1 << 63) - 1),
            ("pair", "extra", 0),
        ]:
            with self.subTest(kind=kind, f=field, v=value):
                c = example()
                event(c, "I", kind, "stock" if kind == "cue" else None)[field] = value
                reorder(c)
                with self.assertRaises(ValueError):
                    review(c, 131)
        for k in ("cue", "action", "pair"):
            c = example()
            c["events"].append(copy.deepcopy(event(c, "I", k, "lot" if k == "cue" else None)))
            reorder(c)
            with self.assertRaises(ValueError):
                review(c, 131)
        with self.assertRaises(ValueError):
            review({**self.case, "events": self.case["events"][::-1]}, 131)

    def test_all_small_explanations_against_direct_grouping(self):
        rng = random.Random(112)
        for _ in range(200):
            n = rng.randint(1, 5)
            cols = list("abcde"[:n])
            cases = [
                {"id": str(i), "values": [rng.choice([0, 1, None]) for j in cols]}
                for i in range(rng.randrange(12))
            ]
            labels = {r["id"]: bool(rng.randrange(2)) for r in cases}
            target = {"values": [rng.choice([0, 1, None]) for _ in cols], "missing": []}
            got = _divide(cols, target, cases, labels, True)
            valid = []

            def project(r, ix):
                return tuple(r["values"][j] for j in ix)

            for m in range(n + 1):
                for ix in itertools.combinations(range(n), m):
                    if any(set(a) < set(ix) for a in valid):
                        continue
                    groups = {}
                    for r in cases:
                        groups.setdefault(project(r, ix), set()).add(labels[r["id"]])
                    if all(len(v) == 1 for v in groups.values()):
                        valid.append(ix)
            self.assertEqual(got["minimal"], [[cols[j] for j in m] for m in valid])
            masks = valid if valid and valid[0] else [tuple(range(n))]
            self.assertEqual(len(got["projections"]), len(masks))
            for ix, row in zip(masks, got["projections"], strict=True):
                for name, desired in [("gain", True), ("other", False)]:
                    self.assertEqual(
                        row[name],
                        [
                            r["id"]
                            for r in cases
                            if labels[r["id"]] == desired
                            and project(r, ix) == project(target, ix)
                        ],
                    )

    def test_preserve_all_minimal_sizes(self):
        cols = list("xyz")
        cases = [
            {"id": "p", "values": [0, 0, 0]},
            {"id": "q", "values": [1, 1, 0]},
            {"id": "r", "values": [1, 0, 1]},
        ]
        label = {"p": True, "q": False, "r": False}
        view = _divide(cols, {"values": [0, 1, 0], "missing": []}, cases, label, True)
        self.assertEqual(view["minimal"], [["x"], ["y", "z"]])
        self.assertEqual(view["state"], "ambiguous")

    def test_demonstration_can_be_rebuilt(self):
        self.assertEqual(demo("first") + demo("late"), self.case["events"])
        self.assertEqual(demo("json")["late"], review(self.case, 131, focus="I"))
        self.assertIn("去掉 H", demo())

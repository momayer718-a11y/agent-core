"""Analytic controls, paired counterexamples and end-to-end checks."""

import unittest
from dataclasses import replace
from itertools import combinations

from capability_discovery.viewpoint.policy import Rule, passes, propose, request
from capability_discovery.viewpoint.study import (
    coupled_references,
    references,
    run,
    score,
)
from capability_discovery.viewpoint.world import (
    ACTIONS,
    AUDIT,
    CHALLENGE,
    CHECK,
    FIT,
    REST,
    SIM,
    TEST,
    Rig,
    cards,
)


class GeometryChecks(unittest.TestCase):
    def test_distinct_physical_cards(self):
        splits = [
            set(cards(offsets)) for offsets in (SIM, FIT, AUDIT, CHECK, CHALLENGE, TEST)
        ]
        for a, b in combinations(splits, 2):
            self.assertTrue(a.isdisjoint(b))

    def test_identical_front_opposite_goal(self):
        rig = Rig.shuffled(902)
        for c in cards(TEST):
            for goal in (0, 1):
                inks = list(c.inks)
                inks[goal] ^= 1
                twin = replace(c, inks=tuple(inks))
                self.assertNotEqual(c.truth(goal), twin.truth(goal))
                self.assertEqual(rig.front(c), rig.front(twin))
                self.assertEqual(rig.measure(c, (REST,) * 8), (-1,) * 8)
                # Exactly one physical direction changes under an intervention.
                changed = [v for v in ACTIONS if rig.read(c, v) != rig.read(twin, v)]
                self.assertEqual(len(changed), 1)

    def test_full_observation_cannot_identify_polarity(self):
        rig = Rig.shuffled(270)
        reversed_rig = replace(rig, inverted=True)
        for c in cards(TEST):
            dual = replace(c, inks=tuple(ink ^ 1 for ink in c.inks))
            self.assertEqual(rig.front(c), reversed_rig.front(dual))
            self.assertEqual(
                rig.measure(c, ACTIONS), reversed_rig.measure(dual, ACTIONS)
            )
            for goal in (0, 1):
                self.assertNotEqual(c.truth(goal), dual.truth(goal))

    def test_action_names_do_not_encode_solution(self):
        # Independently calculated sight lines for each target in each sleeve.
        expected = {"c": (-32, -64), "h": (-16, -48), "b": (48, 16), "p": (64, 32)}
        different = set()
        for seed in range(16):
            rig = Rig.shuffled(seed)
            plan = propose(references(rig, FIT), ACTIONS)["active"]
            different.add(tuple(rule.views for rule in plan.values()))
            for ((glyph, _), goal), rule in plan.items():
                self.assertEqual(len(rule.views), 1)
                self.assertEqual(
                    rig.positions[ACTIONS.index(rule.views[0])], expected[glyph][goal]
                )
            self.assertEqual(score(rig, plan)["correct"], 512)
        self.assertGreater(len(different), 1)


class StudyChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = run()
        cls.worlds = cls.results["worlds"]

    def test_counts_and_exact_controls(self):
        for world in self.worlds.values():
            for s in world["scores"].values():
                self.assertEqual(s["correct"] + s["wrong"] + s["unknown"], 512)
        s = self.worlds["stable"]["scores"]
        for name, n in {
            "repeat_front": 0,
            "fixed": 64,
            "goal_only": 128,
            "cue_only": 256,
            "max_spread": 0,
            "active": 512,
            "scan": 512,
        }.items():
            self.assertEqual(s[name]["correct"], n)
            self.assertEqual(s[name]["wrong"], 0)
            self.assertEqual(s[name]["forced_correct"], 256 + n // 2)
        self.assertEqual(s["active"]["reads"], 512)
        self.assertEqual(s["scan"]["reads"], 4096)

    def test_partial_rewire_and_new_cues(self):
        changed = self.worlds["partial_rewire"]
        self.assertEqual(changed["audit"], {"kept": 6, "rebuilt": 2, "unsupported": 0})
        self.assertEqual(changed["scores"]["veto_only"]["unknown"], 128)
        self.assertEqual(changed["scores"]["audited_repair"]["correct"], 512)
        new = self.worlds["new_cues"]["scores"]
        self.assertEqual(new["trust_sim"]["unknown"], 512)
        self.assertEqual(new["active"]["correct"], 512)

    def test_unobservable_shift_and_stale_labels(self):
        flip = self.worlds["inverted"]
        self.assertTrue(flip["same_unlabelled_joint"])
        for method in ("joint_gate", "trust_sim"):
            self.assertEqual(flip["scores"][method]["wrong"], 512)
        self.assertEqual(flip["scores"]["audited_repair"]["correct"], 512)
        self.assertEqual(flip["scores"]["veto_only"]["unknown"], 512)
        late = self.worlds["inverted_after_audit"]
        self.assertEqual(late["audit"]["kept"], 8)
        for method in ("scan", "active", "audited_repair"):
            self.assertEqual(late["scores"][method]["wrong"], 512)

    def test_abstentions(self):
        for s in self.worlds["sealed"]["scores"].values():
            self.assertEqual(s["unknown"], 512)
        for w in self.worlds.values():
            self.assertEqual(w["scores"]["no_label_abstain"]["unknown"], 512)
        rule = Rule(("x",), {(0,): 0})
        self.assertIsNone(rule.predict((1,)))
        self.assertFalse(passes(rule, [({"x": 0}, 0)]))

    def test_selector_needs_only_observations(self):
        rules = [Rule((k,), {(1,): 1, (0,): 0}) for k in ("x", "y")]
        frames = [{"x": 1, "y": 0}, {"x": 0, "y": 0}]
        self.assertEqual(request(rules, frames, disagreement=True), 0)
        self.assertEqual(request(rules, frames, disagreement=False), 1)
        self.assertIsNone(request(rules, frames[1:], disagreement=True))

    def test_shared_confounder_and_label_matched_control(self):
        for seed in (11, 72, 203):
            case = coupled_references(Rig.shuffled(seed))
            self.assertEqual(case["ties"], 8)
            self.assertEqual(case["extra_labels"], {"agreement": 8, "disagreement": 8})
            s = case["scores"]
            self.assertEqual(s["first"]["wrong"], 128)
            self.assertEqual(s["unique_only"]["unknown"], 512)
            self.assertEqual(s["agreement"], s["first"])
            self.assertEqual(s["disagreement"]["correct"], 512)


if __name__ == "__main__":
    unittest.main()

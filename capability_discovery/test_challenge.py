"""Independent boundary checks and counterfactual traces for the reader audit."""

import unittest
from dataclasses import replace
from random import Random

from capability_discovery.calibration import batch, samples
from capability_discovery.challenge import (
    LIMITS,
    METHODS,
    SEEDS,
    Score,
    SingleFlip,
    Violation,
    histories,
    observe,
    run,
    score,
)
from capability_discovery.viewpoint.world import (
    ACTIONS,
    FIT,
    POSITIONS,
    TEST,
    Rig,
    cards,
)


class ProtocolChecks(unittest.TestCase):
    def setUp(self):
        self.rig = Rig.shuffled(SEEDS[0])
        self.data, self.labels = batch(self.rig, self.rig, 92, 1)
        self.requests = [(next(cards(TEST)), goal) for goal in (0, 1)]

    def trial(self, method):
        return observe(method, self.data, self.labels, self.rig, self.requests)

    def test_only_public_fields_and_metered_actions(self):
        def method(history, pool, ask, limit):
            self.assertTrue(
                all(set(row) == {"goal", "cue", "frame", "label"} for row in history)
            )
            self.assertTrue(all(set(row) == {"goal", "cue", "frame"} for row in pool))
            self.assertEqual(ask(0), self.labels[0])
            pool[0]["frame"].clear()

            def read(cue, goal, take):
                if not goal:
                    take("k1")

            return read

        trial = self.trial(method)
        self.assertEqual(score(trial, self.requests), Score(0, 0, 2, 1, 1, 0))
        self.assertEqual(set(self.data["pool"][0]["frame"]), set(ACTIONS))

    def test_invalid_label_requests_and_late_query(self):
        for i in (-1, True, len(self.labels)):
            with self.assertRaisesRegex(Violation, "invalid index"):
                self.trial(lambda h, p, ask, n, i=i: ask(i))
        with self.assertRaisesRegex(Violation, "label limit"):
            self.trial(lambda h, p, ask, n: (ask(0), ask(0)))
        with self.assertRaisesRegex(Violation, "expired ask"):
            self.trial(lambda h, p, ask, n: lambda c, g, take: ask(0))

    def test_previous_take_does_not_reopen(self):
        captured = []

        def read(cue, goal, take):
            captured.append(take)
            captured[0]("k1")

        with self.assertRaisesRegex(Violation, "expired take"):
            self.trial(lambda *args: read)

    def test_caught_violation_still_disqualifies(self):
        def read(cue, goal, take):
            take("k1")
            try:
                take("k1")
            except Violation:
                pass

        with self.assertRaisesRegex(Violation, "second take"):
            self.trial(lambda *args: read)
        with self.assertRaisesRegex(Violation, "invalid action"):
            self.trial(lambda *args: lambda c, g, take: take("rest"))
        for value in (True, 1.0, 2):
            with self.assertRaisesRegex(Violation, "invalid answer"):
                self.trial(lambda *args, v=value: lambda *q: v)


class AuditChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        data = run(SEEDS[:2])
        cls.results = data["results"]
        cls.overlap = data["iris_pine_single_flip_coupled_8"]

    def test_exact_denominators_and_abstention(self):
        self.assertEqual(len({Rig.shuffled(s).positions for s in SEEDS}), 16)
        for world, histories_ in self.results.items():
            batches = 16 if world == "single_flip" else 2
            for methods in histories_.values():
                for rows in methods.values():
                    for limit, row in zip(LIMITS, rows, strict=True):
                        right, wrong, unknown, labels, actions, bad = row
                        self.assertEqual(right + wrong + unknown, batches * 512)
                        self.assertLessEqual(labels, batches * limit)
                        self.assertEqual(actions, right + wrong)
                        self.assertLessEqual(bad, batches)
                        if not limit or world == "sealed":
                            self.assertEqual(row, [0, 0, batches * 512, 0, 0, 0])

    def test_frozen_scores_and_controls(self):
        for world in ("stable", "partial_rewire", "inverted", "new_cues"):
            for history, methods in self.results[world].items():
                self.assertEqual(methods["iris"][1], [1024, 0, 0, 16, 1024, 0])
                self.assertEqual(methods["shared"][1], [1024, 0, 0, 10, 1024, 0])
                self.assertEqual(methods["local"][1], [640, 0, 384, 16, 640, 0])
                expected = (
                    {"stable": 1024, "inverted": 512}.get(world, 640)
                    if history == "coupled"
                    else 640
                )
                self.assertEqual(
                    methods["pine"][1], [expected, 0, 1024 - expected, 16, expected, 0]
                )
                for rows in methods.values():
                    self.assertEqual(rows[2][:3], [1024, 0, 0])

    def test_single_flip_breaks_extrapolation(self):
        for history, m in self.results["single_flip"].items():
            self.assertEqual(m["shared"][1], [6784, 1408, 0, 80, 8192, 16])
            self.assertEqual(m["shared"][1], m["shared"][2])
            self.assertEqual(m["local"][1], [5120, 0, 3072, 128, 5120, 0])
            self.assertEqual(m["iris"][1], [6144, 512, 1536, 128, 6656, 8])
            pine = (
                [5632, 512, 2048, 128, 6144, 8]
                if history == "coupled"
                else m["local"][1]
            )
            self.assertEqual(m["pine"][1], pine)
            for name in ("iris", "pine", "local"):
                self.assertEqual(
                    m[name][2], [8192, 0, 0, 192 if name == "local" else 256, 8192, 0]
                )

    def test_offline_agreement_can_still_be_wrong(self):
        self.assertEqual(
            self.overlap,
            {
                "both_correct": 4352,
                "at_least_one_unknown": 3072,
                "disagree": 576,
                "both_wrong_same_action": 128,
                "both_wrong_different_actions": 64,
            },
        )

    def test_only_one_physical_direction_changes(self):
        base = Rig.shuffled(SEEDS[0])
        for pos in POSITIONS:
            rig = SingleFlip(base.positions, position=pos)
            changed = set()
            for card in cards(TEST):
                self.assertEqual(base.front(card), rig.front(card))
                for key in ACTIONS:
                    old, new = base.read(card, key), rig.read(card, key)
                    if old != new:
                        changed.add(base.positions[ACTIONS.index(key)])
                        self.assertGreaterEqual(old, 0)
                        self.assertEqual(new, old ^ 1)
            self.assertEqual(changed, {pos})

    def test_identical_traces_opposite_truth(self):
        base = Rig.shuffled(SEEDS[0])
        later = replace(base, inverted=True)
        data, labels = batch(base, base, 574, 16, coupled=True)
        tasks = [(c, g) for c in cards(TEST) for g in (0, 1)]
        twins = [(replace(c, inks=tuple(v ^ 1 for v in c.inks)), g) for c, g in tasks]
        for method in METHODS.values():
            a = observe(method, data, labels, base, tasks)
            b = observe(method, data, labels, later, twins)
            self.assertEqual(a, b)
            self.assertEqual(score(a, tasks).correct, 512)
            self.assertEqual(score(b, twins).wrong, 512)

    def test_equal_size_and_no_history(self):
        for seed in SEEDS:
            base = Rig.shuffled(seed)
            # The two FIT offsets yield identical observations for each ink assignment.
            full = samples(base, FIT, Random(seed))
            half = samples(base, FIT[:1], Random(seed))
            self.assertEqual(sorted(full, key=repr), sorted(half * 2, key=repr))
            matched = [dict(row, label=y) for row, y in half]
            tasks = [(c, g) for c in cards(TEST) for g in (0, 1)]
            for rig in [
                base,
                *(SingleFlip(base.positions, position=x) for x in POSITIONS),
            ]:
                data, labels = batch(base, rig, seed + 100000, 8)
                arms = histories(base, seed, data["history"])
                self.assertEqual(len(arms["coupled"]), len(matched))
                for name in ("iris", "pine"):
                    scores = []
                    for old in (arms["full"], matched, []):
                        trial = observe(
                            METHODS[name], dict(data, history=old), labels, rig, tasks
                        )
                        scores.append(score(trial, tasks))
                    self.assertEqual(len(set(scores)), 1)


if __name__ == "__main__":
    unittest.main()

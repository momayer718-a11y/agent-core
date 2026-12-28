import unittest
from itertools import combinations
from random import Random

from .audit import pilot
from .engine import Engine, Fact, Rule, SupportLimit
from .study import closure, stream


def subsets(items):
    return [
        set(group) for n in range(len(items) + 1) for group in combinations(items, n)
    ]


class InferenceTests(unittest.TestCase):
    def test_no_cross_world_join(self):
        facts = [
            Fact("a", "shape", ("x",)),
            Fact("b", "quality", ("y",)),
            Fact("c", "shape"),
            Fact("d", "quality"),
        ]
        e = Engine(facts, [Rule("ok", ("shape", "quality"))], ("x", "y"))
        e.update(add=["a", "b"])
        self.assertEqual(e.verdict("ok"), "unknown")
        self.assertEqual(e.missing("ok", "x", ["c", "d"]), (("d",),))
        self.assertEqual(e.missing("ok", "y", ["c", "d"]), (("c",),))
        self.assertEqual(e.active, {"a", "b"})
        e.update(add=["c", "d"])
        self.assertEqual(e.verdict("ok"), "supported")

    def test_hypothetical_conflict_cannot_propose_false_support(self):
        e = Engine(
            [Fact("bad", "x"), Fact("ok", "y")],
            [Rule("accept", ("x",)), Rule("!accept", ("x",)), Rule("accept", ("y",))],
        )
        self.assertEqual(e.missing("accept", "default", ("bad", "ok")), (("ok",),))
        self.assertEqual(e.verdict("accept"), "unknown")
        self.assertEqual(e.epoch, 0)

    def test_only_current_justification_survives(self):
        e = Engine([Fact("a", "test"), Fact("b", "test")], [Rule("done", ("test",))])
        e.update(add=["a"])
        report = e.update(add=["b"], remove=["a"])
        self.assertEqual(report["visited"], 1)
        self.assertEqual(report["changed"], [])
        self.assertEqual(e.supports("done", "default"), (("b",),))
        self.assertEqual(e.update(add=["b"])["epoch"], 2)

    def test_cycle_and_disputed_premise(self):
        e = Engine(
            [Fact("a", "a"), Fact("opp", "!a"), Fact("b", "b")],
            [Rule("b", ("a",)), Rule("a", ("b",)), Rule("pass", ("b",))],
        )
        e.update(add=("a", "opp"))
        self.assertEqual(e.status("a", "default"), "conflict")
        self.assertEqual(e.status("pass", "default"), "supported")
        self.assertEqual(e.verdict("pass"), "review")
        e.update(add=["b"])
        self.assertEqual(e.verdict("pass"), "supported")
        e.update(remove=["a", "b"])
        self.assertEqual(e.verdict("pass"), "unknown")
        self.assertEqual(e.verdict("a"), "refuted")

    def test_scope_and_atomic_delta(self):
        with self.assertRaises(ValueError):
            Engine([Fact("k", "a", ("x",))], [], ("v",))
        e = Engine([Fact("a", "b")], [])
        with self.assertRaises(ValueError):
            e.update(add=["a", "invalid"])
        self.assertEqual(e.epoch, 0)
        self.assertFalse(e.active)

    def test_explanation_limit(self):
        facts = [Fact(f"{i}{j}", str(i)) for i in range(3) for j in range(2)]
        e = Engine(facts, [Rule("pass", ("0", "1", "2"))], limit=4)
        e.update(add=[f.key for f in facts])
        self.assertEqual(e.status("pass", "default"), "supported")
        with self.assertRaises(SupportLimit):
            e.supports("pass", "default")
        self.assertEqual(e.verdict("pass"), "review")

    def test_truth_and_proof_oracles(self):
        rng = Random(220)
        atoms = ("a", "b", "c", "d", "e", "!c")
        worlds = ("A", "B")
        choices = [worlds, ("A",), ("B",)]
        for _ in range(40):
            rules = [
                Rule(rng.choice(atoms), tuple(rng.sample(atoms, rng.randrange(1, 4))))
                for _ in range(10)
            ]
            facts = [
                Fact(str(i), rng.choice(atoms), rng.choice(choices)) for i in range(6)
            ]
            e = Engine(facts, rules, worlds)
            keys = tuple(f.key for f in facts)
            for _ in range(12):
                active = set(rng.sample(keys, rng.randrange(7)))
                e.update(add=active, remove=e.active - active)
                for w in worlds:
                    truth = closure(facts, rules, active, w)
                    self.assertEqual(
                        truth, {k for k, v in e.truth.items() if v & e.bits[w]}
                    )
            e.update(add=keys)
            for w in worlds:
                expected = {a: [] for a in atoms}
                for group in subsets(keys):
                    for a in closure(facts, rules, group, w):
                        if not any(prev <= group for prev in expected[a]):
                            expected[a].append(group)
                for atom, proofs in expected.items():
                    self.assertEqual(
                        {frozenset(t) for t in e.supports(atom, w)},
                        set(map(frozenset, proofs)),
                    )
                    if not proofs:
                        continue
                    all_cuts = [s for s in subsets(keys) if all(s & p for p in proofs)]
                    self.assertEqual(
                        set(map(frozenset, e.challenge(atom, w))),
                        {frozenset(c) for c in all_cuts if len(c) == len(all_cuts[0])},
                    )

    def test_refuse_ambiguous_observation(self):
        e = Engine([Fact("x", "go", ("a",)), Fact("y", "!go", ("b",))], [], ("a", "b"))
        e.update(add=["x", "y"])
        self.assertEqual(e.verdict("go"), "conflict")
        questions = {
            "imprecise": (1, {"a": {"blue", "missing"}, "b": {"red", "missing"}})
        }
        self.assertIsNone(e.ask("go", questions))
        questions["direct"] = (4, {"a": {"blue"}, "b": {"red"}})
        questions["cheaper"] = (3, {"a": {"a"}, "b": {"b"}})
        self.assertEqual(e.ask("go", questions), "cheaper")
        self.assertEqual(e.epoch, 1)
        self.assertEqual(e.verdict("go"), "conflict")

    def test_study_smoke(self):
        out = pilot()
        self.assertEqual(out["shared"]["minimum"], 1)
        self.assertEqual(out["separate"]["minimum"], 9)
        self.assertEqual(out["two_bits"]["one_bit_sufficient"], 4)
        self.assertEqual(stream(n=4, rounds=5)["decisions"], 20)

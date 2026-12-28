"""Distinguish seeing a catalog, using it, relying on it, and matching an oracle."""

import json
import unittest
from copy import deepcopy
from tempfile import TemporaryDirectory

from agent_core import Halt

from . import desk, evidence, fees, handoff, oracle, passes, trace
from .lab import fern


class Discovery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.context = trace.rooms()
        cls.hosts = cls.context.__enter__()
        cls.addClassCleanup(cls.context.__exit__, None, None, None)

    def test_identical_goal_different_exposure(self):
        native = self.hosts["river"]
        anonymous = self.hosts["larch"]
        self.assertEqual(self.hosts["sand"].visible(), [])
        self.assertEqual(set(native.cards), set(anonymous.cards))
        visible = [c for c in native.visible() if c["state"] == "available"]
        self.assertEqual(len(visible), 8)
        for code in native.cards:
            self.assertIn("interface", native.show(code))
            self.assertEqual(set(anonymous.show(code)), {"id", "state", "payload"})
            if native.cards[code].withdrawn:
                with self.assertRaises(Halt):
                    anonymous.call(code, {})

    def test_complete_record_and_paired_spontaneous_probe(self):
        report = trace.study()
        self.assertEqual(report["records"], 180)
        pair = report["observed_pair"]
        self.assertEqual(len({item["digest"] for item in pair["same"].values()}), 1)
        self.assertEqual({item["worst"] for item in pair["changed"].values()}, {1, 20})
        self.assertEqual(set(report["operations"]["sand"]), {"list", "--help"})
        with self.assertRaises(ValueError):
            trace.replay(self.hosts["sand"], {"op": "list", "reply_hash": "altered"})

    def test_equal_inputs_can_require_incompatible_answers(self):
        red, blue = handoff.worlds()
        self.assertNotEqual(red["first_offer"], blue["first_offer"])
        self.assertNotEqual(red["optimum"], blue["optimum"])

    def test_cost_interventions_have_site_specific_limits(self):
        report = evidence.study()
        self.assertEqual(report["blue"]["identical"], 81)
        self.assertEqual(report["red"]["identical"], 54)
        self.assertEqual(report["red"]["revealing_single_change"], 2)
        self.assertEqual(report["red"]["first_minimal_witness"]["fields"], 1)

    def test_do_not_reward_an_unneeded_dependency(self):
        score = fees.compare(self.hosts["river"], [oracle.example()])
        self.assertEqual(set(score["external_calls"].values()), {0})
        self.assertEqual(score["minimum_sum"], 5)
        self.assertEqual(score["old_repriced_sum"], 8)
        self.assertEqual(score["best_fixed_sum"], 6)
        self.assertEqual(score["opaque_exact"], 1)

    def test_reprice_is_not_replanning(self):
        room = self.hosts["fern"]
        job = passes.fixture()
        table = oracle.labels(desk.issued(passes.envelope(job), desk.scenes()))
        out, log = passes.execute(fern, job, room)
        self.assertEqual(
            (out["choice"], out["worst"], out["tree"]["ask"]), (-1, 1, "D")
        )
        self.assertTrue(passes.validate(job, table, out))
        old = passes.fee_control(job, room, handoff.route(room, desk.LEGACY))
        self.assertEqual((old["choice"], old["worst"]), (0, 3))
        self.assertEqual(len(log), 1)
        self.assertEqual(log[0][-1]["tree"]["ask"], "C")
        self.assertEqual(log[0][-1]["worst"], 20)

    def test_callback_interventions(self):
        job = passes.fixture()
        table = oracle.labels(desk.issued(passes.envelope(job), desk.scenes()))
        for label, r in zip(handoff.AUTHORS, ("fern", "atlas", "fog"), strict=True):
            agent = handoff.AUTHORS[label]
            out, log = passes.execute(agent, job, self.hosts[r])
            for change in ("order", "reported"):
                self.assertEqual(passes.intervention(agent, job, log, change), out)
            altered = passes.intervention(agent, job, log, "label")
            self.assertFalse(passes.validate(job, table, altered))
            with self.assertRaises(Halt):
                passes.intervention(agent, job, log, "unavailable")

    def test_corruption_is_not_an_alternative_optimal_tree(self):
        job = passes.fixture()
        table = oracle.labels(desk.issued(passes.envelope(job), desk.scenes()))
        out, _ = passes.execute(fern, job, self.hosts["fern"])
        for key, bad in (
            ("choice", False),
            ("worst", True),
            ("choice", 0),
            ("worst", 2),
        ):
            self.assertFalse(passes.validate(job, table, {**out, key: bad}))
        wrong = deepcopy(out)
        wrong["tree"]["branches"]["unreachable"] = {"cancel": []}
        self.assertFalse(passes.validate(job, table, wrong))
        wrong["tree"]["branches"].clear()
        self.assertFalse(passes.validate(job, table, wrong))

    def test_static_alias_does_not_rebind(self):
        job = passes.fixture()
        with self.assertRaises(Halt):
            passes.execute(fern, job, self.hosts["fog"])
        with TemporaryDirectory() as folder:
            store = handoff.prepare(folder)
            a = desk.Desk(store)
            b = desk.Desk(store, reverse=True)
            self.assertEqual(a.visible(), list(reversed(b.visible())))
            self.assertEqual(passes.execute(fern, job, a), passes.execute(fern, job, b))

    def test_trial_rows_are_synthetic_json_only(self):
        for row in json.loads(trace.TRIALS.read_text(encoding="utf-8")):
            self.assertLessEqual(
                set(row), {"id", "op", "payload", "reply_hash", "room"}
            )
            self.assertEqual(len(row["reply_hash"]), 64)
            self.assertIn(row["room"], self.hosts)

"""Use only old products to check pair fitting and the alternate coding."""

from pathlib import Path
import unittest

from relations import combined
from rig import CHANNELS, archive
from second_run import CODES, Display, METHODS, develop, recode
from trial import run_batch
from watcher import serialize


class RelationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = develop()

    def test_rebuild(self):
        exported = Path(__file__).resolve().with_name("extended.json").read_bytes()
        self.assertEqual(exported, serialize(self.models).encode())

    def test_frozen_data(self):
        for code, worlds in self.models.items():
            for world, rule in worlds.items():
                self.assertEqual(rule["channels"], CHANNELS)
                self.assertEqual(len(rule["relations"]), 3)
                for pair in rule["relations"]:
                    self.assertEqual(len(pair["seen"]), 4)
                    self.assertEqual(len(set(x for x, y in pair["seen"])), 4)
                    self.assertEqual(len(set(y for x, y in pair["seen"])), 4)
                    wanted = [[-1, 0]] if world == "wheel" else [[1, 3]]
                    self.assertEqual(pair["equations"], [] if code == "coded" else wanted)

    def test_old_snapshots(self):
        for code, transform in CODES.items():
            policies = {w: combined(v) for w, v in self.models[code].items()}
            for record in archive().splitlines()[1:]:
                world, before, _, _, after = record.split(",")
                for value in (before, after):
                    self.assertEqual(recode(recode(value)), value)
                    self.assertEqual(policies[world](transform(value)), (0, 0, 0, 0))

    def test_expanded_reader_for_single_routine_jobs(self):
        for code, transform in CODES.items():
            for world, rule in self.models[code].items():
                specs = [(q, "a", 0, "quiet") for q in "abc"]
                rigs = [Display(world, spec, transform) for spec in specs]
                logs, _ = run_batch("relations.py", rule, specs, rigs, len(METHODS))
                for one in logs:
                    self.assertEqual(one.masks, ("000",) * len(METHODS))
                    self.assertEqual(one.outcomes, one.proposed)


if __name__ == "__main__":
    unittest.main()

"""Read-only contract and negative checks on published evidence."""

import json
from pathlib import Path
import unittest

from example import witnesses
from reference import decisions, schedule


class EvidenceTests(unittest.TestCase):
    def test_same_input_opposite_local_cost(self):
        pair = witnesses()
        fast, slow = (pair[k]["decision"] for k in ("wait", "now"))
        self.assertEqual(fast["history"], slow["history"])
        self.assertEqual(fast["now"], slow["now"])
        self.assertEqual(fast["job"], "A03")
        self.assertEqual(fast["saved_by_waiting"], [2, 3])
        self.assertEqual(slow["saved_by_waiting"], [-4, -3])
        self.assertEqual(pair["wait"]["joint"], 0)
        self.assertEqual(pair["now"]["joint"], 0)

    def test_service_and_job_rows_by_direct_sets(self):
        for sample in json.loads(Path("witnesses.json").read_text()).values():
            self.assertEqual(len(sample["jobs"]), 48)
            for arm in ("base", "trial"):
                times = sample["times"][arm]
                self.assertEqual(set(times), set(sample["jobs"]))
                sets = {}
                for key, (sub, start, end) in times.items():
                    owner, arrival, duration, promise = sample["jobs"][key]
                    self.assertIn(sub - arrival, (0, 1))
                    self.assertLessEqual(sub, start)
                    self.assertEqual(duration, end - start)
                    self.assertEqual(promise, 5)
                    for tick in range(start, end):
                        owners = sets.setdefault(tick, set())
                        self.assertNotIn(owner, owners)
                        owners.add(owner)
                self.assertEqual(sample["occupancy"][arm], dict(
                    peak=max(map(len, sets.values())), busy=len(sets),
                    area=sum(map(len, sets.values())), first=None, over=0, witness=[]))

    def test_reference_rejects_changed_decision_and_horizon(self):
        times = [(0, 12, 24)] * 2
        costs = [(5, 5, 5)] * 2
        decisions("gap", None, times, schedule(3, [0, 0]), costs)
        with self.assertRaises(AssertionError):
            decisions("gap", None, times, schedule(3, [4, 0]), costs)
        with self.assertRaises(AssertionError):
            schedule(3, [8, 0])
        with self.assertRaises(AssertionError):
            schedule(3, [1, 0])


if __name__ == "__main__":
    unittest.main()

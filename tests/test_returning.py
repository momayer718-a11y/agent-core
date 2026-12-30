"""A previous excursion can outlive a single apparently normal reading."""

import unittest
from itertools import product

from corework.guard import Guard
from corework.returning import ReturnGuard


def ref():
    data = [{"tick": 0, "query": None, "values": {"a": 20, "b": 20}}]
    for x in (9, 14, 10, 17, 8, 18):
        data.append(
            {
                "tick": len(data),
                "query": "west",
                "values": {"a": x, "b": data[-1]["values"]["b"]},
            }
        )
        data.append({"tick": len(data), "query": "east", "values": {"a": x, "b": x}})
    return {"samples": data}


def read(t, x, y=8):
    return [
        {"source": k, "value": v, "tick": t - 1, "seen": t - 1}
        for k, v in zip("ab", (x, y))
        if v is not None
    ]


def results(frame):
    return {r["query"]: r["state"] for r in frame["rows"]}


class ConfirmReturn(unittest.TestCase):
    def test_thresholds_and_history(self):
        r = ReturnGuard(ref())
        self.assertEqual(
            r.info["return_levels"]["a"],
            {"low": 8, "high": 20, "rise_to": 14, "fall_to": 10, "rises": 3, "falls": 3},
        )
        issue = r.scan(read(1, 3), 1)
        issue["waiting_for_return"]["a"]["threshold"] = 1
        x = r.scan(read(2, 8), 2)
        self.assertEqual(results(x), {"west": "hold", "east": "pass"})
        self.assertEqual(x["waiting_for_return"]["a"]["threshold"], 14)
        self.assertEqual(x["details"]["west"]["kind"], "return_pending")
        self.assertEqual(results(Guard(ref()).scan(read(2, 8), 2))["west"], "pass")
        with self.assertRaises(ValueError):
            r.scan(read(2, 14), 2)
        self.assertEqual(results(r.scan(read(3, 14), 3))["west"], "pass")

    def test_crossing_both_sides_and_missing(self):
        r = ReturnGuard(ref())
        sequence = [1, 21, None, 19, 10, 7, None, 13, 14]
        states = [results(r.scan(read(t, n), t))["west"] for t, n in enumerate(sequence, 1)]
        self.assertEqual(
            states,
            ["hold", "hold", "unknown", "hold", "pass", "hold", "unknown", "hold", "pass"],
        )

    def test_never_forget_on_expired_or_future_record(self):
        r = ReturnGuard(ref())
        r.scan(read(1, 1), 1)
        later = read(4, 14)
        f = r.scan(read(1, 15) + later, 3)
        self.assertEqual(results(f)["west"], "unknown")
        self.assertIn("a", f["waiting_for_return"])
        self.assertNotIn("a", r.scan(later, 4)["waiting_for_return"])

    def test_three_turns_and_separation_required(self):
        short = {"samples": ref()["samples"][:5]}
        self.assertFalse(ReturnGuard(short).info["return_levels"])
        broken = ref()
        for j in (3, 4):
            broken["samples"][j]["values"]["a"] = 7
        self.assertNotIn("a", ReturnGuard(broken).info["return_levels"])
        separated = ref()
        for j in (3, 4):
            separated["samples"][j]["values"]["a"] = 10
        self.assertNotIn("a", ReturnGuard(separated).info["return_levels"])

    def test_history_of_alternative_paths_is_not_inferred(self):
        x = ref()
        for row in x["samples"]:
            row.pop("query")
        x.update(targets=["x"], groups={"x": ["a", "b"]}, ways={"x": []})
        with self.assertRaises(ValueError):
            ReturnGuard(x)

    def test_every_three_reading_sequence(self):
        r = ReturnGuard(ref())
        model = {
            "clear": set(range(8, 21)),
            "low": set(range(14, 21)),
            "high": set(range(8, 11)),
        }
        for seq in product([0, 8, 10, 11, 13, 14, 20, 21], repeat=3):
            guard = ReturnGuard(ref())
            state = "clear"
            for i, x in enumerate(seq, 1):
                state = (
                    "clear"
                    if x in model[state]
                    else "low"
                    if x < 8
                    else "high"
                    if x > 20
                    else state
                )
                self.assertEqual(
                    results(guard.scan(read(i, x), i))["west"] == "pass", state == "clear"
                )
        self.assertIsInstance(r.info["return_levels"], dict)

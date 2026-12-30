"""Run with python -B -m unittest -v test_decisionlog."""

import copy
import itertools
import unittest

from corework.decisionlog import replay


def prediction(key="X", tick=0, **changes):
    return {"op": "predict", "id": key, "tick": tick, "query": "task.7",
            "version": "a" * 64, "input": "0b" * 32,
            "proposal": "idle", "hold": False} | changes


def feedback(key="X", tick=0, outcome="busy"):
    return {"op": "observe", "id": key, "tick": tick, "outcome": outcome}


def _spec(events):
    """Whole-word test for the short two-ID alphabet, independent of a replay scan."""
    times = [event["tick"] for event in events]
    if times != sorted(times):
        return None
    for key in ("A", "B"):
        ops = [event["op"] for event in events if event["id"] == key]
        if ops not in ([], ["predict"], ["predict", "observe"]):
            return None
    rows = []
    for p in events:
        if p["op"] == "predict":
            o = next((e for e in events if e["id"] == p["id"] and e["op"] == "observe"), {})
            rows.append(dict(p, outcome=o.get("outcome"), observed=o.get("tick")))
    return rows


def exhaustive():
    """Return case counts and fail on a single acceptance or output mismatch."""
    alphabet = [fn(key, tick) for fn in (prediction, feedback) for key in "AB" for tick in (0, 1)]
    counts = {"accepted": 0, "rejected": 0}
    for length in range(6):
        for seq in itertools.product(alphabet, repeat=length):
            expected = _spec(seq)
            try:
                result = replay(list(seq))
            except ValueError:
                if expected is not None:
                    raise
                counts["rejected"] += 1
            else:
                if expected is None or result != expected:
                    raise AssertionError((seq, expected, result))
                counts["accepted"] += 1
    return counts


class ReplayTests(unittest.TestCase):
    def test_empty_and_unanswered(self):
        self.assertEqual(replay([]), [])
        for hold, proposal in itertools.product((False, True), (None, "C")):
            p = prediction(hold=hold, proposal=proposal)
            self.assertEqual(replay([p]), [dict(p, outcome=None, observed=None)])
            self.assertEqual(replay([p, feedback()]), [dict(p, outcome="busy", observed=0)])

    def test_late_cross_version_same_tick_and_nonlexical_order(self):
        a = prediction("z", 2)
        b = prediction("Z", 2, version="9"*64, proposal=None, hold=True)
        c = prediction("0", 4)
        events = [a, b, feedback("Z", 2), c, feedback("z", 10**50, "idle")]
        self.assertEqual(replay(events), [
            dict(a, outcome="idle", observed=10**50),
            dict(b, outcome="busy", observed=2),
            dict(c, outcome=None, observed=None),
        ])

    def test_fresh_outputs_even_without_feedback(self):
        events = [prediction(), prediction("Y"), feedback()]
        before = copy.deepcopy(events)
        out = replay(events)
        self.assertEqual(events, before)
        out[0]["proposal"] = "changed"
        out[1].clear()
        self.assertEqual(events, before)
        self.assertEqual(replay(events)[0]["proposal"], "idle")
        with self.assertRaises(ValueError):
            replay(events + [feedback("Y"), feedback()])
        self.assertEqual(events, before)

    def test_boundaries_and_arbitrary_field_order(self):
        key = "0._-" + "a"*60
        p = prediction(key, query="A", proposal=key, version="abcdef01"*8)
        self.assertEqual(replay([dict(reversed(list(p.items()))), feedback(key, 0, key)]),
                         [dict(p, outcome=key, observed=0)])

    def test_timing(self):
        for bad in (-1, True, False, 0.0, "1", [], {}, None):
            with self.assertRaises(ValueError):
                replay([prediction(tick=bad)])
            with self.assertRaises(ValueError):
                replay([prediction(), feedback(tick=bad)])
        for stream in ([prediction(tick=2), feedback(tick=1)],
                       [prediction(), feedback(tick=3), prediction("Y", 2)],
                       [prediction("A", 1), prediction("B", 0)]):
            with self.assertRaises(ValueError):
                replay(stream)

    def test_reject_impossible_pairs_and_duplicate_zero(self):
        p = prediction()
        o = feedback()
        for stream in ([o], [o, p], [p, feedback("Y")], [p, p], [p, o, o],
                       [p, o, feedback(tick=2, outcome="idle")],
                       [p, o, prediction(version="c"*64)], [p, dict(p, hold=True)]):
            with self.assertRaises(ValueError):
                replay(stream)

    def test_exact_shapes(self):
        for stream in ((), {}, None, True, 1, "bad", [None], [[]], [()], ["predict"], [{}]):
            with self.assertRaises(ValueError):
                replay(stream)
        for prefix, row in (([], prediction()), ([prediction()], feedback())):
            for key in row:
                with self.assertRaises(ValueError):
                    replay(prefix + [{k: v for k, v in row.items() if k != key}])
            for edit in ({"extra": 0}, {0: "label"}, {"op": "Predict"}, {"op": []},
                         {"op": {}}, {"op": None}, {"op": "observe "}, {"op": "reset"}):
                with self.assertRaises(ValueError):
                    replay(prefix + [row | edit])

    def test_id_validation(self):
        for bad in ("", "A\n", "到", " A", ".a", "-a", "_a", "a"*65, "a/b",
                    "a\0", "K", 0, True, False, [], {}, b"x"):
            for field in ("id", "query", "proposal"):
                with self.assertRaises(ValueError):
                    replay([prediction() | {field: bad}])
            for field in ("id", "outcome"):
                with self.assertRaises(ValueError):
                    replay([prediction(), feedback() | {field: bad}])
        for field in ("id", "query"):
            with self.assertRaises(ValueError):
                replay([prediction() | {field: None}])
        with self.assertRaises(ValueError):
            replay([prediction(), feedback(outcome=None)])

    def test_digest_and_hold(self):
        for bad in ("", "f"*63, "a"*65, "A"*64, "x"*64, "0"*64+"\n", "０"*64,
                    b"0"*64, None, 1, False, [], {}):
            for field in ("version", "input"):
                with self.assertRaises(ValueError):
                    replay([prediction() | {field: bad}])
        for bad in (None, 0, 1, [], {}, "true", 1.0):
            with self.assertRaises(ValueError):
                replay([prediction(hold=bad)])

    def test_valid_prefixes_never_change_predictions(self):
        events = [prediction("L"), prediction("R"), feedback("R"), feedback("L", 1)]
        for i in range(len(events)+1):
            output = replay(events[:i])
            self.assertEqual([{k: v for k, v in r.items() if k not in ("observed", "outcome")}
                              for r in output], events[:min(i, 2)])

    def test_reverse_large(self):
        n = 20000
        stream = [prediction(str(i), i) for i in range(n)]
        stream += [feedback(str(i), 2*n-i) for i in reversed(range(n))]
        rows = replay(stream)
        self.assertEqual(len(rows), n)
        self.assertTrue(all(row["id"] == str(i) and row["observed"] == 2*n-i
                            for i, row in enumerate(rows)))

    def test_exhaustive(self):
        counts = exhaustive()
        # Valid operation words by length: 1, 2, 4, 6, 6, 0. For each
        # length k, there are k+1 nondecreasing binary tick assignments.
        self.assertEqual(counts, {"accepted": 71, "rejected": 37378})


if __name__ == "__main__":
    unittest.main()

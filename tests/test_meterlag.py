"""Enumerate actual, independent readout delays, including missing readings."""

import itertools
import json
import random
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from corework.cli import main
from corework.trace import describe, trace
from corework.tracebook import extend_trace, inspect_trace, open_trace
from tests.test_trace import case, closed, event


def slow(takes, returns, bounds, through, cap):
    def possible(d):
        ways = []
        for when in takes:
            edges = set()
            for lag in range(d + 1):
                for t in range(when + bounds[0], when + bounds[1] + 1):
                    if t + lag > through:
                        edges.add(None)
                    edges.update(k for k, r in enumerate(returns) if r == t + lag)
            ways.append(edges)
        for choices in itertools.product(*ways):
            nonempty = [v for v in choices if v is not None]
            if len(nonempty) == len(set(nonempty)):
                return True
        return False

    return next((i for i in range(cap + 1) if possible(i)), None)


def departure(external):
    return closed(
        84,
        event("take", "job", external),
        event("release", "x", 69, "A"),
        event("release", "y", 64, "B"),
        windows={"A": [4, 7], "B": [4, 7]},
    )


class LagTests(unittest.TestCase):
    def test_early_release_and_late_release_are_asymmetric(self):
        late = trace(departure(59), 85, max_lag=8)
        self.assertEqual(late["fixed"]["sources"], ["B"])
        loose = late["lag_check"]
        self.assertFalse(loose["survives"])
        self.assertEqual(loose["sources"], ["A", "B"])
        self.assertEqual(loose["first_addition"], 3)
        self.assertEqual(
            loose["by_source"]["A"]["example"]["job"],
            dict(
                release="x",
                observed=True,
                meter_tick=69,
                possible_return_tick=66,
                possible_lag=3,
            ),
        )
        self.assertTrue(trace(departure(59), 85, max_lag=2)["lag_check"]["survives"])
        prior = trace(departure(64), 85, max_lag=8)
        self.assertTrue(prior["lag_check"]["survives"])
        self.assertIsNone(prior["lag_check"]["first_addition"])
        self.assertIn("仍然唯一", describe(prior))
        self.assertIn("最少须允许 3 拍", describe(late))

    def test_extending_a_seal_creates_unknowns_not_extra_receipts(self):
        data = closed(4, event("take", "p", 2), event("release", "r", 3, "A"))
        self.assertTrue(trace(data, 5, max_lag=0)["lag_check"]["survives"])
        result = trace(data, 5, max_lag=1)
        state = result["lag_check"]
        self.assertFalse(state["complete"])
        self.assertFalse(state["survives"])
        self.assertEqual(state["state"], "incomplete")
        self.assertEqual(state["first_addition"], 1)
        possible = state["by_source"]["B"]["example"]["p"]
        self.assertEqual(
            possible,
            dict(
                release=None,
                observed=False,
                meter_tick=5,
                possible_return_tick=4,
                possible_lag=1,
            ),
        )
        self.assertIn("例子含未到读数", describe(result))

    def test_ambiguity_and_conflict_cannot_self_promote(self):
        data = closed(20, event("take", "p", 2), event("release", "a", 7, "A"))
        result = trace(data, 21, max_lag=4)
        self.assertEqual(result["fixed"]["state"], "conflict")
        self.assertEqual(result["lag_check"]["state"], "unique")
        self.assertFalse(result["lag_check"]["survives"])
        self.assertEqual(trace(case(), 0, max_lag=0)["lag_check"]["state"], "empty")

    def test_bad_and_large_allowance(self):
        data = departure(59)
        for val in (True, -1, 1.25, [], 2**63, 2**63 - 60):
            with self.assertRaises(ValueError):
                trace(data, 85, max_lag=val)
        huge = 2**55
        far = closed(huge + 3, event("take", "q", 1), event("release", "r", huge, "A"))
        check = trace(far, huge + 4, max_lag=huge)["lag_check"]
        self.assertEqual(check["first_addition"], huge - 3)

    def test_complete_and_partial_cases_against_lag_enumeration(self):
        rng = random.Random(4832)
        for idx in range(540):
            times = [rng.randrange(4) for _ in range(1 + idx % 3)]
            actual = {k: [rng.randrange(9) for _ in range(rng.randrange(4))] for k in "AB"}
            limits = {k: sorted([rng.randrange(4), rng.randrange(4)]) for k in "AB"}
            marks = {k: rng.choice((1, 4, 7, 11, 11)) for k in "AB"}
            data = case(
                *(event("take", f"q{i}", t) for i, t in enumerate(times)),
                *(
                    event("release", k + str(i), v, k)
                    for k, items in actual.items()
                    for i, v in enumerate(items)
                ),
                *(event("seal", "s" + k, v, k, seen=11) for k, v in marks.items()),
                event("close", "done", 11),
                windows=limits,
            )
            d = idx % 5
            reference = {k: slow(times, actual[k], limits[k], marks[k], d) for k in "AB"}
            got = trace(data, 12, max_lag=d)
            result = got.pop("lag_check")
            self.assertEqual(got, trace(data, 12))
            self.assertEqual(
                result["sources"], [k for k, t in reference.items() if t is not None]
            )
            for src, entry in result["by_source"].items():
                self.assertEqual(reference[src], entry["min_lag"])
                seen = set()
                for key, stamp in entry["example"].items():
                    when = got["visible"]["takes"][key]
                    real = stamp["possible_return_tick"]
                    self.assertTrue(limits[src][0] <= real - when <= limits[src][1])
                    self.assertTrue(
                        0
                        <= stamp["meter_tick"] - real
                        == stamp["possible_lag"]
                        <= entry["min_lag"]
                    )
                    if stamp["observed"]:
                        self.assertNotIn(stamp["release"], seen)
                        seen.add(stamp["release"])
                        self.assertEqual(
                            got["visible"]["releases"][stamp["release"]],
                            [src, stamp["meter_tick"]],
                        )
                    else:
                        self.assertIsNone(stamp["release"])
                        self.assertGreater(stamp["meter_tick"], marks[src])

    def test_read_only_replay_and_cli(self):
        data = departure(59)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            book = root / "book"
            a = open_trace(book, data["windows"])
            b = extend_trace(book, a["checkpoint"], data["events"], 85)
            prior = inspect_trace(book)
            current = inspect_trace(book, cut=85, check=b["checkpoint"], max_lag=8)
            self.assertFalse(current["view"]["lag_check"]["survives"])
            self.assertEqual(inspect_trace(book), prior)
            path = root / "data"
            path.write_text(json.dumps(data))
            for args in [
                ["trace", str(path), "--before", "85"],
                ["audit-trace", str(book), "--check", b["checkpoint"]],
            ]:
                out = StringIO()
                with redirect_stdout(out):
                    self.assertEqual(main(args + ["--max-lag", "8", "--text"]), 0)
                self.assertIn("最少须允许 3 拍", out.getvalue())
            self.assertEqual(inspect_trace(book), prior)

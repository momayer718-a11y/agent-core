"""Independent acceptance tests for the synthetic target."""

import json
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path

if __package__:
    from .replica import Target
else:
    from replica import Target


def configuration(**changes):
    return {
        "slot": "slot ' ?",
        "digest": "digest; --",
        "key": "key ' ;",
        "revision": 1,
        "initial": "dropped",
        "delay": 0,
        "lag": 0,
        "audit": True,
        "keyed": False,
        "lose_retry": False,
        "stale": False,
    } | changes


class TargetTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(dir=Path(__file__).parent)
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.path = self.directory / "target.db"

    def check_state(self, target, tick, retries, commits, pending):
        observed = target.snapshot()
        expected = {
            "tick": tick,
            "retries": retries,
            "commits": commits,
            "pending": pending,
        }
        self.assertEqual(
            json.dumps(observed, sort_keys=True), json.dumps(expected, sort_keys=True)
        )
        self.assertEqual(target.snapshot(), expected)

    def test_visibility_boundary_and_audit(self):
        target = Target(self.path, configuration(initial="applied", lag=3, stale=True))
        self.check_state(target, 0, 0, [0], False)
        self.assertEqual(target.step("lookup"), "older")
        self.assertEqual(target.step("audit"), "applied")
        self.assertEqual(target.step("lookup"), "exact")
        self.check_state(target, 3, 0, [0], False)

    def test_earlier_visible_commit_survives_invisible_retry(self):
        target = Target(self.path, configuration(initial="applied", lag=2, stale=True))
        self.assertEqual(target.step("retry"), "accepted")
        self.assertEqual(target.step("lookup"), "exact")
        self.check_state(target, 2, 1, [0, 1], False)

    def test_absent_intent_and_lost_acknowledgment(self):
        target = Target(self.path, configuration(lag=2, keyed=True, lose_retry=True))
        self.assertEqual(target.step("audit"), "rejected")
        self.assertEqual(target.step("lookup"), "empty")
        self.assertEqual(target.step("retry"), "timeout")
        self.assertEqual(target.step("lookup"), "empty")
        self.assertEqual(target.step("lookup"), "exact")
        self.assertEqual(target.step("retry"), "accepted")
        self.check_state(target, 6, 2, [3], False)

    def test_pending_observations(self):
        target = Target(self.path, configuration(initial="pending", delay=3, lag=2))
        self.assertEqual(target.step("audit"), "open")
        self.assertEqual(target.step("wait"), "waited")
        self.assertEqual(target.step("audit"), "applied")
        self.assertEqual(target.step("lookup"), "empty")
        self.assertEqual(target.step("lookup"), "exact")
        self.check_state(target, 5, 0, [3], False)

    def test_settlement_precedes_every_action(self):
        for action, response in (
            ("lookup", "exact"),
            ("audit", "applied"),
            ("retry", "accepted"),
            ("wait", "waited"),
        ):
            with self.subTest(action=action):
                target = Target(
                    self.directory / action, configuration(initial="pending", delay=1)
                )
                self.assertEqual(target.step(action), response)
                self.check_state(
                    target,
                    1,
                    int(action == "retry"),
                    [1, 1] if action == "retry" else [1],
                    False,
                )

    def test_commit_orderings(self):
        # All attempts are at ticks 2 and 4. The original can arrive before,
        # during, between or after them. These are direct event schedules.
        cases = (
            ("applied", 0, [0, 2, 4]),
            ("dropped", 0, [2, 4]),
            ("pending", 1, [1, 2, 4]),
            ("pending", 2, [2, 2, 4]),
            ("pending", 3, [2, 3, 4]),
            ("pending", 4, [2, 4, 4]),
            ("pending", 5, [2, 4, 5]),
        )
        for i, (
            (initial, delay, schedule),
            keyed,
            lose_retry,
            stale,
            audit,
        ) in enumerate(
            product(cases, (False, True), (False, True), (False, True), (False, True))
        ):
            cfg = configuration(
                initial=initial,
                delay=delay,
                lag=20,
                keyed=keyed,
                stale=stale,
                lose_retry=lose_retry,
                audit=audit,
            )
            with self.subTest(config=cfg):
                path = self.directory / str(i)
                target = Target(path, cfg)
                self.assertEqual(target.step("lookup"), "older" if stale else "empty")
                self.assertEqual(
                    target.step("retry"), "timeout" if lose_retry else "accepted"
                )
                self.assertEqual(
                    target.step("audit"), "applied" if audit else "unavailable"
                )
                resumed = Target(path, cfg)
                self.assertEqual(resumed.step("retry"), "accepted")
                expected = schedule[:1] if keyed else schedule
                self.check_state(
                    target, 4, 2, [t for t in expected if t <= 4], delay > 4
                )
                before = resumed.finish()
                self.assertEqual(before, target.finish())
                self.check_state(target, max(4, delay), 2, expected, False)

    def test_invalid_step_does_not_settle_and_abandonment_does(self):
        cfg = configuration(initial="pending", delay=1, audit=False)
        target = Target(self.path, cfg)
        for invalid in ("", "finish", "RETRY", [], None, 1):
            with self.subTest(action=invalid):
                with self.assertRaises(ValueError):
                    target.step(invalid)
                self.check_state(target, 0, 0, [], True)
        self.assertEqual(
            target.finish(), {"tick": 1, "retries": 0, "commits": [1], "pending": False}
        )
        self.assertEqual(Target(self.path, cfg).step("audit"), "unavailable")
        self.check_state(target, 2, 0, [1], False)

    def test_resume_and_configuration_binding(self):
        cfg = configuration(initial="pending", delay=9, lose_retry=True)
        target = Target(self.path, cfg)
        self.assertEqual(target.step("retry"), "timeout")
        changed = {
            "slot": "other",
            "key": "other",
            "digest": "other",
            "revision": 2,
            "initial": "applied",
            "delay": 10,
            "lag": 1,
            "audit": False,
            "keyed": True,
            "lose_retry": False,
            "stale": True,
        }
        for key, value in changed.items():
            with self.subTest(key=key):
                with self.assertRaises(ValueError):
                    Target(self.path, cfg | {key: value})
                self.check_state(target, 1, 1, [1], True)
        resumed = Target(self.path, dict(reversed(cfg.items())))
        cfg["keyed"] = True
        self.assertEqual(resumed.step("retry"), "accepted")
        saved = target.snapshot()
        saved["commits"].clear()
        self.check_state(target, 2, 2, [1, 2], True)
        self.check_state(resumed, 2, 2, [1, 2], True)

    def test_invalid_configuration(self):
        invalid = [
            None,
            {},
            configuration(extra=True),
            configuration(initial="pending"),
            configuration(initial="unknown"),
            configuration(revision=0),
            configuration(delay=-1),
            configuration(lag=-1),
        ]
        for field in ("slot", "digest", "key"):
            invalid.extend(configuration(**{field: v}) for v in ("", None, 3))
        for field in ("revision", "delay", "lag"):
            invalid.extend(configuration(**{field: v}) for v in (True, 1.5, "2"))
        for field in ("audit", "keyed", "lose_retry", "stale"):
            invalid.append(configuration(**{field: 1}))
        for cfg in invalid:
            with self.subTest(config=cfg), self.assertRaises(ValueError):
                Target(self.path, cfg)
        self.assertFalse(self.path.exists())

    def test_large_values_and_separate_targets(self):
        limit = 2**70
        cfg = configuration(
            initial="pending", delay=limit, lag=1, revision=limit, stale=True
        )
        a = Target(self.path, cfg)
        b = Target(self.directory / "other", cfg)
        self.assertEqual(
            a.finish(),
            {"tick": limit, "retries": 0, "commits": [limit], "pending": False},
        )
        self.assertEqual(a.step("lookup"), "exact")
        self.check_state(b, 0, 0, [], True)

    def test_concurrent_retries_are_serialized(self):
        cfg = configuration(initial="pending", delay=4, keyed=True, lose_retry=True)
        targets = [Target(self.path, cfg) for _ in range(8)]
        with ThreadPoolExecutor(max_workers=4) as pool:
            receipts = list(pool.map(lambda t: t.step("retry"), targets))
        self.assertCountEqual(receipts, ["timeout"] + ["accepted"] * 7)
        self.check_state(targets[0], 8, 8, [1], False)


if __name__ == "__main__":
    unittest.main()

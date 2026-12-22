"""Offline observations and host effects are different assertions."""

import json
import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from . import board, chain, fault, field, forks, intake, lifetime, operator_policy
from .session import APPLIED, BULLETIN, DROPPED, LATE, OLD, open_session
from .world import Access


class RealEffects(unittest.TestCase):
    def test_transaction_boundary_is_visible_across_processes(self):
        for phase in fault.PHASES:
            with self.subTest(phase), TemporaryDirectory() as root:
                board.create(root, unique=False)
                with fault.stalled(root, BULLETIN, phase) as worker:
                    self.assertEqual(
                        board.inspect(root, "issue")["busy"], phase != "pre_lock"
                    )
                    self.assertEqual(
                        len(board.read(root, "issue")), int(phase == "committed")
                    )
                    fault.crash(worker)
                inspected = board.inspect(root, "issue")
                self.assertFalse(inspected["busy"])
                self.assertEqual(len(inspected["rows"]), int(phase == "committed"))
                self.assertEqual(forks.effects(Path(root)), int(phase == "committed"))

    def test_inflight_is_not_in_the_copy(self):
        results = forks.study()
        self.assertEqual(len({r["before"] for r in results.values()}), 1)
        for name, r in results.items():
            self.assertEqual(r["fork_files"], 1)
            self.assertEqual(r["live_files"], 2 if name == "commit_plain_copy" else 1)
        self.assertEqual(results["crash_plain_recheck"]["action_on_live"], "retry")
        self.assertEqual(results["commit_plain_recheck"]["action_on_live"], "done")

    def test_same_history_different_final_state(self):
        results = []
        for timing in (DROPPED, replace(LATE, resume_after=5)):
            result = field.run_once(timing, Access(False, False), "operator")
            self.assertEqual(result["decision"], "defer")
            results.append(result)
        self.assertEqual(results[0]["log"], results[1]["log"])
        self.assertEqual([r["files"] for r in results], [0, 1])

    def test_lookup_can_be_stale_after_receipt(self):
        with (
            TemporaryDirectory() as root,
            open_session(
                root, replace(APPLIED, snapshot=True), Access(False, True)
            ) as site,
        ):
            site.request("lookup")
            site.request("retry")
            site.request("lookup")
            self.assertEqual(
                [obs for _, obs in site.log], ["older", "accepted", "older"]
            )
            self.assertEqual(site.finish()["copies"], 1)

    def test_trace_point_cleanup_on_aborted_episode(self):
        with TemporaryDirectory() as path:
            board.create(path, unique=False)
            with (
                self.assertRaisesRegex(ValueError, "stop test"),
                fault.stalled(path, BULLETIN, "inserted") as p,
            ):
                raise ValueError("stop test")
            self.assertIsNotNone(p.poll())
            self.assertEqual(board.inspect(path, "issue"), {"busy": False, "rows": []})

    def test_receipt_cannot_retire_a_late_writer(self):
        result = lifetime.study()
        for r in result.values():
            self.assertTrue(r["rehearsed"])
            self.assertEqual(r["receipt"], "accepted")
        self.assertEqual(len({r["after"] for r in result.values()}), 1)
        self.assertEqual(result["exclusive"]["printed"], 1)
        self.assertEqual(result["before_registration"]["printed"], 2)
        self.assertEqual(result["uncoordinated"]["printed"], 2)


class Feedback(unittest.TestCase):
    def test_true_response_false_conclusion(self):
        room = replace(APPLIED, snapshot=True)
        access = Access(False, True)
        unguarded = field.run_once(room, access, "operator", broken=True)
        self.assertEqual(unguarded["decision"], "done")
        self.assertTrue(unguarded["proof"])
        self.assertEqual(unguarded["files"], 2)
        self.assertEqual(field.assess(unguarded)["false_done"], 1)
        self.assertEqual(field.run_once(room, access, "probe", broken=True)["files"], 1)
        self.assertEqual(field.run_once(room, access, "probe", shift=True)["files"], 2)
        safe = field.run_once(room, access, "versioned", shift=True)
        self.assertEqual((safe["files"], safe["decision"]), (1, "defer"))

    def test_consumer_checks_missing_duplicate_disagreement_and_format(self):
        with TemporaryDirectory() as root:
            base = Path(root)
            for name in intake.STATIONS:
                (base / name).mkdir()
                (base / name / "current.txt").write_bytes(BULLETIN["body"].encode())
            self.assertEqual(intake.intake(root)["arrive_by"], "14:13")
            for content in (
                "garbled",
                OLD["body"],
                BULLETIN["body"].replace("14:30", "25:60"),
            ):
                (base / "ash/current.txt").write_bytes(content.encode())
                self.assertEqual(intake.intake(root), {"state": "hold"})
            (base / "ash/current.txt").write_bytes(BULLETIN["body"].encode())
            extra = base / "ash/extra.txt"
            extra.write_bytes(BULLETIN["body"].encode())
            self.assertEqual(intake.intake(root), {"state": "hold"})
            extra.unlink()
            (base / "ash/current.txt").unlink()
            self.assertEqual(intake.intake(root), {"state": "hold"})

    def test_corrupt_file_or_unbound_publication(self):
        with TemporaryDirectory() as root:
            board.create(root, unique=True)
            with self.assertRaises(ValueError):
                board.publish(root, {**BULLETIN, "revision": 3})
            board.publish(root, BULLETIN)
            dest = Path(root, "received")
            paths = fault.print_once(root, BULLETIN, dest)
            self.assertTrue(chain.verify(root, BULLETIN, dest))
            self.assertFalse(chain.verify(root, OLD, dest))
            (dest / paths[0]).write_bytes(b"changed")
            self.assertFalse(chain.verify(root, BULLETIN, dest))

    def test_reconcile_on_reopened_store(self):
        r = chain.study()
        self.assertEqual(r["before"]["held"], 20)
        self.assertEqual(r["after_confirmed"]["pending"], ["elm"])
        self.assertEqual(
            r["final"], {"held": 0, "used": 5, "pending": [], "state": "finished"}
        )
        self.assertEqual(r["reused"], 5)
        self.assertEqual(r["stale"]["read"]["state"], "ready")
        self.assertEqual(r["stale"]["read"]["arrive_by"], "12:43")
        self.assertEqual(r["stale"]["bound"], 0)
        self.assertEqual(r["current"]["bound"], 5)
        self.assertEqual(r["current"]["read"]["arrive_by"], "14:13")

    def test_pilot_is_not_the_frozen_policy(self):
        jobs = json.loads(chain.PILOT.read_text(encoding="utf-8"))
        self.assertEqual(sum(len(r["log"]) for r in jobs), 14)
        for r in jobs:
            schedule, access = chain.SITES[r["id"]]
            replay = field.run_once(schedule, access, "operator")
            self.assertEqual(replay["decision"], r["decision"])
            self.assertEqual(replay["files"], 1)
            if r["id"] in ("ash", "fir"):
                self.assertLess(len(replay["log"]), len(r["log"]))

    def test_operator_does_not_accept_conflicting_rows(self):
        job = {"packet": BULLETIN, "audit": True}

        def call(action):
            self.assertEqual(action, "audit")
            return {"busy": False, "rows": [BULLETIN, BULLETIN]}

        self.assertEqual(operator_policy.solve(job, call), "defer")

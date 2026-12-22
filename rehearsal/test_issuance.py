"""Adversarial cases suggested by an independent reader of the experiment."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from . import board, chain, forks, intake, issuance
from .session import BULLETIN, OLD


class LateRequests(unittest.TestCase):
    def test_pre_lock_counterexample(self):
        cases = issuance.study()
        control = cases["no_gate"]
        self.assertEqual(control["files"], 2)
        self.assertEqual(control["decision"], "done")
        for name, result in cases["registered_before_dispatch"].items():
            self.assertEqual(result["busy"], name.startswith("queued"))
            self.assertEqual(result["old"], "stale or missing grant")
            self.assertEqual(result["new"], "posted")
            self.assertEqual(result["files"], 1)
        for name, result in cases["crash"].items():
            self.assertEqual(result, {"files": 1, "issued_again": name != "committed"})

    def test_single_use_bound_to_a_message(self):
        with TemporaryDirectory() as base:
            board.create(base, unique=False)
            current = board.issue(base, BULLETIN)
            for payload, token in [
                (OLD, current),
                (BULLETIN, None),
                (BULLETIN, {}),
                (BULLETIN, dict(current, generation=True)),
            ]:
                self.assertIn("error", board.publish(base, payload, permit=token))
            self.assertIn("serial", board.publish(base, BULLETIN, permit=current))
            self.assertIn("error", board.publish(base, BULLETIN, permit=current))
            self.assertIsNone(board.issue(base, BULLETIN))
            self.assertEqual(len(board.read(base, "issue")), 1)

    def test_lock_contention_is_not_success(self):
        replay = forks.experiment(
            recheck=False, unique=False, phase="inserted", ending="crash"
        )
        self.assertTrue(replay["busy_on_apply"])
        self.assertEqual((replay["fork_files"], replay["live_files"]), (1, 0))

    def test_aliases_are_not_independent_publications(self):
        with TemporaryDirectory() as root:
            base = Path(root)
            sites = {}
            for name in intake.STATIONS:
                path = base / name
                board.create(path, unique=True)
                board.publish(path, OLD)
                board.publish(path, BULLETIN)
                board.print_edition(path, "issue", 2, path / "edition")
                sites[name] = SimpleNamespace(path=path)
            received = base / "received"
            received.mkdir()
            chain.move_edition(sites, received, stale=False)
            self.assertEqual(len(chain.accepted(sites, received)), 5)
            ash = received / "ash/2.txt"
            bay = received / "bay/2.txt"
            extra = received / "bay/3.TXT"
            extra.write_bytes(b"other")
            self.assertFalse(chain.accepted(sites, received))
            extra.unlink()
            bay.unlink()
            bay.symlink_to(ash)
            self.assertFalse(chain.accepted(sites, received))
            bay.unlink()
            bay.hardlink_to(ash)
            self.assertEqual(intake.intake(received)["state"], "ready")
            self.assertNotIn("bay", chain.accepted(sites, received))

"""End-to-end local lifecycle, no network, external actors or retained workspaces."""

import copy
import json
import os
import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from corework import journal
from corework.contract import DATABASE, canonical, validate_plan
from corework.demo import example
from corework.files import receipt, receipt_path
from corework.workspace import Workspace


class Project(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.root = self.base / "工作区 #1?"
        self.plan = example()
        Workspace(self.root).init(self.plan)
        self.spec = {r["id"]: r for r in self.plan["items"]}
        self.source = self.root / "source.txt"
        self.source.write_bytes(b"alpha")
        self.count = 0

    @property
    def ws(self):
        # No instance survives between steps, so stale in-memory state cannot help.
        return Workspace(self.root)

    @property
    def seq(self):
        return self.ws.replay()["at"]

    def act(self, op, name="draft", actor=None, key=None, **kw):
        self.count += 1
        if op == "submit":
            kw.setdefault("ticket", self.ws.status()["tickets"].get(name, "0" * 64))
        else:
            kw.setdefault("at", self.seq)
        if op in ("invalidate", "revoke", "grant"):
            kw.setdefault("reason", "测试")
        who = {"submit": "writer", "review": "reader"}.get(op, "lead")
        return self.ws.commit(
            key or f"k{self.count}", {"actor": actor or who, "item": name, "action": op, **kw}
        )

    def make(self, name="draft", payload=b"contents"):
        (self.root / self.spec[name]["artifact"]).write_bytes(payload)
        return self.act("submit", name)

    def deposit(self, ack, **override):
        name = ack["item"]
        spec = self.spec[name]
        delivered = self.base / "inbox"
        delivered.write_bytes((self.root / spec["artifact"]).read_bytes())
        facts = receipt(
            self.plan["id"],
            ack["ticket"],
            name,
            ack["revision"],
            spec["target"],
            "reader",
            delivered,
        )
        facts["records"][0].update(override)
        path = self.root / receipt_path(name, ack["revision"])
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(canonical(facts))
        return path

    def deliver(self, name="draft", payload=b"contents"):
        ack = self.make(name, payload)
        self.deposit(ack)
        self.assertEqual(self.act("review", name)["state"], "verified")
        return ack

    def all_done(self):
        for name in self.spec:
            self.deliver(name)
        self.assertTrue(self.ws.status()["summary"]["complete"])

    def states(self):
        return {r["id"]: r["state"] for r in self.ws.status()["rows"]}


class LifecycleTests(Project):
    def test_missing_input_and_not_yet_started(self):
        self.source.unlink()
        self.assertEqual(
            self.states(), {"draft": "blocked", "chart": "todo", "report": "blocked"}
        )
        self.assertEqual(self.ws.status()["summary"]["next"], ["chart"])
        self.source.write_bytes(b"new")
        self.assertEqual(self.states()["draft"], "todo")
        with self.assertRaises(OSError):
            self.act("submit")
        self.assertEqual(self.seq, 1)

    def test_scope_binding_even_when_change_is_unrelated(self):
        old = self.ws.status()["tickets"]["draft"]
        self.deliver("chart")
        self.assertEqual(self.ws.status()["tickets"]["draft"], old)
        self.source.write_bytes(b"revision 2")
        (self.root / "draft.txt").write_bytes(b"report")
        with self.assertRaises(ValueError):
            self.act("submit", ticket=old)

    def test_waiting_for_receiver(self):
        ack = self.make()
        self.assertEqual(self.states()["draft"], "submitted")
        self.assertEqual(self.ws.status()["summary"]["review"], ["draft"])
        with self.assertRaises(ValueError):
            self.act("submit")
        self.assertEqual(self.act("review")["state"], "unknown")
        self.deposit(ack)
        self.assertEqual(self.states()["draft"], "unknown")
        self.act("review")
        self.assertEqual(self.states()["draft"], "verified")

    def test_stale_effect_remains_held_until_reconciled(self):
        ack = self.make()
        self.act("review")
        self.source.write_bytes(b"changed")
        self.act("invalidate")
        self.assertEqual(self.states()["draft"], "unknown")
        with self.assertRaises(ValueError):
            self.act("submit")
        self.deposit(ack)
        self.assertEqual(self.act("review")["state"], "verified")
        self.assertEqual(self.states()["draft"], "stale")
        self.assertIn("draft", self.ws.status()["tickets"])

    def test_changed_input_and_recompute_same_bytes(self):
        self.all_done()
        self.source.write_bytes(b"beta")
        self.assertEqual(
            self.states(), {"draft": "stale", "chart": "verified", "report": "stale"}
        )
        self.assertEqual(self.ws.impact(["draft"])["paths"]["report"], ["draft", "report"])
        self.assertEqual(self.ws.status()["summary"]["next"], ["draft"])
        self.deliver()
        self.assertEqual(self.states()["report"], "stale")
        self.deliver("report")
        self.assertTrue(self.ws.status()["summary"]["complete"])
        self.assertEqual(self.ws.status()["revisions"], {"draft": 2, "chart": 1, "report": 2})

    def test_manual_invalidation_survives_restore(self):
        self.all_done()
        self.act("invalidate")
        self.assertEqual(self.states()["draft"], "stale")
        self.assertEqual(self.ws.replay(1)["planned"], list(self.spec))
        self.assertEqual(len(self.ws.replay(2)["events"]), 2)
        self.assertEqual(self.ws.replay()["events"][-1]["reason"], "测试")
        self.assertNotIn("complete", self.ws.replay())
        for bad in (0, True, self.seq + 1):
            with self.assertRaises(ValueError):
                self.ws.replay(bad)

    def test_fresh_artifact_exact_inputs(self):
        self.all_done()
        output = self.root / "chart.txt"
        output.write_bytes(b"tampered")
        self.assertEqual(self.states()["chart"], "stale")
        output.unlink()
        self.assertEqual(self.ws.status()["summary"]["next"], ["chart"])
        self.assertEqual(self.states()["report"], "stale")

    def test_timeout_and_conflicting_evidence_never_offer_retry(self):
        ack = self.deliver()
        file = self.root / receipt_path("draft", 1)
        original = json.loads(file.read_bytes())
        file.unlink()
        self.assertEqual(self.states()["draft"], "unknown")
        self.act("review")
        for wrong in (
            {"origin": "writer"},
            {"target": "other"},
            {"revision": 2},
            {"id": "chart"},
            {"digest": "0" * 64},
        ):
            self.deposit(ack, **wrong)
            self.assertEqual(self.act("review")["state"], "conflict")
            self.assertNotIn("draft", self.ws.status()["tickets"])
        for facts in (
            {**original, "workspace": "elsewhere"},
            {**original, "ticket": "a" * 64},
            {**original, "records": original["records"] * 2},
        ):
            file.write_bytes(canonical(facts))
            self.assertEqual(self.act("review")["state"], "conflict")
        file.write_bytes(canonical(original))
        self.assertEqual(self.states()["draft"], "conflict")
        self.act("review")
        self.assertEqual(self.states()["draft"], "verified")

    def test_recorded_duplicate_key_and_wrong_type(self):
        self.deliver()
        path = self.root / receipt_path("draft", 1)
        raw = path.read_bytes()
        for bad in (
            b"{",
            raw.replace(b'"revision":1', b'"revision":0,"revision":1'),
            raw.replace(b'"revision":1', b'"revision":true'),
            b"[]",
            b"null",
            b"\xff",
            b'{"n":NaN}',
            b"[" * 2000 + b"]" * 2000,
        ):
            path.write_bytes(bad)
            self.assertEqual(self.states()["draft"], "conflict")
            self.assertNotIn("draft", self.ws.status()["tickets"])

    def test_review_is_not_authentication(self):
        self.make()
        for op, actor in (("review", "writer"), ("invalidate", "reader"), ("review", "lead")):
            with self.assertRaises(ValueError):
                self.act(op, actor=actor)
        self.assertEqual(self.seq, 2)

    def test_revocation_generation_even_after_restoration(self):
        old = self.ws.status()["tickets"]["draft"]
        self.act("revoke", permission="submit")
        self.assertEqual(self.states()["draft"], "blocked")
        self.act("grant", permission="submit")
        self.assertNotEqual(self.ws.status()["tickets"]["draft"], old)
        with self.assertRaises(ValueError):
            self.act("submit", ticket=old)
        self.all_done()
        self.act("revoke", permission="review")
        self.assertEqual(self.states()["draft"], "blocked")
        with self.assertRaises(ValueError):
            self.act("review")
        self.act("grant", permission="review")
        self.assertEqual(self.states()["draft"], "submitted")
        self.act("review")
        self.assertEqual(self.states()["report"], "stale")
        self.act("revoke", permission="submit")
        self.act("grant", permission="submit")
        self.assertEqual(self.states()["draft"], "stale")

    def test_no_implicit_reopen_or_renew(self):
        with self.assertRaises(ValueError):
            self.act("grant", permission="review")
        with self.assertRaises(ValueError):
            self.act("invalidate", at=0)
        self.act("invalidate")
        with self.assertRaises(ValueError):
            self.act("invalidate", at=1)

    def test_idempotent_command_ack_not_current_status(self):
        (self.root / "draft.txt").write_bytes(b"original")
        ticket = self.ws.status()["tickets"]["draft"]
        ack = self.act("submit", key="try", ticket=ticket)
        self.deposit(ack)
        self.act("review")
        (self.root / "draft.txt").write_bytes(b"changed")
        replay = self.act("submit", key="try", ticket=ticket)
        self.assertEqual(replay, {**ack, "replayed": True})
        self.assertEqual(self.states()["draft"], "stale")
        with self.assertRaises(ValueError):
            self.act("submit", key="try", ticket="a" * 64)
        self.assertEqual(self.seq, 3)

    def test_suggestions_have_no_authority(self):
        self.deliver(payload=b"x")
        self.source.write_bytes(b"beta")
        self.deliver(payload=b"y")
        before = self.ws.status()
        result = self.ws.explain("draft")
        self.assertEqual(result["observed"]["pairs"], {"file1": ["r1", "r2"]})
        self.assertEqual(self.ws.status(), before)
        self.act("invalidate")
        self.deliver(payload=b"z")
        self.assertEqual(self.ws.explain("draft")["observed"]["contradictions"], [["r2", "r3"]])
        self.assertFalse(self.ws.explain("draft")["observed"]["pairs"])
        self.act("revoke", permission="submit")
        with self.assertRaises(ValueError):
            self.ws.explain("draft")

    def test_review_view_and_read_only(self):
        self.all_done()
        db = self.root / DATABASE
        before = (db.read_bytes(), db.stat().st_mtime_ns)
        self.ws.status()
        self.ws.replay()
        self.ws.impact(["draft"])
        self.ws.explain("draft")
        self.assertEqual(before, (db.read_bytes(), db.stat().st_mtime_ns))
        with self.assertRaises(ValueError):
            self.act("review")

    def test_real_compare_and_append_race(self):
        (self.root / "draft.txt").write_bytes(b"content")
        original = journal.append

        def interleave(path, expected, key, event):
            with patch.object(journal, "append", original):
                self.act("revoke", permission="submit")
            return original(path, expected, key, event)

        with patch.object(journal, "append", interleave), self.assertRaises(journal.Conflict):
            self.act("submit")
        self.assertEqual(self.seq, 2)
        self.assertEqual(self.states()["draft"], "blocked")


class BoundaryTests(Project):
    def test_plan_freeze(self):
        self.assertTrue(self.ws.init(self.plan)["replayed"])
        self.plan["items"].pop()
        with self.assertRaises(ValueError):
            self.ws.init(self.plan)
        self.assertEqual(self.ws.status()["total"], 3)

    def test_bad_plans(self):
        for change in (
            {"id": "CHART"},
            {"id": "bad\n"},
            {"title": "a\u202eb"},
            {"depends": ["other"]},
            {"depends": ["report"]},
            {"depends": ["chart", "chart"]},
            {"artifact": "source.txt"},
            {"artifact": "CHART.txt"},
            {"artifact": "receipts/foo"},
            {"artifact": "corework.sqlite-journal"},
            {"inputs": ["chart.txt"]},
            {"inputs": ["a/b", "a"]},
            {"inputs": ["a", "A"]},
            {"inputs": ["../old"]},
            {"artifact": "/abs"},
            {"artifact": "dir/../bad"},
            {"artifact": "file\\part"},
            {"artifact": "./draft"},
            {"artifact": "abc//def"},
            {"inputs": "string"},
        ):
            plan = copy.deepcopy(self.plan)
            plan["items"][0].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                validate_plan(plan)
        for change in (
            {"version": True},
            {"id": "."},
            {"receiver": "Writer"},
            {"items": []},
            {"extra": 1},
        ):
            with self.assertRaises(ValueError):
                validate_plan({**self.plan, **change})

    def test_absent_workspace_not_created(self):
        empty = self.base / "none"
        with self.assertRaises(ValueError):
            Workspace(empty).status()
        self.assertFalse(empty.exists())

    def test_symlinks_and_aliases(self):
        out = self.base / "other"
        out.write_bytes(b"private")
        target = self.root / "draft.txt"
        target.symlink_to(out)
        with self.assertRaises((ValueError, OSError)):
            self.act("submit")
        target.unlink()
        os.link(out, target)
        with self.assertRaises(ValueError):
            self.act("submit")
        target.unlink()
        self.make()
        (self.root / "receipts").symlink_to(self.base)
        self.assertEqual(self.act("review")["state"], "conflict")
        self.assertEqual(out.read_bytes(), b"private")

    def test_database_symlink_and_mutation(self):
        db = self.root / DATABASE
        other = self.base / "actual"
        db.rename(other)
        db.symlink_to(other)
        with self.assertRaises(ValueError):
            self.ws.status()
        db.unlink()
        other.rename(db)
        with closing(sqlite3.connect(db)) as connection:
            connection.execute("UPDATE corework_journal_v1 SET digest='damaged'")
            connection.commit()
        with self.assertRaises(sqlite3.DatabaseError):
            self.ws.status()


class NegativeEvidenceTests(Project):
    def setUp(self):
        super().setUp()
        self.root = self.base / "watched"
        self.plan["items"][0]["watch"] = ["box/late.txt"]
        self.ws.init(self.plan)
        (self.root / "source.txt").write_bytes(b"unaltered")
        self.box = self.root / "box"
        self.late = self.box / "late.txt"

    def test_only_confirmed_absence_is_a_value(self):
        self.assertEqual(self.states()["draft"], "blocked")
        self.box.mkdir()
        self.assertEqual(self.states()["draft"], "todo")
        self.late.symlink_to(self.base / "unavailable")
        self.assertEqual(self.states()["draft"], "blocked")

    def test_late_arrival_withdrawal_and_identical_output(self):
        self.box.mkdir()
        self.all_done()
        self.late.write_bytes(b"")
        self.assertEqual(
            self.states(), {"draft": "stale", "chart": "verified", "report": "stale"}
        )
        self.deliver()
        self.assertEqual(self.states()["report"], "stale")
        self.deliver("report")
        self.late.unlink()
        self.assertEqual(self.states()["draft"], "stale")
        self.deliver(payload=b"new")
        self.assertEqual(self.ws.explain("draft")["observed"]["contradictions"], [["r1", "r3"]])

    def test_no_ticket_survives_arrival(self):
        self.box.mkdir()
        before = self.ws.status()["tickets"]["draft"]
        self.late.write_text("late", encoding="utf-8")
        (self.root / "draft.txt").write_bytes(b"old")
        with self.assertRaises(ValueError):
            self.act("submit", ticket=before)
        self.assertEqual(self.seq, 1)


class CheckpointTests(Project):
    def test_untrusted_old_copy_and_divergent_branch(self):
        original = self.ws.status()["checkpoint"]
        old = (self.root / DATABASE).read_bytes()
        self.act("revoke", permission="submit")
        latest = self.ws.status()["checkpoint"]
        self.assertEqual(Workspace(self.root, since=original).status()["checkpoint"], latest)
        (self.root / DATABASE).write_bytes(old)
        # Internally valid rollback: only a separately retained anchor detects it.
        self.assertIn("draft", self.ws.status()["tickets"])
        with self.assertRaises(ValueError):
            Workspace(self.root, since=latest).status()
        self.act("invalidate")
        self.assertEqual(self.seq, 2)
        with self.assertRaises(ValueError):
            Workspace(self.root, since=latest).replay()
        with self.assertRaises(ValueError):
            Workspace(self.root, since=latest).commit(
                "attempt",
                {
                    "action": "invalidate",
                    "actor": "lead",
                    "item": "chart",
                    "at": 2,
                    "reason": "review",
                },
            )
        self.assertEqual(self.seq, 2)

    def test_bad_checkpoints(self):
        for token in (
            False,
            "-1.x",
            "no",
            "1.",
            "0.z",
            "1.a",
            "2." + "a" * 64,
            "1." + "a" * 64,
        ):
            with self.subTest(token=token), self.assertRaises(ValueError):
                Workspace(self.root, since=token).status()

    def test_revocation_while_verifying(self):
        self.all_done()
        from corework.workspace import project

        def interleave(root, history):
            result = project(root, history)
            self.act("revoke", permission="review")
            return result

        with patch("corework.workspace.project", interleave), self.assertRaises(ValueError):
            self.ws.status()
        self.assertFalse(self.ws.status()["summary"]["complete"])


class ReadBackTests(Project):
    def test_can_recover_details_without_source_plan(self):
        self.assertEqual(self.ws.show("draft")["item"]["inputs"], ["source.txt"])
        self.assertEqual(
            self.ws.show("report")["parents"], {"draft": "draft.txt", "chart": "chart.txt"}
        )
        self.assertIsNone(self.ws.show("report")["next_ticket"])
        ack = self.make()
        row = self.ws.show("draft")
        self.assertEqual(row["submitted_ticket"], ack["ticket"])
        self.assertEqual(row["receipt"], "receipts/draft/1.json")
        self.assertIsNone(row["next_ticket"])
        with self.assertRaises(ValueError):
            self.ws.show("missing")


class DivergentParentTests(Project):
    def test_equal_sequence_cannot_substitute_a_different_parent(self):
        work = self.root
        self.deliver(payload=b"work A")
        self.deliver("chart")
        first = self.ws.status()
        self.root = self.base / "other-copy"
        self.ws.init(self.plan)
        (self.root / "source.txt").write_bytes((work / "source.txt").read_bytes())
        self.deliver(payload=b"work B")
        self.deliver("chart")
        second = self.ws.status()
        self.assertEqual(first["seq"], second["seq"])
        self.assertNotEqual(first["tickets"]["report"], second["tickets"]["report"])
        (self.root / "report.txt").write_bytes(b"built on work A")
        with self.assertRaises(ValueError):
            self.act("submit", "report", ticket=first["tickets"]["report"])

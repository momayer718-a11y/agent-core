"""Black-box recovery in newly opened workspaces. No state shared between cases."""

import copy
import itertools
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from corework.briefing import render_recovery
from corework.contract import canonical, fingerprint, validate_plan
from corework.demo import example, rehearsal, segmented
from corework.evidence import directory, part, seal
from corework.events import History
from corework.files import database
from corework.journal import read
from corework.workspace import Workspace


class Segments(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.root = self.base / "工作区"
        self.plan = segmented()
        self.ws.init(self.plan)
        (self.root / "source.txt").write_text("input")
        self.index = 0
        self.submissions = {}

    @property
    def ws(self):
        return Workspace(self.root)

    @property
    def seq(self):
        return self.ws.replay()["at"]

    def act(self, name, op, **args):
        self.index += 1
        actor = {"submit": "writer", "review": "reader", "collect": "reader"}.get(op, "lead")
        if op != "submit":
            args.setdefault("at", self.seq)
        if actor == "lead":
            args.setdefault("reason", "synthetic")
        return self.ws.commit(
            args.pop("key", f"k{self.index}"),
            {"item": name, "action": op, "actor": args.pop("actor", actor), **args},
        )

    def submit(self, name="draft", text="first"):
        path = self.root / (name + ".txt")
        path.write_text(text)
        ack = self.act(name, "submit", ticket=self.ws.status()["tickets"][name])
        self.submissions[name] = ack
        return ack

    def packets(self, name="draft"):
        ack = self.submissions[name]
        inbox = self.base / ("inbox-" + name)
        inbox.write_bytes((self.root / (name + ".txt")).read_bytes())
        params = ("edition2", ack["ticket"], "reader")
        target = "archive" if name == "report" else "desk"
        return [seal(*params, {"desk-log": 2, "archive-log": 1})] + [
            part(
                *params,
                name,
                ack["revision"],
                target,
                s,
                i,
                f"fx-{name}-{ack['revision']}",
                inbox,
            )
            for s, i in [("desk-log", 1), ("desk-log", 2), ("archive-log", 1)]
        ]

    def collect(self, p, name="draft", **kw):
        return self.act(name, "collect", packet=p, **kw)

    def finish(self, name="draft", text="first"):
        ack = self.submit(name, text)
        packets = self.packets(name)
        for p in packets:
            self.collect(p, name)
        self.assertEqual(self.act(name, "review")["state"], "verified")
        return ack, packets

    def complete(self):
        pairs = [self.finish(k) for k in ("draft", "chart", "report")]
        self.assertTrue(self.ws.status()["summary"]["complete"])
        return pairs[0][1]

    def block(self, p, name="draft"):
        return (
            self.root
            / directory(name, self.submissions[name]["revision"])
            / (fingerprint(p) + ".json")
        )

    def state(self, name="draft"):
        return self.ws.show(name)["state"]

    def row(self, name):
        return next(r for r in self.ws.recover()["rows"] if r["id"] == name)

    def held(self, name="draft"):
        ticket = self.submissions[name]["ticket"]
        self.assertNotIn(name, self.ws.status()["tickets"])
        with self.assertRaises(ValueError):
            self.act(name, "submit", ticket=ticket)

    def test_plan(self):
        for channels in (
            [],
            ["x", "x"],
            ["x", "X"],
            ["../x"],
            "x",
            None,
            ["writer"],
            ["WRITER"],
            [False],
        ):
            plan = segmented()
            plan["items"][0]["sources"] = channels
            with self.subTest(channels=channels), self.assertRaises(ValueError):
                validate_plan(plan)
        plan = segmented()
        plan["items"][0].pop("sources")
        with self.assertRaises(ValueError):
            validate_plan(plan)
        plan = example()
        plan["items"][0]["sources"] = ["e"]
        with self.assertRaises(ValueError):
            validate_plan(plan)
        self.assertIn("图表仍可复用", rehearsal())

    def test_recover_legacy(self):
        old = Workspace(self.base / "old")
        old.init(example())
        self.assertEqual(old.recover()["version"], 1)
        self.assertEqual(old.recover()["observations"], {})
        self.assertIn("chart", render_recovery(old.recover()["rows"]))
        with self.assertRaises(ValueError):
            old.commit(
                "c",
                {
                    "action": "collect",
                    "actor": "reader",
                    "at": 1,
                    "item": "draft",
                    "packet": {},
                },
            )

    def test_missing_late_and_independent(self):
        ack = self.submit()
        end, a, b, c = self.packets()
        self.collect(a)
        self.collect(c)
        self.assertFalse(self.ws.show("draft")["observation"]["sealed"])
        self.assertEqual(self.act("draft", "review")["state"], "unknown")
        self.collect(end)
        self.assertEqual(self.row("draft")["missing"], {"desk-log": [[2, 2]]})
        self.assertEqual(self.row("report")["roots"], ["chart", "draft"])
        self.assertIn("第 2 条", render_recovery(self.ws.recover()["rows"]))
        self.assertEqual(self.ws.recover()["summary"]["next"], ["chart"])
        self.finish("chart")
        self.held()
        self.assertEqual(self.row("report")["roots"], ["draft"])
        self.collect(b)
        self.assertEqual(self.state(), "submitted")
        self.held()
        self.act("draft", "review")
        self.assertEqual(self.state(), "verified")
        self.assertEqual(self.ws.show("draft")["submitted_ticket"], ack["ticket"])
        self.assertEqual(self.ws.status()["summary"]["next"], ["report"])

    def test_missing_then_same_receipt_preserves_descendant(self):
        packets = self.complete()
        baseline = self.ws.status()
        packet = packets[2]
        self.block(packet).unlink()
        self.assertEqual(self.state(), "unknown")
        self.assertEqual(self.ws.status()["summary"]["reusable"], ["chart"])
        self.held()
        self.assertEqual(self.act("draft", "review")["state"], "unknown")
        self.collect(packet)
        self.assertFalse(self.ws.status()["summary"]["complete"])
        self.assertEqual(self.act("draft", "review")["state"], "verified")
        view = Workspace(self.root, since=baseline["checkpoint"]).status()
        self.assertTrue(view["summary"]["complete"])
        self.assertEqual(view["revisions"], baseline["revisions"])
        self.assertEqual(sum(x["action"] == "submit" for x in self.ws.replay()["events"]), 3)

    def test_immutable_contradictions_survive_file_loss(self):
        self.submit()
        end, a, b, c = self.packets()
        self.collect(end)
        for row in [a, c]:
            self.collect(row)
        extra = copy.deepcopy(a)
        extra["record"]["effect"] = "another"
        self.collect(extra)
        self.assertEqual(self.state(), "conflict")
        self.assertEqual(self.row("draft")["missing"], {"desk-log": [[2, 2]]})
        self.block(extra).unlink()
        self.collect(b)
        self.assertEqual(self.act("draft", "review")["state"], "conflict")
        self.held()

    def test_each_ticket_in_isolation_would_match_but_both_claim_one_effect(self):
        _, first = self.finish()
        self.submit("chart")
        packets = self.packets("chart")
        for p in packets[1:]:
            p["record"]["effect"] = first[1]["record"]["effect"]
        for p in packets:
            self.collect(p, "chart")
        self.assertEqual(self.act("chart", "review")["state"], "conflict")
        for name in ["draft", "chart"]:
            self.assertEqual(self.state(name), "conflict")
            self.held(name)
            self.assertEqual(
                self.ws.show(name)["observation"]["overlaps"],
                {
                    "fx-draft-1": [
                        {"id": "chart", "revision": 1},
                        {"id": "draft", "revision": 1},
                    ]
                },
            )
        self.assertEqual(self.row("report")["roots"], ["chart", "draft"])
        self.assertIn("归属", render_recovery(self.ws.recover()["rows"]))

    def test_an_archived_effect_cannot_be_claimed_by_the_next_revision(self):
        _, first = self.finish()
        self.act("draft", "invalidate")
        self.submit()
        end, a, *_ = self.packets()
        a["record"]["effect"] = first[1]["record"]["effect"]
        self.collect(a)
        self.assertEqual(self.state(), "conflict")
        self.assertEqual(
            self.ws.show("draft")["observation"]["overlaps"],
            {"fx-draft-1": [{"id": "draft", "revision": 1}, {"id": "draft", "revision": 2}]},
        )
        self.held()

    def test_same_scope_outside_seal_survives_loss(self):
        self.submit()
        end, a, b, c = self.packets()
        extra = {**a, "position": 3}
        self.collect(extra)
        self.block(extra).unlink()
        for row in (b, c, a, end):
            self.collect(row)
        self.assertEqual(self.state(), "conflict")
        self.held()

    def test_wrong_version_target_digest_and_item(self):
        self.submit()
        _, a, b, c = self.packets()
        for field, value in [
            ("revision", 2),
            ("target", "other"),
            ("digest", "1" * 64),
            ("id", "chart"),
        ]:
            packet = {**a, "record": {**a["record"], field: value}}
            self.collect(packet)
            self.assertEqual(self.act("draft", "review")["state"], "conflict")
            self.held()

    def test_cannot_shrink_scope(self):
        self.submit()
        end, a, b, c = self.packets()
        for row in (a, c, end):
            self.collect(row)
        changed = copy.deepcopy(end)
        changed["totals"]["desk-log"] = 1
        self.collect(changed)
        self.assertEqual(self.state(), "conflict")
        self.collect(b)
        self.assertEqual(self.state(), "conflict")

    def test_repeated_effect_in_different_sources_not_more_work(self):
        self.submit()
        end, a, b, c = self.packets()
        for p in (c, c, end, b, a, end, b, a):
            self.collect(p)
        self.act("draft", "review")
        self.assertEqual(self.state(), "verified")
        obs = self.ws.show("draft")["observation"]
        self.assertEqual(
            (obs["indexed"], obs["present"], obs["effects"]), (3, 3, ["fx-draft-1"])
        )
        self.collect(a)
        self.assertEqual(self.state(), "verified")
        with self.assertRaises(ValueError):
            self.act("draft", "review")

    def test_unreliable_authority_and_ambiguous_documents(self):
        self.submit()
        end, a, b, c = self.packets()
        before = self.seq
        for p in [
            None,
            {},
            [],
            {**a, "ticket": "3" * 64},
            {**a, "workspace": "other"},
            {**a, "position": True},
            {**a, "origin": "writer"},
            {**a, "kind": "receipt"},
            {**a, "position": 0},
            {**a, "position": 2**63},
            {**a, "source": "other"},
            {**a, "n": 1},
            {**a, "record": {"effect": "fx"}},
            {**a, "record": {**a["record"], "revision": True}},
            {**end, "totals": {"desk-log": 0}},
            {**end, "totals": {"desk-log": 1, "archive-log": True}},
            {**end, "totals": {"desk-log": 0, "archive-log": 0, "extra": 0}},
        ]:
            with self.subTest(p=p), self.assertRaises(ValueError):
                self.collect(p)
        with self.assertRaises(ValueError):
            self.collect(a, actor="writer")
        with self.assertRaises(ValueError):
            self.collect(a, at=before - 1)
        self.assertEqual(self.seq, before)
        self.assertFalse((self.root / "receipts").exists())

    def test_high_sparse_watermark_and_no_records(self):
        self.submit()
        end, a, b, c = self.packets()
        high = 2**63 - 1
        self.collect({**end, "totals": {"desk-log": high, "archive-log": 0}})
        self.collect({**a, "position": high})
        self.collect(a)
        self.assertEqual(self.row("draft")["missing"], {"desk-log": [[2, high - 1]]})
        self.assertEqual(self.act("draft", "review")["state"], "unknown")
        self.submit("chart")
        end, *_ = self.packets("chart")
        self.collect({**end, "totals": {"desk-log": 0, "archive-log": 0}}, "chart")
        self.assertEqual(self.act("chart", "review")["state"], "unknown")
        self.held("chart")

    def test_replay_ack_does_not_reinstall(self):
        self.submit()
        packet = self.packets()[1]
        at = self.seq
        first = self.collect(packet, key="same", at=at)
        self.block(packet).unlink()
        self.act("draft", "revoke", permission="review")
        again = self.collect(packet, key="same", at=at)
        self.assertEqual({**first, "replayed": True}, again)
        self.assertFalse(self.block(packet).exists())
        with self.assertRaises(ValueError):
            self.collect(packet)
        self.assertIsNone(self.ws.show("draft")["observation"])
        with self.assertRaises(ValueError):
            self.collect({**packet, "position": 2}, key="same", at=at)
        self.act("draft", "grant", permission="review")
        self.collect(packet)
        self.assertTrue(self.block(packet).exists())

    def test_epoch_cuts_anchor(self):
        self.complete()
        self.act("draft", "revoke", permission="review")
        self.assertEqual(self.state(), "blocked")
        self.act("draft", "grant", permission="review")
        self.assertEqual(self.state(), "submitted")
        self.act("draft", "review")
        self.assertEqual(self.state(), "verified")
        self.assertEqual(self.state("report"), "stale")
        self.assertEqual(self.ws.status()["summary"]["next"], ["report"])

    def test_stale_while_unknown_must_not_allow_new_submission(self):
        packets = self.complete()
        self.block(packets[1]).unlink()
        (self.root / "source.txt").write_bytes(b"v2")
        self.act("draft", "invalidate")
        self.act("draft", "revoke", permission="submit")
        self.act("draft", "grant", permission="submit")
        self.held()
        self.act("draft", "review")
        self.collect(packets[1])
        self.held()
        self.act("draft", "review")
        self.assertEqual(self.state(), "stale")
        old = self.submissions["draft"]
        new = self.submit(text="replacement")
        self.assertEqual(new["revision"], 2)
        self.assertNotEqual(old["ticket"], new["ticket"])
        with self.assertRaises(ValueError):
            self.collect(packets[0])
        self.assertEqual(self.ws.show("draft")["observation"]["indexed"], 0)
        for p in self.packets():
            self.collect(p)
        self.act("draft", "review")
        self.assertEqual(self.state("report"), "stale")

    def test_uncommitted_block_is_never_seen(self):
        self.submit()
        end, a, b, c = self.packets()
        for p in (end, a, b):
            self.collect(p)
        before = self.seq
        with patch("corework.workspace.journal.append", side_effect=OSError("interrupt")):
            with self.assertRaises(OSError):
                self.collect(c)
        self.assertTrue(self.block(c).is_file())
        self.assertEqual(self.seq, before)
        self.assertEqual(self.row("draft")["missing"], {"archive-log": [[1, 1]]})
        self.collect(c)
        self.assertEqual(self.act("draft", "review")["state"], "verified")

    def test_malformed_and_restored_files_break_recorded_approval(self):
        row = self.complete()[1]
        f = self.block(row)
        payload = f.read_bytes()
        for bad in [payload + b" ", b"[]", b"{", canonical({**row, "source": None})]:
            f.write_bytes(bad)
            self.assertEqual(self.state(), "conflict")
            self.held()
            with self.assertRaises(ValueError):
                self.collect(row)
            self.assertEqual(f.read_bytes(), bad)
        self.assertEqual(self.act("draft", "review")["state"], "conflict")
        f.write_bytes(payload)
        self.act("draft", "review")
        self.assertEqual(self.state("report"), "stale")

    def test_no_symlinks_or_unrelated_hardlinks(self):
        self.submit()
        packet = self.packets()[1]
        elsewhere = self.base / "elsewhere"
        elsewhere.mkdir()
        link = self.root / "receipts"
        link.symlink_to(elsewhere, target_is_directory=True)
        with self.assertRaises(ValueError):
            self.collect(packet)
        self.assertFalse(list(elsewhere.iterdir()))
        link.unlink()
        self.collect(packet)
        final = self.block(packet)
        other = elsewhere / "alias"
        os.link(final, other)
        self.assertEqual(self.state(), "conflict")
        other.unlink()
        pending = final.with_name(".pending-" + "0" * 32)
        os.link(final, pending)
        self.assertEqual(self.ws.show("draft")["observation"]["present"], 1)
        pending.unlink()
        final.rename(other)
        final.symlink_to(other)
        self.assertEqual(self.state(), "conflict")
        with self.assertRaises(ValueError):
            self.collect(packet)

    def test_history_requires_certified_block_set(self):
        self.finish()
        records = read(database(self.root))
        records[-1]["event"]["result"]["evidence"] = "0" * 64
        with self.assertRaises(ValueError):
            History(records)

    def test_permutations_authorize_only_complete_closure(self):
        self.submit()
        packets = self.packets()
        baseline = self.root
        import shutil

        stamps = set()
        for i, order in enumerate(itertools.permutations(packets)):
            self.root = shutil.copytree(baseline, self.base / f"case{i}")
            for count, p in enumerate(order, 1):
                self.collect(p)
                state = self.act("draft", "review")["state"]
                self.assertEqual(state, "verified" if count == 4 else "unknown")
                self.assertEqual(self.state(), "verified" if count == 4 else "unknown")
            stamps.add(History(read(database(self.root))).items["draft"].approval)
        self.assertEqual(len(stamps), 1)
